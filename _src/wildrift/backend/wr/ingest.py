"""Merge the crawled JSON (var/data) and Claude-written content (seed/) into SQLite.

    python -m wr.ingest

Items:     riftpatchnotes stats + wildriftcore summary + Claude's guide/content + which champions build them.
Champions: riftpatchnotes CN builds + wildlegends guide + China top players + videos + splash.
Also records tonight's win/pick/ban rates in champ_stats, for trends.
"""
import json
import re
import unicodedata
import sys
from datetime import datetime, timezone

from wr.db import connect, set_kv
from wr.paths import ROOT, SEED
from wr.crawlers.china import EXTRA_ITEMS

RUNE_ALIAS = {"summonaery": "aery"}

DATA = ROOT / "data"
LANES = ["Top", "Jungle", "Mid", "ADC", "Support"]
BOOTS = {
    "berserkers-greaves", "boots-of-dynamism", "boots-of-mana", "gluttonous-greaves", "ionian-boots-of-lucidity",
    "mercurys-treads", "plated-steelcaps", "gunmetal-greaves", "armorcrusher-boots", "spellslingers-shoes",
    "immortal-treads", "crimson-lucidity", "chainlaced-crushers", "armored-advance",
}
STAT_GROUPS = [
    ("ad", r"attack damage"), ("ap", r"ability power"), ("crit", r"critical"), ("as", r"attack speed"),
    ("armorpen", r"armor pen|lethality"), ("magicpen", r"magic pen"),
    ("hp", r"^health$|max health|^health\b(?!.*regen)"), ("armor", r"^armor$"), ("mr", r"magic resist"),
    ("haste", r"ability haste|cooldown"), ("lifesteal", r"life ?steal|vamp|omnivamp"),
    ("ms", r"movement speed"), ("mana", r"^mana$|mana regen"), ("healshield", r"heal.*shield|shield.*heal"),
]


CC_RX = re.compile(r"\b(stun\w*|root(?:s|ed|ing)?|knock\w*[ -](?:up|back|aside)|knocked|airborne|suppress\w*"
                   r"|charm\w*|fear(?:s|ed)?|flee\w*|taunt\w*|sleep|asleep|pull(?:s|ed|ing)?|polymorph\w*"
                   r"|immobiliz\w*|snare[sd]?|critter|silenc\w*|drowsy)\b", re.I)
# sentences that only react to crowd control someone else applied (Samira's passive, Kai'Sa's)
NOT_CC = re.compile(r"affected by|(?:champions|enemies|targets) that \w*\s*(?:immobiliz|stun|root|knock)|is (?:already )?(?:stunned|rooted|knocked)", re.I)
HEAL_RX = re.compile(r"\b(heals?|healing|restores? [^.]{0,40}health|omnivamp|life ?steal|vampirism)\b", re.I)
SHIELD_RX = re.compile(r"\bshield", re.I)
NOT_SELF = re.compile(r"grievous|reduc|enem(?:y|ies)'s? (?:heal|shield)", re.I)


def skill_traits(skills):
    """Which abilities heal, shield, hard-CC or dash, from wildlegends' tags and the ability text."""
    out = {"heal": [], "shield": [], "cc": [], "mobile": [], "invuln": [], "dmg": {"Magic": 0, "Physical": 0, "True": 0}}
    for sk in skills or []:
        desc = sk.get("desc") or ""
        head = re.match(r"^((?:\[[^\]]+\],?\s*)+)", desc)
        tags = [x.lower() for x in re.findall(r"\[([^\]]+)\]", head.group(1))] if head else []
        sents = [x for x in re.split(r"(?<=[.!])\s+|\n", desc) if x.strip()]
        k = sk["key"]
        if "heal" in tags or "restore" in tags or any(HEAL_RX.search(x) and not NOT_SELF.search(x) for x in sents):
            out["heal"].append(k)
        if any(SHIELD_RX.search(x) and not NOT_SELF.search(x) for x in sents):
            out["shield"].append(k)
        if {"cc", "crowd control"} & set(tags) or any(CC_RX.search(x) and not NOT_CC.search(x) for x in sents):
            out["cc"].append(k)
        if {"mobility", "dash"} & set(tags):
            out["mobile"].append(k)
        if {"invulnerability", "immortality", "block"} & set(tags) or re.search(r"untargetable|invulnerable", desc, re.I):
            out["invuln"].append(k)
        for t in ("Magic", "Physical", "True"):
            if t.lower() in tags:
                out["dmg"][t] += 1
    return out


