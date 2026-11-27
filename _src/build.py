"""Build the single-file MK10 (Mortal Kombat X) PS4 move list page.

Usage: python -I -X utf8 build.py <src_dir> <out_html>
"""
import json
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])
VERSION = "v2"
BUILT = "2026-11-27"
data = json.loads((SRC / "data.json").read_text(encoding="utf-8"))
frames = json.loads((SRC / "frames.json").read_text(encoding="utf-8"))


def nkey(n):
    n = re.sub(r"\([^()]*\)", "", n.lower())
    return re.sub(r"[^a-z0-9]", "", n)


def toks(s, outer_only=True):
    if outer_only:  # drop parenthesised notes such as (Also in Air) but keep (D + FP)
        s = re.sub(r"\([^()]*\)", lambda m: m.group(0) if not re.search(
            r"[A-Za-z]{2}", re.sub(r"⟦[db]:\w+⟧", "", m.group(0))) else "", s)
    out = []
    for t in re.findall(r"⟦[db]:(\w+)⟧", s):
        if t != "BL":
            out.append(t)
    return out


def variant_pick(items, V):
    """Items for variation V: drop other variations' exclusives, and drop base rows whose input an exclusive row replaces."""
    mine = [it for it in items if it.get("v") and V in it["v"]]
    repl = {it["i"] for it in mine if it.get("i") and not it.get("sub")}
    out = []
    for it in items:
        if it.get("v"):
            if V in it["v"]:
                out.append(it)
        elif it.get("i") in repl and not it.get("sub") and it.get("n"):
            continue
        else:
            out.append(it)
    return out


def chain(basics, kombos):
    """Put each kombo string right under the basic attack it starts with."""
    bt = [toks(b.get("i", "")) for b in basics]
    attach, rest = {i: [] for i in range(len(basics))}, []
    for k in kombos:
        kt = toks(k.get("i", ""))
        best = None
        for i, t in enumerate(bt):
            if t and len(kt) > len(t) and kt[:len(t)] == t and (best is None or len(t) > len(bt[best])):
                best = i
        (attach[best] if best is not None else rest).append(k)
    out = []
    for i, b in enumerate(basics):
        out.append(b)
        out += [dict(k, ch=1) for k in attach[i]]
    return out + rest


def segments(s):
    """Split an input string on top-level ', '."""
    segs, depth, cur = [], 0, ""
    for ch in s:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            segs.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        segs.append(cur.strip())
    return segs


def kombo_steps(it, basics):
    idx = {}
    for b in basics:
        t = tuple(toks(b.get("i", "")))
        if t:
            idx.setdefault(t, b["n"])
    steps, named = [], 0
    for k, seg in enumerate(segments(it["i"])):
        t = tuple(toks(seg))
        st = {"i": seg}
        if t in idx:
            st["n"], st["k"] = idx[t], "普通技"
            named += 1
        steps.append(st)
        if k == 0:
            st["h"] = "起手"
        else:
            st["h"] = "前一擊打中後馬上接"
    return steps if named and len(steps) > 1 else None


# ---- frame data ------------------------------------------------------------
FD_KINDS = {"special", "basic", "kombo", "xray"}
SKIP_CATS = {"move-category-23", "move-category-24"}  # fatalities, brutalities
fd_hit = fd_bad = 0
bad_log = []


def attach_fd(c, items, parent_names=True):
    global fd_hit, fd_bad
    recs = [r for r in frames.get(c["id"], []) if r["cat"] not in SKIP_CATS and "type" in r]
    by = {}
    for r in recs:
        by.setdefault(nkey(r["n"]), []).append(r)
    parent = None
    for it in items:
        if not it.get("n") or it.get("h"):
            continue
        if not it.get("sub"):
            parent = it["n"]
        cand_names = [nkey(it["n"])]
        if it.get("sub") and parent:
            cand_names.append(nkey(parent + "-" + it["n"]))
        cands = [r for n in cand_names for r in by.get(n, [])]
        if not cands or "fd" in it:
            continue
        mine = toks(it.get("i", ""))
        pick = None
        for r in cands:
            theirs = toks(r["i"], False)
            if (theirs and (mine[:len(theirs)] == theirs or theirs[:len(mine)] == mine)) or (not mine and it.get("sub")):
                pick = r
                break
        if not pick:
            strip = lambda xs: [x for x in xs if x not in ("U", "UF")]
            for r in cands:
                a, b = strip(mine), strip(toks(r["i"], False))
                if a and a == b:
                    pick = r
                    break
        if not pick:
            fd_bad += 1
            bad_log.append(f"{c['id']:<16} {it['n']:<28} mine={' '.join(mine)}  aog={[' '.join(toks(r['i'], False)) for r in cands]}")
            continue
        fd = {"t": pick["type"]}
        for k in ("su", "act", "rec", "hit", "blk", "dmg", "bdmg", "cxl"):
            if pick.get(k) not in (None, ""):
                fd[k] = pick[k]
        it["fd"] = fd
        fd_hit += 1


