"""Champion classes from wildlegends: class, damage type, range and 1-3 ratings (damage, toughness,
control, mobility, utility), and the rune page layout (keystones, the 4 trees and their rows).
Two public JSON requests (the ones their champion pages make).

    python -m wr.crawlers.classes      -> data/wl_classes.json, data/wl_rune_layout.json
"""
import json
import urllib.request

from wr.paths import ROOT

URL = "https://wildlegends.net/api/champions/classes"
OUT = ROOT / "data" / "wl_classes.json"
RUNE_URL = "https://wildlegends.net/api/rune-layout"
RUNE_OUT = ROOT / "data" / "wl_rune_layout.json"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    champs = data.get("campeoes") or []
    if len(champs) < 100:  # keep yesterday's file rather than write a broken one
        raise SystemExit(f"only {len(champs)} champions in the reply; kept the old file")
    OUT.write_text(json.dumps(champs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved classes for {len(champs)} champions to {OUT}")
    try:
        req = urllib.request.Request(RUNE_URL, headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            layout = json.loads(r.read().decode("utf-8")).get("layout") or {}
        if layout.get("essentialRunes") and len(layout.get("trees") or {}) == 4:
            RUNE_OUT.write_text(json.dumps(layout, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"Saved rune layout ({len(layout['essentialRunes'])} keystones) to {RUNE_OUT}")
    except Exception as e:  # the rune board falls back to the selected runes only
        print(f"rune layout: {e}")


if __name__ == "__main__":
    main()
