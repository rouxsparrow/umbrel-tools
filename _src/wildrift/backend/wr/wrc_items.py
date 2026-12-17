"""Turn a wildriftcore item page dump (English + Vietnamese) into seed/wrc_items.json.

The dumps are JSON files the owner supplies: {"items": [{"slug", "name", "markdown", ...}]}; the Vietnamese one is
the same pages translated (same layout, Vietnamese headings, "name_en" for the English name). Personal use only:
the output must stay out of any public image or repo (see PLAN.md).

Per item and language: summary, meta (power window, draft cue, looking for), signature, buy/avoid, champion
examples, comparisons (vs another item), common mistakes, build contexts, special family, related items and
champions, FAQ. The "boots" page is an article, not an item card, and is skipped.

    python -m wr.wrc_items /path/to/items_result.json /path/to/items_result_vi.json
"""
import argparse
import json
import re
import sys
from datetime import datetime

from wr.paths import SEED

OUT = SEED / "wrc_items.json"
ITEM_URL = re.compile(r"\]\(https://wildriftcore\.com/[a-z]{2}/items/([a-z0-9-]+)/?\)")
CHAMP_URL = re.compile(r"\]\(https://wildriftcore\.com/[a-z]{2}/champions/([a-z0-9-]+)/[^)]*\)")
IMG = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")
PAIR = re.compile(r"_([^_]+)_\s*\*\*([^*]+)\*\*")

# section markers, English and Vietnamese; "##" is optional (some are plain lines on the page)
MARKERS = {
    "summary": ("Strategic summary", "Tóm tắt chiến thuật"),
    "meta": ("Meta snapshot", "Tình hình meta"),
    "stats": ("Stats", "Chỉ số"),
    "path": ("Build path", "Công thức"),
    "buy": ("Buy when", "Nên mua khi"),
    "avoid": ("Avoid when", "Tránh mua khi"),
    "examples": ("Champion examples", "Tướng tiêu biểu"),
    "compare": ("Comparisons", "So sánh"),
    "mistakes": ("Common mistakes", "Lỗi thường gặp"),
    "contexts": ("Build contexts", "Bối cảnh lên đồ"),
    "family": ("Special family", "Nhóm đặc biệt"),
    "relItems": ("Related items", "Món đồ liên quan"),
    "relChamps": ("Related champions", "Tướng liên quan"),
    "links": ("Related links", "Liên kết liên quan"),
    "faq": ("FAQ", "Câu hỏi thường gặp"),
}
WHICH = {m: k for k, ms in MARKERS.items() for m in ms}
META_KEY = {"Power window": "power", "Thời điểm mạnh": "power", "Draft cue": "cue", "Gợi ý draft": "cue",
            "Looking for": "want", "Cần": "want"}
SIG_KEY = ("Signature", "Đặc trưng")


def clean(s):
    return re.sub(r"\s+", " ", LINK.sub(r"\1", IMG.sub("", s))).strip()


def sections(md):
    """{key: [lines]} by marker; '_head' holds the lines before the first marker."""
    out, cur = {"_head": []}, "_head"
    for raw in (md or "").split("\n"):
        line = raw.strip()
        if not line:
            continue
        title = line[3:].strip() if line.startswith("## ") else line
        if title in WHICH and (line.startswith("## ") or line == title):
            cur = WHICH[title]
            out.setdefault(cur, [])
            continue
        out[cur].append(line)
    return out


def bullets(ls):
    return [clean(l[2:]) for l in ls if l.startswith("- ")]


def titled(ls):
    """'### Title' followed by paragraphs -> [{"title", "text"}]; other lines before the first ### are ignored."""
    out = []
    for l in ls:
        if l.startswith("### "):
            out.append({"title": clean(l[4:]), "champ": (CHAMP_URL.search(l) or [None, None])[1], "text": ""})
        elif out and not l.startswith("![") and not l.startswith("[!["):
            out[-1]["text"] = (out[-1]["text"] + " " + clean(l)).strip()
    return [x for x in out if x["text"]]


