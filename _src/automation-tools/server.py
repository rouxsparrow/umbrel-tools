#!/usr/bin/env python3
"""Automation Tools: các tác vụ tự động nhỏ trên Umbrel.

Tác vụ 1, "Clip → YouTube": cắm thẻ nhớ DJI Osmo Pocket 3 vào Umbrel là app tự
  1. thấy thẻ (dò thư mục External mỗi N giây, chỉ là listdir nên gần như không tốn gì),
  2. lấy clip quay từ ngày bắt đầu trở đi, gộp các đoạn bị máy tự cắt (ffmpeg, không encode lại),
  3. upload lên YouTube (Private) với tiêu đề theo mẫu "CCC DD MM YYYY - n",
  4. khi YouTube xử lý xong và clip đã quay quá N ngày thì xoá clip (MP4 + LRF) trên thẻ.
  Chế độ chạy thử (mặc định bật): chỉ ghi nhật ký sẽ làm gì, không upload, không xoá.

Chỉ dùng thư viện chuẩn của Python + ffmpeg/ffprobe. Cấu hình ở DATA_DIR/config.json,
trạng thái clip ở DATA_DIR/state.json, token Google ở DATA_DIR/token.json (không nằm trong repo).
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clips  # noqa: E402
from eventlog import EventLog  # noqa: E402
from youtube import INSERT_COST, YouTube, YouTubeError  # noqa: E402

APP_VERSION = "0.1.3"
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
EXTERNAL_DIR = Path(os.environ.get("EXTERNAL_DIR", "/external"))
STATIC_DIR = Path(__file__).resolve().parent / "static"
CONFIG_FILE = DATA_DIR / "config.json"
STATE_FILE = DATA_DIR / "state.json"
TOKEN_FILE = DATA_DIR / "token.json"
EVENTS_FILE = DATA_DIR / "events.jsonl"
TMP_DIR = DATA_DIR / "tmp"
PACIFIC = ZoneInfo("America/Los_Angeles")  # quota YouTube reset lúc 0h giờ Thái Bình Dương

DEFAULT_CONFIG = {
    "yt_enabled": True,             # công tắc tổng của tác vụ Clip → YouTube
    "dry_run": True,                # chạy thử: chỉ ghi nhật ký, không upload, không xoá
    "start_date": "2026-11-29",     # chỉ xử lý clip quay từ ngày này (theo tên file)
    "title_template": clips.DEFAULT_TEMPLATE,
    "description": "",
    "privacy": "private",
    "category_id": "17",            # 17 = Sports
    "merge_tolerance_s": 2,         # lệch tối đa (giây) để coi là đoạn bị máy tự cắt
    "delete_enabled": True,
    "delete_after_days": 7,         # xoá trên thẻ khi clip đã quay quá chừng này ngày (và đã upload xong)
    "scan_interval_s": 30,
    "upload_limit_kbps": 0,         # 0 = không giới hạn
    "daily_quota": 10000,
    "insert_cost": INSERT_COST,
    "timezone": "Asia/Singapore",
    "client_id": "",
    "client_secret": "",
}
PRIVACY = ("private", "unlisted", "public")
_cfg_lock = threading.Lock()
EVENTS = None
WORKER = None
YT = None


# ---------------------------------------------------------------- tiện ích
def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def event(cat, action, msg, level="info", source="", **details):
    if EVENTS:
        return EVENTS.add(cat, action, msg, level, source, **details)
    print(f"[{cat}] {level} {msg}", flush=True)


def apply_timezone(name: str) -> None:
    try:
        if name:
            ZoneInfo(name)
            os.environ["TZ"] = name
        else:
            os.environ.pop("TZ", None)
        time.tzset()
    except Exception:  # noqa: BLE001
        pass


def fmt_bytes(n: float) -> str:
    """Đơn vị thập phân (1 GB = 1.000.000.000 byte), giống cách Finder/Windows Explorer hiện dung lượng ổ."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1000 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1000
    return f"{n:.1f} GB"


