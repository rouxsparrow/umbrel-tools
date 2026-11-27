#!/usr/bin/env python3
"""PC Power: bật/tắt một máy Windows trong mạng nhà từ Umbrel.

Hai chế độ chạy (cùng một file, cùng một image):

  python server.py web     Giao diện web + API. Chạy sau app_proxy của Umbrel
                           (phải đăng nhập Umbrel mới vào được).
  python server.py waker   Helper chạy ở network_mode: host, chỉ làm một việc:
                           gửi magic packet Wake-on-LAN ra mạng LAN.
                           (Gói broadcast không lọt ra khỏi mạng Docker thường.)

Chỉ dùng thư viện chuẩn của Python. Cần `ssh` và `ssh-keygen` cho nút Tắt.
Cấu hình (MAC, IP, user SSH) lưu ở DATA_DIR/config.json, không nằm trong repo.
"""
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR", "/data"))
CONFIG_FILE = DATA_DIR / "config.json"
KEY_FILE = DATA_DIR / "id_ed25519"
KNOWN_HOSTS = DATA_DIR / "known_hosts"
STATIC_DIR = Path(__file__).resolve().parent / "static"

MAC_RE = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
USER_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
STATUS_PORTS = (3389, 445, 22)  # RDP, SMB, SSH: một cổng trả lời là PC đang bật

DEFAULT_CONFIG = {"name": "PC", "mac": "", "ip": "", "ssh_user": "", "ssh_port": 22}
_config_lock = threading.Lock()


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
                cfg.update(json.loads(CONFIG_FILE.read_text()))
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
    if errors:
        raise ValueError("; ".join(errors))
    return {"name": name, "mac": mac.upper(), "ip": ip, "ssh_user": user, "ssh_port": port}


def save_config(cfg: dict) -> None:
    with _config_lock:
        tmp = CONFIG_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, indent=2))
        tmp.replace(CONFIG_FILE)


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


def run_ssh(cfg: dict, command: str, timeout: int = 15) -> subprocess.CompletedProcess:
    if not (cfg["ip"] and cfg["ssh_user"]):
        raise ValueError("Chưa nhập IP và user SSH trong Cài đặt")
    return subprocess.run(
        [
            "ssh", "-i", str(KEY_FILE),
            "-o", "BatchMode=yes",
            "-o", "IdentitiesOnly=yes",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", f"UserKnownHostsFile={KNOWN_HOSTS}",
            "-o", "ConnectTimeout=5",
            "-p", str(cfg["ssh_port"]),
            f"{cfg['ssh_user']}@{cfg['ip']}",
            command,
        ],
        capture_output=True, text=True, timeout=timeout,
    )


def ssh_error_message(result: subprocess.CompletedProcess) -> str:
    err = (result.stderr or result.stdout or "").strip()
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


# ---------- HTTP ----------

class Handler(BaseHTTPRequestHandler):
    server_version = "PCPower/0.1"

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
                "public_key": public_key(),
                "configured": bool(cfg["mac"] and cfg["ip"]),
            })
        self._json(404, {"error": "Không tìm thấy"})

    def do_POST(self):
        # Chặn CSRF: trình duyệt không cho trang web khác tự gắn header này
        # mà không qua preflight CORS (server không trả lời preflight).
        if self.headers.get("X-PC-Power") != "1":
            return self._json(403, {"error": "Thiếu header X-PC-Power"})
        try:
            data = self._read_json()
            cfg = load_config()
            if self.path == "/api/config":
                new_cfg = validate_config(data)
                save_config(new_cfg)
                return self._json(200, {"ok": True, "config": new_cfg})
            if self.path == "/api/wake":
                if not cfg["mac"]:
                    raise ValueError("Chưa nhập MAC trong Cài đặt")
                wake(cfg["mac"])
                return self._json(200, {"ok": True, "message": "Đã gửi lệnh bật. Đợi khoảng 30 giây."})
            if self.path == "/api/shutdown":
                result = run_ssh(cfg, "shutdown /s /t 0")
                if result.returncode != 0:
                    return self._json(502, {"error": ssh_error_message(result)})
                return self._json(200, {"ok": True, "message": "PC đang tắt."})
            if self.path == "/api/test-ssh":
                result = run_ssh(cfg, "hostname")
                if result.returncode != 0:
                    return self._json(502, {"error": ssh_error_message(result)})
                return self._json(200, {"ok": True, "message": f"SSH ok: {result.stdout.strip()}"})
            if self.path == "/api/forget-host-key":
                if KNOWN_HOSTS.exists():
                    KNOWN_HOSTS.unlink()
                return self._json(200, {"ok": True, "message": "Đã quên key của PC."})
        except subprocess.TimeoutExpired:
            return self._json(504, {"error": "SSH quá thời gian chờ"})
        except ValueError as exc:
            return self._json(400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001 — trả lỗi gọn cho UI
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
        ensure_key()
        host, port, handler = "0.0.0.0", int(os.environ.get("PORT", "8080")), WebHandler
    elif mode == "waker":
        host = os.environ.get("BIND", "127.0.0.1")
        port, handler = int(os.environ.get("PORT", "47821")), WakerHandler
    else:
        sys.exit(f"Chế độ không hợp lệ: {mode} (dùng 'web' hoặc 'waker')")
    print(f"PC Power {mode} chạy ở {host}:{port}", flush=True)
    ThreadingHTTPServer((host, port), handler).serve_forever()


if __name__ == "__main__":
    main()
