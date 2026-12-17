"""Crawl champion guides from wildlegends.net (robots.txt only disallows /parceiros/).

Per champion: /en/guia/<slug> and /en/guia/<slug>/counters, about one request a second,
cached in cache/wl/. Reads the page's embedded __NUXT_DATA__ JSON.

Output: data/wl_champions.json, ability icons in icons/skills/<slug>-<key>.webp

    python -m wr.crawlers.wildlegends            # use cache where present
    python -m wr.crawlers.wildlegends --refresh
    python -m wr.crawlers.wildlegends --only samira missfortune
    python -m wr.crawlers.wildlegends --videos samira miss-fortune   # save ability videos (1-4 MB each) for offline use
    python -m wr.crawlers.wildlegends --videos all                   # every champion, about 1.2 GB

Ability videos are Riot's official preview clips (cmsassets.rgpub.io), indexed in every guide page.
The index goes to data/wl_videos.json; the page streams them unless downloaded with --videos.
"""
import os
import argparse
import html as htmllib
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

BASE = "https://wildlegends.net"
from wr.paths import ROOT  # data dir (WR_DATA_DIR)
CACHE = ROOT / "cache" / "wl"
OUT = ROOT / "data" / "wl_champions.json"
SKILL_ICONS = ROOT / "icons" / "skills"
VIDEOS_OUT = ROOT / "data" / "wl_videos.json"
VIDEO_DIR = ROOT / "videos"
VIDEO_KEYS = {"Passiva": "passive", "Q": "q", "W": "w", "E": "e", "R": "r"}
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DELAY = 1.0
BUILD_TYPES = {1: "start", 2: "core", 3: "boots", 4: "final"}
ROTAS = {1: "Top", 2: "Jungle", 3: "Mid", 4: "ADC", 5: "Support"}  # porRota keys / guide.role
SKILL_KEYS = ["passive", "q", "w", "e", "r"]
sys.setrecursionlimit(20000)
_last = [0.0]


def fetch(url, binary=False, delay=DELAY):
    wait = delay - (time.time() - _last[0])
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
        if f.exists():  # keep last good copy: a failed night must not wipe data
            print(f"  {name}: fetch failed ({e}), using the cached copy", file=sys.stderr)
            return f.read_text(encoding="utf-8")
        raise
    f.write_text(html, encoding="utf-8")
    return html


def nuxt(html):
    raw = re.search(r'<script type="application/json"[^>]*id="__NUXT_DATA__">(.*?)</script>', html, re.S).group(1)
    arr = json.loads(raw)
    memo = {}

    def res(i):
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in ("Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef"):
                r = res(v[1]) if len(v) > 1 else None
            elif v and isinstance(v[0], str) and v[0] in ("Set", "Map", "Date", "BigInt", "RegExp", "null", "NaN",
                                                          "Infinity", "-Infinity", "-0", "undefined"):
                r = None
            else:
                r = [res(x) if isinstance(x, int) else x for x in v]
        elif isinstance(v, dict):
            r = {k: (res(x) if isinstance(x, int) else x) for k, x in v.items()}
        else:
            r = v
        memo[i] = r
        return r

    return res(0)


def text(h):
    """Ability/rune description HTML -> plain text with line breaks."""
    if not h:
        return ""
    soup = BeautifulSoup(h, "html.parser")
    for img in soup.find_all("img"):
        alt = (img.get("alt") or "").strip()
        img.replace_with(f" {alt.upper()}" if alt and len(alt) <= 4 else "")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    parts = []
    for p in soup.find_all(["p", "div"]) or [soup]:
        if p.find(["p", "div"]):
            continue
        t = p.get_text("")
        parts.append(t)
    if not parts:
        parts = [soup.get_text("")]
    out = "\n".join(htmllib.unescape(t).replace("\xa0", " ").strip() for t in parts)
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r" +([,.%)])", r"\1", out)
    out = re.sub(r"\n{2,}", "\n", out).strip()
    return out