def fmt_dur(sec: float) -> str:
    sec = int(round(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def write_json(path: Path, data) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(path)


# ---------------------------------------------------------------- cấu hình
def load_config() -> dict:
    cfg = dict(DEFAULT_CONFIG)
    try:
        saved = json.loads(CONFIG_FILE.read_text())
        if isinstance(saved, dict):
            cfg.update({k: v for k, v in saved.items() if k in DEFAULT_CONFIG})
    except (OSError, ValueError):
        pass
    return cfg


def public_config(cfg: dict) -> dict:
    out = dict(cfg)
    out["client_secret"] = ""
    out["has_secret"] = bool(cfg.get("client_secret"))
    return out


def validate(data: dict, cur: dict) -> dict:
    new = dict(cur)
    for key in ("yt_enabled", "dry_run", "delete_enabled"):
        if key in data:
            new[key] = bool(data[key])
    if "start_date" in data:
        try:
            date.fromisoformat(str(data["start_date"]))
        except ValueError:
            raise ValueError("Ngày bắt đầu không hợp lệ (YYYY-MM-DD)") from None
        new["start_date"] = str(data["start_date"])
    if "title_template" in data:
        t = str(data["title_template"]).strip()
        if not t or "{n}" not in t:
            raise ValueError("Mẫu tên phải có {n} (số thứ tự clip)")
        if len(t) > 90:
            raise ValueError("Mẫu tên quá dài")
        new["title_template"] = t
    if "description" in data:
        new["description"] = str(data["description"])[:4000].replace("<", "").replace(">", "")
    if "privacy" in data:
        if data["privacy"] not in PRIVACY:
            raise ValueError("Chế độ hiển thị không hợp lệ")
        new["privacy"] = data["privacy"]
    for key, lo, hi in (("merge_tolerance_s", 0, 30), ("delete_after_days", 1, 365), ("scan_interval_s", 10, 3600),
                        ("upload_limit_kbps", 0, 1_000_000), ("daily_quota", 1600, 10_000_000),
                        ("insert_cost", 1, 10000)):
        if key in data:
            try:
                v = int(data[key])
            except (TypeError, ValueError):
                raise ValueError(f"{key} phải là số") from None
            if not lo <= v <= hi:
                raise ValueError(f"{key} phải trong khoảng {lo}–{hi}")
            new[key] = v
    if "category_id" in data:
        new["category_id"] = str(data["category_id"]).strip() or "17"
    if "timezone" in data:
        tz = str(data["timezone"]).strip()
        if tz:
            try:
                ZoneInfo(tz)
            except Exception:  # noqa: BLE001
                raise ValueError("Múi giờ không hợp lệ") from None
        new["timezone"] = tz
    if "client_id" in data:
        new["client_id"] = str(data["client_id"]).strip()
    if data.get("client_secret"):  # để trống = giữ nguyên
        new["client_secret"] = str(data["client_secret"]).strip()
    return new


def save_config(data: dict, source="bấm tay") -> dict:
    with _cfg_lock:
        cur = load_config()
        new = validate(data, cur)
        write_json(CONFIG_FILE, new)
        os.chmod(CONFIG_FILE, 0o600)
    changed = [k for k in new if new[k] != cur.get(k)]
    if changed:
        shown = ", ".join(f"{k}={'***' if k == 'client_secret' else new[k]}" for k in changed)
        event("config", "save", f"Đổi cài đặt: {shown}", "info", source)
    if new["timezone"] != cur["timezone"]:
        apply_timezone(new["timezone"])
    return new


# ---------------------------------------------------------------- trạng thái clip
class State:
    """state.json: {"clips": {key: {...}}, "day_counter": {"2026-11-29": 3}, "quota": {"day":..., "used":...}}

    Trạng thái clip: pending → (merging) → uploading → uploaded → processed → deleted
                     failed (YouTube từ chối), skipped (bỏ qua tay)
    """

    def __init__(self, path: Path):
        self.path = path
        self.lock = threading.RLock()
        try:
            self.data = json.loads(path.read_text())
        except (OSError, ValueError):
            self.data = {}
        self.data.setdefault("clips", {})
        self.data.setdefault("day_counter", {})
        self.data.setdefault("quota", {"day": "", "used": 0})

    def save(self):
        with self.lock:
            write_json(self.path, self.data)

    def clips(self) -> dict:
        return self.data["clips"]

    def known_files(self) -> set:
        with self.lock:
            return {f for c in self.clips().values() for f in c["files"]}

    def next_number(self, day: str) -> int:
        with self.lock:
            n = self.data["day_counter"].get(day, 0) + 1
            self.data["day_counter"][day] = n
            return n

    def quota_left(self, cfg: dict) -> int:
        today = datetime.now(PACIFIC).date().isoformat()
        with self.lock:
            q = self.data["quota"]
            if q.get("day") != today:
                q.update(day=today, used=0)
            return cfg["daily_quota"] - q["used"]

    def spend(self, units: int):
        self.quota_left({"daily_quota": 0})  # đổi ngày nếu cần
        with self.lock:
            self.data["quota"]["used"] += units
            self.save()

    def exhaust(self, cfg: dict):
        self.quota_left(cfg)
        with self.lock:
            self.data["quota"]["used"] = max(self.data["quota"]["used"], cfg["daily_quota"])
            self.save()


def probe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, timeout=60)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise RuntimeError(f"ffprobe không đọc được {path.name}: {r.stderr.strip()[:200]}") from None


def probe_streams(path: Path) -> list:
    """Danh sách luồng trong file (loại, codec, tag, bitrate...) để biết ghép đã giữ/bỏ những gì."""
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=120)
    try:
        data = json.loads(r.stdout or "{}")
    except ValueError:
        raise RuntimeError(f"ffprobe không đọc được luồng của {path.name}: {r.stderr.strip()[:200]}") from None
    out = []
    for st in data.get("streams", []):
        tags = st.get("tags") or {}
        item = {"i": st.get("index"), "type": st.get("codec_type", "?"),
                "codec": st.get("codec_name") or st.get("codec_tag_string") or "?"}
        for k_out, k_in in (("handler", "handler_name"), ("lang", "language")):
            if tags.get(k_in):
                item[k_out] = tags[k_in]
        if st.get("bit_rate"):
            item["kbps"] = round(int(st["bit_rate"]) / 1000)
        if st.get("width"):
            item["size"] = f"{st['width']}x{st.get('height')}"
        if st.get("avg_frame_rate") and st.get("codec_type") == "video":
            item["fps"] = st["avg_frame_rate"]
        if st.get("channels"):
            item["ch"] = st["channels"]
        out.append(item)
    return out


