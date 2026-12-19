"""Crawl champion guides and ranked stats from wr-meta.com.

robots.txt allows the guide and stats pages (it disallows /engine/, the site's ajax API, which this never calls).
Only the free parts of a page are read; PRO-locked sections are skipped. One request a second, cached in
cache/wrmeta/.

Per champion guide (/NNN-<slug>.html), for every lane the guide covers (Mid, Support, Solo Baron...):
summoner spells, start items, core, boots (with T3 upgrades), example build with item alternatives, build tips,
rune page (primary/secondary path, each rune with its alternatives) and the ability order.
Ranked stats (/statistic/): tier S+/S/A/B, win/pick/ban, trend and score per lane and bracket.

Output: data/wrmeta.json, icons wr-meta has but the app may not (spells, runes, items) in icons/wrmeta/.

    python -m wr.crawlers.wrmeta                     # stats + every guide, cache where present
    python -m wr.crawlers.wrmeta --refresh
    python -m wr.crawlers.wrmeta --only samira swain
    python -m wr.crawlers.wrmeta --stats-only        # nightly: just /statistic/
"""
import argparse
import hashlib
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone

from bs4 import BeautifulSoup

from wr.paths import ROOT

BASE = "https://wr-meta.com"
CACHE = ROOT / "cache" / "wrmeta"
OUT = ROOT / "data" / "wrmeta.json"
ICONS = ROOT / "icons" / "wrmeta"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DELAY = 1.0
# data-wrm2-legacy-role / guide header role codes -> app lanes
ROLE = {"1": "Mid", "2": "Top", "3": "ADC", "4": "Support", "5": "Jungle"}
# /statistic/ lane keys -> app lanes
STAT_LANE = {"solo": "Top", "jungle": "Jungle", "mid": "Mid", "duo": "ADC", "support": "Support"}
BRACKET = {"1": "1", "2": "2", "3": "3", "4": "4"}  # same codes as Tencent: Diamond+, Master+, Challenger, Legendary
STAGE = {"SUMMONER SPELLS": "spells", "START": "start", "CORE": "core", "BOOTS": "boots", "EXAMPLE BUILD": "example"}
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
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def cached(name, url, refresh):
    f = CACHE / name
    if f.exists() and not refresh:
        return f.read_text(encoding="utf-8")
    try:
        html = fetch(url)
    except Exception as e:
        if f.exists():  # keep the last good copy: a failed night must not wipe data
            print(f"  {name}: fetch failed ({e}), using the cached copy", file=sys.stderr)
            return f.read_text(encoding="utf-8")
        raise
    f.write_text(html, encoding="utf-8")
    return html


def icon(src):
    """Save a wr-meta icon once (icons/wrmeta/<name>-<hash>.<ext>); returns its path under the data dir."""
    if not src or src.startswith("data:"):
        return None
    url = src if src.startswith("http") else BASE + src
    base = re.sub(r"[^a-z0-9]+", "-", url.rsplit("/", 1)[-1].rsplit(".", 1)[0].lower()).strip("-")[-40:]
    ext = url.rsplit(".", 1)[-1].split("?")[0].lower()
    name = f"{base}-{hashlib.md5(url.encode()).hexdigest()[:6]}.{ext if ext in ('avif', 'webp', 'png', 'jpg') else 'img'}"
    f = ICONS / name
    if not f.exists():
        try:
            f.write_bytes(fetch(url, binary=True))
        except Exception as e:
            print(f"  icon {url}: {e}", file=sys.stderr)
            return None
    return f"icons/wrmeta/{name}"


def clean(s):
    s = re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()
    return re.sub(r" +([,.%):;])", r"\1", s)


def label(el):
    return clean(el.get("aria-label") or el.get("title") or "")


def strip_trinket(name):
    return re.sub(r"^(Trinket|Wild Rift Items?)[:&#58;]*\s*", "", name)


def json_script(html, ident):
    m = re.search(r'<script[^>]*id="%s"[^>]*>(.*?)</script>' % re.escape(ident), html, re.S)
    return json.loads(m.group(1)) if m else None


# ---------------------------------------------------------------- stats

def parse_stats(html):
    d = json_script(html, "wrm2-statistics-data") or {}
    champs, stats = {}, {}
    for b, bucket in (d.get("buckets") or {}).items():
        for r in bucket.get("rows") or []:
            key = slug_of(r["url"])
            champs.setdefault(key, {"id": r["id"], "name": r["name"], "url": r["url"]})
            lane = STAT_LANE.get(r.get("lane"))
            if not lane:
                continue
            stats.setdefault(key, {}).setdefault(BRACKET.get(b, b), {})[lane] = {
                k: r.get(k) for k in ("tier", "win", "pick", "ban", "trend", "score")}
    return champs, stats, d.get("updated")


