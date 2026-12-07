#!/usr/bin/env python3
"""Stdlib DXF extractor (ASCII DXF). Expands BLOCK/INSERT with scale/rotation/translation.
Usage: dxf_extract.py plan.dxf -o extracted.json
Output keys: units, to_m, layers, warnings, texts, room_labels, glazing_lines, door_polylines, door_lines,
wall_polygons, closed_polylines, bbox. Nothing is guessed: items without enough geometry are listed in warnings."""
import re, sys, json, math, argparse
INSUNITS = {0: ("unitless", None), 1: ("inch", 0.0254), 2: ("foot", 0.3048), 4: ("mm", 0.001), 5: ("cm", 0.01), 6: ("m", 1.0)}
AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:m2|m²|sqm|sq\.?\s*m|م2|م²)", re.I)
GLAZ = re.compile(r"GLAZ|WIN|GLASS|زجاج|نواف", re.I); DOOR = re.compile(r"DOOR|باب", re.I); WALL = re.compile(r"WALL|جدار|حائط", re.I)

def read_pairs(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8", "cp1256", "latin-1"):
        try: txt = raw.decode(enc); break
        except UnicodeDecodeError: continue
    lines = txt.splitlines(); out = []
    for i in range(0, len(lines) - 1, 2):
        try: out.append((int(lines[i].strip()), lines[i + 1].strip()))
        except ValueError: pass
    return out

def parse(pairs):
    header, blocks, ents, i, n = {}, {}, [], 0, len(pairs)
    sect = None; cur_block = None; cur = None; poly = None
    def flush():
        nonlocal cur, poly
        if cur is None: return
        if cur["type"] == "BLOCKHDR": cur = None; return
        tgt = blocks[cur_block]["ents"] if sect == "BLOCKS" and cur_block else ents
        if cur["type"] == "POLYLINE": poly = cur; return
        if cur["type"] == "VERTEX" and poly is not None:
            poly["pts"].append((cur["x"], cur["y"])); cur = None; return
        if cur["type"] == "SEQEND" and poly is not None:
            tgt.append(poly); poly = None; cur = None; return
        tgt.append(cur); cur = None
    while i < n:
        c, v = pairs[i]; i += 1
        if c == 0 and v == "SECTION":
            flush(); sect = pairs[i][1]; i += 1; continue
        if c == 0 and v == "ENDSEC": flush(); sect = None; continue
        if sect == "HEADER":
            if c == 9: key = v
            elif c == 70 and key == "$INSUNITS": header["INSUNITS"] = int(v)
            continue
        if sect not in ("BLOCKS", "ENTITIES"): continue
        if c == 0:
            flush()
            if v == "BLOCK": cur_block = None; cur = {"type": "BLOCKHDR"}; continue
            if v == "ENDBLK": cur_block = None; cur = None; continue
            cur = {"type": v, "layer": "0", "pts": [], "flags": 0, "text": "", "sx": 1.0, "sy": 1.0, "rot": 0.0, "x": 0.0, "y": 0.0}
            continue
        if cur is None: continue
        t = cur["type"]
        if t == "BLOCKHDR":
            if c == 2: cur_block = v; blocks[v] = {"ents": [], "bx": 0.0, "by": 0.0}
            elif c == 10 and cur_block: blocks[cur_block]["bx"] = float(v)
            elif c == 20 and cur_block: blocks[cur_block]["by"] = float(v)
            continue
        if c == 8: cur["layer"] = v
        elif c == 70: cur["flags"] = int(float(v))
        elif c == 2 and t == "INSERT": cur["name"] = v
        elif c in (1, 3) and t in ("TEXT", "MTEXT", "ATTRIB"): cur["text"] += v
        elif c == 41: cur["sx"] = float(v)
        elif c == 42: cur["sy"] = float(v)
        elif c == 50: cur["rot"] = float(v)
        elif c == 10:
            cur["x"] = float(v)
            if t == "LWPOLYLINE": cur.setdefault("_pend", True); cur["pts"].append([float(v), None])
            elif t == "LINE": cur["pts"] = [[float(v), None], None]
        elif c == 20:
            cur["y"] = float(v)
            if t == "LWPOLYLINE" and cur["pts"] and cur["pts"][-1][1] is None: cur["pts"][-1][1] = float(v)
            elif t == "LINE" and cur["pts"] and cur["pts"][0] and cur["pts"][0][1] is None: cur["pts"][0][1] = float(v)
        elif c == 11 and t == "LINE": cur["x2"] = float(v)
        elif c == 21 and t == "LINE": cur["y2"] = float(v)
    flush()
    return header, blocks, ents

def xf(p, ox, oy, sx, sy, rot, bx, by):
    x, y = (p[0] - bx) * sx, (p[1] - by) * sy; r = math.radians(rot)
    return (ox + x * math.cos(r) - y * math.sin(r), oy + x * math.sin(r) + y * math.cos(r))

def flatten(ents, blocks, depth=0, T=(0, 0, 1, 1, 0, 0, 0), out=None, warns=None):
    out = [] if out is None else out
    for e in ents:
        t = e["type"]
        if t == "INSERT":
            b = blocks.get(e.get("name"))
            if not b: warns.append(f"INSERT of undefined block {e.get('name')}"); continue
            if depth >= 6: warns.append("block nesting >6 skipped"); continue
            o = xf((e["x"], e["y"]), *T)
            nt = (o[0], o[1], e["sx"] * T[2], e["sy"] * T[3], e["rot"] + T[4], b["bx"], b["by"])
            flatten(b["ents"], blocks, depth + 1, nt, out, warns); continue
        g = dict(type=t, layer=e["layer"], flags=e["flags"], text=e["text"])
        if t == "LINE" and e["pts"] and e["pts"][0] and e["pts"][0][1] is not None and "x2" in e:
            g["pts"] = [xf(e["pts"][0], *T), xf((e["x2"], e.get("y2", 0.0)), *T)]
        elif t in ("LWPOLYLINE", "POLYLINE"):
            g["pts"] = [xf(p, *T) for p in e["pts"] if p[1] is not None]
        elif t in ("TEXT", "MTEXT", "ATTRIB"):
            g["pts"] = [xf((e["x"], e["y"]), *T)]
            g["text"] = re.sub(r"\\[A-Za-z][^;]*;|[{}]|\\P", " ", e["text"]).strip()
        else: continue
        out.append(g)
    return out

def shoelace(p):
    return abs(sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1] for i in range(len(p)))) / 2

