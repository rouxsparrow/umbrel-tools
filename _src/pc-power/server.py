#!/usr/bin/env python3
"""Umbrel Tools (trước là PC Power): bật/tắt một máy Windows trong mạng nhà từ Umbrel,
và tự chuyển phim đã tải (Radarr/Sonarr) từ Umbrel sang PC qua SSH.

Hai chế độ chạy (cùng một file, cùng một image):

  python server.py web     Giao diện web + API. Chạy sau app_proxy của Umbrel
                           (phải đăng nhập Umbrel mới vào được).
  python server.py waker   Helper chạy ở network_mode: host, chỉ làm một việc:
                           gửi magic packet Wake-on-LAN ra mạng LAN.
                           (Gói broadcast không lọt ra khỏi mạng Docker thường.)

Chỉ dùng thư viện chuẩn của Python. Cần `ssh` và `ssh-keygen` cho nút Tắt.
Cấu hình (MAC, IP, user SSH) lưu ở DATA_DIR/config.json, không nằm trong repo.
"""
import base64
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))  # eventlog.py nằm cạnh server.py
from eventlog import CATEGORIES, EventLog  # noqa: E402

APP_VERSION = "0.4.1"
DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
CONFIG_FILE = DATA_DIR / "config.json"
KEY_FILE = DATA_DIR / "id_ed25519"
KNOWN_HOSTS = DATA_DIR / "known_hosts"
STATIC_DIR = Path(__file__).resolve().parent / "static"

MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
USER_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
STATUS_PORTS = (3389, 445, 22)  # RDP, SMB, SSH: một cổng trả lời là PC đang bật

DOWNLOADS_DIR = Path(os.environ.get("DOWNLOADS_DIR", "/downloads"))
MOVE_LOG = DATA_DIR / "move-log.txt"     # log text của bản ≤ 0.3.x, chỉ đọc để nhập sang events.jsonl
EVENTS_FILE = DATA_DIR / "events.jsonl"
PC_STATE = DATA_DIR / "pc-state.json"    # trạng thái PC lần cuối thấy (để biết bật/tắt lúc nào)
WIN_PATH_RE = re.compile(r'^[A-Za-z]:\\[^"*?<>|:]*$')
TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

MOVE_STATE = DATA_DIR / "move-state.json"  # ngày chạy theo lịch gần nhất (giữ qua khởi động lại)

DEFAULT_CONFIG = {
    "name": "PC", "mac": "", "ip": "", "ssh_user": "", "ssh_port": 22,
    # Chuyển phim sang PC
    "move_enabled": False,         # công tắc tổng "Tự động chuyển"
    # Điều kiện (chọn nhiều, cái nào tới trước thì chạy):
    "move_on_schedule": True,      # theo lịch: mỗi move_every_days ngày, lúc move_time
    "move_every_days": 1,
    "move_time": "03:00",          # giờ của Umbrel
    "move_on_threshold": False,    # khi phim chờ chuyển vượt move_threshold_gb
    "move_threshold_gb": 50,
    "move_when_pc_on": False,      # khi thấy PC đang bật sẵn (không bật PC, không tắt PC)
    "move_min_age_min": 60,        # chỉ chuyển file đã nằm yên ít nhất chừng này phút
    "dest_movies": "D:\\Movies",
    "dest_shows": "D:\\Shows",
    # Hẹn giờ bật PC (tính năng riêng, ví dụ để Umbrel Backups ghi được vào share trên PC)
    "power_enabled": False,
    "power_on_time": "03:00",      # giờ của Umbrel
    "power_off_after_min": 65,     # tắt sau chừng này phút, tính từ giờ bật
    # Múi giờ cho mọi lịch và nhật ký. Rỗng = theo Umbrel (/etc/localtime, umbrelOS thường để UTC).
    "timezone": "Asia/Singapore",
}
POWER_STATE = DATA_DIR / "power-state.json"
_config_lock = threading.Lock()
EVENTS = None  # EventLog, khởi tạo trong main() (web)

# ---------- Múi giờ ----------
#
# umbrelOS để giờ hệ thống là UTC, nên trước 0.4.1 lịch "03:00" thực ra chạy 11:00 giờ Singapore.
# Giờ app đặt biến TZ cho cả process (cần gói tzdata trong image): datetime.now(), strftime... đều
# theo múi giờ đã chọn, nên mọi chỗ so "HH:MM" tự đúng. Mốc giờ lưu xuống file luôn kèm offset (+08:00).

SYSTEM_TZ = None  # múi giờ container lúc vừa khởi động (trước khi đặt TZ), để hiểu mốc giờ cũ không có offset


def valid_timezone(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except Exception:  # noqa: BLE001
        return False


def apply_timezone(name: str) -> None:
    """Đặt múi giờ cho cả process. Rỗng = theo Umbrel."""
    if name and valid_timezone(name):
        os.environ["TZ"] = name
    else:
        os.environ.pop("TZ", None)
    time.tzset()


def tz_label(name: str) -> str:
    off = datetime.now().astimezone().strftime("%z")
    return f"{name or 'theo Umbrel'} (UTC{off[:3]}:{off[3:]})"


def parse_aware(iso: str):
    """ISO → datetime có múi giờ. Chuỗi cũ không có offset thì hiểu theo SYSTEM_TZ."""
    try:
        dt = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=SYSTEM_TZ) if SYSTEM_TZ else dt.astimezone()
    return dt.astimezone()


def event(cat: str, action: str, msg: str, level: str = "info", source: str = "", at: datetime = None,
          **details) -> None:
    """Ghi một sự kiện vào nhật ký (bỏ qua nếu chưa khởi tạo, ví dụ ở chế độ waker)."""
    if EVENTS is not None:
        EVENTS.add(cat, action, msg, level=level, source=source, at=at, **details)
    else:
        print(f"[{cat}] {msg}", flush=True)


# ---------- Wake-on-LAN ----------

def magic_packet(mac: str) -> bytes:
    hex_mac = mac.replace("-", "").replace(":", "")
    return b"\xff" * 6 + bytes.fromhex(hex_mac) * 16


def send_magic_packet(mac: str, broadcast: str = "255.255.255.255") -> None:
    packet = magic_packet(mac)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for port in (9, 7):
            s.sendto(packet, (broadcast, port))


# ---------- Config ----------