def slug_of(url):
    """'/396-swain.html' -> 'swain'"""
    return re.sub(r"^/?\d+-|\.html$", "", url.strip("/"))


# ---------------------------------------------------------------- guide

def icon_entry(el):
    img = el.find("img")
    name = strip_trinket(label(el) or clean((img or {}).get("alt") if img else ""))
    tip = el.select_one(".wrm2-game-tips")
    t = None
    if tip:
        strong = tip.find("strong")
        if strong:
            strong.extract()
        t = clean(tip.get_text(" "))
    return {"name": name, "icon": icon(img.get("src")) if img else None, **({"tip": t} if t else {})}


def alternatives(slot):
    out = []
    for opt in slot.select(".wrm2-legacy-item-option"):
        head = opt.select_one(".wrm2-legacy-item-tip-heading strong")
        to = clean(head.get_text(" ")).removesuffix(" TIPS") if head else None
        imgs = opt.select(".wrm2-game-icon img")
        if not to:
            continue
        eff = opt.select_one(".champ-rune-switch-tip-effect")
        txt = opt.select_one(".wrm2-legacy-item-tip-text")
        out.append({"name": strip_trinket(to), "icon": icon(imgs[-1].get("src")) if imgs else None,
                    "effect": clean(eff.get_text(" ")) if eff else None, "tip": clean(txt.get_text(" ")) if txt else None})
    return out


def stage_tokens(flow):
    """A stage's icons in order, with the joins between them: '+' next, '↔' or, '→' upgrades to."""
    toks = []
    for el in flow.find_all(recursive=False):
        cls = " ".join(el.get("class", []))
        if "wrm2-game-join" in cls:
            toks.append({"join": clean(el.get_text())})
        elif "wrm2-legacy-item-slot" in cls:
            ic = el.select_one(".wrm2-game-icon")
            if ic:
                e = icon_entry(ic)
                alts = alternatives(el)
                if alts:
                    e["alts"] = alts
                toks.append(e)
        elif "wrm2-game-icon" in cls:
            toks.append(icon_entry(el))
    return toks


def intro_text(p):
    for img in p.find_all("img"):
        img.decompose()
    t = clean(p.get_text(" "))
    return re.sub(r"^TIPS:\s*", "", t)


def parse_runes(card):
    out = {"keystone": None, "paths": [], "tips": []}
    for p in card.select(".champ-rune-intro p"):
        if (t := intro_text(p)):
            out["tips"].append(t)

    def rune(entry):
        node = entry.select_one(".champ-rune-game-node")
        if not node:
            return None
        img = node.find("img")
        cp = entry.select_one(".champ-rune-game-copy")
        alts = []
        for o in entry.select(".champ-rune-switch-option"):
            oi = o.find("img")
            body = o.select_one(".champ-rune-switch-tip-body")
            alts.append({"name": clean(o.get("title")) or label(o), "icon": icon(oi.get("src")) if oi else None,
                         "tip": clean(body.get_text(" ")) if body else None})
        return {"name": label(node), "icon": icon(img.get("src")) if img else None,
                "short": clean(cp.find("small").get_text(" ")) if cp and cp.find("small") else None,
                "desc": clean(cp.find("p").get_text(" ")) if cp and cp.find("p") else None, "alts": alts}

    ks = card.select_one(".champ-rune-game-entry.is-keystone")
    if ks:
        out["keystone"] = rune(ks)
    for tree in card.select(".champ-rune-game-tree"):
        head = tree.select_one(".champ-rune-game-head-copy")
        kind = clean(head.find("small").get_text()) if head and head.find("small") else ""
        out["paths"].append({
            "kind": "secondary" if "SECONDARY" in kind.upper() else "primary",
            "tree": clean(head.find("strong").get_text()) if head and head.find("strong") else tree.get("data-rune-tree"),
            "runes": [r for e in tree.select(".champ-rune-game-entry") if (r := rune(e))]})
    return out


def parse_order(card):
    order = {}
    for row in card.select(".champ-skill-row"):
        key = next((c.split("-")[1] for c in row.get("class", []) if c.startswith("skill-")), None)
        cells = [x for x in row.find_all("span", recursive=False)]
        lv = [i + 1 for i, x in enumerate(cells) if "active" in x.get("class", [])]
        if key and lv:
            order[key] = lv
    mx = [b.get_text(strip=True).lower() for b in card.select(".champ-max-order b")]
    return order, mx


