"""Champion splash art from Riot's Data Dragon (the public CDN Riot provides for developers).

Downloads the "centered" splash for every champion that has none yet: var/splash/<rpn slug>.jpg.
Wild Rift-only champions (not in League of Legends) have no Data Dragon art and are skipped.
Also fills ability icons that wildlegends lacks (Skarner, Cho'Gath, Rek'Sai...):
var/icons/skills/<wl slug>-<passive|q|w|e|r>.png, only where no .webp from wildlegends exists.

    python -m wr.crawlers.splash
"""
import json
import re
import sys
import time
import urllib.request

from wr.paths import ROOT

DD = "https://ddragon.leagueoflegends.com"
OUT = ROOT / "splash"
UA = "wildrift-companion (personal use)"


def get(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read()
    return data if binary else json.loads(data.decode("utf-8"))


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def skill_icons(version, ids):
    """Data Dragon ability icons for champions whose wildlegends icons are missing."""
    out = ROOT / "icons" / "skills"
    out.mkdir(parents=True, exist_ok=True)
    try:
        wl = json.loads((ROOT / "data" / "wl_champions.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return 0
    got = 0
    for c in wl:
        slug = c["wlSlug"]
        keys = [k for k in ("passive", "q", "w", "e", "r")
                if not (out / f"{slug}-{k}.webp").exists() and not (out / f"{slug}-{k}.png").exists()]
        if not keys:
            continue
        key = ids.get(norm(c.get("name"))) or ids.get(norm(slug))
        if not key:
            continue
        try:
            d = get(f"{DD}/cdn/{version}/data/en_US/champion/{key}.json")["data"][key]
        except Exception:
            continue
        urls = {"passive": f"{DD}/cdn/{version}/img/passive/{d['passive']['image']['full']}"}
        for k, sp in zip("qwer", d["spells"]):
            urls[k] = f"{DD}/cdn/{version}/img/spell/{sp['image']['full']}"
        for k in keys:
            try:
                (out / f"{slug}-{k}.png").write_bytes(get(urls[k], binary=True))
                got += 1
            except Exception:
                pass
            time.sleep(0.2)
    return got


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    version = get(f"{DD}/api/versions.json")[0]
    dd = get(f"{DD}/cdn/{version}/data/en_US/champion.json")["data"]
    ids = {norm(k): k for k in dd}
    ids.update({norm(v["name"]): k for k, v in dd.items()})
    champs = json.loads((ROOT / "data" / "rpn_champions.json").read_text(encoding="utf-8"))
    got, missing, failed = 0, [], []
    for c in champs:
        f = OUT / f"{c['slug']}.jpg"
        if f.exists():
            continue
        key = ids.get(norm(c.get("name"))) or ids.get(norm(c["slug"])) or ids.get(norm(c["slug"].split("-")[0]))
        if not key:
            missing.append(c["slug"])
            continue
        for url in (f"{DD}/cdn/img/champion/centered/{key}_0.jpg",  # some image names differ in case
                    f"{DD}/cdn/img/champion/splash/{key}_0.jpg",
                    f"{DD}/cdn/img/champion/centered/{key.replace('sticks', 'Sticks')}_0.jpg"):
            try:
                f.write_bytes(get(url, binary=True))
                got += 1
                break
            except Exception as e:
                err = e
            finally:
                time.sleep(0.3)
        else:
            failed.append(c["slug"])
            print(f"  {c['slug']}: {err}", file=sys.stderr)
    print(f"Splash art: {got} downloaded, {len(list(OUT.glob('*.jpg')))} total. "
          f"Not in Data Dragon: {', '.join(missing) or 'none'}. Failed: {', '.join(failed) or 'none'}")
    print(f"Ability icons from Data Dragon: {skill_icons(version, ids)} downloaded")


if __name__ == "__main__":
    main()