def load(name, default, seed=False):
    first, second = (SEED, DATA) if seed else (DATA, SEED)  # a seed file missing from the image can sit in data/
    p = first / name if (first / name).exists() else second / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").lower().replace("’", "'"))  # K'Santé -> ksante
    return re.sub(r"[^a-z0-9]", "", s)


def num(v):
    m = re.search(r"-?\d+(?:\.\d+)?", str(v or ""))
    return float(m.group()) if m else None


def asset(rel):
    return "/" + rel if (ROOT / rel).exists() else None


def stat_groups(it):
    keys = list((it.get("stats") or {}).keys())
    g = [k for k, rx in STAT_GROUPS if any(re.search(rx, x, re.I) for x in keys)]
    ptxt = " ".join(f"{p.get('label', '')} {p.get('text', '')}" for p in it.get("passives") or [])
    for k, rx in (("armorpen", r"armor penetration|lethality"), ("magicpen", r"magic penetration")):
        if k not in g and re.search(rx, ptxt, re.I):
            g.append(k)
    return g


def build_items(champs):
    wrc = load("wrc_index.json", [], seed=True)
    rpn = load("rpn_items.json", [])
    for r in rpn:  # pages without a proper item card are titled "<name> Patch History"
        r["name"] = re.sub(r"\s+Patch History$", "", r["name"])
    details = {d["slug"]: d for d in load("wrc_details.json", [])}
    guide = load("guide_vi.json", {}, seed=True)
    content = load("item_content.json", {}, seed=True)
    by_slug = {r["slug"]: r for r in rpn}
    by_norm = {norm(r["name"]): r for r in rpn}

    def match(name, slug=None):
        if slug and slug in by_slug:
            return by_slug[slug]
        n = norm(name)
        for cand in (n, n.rstrip("s"), n + "s"):
            if cand in by_norm:
                return by_norm[cand]
        return None

    items, used = {}, set()
    for w in wrc:
        r = match(w["name"], w["slug"])
        it = dict(r) if r else {"slug": w["slug"], "name": w["name"], "cost": w["cost"], "stats": {},
                                "passives": [], "recipe": [], "related": [], "history": []}
        if r:
            used.add(r["slug"])
            it["rpnUrl"] = r.get("source")
        it["name"] = w["name"]
        it["cost"] = it.get("cost") or w["cost"]
        it["wrc"] = {k: w.get(k) for k in ("kicker", "quick", "badges", "summary", "meta")}
        it["wrc"]["url"] = f"https://wildriftcore.com/en/items/{w['slug']}/"
        det = details.get(w["slug"]) or (details.get(r["slug"]) if r else None)
        if det:
            it["details"] = det
        items[it["slug"]] = it
    for r in rpn:
        if r["slug"] not in used and r["slug"] not in items:
            items[r["slug"]] = dict(r, rpnUrl=r.get("source"))

    for it in items.values():
        it.pop("source", None)
        # icons/overrides/ fixes icons the source has wrong (it serves one image for two items)
        it["icon"] = asset(f"icons/overrides/{it['slug']}.png") or asset(f"icons/{it['slug']}.png")
        it["buildsInto"], it["users"] = [], []
        it["boots"] = it["slug"] in BOOTS
        if it["slug"] in guide:
            it["guide"] = guide[it["slug"]]
        if it["slug"] in content:
            it["content"] = content[it["slug"]]
        it["groups"] = stat_groups(it)
        q = (it.get("wrc") or {}).get("quick") or []
        it["role"], it["time"] = (q[0] if q else None), (q[1] if len(q) > 1 else None)
        it["tags"] = (["boots"] if it["boots"] else []) + ((it.get("wrc") or {}).get("badges") or [])
        it["recent"] = ((it.get("history") or [{}])[0] or {}).get("date") or ""
    for it in items.values():
        for c in it.get("recipe") or []:
            if c["slug"] in items and it["slug"] not in items[c["slug"]]["buildsInto"]:
                items[c["slug"]]["buildsInto"].append(it["slug"])

    # Which champions build each item: first 3 items of a CN core build, or boots. One entry per champion + lane.
    for c in champs:
        for bd in c.get("builds", []):
            agg = {}
            for kind, lst in (("core", bd.get("cores", [])), ("boots", bd.get("boots", []))):
                for b in lst:
                    for s in b.get("items", []):
                        a = agg.setdefault(s, {"champ": c["slug"], "role": bd["role"], "pick": 0.0, "wr": None,
                                               "best": -1, "kind": kind, "popular": False})
                        a["pick"] += b.get("pick") or 0
                        if (b.get("pick") or 0) > a["best"]:
                            a.update(best=b.get("pick") or 0, wr=b.get("wr"), popular=b.get("label") == "popular")
            for s, a in agg.items():
                if s in items:
                    a.pop("best")
                    a["pick"] = round(a["pick"], 2)
                    items[s]["users"].append(a)
    for it in items.values():
        it["users"].sort(key=lambda u: -u["pick"])
        it["lanes"] = list(dict.fromkeys(u["role"] for u in it["users"] if u["pick"] >= 5))
        it["component"] = bool(it["buildsInto"]) and not it["boots"] and (it.get("cost") or 0) < 2000
        total = sum(u["pick"] for u in it["users"]) or 1
        sup = sum(u["pick"] for u in it["users"] if u["role"] == "Support") / total
        g = set(it["groups"])
        it["iclass"] = ("support" if it["users"] and sup >= 0.6 else "ap" if "ap" in g
                        else "ad" if g & {"ad", "crit", "as", "armorpen"} else "tank" if g & {"hp", "armor", "mr"} else None)
    return items, match