def story(el):
    """Editorial copy -> paragraphs of plain text ('(E) NEVERMOVE' kept as written)."""
    if not el:
        return []
    for img in el.find_all("img"):
        img.decompose()
    for br in el.find_all("br"):
        br.replace_with("\n")
    return [clean(x) for x in re.split(r"\n\s*\n|\n", el.get_text("")) if clean(x)]


def parse_abilities(soup):
    out = {}
    for panel in soup.select("[data-wrm2-ability-panel]"):
        k = panel["data-wrm2-ability-panel"].lower()
        k = "passive" if k == "p" else k
        tips = []
        for t in panel.select(".wrm2-guide-ability-tips .wrm2-game-tooltip-content"):
            tips += story(t)
        effects = [clean(x.get_text()) for x in panel.select(".wrm2-ability-effect")]
        if tips or effects:
            out[k] = {"tips": tips, "effects": list(dict.fromkeys(effects))}
    return out


def parse_counter_items(soup):
    rows = []
    for r in soup.select("[data-wrm2-counter-items] .wrm2-counter-row"):
        h = r.find("h3")
        for img in h.find_all("img"):
            img.decompose()
        p = r.select_one(".wrm2-counter-info p")
        rows.append({"title": clean(h.get_text(" ")), "why": clean(p.get_text(" ")) if p else None,
                     "items": [icon_entry(x) for x in r.select(".wrm2-counter-icons > .wrm2-game-icon")]})
    return rows


def parse_combos(soup):
    out = []
    for cb in soup.select("[data-wrm2-guide-panel=combo] .wrm2-combo-item"):
        tier = cb.find_parent(attrs={"data-wrm2-combo-tier": True})
        steps = []
        for st in cb.select(".wrm2-combo-step"):
            img = st.find("img")
            steps.append({"key": label(st), "kind": st.get("data-wrm2-combo-attack"),
                          "icon": icon(img.get("src")) if img else None})
        out.append({"name": clean(cb.find("h3").get_text()) if cb.find("h3") else None,
                    "difficulty": {"h": "hard", "m": "medium", "e": "easy"}.get(tier.get("data-wrm2-combo-tier")) if tier else None,
                    "steps": steps, "text": story(cb.select_one(".wrm2-combo-description"))})
    return out


def parse_editorial(soup, panel, slot_lane):
    """tips / con panels: one block per lane slot ('1,2' = shared by the first two lanes)."""
    out = {}
    for blk in soup.select(f"[data-wrm2-guide-panel={panel}] [data-wrm2-legacy-slots]"):
        cards = []
        for c in blk.select(".wrm2-legacy-card"):
            if c.select_one(".feature-gate"):
                continue
            h = c.find("h3")
            body = story(c.select_one(".wrm2-story-copy"))
            if h and body:
                cards.append({"title": clean(h.get_text()), "tone": h.get("data-wrm2-editorial-tone"), "text": body})
        for sl in blk["data-wrm2-legacy-slots"].split(","):
            if sl.strip() in slot_lane and cards:
                out[slot_lane[sl.strip()]] = cards
    return out


