"""Turn a wildriftcore page dump (markdown per champion page) into seed/wrc_champions/<slug>.json.

The dump is a JSON file the owner supplies: {"champions": [{"slug", "name", "pages": {"builds": {"markdown"},
"counters": ..., "synergies": ..., "mechanics_tips": ...}}]}. Personal use only: the output must stay out of
any public image or repo (see PLAN.md).

    python -m wr.wrc_import /path/to/result.json [--only samira vayne] [--keep-existing]

--keep-existing leaves champions that already have a file alone (the hand-checked ones with a .vi.json).
"""
import argparse
import json
import re
import sys
from datetime import datetime

from wr.paths import SEED

OUT = SEED / "wrc_champions"
LANE_NAME = {"Dragon Lane": "ADC", "Baron Lane": "Top", "Mid Lane": "Mid", "Jungle": "Jungle", "Support": "Support"}
LANE_CODE = {"DRAGON": "ADC", "TOP": "Top", "MID": "Mid", "JUNGLE": "Jungle", "SUPPORT": "Support"}
TIER = {"Hard Counters": "hard", "Unfavorable": "unfavorable", "Skill Matchups": "skill", "Favorable": "favorable"}
LVL = {"Simple": 1, "Demanding": 2, "Expert": 3}
IMG = re.compile(r"!\[([^\]]*)\]\(([^)]*)\)")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def lines(md):
    return [l.strip() for l in (md or "").split("\n") if l.strip()]


def plain(s):
    """Markdown line -> text: drop images, keep link text, drop emphasis and escapes."""
    s = IMG.sub("", s)
    s = LINK.sub(r"\1", s)
    s = re.sub(r"\*\*|__|(?<!\w)_(?!\s)|(?<=\S)_(?!\w)", "", s)
    return s.replace("\\[", "[").replace("\\]", "]").strip()


def alts(s, part=None):
    return [a for a, u in IMG.findall(s) if a and (part is None or part in u)]


def split_chips(s):
    """Chips glued together by the page dump: '2+ dive threats2+ burst champions', 'InterruptAll-in'."""
    return [x.strip() for x in re.split(r"(?<=[a-z\)%])(?=[A-Z0-9])", s) if x.strip()]


def vkey(title, desc, idx):
    """The page's variant key (standard / anti-tank / safety / sustain): titles vary ("Tank melter"), descs don't."""
    d = (desc or "").lower()
    if d.startswith("resistance build"):
        if "physical" in d:
            return "vs-ad"
        if "magic" in d:
            return "vs-ap"
    for k, w in (("standard", "standard build"), ("anti-tank", "anti-resist"), ("anti-tank", "magic penetration"),
                 ("safety", "defensive build"), ("safety", "resistance build"), ("safety", "protection build"),
                 ("sustain", "sustain build"), ("bruiser", "bruiser build"), ("utility", "utility build"),
                 ("poke", "poke build"), ("engage", "engage build")):
        if d.startswith(w):
            return k
    k = title.split("—")[0].strip().lower()
    k = {"standard": "standard", "anti-tank": "anti-tank", "safety": "safety", "sustain": "sustain"}.get(k)
    return k or ["standard", "anti-tank", "safety"][min(idx, 2)]


SECTIONS_H3 = ("### Power vs.", "### Situational adaptations", "### Adaptations by opponent")