def parse(slug, guide_html, counters_html):
    d = nuxt(guide_html)
    pg = d.get("pinia", {}).get("guide", {})
    ch = pg.get("champion") or {}
    g = pg.get("guide") or {}
    out = {"wlSlug": slug, "riotId": ch.get("riot_id"), "name": ch.get("name"), "title": ch.get("title"),
           "patch": (g.get("patch") or {}).get("name"), "updated": None, "role": ROTAS.get(g.get("role"))}

    rk = (d.get("data") or {}).get(f"guide-ranking-ssr-{slug}") or {}
    ranks, seen = [], set()
    for key, r in sorted((rk.get("porRota") or {}).items()):
        if not isinstance(r, dict):
            continue
        sig = (r.get("winRate"), r.get("pickRate"), r.get("banRate"))
        if sig in seen or r.get("rankLabel") == "Rank 0":  # "Rank 0" rows are placeholders
            continue
        seen.add(sig)
        ranks.append({"label": r.get("rankLabel"), "role": ROTAS.get(int(key), r.get("roleLabel")), "position": r.get("position"),
                      "wr": r.get("winRate"), "pick": r.get("pickRate"), "ban": r.get("banRate")})
        out["updated"] = r.get("updatedAt")
    ranks.sort(key=lambda r: r["role"] != out["role"])  # the guide's own lane first
    out["ranks"] = ranks

    skills, by_id = [], {}
    for s in ch.get("skills") or []:
        if s.get("key") not in SKILL_KEYS:
            continue
        by_id[str(s.get("id"))] = s["key"]
        skills.append({"key": s["key"], "name": s.get("name"), "desc": text(s.get("description")),
                       "iconUrl": s.get("imageUrl")})
    skills.sort(key=lambda s: SKILL_KEYS.index(s["key"]))
    out["skills"] = skills
    order = {}
    for sid, levels in ((g.get("guideSkill") or {}).get("items") or {}).items():
        if sid in by_id:
            order[by_id[sid]] = sorted(int(x) + 1 for x in levels)
    out["skillOrder"] = order

    builds = {}
    for b in g.get("guideBuilds") or []:
        t = BUILD_TYPES.get(b.get("type"), str(b.get("type")))
        builds[t] = [i["item"]["name"] for i in sorted(b.get("items") or [], key=lambda i: i.get("order", 0))
                     if i.get("item")]
    out["builds"] = builds
    runes = []
    for page in g.get("guideRunes") or []:
        runes.append([{"name": x.get("name"), "short": text(x.get("shortDesc")), "desc": text(x.get("longDesc"))}
                      for x in sorted(page.get("items") or [], key=lambda x: x.get("order", 0))])
    out["runes"] = runes
    out["spells"] = [{"name": x["spell"].get("name"), "desc": text(x["spell"].get("description"))}
                     for x in sorted((g.get("guideSpell") or {}).get("items") or [], key=lambda x: x.get("order", 0))
                     if x.get("spell")]
    counters = {}
    for c in g.get("guideCounters") or []:
        counters[c.get("title")] = [{"name": x["champion"]["name"], "id": x["champion"].get("riot_id")} for x in sorted(c.get("items") or [], key=lambda x: x.get("order", 0))
                                    if x.get("champion")]
    out["counters"] = counters
    out["tips"] = [{"title": s.get("title"), "text": text(s.get("description") or s.get("content"))}
                   for s in g.get("guideSessions") or []]

    if counters_html:
        cd = nuxt(counters_html).get("data") or {}
        m = next((v for k, v in cd.items() if isinstance(v, dict) and "dificulta" in v), None)
        if m:
            out["matchups"] = {
                "role": m.get("rota"), "games": m.get("jogos"), "wr": m.get("vitoria"),
                "roles": m.get("rotas") or [],
                "hard": [{"name": x["nome"], "id": x.get("slug"), "games": x["jogos"], "wr": x["wr"]} for x in m.get("dificulta") or []],
                "good": [{"name": x["nome"], "id": x.get("slug"), "games": x["jogos"], "wr": x["wr"]} for x in m.get("vaiBem") or []],
            }
    return out