def load_config() -> dict:
    with _config_lock:
        cfg = dict(DEFAULT_CONFIG)
        if CONFIG_FILE.exists():
            try:
                saved = json.loads(CONFIG_FILE.read_text())
                cfg.update(saved)
                # bản 0.2.0 chưa có move_on_threshold: ngưỡng > 0 nghĩa là đang bật
                if "move_on_threshold" not in saved and saved.get("move_threshold_gb"):
                    cfg["move_on_threshold"] = True
                if not cfg["move_threshold_gb"]:  # 0.2.0 dùng 0 = tắt
                    cfg["move_threshold_gb"] = DEFAULT_CONFIG["move_threshold_gb"]
            except (OSError, ValueError):
                pass
        return cfg


def validate_config(data: dict) -> dict:
    cfg = load_config()
    errors = []
    name = str(data.get("name", cfg["name"])).strip()[:40] or "PC"
    mac = str(data.get("mac", "")).strip()
    ip = str(data.get("ip", "")).strip()
    user = str(data.get("ssh_user", "")).strip()
    try:
        port = int(data.get("ssh_port", 22))
    except (TypeError, ValueError):
        port = -1
    if mac and not MAC_RE.match(mac):
        errors.append("MAC không hợp lệ (ví dụ: AA-BB-CC-DD-EE-FF)")
    if ip:
        try:
            ipaddress.IPv4Address(ip)
        except ValueError:
            errors.append("IP không hợp lệ (ví dụ: 192.168.0.20)")
    if user and not USER_RE.match(user):
        errors.append("Tên user SSH chỉ gồm chữ, số, dấu chấm, gạch dưới, gạch ngang")
    if not 1 <= port <= 65535:
        errors.append("Cổng SSH phải từ 1 đến 65535")
    tz = str(data.get("timezone", cfg["timezone"])).strip()
    if tz and not valid_timezone(tz):
        errors.append("Múi giờ không hợp lệ (ví dụ: Asia/Singapore, Asia/Ho_Chi_Minh, UTC)")
    if errors:
        raise ValueError("; ".join(errors))
    return {"name": name, "mac": mac.upper(), "ip": ip, "ssh_user": user, "ssh_port": port, "timezone": tz}


def validate_move_config(data: dict) -> dict:
    errors = []
    def flag(key):
        v = data.get(key, DEFAULT_CONFIG[key])
        return v if isinstance(v, bool) else str(v).lower() in ("1", "true", "on", "yes")

    out = {k: flag(k) for k in ("move_enabled", "move_on_schedule", "move_on_threshold", "move_when_pc_on")}
    t = str(data.get("move_time", "03:00")).strip()
    if not TIME_RE.match(t):
        errors.append("Giờ chạy phải dạng HH:MM, ví dụ 03:00")
    out["move_time"] = t
    for key, label, lo, hi in (("move_every_days", "Số ngày", 1, 365),
                               ("move_threshold_gb", "Ngưỡng GB", 1, 100000),
                               ("move_min_age_min", "Số phút chờ", 5, 10080)):
        try:
            out[key] = int(data.get(key, DEFAULT_CONFIG[key]))
            if not lo <= out[key] <= hi:
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f"{label} phải là số từ {lo} đến {hi}")
    for key, label in (("dest_movies", "Thư mục phim lẻ"), ("dest_shows", "Thư mục phim bộ")):
        v = str(data.get(key, "")).strip().replace("/", "\\").rstrip("\\")
        if len(v) == 2:  # "D:" -> "D:\"
            v += "\\"
        if not WIN_PATH_RE.match(v) or ".." in v.split("\\"):
            errors.append(f"{label} phải là đường dẫn Windows, ví dụ D:\\Movies")
        out[key] = v
    if out["move_enabled"] and not (out["move_on_schedule"] or out["move_on_threshold"] or out["move_when_pc_on"]):
        errors.append("Bật Tự động chuyển thì phải chọn ít nhất một điều kiện")
    if errors:
        raise ValueError("; ".join(errors))
    return out


def validate_power_config(data: dict) -> dict:
    errors = []
    v = data.get("power_enabled", False)
    out = {"power_enabled": v if isinstance(v, bool) else str(v).lower() in ("1", "true", "on", "yes")}
    t = str(data.get("power_on_time", "03:00")).strip()
    if not TIME_RE.match(t):
        errors.append("Giờ bật phải dạng HH:MM, ví dụ 03:00")
    out["power_on_time"] = t
    try:
        out["power_off_after_min"] = int(data.get("power_off_after_min", 65))
        if not 5 <= out["power_off_after_min"] <= 1440:
            raise ValueError
    except (TypeError, ValueError):
        errors.append("Số phút trước khi tắt phải từ 5 đến 1440")
    if errors:
        raise ValueError("; ".join(errors))
    return out


def save_config(cfg: dict) -> dict:
    """Gộp các khóa mới vào cấu hình hiện có rồi ghi file."""
    merged = load_config()
    merged.update(cfg)
    with _config_lock:
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(merged, indent=2))
        tmp.replace(CONFIG_FILE)
    return merged


# ---------- SSH ----------

def ensure_key() -> None:
    if KEY_FILE.exists():
        return
    subprocess.run(
        ["ssh-keygen", "-t", "ed25519", "-N", "", "-C", "umbrel-pc-power", "-f", str(KEY_FILE)],
        check=True, capture_output=True,
    )


def public_key() -> str:
    pub = KEY_FILE.with_suffix(".pub")
    return pub.read_text().strip() if pub.exists() else ""


def ssh_opts() -> list:
    return [
        "-i", str(KEY_FILE),
        "-o", "BatchMode=yes",
        "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", f"UserKnownHostsFile={KNOWN_HOSTS}",
        "-o", "ConnectTimeout=5",
        "-o", "ServerAliveInterval=15",
    ]


def run_ssh(cfg: dict, command: str, timeout: int = 15) -> subprocess.CompletedProcess:
    if not (cfg["ip"] and cfg["ssh_user"]):
        raise ValueError("Chưa nhập IP và user SSH trong Cài đặt")
    return subprocess.run(
        ["ssh", *ssh_opts(), "-p", str(cfg["ssh_port"]), f"{cfg['ssh_user']}@{cfg['ip']}", command],
        capture_output=True, text=True, timeout=timeout,
    )


