"""Merge the crawled JSON (var/data) and Claude-written content (seed/) into SQLite.

    python -m wr.ingest

Items:     riftpatchnotes stats + wildriftcore summary + Claude's guide/content + which champions build them.
Champions: riftpatchnotes CN builds + wildlegends guide + China top players + videos + splash.
Also records tonight's win/pick/ban rates in champ_stats, for trends.
"""
import json
import re
import unicodedata
import shutil
import sys
from datetime import datetime, timedelta, timezone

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


TREE_EN = {"domination": "Domination", "precision": "Precision", "resolve": "Resolve", "inspiration": "Inspiration"}


def add_rune_board(runes, rune_by, wl_by):
    """Every rune of the rune page (wildlegends' layout, Portuguese names) into the rune registry, with its
    description where a guide has one; returns the layout as rune slugs, or None without layout data."""
    layout = load("wl_rune_layout.json", None)
    pt_en = {norm(k): v for k, v in (load("wl_names.json", {}).get("rune") or {}).items()}
    pt_en.setdefault(norm("perseveranca"), "Perseverance")
    files = {norm(f.stem): f.stem for f in (ROOT / "icons" / "runes").glob("*.png")}
    descs = {}
    for w in wl_by.values():
        for page in w.get("runes") or []:
            for r in page:
                if r.get("desc"):
                    d = {"short": r.get("short"), "desc": r["desc"]}
                    descs.setdefault(norm(r["name"]), d)
                    descs.setdefault(RUNE_ALIAS.get(norm(r["name"]), ""), d)  # Summon Aery -> aery
    for r in runes.values():
        r.update(descs.get(norm(r["name"]), {}))
    if not layout:
        return None

    def slug_of(pt):
        en = pt_en.get(norm(pt)) or pt
        n = norm(en)
        r = rune_by.get(n) or rune_by.get(RUNE_ALIAS.get(n, ""))
        if not r:
            stem = files.get(n) or next((v for k, v in files.items() if k in n or n in k), None)
            slug = stem or re.sub(r"[^a-z0-9]+", "-", en.lower()).strip("-")
            r = runes.get(slug) or {"slug": slug, "name": en.title() if en.isupper() else en,
                                    "icon": asset(f"icons/runes/{slug}.png"), **descs.get(n, {})}
            runes[slug] = r
            rune_by[n] = r
        return r["slug"]

    return {"keystones": [slug_of(x) for x in layout["essentialRunes"]],
            "trees": [{"id": k, "name": TREE_EN.get(k, t.get("label")), "rows": [[slug_of(x) for x in row] for row in t["rows"]]}
                      for k, t in layout["trees"].items()]}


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

    items, used, wslug = {}, set(), {}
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
        wslug[w["slug"]] = it["slug"]
    for r in rpn:
        if r["slug"] not in used and r["slug"] not in items:
            items[r["slug"]] = dict(r, rpnUrl=r.get("source"))

    # wr-meta /items/ page: one tip per item, keyed by name (translated through seed/wm_vi.json)
    WM_ALIAS = {"dominiksregards": "lorddominiksregards", "hextechroketbelt": "hextechrocketbelt",
                "staffofflowingwaters": "staffofflowingwater", "immortaltreds": "immortaltreads"}  # wr-meta spellings
    wm_tips = {WM_ALIAS.get(norm(k), norm(k)): v for k, v in (load("wrmeta.json", {}).get("itemTips") or {}).items()}
    wm_vi_items = load("wm_vi.json", {}, seed=True)
    for it in items.values():
        it.pop("source", None)
        if (tip := wm_tips.get(norm(it["name"]))):
            it["wmTip"] = {"en": tip, "vi": wm_vi_items.get(tip, tip)}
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
    # full wildriftcore item pages (seed/wrc_items.json, from wr.wrc_items): comparisons, champion examples, contexts...
    wraw = load("wrc_items.json", {}, seed=True)
    wfull = wraw.get("items") or {}
    vi_names = {norm(k): v for k, v in (wraw.get("names") or {}).items()}
    cslug = {norm(c["slug"]): c["slug"] for c in champs}
    for ws, x in wfull.items():
        it = items.get(wslug.get(ws) or ws)
        if not it:
            continue
        for lang in ("en", "vi"):
            d = x[lang]
            for cm in d.get("compare", []):
                cm["vs"] = wslug.get(cm["vs"], cm["vs"])
            for ex in d.get("examples", []):
                ex["champ"] = cslug.get(norm(ex.get("champ"))) if ex.get("champ") else None
            d["relItems"] = [wslug.get(r, r) for r in d.get("relItems", [])]
            d["relChamps"] = [cslug[norm(r)] for r in d.get("relChamps", []) if norm(r) in cslug]
        it["wrcFull"] = {"en": x["en"], "vi": x["vi"], "translated": x.get("translated")}
        if x.get("nameVi"):
            it["nameVi"] = x["nameVi"]
    for it in items.values():
        if not it.get("nameVi") and norm(it["name"]) in vi_names:
            it["nameVi"] = vi_names[norm(it["name"])]
    # names the wildriftcore translation lacks (mostly components), looked up once on wildriftmeta.com/vi
    extra_vi = load("item_names_vi.json", {}, seed=True).get("names") or {}
    for it in items.values():
        if not it.get("nameVi") and extra_vi.get(it["slug"]):
            it["nameVi"] = extra_vi[it["slug"]]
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
    rune_layout = add_rune_board(runes, rune_by, wl_by)
    # Vietnamese names and texts for runes and summoner spells (seed/runes_vi.json, translated by hand)
    rv = load("runes_vi.json", {}, seed=True)
    for slug, t in (rv.get("runes") or {}).items():
        if slug in runes:
            runes[slug].update({k + "Vi": v for k, v in t.items() if v})
    for slug, t in (rv.get("spells") or {}).items():
        if slug in spells:
            spells[slug].update({"nameVi": t["name"], "descVi": t["desc"], "desc": spells[slug].get("desc") or t.get("descEn")})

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
        if not it:  # not on riftpatchnotes (e.g. the jungle starter Shimmering Spark): an icon saved in overrides/
            return {"slug": None, "name": name,
                    "icon": asset(f"icons/overrides/{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}.png")}
        return {"slug": it["slug"], "name": it["name"], "icon": it["icon"]}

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

    tencent = tencent_stats()

    # wr-meta.com guides (per-lane builds, runes, skill order) and ranked tiers: data/wrmeta.json, wr.crawlers.wrmeta
    wmraw = load("wrmeta.json", {})
    wm_vi = load("wm_vi.json", {}, seed=True)
    skill_vi = load("skill_vi.json", {}, seed=True)

    def skill_desc_vi(desc):
        # line by line: the tag line stays (the app translates tags), other lines from the dictionary
        out = []
        for i, l in enumerate((desc or "").split("\n")):
            out.append(l if (i == 0 and l.startswith("[")) else skill_vi.get(l.strip(), l))
        return "\n".join(out)
    WM_TEXT = {"tips", "text", "why", "tip", "itemTips", "desc", "short", "effect", "signals"}
    WM_SKIP = {"name", "label", "icon", "url", "key", "kind", "slug", "tier", "trend", "difficulty", "tone", "join",
               "title", "effects", "spell"}

    def wm_translate(o, d, key=None):
        if isinstance(o, dict):
            return {k: wm_translate(v, d, k if k in WM_TEXT else (None if k in WM_SKIP else key)) for k, v in o.items()}
        if isinstance(o, list):
            return [wm_translate(v, d, key) for v in o]
        return d.get(o, o) if isinstance(o, str) and key else o

    wm_by = {}
    for k, g in (wmraw.get("champions") or {}).items():
        for key in (k, g.get("name")):
            sl = champ_by.get(norm(key)) or champ_by.get(norm((key or "").split("&")[0]))
            if sl:
                wm_by.setdefault(sl, k)

    def wm_item(x):
        if x.get("join"):
            return x
        r = item_ref(x["name"])
        if not r["icon"]:
            r["icon"] = "/" + x["icon"] if x.get("icon") else None
        out = dict(x, **r)
        if x.get("alts"):
            out["alts"] = [wm_item(a) for a in x["alts"]]
        return out

    def wm_named(reg, x):
        r = named(reg, x["name"])
        return dict(x, slug=r["slug"], icon=r["icon"] or ("/" + x["icon"] if x.get("icon") else None),
                    **({"alts": [wm_named(reg, a) for a in x["alts"]]} if x.get("alts") else {}))

    def wm_guide(g):
        g = json.loads(json.dumps(g))
        for ln in g.get("lanes", {}).values():
            for k in ("start", "core", "boots", "example"):
                ln[k] = [wm_item(x) for x in ln.get(k) or []]
            ln["spells"] = [wm_named(spell_by, x) for x in ln.get("spells") or []]
            r = ln.get("runes") or {}
            if r.get("keystone"):
                r["keystone"] = wm_named(rune_by, r["keystone"])
            for pth in r.get("paths") or []:
                pth["runes"] = [wm_named(rune_by, x) for x in pth["runes"]]
        for row in g.get("counterItems") or []:  # Ignite sits among the items there: a spell
            row["items"] = [dict(wm_named(spell_by, x), spell=True) if norm(x["name"]) in spell_by else wm_item(x) for x in row["items"]]
        for cb in g.get("combos") or []:
            for st in cb["steps"]:
                st["icon"] = "/" + st["icon"] if st.get("icon") else None
        return g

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
                if skill_vi:
                    sk["descVi"] = skill_desc_vi(sk.get("desc"))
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
            # free-form author notes (Build Notes, Runes, Change History...): their icons are lost in scraping, which
            # leaves broken sentences, and what they say is in the structured sections already
            w.pop("tips", None)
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
        tx = tencent.get(norm(c["slug"]))
        if tx:
            c["tx"] = tx
        wk = wm_by.get(c["slug"])
        if wk:
            if (wmraw.get("guides") or {}).get(wk):
                c["wm"] = wm_guide(wmraw["guides"][wk])
                if wm_vi:  # Vietnamese copy from seed/wm_vi.json (translate/wm_texts.py); untranslated stays English
                    c["wmVi"] = wm_translate(c["wm"], wm_vi)
            if (wmraw.get("stats") or {}).get(wk):
                c["wmStats"] = wmraw["stats"][wk]  # {bracket: {lane: {tier, win, pick, ban, trend, score}}}
        for x in c.get("builds", []):
            for lst in (x.get("cores", []), x.get("boots", [])):
                for b in lst:
                    b["refs"] = [{"slug": s, "name": items[s]["name"] if s in items else s,
                                  "icon": items[s]["icon"] if s in items else None} for s in b.get("items", [])]
        out[c["slug"]] = c
    return out, runes, spells, rune_layout


