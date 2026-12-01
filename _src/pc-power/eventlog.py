"""Nhật ký sự kiện của Umbrel Tools (module riêng, chỉ dùng thư viện chuẩn).

Mỗi sự kiện là một dòng JSON trong DATA_DIR/events.jsonl:

    {"ts": "2026-12-01T21:03:12", "cat": "power", "action": "pc_up", "level": "ok",
     "msg": "PC đã bật", "source": "bấm tay", "details": {...}}

- cat:    power (bật/tắt PC) · move (chuyển phim) · schedule (hẹn giờ) · config (cài đặt) · system
- level:  info · ok · warn · error
- source: ai/cái gì gây ra: "bấm tay", "hẹn giờ", "chuyển phim", "bên ngoài app"...

File vượt max_bytes thì đổi tên thành events.1.jsonl (giữ 1 bản cũ), nên tổng dung lượng
tối đa ~2 × max_bytes. Ghi kiểu append + khoá, an toàn khi nhiều thread cùng ghi.
"""
import json
import re
import threading
from datetime import datetime
from pathlib import Path

CATEGORIES = {
    "power": "Bật/Tắt PC",
    "move": "Chuyển phim",
    "schedule": "Hẹn giờ",
    "config": "Cài đặt",
    "system": "Hệ thống",
}
LEVELS = ("info", "ok", "warn", "error")


class EventLog:
    def __init__(self, path: Path, max_bytes: int = 2_000_000, echo: bool = True):
        self.path = Path(path)
        self.old_path = self.path.with_name(self.path.stem + ".1" + self.path.suffix)
        self.max_bytes = max_bytes
        self.echo = echo
        self.lock = threading.Lock()

    # ----- ghi -----
    def add(self, cat: str, action: str, msg: str, level: str = "info", source: str = "",
            at: datetime = None, **details) -> dict:
        """at: thời điểm sự kiện thật sự xảy ra (mặc định là bây giờ)."""
        if cat not in CATEGORIES:
            cat = "system"
        if level not in LEVELS:
            level = "info"
        ev = {"ts": (at or datetime.now()).astimezone().isoformat(timespec="seconds"), "cat": cat, "action": action,
              "level": level, "msg": msg}
        if source:
            ev["source"] = source
        details = {k: v for k, v in details.items() if v is not None}
        if details:
            ev["details"] = details
        self._write(ev)
        if self.echo:
            print(f"[{cat}] {ev['ts']} {level.upper():5} {msg}" + (f" ({source})" if source else ""), flush=True)
        return ev

    def _write(self, ev: dict) -> None:
        line = json.dumps(ev, ensure_ascii=False) + "\n"
        with self.lock:
            try:
                if self.path.exists() and self.path.stat().st_size > self.max_bytes:
                    self.path.replace(self.old_path)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(line)
            except OSError as exc:
                print("[eventlog] không ghi được:", exc, flush=True)

    # ----- đọc -----
    def _read_all(self) -> list:
        """Mọi sự kiện, cũ trước mới sau. Bỏ qua dòng hỏng."""
        out = []
        with self.lock:
            for p in (self.old_path, self.path):
                try:
                    with p.open(encoding="utf-8") as f:
                        for line in f:
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                ev = json.loads(line)
                            except ValueError:
                                continue
                            if isinstance(ev, dict) and "ts" in ev:
                                out.append(ev)
                except OSError:
                    continue
        return out

    def query(self, cats=None, levels=None, day: str = "", q: str = "", before: str = "", limit: int = 200) -> dict:
        """Lọc sự kiện, mới nhất trước.

        cats/levels: danh sách để lọc (rỗng = tất cả). day: "YYYY-MM-DD".
        q: tìm chữ trong msg/source/details. before: chỉ lấy sự kiện có ts < before (để tải thêm).
        """
        cats = set(cats or [])
        levels = set(levels or [])
        q = q.strip().lower()
        limit = max(1, min(int(limit), 2000))
        items, more = [], False
        for ev in reversed(self._read_all()):
            ts = ev.get("ts", "")
            if before and ts >= before:
                continue
            if day and not ts.startswith(day):
                continue
            if cats and ev.get("cat") not in cats:
                continue
            if levels and ev.get("level") not in levels:
                continue
            if q:
                hay = " ".join((ev.get("msg", ""), ev.get("source", ""),
                                json.dumps(ev.get("details", {}), ensure_ascii=False))).lower()
                if q not in hay:
                    continue
            if len(items) >= limit:
                more = True
                break
            items.append(ev)
        return {"events": items, "more": more}

    def last(self, cat: str = "", actions=()) -> dict:
        """Sự kiện mới nhất khớp cat/actions, hoặc {}."""
        actions = set(actions)
        for ev in reversed(self._read_all()):
            if cat and ev.get("cat") != cat:
                continue
            if actions and ev.get("action") not in actions:
                continue
            return ev
        return {}

    def migrate_naive(self, assumed_tz) -> int:
        """Gắn múi giờ cho mốc giờ chưa có offset (ghi theo assumed_tz) rồi đổi sang giờ local hiện tại.

        Trả về số sự kiện đã sửa. Chỉ ghi lại file nào có dòng cần sửa.
        """
        fixed = 0
        with self.lock:
            for p in (self.old_path, self.path):
                try:
                    lines = p.read_text(encoding="utf-8").splitlines()
                except OSError:
                    continue
                out, changed = [], 0
                for line in lines:
                    try:
                        ev = json.loads(line)
                        dt = datetime.fromisoformat(ev["ts"])
                    except (ValueError, KeyError, TypeError):
                        out.append(line)
                        continue
                    if dt.tzinfo is None:
                        ev["ts"] = dt.replace(tzinfo=assumed_tz).astimezone().isoformat(timespec="seconds")
                        line = json.dumps(ev, ensure_ascii=False)
                        changed += 1
                    out.append(line)
                if changed:
                    tmp = p.with_suffix(p.suffix + ".tmp")
                    tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
                    tmp.replace(p)
                    fixed += changed
        return fixed

    def export_jsonl(self) -> bytes:
        return "".join(json.dumps(ev, ensure_ascii=False) + "\n" for ev in self._read_all()).encode("utf-8")

    def empty(self) -> bool:
        return not (self.path.exists() or self.old_path.exists())

    # ----- nhập log cũ (move-log.txt của bản ≤ 0.3.x) -----
    def import_legacy(self, legacy: Path, now: datetime = None) -> int:
        """Chuyển các dòng "dd/mm HH:MM:SS  nội dung" sang sự kiện. Chỉ chạy khi chưa có log mới."""
        if not self.empty() or not legacy.exists():
            return 0
        now = now or datetime.now()
        line_re = re.compile(r"^(\d{2})/(\d{2}) (\d{2}):(\d{2}):(\d{2})\s+(.*)$")
        try:
            lines = legacy.read_text(encoding="utf-8").splitlines()
        except OSError:
            return 0
        n = 0
        for line in lines:
            m = line_re.match(line)
            if not m:
                continue
            d, mo, hh, mi, ss, text = m.groups()
            year = now.year - (1 if int(mo) > now.month else 0)  # file cũ không ghi năm
            try:
                ts = datetime(year, int(mo), int(d), int(hh), int(mi), int(ss))
            except ValueError:
                continue
            cat = "schedule" if text.startswith("⏰") else "move"
            text = text.lstrip("⏰ ").strip()
            level = "error" if "✗" in text else "ok" if "✓" in text else "info"
            self._write({"ts": ts.isoformat(timespec="seconds"), "cat": cat, "action": "legacy",
                         "level": level, "msg": text, "source": "log cũ"})
            n += 1
        return n
