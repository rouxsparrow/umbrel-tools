"""Top builds from China: the best players of each champion on the Chinese Wild Rift ranking.

Source: wildlegends.net/api/scanner-ranking/china-top (the same request their guide page makes;
robots.txt only disallows /parceiros/). One request a second, one per champion lane.

Item and spell names come back in Portuguese ("Gume_do_Infinito"). They are turned into English
with a map built from the cached English guide pages, which carry both `name` and `name_pt`
for the same id. Rune names already come back in English ("Legend-_Alacrity").

The ranking has three groups: "rotas" (Top, Mid and ADC share one list), "selva" (Jungle) and
"suporte" (Support), so each champion needs at most one request per group.

Output: data/china_top.json  {wlSlug: {group: {"read": iso, "lanes": [...], "players": [...]}}}
        data/wl_names.json   the Portuguese -> English name map

    python -m wr.crawlers.china               # every champion
    python -m wr.crawlers.china --only vayne samira
"""
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from wr.paths import ROOT
from wr.crawlers.wildlegends import CACHE as WL_CACHE, nuxt

API = "https://wildlegends.net/api/scanner-ranking/china-top"
OUT = ROOT / "data" / "china_top.json"
NAMES = ROOT / "data" / "wl_names.json"
WL = ROOT / "data" / "wl_champions.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
LANE_NUM = {"Top": 1, "Jungle": 2, "Mid": 3, "ADC": 4, "Support": 5}
GROUP = {"Top": "rotas", "Mid": "rotas", "ADC": "rotas", "Jungle": "selva", "Support": "suporte"}
DELAY = 1.0
# Items no cached guide uses yet, so the guides cannot teach their English name (checked by price and stats).
EXTRA_ITEMS = {
    "Armaguarda da Caçadora": "Seeker's Armguard", "Cinzas do Destino": "Fated Ashes",
    "Limite da Razão": "Wit's End", "Dançarina Fantasma": "Phantom Dancer",
    "Maldiçao Sanguinária": "Bloodletter's Curse", "Maldição Sanguinária": "Bloodletter's Curse",
    "Égide de Fogo Solar": "Sunfire Aegis", "Bandana de Mercúrio": "Quicksilver Sash",
    "Benção de Mikael": "Mikael's Blessing", "Bênção de Mikael": "Mikael's Blessing", "Hidra Titânica": "Titanic Hydra",
    "Hino Bélico de Shurelya": "Shurelya's Battlesong", "Diadema de Canções": "Diadem of Songs",
}
_last = [0.0]


def get_json(url):
    wait = DELAY - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode("utf-8"))
            _last[0] = time.time()
            return data
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def build_name_map():
    """Portuguese -> English for items, runes and spells, from every cached English guide page."""
    names = {"item": {}, "rune": {}, "spell": {}}

    def walk(o):
        if isinstance(o, dict):
            if o.get("name") and o.get("name_pt") and o.get("id") is not None:
                kind = None
                if "price" in o or "itemUpgrades" in o or "category_multiples" in o:
                    kind = "item"
                elif "shortDesc" in o or "longDesc" in o:
                    kind = "rune"
                elif "/spell/" in str(o.get("imageUrl") or ""):
                    kind = "spell"
                if kind:
                    names[kind][o["name_pt"]] = o["name"]
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    for f in sorted(WL_CACHE.glob("*.html")):
        if not f.name.endswith("-counters.html"):
            try:
                walk(nuxt(f.read_text(encoding="utf-8")))
            except Exception as e:
                print(f"  name map: {f.name}: {e}", file=sys.stderr)
    old = json.loads(NAMES.read_text(encoding="utf-8")) if NAMES.exists() else {}
    names["item"] = {**EXTRA_ITEMS, **names["item"]}
    for k in names:  # keep names learned earlier from guides that changed since
        names[k] = {**old.get(k, {}), **names[k]}
    NAMES.write_text(json.dumps(names, ensure_ascii=False, indent=1), encoding="utf-8")
    return names


def english(kind, raw, names):
    if not raw:
        return None
    pt = raw.replace("_", " ").strip()
    if kind == "rune":  # already English: "Legend- Alacrity" -> "Legend: Alacrity"
        return pt.replace("- ", ": ")
    return names[kind].get(pt) or pt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    champs = json.loads(WL.read_text(encoding="utf-8"))
    if a.only:
        champs = [c for c in champs if c["wlSlug"] in a.only]
    names = build_name_map()
    print(f"name map: {', '.join(f'{len(v)} {k}s' for k, v in names.items())}")
    out = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    failed = []
    for i, c in enumerate(champs, 1):
        lanes = [c.get("role")] + [r.get("role") for r in c.get("ranks", [])]
        lanes = [x for x in dict.fromkeys(lanes) if x in LANE_NUM]
        got = {}
        for lane in lanes:
            if GROUP[lane] in got:
                got[GROUP[lane]]["lanes"].append(lane)
                continue
            q = urllib.parse.urlencode({"campeao": c["wlSlug"], "riot": c.get("riotId") or c["wlSlug"],
                                        "role": LANE_NUM[lane]})
            try:
                d = get_json(f"{API}?{q}")
            except Exception as e:
                failed.append(f"{c['wlSlug']}/{lane}")
                print(f"  {c['wlSlug']} {lane}: FAILED {e}", file=sys.stderr)
                continue
            players = []
            for p in d.get("posicoes") or []:
                row = {
                    "rank": p.get("posicao"), "name": p.get("jogador"), "points": p.get("pontuacao"),
                    "games": p.get("partidas"), "wr": p.get("vitoria"),
                    "spells": [english("spell", x, names) for x in p.get("feiticos") or []],
                    "runes": [english("rune", x, names) for x in p.get("runas") or []],
                    "items": [english("item", x, names) for x in p.get("itens") or []],
                }
                players.append(row)
            if players:
                got[d.get("grupo") or GROUP[lane]] = {"read": (d.get("leitura") or {}).get("quando"),
                                                      "lanes": [lane], "players": players}
        if got:
            out[c["wlSlug"]] = got  # a lane that failed keeps last night's data
        elif c["wlSlug"] not in out:
            out[c["wlSlug"]] = {}
        print(f"[{i}/{len(champs)}] {c['wlSlug']}: " + ", ".join(f"{k} {len(v['players'])}" for k, v in got.items()),
              flush=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved China top builds for {sum(1 for v in out.values() if v)} champions. "
          f"Failed: {', '.join(failed) or 'none'}")
    return 1 if failed and len(failed) > len(champs) // 2 else 0


if __name__ == "__main__":
    sys.exit(main())