TX_ALIAS = {"monkeyking": "wukong", "nunu": "nunuwillump"}  # Tencent's poster key -> our slug, where they differ


def tencent_stats():
    """{norm(slug): {bracket: {lane: {wr, pick, ban, rank, tier, of}}}} from data/tencent.json (official CN stats)."""
    t = load("tencent.json", {})
    heroes = t.get("heroes") or {}
    out = {}
    for b, lanes in (t.get("stats") or {}).items():
        for lane, rows in lanes.items():
            for r in rows:
                key = norm((heroes.get(r["id"]) or {}).get("key"))
                if not key:
                    continue
                key = TX_ALIAS.get(key, key)
                out.setdefault(key, {}).setdefault(b, {})[lane] = {
                    "wr": r["wr"], "pick": r["pick"], "ban": r["ban"], "rank": r["rank"], "tier": r["tier"], "of": len(rows)}
    return out


BOOTS_HINT = re.compile(r"boots|greaves|treads|steelcaps|shoes", re.I)


def popular_builds(con, champions, items, days=30):
    """Most used builds and item usage from the China top players seen over the last `days` nights.

    Each night's players are kept in china_snap; a player counts once, with the build of the last night they were
    seen. Win rates are the player's overall rate on the champion, weighted by their games: not the rate of the build
    itself, which the source does not give."""
    since = (datetime.now(timezone.utc).date() - timedelta(days=days)).isoformat()
    rows = con.execute("SELECT day, champ, grp, player, data FROM china_snap WHERE day >= ? ORDER BY day", (since,))
    latest = {}
    for r in rows:
        latest[(r["champ"], r["grp"], r["player"])] = (r["day"], json.loads(r["data"]))
    groups = {}
    for (champ, grp, _), (day, p) in latest.items():
        groups.setdefault((champ, grp), []).append((day, p))

    def ref(x):
        it = items.get(x.get("slug")) if x.get("slug") else None
        return {"slug": it["slug"], "name": it["name"], "icon": it["icon"]} if it else x

    def is_boots(x):
        it = items.get(x.get("slug")) if x.get("slug") else None
        return bool(it["boots"]) if it else bool(BOOTS_HINT.search(x.get("name") or ""))

    def wr_of(ps):
        g = sum(p.get("games") or 0 for p in ps)
        return (round(sum((p.get("games") or 0) * (p.get("wr") or 0) for p in ps) / g, 1) if g else None), g

    out = {}
    for (champ, grp), lst in groups.items():
        players = [p for _, p in lst if p.get("items")]
        if not players:
            continue
        n = len(players)
        builds, usage, boots = {}, {}, {}
        for p in players:
            refs = [ref(x) for x in p["items"]]
            core = [x for x in refs if not is_boots(x)]
            bt = next((x for x in refs if is_boots(x)), None)
            key = tuple(x.get("slug") or x["name"] for x in core[:3])
            if len(key) >= 2:
                b = builds.setdefault(key, {"items": core[:3], "players": [], "boots": {}})
                b["players"].append(p)
                if bt:
                    b["boots"][bt.get("slug") or bt["name"]] = bt
            for i, x in enumerate(core):
                u = usage.setdefault(x.get("slug") or x["name"], {"item": x, "players": [], "slot": [0, 0, 0]})
                u["players"].append(p)
                if i < 3:
                    u["slot"][i] += 1
            if bt:
                boots.setdefault(bt.get("slug") or bt["name"], {"item": bt, "players": []})["players"].append(p)
        blist = []
        for b in builds.values():
            wr, g = wr_of(b["players"])
            blist.append({"items": b["items"], "players": len(b["players"]), "share": round(100 * len(b["players"]) / n, 1),
                          "wr": wr, "games": g})
        blist.sort(key=lambda x: (-x["players"], -x["games"]))
        ilist = []
        for u in usage.values():
            wr, g = wr_of(u["players"])
            ilist.append({"item": u["item"], "players": len(u["players"]), "share": round(100 * len(u["players"]) / n, 1),
                          "wr": wr, "games": g, "slot": u["slot"]})
        ilist.sort(key=lambda x: (-x["players"], -x["games"]))
        bootl = []
        for u in boots.values():
            wr, g = wr_of(u["players"])
            bootl.append({"item": u["item"], "players": len(u["players"]), "share": round(100 * len(u["players"]) / n, 1),
                          "wr": wr, "games": g})
        bootl.sort(key=lambda x: (-x["players"], -x["games"]))
        days_seen = sorted({d for d, _ in lst})
        out.setdefault(champ, {})[grp] = {"players": n, "since": days_seen[0], "until": days_seen[-1],
                                          "nights": len(days_seen), "builds": blist[:8], "items": ilist, "boots": bootl[:6]}
    for c in champions.values():
        wl = (c.get("wl") or {}).get("wlSlug")
        if wl and wl in out:
            c["popular"] = out[wl]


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
            "hasWrc": bool(c.get("wrc")), "tx": c.get("tx"),
            "wmTier": {b: {ln: v.get("tier") for ln, v in lanes.items()} for b, lanes in (c.get("wmStats") or {}).items()},
            # wr-meta ranked stats for the tier list page (brackets the app shows)
            "wm": {b: {ln: {k: v.get(k) for k in ("tier", "win", "pick", "ban", "trend", "score")} for ln, v in lanes.items()}
                   for b, lanes in (c.get("wmStats") or {}).items() if b in ("2", "3", "4")} or None}