def build(path):
    pairs = read_pairs(path); header, blocks, ents = parse(pairs); warns = []
    u = INSUNITS.get(header.get("INSUNITS", 0), ("unknown", None)); k = u[1]
    if k is None: warns.append("Drawing units are unitless/unknown: lengths and areas are NOT converted to metres. Confirm the unit.")
    g = flatten(ents, blocks, warns=warns); L = lambda d: d * (k or 1.0); A = lambda a: a * (k or 1.0) ** 2
    layers = {}
    for e in g: layers[e["layer"]] = layers.get(e["layer"], 0) + 1
    texts = [{"text": e["text"], "x": e["pts"][0][0], "y": e["pts"][0][1], "layer": e["layer"]} for e in g if e["type"] in ("TEXT", "MTEXT", "ATTRIB") and e["text"]]
    labels = []
    for t in texts:
        m = AREA_RE.search(t["text"])
        labels.append({**t, "stated_area_m2": float(m.group(1).replace(",", ".")) if m else None})
    closed = []
    for e in g:
        if e["type"] in ("LWPOLYLINE", "POLYLINE") and len(e["pts"]) >= 3 and (e["flags"] & 1 or e["pts"][0] == e["pts"][-1]):
            closed.append({"layer": e["layer"], "area_m2": round(A(shoelace(e["pts"])), 3), "n": len(e["pts"]), "pts": [[round(p[0], 1), round(p[1], 1)] for p in e["pts"]], "centroid": [sum(p[0] for p in e["pts"]) / len(e["pts"]), sum(p[1] for p in e["pts"]) / len(e["pts"])]})
    lines = lambda rx: [{"layer": e["layer"], "len_m": round(L(math.dist(*e["pts"])), 3), "a": e["pts"][0], "b": e["pts"][1]} for e in g if e["type"] == "LINE" and rx.search(e["layer"])]
    xs = [p[0] for e in g for p in e.get("pts", [])]; ys = [p[1] for e in g for p in e.get("pts", [])]
    res = {"units": u[0], "to_m": k, "layers": layers, "warnings": warns, "texts": texts, "room_labels": labels,
           "glazing_lines": lines(GLAZ), "door_lines": lines(DOOR), "door_polylines_raw": [[[round(p[0],1),round(p[1],1)] for p in e["pts"]] for e in g if e["type"] in ("LWPOLYLINE","POLYLINE") and DOOR.search(e["layer"])],
           "door_polylines": [c for c in closed if DOOR.search(c["layer"])],
           "wall_polygons": [c for c in closed if WALL.search(c["layer"])],
           "closed_polylines": closed,
           "bbox": [min(xs), min(ys), max(xs), max(ys)] if xs else None}
    if not texts: warns.append("No text entities: room names/areas cannot be read; rooms stay Unverified.")
    if not res["glazing_lines"]: warns.append("No glazing found by layer name; windows must be identified by geometry/user, never assumed.")
    return res

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("dxf"); ap.add_argument("-o", default="extracted.json"); a = ap.parse_args()
    r = build(a.dxf); json.dump(r, open(a.o, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"units={r['units']} layers={len(r['layers'])} texts={len(r['texts'])} glazing_lines={len(r['glazing_lines'])} doors={len(r['door_lines'])+len(r['door_polylines'])} closed={len(r['closed_polylines'])}")
    for w in r["warnings"]: print("WARNING:", w)
