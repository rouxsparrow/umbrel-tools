"""Official Chinese ranked stats from Tencent: win, pick and ban rate of every champion, per lane and rank bracket.

Source: the public JSON behind Tencent's own Wild Rift guide page (lolm.qq.com/act/a20220818raider):
  game.gtimg.cn/.../hero_list.js                       champion ids, Chinese names, poster file (English key)
  mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2  {bracket: {position: [rows]}}, refreshed daily
No login, two requests a run.

Brackets (the page's own labels): 1 钻石以上 Diamond+, 2 大师以上 Master+, 3 王者 Challenger, 4 峡谷之巅 Legendary.
Positions: 1 Mid, 2 Top, 3 ADC (下路), 4 Support, 5 Jungle.
Per row: win_rate / appear_rate / forbid_rate (0-1), strength = rank in that lane (1 = strongest),
strength_level = tier (0 = T0 ... 4 = T4).

Output: data/tencent.json {"day": "2026-12-16", "heroes": {id: {"key": "Garen", "cn": "盖伦"}},
                           "stats": {bracket: {lane: [{"id", "wr", "pick", "ban", "rank", "tier"}]}}}

    python -m wr.crawlers.tencent
"""
import json
import re
import sys
import urllib.request

from wr.paths import ROOT

HEROES = "https://game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js"
RANKS = "https://mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2"
OUT = ROOT / "data" / "tencent.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
BRACKETS = ("1", "2", "3", "4")
LANES = {"1": "Mid", "2": "Top", "3": "ADC", "4": "Support", "5": "Jungle"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": "https://lolm.qq.com/"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if attempt == 2:
                raise
            print(f"retry {url}: {e}", file=sys.stderr)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    heroes = {}
    for hid, h in get(HEROES)["heroList"].items():
        m = re.search(r"/Posters/([^/_]+)_\d+\.", h.get("poster") or "")
        heroes[hid] = {"key": m.group(1) if m else None, "cn": h.get("name")}
    raw = get(RANKS)
    if raw.get("result") != 0:
        sys.exit(f"tencent: bad answer {raw.get('result')} {raw.get('msg')}")
    stats, days = {}, set()
    for b in BRACKETS:
        for pos, rows in (raw["data"].get(b) or {}).items():
            lane = LANES.get(pos)
            if not lane:
                continue
            out = []
            for r in rows:
                days.add(r.get("dtstatdate"))
                out.append({"id": r["hero_id"], "wr": round(num(r["win_rate"]) * 100, 2),
                            "pick": round(num(r["appear_rate"]) * 100, 2), "ban": round(num(r["forbid_rate"]) * 100, 2),
                            "rank": int(num(r["strength"]) or 0) or None, "tier": int(num(r["strength_level"]) or 0)})
            stats.setdefault(b, {})[lane] = sorted(out, key=lambda x: x["rank"] or 999)
    d = max(x for x in days if x)
    data = {"day": f"{d[:4]}-{d[4:6]}-{d[6:]}", "heroes": heroes, "stats": stats}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    n = sum(len(v) for b in stats.values() for v in b.values())
    print(f"tencent: {len(heroes)} champions, {n} lane rows over {len(stats)} brackets, data of {data['day']}")


if __name__ == "__main__":
    main()