def ssh_error_message(result: subprocess.CompletedProcess) -> str:
    err = (result.stderr or result.stdout or "").strip()
    if "CLIXML" in err:  # lỗi PowerShell dạng XML: chỉ lấy các dòng Error
        lines = re.findall(r'<S S="Error">(.*?)</S>', err)
        err = " ".join(x.replace("_x000D__x000A_", " ").strip() for x in lines).strip() or err
    if "Permission denied" in err:
        return "PC từ chối key. Kiểm tra đã dán public key vào administrators_authorized_keys chưa."
    if "Connection refused" in err:
        return "PC không mở cổng SSH. Kiểm tra dịch vụ sshd và firewall."
    if "timed out" in err or "No route" in err:
        return "Không kết nối được PC (đang tắt hoặc sai IP)."
    if "REMOTE HOST IDENTIFICATION HAS CHANGED" in err:
        return "Key của PC đã đổi (cài lại Windows/OpenSSH?). Bấm 'Quên key của PC' rồi thử lại."
    return err[-300:] or f"Lỗi SSH (mã {result.returncode})"


# ---------- Status ----------

def is_online(ip: str) -> bool:
    if not ip:
        return False
    for port in STATUS_PORTS:
        try:
            with socket.create_connection((ip, port), timeout=0.6):
                return True
        except OSError:
            continue
    return False


