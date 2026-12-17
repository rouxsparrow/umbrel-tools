#!/usr/bin/env python3
"""Crawl Wild Rift item data (stats, passives, recipe, patch history, icons)
from riftpatchnotes.com, whose robots.txt allows all crawlers.

Usage:
    python -m wr.crawlers.riftpatchnotes            # use cached pages when present
    python -m wr.crawlers.riftpatchnotes --refresh  # re-download everything
    python -m wr.crawlers.riftpatchnotes --only the-collector duskblade-of-draktharr

Output: data/rpn_items.json, icons/<slug>.png, cache/rpn/<slug>.html
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

BASE = "https://www.riftpatchnotes.com"
UA = "Mozilla/5.0 (personal offline item viewer; low-rate)"
DELAY = 0.8  # seconds between requests

from wr.paths import ROOT  # data dir (WR_DATA_DIR)
CACHE = ROOT / "cache" / "rpn"
ICONS = ROOT / "icons"
OUT = ROOT / "data" / "rpn_items.json"


def fetch(url: str, binary: bool = False, retries: int = 3):
    last = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = r.read()
            time.sleep(DELAY)
            return data if binary else data.decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 404:
                raise
            time.sleep(3 * (attempt + 1))
        except Exception as e:  # network hiccup
            last = e
            time.sleep(3 * (attempt + 1))
    raise last


def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def inline(el) -> str:
    """Text of an element whose children are inline spans (no extra spaces)."""
    s = clean(el.get_text(""))
    return re.sub(r"\s+([.,;:%)])", r"\1", s)


STAT_LABELS = {
    "armpenflat": "Armor Penetration",
    "armpenpercent": "Armor Penetration %",
    "magicpenflat": "Magic Penetration",
    "magicpenpercent": "Magic Penetration %",
}


def list_slugs() -> list[str]:
    html = fetch(f"{BASE}/items")
    slugs = sorted(set(re.findall(r'href="/item/([a-z0-9-]+)"', html)))
    return slugs


def get_page(slug: str, refresh: bool) -> str:
    path = CACHE / f"{slug}.html"
    if path.exists() and not refresh:
        return path.read_text(encoding="utf-8")
    try:
        html = fetch(f"{BASE}/item/{slug}")
    except Exception as e:
        if path.exists():  # keep last good copy
            print(f"  {slug}: fetch failed ({e}), using the cached copy", file=sys.stderr)
            return path.read_text(encoding="utf-8")
        raise
    path.write_text(html, encoding="utf-8")
    return html


def parse_item(slug: str, html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    item = {"slug": slug, "source": f"{BASE}/item/{slug}"}

    h1 = soup.find("h1")
    name = clean(h1.get_text(" ")) if h1 else slug
    name = re.sub(r"\s*Stats\s*&\s*Patch History\s*$", "", name)
    item["name"] = name

    # Status summary
    status_h2 = soup.find(lambda t: t.name == "h2" and "Current Status" in t.get_text())
    if status_h2:
        p = status_h2.find_next("p")
        if p:
            item["status"] = inline(p)

    # Stats box: the card that contains "Cost:"
    stats, recipe, passives = {}, [], []
    cost_label = soup.find("span", string=re.compile(r"^\s*Cost:\s*$"))
    box = None
    if cost_label:
        box = cost_label.find_parent("div", class_=re.compile("bg-card-bg"))
    if box is None and status_h2:
        # Items without a price (support quest items, upgraded forms) still have the stats card
        cand = status_h2.find_next("div", class_=re.compile("bg-card-bg"))
        if cand and not cand.find_parent("div", id=re.compile(r"^patch-")):
            box = cand
    if box:
        for div in box.find_all("div", class_="text-sm"):
            spans = div.find_all("span", recursive=False)
            if len(spans) >= 2 and "font-medium" not in (spans[0].get("class") or []):
                label = clean(spans[0].get_text(" ")).rstrip(":").strip()
                if label and label != "Recipe":
                    stats[STAT_LABELS.get(label, label)] = clean(spans[1].get_text(" "))
        rl = box.find("span", string=re.compile(r"^\s*Recipe:\s*$"))
        if rl:
            for a in rl.parent.find_all("a", href=re.compile(r"^/item/")):
                recipe.append({"slug": a["href"].split("/")[-1], "name": clean(a.get_text(" "))})
        for div in box.find_all("div", class_="text-sm"):
            label = div.find("span", class_="font-medium")
            if not label or not inline(label).endswith(":"):  # passive labels end with ':'; the price span doesn't
                continue
            desc = div.find("span", class_="item-desc")
            lab = inline(label).rstrip(":").strip()
            if desc:
                text = inline(desc)
            else:  # some boots/enchant pages put the text straight after the label
                text = inline(div)[len(inline(label)):].lstrip(": ").strip()
            if lab and text:
                passives.append({"label": lab, "text": text})
    if "Cost" in stats:
        m = re.search(r"\d+", stats["Cost"])
        item["cost"] = int(m.group()) if m else None
    item["stats"] = {k: v for k, v in stats.items() if k != "Cost"}
    item["recipe"] = recipe
    item["passives"] = passives

    # Patch history
    history = []
    for block in soup.find_all("div", id=re.compile(r"^patch-")):
        version = block["id"][len("patch-"):]
        t = block.find("time")
        kind = None
        for sp in block.find_all("span", class_=re.compile("rounded-full")):
            txt = clean(sp.get_text(" "))
            if txt and len(txt) < 20:
                kind = txt
                break
        sections = []
        abil = block.find_all("div", attrs={"data-ability": True})
        if abil:
            for a in abil:
                h3 = a.find("h3")
                lines = [inline(li) for li in a.find_all("li")]
                if not lines:
                    lines = [clean(p.get_text(" ")) for p in a.find_all("p")]
                sections.append({"title": clean(h3.get_text(" ")) if h3 else "", "lines": [l for l in lines if l]})
        else:
            body = block.find("div", class_=re.compile("space-y-3"))
            lines = []
            if body:
                for el in body.find_all(["p", "li", "h3", "h4"]):
                    txt = clean(el.get_text(" "))
                    if txt:
                        lines.append(txt)
            sections.append({"title": "", "lines": lines})
        history.append({"version": version, "date": t.get("datetime") if t else None,
                        "type": kind, "sections": sections})
    item["history"] = history

    # Related items
    related = []
    sec_h2 = soup.find("h2", string=re.compile("Related Wild Rift Items"))
    if sec_h2:
        sec = sec_h2.find_parent("section")
        for a in sec.find_all("a", href=re.compile(r"^/item/")):
            spans = [clean(s.get_text(" ")) for s in a.find_all("span")]
            spans = [s for s in spans if s and s != "WR"]
            related.append({"slug": a["href"].split("/")[-1],
                            "name": spans[0] if spans else "",
                            "relation": spans[1] if len(spans) > 1 else ""})
    item["related"] = related
    item["icon"] = f"icons/{slug}.png"
    return item


def get_icon(slug: str, refresh: bool) -> bool:
    path = ICONS / f"{slug}.png"
    if path.exists() and not refresh:
        return True
    try:
        data = fetch(f"{BASE}/items/{slug}.png", binary=True)
    except Exception as e:
        print(f"  icon failed for {slug}: {e}", file=sys.stderr)
        return path.exists()
    path.write_bytes(data)
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--only", nargs="*")
    args = ap.parse_args()

    for d in (CACHE, ICONS, OUT.parent):
        d.mkdir(parents=True, exist_ok=True)

    slugs = args.only or list_slugs()
    print(f"{len(slugs)} items to process", flush=True)

    existing = {}
    if OUT.exists():  # items that fail this time keep their last good data
        existing = {x["slug"]: x for x in json.loads(OUT.read_text(encoding="utf-8"))}

    items, failed = [], []
    for n, slug in enumerate(slugs, 1):
        try:
            html = get_page(slug, args.refresh)
            item = parse_item(slug, html)
            if not get_icon(slug, args.refresh):
                item["icon"] = None
            items.append(item)
            print(f"[{n}/{len(slugs)}] {item['name']}: cost={item.get('cost')} "
                  f"stats={len(item['stats'])} passives={len(item['passives'])} "
                  f"patches={len(item['history'])}", flush=True)
        except Exception as e:
            failed.append(slug)
            print(f"[{n}/{len(slugs)}] FAILED {slug}: {e}", file=sys.stderr, flush=True)

    if existing:
        for it in items:
            existing[it["slug"]] = it
        items = list(existing.values())
    items.sort(key=lambda x: x["name"])
    OUT.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {len(items)} items to {OUT}. Failed: {failed or 'none'}")


if __name__ == "__main__":
    main()