def parse_guide(html):
    soup = BeautifulSoup(html, "html.parser")
    out = {"lanes": {}}
    hd = soup.select_one("script[data-wrm2-guide-header-data]")
    if hd:
        h = json.loads(hd.string or "{}")
        out["patch"] = h.get("patch")
        out["header"] = {BRACKET.get(b, b): {ROLE.get(r, r): {k: v.get(k) for k in ("tier", "win", "pick", "ban", "trend", "score")}
                                              | {"signals": [s[0] for s in (v.get("badges") or {}).get("signals") or []],
                                                 "confidence": ((v.get("badges") or {}).get("confidence") or {}).get("label")}
                                              for r, v in roles.items()}
                         for b, roles in (h.get("buckets") or {}).items()}
    m = re.search(r"guide last updated\s+([0-9]{1,2} [A-Z]{3} [0-9]{4})", soup.get_text(" "), re.I)
    out["updated"] = m.group(1) if m else None
    for sec in soup.select("section[data-wrm2-legacy-build]"):
        lane = ROLE.get(sec.get("data-wrm2-legacy-role"))
        if not lane:
            continue
        ln = {"label": sec.get("data-wrm2-legacy-label"), "itemTips": []}
        items = sec.select_one(".wrm2-legacy-key-items")
        if items:
            for p in items.select(".champ-rune-intro p"):
                if (t := intro_text(p)):
                    ln["itemTips"].append(t)
            for st in items.select(".wrm2-legacy-item-stage"):
                k = STAGE.get(clean(st.find("h4").get_text()).upper()) if st.find("h4") else None
                flow = st.select_one(".wrm2-game-flow")
                if k and flow:
                    ln[k] = stage_tokens(flow)
        runes = sec.select_one(".wrm2-legacy-runes")
        if runes:
            ln["runes"] = parse_runes(runes)
        mat = sec.select_one(".wrm2-legacy-skill-matrix")
        if mat:
            ln["skillOrder"], ln["maxOrder"] = parse_order(mat)
        out["lanes"][lane] = ln
    slot_lane = {sec["data-wrm2-legacy-build"]: ROLE[sec["data-wrm2-legacy-role"]]
                 for sec in soup.select("section[data-wrm2-legacy-build]") if sec.get("data-wrm2-legacy-role") in ROLE}
    out["abilities"] = parse_abilities(soup)
    out["counterItems"] = parse_counter_items(soup)
    out["combos"] = parse_combos(soup)
    for panel, key in (("tips", "tips"), ("con", "proscons")):
        for lane, cards in parse_editorial(soup, panel, slot_lane).items():
            out["lanes"].setdefault(lane, {})[key] = cards
    return out


def parse_item_tips(html):
    """/items/: one card per item (also runes, spells, trinkets: those carry no tips). {item name: tip}."""
    soup = BeautifulSoup(html, "html.parser")
    out = {}
    for card in soup.select('[data-equip-pane="items"] article[data-equip-card]'):
        icon = card.select_one(".wrm2-game-icon--item")
        tip = card.select_one(".wrm2-game-tips")
        if not icon or not tip:
            continue
        name = icon.get("data-wrm-image-fallback") or ""
        head = tip.find("strong")
        if head:
            head.decompose()  # "<name> TIPS:"
        text = re.sub(r"\s+", " ", tip.get_text(" ")).strip()
        if name and text:
            out[name] = text
    return out


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--stats-only", action="store_true")
    a = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    ICONS.mkdir(parents=True, exist_ok=True)
    (ROOT / "data").mkdir(parents=True, exist_ok=True)

    prev = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    stats_html = cached("statistic.html", BASE + "/statistic/", True if a.refresh or a.stats_only else False)
    champs, stats, updated = parse_stats(stats_html)
    print(f"stats: {len(champs)} champions, updated {updated}")

    item_tips = prev.get("itemTips") or {}
    if not a.stats_only:
        try:
            item_tips = parse_item_tips(cached("items.html", BASE + "/items/", a.refresh)) or item_tips
            print(f"item tips: {len(item_tips)}")
        except Exception as e:
            print(f"item tips: FAILED {e}", file=sys.stderr)

    if not a.stats_only:  # map art for the Timing page (/timing-map/ is open to everyone)
        m = ICONS / "timing-map.webp"
        if a.refresh or not m.exists():
            try:
                req = urllib.request.Request(BASE + "/templates/WRM-2/assets/maps/timing-map.webp", headers={"User-Agent": UA})
                m.write_bytes(urllib.request.urlopen(req, timeout=30).read())
                time.sleep(1)
            except Exception as e:
                print(f"timing map: FAILED {e}", file=sys.stderr)

    guides = dict(prev.get("guides") or {})
    if not a.stats_only:
        want = {re.sub(r"[^a-z0-9]", "", x.lower()) for x in a.only or []}
        todo = [(k, c) for k, c in sorted(champs.items())
                if not want or re.sub(r"[^a-z0-9]", "", k) in want or re.sub(r"[^a-z0-9]", "", c["name"].lower()) in want]
        for i, (k, c) in enumerate(todo, 1):
            try:
                html = cached(f"guide-{k}.html", BASE + c["url"], a.refresh)
                g = parse_guide(html)
                g.update(name=c["name"], url=BASE + c["url"])
                guides[k] = g
                print(f"[{i}/{len(todo)}] {c['name']}: {', '.join(g['lanes']) or 'no builds'}")
            except Exception as e:
                print(f"[{i}/{len(todo)}] {c['name']}: FAILED {e}", file=sys.stderr)

    OUT.write_text(json.dumps({
        "crawled": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "statsUpdated": updated,
        "champions": champs, "stats": stats, "guides": guides, "itemTips": item_tips}, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT} ({len(guides)} guides)")


if __name__ == "__main__":
    main()