# ---- characters ------------------------------------------------------------
BASE_NOTE = {"shinnok": "Boss／通關故事模式解鎖"}
chars = []
for c in data["chars"]:
    secs = c["secs"]
    vnames = [v["n"] for v in c["vars"]]
    basic = next((s for s in secs if s["k"] == "basic"), {"items": []})["items"]
    kombos = [s for s in secs if s["k"] == "kombo"]
    for s in secs:
        if s["k"] in FD_KINDS:
            attach_fd(c, s["items"])
    pv = {}
    for V in vnames:
        b = variant_pick(basic, V)
        k = []
        for s in kombos:
            if s["v"] is None or V in s["v"]:
                k += variant_pick(s["items"], V)
        for it in k:
            st = kombo_steps(it, b)
            if st:
                it["steps"] = st
        groups = [{"h": "BASIC ATTACKS", "items": b}]
        kgroups = [{"h": "KOMBO ATTACKS", "items": k}]
        sp = next((s for s in secs if s["k"] == "special" and s["v"] == V), None)
        if not sp:
            sp = next((s for s in secs if s["k"] == "special" and s["v"] == "Default"), None)
        sgroups = []
        if sp:
            sgroups.append({"h": "SPECIAL MOVES · " + V.upper(), "items": sp["items"]})
        xr = next((s for s in secs if s["k"] == "xray"), None)
        if xr:
            sgroups.append({"h": "X-RAY ATTACK", "items": xr["items"]})
        fat, bru, hid = [], [], []
        fin = next((s for s in secs if s["k"] == "finish"), None)
        cur = None
        for it in (fin["items"] if fin else []):
            if not it.get("sub"):
                nm = it.get("n", "")
                cur = bru if nm.startswith("Brutality") else fat
            (cur if cur is not None else fat).append(it)
        for grp in (bru,):  # restriction tag per brutality: "Only Available in X Variation"
            vr = None
            for it in grp:
                if not it.get("sub"):
                    vr = None
                    it["_row"] = True
                else:
                    m = re.match(r"Only (?:Available )?[Ii]n (.+?) Variation", it.get("i", ""))
                    if m:
                        vr = m.group(1).strip()
                        # attach to the previous main row
                        for prev in reversed(grp[:grp.index(it)]):
                            if prev.get("_row"):
                                prev["vr"] = vr
                                break
        hb = next((s for s in secs if s["k"] == "hidden"), None)
        hid = hb["items"] if hb else []
        for g in (fat, bru, hid):
            for it in g:
                it.pop("_row", None)
        fgroups = [{"h": "FATALITIES", "items": fat}]
        if bru:
            fgroups.append({"h": "BRUTALITIES", "items": bru, "fold": 1})
        if hid:
            fgroups.append({"h": "HIDDEN BRUTALITIES", "items": hid, "fold": 1})
        pv[V] = [{"id": "basic", "t": "BASIC", "groups": groups},
                 {"id": "kombo", "t": "KOMBOS", "groups": kgroups},
                 {"id": "special", "t": "SPECIAL MOVES", "groups": sgroups},
                 {"id": "finish", "t": "FINISHING MOVES", "groups": fgroups}]
    dlc = bool(c["title"]) and c["title"] not in ("Boss/Unlockable - Complete Story Mode",)
    chars.append({"id": c["id"], "name": c["name"], "title": c["title"], "dlc": c["dlc"],
                  "pack": "dlc" if dlc else "base", "vars": c["vars"], "pv": pv})

# triborg's two display names
print(f"frame data attached: {fd_hit}; name matched but input differs: {fd_bad}")
(SRC / "frames_match_report.txt").write_text("\n".join(bad_log), encoding="utf-8")

meta = {"built": BUILT, "version": VERSION, "fd_count": fd_hit, "stage": data["stage"]}
payload = json.dumps({"chars": chars, "meta": meta}, ensure_ascii=False, separators=(",", ":"))
tpl = (SRC / "template.html").read_text(encoding="utf-8")
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(tpl.replace("/*__DATA__*/null", payload), encoding="utf-8")
PWA = SRC / "pwa"
if PWA.exists():
    for f in ("manifest.webmanifest", "icon-192.png", "icon-512.png", "apple-touch-icon.png"):
        if (PWA / f).exists():
            (OUT.parent / f).write_bytes((PWA / f).read_bytes())
    if (PWA / "sw.js").exists():
        (OUT.parent / "sw.js").write_text((PWA / "sw.js").read_text(encoding="utf-8").replace("__VERSION__", VERSION), encoding="utf-8")
print(f"{len(chars)} chars -> {OUT} ({OUT.stat().st_size // 1024} KB)")
