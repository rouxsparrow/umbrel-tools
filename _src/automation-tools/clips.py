"""Tìm clip DJI trên thẻ nhớ, gộp các đoạn bị máy tự cắt, đặt tên. Không đụng mạng, dễ test.

Tên file DJI Osmo Pocket 3: DCIM/DJI_001/DJI_20261129193045_0042_D.MP4
  - 20261129193045: giờ bắt đầu quay (theo đồng hồ máy quay), chính xác tới giây
  - 0042: số thứ tự file
  - kèm file proxy DJI_..._D.LRF cùng tên (không upload, xoá cùng MP4)

Đoạn bị máy tự cắt: số thứ tự liên tiếp VÀ file sau bắt đầu đúng lúc file trước kết thúc
(giờ bắt đầu + thời lượng, lệch ≤ tolerance giây). Bấm dừng rồi quay lại luôn có khoảng hở
lớn hơn vài giây nên không bị gộp nhầm.
"""
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

FILE_RE = re.compile(r"^DJI_(\d{14})_(\d{4})_D\.MP4$", re.IGNORECASE)
DIR_RE = re.compile(r"^DJI_\d{3}$", re.IGNORECASE)
DEFAULT_TEMPLATE = "CCC {DD} {MM} {YYYY} - {n}"


@dataclass
class Segment:
    path: Path
    start: datetime
    index: int
    size: int
    duration: float = 0.0  # giây, điền sau bằng ffprobe

    @property
    def name(self) -> str:
        return self.path.name

    @property
    def end(self) -> datetime:
        return self.start + timedelta(seconds=self.duration)

    def companions(self) -> list:
        """File đi kèm cùng tên (proxy .LRF), nếu có."""
        out = []
        for ext in (".LRF", ".lrf"):
            p = self.path.with_suffix(ext)
            if p.exists():
                out.append(p)
                break
        return out


@dataclass
class Group:
    segments: list = field(default_factory=list)

    @property
    def key(self) -> str:
        return self.segments[0].name  # tên file đầu: có giờ quay tới giây, không trùng

    @property
    def start(self) -> datetime:
        return self.segments[0].start

    @property
    def size(self) -> int:
        return sum(s.size for s in self.segments)

    @property
    def duration(self) -> float:
        return sum(s.duration for s in self.segments)


def parse_name(name: str):
    """(giờ bắt đầu, số thứ tự) hoặc None nếu không phải clip DJI."""
    m = FILE_RE.match(name)
    if not m:
        return None
    try:
        start = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return start, int(m.group(2))


def find_cards(external_root: Path) -> list:
    """Các thẻ (thư mục gốc) có DCIM/DJI_xxx. Xét cả external_root lẫn thư mục con cấp 1."""
    roots = []
    try:
        candidates = [external_root] + sorted(p for p in external_root.iterdir() if p.is_dir())
    except OSError:
        return []
    for root in candidates:
        dcim = root / "DCIM"
        try:
            if dcim.is_dir() and any(DIR_RE.match(d.name) and d.is_dir() for d in dcim.iterdir()):
                roots.append(root)
        except OSError:
            continue
    return roots


def scan_card(card: Path, since: date) -> list:
    """Mọi đoạn MP4 DJI quay từ ngày `since` trở đi, sắp theo giờ quay rồi số thứ tự."""
    segs = []
    dcim = card / "DCIM"
    try:
        folders = sorted(d for d in dcim.iterdir() if d.is_dir() and DIR_RE.match(d.name))
    except OSError:
        return []
    for folder in folders:
        try:
            entries = list(folder.iterdir())
        except OSError:
            continue
        for p in entries:
            parsed = parse_name(p.name)
            if not parsed:
                continue
            start, index = parsed
            if start.date() < since:
                continue
            try:
                size = p.stat().st_size
            except OSError:
                continue
            segs.append(Segment(path=p, start=start, index=index, size=size))
    segs.sort(key=lambda s: (s.start, s.index))
    return segs


def is_continuation(prev: Segment, nxt: Segment, tolerance: float) -> bool:
    """nxt có phải phần tiếp theo do máy tự cắt của prev không."""
    if prev.duration <= 0:
        return False
    consecutive = nxt.index == prev.index + 1 or (prev.index == 9999 and nxt.index in (0, 1))
    if not consecutive:
        return False
    gap = (nxt.start - prev.end).total_seconds()
    return abs(gap) <= tolerance


def group_segments(segments: list, tolerance: float = 2.0) -> list:
    """Gộp các đoạn liên tiếp thành Group. segments phải có duration và đã sắp xếp."""
    groups = []
    for seg in segments:
        if groups and is_continuation(groups[-1].segments[-1], seg, tolerance):
            groups[-1].segments.append(seg)
        else:
            groups.append(Group(segments=[seg]))
    return groups


def make_title(template: str, shot: datetime, n: int) -> str:
    """Thay {DD} {MM} {YYYY} {YY} {HH} {mm} {n} trong mẫu tên. YouTube giới hạn 100 ký tự, không cho < >."""
    values = {
        "DD": f"{shot.day:02d}", "MM": f"{shot.month:02d}", "YYYY": f"{shot.year:04d}",
        "YY": f"{shot.year % 100:02d}", "HH": f"{shot.hour:02d}", "mm": f"{shot.minute:02d}", "n": str(n),
    }
    title = re.sub(r"\{(DD|MM|YYYY|YY|HH|mm|n)\}", lambda m: values[m.group(1)], template or DEFAULT_TEMPLATE)
    title = title.replace("<", "").replace(">", "").strip()
    return title[:100] or f"Clip {values['DD']} {values['MM']} {values['YYYY']} - {n}"