def parse(item):
    s = sections(item["markdown"])
    d = {}
    head = s["_head"]
    for l in head:
        pairs = dict(PAIR.findall(l))
        for k in SIG_KEY:
            if k in pairs:
                d["signature"] = pairs[k].strip()
    d["summary"] = [clean(l) for l in s.get("summary", []) if not l.startswith("!")]
    meta = {}
    for l in s.get("meta", []):
        for k, v in PAIR.findall(l):
            if k.strip() in META_KEY:
                meta[META_KEY[k.strip()]] = v.strip()
    d["meta"] = meta
    d["buy"], d["avoid"] = bullets(s.get("buy", [])), bullets(s.get("avoid", []))
    d["examples"] = [{"champ": x["champ"], "name": x["title"], "text": x["text"]} for x in titled(s.get("examples", []))]
    cmp_ = []
    for l in s.get("compare", []):
        slugs = ITEM_URL.findall(l)
        if " vs " in l and len(slugs) >= 2:
            cmp_.append({"vs": slugs[1], "vsName": clean(l.split(" vs ", 1)[1]), "text": ""})
        elif cmp_ and not l.startswith("!["):
            cmp_[-1]["text"] = (cmp_[-1]["text"] + " " + clean(l)).strip()
    d["compare"] = [x for x in cmp_ if x["text"]]
    d["mistakes"] = bullets(s.get("mistakes", []))
    d["contexts"] = [{"title": x["title"], "text": x["text"]} for x in titled(s.get("contexts", []))]
    d["family"] = " · ".join(clean(l) for l in s.get("family", []) if not l.startswith("["))
    d["path"] = [clean(x) for x in " ".join(s.get("path", [])).split("→") if clean(x)]
    d["relItems"] = list(dict.fromkeys(ITEM_URL.findall(" ".join(s.get("relItems", [])))))
    d["relChamps"] = list(dict.fromkeys(CHAMP_URL.findall(" ".join(s.get("relChamps", [])))))
    faq, q = [], None
    for l in s.get("faq", []):
        l = clean(l)
        if q is None and l.endswith("?"):
            q = l
        elif q is not None:
            faq.append({"q": q, "a": l})
            q = None
    d["faq"] = faq
    return {k: v for k, v in d.items() if v}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("en")
    ap.add_argument("vi", nargs="?")
    a = ap.parse_args()
    en = json.load(open(a.en, encoding="utf-8"))
    vi = {i["slug"]: i for i in json.load(open(a.vi, encoding="utf-8"))["items"]} if a.vi else {}
    out, skipped = {}, []
    for it in en["items"]:
        if it["slug"] == "boots" or "## Strategic summary" not in it["markdown"]:
            skipped.append(it["slug"])
            continue
        e = parse(it)
        v = parse(vi[it["slug"]]) if it["slug"] in vi else None
        if v:  # the Vietnamese page must have the same shape, or the two would show different things
            for k in ("compare", "examples", "contexts", "faq", "mistakes", "buy", "avoid"):
                if len(v.get(k, [])) != len(e.get(k, [])):
                    print(f"{it['slug']}: {k} has {len(e.get(k, []))} in English, {len(v.get(k, []))} in Vietnamese",
                          file=sys.stderr)
        out[it["slug"]] = {"name": it["name"], "nameVi": vi.get(it["slug"], {}).get("name"), "en": e, "vi": v or e,
                           "translated": bool(v)}
    # Vietnamese names of every item the pages mention (the item itself, its build path, the items it is compared with),
    # keyed by the English name: the app shows them in Vietnamese mode, components included
    names = {}
    for x in out.values():
        if x["nameVi"]:
            names[x["name"]] = x["nameVi"]
        e, v = x["en"], x["vi"]
        if x["translated"]:
            if len(e.get("path", [])) == len(v.get("path", [])):
                names.update({a: b for a, b in zip(e.get("path", []), v.get("path", [])) if a != b})
            for a, b in zip(e.get("compare", []), v.get("compare", [])):
                if a["vs"] == b["vs"] and a["vsName"] != b["vsName"]:
                    names[a["vsName"]] = b["vsName"]
    # the boots article: tier 2 boots as "### Name" headings, tier 3 in a table "| ...III Name 2200 g | From | ..."
    if "boots" in vi:
        def boots_names(md):
            heads = [l[4:].strip() for l in md.split("\n") if l.startswith("### ")]
            rows = []
            for l in md.split("\n"):
                c = [x.strip() for x in l.split("|")[1:-1]]
                m = re.search(r"III\s+(.+?)\s+\d+\s*g$", IMG.sub("", c[0])) if len(c) > 1 else None
                if m:
                    rows += [m.group(1), c[1]]
            return heads + rows
        be = boots_names(next(i for i in en["items"] if i["slug"] == "boots")["markdown"])
        bv = boots_names(vi["boots"]["markdown"])
        if len(be) == len(bv):
            names.update({a: b for a, b in zip(be, bv) if a != b})
        else:
            print(f"boots: {len(be)} names in English, {len(bv)} in Vietnamese: skipped", file=sys.stderr)
    data = {"updated": datetime.now().date().isoformat(), "items": out, "names": names}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    n = lambda k: sum(1 for x in out.values() if x["en"].get(k))
    print(f"wrc items: {len(out)} items ({sum(x['translated'] for x in out.values())} with Vietnamese), "
          f"compare {n('compare')}, examples {n('examples')}, mistakes {n('mistakes')}, contexts {n('contexts')}, "
          f"faq {n('faq')}, {len(names)} Vietnamese names; skipped {skipped}")


if __name__ == "__main__":
    main()