def fmt_duration(seconds: float) -> str:
    m = int(seconds // 60)
    if m < 1:
        return f"{int(seconds)} giây"
    if m < 60:
        return f"{m} phút"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{h} giờ {m:02d} phút" if m else f"{h} giờ"
    return f"{h // 24} ngày {h % 24} giờ"


# ---------- Lệnh bật/tắt (mọi đường đều đi qua đây để có log) ----------

def power_on(cfg: dict, source: str, **details) -> None:
    if not cfg["mac"]:
        event("power", "wake_failed", "Không gửi được lệnh bật: chưa nhập MAC", "error", source)
        raise ValueError("Chưa nhập MAC trong Cài đặt")
    try:
        wake(cfg["mac"])
    except Exception as exc:  # noqa: BLE001
        event("power", "wake_failed", f"Gửi lệnh bật thất bại: {exc}", "error", source, **details)
        raise
    if WATCHER is not None:
        WATCHER.note_command("wake", source)
    event("power", "wake_sent", "Gửi lệnh bật (Wake-on-LAN)", "info", source, **details)


def power_off(cfg: dict, source: str, delay: int = 0, **details) -> subprocess.CompletedProcess:
    """Gửi `shutdown /s /t delay` qua SSH, ghi log cả khi thành công lẫn thất bại."""
    try:
        r = run_ssh(cfg, f"shutdown /s /t {int(delay)}", timeout=20)
    except subprocess.TimeoutExpired:
        event("power", "shutdown_failed", "Lệnh tắt thất bại: SSH quá thời gian chờ", "error", source, **details)
        raise
    except ValueError as exc:
        event("power", "shutdown_failed", f"Lệnh tắt thất bại: {exc}", "error", source, **details)
        raise
    if r.returncode == 0:
        if WATCHER is not None:
            WATCHER.note_command("shutdown", source)
        event("power", "shutdown_sent", "Gửi lệnh tắt" + (f" (tắt sau {delay} giây)" if delay else ""),
              "info", source, **details)
    else:
        event("power", "shutdown_failed", "Lệnh tắt thất bại: " + ssh_error_message(r), "error", source, **details)
    return r


# ---------- Theo dõi PC lên/xuống ----------
#
# Cứ INTERVAL giây dò PC một lần. Trạng thái phải giống nhau CONFIRM lần liên tiếp mới coi là đổi
# (tránh chập chờn), nhưng thời điểm ghi là lúc thấy khác lần đầu. Nhờ vậy log có đúng giờ PC
# bật/tắt kể cả khi anh bấm nút nguồn, Windows tự tắt/ngủ, hay mất điện. Nguồn (source) của sự
# kiện là lệnh gửi gần nhất trong 10 phút (bấm tay / hẹn giờ / chuyển phim), không có thì "bên ngoài app".

class PcWatcher:
    INTERVAL = 20
    CONFIRM = 2
    CAUSE_WINDOW = 600

    def __init__(self):
        self.lock = threading.Lock()
        self.online = None      # None = chưa biết
        self.since = ""         # ISO, từ lúc nào ở trạng thái hiện tại
        self.ip = ""
        self._pending = None    # trạng thái mới đang chờ xác nhận
        self._pending_n = 0
        self._pending_at = None
        self.last_cmd = {}
        try:
            st = json.loads(PC_STATE.read_text())
            self.online, self.since, self.ip = st.get("online"), st.get("since", ""), st.get("ip", "")
        except (OSError, ValueError):
            pass
        since = parse_aware(self.since) if self.since else None  # bản 0.4.0 lưu không có offset
        self.since = since.isoformat(timespec="seconds") if since else ""

    def note_command(self, kind: str, source: str) -> None:
        self.last_cmd = {"kind": kind, "source": source, "ts": time.time()}

    def _save(self) -> None:
        try:
            PC_STATE.write_text(json.dumps({"online": self.online, "since": self.since, "ip": self.ip}))
        except OSError:
            pass

    def _cause(self, up: bool) -> str:
        c = self.last_cmd
        if c and c["kind"] == ("wake" if up else "shutdown") and time.time() - c["ts"] < self.CAUSE_WINDOW:
            return c["source"]
        return "bên ngoài app"

    def _transition(self, online: bool, at: datetime, at_start: bool = False) -> None:
        prev = self.since
        dur_s = None
        prev_dt = parse_aware(prev) if prev else None
        if prev_dt:
            dur_s = max(0, int((at - prev_dt).total_seconds()))
        dur = fmt_duration(dur_s) if dur_s is not None else ""
        if online:
            msg = "PC đã bật" + (f" (trước đó tắt {dur})" if dur else "")
        else:
            msg = "PC đã tắt" + (f" (đã chạy {dur})" if dur else "")
        if at_start:
            msg += " · phát hiện lúc app khởi động, giờ thật có thể sớm hơn"
        event("power", "pc_up" if online else "pc_down", msg, "ok" if online else "info",
              "không rõ" if at_start else self._cause(online),
              at=at, previous_since=prev or None, duration_s=dur_s)
        self.online, self.since = online, at.isoformat(timespec="seconds")
        self._save()

    def check(self, at_start: bool = False) -> None:
        cfg = load_config()
        if not cfg["ip"]:
            return
        cur = is_online(cfg["ip"])
        now = datetime.now().astimezone()
        with self.lock:
            if self.online is None or self.ip != cfg["ip"]:
                self.online, self.since, self.ip = cur, now.isoformat(timespec="seconds"), cfg["ip"]
                self._pending = None
                self._save()
                event("power", "watch_start", f"Bắt đầu theo dõi {cfg['ip']}: PC đang {'bật' if cur else 'tắt'}",
                      "info", "hệ thống")
                return
            if cur == self.online:
                self._pending = None
                return
            if at_start:
                self._transition(cur, now, at_start=True)
                return
            if self._pending != cur:
                self._pending, self._pending_n, self._pending_at = cur, 1, now
            else:
                self._pending_n += 1
            if self._pending_n >= self.CONFIRM:
                self._transition(cur, self._pending_at)
                self._pending = None

    def status(self) -> dict:
        return {"online": self.online, "since": self.since}

    def loop(self) -> None:
        try:
            self.check(at_start=True)
        except Exception as exc:  # noqa: BLE001
            print("[watch]", exc, flush=True)
        while True:
            time.sleep(self.INTERVAL)
            try:
                self.check()
            except Exception as exc:  # noqa: BLE001
                print("[watch]", exc, flush=True)


# ---------- Chuyển phim sang PC ----------
#
# Mỗi lần chạy:
#   1. Gom các file trong DOWNLOADS_DIR/movies và /shows đã nằm yên >= move_min_age_min phút.
#   2. PC đang tắt thì Wake-on-LAN rồi đợi SSH (tối đa ~4 phút).
#   3. Tạo thư mục trên PC (PowerShell, đường dẫn gửi dạng base64 nên tên có dấu/khoảng trắng
#      /ngoặc vuông không bị shell hiểu sai), rồi scp từng file (giao thức SFTP, không qua shell).
#   4. Hỏi lại kích thước từng file trên PC; khớp thì mới xoá bản trên Umbrel.
#   5. Chỉ tắt PC nếu lúc bắt đầu PC đang tắt.

SKIP_SUFFIXES = (".part", ".partial", ".partial~", ".!qb", ".tmp")


class Mover:
    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.phase = ""
        self.last_run = None        # {"started", "finished", "ok", "summary"}
        self.last_auto_try = 0.0    # chống chạy lại liên tục (ngưỡng GB / PC đang bật)
        self.last_scheduled = ""    # "YYYY-MM-DD" lần chạy theo lịch gần nhất
        try:
            self.last_scheduled = json.loads(MOVE_STATE.read_text()).get("last_scheduled", "")
        except (OSError, ValueError):
            pass
        self.reason = ""

    # ----- log -----
    def log(self, text: str, level: str = "info", action: str = "step", **details) -> None:
        event("move", action, text, level, self.reason, **details)

    # ----- tìm file -----
    @staticmethod
    def sources(cfg: dict) -> list:
        return [(DOWNLOADS_DIR / "movies", cfg["dest_movies"]),
                (DOWNLOADS_DIR / "shows", cfg["dest_shows"])]

    def pending(self, cfg: dict) -> list:
        """[(local Path, win dest dir, rel parts, size)] cho các file đủ cũ."""
        cutoff = time.time() - cfg["move_min_age_min"] * 60
        out = []
        for src, dest in self.sources(cfg):
            if not src.is_dir():
                continue
            for root, dirs, files in os.walk(src):
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for name in files:
                    if name.startswith(".") or name.lower().endswith(SKIP_SUFFIXES):
                        continue
                    p = Path(root) / name
                    try:
                        st = p.stat()
                    except OSError:
                        continue
                    if st.st_mtime > cutoff:
                        continue
                    out.append((p, dest, p.relative_to(src).parts, st.st_size))
        return out

    def summary(self, cfg: dict) -> dict:
        files = self.pending(cfg)
        return {"count": len(files), "bytes": sum(f[3] for f in files)}

    # ----- PowerShell trên PC -----
    @staticmethod
    def _ps(cfg: dict, script: str, timeout: int = 60) -> subprocess.CompletedProcess:
        enc = base64.b64encode(script.encode("utf-16-le")).decode()
        return run_ssh(cfg, f"powershell -NoProfile -NonInteractive -EncodedCommand {enc}", timeout=timeout)

    @staticmethod
    def _b64_list(paths: list) -> str:
        return ",".join("'%s'" % base64.b64encode(p.encode("utf-8")).decode() for p in paths)

    @staticmethod
    def _chunks(paths: list, limit: int = 1400) -> list:
        # cmd.exe giới hạn dòng lệnh ~8191 ký tự; base64 UTF-16 phình ~2.7 lần
        chunks, cur, size = [], [], 0
        for p in paths:
            n = len(p.encode("utf-8")) * 4 // 3 + 4
            if cur and size + n > limit:
                chunks.append(cur)
                cur, size = [], 0
            cur.append(p)
            size += n
        if cur:
            chunks.append(cur)
        return chunks

    _DECODE = "%{[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($_))}"

    def remote_mkdirs(self, cfg: dict, dirs: list) -> None:
        for chunk in self._chunks(sorted(set(dirs))):
            script = ("$ErrorActionPreference='Stop';"
                      f"@({self._b64_list(chunk)}) | {self._DECODE} | "
                      "%{ [void][IO.Directory]::CreateDirectory($_) };'OK'")
            r = self._ps(cfg, script)
            if r.returncode != 0 or "OK" not in r.stdout:
                raise RuntimeError("Không tạo được thư mục trên PC: " + ssh_error_message(r))

    def remote_sizes(self, cfg: dict, paths: list) -> dict:
        sizes = {}
        for chunk in self._chunks(paths):
            script = (f"@({self._b64_list(chunk)}) | {self._DECODE} | "
                      "%{ $f = New-Object IO.FileInfo $_; if ($f.Exists) { $f.Length } else { -1 } }")
            r = self._ps(cfg, script)
            nums = [int(x) for x in r.stdout.split() if x.lstrip("-").isdigit()]
            if r.returncode != 0 or len(nums) != len(chunk):
                raise RuntimeError("Không đọc được kích thước file trên PC: " + ssh_error_message(r))
            sizes.update(zip(chunk, nums))
        return sizes

    @staticmethod
    def win_join(root: str, parts) -> str:
        return root.rstrip("\\") + "\\" + "\\".join(parts)

    def scp(self, cfg: dict, local: Path, win_path: str) -> subprocess.CompletedProcess:
        # "/D:/Movies/..." là cách sftp-server của Windows OpenSSH nhận ổ đĩa
        remote = "/" + win_path.replace("\\", "/")
        return subprocess.run(
            ["scp", "-s", "-q", *ssh_opts(), "-P", str(cfg["ssh_port"]),
             str(local), f"{cfg['ssh_user']}@{cfg['ip']}:{remote}"],
            capture_output=True, text=True, timeout=6 * 3600,
        )

    # ----- PC bật/tắt -----
    def ensure_pc_on(self, cfg: dict) -> bool:
        """Trả về True nếu PC đang bật sẵn từ trước."""
        if run_ssh(cfg, "hostname", timeout=15).returncode == 0:
            return True
        if not cfg["mac"]:
            raise RuntimeError("PC đang tắt và chưa nhập MAC để bật")
        self.phase = "Đang bật PC"
        self.log("PC đang tắt → bật PC để chuyển")
        power_on(cfg, "chuyển phim")
        t0 = time.time()
        deadline = t0 + 240
        while time.time() < deadline:
            time.sleep(10)
            try:
                if run_ssh(cfg, "hostname", timeout=15).returncode == 0:
                    self.log(f"PC đã lên, SSH ok sau {int(time.time() - t0)} giây", "ok", "pc_ready")
                    time.sleep(20)  # cho Windows khởi động xong dịch vụ
                    return False
            except subprocess.TimeoutExpired:
                pass
        raise RuntimeError("Đã gửi lệnh bật nhưng sau 4 phút PC vẫn chưa nhận SSH")

    # ----- chạy -----
    def start(self, reason: str) -> bool:
        if not self.lock.acquire(blocking=False):
            return False
        self.running = True
        self.reason = reason
        threading.Thread(target=self._run, args=(reason,), daemon=True).start()
        return True

    def _run(self, reason: str) -> None:
        started = datetime.now()
        ok, summary, was_on = False, "", True
        try:
            cfg = load_config()
            if not (cfg["ip"] and cfg["ssh_user"]):
                raise RuntimeError("Chưa nhập IP và user SSH trong Cài đặt")
            files = self.pending(cfg)
            self.log(f"Bắt đầu chuyển: {len(files)} file, {fmt_bytes(sum(f[3] for f in files))}",
                     action="move_start", files=len(files), bytes=sum(f[3] for f in files))
            if not files:
                ok, summary = True, "Không có file nào cần chuyển"
                self.log(summary, "ok", "move_done", moved=0)
                return
            was_on = self.ensure_pc_on(cfg)

            self.phase = "Đang tạo thư mục trên PC"
            plan = [(p, self.win_join(dest, parts), size) for p, dest, parts, size in files]
            self.remote_mkdirs(cfg, [w.rsplit("\\", 1)[0] for _, w, _ in plan])

            moved, moved_bytes, failed = 0, 0, 0
            for i, (local, win, size) in enumerate(plan, 1):
                self.phase = f"Đang chuyển {i}/{len(plan)}: {local.name}"
                t0 = time.time()
                r = self.scp(cfg, local, win)
                secs = max(time.time() - t0, 0.001)
                if r.returncode != 0:
                    failed += 1
                    self.log(f"✗ {local.name}: lỗi scp: {ssh_error_message(r)}", "error", "file_failed",
                             dest=win, bytes=size)
                    continue
                remote = self.remote_sizes(cfg, [win]).get(win, -1)
                try:
                    local_size = local.stat().st_size
                except OSError:
                    local_size = -2
                if remote != local_size:
                    failed += 1
                    self.log(f"✗ {local.name}: kích thước không khớp (Umbrel {local_size}, PC {remote}), "
                             "giữ lại bản trên Umbrel", "error", "file_failed", dest=win, bytes=size)
                    continue
                local.unlink()
                moved += 1
                moved_bytes += size
                self.log(f"✓ {win} ({fmt_bytes(size)}, {fmt_duration(secs)}, {fmt_bytes(size / secs)}/s)",
                         "ok", "file_moved", dest=win, bytes=size, seconds=round(secs, 1))
            self._prune_empty_dirs(cfg)
            ok = failed == 0
            summary = f"Đã chuyển {moved} file ({fmt_bytes(moved_bytes)})" + (f", lỗi {failed} file" if failed else "")
            self.log(summary, "ok" if ok else "warn", "move_done", moved=moved, failed=failed, bytes=moved_bytes,
                     seconds=int((datetime.now() - started).total_seconds()))
        except subprocess.TimeoutExpired:
            summary = "SSH/scp quá thời gian chờ"
            self.log("✗ " + summary, "error", "move_failed")
        except Exception as exc:  # noqa: BLE001
            summary = str(exc)
            self.log("✗ " + summary, "error", "move_failed")
        finally:
            try:
                if not was_on and POWER is not None and POWER.off_at:
                    self.log("PC đang trong khung hẹn giờ bật → để hẹn giờ tự tắt")
                elif not was_on:
                    self.phase = "Đang tắt PC"
                    r = power_off(load_config(), "chuyển phim", delay=60)
                    if r.returncode == 0:
                        self.log("Lúc đầu PC tắt → đã ra lệnh tắt lại (sau 60 giây)")
                elif reason != "bấm tay":
                    self.log("PC đang bật sẵn từ trước → để nguyên, không tắt")
            except Exception as exc:  # noqa: BLE001
                self.log(f"✗ Lỗi khi tắt PC: {exc}", "error", "move_failed")
            self.last_run = {"started": started.isoformat(timespec="seconds"),
                             "finished": datetime.now().isoformat(timespec="seconds"),
                             "ok": ok, "summary": summary}
            self.phase = ""
            self.running = False
            self.lock.release()

    @staticmethod
    def _prune_empty_dirs(cfg: dict) -> None:
        """Xoá thư mục rỗng bên trong movies/ và shows/ (giữ lại chính 2 thư mục gốc)."""
        for src, _ in Mover.sources(cfg):
            if not src.is_dir():
                continue
            for root, dirs, files in os.walk(src, topdown=False):
                if Path(root) == src:
                    continue
                try:
                    if not any(Path(root).iterdir()):
                        Path(root).rmdir()
                except OSError:
                    pass

    # ----- lịch -----
    def schedule_due(self, cfg: dict, now: datetime) -> bool:
        if now.strftime("%H:%M") != cfg["move_time"]:
            return False
        today = now.date()
        if not self.last_scheduled:
            return True
        try:
            last = datetime.strptime(self.last_scheduled, "%Y-%m-%d").date()
        except ValueError:
            return True
        return (today - last).days >= cfg["move_every_days"]

    def next_schedule(self, cfg: dict) -> str:
        """Lần chạy theo lịch kế tiếp, dạng 'dd/mm HH:MM' (để hiện trên UI)."""
        now = datetime.now()
        hh, mm = map(int, cfg["move_time"].split(":"))
        cand = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if cand <= now:  # giờ hôm nay đã qua -> ngày mai
            cand = datetime.fromordinal(cand.toordinal() + 1).replace(hour=hh, minute=mm)
        if self.last_scheduled:
            try:
                last = datetime.strptime(self.last_scheduled, "%Y-%m-%d")
                earliest = datetime.fromordinal(last.toordinal() + cfg["move_every_days"]).replace(hour=hh, minute=mm)
                cand = max(cand, earliest)
            except ValueError:
                pass
        return cand.strftime("%d/%m %H:%M")

    def scheduler(self) -> None:
        while True:
            time.sleep(30)
            try:
                cfg = load_config()
                if not cfg["move_enabled"] or self.running:
                    continue
                now = datetime.now()
                if cfg["move_on_schedule"] and self.schedule_due(cfg, now):
                    self.last_scheduled = now.strftime("%Y-%m-%d")
                    try:
                        MOVE_STATE.write_text(json.dumps({"last_scheduled": self.last_scheduled}))
                    except OSError:
                        pass
                    every = cfg["move_every_days"]
                    self.start(f"theo lịch {cfg['move_time']}" + (f", mỗi {every} ngày" if every > 1 else ""))
                    continue
                # Hai điều kiện dưới chỉ chạy khi có file chờ, và cách lần thử trước ít nhất 1 giờ
                if time.time() - self.last_auto_try < 3600:
                    continue
                if not (cfg["move_on_threshold"] or cfg["move_when_pc_on"]):
                    continue
                pend = self.summary(cfg)
                if not pend["count"]:
                    continue
                if cfg["move_on_threshold"] and pend["bytes"] >= cfg["move_threshold_gb"] * 1024 ** 3:
                    self.last_auto_try = time.time()
                    self.start(f"vượt ngưỡng {cfg['move_threshold_gb']} GB")
                elif cfg["move_when_pc_on"] and is_online(cfg["ip"]):
                    self.last_auto_try = time.time()
                    self.start("PC đang bật sẵn")
            except Exception as exc:  # noqa: BLE001
                event("move", "scheduler_error", f"Lỗi bộ lập lịch chuyển phim: {exc}", "error", "hệ thống")
                time.sleep(300)  # tránh ghi lỗi lặp lại mỗi 30 giây


def fmt_bytes(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n} B"


# ---------- Hẹn giờ bật PC ----------
#
# Mỗi ngày lúc power_on_time:
#   - PC đang bật sẵn → để nguyên, không hẹn tắt (anh đang dùng).
#   - PC đang tắt → Wake-on-LAN, hẹn tắt lúc power_on_time + power_off_after_min.
# Tới giờ tắt:
#   - Đang chuyển phim → đợi chuyển xong rồi mới tắt.
#   - Có người đang đăng nhập dùng PC (query user báo Active) → không tắt.
#   - SSH lỗi → thử lại sau 2 phút, tối đa 3 lần.
# Giờ tắt lưu trong power-state.json nên app khởi động lại vẫn nhớ.

class PowerScheduler:
    OFF_RETRIES = 3

    def __init__(self, mover: "Mover"):
        self.mover = mover
        self.busy = False
        self.last_date = ""     # "YYYY-MM-DD" lần bật theo hẹn giờ gần nhất
        self.off_at = 0.0       # epoch giây; 0 = không có lệnh tắt đang chờ
        self.off_tries = 0
        self._waiting_logged = False
        try:
            st = json.loads(POWER_STATE.read_text())
            self.last_date = st.get("last_date", "")
            self.off_at = float(st.get("off_at") or 0)
        except (OSError, ValueError):
            pass

    def _save(self) -> None:
        try:
            POWER_STATE.write_text(json.dumps({"last_date": self.last_date, "off_at": self.off_at}))
        except OSError:
            pass

    def log(self, text: str, level: str = "", action: str = "step", **details) -> None:
        if not level:
            level = "error" if text.startswith("✗") else "info"
        event("schedule", action, text, level, "hẹn giờ", **details)

    def cancel(self, why: str) -> None:
        if self.off_at:
            self.off_at = 0.0
            self._save()
            self.log(f"Huỷ lệnh tắt đang chờ ({why})")

    def next_on(self, cfg: dict) -> str:
        now = datetime.now()
        hh, mm = map(int, cfg["power_on_time"].split(":"))
        cand = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if cand <= now or self.last_date == now.strftime("%Y-%m-%d"):  # hôm nay đã qua giờ hoặc đã bật rồi
            cand = datetime.fromordinal(cand.toordinal() + 1).replace(hour=hh, minute=mm)
        return cand.strftime("%d/%m %H:%M")

    def status(self, cfg: dict) -> dict:
        return {
            "busy": self.busy,
            "next_on": self.next_on(cfg) if cfg["power_enabled"] else None,
            "off_at": datetime.fromtimestamp(self.off_at).strftime("%d/%m %H:%M") if self.off_at else None,
        }

    # ----- vòng lặp -----
    def loop(self) -> None:
        while True:
            time.sleep(20)
            try:
                self.tick(datetime.now())
            except Exception as exc:  # noqa: BLE001
                event("schedule", "scheduler_error", f"Lỗi bộ hẹn giờ: {exc}", "error", "hệ thống")
                time.sleep(300)

    def tick(self, now: datetime) -> None:
        if self.busy:
            return
        cfg = load_config()
        today = now.strftime("%Y-%m-%d")
        if cfg["power_enabled"] and now.strftime("%H:%M") == cfg["power_on_time"] and self.last_date != today:
            self.last_date = today
            self._save()
            self.busy = True
            threading.Thread(target=self._wake_job, args=(cfg, now.timestamp()), daemon=True).start()
            return
        if self.off_at and now.timestamp() >= self.off_at:
            if self.mover.running:
                if not self._waiting_logged:
                    self.log("Tới giờ tắt nhưng đang chuyển phim → đợi chuyển xong rồi tắt")
                    self._waiting_logged = True
                return
            self.busy = True
            threading.Thread(target=self._off_job, daemon=True).start()

    # ----- bật -----
    def _wake_job(self, cfg: dict, started: float) -> None:
        try:
            if not cfg["mac"] or not cfg["ip"]:
                self.log("✗ Tới giờ bật nhưng chưa nhập MAC/IP trong Cài đặt")
                return
            if is_online(cfg["ip"]):
                self.log(f"Tới giờ bật ({cfg['power_on_time']}) nhưng PC đang bật sẵn → để nguyên, không hẹn tắt")
                return
            self.off_at = started + cfg["power_off_after_min"] * 60
            self.off_tries = 0
            self._waiting_logged = False
            self._save()
            off_txt = datetime.fromtimestamp(self.off_at).strftime("%H:%M")
            self.log(f"Tới giờ bật ({cfg['power_on_time']}) → bật PC, sẽ tắt lúc {off_txt}", action="wake_due",
                     off_at=datetime.fromtimestamp(self.off_at).isoformat(timespec="seconds"))
            power_on(cfg, "hẹn giờ")
            t0 = time.time()
            deadline = t0 + 240
            while time.time() < deadline:
                time.sleep(10)
                if is_online(cfg["ip"]):
                    self.log(f"PC đã lên sau {int(time.time() - t0)} giây", "ok", "pc_ready")
                    return
            self.log("✗ Sau 4 phút vẫn chưa thấy PC lên (lịch tắt vẫn giữ)", action="wake_timeout")
        except Exception as exc:  # noqa: BLE001
            self.log(f"✗ Lỗi khi bật PC: {exc}")
        finally:
            self.busy = False

    # ----- tắt -----
    def _off_job(self) -> None:
        done = True
        try:
            cfg = load_config()
            if not is_online(cfg["ip"]):
                self.log("Tới giờ tắt: PC đã tắt sẵn")
                return
            if not cfg["ssh_user"]:
                self.log("✗ Tới giờ tắt nhưng chưa nhập user SSH, không tắt được")
                return
            q = run_ssh(cfg, "query user", timeout=20)
            if re.search(r"\bActive\b", q.stdout or ""):
                self.log("Tới giờ tắt nhưng có người đang đăng nhập dùng PC → để nguyên, không tắt", "warn",
                         "off_skipped_active")
                return
            r = power_off(cfg, "hẹn giờ", delay=60)
            if r.returncode == 0:
                self.log("Tới giờ tắt → đã ra lệnh tắt PC (sau 60 giây)", "ok", "off_sent")
                return
            raise RuntimeError(ssh_error_message(r))
        except Exception as exc:  # noqa: BLE001
            msg = "SSH quá thời gian chờ" if isinstance(exc, subprocess.TimeoutExpired) else str(exc)
            self.off_tries += 1
            if self.off_tries < self.OFF_RETRIES:
                done = False
                self.off_at = time.time() + 120
                self._save()
                self.log(f"✗ Không tắt được PC: {msg} → thử lại sau 2 phút")
            else:
                self.log(f"✗ Không tắt được PC sau {self.OFF_RETRIES} lần: {msg}")
        finally:
            if done:
                self.off_at = 0.0
                self.off_tries = 0
                self._waiting_logged = False
                self._save()
            self.busy = False


MOVER = None  # khởi tạo trong main() (web)
POWER = None
WATCHER = None

CONFIG_SECTIONS = {"/api/config": "Cài đặt PC", "/api/move/config": "Cài đặt chuyển phim",
                   "/api/power/config": "Hẹn giờ bật PC"}


def log_config_change(path: str, old: dict, new: dict, source: str) -> None:
    changed = {k: {"from": old.get(k), "to": new.get(k)} for k in new if old.get(k) != new.get(k)}
    if not changed:
        return
    names = ", ".join(f"{k}: {v['from']} → {v['to']}" for k, v in changed.items())
    event("config", "config_saved", f"{CONFIG_SECTIONS.get(path, 'Cài đặt')}: {names}", "info", source,
          changes=changed)


# ---------- HTTP ----------

class Handler(BaseHTTPRequestHandler):
    server_version = "UmbrelTools/0.4"

    def log_message(self, fmt, *args):  # gọn log
        sys.stderr.write("%s %s\n" % (self.command, self.path))

    def _json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > 10_000:
            raise ValueError("Request quá lớn")
        raw = self.rfile.read(length) if length else b"{}"
        data = json.loads(raw or b"{}")
        if not isinstance(data, dict):
            raise ValueError("Dữ liệu không hợp lệ")
        return data


class WebHandler(Handler):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path.startswith("/api/events"):
            return self._events(url.path, parse_qs(url.query))
        if self.path in ("/", "/index.html"):
            return self._static("index.html", "text/html; charset=utf-8")
        if self.path == "/manifest.webmanifest":
            return self._static("manifest.webmanifest", "application/manifest+json")
        if self.path == "/icon.svg":
            return self._static("icon.svg", "image/svg+xml")
        if self.path == "/apple-touch-icon.png":
            return self._static("apple-touch-icon.png", "image/png")
        if self.path == "/api/state":
            cfg = load_config()
            return self._json(200, {
                "config": cfg,
                "online": is_online(cfg["ip"]),
                "since": WATCHER.since if WATCHER else "",
                "version": APP_VERSION,
                "timezone": tz_label(cfg["timezone"]),
                "server_time": datetime.now().astimezone().isoformat(timespec="seconds"),
                "public_key": public_key(),
                "configured": bool(cfg["mac"] and cfg["ip"]),
            })
        if self.path == "/api/move":
            cfg = load_config()
            return self._json(200, {
                "running": MOVER.running,
                "phase": MOVER.phase,
                "last_run": MOVER.last_run,
                "next_schedule": MOVER.next_schedule(cfg) if cfg["move_enabled"] and cfg["move_on_schedule"] else None,
                "pending": MOVER.summary(cfg),
                "downloads_mounted": DOWNLOADS_DIR.is_dir(),
            })
        if self.path == "/api/power":
            return self._json(200, POWER.status(load_config()))
        self._json(404, {"error": "Không tìm thấy"})

    def _events(self, path: str, qs: dict) -> None:
        def arg(name, default=""):
            return (qs.get(name) or [default])[0].strip()

        def arg_list(name):
            return [x for x in arg(name).split(",") if x]

        if path == "/api/events":
            try:
                limit = int(arg("limit", "200"))
            except ValueError:
                limit = 200
            return self._json(200, EVENTS.query(cats=arg_list("cat"), levels=arg_list("level"), day=arg("day"),
                                                q=arg("q")[:100], before=arg("before"), limit=limit))
        if path == "/api/events/summary":
            today = datetime.now().strftime("%Y-%m-%d")
            todays = EVENTS.query(day=today, limit=2000)["events"]
            return self._json(200, {
                "categories": CATEGORIES,
                "pc": WATCHER.status() if WATCHER else {},
                "last_up": EVENTS.last("power", ["pc_up"]),
                "last_down": EVENTS.last("power", ["pc_down"]),
                "last_move": EVENTS.last("move", ["move_done", "move_failed"]),
                "today": {
                    "total": len(todays),
                    "errors": sum(1 for e in todays if e.get("level") == "error"),
                    "pc_up": sum(1 for e in todays if e.get("action") == "pc_up"),
                    "pc_down": sum(1 for e in todays if e.get("action") == "pc_down"),
                },
            })
        if path == "/api/events/export":
            body = EVENTS.export_jsonl()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Content-Disposition",
                             f'attachment; filename="umbrel-tools-log-{datetime.now():%Y%m%d-%H%M}.jsonl"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return None
        return self._json(404, {"error": "Không tìm thấy"})

    def do_POST(self):
        # Chặn CSRF: trình duyệt không cho trang web khác tự gắn header này
        # mà không qua preflight CORS (server không trả lời preflight).
        if self.headers.get("X-PC-Power") != "1":
            return self._json(403, {"error": "Thiếu header X-PC-Power"})
        src = "bấm tay"
        try:
            data = self._read_json()
            cfg = load_config()
            if self.path in CONFIG_SECTIONS:
                validator = {"/api/config": validate_config, "/api/move/config": validate_move_config,
                             "/api/power/config": validate_power_config}[self.path]
                new_cfg = save_config(validator(data))
                if new_cfg.get("timezone") != cfg.get("timezone"):
                    apply_timezone(new_cfg["timezone"])
                log_config_change(self.path, cfg, new_cfg, src)
                payload = {"ok": True, "config": new_cfg, "message": "Đã lưu"}
                if self.path == "/api/power/config":
                    if not new_cfg["power_enabled"]:
                        POWER.cancel("đã tắt hẹn giờ")
                    payload["power"] = POWER.status(new_cfg)
                return self._json(200, payload)
            if self.path == "/api/move/run":
                if not MOVER.start(src):
                    raise ValueError("Đang chuyển rồi, đợi xong nhé")
                return self._json(200, {"ok": True, "message": "Bắt đầu chuyển…"})
            if self.path == "/api/wake":
                power_on(cfg, src)
                return self._json(200, {"ok": True, "message": "Đã gửi lệnh bật. Đợi khoảng 30 giây."})
            if self.path == "/api/shutdown":
                result = power_off(cfg, src)
                if result.returncode != 0:
                    return self._json(502, {"error": ssh_error_message(result)})
                return self._json(200, {"ok": True, "message": "PC đang tắt."})
            if self.path == "/api/test-ssh":
                result = run_ssh(cfg, "hostname")
                if result.returncode != 0:
                    event("system", "ssh_test", "Thử SSH thất bại: " + ssh_error_message(result), "error", src)
                    return self._json(502, {"error": ssh_error_message(result)})
                event("system", "ssh_test", f"Thử SSH ok ({result.stdout.strip()})", "ok", src)
                return self._json(200, {"ok": True, "message": f"SSH ok: {result.stdout.strip()}"})
            if self.path == "/api/forget-host-key":
                if KNOWN_HOSTS.exists():
                    KNOWN_HOSTS.unlink()
                event("config", "forget_host_key", "Quên key của PC (known_hosts)", "warn", src)
                return self._json(200, {"ok": True, "message": "Đã quên key của PC."})
        except subprocess.TimeoutExpired:
            if self.path == "/api/test-ssh":
                event("system", "ssh_test", "Thử SSH thất bại: quá thời gian chờ", "error", src)
            return self._json(504, {"error": "SSH quá thời gian chờ"})
        except ValueError as exc:
            return self._json(400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001 — trả lỗi gọn cho UI
            event("system", "api_error", f"Lỗi {self.path}: {exc}", "error", src)
            return self._json(500, {"error": f"Lỗi: {exc}"})
        self._json(404, {"error": "Không tìm thấy"})

    def _static(self, name: str, ctype: str) -> None:
        body = (STATIC_DIR / name).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)


def wake(mac: str) -> None:
    waker_url = os.environ.get("WAKER_URL", "").strip()
    if not waker_url:
        send_magic_packet(mac)  # chạy thẳng (khi test trên máy thường)
        return
    req = urllib.request.Request(
        waker_url,
        data=json.dumps({"mac": mac}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Waker trả về {resp.status}")


class WakerHandler(Handler):
    """Chỉ nhận POST /wake {"mac": "..."}; không đọc/ghi gì khác."""

    def do_POST(self):
        if self.path != "/wake":
            return self._json(404, {"error": "not found"})
        try:
            mac = str(self._read_json().get("mac", ""))
            if not MAC_RE.match(mac):
                raise ValueError("bad mac")
            send_magic_packet(mac, os.environ.get("BROADCAST", "255.255.255.255"))
            return self._json(200, {"ok": True})
        except ValueError as exc:
            return self._json(400, {"error": str(exc)})


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "web"
    if mode == "web":
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        global MOVER, POWER, WATCHER, EVENTS, SYSTEM_TZ
        SYSTEM_TZ = datetime.now().astimezone().tzinfo
        tz_name = load_config()["timezone"]
        apply_timezone(tz_name)
        EVENTS = EventLog(EVENTS_FILE)
        imported = EVENTS.import_legacy(MOVE_LOG)
        if imported:
            event("system", "legacy_import", f"Đã nhập {imported} dòng từ log cũ move-log.txt", "info", "hệ thống")
        fixed = EVENTS.migrate_naive(SYSTEM_TZ)
        if fixed:
            event("system", "tz_migrate", f"Đổi {fixed} mốc giờ cũ (ghi theo giờ hệ thống) sang {tz_label(tz_name)}",
                  "info", "hệ thống")
        ensure_key()
        event("system", "app_start", f"Umbrel Tools {APP_VERSION} khởi động · múi giờ {tz_label(tz_name)}",
              "info", "hệ thống")
        MOVER = Mover()
        POWER = PowerScheduler(MOVER)
        WATCHER = PcWatcher()
        threading.Thread(target=MOVER.scheduler, daemon=True).start()
        threading.Thread(target=POWER.loop, daemon=True).start()
        threading.Thread(target=WATCHER.loop, daemon=True).start()
        host, port, handler = "0.0.0.0", int(os.environ.get("PORT", "8080")), WebHandler
    elif mode == "waker":
        host = os.environ.get("BIND", "127.0.0.1")
        port, handler = int(os.environ.get("PORT", "47821")), WakerHandler
    else:
        sys.exit(f"Chế độ không hợp lệ: {mode} (dùng 'web' hoặc 'waker')")
    print(f"Umbrel Tools {mode} chạy ở {host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), handler).serve_forever()


if __name__ == "__main__":
    main()