def streams_text(streams: list) -> str:
    parts = []
    for st in streams:
        bits = [f"#{st['i']} {st['type']}/{st['codec']}"]
        for k in ("size", "fps", "ch", "handler", "lang"):
            if k in st:
                bits.append(str(st[k]))
        if "kbps" in st:
            bits.append(f"{st['kbps']} kbps")
        parts.append(" ".join(bits))
    return " · ".join(parts)


def next_pacific_midnight() -> str:
    now = datetime.now(PACIFIC)
    nxt = datetime.combine(now.date() + timedelta(days=1), datetime.min.time(), PACIFIC)
    return nxt.astimezone().isoformat(timespec="minutes")


# ---------------------------------------------------------------- worker
class Worker:
    def __init__(self, state: State, yt: YouTube):
        self.state = state
        self.yt = yt
        self.wake = threading.Event()
        self.phase = "Đang chờ"
        self.progress = None  # {"key", "done", "total"}
        self.cards = []
        self.last_scan = ""
        self.stop_upload = False
        self.quota_note = ""
        self._last_card_set = None
        self._status_checked = {}

    # ----- vòng lặp -----
    def loop(self):
        os.nice(10)  # ưu tiên thấp hơn các app khác (Jellyfin, Immich...)
        while True:
            cfg = load_config()
            try:
                if cfg["yt_enabled"]:
                    self.tick(cfg)
                else:
                    self.phase = "Đang tắt"
            except Exception as exc:  # noqa: BLE001
                event("system", "error", f"Lỗi không mong muốn: {exc}", "error", "hệ thống")
                self.phase = "Lỗi, sẽ thử lại"
            self.wake.wait(cfg["scan_interval_s"])
            self.wake.clear()

    def tick(self, cfg: dict):
        since = date.fromisoformat(cfg["start_date"])
        self.cards = clips.find_cards(EXTERNAL_DIR)
        self.last_scan = now_iso()
        card_set = tuple(str(c) for c in self.cards)
        if card_set != self._last_card_set:
            if self.cards:
                event("clip", "card_in", "Thấy thẻ nhớ: " + ", ".join(c.name for c in self.cards), "info", "dò thẻ")
            elif self._last_card_set:
                event("clip", "card_out", "Thẻ nhớ đã rút", "info", "dò thẻ")
            self._last_card_set = card_set
        for card in self.cards:
            self.discover(card, since, cfg)
        self.log_streams()
        self.check_status(cfg)
        if self.cards:
            self.upload_pending(cfg)
            self.delete_old(cfg)
        self.phase = "Đang chờ thẻ" if not self.cards else "Đã xử lý xong, đang chờ"
        self.progress = None

    # ----- 1. tìm clip mới -----
    def discover(self, card: Path, since: date, cfg: dict):
        known = self.state.known_files()
        segs = [s for s in clips.scan_card(card, since) if s.name not in known]
        if not segs:
            return
        self.phase = f"Đọc thời lượng {len(segs)} file"
        for s in segs:
            s.duration = probe_duration(s.path)
        groups = clips.group_segments(segs, cfg["merge_tolerance_s"])
        with self.state.lock:
            for g in groups:
                day = g.start.date().isoformat()
                n = self.state.next_number(day)
                title = clips.make_title(cfg["title_template"], g.start, n)
                self.state.clips()[g.key] = {
                    "key": g.key, "title": title, "shot": g.start.isoformat(), "day": day, "n": n,
                    "files": [s.name for s in g.segments], "folder": g.segments[0].path.parent.name,
                    "size": g.size, "duration": round(g.duration, 1), "status": "pending",
                    "found": now_iso(), "video_id": "", "session": "", "error": "", "retry_at": "",
                }
                merged = f", gộp {len(g.segments)} đoạn do máy tự cắt" if len(g.segments) > 1 else ""
                event("clip", "found", f"Clip mới: {title} ({fmt_dur(g.duration)}, {fmt_bytes(g.size)}{merged})",
                      "info", "dò thẻ", files=[s.name for s in g.segments])
            self.state.save()

    def log_streams(self):
        """Ghi danh sách luồng của từng file gốc vào nhật ký (một lần mỗi clip, khi file còn trên thẻ)."""
        for c in list(self.state.clips().values()):
            if "streams" in c:
                continue
            paths = self.locate(c)
            if not paths:
                continue
            self.phase = f"Đọc danh sách luồng: {c['title']}"
            info = {}
            for p in paths:
                try:
                    info[p.name] = probe_streams(p)
                except (RuntimeError, OSError, subprocess.SubprocessError) as exc:
                    info[p.name] = []
                    event("clip", "streams_error", f"{p.name}: {exc}", "warn", "dò thẻ")
                    continue
                event("clip", "streams", f"Luồng trong {p.name}: {streams_text(info[p.name])}", "info", "dò thẻ",
                      streams=info[p.name])
            c["streams"] = info
            self.state.save()

    def locate(self, clip: dict) -> list:
        """Đường dẫn các đoạn của clip trên thẻ đang cắm, hoặc [] nếu thiếu file."""
        for card in self.cards:
            folder = card / "DCIM" / clip["folder"]
            paths = [folder / f for f in clip["files"]]
            if all(p.is_file() for p in paths):
                return paths
        return []

    # ----- 2. upload -----
    def upload_pending(self, cfg: dict):
        todo = sorted((c for c in self.state.clips().values() if c["status"] in ("pending", "uploading")),
                      key=lambda c: c["shot"])
        if not todo:
            return
        if cfg["dry_run"]:
            for c in todo:
                if not c.get("dry_noted"):
                    event("upload", "dry_run", f"[Chạy thử] Sẽ upload: {c['title']} ({len(c['files'])} file, "
                          f"{fmt_bytes(c['size'])})", "info", "chạy thử", files=c["files"])
                    c["dry_noted"] = True
            self.state.save()
            return
        if not (cfg["client_id"] and cfg["client_secret"] and self.yt.connected()):
            self.phase = "Chờ kết nối tài khoản Google"
            return
        for c in todo:
            if c.get("retry_at") and c["retry_at"] > now_iso():
                continue
            left = self.state.quota_left(cfg)
            if c["status"] == "pending" and left < cfg["insert_cost"]:
                self.quota_note = f"Hết quota hôm nay, chạy tiếp sau {next_pacific_midnight()}"
                self.phase = self.quota_note
                return
            self.quota_note = ""
            paths = self.locate(c)
            if not paths:
                continue
            self.upload_one(c, paths, cfg)

    def upload_one(self, c: dict, paths: list, cfg: dict):
        cid, secret = cfg["client_id"], cfg["client_secret"]
        src, tmp = paths[0], None
        try:
            if len(paths) > 1:
                self.phase = f"Gộp {len(paths)} đoạn: {c['title']}"
                tmp = self.merge(c, paths)
                src = tmp
            size = src.stat().st_size
            offset = 0
            if c["status"] == "uploading" and c.get("session") and c.get("upload_size") == size:
                try:
                    offset, vid = self.yt.upload_offset(cid, secret, c["session"], size)
                    if vid:
                        return self.mark_uploaded(c, vid)
                    event("upload", "resume", f"Upload tiếp {c['title']} từ {fmt_bytes(offset)}", "info", "upload")
                except YouTubeError as exc:
                    if exc.status in (404, 410):
                        c["session"] = ""  # phiên hết hạn, mở phiên mới (tốn quota lại)
                    else:
                        raise
            if not c.get("session") or c.get("upload_size") != size:
                if self.state.quota_left(cfg) < cfg["insert_cost"]:
                    self.quota_note = f"Hết quota hôm nay, chạy tiếp sau {next_pacific_midnight()}"
                    return
                c["session"] = self.yt.start_upload(cid, secret, size, c["title"], cfg["description"],
                                                    cfg["privacy"], cfg["category_id"])
                c["upload_size"] = size
                c["status"] = "uploading"
                offset = 0
                self.state.spend(cfg["insert_cost"])
                self.state.save()
                event("upload", "start", f"Bắt đầu upload {c['title']} ({fmt_bytes(size)})", "info", "upload")
            self.phase = f"Upload: {c['title']}"
            self.stop_upload = False

            def progress(done, total):
                self.progress = {"key": c["key"], "title": c["title"], "done": done, "total": total}

            vid = self.yt.upload_chunks(cid, secret, c["session"], src, size, offset, cfg["upload_limit_kbps"],
                                        progress, lambda: self.stop_upload)
            self.mark_uploaded(c, vid)
        except YouTubeError as exc:
            c["error"] = str(exc)
            if exc.quota:
                self.state.exhaust(cfg)
                self.quota_note = f"YouTube báo hết quota, chạy tiếp sau {next_pacific_midnight()}"
                event("upload", "quota", f"{c['title']}: {exc}", "warn", "upload")
            elif exc.reason == "stopped":
                event("upload", "stopped", f"Đã dừng upload {c['title']}, lần sau sẽ upload tiếp", "warn", "bấm tay")
            else:
                c["retry_at"] = (datetime.now().astimezone() + timedelta(minutes=10)).isoformat(timespec="seconds")
                event("upload", "error", f"Lỗi upload {c['title']}: {exc} (thử lại sau 10 phút)", "error", "upload")
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            c["error"] = str(exc)
            c["retry_at"] = (datetime.now().astimezone() + timedelta(minutes=10)).isoformat(timespec="seconds")
            event("upload", "error", f"Lỗi {c['title']}: {exc} (thử lại sau 10 phút)", "error", "upload")
        finally:
            self.progress = None
            self.state.save()
            if tmp and c["status"] not in ("uploading",):
                tmp.unlink(missing_ok=True)

    def merge(self, c: dict, paths: list) -> Path:
        """Ghép các đoạn thành 1 file, không encode lại. Giữ file tạm nếu upload dở để upload tiếp."""
        TMP_DIR.mkdir(parents=True, exist_ok=True)
        out = TMP_DIR / (Path(c["key"]).stem + "_merged.mp4")
        if out.exists() and out.stat().st_size > 0 and c.get("merged_ok"):
            return out
        need = c["size"] * 1.05
        free = shutil.disk_usage(TMP_DIR).free
        if free < need + 5 * 1024**3:
            raise RuntimeError(f"Không đủ chỗ trống để gộp: cần {fmt_bytes(need)}, còn {fmt_bytes(free)}")
        lst = TMP_DIR / (Path(c["key"]).stem + ".txt")
        lst.write_text("".join("file '" + str(p).replace("'", "'\\''") + "'\n" for p in paths))
        cmd = ["nice", "-n", "19", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
               "-i", str(lst), "-map", "0:v:0", "-map", "0:a?", "-c", "copy", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=6 * 3600)
        lst.unlink(missing_ok=True)
        if r.returncode != 0:
            out.unlink(missing_ok=True)
            raise RuntimeError("ffmpeg gộp lỗi: " + r.stderr.strip()[-300:])
        dur = probe_duration(out)
        if abs(dur - c["duration"]) > 2 + len(paths):
            out.unlink(missing_ok=True)
            raise RuntimeError(f"File gộp dài {fmt_dur(dur)}, khác tổng các đoạn {fmt_dur(c['duration'])}")
        c["merged_ok"] = True
        try:
            mst = probe_streams(out)
            c["merged_streams"] = mst
            mtxt = " · luồng: " + streams_text(mst)
        except (RuntimeError, OSError, subprocess.SubprocessError):
            mst, mtxt = None, ""
        event("clip", "merged", f"Đã gộp {len(paths)} đoạn: {c['title']} ({fmt_dur(dur)}, "
              f"{fmt_bytes(out.stat().st_size)}){mtxt}", "ok", "upload", streams=mst)
        return out

    def mark_uploaded(self, c: dict, vid: str):
        c.update(status="uploaded", video_id=vid, uploaded=now_iso(), session="", error="", retry_at="")
        tmp = TMP_DIR / (Path(c["key"]).stem + "_merged.mp4")
        tmp.unlink(missing_ok=True)
        c.pop("merged_ok", None)
        self.state.save()
        event("upload", "done", f"Đã upload {c['title']} → https://youtu.be/{vid}", "ok", "upload", video_id=vid)

    # ----- 3. kiểm tra YouTube xử lý xong chưa -----
    def check_status(self, cfg: dict):
        if cfg["dry_run"] or not self.yt.connected():
            return
        for c in list(self.state.clips().values()):
            if c["status"] != "uploaded":
                continue
            last = self._status_checked.get(c["key"], 0)
            if time.time() - last < 600:  # 10 phút/lần, mỗi lần 1 unit
                continue
            self._status_checked[c["key"]] = time.time()
            try:
                st = self.yt.video_status(cfg["client_id"], cfg["client_secret"], c["video_id"])
                self.state.spend(1)
            except YouTubeError as exc:
                event("upload", "status_error", f"Không xem được trạng thái {c['title']}: {exc}", "warn", "kiểm tra")
                continue
            if st.get("upload") == "processed":
                c["status"] = "processed"
                c["processed"] = now_iso()
                event("upload", "processed", f"YouTube đã xử lý xong {c['title']}", "ok", "kiểm tra")
            elif not st or st.get("upload") in ("failed", "rejected", "deleted"):
                c["status"] = "failed"
                c["error"] = f"YouTube: {st.get('upload', 'không còn video')} {st.get('reason', '')}".strip()
                event("upload", "failed", f"{c['title']}: {c['error']} — giữ nguyên clip trên thẻ", "error",
                      "kiểm tra")
            self.state.save()

    # ----- 4. xoá trên thẻ -----
    def delete_old(self, cfg: dict):
        if not cfg["delete_enabled"]:
            return
        since = date.fromisoformat(cfg["start_date"])
        cutoff = datetime.now() - timedelta(days=cfg["delete_after_days"])
        for c in list(self.state.clips().values()):
            if c["status"] != "processed" or not c.get("video_id"):
                continue
            shot = datetime.fromisoformat(c["shot"])
            if shot > cutoff or shot.date() < since:
                continue
            paths = self.locate(c)
            if not paths:
                continue
            if cfg["dry_run"]:
                if not c.get("dry_delete_noted"):
                    event("delete", "dry_run", f"[Chạy thử] Sẽ xoá trên thẻ: {c['title']} ({len(paths)} file)",
                          "info", "chạy thử")
                    c["dry_delete_noted"] = True
                    self.state.save()
                continue
            # kiểm tra lại lần cuối: video vẫn còn và đã xử lý xong
            try:
                st = self.yt.video_status(cfg["client_id"], cfg["client_secret"], c["video_id"])
                self.state.spend(1)
            except YouTubeError as exc:
                event("delete", "skip", f"Chưa xoá {c['title']}: không kiểm tra được YouTube ({exc})", "warn", "xoá")
                continue
            if st.get("upload") != "processed":
                event("delete", "skip", f"Không xoá {c['title']}: video trên YouTube không còn ở trạng thái processed",
                      "error", "xoá")
                c["status"] = "failed"
                self.state.save()
                continue
            removed = []
            for p in paths:
                parsed = clips.parse_name(p.name)
                if not parsed or parsed[0].date() < since:  # chốt chặn: chỉ xoá clip DJI từ ngày bắt đầu
                    continue
                for f in [p] + clips.Segment(p, parsed[0], parsed[1], 0).companions():
                    try:
                        f.unlink()
                        removed.append(f.name)
                    except OSError as exc:
                        event("delete", "error", f"Không xoá được {f.name}: {exc}", "error", "xoá")
            c["status"] = "deleted"
            c["deleted"] = now_iso()
            self.state.save()
            event("delete", "done", f"Đã xoá trên thẻ: {c['title']} ({len(removed)} file)", "ok", "xoá",
                  files=removed)

    # ----- cho giao diện -----
    def summary(self, cfg: dict) -> dict:
        items = sorted(self.state.clips().values(), key=lambda c: c["shot"], reverse=True)
        return {
            "phase": self.phase, "progress": self.progress, "last_scan": self.last_scan,
            "cards": [c.name for c in self.cards], "external_mounted": EXTERNAL_DIR.is_dir(),
            "quota_left": self.state.quota_left(cfg), "quota_note": self.quota_note,
            "clips": items[:200],
        }


