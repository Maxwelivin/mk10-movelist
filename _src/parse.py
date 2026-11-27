"""Parse MKKomplete (icemantraveler) MKX PlayStation 4 pages into data.json.

Usage: python -I -X utf8 parse.py <raw_dir> <out_json>
Pages (in raw_dir): mkk_mk10_default_ps.htm (specials/x-ray/finishers/variations),
mkk_combos_mkx_playstation.htm (basic attacks + kombos), mkk_mk10_hidden_brutalities.htm,
mkk_mk10_stage_brutalities.htm
"""
import html
import json
import re
import sys
from pathlib import Path

RAW = Path(sys.argv[1])
OUT = Path(sys.argv[2])

# PS4 notation -> universal tokens (same face-button layout as the other NetherRealm games)
PS_TO_UNI = {"&#9634;": "FP", "&#916;": "BP", "&#10005;": "FK", "O": "BK",
             "L1": "TH", "R1": "SI", "L2": "FS", "R2": "BL"}
DIRS = {"F", "B", "D", "U", "UF", "UB", "DF", "DB"}
BTNS = {"FP", "BP", "FK", "BK", "TH", "SI", "FS", "BL"}
_R = r"(?:Close|Mid|Far|Very Far|Anywhere|Jump|Fullscreen|Sweep Distance|Full Screen)"
RANGE_RE = re.compile(r"\s*\((" + _R + r"(?:\s*[-/]\s*" + _R + r")*)\)\s*(?:\[([^\]]*)\])?\s*$", re.I)
DMG_RE = re.compile(r"\s*\[([\d.]+%?)\]\s*$")


def tokenize(fragment):
    def dir_sub(m):
        d = m.group(1).strip()
        if d not in DIRS:
            raise ValueError(f"unknown dir {d!r}")
        return f"⟦d:{d}⟧"

    def sym_sub(m):
        b = html.unescape(m.group(1)).strip()
        raw = m.group(1).strip()
        if raw in PS_TO_UNI:
            b = PS_TO_UNI[raw]
        elif b in PS_TO_UNI:
            b = PS_TO_UNI[b]
        if b == "START":
            return "START"
        if b not in BTNS:
            raise ValueError(f"unknown button {raw!r}")
        return f"⟦b:{b}⟧"

    s = re.sub(r'<b class="dir[^"]*">([^<]*)</b>', dir_sub, fragment)
    s = re.sub(r'<b class="sym[^"]*">([^<]*)</b>', sym_sub, s)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*\+\s*", " + ", s)
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    s = re.sub(r"\s*,\s*", ", ", s)
    return s


def parse_line(raw):
    sub = raw.lstrip().startswith("&nbsp;")
    text = tokenize(raw)
    if not text:
        return None
    item = {"n": "", "i": ""}
    m = re.match(r"^([^⟦:]+?):\s*(.*)$", text)
    if m:
        item["n"], rest = m.group(1).strip(), m.group(2).strip()
        if not rest:
            return {"h": item["n"]}
    else:
        rest = text
        if not sub and "⟦" not in text:
            item["n"], rest = text, ""
        elif not sub:
            mm = re.match(r"^([A-Z][A-Za-z'’\-]*(?: [A-Z][A-Za-z'’\-]*)+),?\s+(⟦.*)$", text)
            if mm and not mm.group(1).startswith(("Hold", "Press", "Tap")):
                item["n"], rest = mm.group(1), mm.group(2)
            else:
                sub = True
    if item["n"].startswith("*"):
        item["n"] = item["n"].lstrip("*").strip()
        item["star"] = 1
    mm = DMG_RE.search(rest)
    if mm:
        item["dmg"] = mm.group(1)
        rest = rest[:mm.start()]
    mm = re.search(r"\s*\(([^()]*\bDLC\b[^()]*)\)\s*$", rest)  # "(Klassic Fatality Pack 1 DLC)"
    if mm:
        item["dlcn"] = mm.group(1).strip()
        rest = rest[:mm.start()]
    # trailing "(Ninjitsu)" variant tag is handled by the caller (needs the variation names)
    mm = RANGE_RE.search(rest)
    if mm:
        item["r"] = re.sub(r"\s*([-/])\s*", r"\1", mm.group(1))
        if mm.group(2):
            item["rn"] = mm.group(2)
        rest = rest[:mm.start()]
    item["i"] = rest.strip()
    if sub:
        item["sub"] = 1
    return item


def split_chars(src):
    anchors = list(re.finditer(r'<a href="#top" name="([^"]+)">.*?<b>([^<]+)</b>([^<]*)', src))
    out = {}
    for k, a in enumerate(anchors):
        end = anchors[k + 1].start() if k + 1 < len(anchors) else len(src)
        out[a.group(1)] = {"name": a.group(2).strip(), "title": a.group(3).strip(),
                           "block": src[a.start():end]}
    return out


def paras(block):
    for p in re.finditer(r'<p class="(\w+)">(.*?)</p>', block, re.S):
        cls, body = p.group(1), p.group(2)
        hm = re.match(r"\s*<u><b>([^<]*)</b></u>(.*)", body, re.S) or re.match(r"\s*<b>([^<]*)</b>(.*)", body, re.S)
        if not hm:
            yield cls, None, body
            continue
        yield cls, hm.group(1).strip().rstrip(":"), hm.group(2)


