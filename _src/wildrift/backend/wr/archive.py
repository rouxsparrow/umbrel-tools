"""Copies of data/*.json kept before every crawl job, a check of fresh data against them, and restore.

    archive/<YYYYmmdd-HHMMSS>-<job>.tar.gz   data/*.json as they were before the job (~2 MB each, the last KEEP kept)

guard(snapshot) runs after the crawlers and before ingest. A source that answers but serves broken pages
(a redesign the parsers do not know, an empty table) must not replace good data:
  - one entry that had content and now has none (a champion's builds, a wr-meta guide's lanes...) keeps its old copy;
  - a whole file that lost more than DROP of its filled entries, is missing or does not parse goes back to the old file.
Each fix is reported; the job summary and the Data page show them.

    python -m wr.archive list
    python -m wr.archive restore <name>      (the app's Data page does the same and runs ingest after)
"""
import json
import re
import sys
import tarfile
from datetime import datetime
from pathlib import Path

from wr.paths import ROOT

DATA = ROOT / "data"
ARCHIVE = ROOT / "archive"
KEEP = 14
DROP = 0.2  # a file losing more than this share of its filled entries is not trusted

# file -> how to count and check its entries. "list": [{key..., field}], "dict": {slug: value},
# "sub": entries live under one key of a dict, as a list or a dict.
RULES = {
    "rpn_champions.json": {"kind": "list", "key": "slug", "field": "builds"},
    "wl_champions.json": {"kind": "list", "key": "wlSlug", "field": "builds"},
    "rpn_items.json": {"kind": "list", "key": "slug", "field": "stats"},
    "wl_classes.json": {"kind": "list", "key": "chave", "field": None},
    "china_top.json": {"kind": "dict"},
    "patches.json": {"kind": "sub", "sub": ["patches"]},
    "wl_videos.json": {"kind": "sub", "sub": ["videos"]},
    "wl_names.json": {"kind": "sub", "sub": ["item", "rune", "spell"]},
    "tencent.json": {"kind": "sub", "sub": ["heroes"], "rows": "stats"},
    "wrmeta.json": {"kind": "sub", "sub": ["champions", "stats", "itemTips"], "guides": True},
}


def filled(v):
    return bool(v) if not isinstance(v, (int, float)) else True


# ------------------------------------------------------------------ snapshots

def snapshot(job):
    """Save data/*.json; returns the archive name (None if there is nothing to save)."""
    files = sorted(DATA.glob("*.json")) if DATA.exists() else []
    if not files:
        return None
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    name = f"{datetime.now():%Y%m%d-%H%M%S}-{re.sub(r'[^a-z0-9-]', '', job.lower())}.tar.gz"
    with tarfile.open(ARCHIVE / name, "w:gz") as tar:
        for f in files:
            tar.add(f, arcname=f.name)
    prune()
    return name


def prune(keep=KEEP):
    for f in sorted(ARCHIVE.glob("*.tar.gz"))[:-keep]:
        f.unlink(missing_ok=True)


def listing():
    out = []
    for f in sorted(ARCHIVE.glob("*.tar.gz"), reverse=True) if ARCHIVE.exists() else []:
        m = re.match(r"(\d{8})-(\d{6})-(.*)\.tar\.gz$", f.name)
        when = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat() if m else None
        out.append({"name": f.name, "at": when, "job": m.group(3) if m else "", "size": f.stat().st_size})
    return out


def _path(name):
    if not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[a-z0-9-]*\.tar\.gz", name or ""):
        raise ValueError("bad archive name")
    p = ARCHIVE / name
    if not p.exists():
        raise FileNotFoundError(name)
    return p


def read(name):
    """{file name: parsed JSON} of one archive."""
    out = {}
    with tarfile.open(_path(name), "r:gz") as tar:
        for m in tar.getmembers():
            if m.isfile() and re.fullmatch(r"[\w.-]+\.json", m.name):
                out[m.name] = json.load(tar.extractfile(m))
    return out


def restore(name):
    """Put an archive's files back in data/ (files it does not hold are left alone)."""
    old = read(name)
    DATA.mkdir(parents=True, exist_ok=True)
    for fn, obj in old.items():
        (DATA / fn).write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return sorted(old)


# ------------------------------------------------------------------ guard

