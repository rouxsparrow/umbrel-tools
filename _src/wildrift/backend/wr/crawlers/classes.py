"""Champion classes from wildlegends: class, damage type, range and 1-3 ratings (damage, toughness,
control, mobility, utility). One public JSON request (the one their champion pages make).

    python -m wr.crawlers.classes      -> data/wl_classes.json
"""
import json
import urllib.request

from wr.paths import ROOT

URL = "https://wildlegends.net/api/champions/classes"
OUT = ROOT / "data" / "wl_classes.json"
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


if __name__ == "__main__":
    main()