def save_video_index(slugs):
    """The video index is the same in every guide page: read it from the first cached one."""
    for s in slugs:
        f = CACHE / f"{s}.html"
        if not f.exists():
            continue
        v = ((nuxt(f.read_text(encoding="utf-8")).get("data") or {}).get("wildrift-video-index") or {})
        if v.get("videos"):
            vids = {slug: {VIDEO_KEYS[k]: url for k, url in d.items() if k in VIDEO_KEYS}
                    for slug, d in v["videos"].items()}
            VIDEOS_OUT.write_text(json.dumps({"generatedAt": v.get("generatedAt"), "source": v.get("source"),
                                              "videos": vids}, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"Saved ability video index for {len(vids)} champions to {VIDEOS_OUT}")
            return


def download_videos(slugs):
    if os.environ.get("WR_AUTO_VIDEOS", "1") == "0" and slugs == ["all"]:
        # Umbrel: videos are copied over by hand (deploy/upload-seed.py --videos); the page streams the rest from Riot
        print("WR_AUTO_VIDEOS=0: automatic video download is off, skipped")
        return
    if not VIDEOS_OUT.exists():
        sys.exit("data/wl_videos.json is missing: run crawl_wildlegends.py once first")
    vids = json.loads(VIDEOS_OUT.read_text(encoding="utf-8"))["videos"]
    norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
    by = {norm(k): k for k in vids}
    VIDEO_DIR.mkdir(exist_ok=True)
    if slugs == ["all"]:
        slugs = sorted(vids)
    failed = []
    for i, s in enumerate(slugs, 1):
        key = by.get(norm(s))
        if not key:
            print(f"{s}: no videos in the index (names look like: {', '.join(list(vids)[:5])}...)")
            continue
        for k, url in vids[key].items():
            f = VIDEO_DIR / f"{key}-{k}.mp4"
            if f.exists():
                continue
            try:
                data = fetch(url, binary=True, delay=0.5)
            except Exception as e:
                failed.append(f.name)
                print(f"  {f.name}: FAILED {e}", flush=True)
                continue
            tmp = f.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.rename(f)  # only complete files get the .mp4 name
        print(f"[{i}/{len(slugs)}] {key}: done", flush=True)
    print(f"Videos finished. Failed: {', '.join(failed) or 'none'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--videos", nargs="+", metavar="SLUG", help="download ability videos for these champions and exit")
    a = ap.parse_args()
    if a.videos:
        return download_videos(a.videos)
    CACHE.mkdir(parents=True, exist_ok=True)
    SKILL_ICONS.mkdir(parents=True, exist_ok=True)
    if a.only:
        slugs = a.only
    else:
        sm = fetch(f"{BASE}/__sitemap__/en-US.xml")
        slugs = sorted(set(re.findall(r"<loc>https://wildlegends\.net/en/guia/([a-z0-9-]+)</loc>", sm)))
        print(f"{len(slugs)} guides listed")
    data = {}
    if OUT.exists():
        data = {c["wlSlug"]: c for c in json.loads(OUT.read_text(encoding="utf-8"))}
    failed = []
    for i, s in enumerate(slugs, 1):
        try:
            gh = cached(f"{s}.html", f"{BASE}/en/guia/{s}", a.refresh)
            try:
                chh = cached(f"{s}-counters.html", f"{BASE}/en/guia/{s}/counters", a.refresh)
            except Exception as e:
                print(f"  {s} counters: {e}", file=sys.stderr)
                chh = None
            c = parse(s, gh, chh)
        except Exception as e:
            failed.append(s)
            print(f"[{i}/{len(slugs)}] {s}: FAILED {e}", file=sys.stderr)
            continue
        for sk in c["skills"]:
            f = SKILL_ICONS / f"{s}-{sk['key']}.webp"
            if sk.get("iconUrl") and not f.exists():
                try:
                    f.write_bytes(fetch(sk["iconUrl"], binary=True, delay=0.3))
                except Exception as e:
                    print(f"  icon {s}/{sk['key']}: {e}", file=sys.stderr)
        data[s] = c
        print(f"[{i}/{len(slugs)}] {c['name']}: {len(c['skills'])} skills, builds {list(c['builds'])}, "
              f"counters {sum(len(v) for v in c['counters'].values())}, matchups {'yes' if c.get('matchups') else 'no'}",
              flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    save_video_index(slugs)
    OUT.write_text(json.dumps(sorted(data.values(), key=lambda c: c["wlSlug"]), ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(f"Saved {len(data)} champions to {OUT}. Failed: {', '.join(failed) or 'none'}")


if __name__ == "__main__":
    main()