# ---------------------------------------------------------------- builds
def parse_builds(md):
    L = lines(md)
    out = {"updated": None, "skillPrio": [], "runes": [], "sitRunes": [], "lanes": []}
    m = re.search(r"Data computed on (\w+ \d+, \d{4})", md or "")
    if m:
        out["updated"] = datetime.strptime(m.group(1), "%B %d, %Y").strftime("%Y-%m-%d")
    m = re.search(r"draft/\?lane=([A-Z]+)", md or "")
    default_lane = LANE_CODE.get(m.group(1), "ADC") if m else "ADC"

    lane, var, section, i = None, None, None, 0

    def new_lane(name):
        ln = {"lane": name, "variants": [], "situational": [], "vs": []}
        out["lanes"].append(ln)
        return ln

    while i < len(L):
        l = L[i]
        m = re.match(r"^### .+? (Dragon Lane|Baron Lane|Mid Lane|Jungle|Support) — recommended build", l)
        if m:
            lane, var, section = new_lane(LANE_NAME[m.group(1)]), None, None
            i += 1
            continue
        is_var = (l.startswith("#### ") and lane is not None) or (
            l.startswith("### ") and not l.startswith(SECTIONS_H3) and "recommended build" not in l
            and (lane is None or not lane["variants"] or section == "variant"))
        if is_var:
            if lane is None:
                lane = new_lane(default_lane)
            var = {"key": None, "title": l.lstrip("# ").strip(), "desc": None, "items": [], "cost": None, "when": [], "draft": [], "note": None}
            lane["variants"].append(var)
            section = "variant"
            i += 1
            continue
        if l.startswith("## ") or l.startswith("### "):
            var = None
            section = {"### Situational adaptations": "sit", "### Adaptations by opponent": "vs", "## Skill order": "skill",
                       "## Runes": "runes", "## Situational Runes": "sitrunes"}.get(l, None)
            if l.startswith("### Power vs."):
                section = "power"
            i += 1
            continue
        if section == "variant" and var is not None:
            if var["desc"] is None and not l.startswith("[") and not l.startswith("!"):
                var["desc"] = plain(l)
            elif "›" in l and l.startswith("[!["):
                var["items"] = alts(l)
            elif re.match(r"^[\d,]+ total cost", l):
                var["cost"] = int(l.split(" ")[0].replace(",", ""))
            elif l == "When to pick it" and i + 1 < len(L):
                var["when"] = split_chips(plain(L[i + 1]))
                i += 1
            elif l == "Example enemy draft" and i + 1 < len(L):
                var["draft"] = alts(L[i + 1], "/champions/icons/")
                if i + 2 < len(L) and not L[i + 2].startswith("[Open this draft"):
                    var["note"] = plain(L[i + 2])
                    i += 1
                i += 1
        elif section == "sit" and lane is not None and l.startswith("**"):
            m = re.match(r"^\*\*(.+?)\*\*\s*_(.+?)_\s*(?:— instead of (.+))?$", l)
            if m:
                lane["situational"].append({"item": m.group(1).strip(), "when": m.group(2).strip(),
                                            "instead": (m.group(3) or "").strip() or None})
        elif section == "vs" and lane is not None and l.startswith("[![]"):
            m = re.search(r"\*\*(.+?)\*\*·\s*Counters\s*_(.+?)_", l)
            items = alts(l.split("](https://wildriftcore.com/en/champions/", 1)[-1])
            if m and items:
                lane["vs"].append({"foe": m.group(1).strip(), "why": m.group(2).strip(), "item": items[0]})
        elif section == "skill" and not out["skillPrio"] and "›" in l:
            out["skillPrio"] = [a for a in alts(l) if a in ("Q", "W", "E", "R")]
        elif section == "runes" and re.match(r"^\*\*[^*]+\*\*$", l) and i + 1 < len(L):
            out["runes"].append({"name": l.strip("*").strip(), "why": plain(L[i + 1])})
            i += 1
        elif section == "sitrunes" and not l.startswith("!") and l != "›" and i + 3 < len(L) and L[i + 2] == "›":
            name = lambda s: plain(s) or (alts(s) or [""])[0]
            out["sitRunes"].append({"ctx": l, "from": name(L[i + 1]), "to": name(L[i + 3])})
            i += 3
        if l.startswith("Share this guide"):
            break
        i += 1
    out["lanes"] = [x for x in out["lanes"] if x["variants"]]
    for ln in out["lanes"]:
        for j, v in enumerate(ln["variants"]):
            v["key"] = vkey(v["title"], v["desc"], j)
            v["title"] = v["title"].split("—")[-1].strip() if "—" in v["title"] else v["title"]
    return out


