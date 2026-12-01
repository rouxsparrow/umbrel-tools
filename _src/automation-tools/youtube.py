"""YouTube Data API v3 tối giản bằng thư viện chuẩn: OAuth (Desktop + PKCE), upload resumable, xem trạng thái.

Đăng nhập lần đầu: app tạo link Google → anh đăng nhập, cho phép → trình duyệt chuyển về
http://localhost/?code=... (trang lỗi "không kết nối được" là bình thường) → anh dán nguyên địa chỉ đó
vào app → app đổi code lấy refresh token, lưu ở DATA_DIR/token.json.

Quota (mặc định 10.000 unit/ngày, reset lúc 0h giờ Thái Bình Dương):
  videos.insert = 1600 · videos.list = 1 · channels.list = 1
"""
import base64
import hashlib
import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
REDIRECT_URI = "http://localhost"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
CHUNK = 8 * 1024 * 1024  # bội số của 256 KiB theo yêu cầu của Google
INSERT_COST = 1600


class YouTubeError(Exception):
    def __init__(self, msg: str, status: int = 0, reason: str = ""):
        super().__init__(msg)
        self.status = status
        self.reason = reason

    @property
    def quota(self) -> bool:
        return self.reason in ("quotaExceeded", "dailyLimitExceeded", "uploadLimitExceeded", "rateLimitExceeded")


def _error_from(exc: urllib.error.HTTPError) -> YouTubeError:
    body = exc.read().decode("utf-8", "replace")
    reason, msg = "", body[:300]
    try:
        data = json.loads(body)
        err = data.get("error")
        if isinstance(err, dict):
            msg = err.get("message", msg)
            errs = err.get("errors") or []
            if errs and isinstance(errs[0], dict):
                reason = errs[0].get("reason", "")
        elif isinstance(err, str):  # lỗi OAuth: {"error": "invalid_grant", "error_description": ...}
            reason = err
            msg = data.get("error_description", err)
    except ValueError:
        pass
    return YouTubeError(f"HTTP {exc.code}: {msg}", exc.code, reason)