def compact_item(it, champs):
    w = it.get("wrc") or {}
    users = [champs[u["champ"]]["name"] for u in it["users"] if u["pick"] >= 5 and u["champ"] in champs]
    kw = " ".join([it["name"], it.get("nameVi") or "", it.get("role") or "", " ".join(it["tags"]), " ".join((it.get("stats") or {}).keys()),
                   " ".join(users)]).lower()
    c = it.get("content") or {}
    wf = it.get("wrcFull") or {}
    return {"slug": it["slug"], "name": it["name"], "nameVi": it.get("nameVi"), "cost": it.get("cost"), "icon": it["icon"],
            "groups": it["groups"], "role": it.get("role"), "time": it.get("time"), "tags": it["tags"],
            "boots": it["boots"], "lanes": it["lanes"], "component": it["component"], "recent": it["recent"],
            "summary": ({"en": (wf.get("en", {}).get("summary") or [w.get("summary")])[0],
                         "vi": (wf.get("vi", {}).get("summary") or [(c.get("summary") or {}).get("vi")])[0]}
                        if w.get("summary") or wf else None),
            "hasGuide": bool(it.get("guide") or it.get("content")), "kw": kw}


def apply_seed_inbox():
    """Files sent by deploy/upload-seed.py --changed land in <data>/seed-inbox/<stamp>/{seed,icons}/..., because Umbrel's
    file upload never replaces a file. Move them over the old ones (oldest stamp first), then drop the inbox."""
    inbox = ROOT / "seed-inbox"
    if not inbox.is_dir():
        return 0
    n = 0
    for stamp in sorted(x for x in inbox.iterdir() if x.is_dir()):
        for f in sorted(stamp.rglob("*")):
            if not f.is_file() or f.name == ".DS_Store":
                continue
            rel = f.relative_to(stamp)
            if rel.parts[0] == "seed":
                dest = SEED.joinpath(*rel.parts[1:])
            elif rel.parts[0] == "icons":
                dest = ROOT / rel
            else:
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(f, dest)
            n += 1
        shutil.rmtree(stamp, ignore_errors=True)
    if n:
        print(f"Seed inbox: {n} files updated")
    return n