def build_champions(champs, items, match_item):
    wl_by = {}
    for w in load("wl_champions.json", []):
        for k in (w.get("name"), w["wlSlug"], w.get("riotId")):
            if k:
                wl_by[norm(k)] = w
    videos = load("wl_videos.json", {}).get("videos", {})
    vid_by = {norm(k): k for k in videos}
    china = load("china_top.json", {})

    runes, spells = {}, {}
    for c in champs:
        for bd in c.get("builds", []):
            for r in bd.get("runes", []):
                for x in r["runes"]:
                    runes.setdefault(x["slug"], {"slug": x["slug"], "name": x["name"],
                                                 "icon": asset(f"icons/runes/{x['slug']}.png")})
            for sp in bd.get("spells", []):
                for x in sp["spells"]:
                    spells.setdefault(x["slug"], {"slug": x["slug"], "name": x["name"],
                                                  "icon": asset(f"icons/spells/{x['slug']}.png")})
    rune_by = {norm(r["name"]): r for r in runes.values()}
    spell_by = {norm(s["name"]): s for s in spells.values()}

    champ_by = {}
    for c in champs:
        for k in (c["slug"], c.get("name"), c["slug"].split("-")[0]):
            champ_by.setdefault(norm(k), c["slug"])

    def find_wl(c):
        return wl_by.get(norm(c["slug"])) or wl_by.get(norm(c.get("name"))) or wl_by.get(norm(c["slug"].split("-")[0]))

    for w in wl_by.values():  # wildlegends riot ids (Kaisa, KogMaw, Nunu) -> our slugs
        for c in champs:
            if find_wl(c) is w:
                for k in (w.get("riotId"), w["wlSlug"], w.get("name")):
                    champ_by.setdefault(norm(k), c["slug"])

    def cslug(x):
        return champ_by.get(norm(x.get("id"))) or champ_by.get(norm(x.get("name")))

    def item_ref(name):
        name = EXTRA_ITEMS.get(name, name)
        r = match_item(name)
        it = items.get(r["slug"]) if r else None
        return {"slug": it["slug"] if it else None, "name": it["name"] if it else name,
                "icon": it["icon"] if it else None}

    def named(reg, name):
        r = reg.get(norm(name)) or reg.get(RUNE_ALIAS.get(norm(name), ""))
        return {"name": name, "slug": r["slug"] if r else None, "icon": r["icon"] if r else None}

    classes = {}
    for x in load("wl_classes.json", []):
        for k in (x.get("chave"), x.get("chave_nome"), x.get("nome")):
            if k:
                classes.setdefault(norm(k), x)

    def build_class(bd):
        """ad / ap / tank / support for one lane, from the items its CN core builds actually use."""
        score = {}
        for b in bd.get("cores", []):
            for s in b.get("items", []):
                ic = (items.get(s) or {}).get("iclass")
                if ic:
                    score[ic] = score.get(ic, 0) + (b.get("pick") or 0)
        return max(score, key=score.get) if score else None

    def champ_ref(name):
        sl = champ_by.get(norm(name)) or champ_by.get(norm(name.split(" ")[0]))
        return {"name": name, "slug": sl, "icon": asset(f"icons/champions/{sl}.png") if sl else None}

    # wildriftcore pages saved by hand for a few champions: seed/wrc_champions/<slug>.json (+ <slug>.vi.json)
    def wrc_refs(d):
        for ln in d.get("lanes", []):
            for v in ln["variants"]:
                v["refs"] = [item_ref(n) for n in v["items"]]
                v["draftRefs"] = [champ_ref(n) for n in v.get("draft", [])]
            for x in ln.get("situational", []):
                x["ref"] = item_ref(x["item"])
                x["insteadRef"] = item_ref(x["instead"]) if x.get("instead") else None
            for x in ln.get("vs", []):
                x["ref"], x["foeRef"] = item_ref(x["item"]), champ_ref(x["foe"])
        for r in d.get("runes", []):
            r.update(named(rune_by, r["name"]))
        for x in d.get("sitRunes", []):
            x["fromRef"], x["toRef"] = named(rune_by, x["from"]), named(rune_by, x["to"])
        for x in d.get("counters", {}).get("list", []):
            x["ref"] = champ_ref(x["name"])
        for x in d.get("synergies", {}).get("duos", []):
            x["ref"] = champ_ref(x["name"])
        for cb in d.get("tips", {}).get("combos", []):
            if isinstance(cb, dict):  # spell steps get an icon here; ability steps use the champion's own icons
                cb["spellIcons"] = {st: named(spell_by, st)["icon"] for st in cb["steps"] if norm(st) in spell_by}
        return d

    wrc = {}
    wdir = SEED / "wrc_champions"
    for f in sorted(wdir.glob("*.json")) if wdir.exists() else []:
        if f.name.endswith(".vi.json"):
            continue
        en = wrc_refs(json.loads(f.read_text(encoding="utf-8")))
        fv = f.with_name(f.stem + ".vi.json")
        vi = wrc_refs(json.loads(fv.read_text(encoding="utf-8"))) if fv.exists() else None
        wrc[norm(en["slug"])] = {"en": en, "vi": vi or en, "translated": bool(vi)}  # cho-gath -> chogath

    out = {}
    for c in champs:
        c = dict(c)
        c["name"] = c.get("name") or c["slug"]
        if norm(c["slug"]) in wrc:
            c["wrc"] = wrc[norm(c["slug"])]
        c["icon"] = asset(f"icons/champions/{c['slug']}.png")
        c["splash"] = asset(f"splash/{c['slug']}.jpg")
        c["lanes"] = [b["role"] for b in c.get("builds", [])]
        vk = vid_by.get(norm(c["slug"])) or vid_by.get(norm(c["name"])) or next(
            (v for k, v in vid_by.items() if k.startswith(norm(c["slug"].split("-")[0]))), None)
        if vk:
            # only clips saved in videos/: the app never streams from Riot
            c["videos"] = {k: {"local": f} for k in videos[vk] if (f := asset(f"videos/{vk}-{k}.mp4"))} or None
        w = find_wl(c)
        if not c.get("videos") and w:  # not in the wildlegends index: clips copied in by hand (deploy/riot_videos.py)
            c["videos"] = {k: {"local": f} for k in ("passive", "q", "w", "e", "r")
                           if (f := asset(f"videos/{w['wlSlug']}-{k}.mp4"))} or None
        if w:
            w = json.loads(json.dumps(w))
            for sk in w.get("skills", []):
                sk["icon"] = (asset(f"icons/skills/{w['wlSlug']}-{sk['key']}.webp")
                              or asset(f"icons/skills/{w['wlSlug']}-{sk['key']}.png"))
                sk.pop("iconUrl", None)
            for lst in (w.get("counters") or {}).values():
                for x in lst:
                    x["slug"] = cslug(x)
            m = w.get("matchups") or {}
            for x in (m.get("hard") or []) + (m.get("good") or []):
                x["slug"] = cslug(x)
            w["builds"] = {k: [item_ref(n) for n in v] for k, v in (w.get("builds") or {}).items()}
            for page in w.get("runes") or []:
                for r in page:
                    r.update({k: v for k, v in named(rune_by, r["name"]).items() if k != "name"})
            for sp in w.get("spells") or []:
                sp.update({k: v for k, v in named(spell_by, sp["name"]).items() if k != "name"})
            for rk in w.get("ranks") or []:
                rk.update(positionN=num(rk.get("position")), wrN=num(rk.get("wr")),
                          pickN=num(rk.get("pick")), banN=num(rk.get("ban")))
            c["title"] = w.get("title")
            c["wl"] = w
        cl = (classes.get(norm((w or {}).get("riotId"))) or classes.get(norm(c["slug"])) or classes.get(norm(c["name"]))
              or classes.get(norm(c["slug"].split("-")[0])) or {})
        st = skill_traits((w or {}).get("skills"))
        dmg = {"Physical": "ad", "Magic": "ap"}.get(cl.get("dano_tipo")) or (
            "ap" if st["dmg"]["Magic"] > st["dmg"]["Physical"] else "ad")
        c["traits"] = {"cls": cl.get("tipo"), "alt": cl.get("alt"), "sub": cl.get("subclasses"), "range": cl.get("alcance"),
                       "dmg": dmg, "r": {k: cl.get(v) for k, v in (("dmg", "dano"), ("tough", "resistencia"), ("cc", "controle"),
                                                                    ("mob", "mobilidade"), ("util", "utilidade"))},
                       **{k: st[k] for k in ("heal", "shield", "cc", "mobile", "invuln")}}
        c["bclass"] = {bd["role"]: build_class(bd) for bd in c.get("builds", [])}
        if w:
            ch = china.get(w["wlSlug"]) or {}
            if ch:
                c["china"] = {g: dict(v, players=[dict(p, items=[item_ref(n) for n in p["items"] if n],
                                                       runes=[named(rune_by, n) for n in p["runes"] if n],
                                                       spells=[named(spell_by, n) for n in p["spells"] if n])
                                                  for p in sorted(v["players"], key=lambda p: p.get("rank") or 99)])
                              for g, v in ch.items()}
        for x in c.get("builds", []):
            for lst in (x.get("cores", []), x.get("boots", [])):
                for b in lst:
                    b["refs"] = [{"slug": s, "name": items[s]["name"] if s in items else s,
                                  "icon": items[s]["icon"] if s in items else None} for s in b.get("items", [])]
        out[c["slug"]] = c
    return out, runes, spells