# ---------------------------------------------------------------- web
class Handler(BaseHTTPRequestHandler):
    server_version = "AutomationTools/0.1.3"

    def log_message(self, fmt, *args):
        pass

    def _json(self, code: int, payload) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > 20_000:
            raise ValueError("Request quá lớn")
        data = json.loads(self.rfile.read(length) or b"{}") if length else {}
        if not isinstance(data, dict):
            raise ValueError("Dữ liệu không hợp lệ")
        return data

    def _static(self, name: str, ctype: str):
        try:
            body = (STATIC_DIR / name).read_bytes()
        except OSError:
            return self._json(404, {"error": "Không tìm thấy"})
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        qs = parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            return self._static("index.html", "text/html; charset=utf-8")
        if url.path == "/icon.svg":
            return self._static("icon.svg", "image/svg+xml")
        if url.path == "/api/state":
            cfg = load_config()
            return self._json(200, {
                "version": APP_VERSION, "config": public_config(cfg), "server_time": now_iso(),
                "google": {"connected": YT.connected(), **YT.account()},
                "youtube": WORKER.summary(cfg),
            })
        if url.path == "/api/events":
            arg = lambda k, d="": (qs.get(k) or [d])[0]  # noqa: E731
            try:
                limit = int(arg("limit", "200"))
            except ValueError:
                limit = 200
            return self._json(200, EVENTS.query(cats=[x for x in arg("cat").split(",") if x],
                                                levels=[x for x in arg("level").split(",") if x],
                                                day=arg("day"), q=arg("q")[:100], before=arg("before"), limit=limit))
        if url.path == "/api/events/export":
            body = EVENTS.export_jsonl()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson")
            self.send_header("Content-Disposition", 'attachment; filename="automation-tools-events.jsonl"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._json(404, {"error": "Không tìm thấy"})

    def do_POST(self):
        try:
            data = self._read_json()
            path = urlsplit(self.path).path
            if path == "/api/config":
                return self._json(200, {"config": public_config(save_config(data))})
            if path == "/api/scan":
                WORKER.wake.set()
                return self._json(200, {"ok": True})
            if path == "/api/stop":
                WORKER.stop_upload = True
                return self._json(200, {"ok": True})
            if path == "/api/auth/start":
                cfg = load_config()
                if not (cfg["client_id"] and cfg["client_secret"]):
                    raise ValueError("Nhập Client ID và Client secret trước")
                return self._json(200, {"url": YT.auth_url(cfg["client_id"])})
            if path == "/api/auth/finish":
                cfg = load_config()
                tok = YT.finish_auth(cfg["client_id"], cfg["client_secret"], str(data.get("url", "")))
                event("auth", "connected", f"Đã kết nối Google, kênh: {tok.get('channel') or '?'}", "ok", "bấm tay")
                return self._json(200, {"ok": True, "channel": tok.get("channel", "")})
            if path == "/api/auth/disconnect":
                YT.disconnect()
                event("auth", "disconnected", "Đã ngắt kết nối Google", "warn", "bấm tay")
                return self._json(200, {"ok": True})
            if path == "/api/clip":
                return self._clip_action(data)
            return self._json(404, {"error": "Không tìm thấy"})
        except (ValueError, YouTubeError) as exc:
            return self._json(400, {"error": str(exc)})

    def _clip_action(self, data: dict):
        key, action = str(data.get("key", "")), data.get("action")
        with WORKER.state.lock:
            c = WORKER.state.clips().get(key)
            if not c:
                raise ValueError("Không có clip này")
            if action == "skip" and c["status"] in ("pending", "failed"):
                c["status"] = "skipped"
                msg = f"Bỏ qua clip {c['title']} (không upload, không xoá)"
            elif action == "retry" and c["status"] in ("skipped", "failed"):
                c.update(status="pending", error="", retry_at="", session="", video_id="")
                msg = f"Đưa {c['title']} vào hàng chờ upload lại"
            else:
                raise ValueError("Không làm được với trạng thái hiện tại")
            WORKER.state.save()
        event("clip", action, msg, "info", "bấm tay")
        WORKER.wake.set()
        return self._json(200, {"ok": True})


def main():
    global EVENTS, WORKER, YT
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cfg = load_config()
    apply_timezone(cfg["timezone"])
    EVENTS = EventLog(EVENTS_FILE)
    YT = YouTube(TOKEN_FILE)
    WORKER = Worker(State(STATE_FILE), YT)
    mode = "chạy thử" if cfg["dry_run"] else "chạy thật"
    event("system", "app_start", f"Automation Tools {APP_VERSION} khởi động · {mode} · dò {EXTERNAL_DIR}", "info",
          "hệ thống")
    threading.Thread(target=WORKER.loop, daemon=True).start()
    port = int(os.environ.get("PORT", "8080"))
    print(f"Automation Tools chạy ở 0.0.0.0:{port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