def parse_items(body):
    body = body.replace("\n", " ")
    lines = re.split(r"<br\s*/?>", body)
    items = []
    for ln in lines[1:] if False else lines:
        it = parse_line(ln)
        if it and not (it.get("n") == "N/A" and not it.get("i")):
            items.append(it)
    return items


default_src = (RAW / "mkk_mk10_default_ps.htm").read_text(encoding="utf-8", errors="replace")
combo_src = (RAW / "mkk_combos_mkx_playstation.htm").read_text(encoding="utf-8", errors="replace")
hidden_src = (RAW / "mkk_mk10_hidden_brutalities.htm").read_text(encoding="utf-8", errors="replace")
stage_src = (RAW / "mkk_mk10_stage_brutalities.htm").read_text(encoding="utf-8", errors="replace")
main = split_chars(default_src)
combos = split_chars(combo_src)
hidden = split_chars(hidden_src)


def slug(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def tag_variants(items, vnames):
    """Move a trailing '(Ninjitsu)' tag into it['v'] (list of variation names)."""
    base = {re.sub(r"\s*\(.*$", "", v): v for v in vnames}  # Triborg: "Sektor (LK-9T9)" -> "Sektor"
    for it in items:
        if "i" not in it or it.get("h"):
            continue
        it["i"] = re.sub(r"^D, D, ", "⟦d:D⟧, ⟦d:D⟧, ", it["i"])  # source forgot the <b> tags (Bo' Rai Cho)
        m = re.search(r"\s*\(([A-Za-z][^()⟦]*(?:\([^()]*\)?)?)\)?\s*$", it["i"])
        if m:
            raw = m.group(1).strip()
            names = [x.strip() for x in re.split(r"[/,]", raw)]
            if names and all(n in vnames for n in names):
                it["v"] = names
                it["i"] = it["i"][:m.start()].strip()
            else:
                key = re.sub(r"\s*\(.*$", "", raw)
                if key in base and key != raw.strip() and base[key].split("(")[0].strip() == key:
                    it["v"] = [base[key]]
                    it["i"] = it["i"][:m.start()].strip()
        if it["i"].count("(") > it["i"].count(")") and it["i"].rstrip().endswith("⟧"):
            it["i"] += ")"  # source dropped a closing paren before the variation tag


chars = []
for key, d in main.items():
    if key == "top":
        continue
    block = d["block"]
    vnames, vdesc = [], {}
    secs = []
    for cls, title, body in paras(block):
        if cls == "bio" and title == "Variations":
            for m in re.finditer(r"<b>([^<]+)</b><br>\s*(?:&nbsp;)*\s*([^<]*)", body):
                vnames.append(html.unescape(m.group(1)).strip())
                vdesc[vnames[-1]] = html.unescape(m.group(2)).strip()
    dlc = ""
    for cls, title, body in paras(block):
        if cls == "dlc":
            dlc = tokenize(body)
        if cls not in ("specials", "finishers") or not title:
            continue
        items = parse_items("<x>" + body)
        if not items:
            continue
        sec = {"t": title, "items": items}
        if title.startswith("Special Moves"):
            v = title.split("-", 1)[1].strip() if "-" in title else "Default"
            sec["k"], sec["v"] = "special", v
        elif title.startswith("X-Ray"):
            sec["k"] = "xray"
        elif title.startswith("Finishers"):
            sec["k"] = "finish"
        else:
            print("unknown section", key, title)
            continue
        tag_variants(items, vnames)
        secs.append(sec)
    # combos page
    cb = combos.get(key)
    if cb:
        for cls, title, body in paras(cb["block"]):
            if cls != "combos" or not title:
                continue
            items = parse_items("<x>" + body)
            tag_variants(items, vnames)
            if title.startswith("Basic Attacks"):
                secs.append({"t": title, "k": "basic", "items": items})
            else:
                m = re.match(r"Combos\s*-?\s*(.*)$", title)
                names = [x.strip() for x in m.group(1).split("/")] if m else []
                applies = [n for n in names if n and n != "Default"]
                secs.append({"t": title, "k": "kombo", "items": items, "v": applies or None})
    # hidden brutalities
    hb = hidden.get(key)
    if hb:
        for cls, title, body in paras(hb["block"]):
            if cls == "finishers" and title and title.startswith("Hidden"):
                items = parse_items("<x>" + body)
                secs.append({"t": title, "k": "hidden", "items": items})
    chars.append({"id": slug(d["name"]), "name": d["name"], "title": d["title"].strip("()"),
                  "dlc": dlc, "vars": [{"n": n, "d": vdesc[n]} for n in vnames], "secs": secs,
                  "key": key})

# stage brutalities (not per character)
stage = []
for m in re.finditer(r"<b>Brutality: ([^<]+)</b><br>(.*?)(?=<hr class=\"sub\">|$)", stage_src, re.S):
    lines = [html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.split(r"<br\s*/?>", m.group(2))]
    lines = [x for x in lines if x]
    stage.append({"n": m.group(1).strip(), "lines": lines})

data = {"chars": chars, "stage": stage}
OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
rows = sum(len(s["items"]) for c in chars for s in c["secs"])
print(len(chars), "characters;", rows, "rows;", len(stage), "stage brutalities")
for c in chars:
    print(f"{c['id']:<16} vars={[v['n'] for v in c['vars']]} secs={[(s['k'], s.get('v')) for s in c['secs'] if s['k'] in ('kombo',)]}")