def attach_patches(champions, items):
    """Patch notes (crawlers/patches.py): each champion's changes, newest first, and the newest patch's change list
    (champion/item slug -> Buff/Nerf/Change/New) for the "changed this patch" badges and the pinned-changes notice."""
    pdata = load("patches.json", {}).get("patches") or []
    for p in pdata:
        for e in p["champions"]:
            if e["slug"] in champions:
                champions[e["slug"]].setdefault("patches", []).append(
                    {"version": p["version"], "date": p["date"], **{k: e[k] for k in ("type", "note", "sections")}})
    p = next((p for p in pdata if p["champions"] or p["items"]), None)
    if not p:
        return None
    return {"version": p["version"], "date": p["date"], "url": p["url"],
            "champions": {e["slug"]: e["type"] for e in p["champions"] if e["slug"] in champions},
            "items": {e["slug"]: e["type"] for e in p["items"] if e["slug"] in items}}


def main():
    apply_seed_inbox()
    champs = load("rpn_champions.json", [])
    if not champs:
        sys.exit("no champion data: run the crawlers first")
    items, match_item = build_items(champs)
    champions, runes, spells, rune_layout = build_champions(champs, items, match_item)
    now = datetime.now(timezone.utc).astimezone()
    latest = attach_patches(champions, items)
    patch = None
    for c in champions.values():
        patch = patch or (c.get("wl") or {}).get("patch")
    bootstrap = {
        "items": sorted((compact_item(it, champions) for it in items.values()), key=lambda x: x["name"]),
        "champions": sorted((compact_champ(c) for c in champions.values()), key=lambda x: x["name"]),
        "runes": runes, "spells": spells, "runeLayout": rune_layout,
        "rules": load("situational.json", {}, seed=True).get("rules", []),
        "meta": {"ingested": now.isoformat(timespec="seconds"), "patch": patch,
                 "wmUpdated": load("wrmeta.json", {}).get("statsUpdated"),
                 "items": len(items), "champions": len(champions),
                 "withGuide": sum(1 for c in champions.values() if c.get("wl")),
                 "withChina": sum(1 for c in champions.values() if c.get("china")),
                 "withVideo": sum(1 for c in champions.values() if c.get("videos")),
                 "cnUpdated": max((c.get("updated") or "" for c in champions.values()), default=""),
                 "latestPatch": latest},
    }
    day = now.date().isoformat()
    with connect() as con:
        snaps = []
        for c in champions.values():
            wl = (c.get("wl") or {}).get("wlSlug")
            for g, v in (c.get("china") or {}).items():
                d = (v.get("read") or day)[:10]
                snaps += [(d, wl, g, p["name"], json.dumps({k: p.get(k) for k in ("items", "games", "wr", "points", "rank")},
                                                            ensure_ascii=False))
                          for p in v.get("players") or [] if p.get("name")]
        con.executemany("INSERT OR REPLACE INTO china_snap VALUES (?, ?, ?, ?, ?)", snaps)
        popular_builds(con, champions, items)
        txday = load("tencent.json", {}).get("day") or day
        con.executemany("INSERT OR REPLACE INTO tx_stats VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        [(txday, b, c["slug"], ln, x["wr"], x["pick"], x["ban"], x["rank"], x["tier"])
                         for c in champions.values() for b, lanes in (c.get("tx") or {}).items() for ln, x in lanes.items()])
        bootstrap["meta"]["txDay"] = txday
        bootstrap["meta"]["withTx"] = sum(1 for c in champions.values() if c.get("tx"))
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