class YouTube:
    def __init__(self, token_file: Path):
        self.token_file = Path(token_file)
        self._access = ""
        self._access_exp = 0.0
        self._pending = {}  # state -> code_verifier cho lần đăng nhập đang dở

    # ----- token -----
    def _load(self) -> dict:
        try:
            return json.loads(self.token_file.read_text())
        except (OSError, ValueError):
            return {}

    def _save(self, data: dict) -> None:
        tmp = self.token_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.chmod(tmp, 0o600)
        tmp.replace(self.token_file)

    def connected(self) -> bool:
        return bool(self._load().get("refresh_token"))

    def account(self) -> dict:
        d = self._load()
        return {"channel": d.get("channel", ""), "channel_id": d.get("channel_id", ""), "since": d.get("since", "")}

    def disconnect(self) -> None:
        try:
            self.token_file.unlink()
        except OSError:
            pass
        self._access, self._access_exp = "", 0.0

    def auth_url(self, client_id: str) -> str:
        verifier = secrets.token_urlsafe(64)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        state = secrets.token_urlsafe(16)
        self._pending = {state: verifier}  # chỉ giữ lần mới nhất
        q = {
            "client_id": client_id, "redirect_uri": REDIRECT_URI, "response_type": "code", "scope": SCOPES,
            "access_type": "offline", "prompt": "consent", "state": state,
            "code_challenge": challenge, "code_challenge_method": "S256",
        }
        return AUTH_URL + "?" + urllib.parse.urlencode(q)

    def finish_auth(self, client_id: str, client_secret: str, pasted: str) -> dict:
        """pasted: nguyên địa chỉ http://localhost/?state=...&code=... (hoặc chỉ mã code)."""
        pasted = pasted.strip()
        code, state = pasted, ""
        if "code=" in pasted:
            qs = urllib.parse.parse_qs(urllib.parse.urlsplit(pasted).query)
            if "error" in qs:
                raise YouTubeError("Google báo: " + qs["error"][0])
            code = (qs.get("code") or [""])[0]
            state = (qs.get("state") or [""])[0]
        if not code:
            raise YouTubeError("Không thấy mã code trong địa chỉ đã dán")
        if state and state not in self._pending:
            raise YouTubeError("Link đăng nhập đã cũ, bấm Kết nối lại để lấy link mới")
        verifier = self._pending.get(state) or next(iter(self._pending.values()), "")
        if not verifier:
            raise YouTubeError("Chưa có lần đăng nhập nào đang chờ, bấm Kết nối trước")
        data = self._post_form(TOKEN_URL, {
            "client_id": client_id, "client_secret": client_secret, "code": code, "code_verifier": verifier,
            "redirect_uri": REDIRECT_URI, "grant_type": "authorization_code",
        })
        if not data.get("refresh_token"):
            raise YouTubeError("Google không trả refresh token; gỡ quyền app trong tài khoản Google rồi thử lại")
        self._pending = {}
        self._access = data.get("access_token", "")
        self._access_exp = time.time() + int(data.get("expires_in", 0)) - 60
        token = {"refresh_token": data["refresh_token"], "since": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        self._save(token)
        try:
            ch = self.channel(client_id, client_secret)
            token.update(ch)
            self._save(token)
        except YouTubeError:
            pass
        return token

    def _access_token(self, client_id: str, client_secret: str) -> str:
        if self._access and time.time() < self._access_exp:
            return self._access
        refresh = self._load().get("refresh_token")
        if not refresh:
            raise YouTubeError("Chưa kết nối tài khoản Google", reason="not_connected")
        data = self._post_form(TOKEN_URL, {
            "client_id": client_id, "client_secret": client_secret, "refresh_token": refresh,
            "grant_type": "refresh_token",
        })
        self._access = data["access_token"]
        self._access_exp = time.time() + int(data.get("expires_in", 3600)) - 60
        return self._access

    # ----- HTTP -----
    @staticmethod
    def _post_form(url: str, fields: dict) -> dict:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(fields).encode(), method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            raise _error_from(exc) from None
        except urllib.error.URLError as exc:
            raise YouTubeError(f"Lỗi mạng: {exc.reason}") from None

    def _get(self, cid: str, secret: str, path: str, params: dict) -> dict:
        url = f"{API}/{path}?" + urllib.parse.urlencode(params)
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self._access_token(cid, secret)})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as exc:
            raise _error_from(exc) from None
        except urllib.error.URLError as exc:
            raise YouTubeError(f"Lỗi mạng: {exc.reason}") from None

    # ----- API -----
    def channel(self, cid: str, secret: str) -> dict:
        data = self._get(cid, secret, "channels", {"part": "snippet", "mine": "true"})
        items = data.get("items") or []
        if not items:
            return {"channel": "(tài khoản chưa có kênh YouTube)", "channel_id": ""}
        return {"channel": items[0]["snippet"].get("title", ""), "channel_id": items[0].get("id", "")}

    def video_status(self, cid: str, secret: str, video_id: str) -> dict:
        """{} nếu video không còn; ngược lại {"upload": uploaded/processed/failed/rejected/deleted, "privacy": ...}."""
        data = self._get(cid, secret, "videos", {"part": "status", "id": video_id})
        items = data.get("items") or []
        if not items:
            return {}
        st = items[0].get("status", {})
        return {"upload": st.get("uploadStatus", ""), "privacy": st.get("privacyStatus", ""),
                "reason": st.get("failureReason") or st.get("rejectionReason") or ""}

    def start_upload(self, cid: str, secret: str, size: int, title: str, description: str,
                     privacy: str, category: str) -> str:
        """Mở phiên upload resumable, trả về URL phiên (dùng lại được để upload tiếp, sống ~1 tuần)."""
        meta = {
            "snippet": {"title": title, "description": description, "categoryId": category},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
        }
        body = json.dumps(meta).encode()
        req = urllib.request.Request(UPLOAD_URL, data=body, method="POST", headers={
            "Authorization": "Bearer " + self._access_token(cid, secret),
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(size),
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                loc = r.headers.get("Location")
        except urllib.error.HTTPError as exc:
            raise _error_from(exc) from None
        except urllib.error.URLError as exc:
            raise YouTubeError(f"Lỗi mạng: {exc.reason}") from None
        if not loc:
            raise YouTubeError("Google không trả URL phiên upload")
        return loc

    def upload_offset(self, cid: str, secret: str, session: str, size: int):
        """Đã lên được bao nhiêu byte. Trả về (offset, video_id_nếu_xong). Phiên hết hạn → YouTubeError 404/410."""
        req = urllib.request.Request(session, data=b"", method="PUT", headers={
            "Authorization": "Bearer " + self._access_token(cid, secret),
            "Content-Length": "0", "Content-Range": f"bytes */{size}",
        })
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return size, json.loads(r.read()).get("id", "")
        except urllib.error.HTTPError as exc:
            if exc.code == 308:
                rng = exc.headers.get("Range", "")  # "bytes=0-12345"
                return (int(rng.rsplit("-", 1)[1]) + 1 if rng else 0), ""
            raise _error_from(exc) from None
        except urllib.error.URLError as exc:
            raise YouTubeError(f"Lỗi mạng: {exc.reason}") from None

    def upload_chunks(self, cid: str, secret: str, session: str, path: Path, size: int, offset: int,
                      limit_kbps: int = 0, progress=None, should_stop=None) -> str:
        """Upload từ offset tới hết. Trả về video id. limit_kbps > 0 thì giới hạn tốc độ (KB/s)."""
        with open(path, "rb") as f:
            f.seek(offset)
            while offset < size:
                if should_stop and should_stop():
                    raise YouTubeError("Đã dừng", reason="stopped")
                chunk = f.read(CHUNK)
                if not chunk:
                    raise YouTubeError("File ngắn hơn dự kiến (thẻ bị rút?)", reason="short_read")
                end = offset + len(chunk) - 1
                t0 = time.time()
                req = urllib.request.Request(session, data=chunk, method="PUT", headers={
                    "Authorization": "Bearer " + self._access_token(cid, secret),
                    "Content-Length": str(len(chunk)), "Content-Range": f"bytes {offset}-{end}/{size}",
                })
                try:
                    with urllib.request.urlopen(req, timeout=300) as r:
                        data = json.loads(r.read())
                        if progress:
                            progress(size, size)
                        return data.get("id", "")
                except urllib.error.HTTPError as exc:
                    if exc.code != 308:
                        raise _error_from(exc) from None
                    rng = exc.headers.get("Range", "")
                    new_offset = int(rng.rsplit("-", 1)[1]) + 1 if rng else 0
                    if new_offset != end + 1:
                        f.seek(new_offset)
                    offset = new_offset
                except urllib.error.URLError as exc:
                    raise YouTubeError(f"Lỗi mạng: {exc.reason}") from None
                if progress:
                    progress(offset, size)
                if limit_kbps > 0:
                    should_take = len(chunk) / (limit_kbps * 1024)
                    spent = time.time() - t0
                    if should_take > spent:
                        time.sleep(should_take - spent)
        raise YouTubeError("Upload kết thúc mà không có video id")