def compact_champ(c):
    w = c.get("wl") or {}
    rk = (w.get("ranks") or [{}])[0]
    pop = (((c.get("builds") or [{}])[0].get("cores") or [{}])[0])
    return {"slug": c["slug"], "name": c["name"], "title": c.get("title"), "icon": c["icon"], "splash": c["splash"],
            "lanes": c["lanes"], "main": w.get("role") or (c["lanes"] or [None])[0],
            "rank": {"label": rk.get("label"), "lane": rk.get("role"), "position": rk.get("positionN"),
                     "wr": rk.get("wrN"), "pick": rk.get("pickN"), "ban": rk.get("banN")} if rk else None,
            "ranks": {r["role"]: {"label": r.get("label"), "lane": r["role"], "position": r.get("positionN"),
                                  "wr": r.get("wrN"), "pick": r.get("pickN"), "ban": r.get("banN")}
                      for r in w.get("ranks") or [] if r.get("role")},
            "cnWr": pop.get("wr"), "cnPick": pop.get("pick"), "hasChina": bool(c.get("china")),
            "hasVideo": bool(c.get("videos")), "traits": c.get("traits"), "bclass": c.get("bclass"),
            "hasWrc": bool(c.get("wrc"))}


def compact_item(it, champs):
    w = it.get("wrc") or {}
    users = [champs[u["champ"]]["name"] for u in it["users"] if u["pick"] >= 5 and u["champ"] in champs]
    kw = " ".join([it["name"], it.get("role") or "", " ".join(it["tags"]), " ".join((it.get("stats") or {}).keys()),
                   " ".join(users)]).lower()
    c = it.get("content") or {}
    return {"slug": it["slug"], "name": it["name"], "cost": it.get("cost"), "icon": it["icon"],
            "groups": it["groups"], "role": it.get("role"), "time": it.get("time"), "tags": it["tags"],
            "boots": it["boots"], "lanes": it["lanes"], "component": it["component"], "recent": it["recent"],
            "summary": {"en": w.get("summary"), "vi": (c.get("summary") or {}).get("vi")} if w.get("summary") else None,
            "hasGuide": bool(it.get("guide") or it.get("content")), "kw": kw}


