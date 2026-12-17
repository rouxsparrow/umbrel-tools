"""Crawl champion builds (CN Diamond+ stats) from riftpatchnotes.com.

riftpatchnotes' robots.txt allows all crawlers. One request about every 0.8 s,
pages cached in cache/rpn_champ/ so re-runs only parse.

Output: data/rpn_champions.json, icons in icons/champions/, icons/runes/, icons/spells/.

    python -m wr.crawlers.champions            # use cache where present
    python -m wr.crawlers.champions --refresh  # re-download every page
    python -m wr.crawlers.champions --only miss-fortune samira
"""
import argparse
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

BASE = "https://www.riftpatchnotes.com"
from wr.paths import ROOT  # data dir (WR_DATA_DIR)
CACHE = ROOT / "cache" / "rpn_champ"
OUT = ROOT / "data" / "rpn_champions.json"
ICONS = ROOT / "icons"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DELAY = 0.8

LABEL_RE = re.compile(r"^(Most popular|Alternative)\s+(core|boots|page|summoners)(?:\s+(\d+))?", re.I)
STAT_RE = re.compile(r"([\d.]+)%\s*WR\s*·\s*([\d.]+)%\s*pick", re.I)

_last = [0.0]


def fetch(url, binary=False):
    wait = DELAY - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            _last[0] = time.time()
            return data if binary else data.decode("utf-8", "replace")
        except Exception as e:  # network hiccup: back off and retry
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def page(slug, refresh):
    f = CACHE / f"{slug}.html"
    if f.exists() and not refresh:
        return f.read_text(encoding="utf-8")
    try:
        html = fetch(f"{BASE}/champion/{slug}")
    except Exception as e:
        if f.exists():  # keep last good copy
            print(f"  {slug}: fetch failed ({e}), using the cached copy", file=sys.stderr)
            return f.read_text(encoding="utf-8")
        raise
    f.write_text(html, encoding="utf-8")
    return html


def slug_of(src):
    return Path(src.split("?")[0]).stem


GUIDE_RE = re.compile(r"Build Guide\s*\(\s*([A-Za-z]+)\s*\)")


def parse(slug, html):
    """One champion page can hold a build guide per role ("Zyra Build Guide (Support)", "(Mid)")."""
    soup = BeautifulSoup(html, "html.parser")
    name = None
    intro = soup.find(string=re.compile(r"Wild Rift .+ build from Diamond\+ ranked games"))
    if intro:
        mm = re.search(r"Wild Rift (.+?) (Top|Jungle|Mid|ADC|Support|Baron|Dragon) build", intro)
        if mm:
            name = mm.group(1)
    if not name and soup.find("h1"):
        name = soup.find("h1").get_text(" ", strip=True)
    upd = soup.find(string=re.compile(r"Updated \d{4}-\d{2}-\d{2}"))
    updated = re.search(r"\d{4}-\d{2}-\d{2}", upd).group() if upd else None

    is_guide = lambda t: t.name == "h2" and GUIDE_RE.search(t.get_text(" ", strip=True))
    builds = {}
    order = []
    key = {"core": "cores", "boots": "boots", "page": "runes", "summoners": "spells"}
    for node in soup.find_all(["h4", "p"]):
        first = next(node.stripped_strings, "")
        lm = LABEL_RE.match(first)
        if not lm:
            continue
        h2 = node.find_previous(is_guide)
        role = GUIDE_RE.search(h2.get_text(" ", strip=True)).group(1) if h2 else None
        if role not in builds:
            builds[role] = {"role": role, "cores": [], "boots": [], "runes": [], "spells": []}
            order.append(role)
        kind = lm.group(2).lower()
        sm = STAT_RE.search(node.get_text(" "))
        block = node.find_next_sibling("div")
        if block is None:
            continue
        imgs = [(slug_of(i.get("src", "")), i.get("alt", "").strip()) for i in block.find_all("img")]
        entry = {
            "label": "popular" if lm.group(1).lower() == "most popular" else "alt",
            "wr": float(sm.group(1)) if sm else None,
            "pick": float(sm.group(2)) if sm else None,
        }
        if kind in ("core", "boots"):
            entry["items"] = [s for s, _ in imgs]
        elif kind == "page":
            entry["runes"] = [{"slug": s, "name": a} for s, a in imgs]
            trees = block.find(string=re.compile(r"primary"))
            if trees:
                t = re.sub(r"\s+", " ", trees.parent.get_text(" ")).strip()
                tm = re.match(r"(\w+) primary · (\w+) secondary", t)
                if tm:
                    entry["primary"], entry["secondary"] = tm.group(1), tm.group(2)
        else:
            entry["spells"] = [{"slug": s, "name": a} for s, a in imgs]
        builds[role][key[kind]].append(entry)
    blist = [builds[r] for r in order]
    return {"slug": slug, "name": name, "role": blist[0]["role"] if blist else None,
            "roles": [b["role"] for b in blist], "updated": updated, "builds": blist}


def download_icon(kind, slug, refresh=False):
    f = ICONS / kind / f"{slug}.png"
    if f.exists() and not refresh:
        return
    f.parent.mkdir(parents=True, exist_ok=True)
    try:
        f.write_bytes(fetch(f"{BASE}/{kind}/{slug}.png", binary=True))
    except Exception as e:
        print(f"  icon {kind}/{slug}: {e}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)

    if a.only:
        slugs = a.only
    else:
        lst = fetch(f"{BASE}/champions")
        slugs = sorted(set(re.findall(r'href="/champion/([a-z0-9-]+)"', lst)))
        print(f"{len(slugs)} champions listed")

    data = {}
    if OUT.exists():
        data = {c["slug"]: c for c in json.loads(OUT.read_text(encoding="utf-8"))}
    failed = []
    for i, s in enumerate(slugs, 1):
        try:
            c = parse(s, page(s, a.refresh))
        except Exception as e:
            failed.append(s)
            print(f"[{i}/{len(slugs)}] {s}: FAILED {e}", file=sys.stderr)
            continue
        data[s] = c
        download_icon("champions", s)
        for b in c["builds"]:
            for r in b["runes"]:
                for x in r["runes"]:
                    download_icon("runes", x["slug"])
            for sp in b["spells"]:
                for x in sp["spells"]:
                    download_icon("spells", x["slug"])
        print(f"[{i}/{len(slugs)}] {c['name']}: " + "; ".join(
            f"{b['role']} {len(b['cores'])} cores/{len(b['boots'])} boots/{len(b['runes'])} runes" for b in c["builds"]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(sorted(data.values(), key=lambda c: c["slug"]),
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {len(data)} champions to {OUT}. Failed: {', '.join(failed) or 'none'}")


if __name__ == "__main__":
    main()