# ---------------------------------------------------------------- counters
def parse_counters(md):
    L = lines(md)
    lanes = {}
    for nm, ln in re.findall(r"#mu-([A-Z]+)-([a-z0-9-]+)\)", md or ""):
        lanes.setdefault(ln, []).append(LANE_CODE.get(nm))
    out, tier, cur, block = [], None, None, None
    for i, l in enumerate(L):
        if l.startswith("## "):
            tier = TIER.get(l[3:].strip())
            cur = block = None
            if l.startswith("## Items to Counter"):
                break
            continue
        if tier is None:
            continue
        m = re.match(r"^### \[(.+?)\]\(https://wildriftcore\.com/en/champions/([a-z0-9-]+)/\)\s*([+−±\-]\d+)", l)
        if m:
            e = m.group(3).replace("−", "-").replace("±", "")
            cur = {"name": m.group(1), "tier": tier, "edge": int(e), "tags": [], "key": None, "how": None,
                   "_slug": m.group(2), "_head": L[i + 1] if i + 1 < len(L) else ""}
            ls = lanes.get(m.group(2)) or []
            cur["lane"] = ls.pop(0) if ls else None
            out.append(cur)
            block = None
            continue
        if cur is None:
            continue
        if l.startswith("### "):
            block = {"### The interaction that decides it": "key", "### How to play": "how", "### Why": "why"}.get(l)
            continue
        if block in ("key", "how") and not cur[block]:
            cur[block] = plain(l)
        elif block == "why" and "_why" not in cur:
            cur["_why"] = plain(l)
    for c in out:
        head, why = plain(c.pop("_head")), c.pop("_why", "")
        tagpart = head[: head.find(why[:40])] if why and why[:40] in head else ""
        c["tags"] = split_chips(tagpart)
        c.pop("_slug")
    return {"keyItem": None, "list": out}


# ---------------------------------------------------------------- synergies
def parse_synergies(md):
    L = lines(md)
    duos, comps, traps, tier, sect, cur = [], [], [], None, None, None
    for i, l in enumerate(L):
        m = re.match(r"^([SABCD]) Tier\d*$", l) or re.match(r"^(Perfect Duos|Strong Synergies|Good Synergies|Situational)\d*$", l)
        if m:
            tier = {"Perfect Duos": "S", "Strong Synergies": "A", "Good Synergies": "B", "Situational": "C"}.get(m.group(1), m.group(1))
            sect = "duos"
            continue
        if l.startswith("## "):
            sect = {"## Best composition types": "comps", "## Composition traps": "traps"}.get(l, None)
            cur = None
            continue
        if sect == "duos":
            m = re.match(r"^!\[[^\]]*\]\([^)]*/champions/icons/[^)]*\)\[(.+?)\]\([^)]*\)(.*)$", l)
            if m:
                why, badges = plain(m.group(2)), []
                mb = re.match(r"^(.*[.!?…)\"”])\s*([A-Z][A-Za-z -]{1,40})$", why)
                if mb:  # badges are glued to the end of the text: "...to kite.EngageSupport"
                    why, badges = mb.group(1), re.split(r"(?<=[a-z])(?=[A-Z])", mb.group(2))
                cur = {"name": m.group(1), "tier": tier, "badges": badges, "combo": [], "why": why}
                duos.append(cur)
            elif l == "Combo" and cur and i + 1 < len(L):
                cur["combo"] = [plain(x) for x in L[i + 1].split("→") if plain(x)]
        elif sect in ("comps", "traps"):
            if l.startswith("### "):
                cur = {"h": l[4:].strip(), "p": "", "how": None}
                (comps if sect == "comps" else traps).append(cur)
            elif cur is not None:
                if l.startswith("**How to play it.**"):
                    cur["how"] = plain(l.replace("**How to play it.**", ""))
                elif not l.startswith("[!["):
                    cur["p"] = (cur["p"] + " " + plain(l)).strip()
    return {"duos": duos, "comps": comps, "traps": traps}