def _entries(fn, obj):
    """{entry id: is it filled} for a file, following RULES (fallback: top-level size)."""
    r = RULES.get(fn)
    if r is None:
        return {str(i): True for i in range(len(obj) if isinstance(obj, (list, dict)) else 0)}
    if r["kind"] == "list":
        return {str(x.get(r["key"], i)): (filled(x.get(r["field"])) if r["field"] else True)
                for i, x in enumerate(obj if isinstance(obj, list) else []) if isinstance(x, dict)}
    if r["kind"] == "dict":
        return {k: filled(v) for k, v in (obj if isinstance(obj, dict) else {}).items()}
    out = {}
    for s in r["sub"]:
        part = (obj or {}).get(s) if isinstance(obj, dict) else None
        items = part.items() if isinstance(part, dict) else enumerate(part or [])
        out.update({f"{s}/{k}": filled(v) for k, v in items})
    if r.get("rows"):
        for b, lanes in ((obj or {}).get(r["rows"]) or {}).items():
            for ln, rows in (lanes or {}).items():
                out[f"{r['rows']}/{b}/{ln}"] = bool(rows)
    if r.get("guides"):
        for k, g in ((obj or {}).get("guides") or {}).items():
            out[f"guides/{k}"] = bool((g or {}).get("lanes"))
    return out


def _keep_old_entries(fn, new, old):
    """Entries that had content and lost it get their old copy back. Returns their ids."""
    r = RULES.get(fn) or {}
    kept = []
    if r.get("kind") == "list" and r.get("field"):
        oldby = {x.get(r["key"]): x for x in old if isinstance(x, dict)}
        newkeys = {x.get(r["key"]) for x in new if isinstance(x, dict)}
        for i, x in enumerate(new):
            o = oldby.get(x.get(r["key"])) if isinstance(x, dict) else None
            if o and filled(o.get(r["field"])) and not filled(x.get(r["field"])):
                new[i] = o
                kept.append(x.get(r["key"]))
        for k, o in oldby.items():  # entries that vanished from the source
            if k not in newkeys and filled(o.get(r["field"])):
                new.append(o)
                kept.append(k)
    elif r.get("kind") == "dict":
        for k, o in old.items():
            if filled(o) and not filled(new.get(k)):
                new[k] = o
                kept.append(k)
    if r.get("guides"):
        ng, og = new.setdefault("guides", {}), old.get("guides") or {}
        for k, o in og.items():
            if (o or {}).get("lanes") and not (ng.get(k) or {}).get("lanes"):
                ng[k] = o
                kept.append(f"guide {k}")
    return kept


def guard(name):
    """Check data/*.json against archive `name`; fixes files in place. Returns a list of findings."""
    if not name:
        return []
    try:
        old_all = read(name)
    except Exception as e:
        return [f"guard skipped: {e}"]
    notes = []
    for fn, old in old_all.items():
        f = DATA / fn
        try:
            new = json.loads(f.read_text(encoding="utf-8"))
        except FileNotFoundError:
            f.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            notes.append(f"{fn}: missing after the crawl, previous file restored")
            continue
        except ValueError:
            f.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            notes.append(f"{fn}: unreadable after the crawl, previous file restored")
            continue
        if new == old:
            continue
        o_n = sum(_entries(fn, old).values())
        n_n = sum(_entries(fn, new).values())
        if o_n and n_n < o_n * (1 - DROP):
            f.write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
            notes.append(f"{fn}: {n_n} filled entries instead of {o_n} (-{100 - n_n * 100 // o_n}%), previous file kept")
            continue
        kept = _keep_old_entries(fn, new, old)
        if kept:
            f.write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
            shown = ", ".join(map(str, kept[:8])) + (f" (+{len(kept) - 8})" if len(kept) > 8 else "")
            notes.append(f"{fn}: {len(kept)} emptied entr{'y' if len(kept) == 1 else 'ies'} kept from before: {shown}")
    return notes


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        for a in listing():
            print(f"{a['name']}  {a['size'] // 1024} KB")
    elif cmd == "restore":
        print("restored:", ", ".join(restore(sys.argv[2])))
    elif cmd == "snapshot":
        print(snapshot(sys.argv[2] if len(sys.argv) > 2 else "manual"))
    else:
        sys.exit(__doc__)