def main():
    champs = load("rpn_champions.json", [])
    if not champs:
        sys.exit("no champion data: run the crawlers first")
    items, match_item = build_items(champs)
    champions, runes, spells = build_champions(champs, items, match_item)
    now = datetime.now(timezone.utc).astimezone()
    patch = None
    for c in champions.values():
        patch = patch or (c.get("wl") or {}).get("patch")
    bootstrap = {
        "items": sorted((compact_item(it, champions) for it in items.values()), key=lambda x: x["name"]),
        "champions": sorted((compact_champ(c) for c in champions.values()), key=lambda x: x["name"]),
        "runes": runes, "spells": spells,
        "rules": load("situational.json", {}, seed=True).get("rules", []),
        "meta": {"ingested": now.isoformat(timespec="seconds"), "patch": patch,
                 "items": len(items), "champions": len(champions),
                 "withGuide": sum(1 for c in champions.values() if c.get("wl")),
                 "withChina": sum(1 for c in champions.values() if c.get("china")),
                 "withVideo": sum(1 for c in champions.values() if c.get("videos")),
                 "cnUpdated": max((c.get("updated") or "" for c in champions.values()), default="")},
    }
    day = now.date().isoformat()
    with connect() as con:
        con.execute("DELETE FROM docs")
        con.executemany("INSERT INTO docs (kind, slug, data) VALUES ('item', ?, ?)",
                        [(s, json.dumps(it, ensure_ascii=False)) for s, it in items.items()])
        con.executemany("INSERT INTO docs (kind, slug, data) VALUES ('champion', ?, ?)",
                        [(s, json.dumps(c, ensure_ascii=False)) for s, c in champions.items()])
        set_kv("bootstrap", bootstrap, con)
        rows = [(day, c["slug"], rk.get("role"), rk.get("positionN"), rk.get("wrN"), rk.get("pickN"), rk.get("banN"))
                for c in champions.values() for rk in (c.get("wl") or {}).get("ranks") or [] if rk.get("role")]
        con.executemany("INSERT OR REPLACE INTO champ_stats VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
    m = bootstrap["meta"]
    print(f"Ingested {m['items']} items, {m['champions']} champions (guides {m['withGuide']}, "
          f"China top {m['withChina']}, videos {m['withVideo']}), patch {patch}; {len(rows)} stat rows for {day}")


if __name__ == "__main__":
    main()