# ---------------------------------------------------------------- tips
def bullets(L, start):
    out = []
    for l in L[start:]:
        if not l.startswith("- "):
            break
        out.append(l[2:].strip())
    return out


def parse_tips(md):
    L = lines(md)
    combos, tips, mistakes, inter, faq = [], [], [], [], []
    sect, cur = None, None
    for i, l in enumerate(L):
        if l.startswith("## § 07b"):
            sect = "combos"
            continue
        if l.startswith("## FAQ"):
            sect = "faq"
            continue
        if l.startswith("## "):
            sect = None
            continue
        if l in ("### Mechanical Tips", "### Common Mistakes", "### Notable Interactions"):
            items = bullets(L, i + 1)
            if l == "### Notable Interactions":
                inter = [plain(x) for x in items]
            else:
                rows = []
                for x in items:
                    m = re.match(r"^\*\*(.+?)\*\*\s*:?\s*(.*)$", x)
                    rows.append({"t": plain(m.group(1)), "d": plain(m.group(2))} if m else {"t": None, "d": plain(x)})
                (tips if l == "### Mechanical Tips" else mistakes).extend(rows)
            sect = None
            continue
        if sect == "combos":
            m = re.match(r"^(.+?)(Simple|Demanding|Expert)$", l)
            if m and "![" not in l and (not l[0].isdigit() or len(l) > 14):
                cur = {"title": m.group(1).strip(), "lvl": LVL[m.group(2)], "steps": [], "desc": None}
                combos.append(cur)
                continue
            m = re.match(r"^(\d+)(.*)$", l)
            if cur is not None and m and cur["desc"] is None and (m.group(2).startswith("![") or len(m.group(2)) <= 20):
                rest = m.group(2)
                key = IMG.sub("", rest).strip() or ("Minion" if "minion" in rest.lower() else (alts(rest) or ["•"])[0])
                cur["steps"].append(key)
                continue
            if cur is not None and cur["desc"] is None and not l.startswith("What interrupts"):
                cur["desc"] = plain(l)
        elif sect == "faq":
            if l.startswith("### "):
                faq.append({"q": l[4:].strip(), "a": ""})
            elif faq and not faq[-1]["a"] and not l.startswith("Share this guide") and not l.startswith("["):
                faq[-1]["a"] = plain(l)
    return {"combos": combos, "tips": tips, "mistakes": mistakes, "interactions": inter, "faq": faq}


def convert(ch):
    P = ch["pages"]
    b = parse_builds(P.get("builds", {}).get("markdown"))
    return {"slug": ch["slug"], "source": f"https://wildriftcore.com/en/champions/{ch['slug']}/",
            "updated": b.pop("updated"), **b,
            "counters": parse_counters(P.get("counters", {}).get("markdown")),
            "synergies": parse_synergies(P.get("synergies", {}).get("markdown")),
            "tips": parse_tips(P.get("mechanics_tips", {}).get("markdown"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--keep-existing", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    from pathlib import Path
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    d = json.load(open(a.dump, encoding="utf-8"))
    n, skipped, empty = 0, [], []
    for ch in d["champions"]:
        if a.only and ch["slug"] not in a.only:
            continue
        f = out / f"{ch['slug']}.json"
        if a.keep_existing and f.exists():
            skipped.append(ch["slug"])
            continue
        doc = convert(ch)
        if not doc["lanes"]:
            empty.append(ch["slug"])
        f.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        n += 1
    print(f"wrote {n} champions to {out}; kept {len(skipped)} existing; no builds parsed: {', '.join(empty) or 'none'}")


if __name__ == "__main__":
    sys.exit(main())
