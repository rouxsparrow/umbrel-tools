#!/usr/bin/env python3
"""Crawl Wild Rift patch notes from riftpatchnotes.com (robots.txt allows all crawlers): which champions and items each
recent patch changed, whether it was a buff, a nerf or a change, Riot's note and the changed lines.

Patch pages do not change once out, so they are cached; only the newest patch is fetched again, in case it was amended.

Usage:
    python -m wr.crawlers.patches            # the last KEEP patches
    python -m wr.crawlers.patches --keep 20

Output: data/patches.json  {"updated", "patches": [{version, date, url, champions: [...], items: [...]}]}  newest first
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from wr.crawlers.riftpatchnotes import BASE, clean, fetch, inline
from wr.paths import ROOT

CACHE = ROOT / "cache" / "patches"
OUT = ROOT / "data" / "patches.json"
KEEP = 12
SLUG = re.compile(r"/patch/(wild-rift-patch-notes-(\d+)-(\d+)([a-z]?))$")


def version_key(v):
    m = re.match(r"(\d+)\.(\d+)([a-z]?)", v)
    return (int(m.group(1)), int(m.group(2)), m.group(3)) if m else (0, 0, "")


def patch_list():
    soup = BeautifulSoup(fetch(f"{BASE}/patches"), "html.parser")
    out = {}
    for a in soup.select('a[href^="/patch/wild-rift-patch-notes-"]'):
        m = SLUG.search(a["href"])
        if m:
            out[m.group(1)] = f"{m.group(2)}.{m.group(3)}{m.group(4)}"
    return sorted(out.items(), key=lambda kv: version_key(kv[1]), reverse=True)


def parse(html, version, slug):
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("#patch-content")
    date = None
    m = re.search(r"was released on ([A-Z][a-z]{2} \d{1,2}, \d{4})", soup.get_text(" "))
    if m:
        date = datetime.strptime(m.group(1), "%b %d, %Y").date().isoformat()
    out = {"version": version, "date": date, "url": f"{BASE}/patch/{slug}", "champions": [], "items": []}
    if not content:
        return out
    for card in content.find_all("div", id=True, recursive=False):
        # the name link is the one with text (the portrait link around the image has none)
        link = next((a for a in card.select('a[href*="#patch-"]') if clean(a.get_text())), None)
        if not link:
            continue
        m = re.match(r"/(champion|item)/([a-z0-9-]+)#", link["href"])
        if not m:
            continue
        kind, rslug = m.groups()
        header = card.find("div")
        badge = next((clean(x.get_text()) for x in header.find_all("span")
                      if clean(x.get_text()) in ("Buff", "Nerf", "Change", "Adjustment", "New", "Rework")), "Change")
        note = card.find("p")
        sections = []
        for block in card.select("h3, h4"):
            ul = block.find_next_sibling("ul")
            lines = [inline(li.find_all("span")[-1]) for li in ul.find_all("li")] if ul else []
            sections.append({"title": clean(block.get_text(" ")), "lines": [x for x in lines if x]})
        entry = {"slug": rslug, "name": clean(link.get_text(" ")), "type": badge,
                 "note": clean(note.get_text(" ")) if note else "", "sections": sections}
        out["champions" if kind == "champion" else "items"].append(entry)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", type=int, default=KEEP)
    args = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    patches, failed = [], []
    for i, (slug, version) in enumerate(patch_list()[:args.keep]):
        f = CACHE / f"{slug}.html"
        try:
            if i == 0 or not f.exists():
                f.write_text(fetch(f"{BASE}/patch/{slug}"))
            patches.append(parse(f.read_text(), version, slug))
        except Exception as e:  # keep the cached copy, if any
            failed.append(version)
            if f.exists():
                patches.append(parse(f.read_text(), version, slug))
            print(f"{version}: {e}", file=sys.stderr)
    if not patches:
        print("No patch notes fetched; data/patches.json left as it was", file=sys.stderr)
        sys.exit(1)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "patches": patches}, ensure_ascii=False, indent=1))
    p = patches[0]
    print(f"Saved {len(patches)} patches to {OUT} (newest {p['version']}: {len(p['champions'])} champions, "
          f"{len(p['items'])} items). Failed: {', '.join(failed) or 'none'}")


if __name__ == "__main__":
    main()
