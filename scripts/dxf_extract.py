#!/usr/bin/env python3
"""Extract spaces, text, openings and units from a DXF. Uses ezdxf if present, else a minimal ASCII-DXF parser.
Usage: dxf_extract.py plan.dxf -o extracted.json
Output marks every area as 'measured' (closed geometry) and every text area as 'text'. Nothing is guessed."""
import json, sys, argparse, re

UNITS = {0:"unitless",1:"in",2:"ft",4:"mm",5:"cm",6:"m"}

def shoelace(pts):
    a = 0.0
    for i in range(len(pts)):
        x1,y1 = pts[i]; x2,y2 = pts[(i+1)%len(pts)]
        a += x1*y2 - x2*y1
    return abs(a)/2

def parse_pairs(path):
    with open(path, "r", errors="ignore") as f:
        lines = [l.rstrip("\r\n") for l in f]
    return [(lines[i].strip(), lines[i+1]) for i in range(0, len(lines)-1, 2)]

def entities_minimal(pairs):
    ents, cur, in_ent, header = [], None, False, {}
    sec = None; var = None
    i = 0
    while i < len(pairs):
        c, v = pairs[i]
        if c == "0" and v.strip() == "SECTION":
            sec = pairs[i+1][1].strip(); i += 2; continue
        if c == "0" and v.strip() == "ENDSEC":
            if cur: ents.append(cur); cur = None
            sec = None; i += 1; continue
        if sec == "HEADER":
            if c == "9": var = v.strip()
            elif var == "$INSUNITS" and c == "70": header["insunits"] = int(v)
        if sec == "ENTITIES":
            if c == "0":
                if cur: ents.append(cur)
                cur = {"type": v.strip(), "codes": []}
            elif cur is not None:
                cur["codes"].append((c, v))
        i += 1
    return ents, header

def build(ents, header):
    out = {"units": UNITS.get(header.get("insunits"), "unknown"), "spaces": [], "texts": [], "openings": [], "warnings": []}
    for e in ents:
        codes = e["codes"]; get = lambda k: [v for c,v in codes if c==k]
        layer = (get("8") or [""])[0]
        if e["type"] in ("TEXT","MTEXT"):
            txt = re.sub(r"\\[A-Za-z][^;]*;|[{}]", "", " ".join(get("1"))).strip()
            x = float((get("10") or [0])[0]); y = float((get("20") or [0])[0])
            out["texts"].append({"text": txt, "x": x, "y": y, "layer": layer})
        elif e["type"] == "LWPOLYLINE":
            xs = [float(v) for v in get("10")]; ys = [float(v) for v in get("20")]
            closed = bool(int((get("70") or [0])[0]) & 1)
            pts = list(zip(xs, ys))
            if len(pts) >= 3:
                out["spaces"].append({"layer": layer, "closed": closed, "area_drawing_units": shoelace(pts) if closed else None,
                                      "centroid": [sum(xs)/len(xs), sum(ys)/len(ys)], "bbox": [min(xs),min(ys),max(xs),max(ys)],
                                      "status": "measured" if closed else "unconfirmed-open-boundary"})
        elif e["type"] == "INSERT":
            name = (get("2") or [""])[0]
            if re.search(r"win|glaz|door|نافذ|شباك|باب", name+layer, re.I):
                out["openings"].append({"block": name, "layer": layer, "x": float((get("10") or [0])[0]), "y": float((get("20") or [0])[0]),
                                        "evidence": "block/layer name only - dimensions unconfirmed"})
    for s in out["spaces"]:
        b = s["bbox"]
        s["names"] = [t["text"] for t in out["texts"] if b[0] <= t["x"] <= b[2] and b[1] <= t["y"] <= b[3]]
    if out["units"] in ("unknown","unitless"):
        out["warnings"].append("Drawing units not declared: confirm units before converting areas.")
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dxf"); ap.add_argument("-o", default="extracted.json")
    a = ap.parse_args()
    try:
        import ezdxf
        doc = ezdxf.readfile(a.dxf); msp = doc.modelspace()
        ents = []
        for e in msp:
            d = {"type": e.dxftype(), "codes": []}
            d["codes"].append(("8", e.dxf.layer))
            if e.dxftype() == "LWPOLYLINE":
                for x, y, *_ in e.get_points(): d["codes"] += [("10", str(x)), ("20", str(y))]
                d["codes"].append(("70", "1" if e.closed else "0"))
            elif e.dxftype() in ("TEXT","MTEXT"):
                d["codes"] += [("1", e.dxf.text if e.dxftype()=="TEXT" else e.text), ("10", str(e.dxf.insert.x)), ("20", str(e.dxf.insert.y))]
            elif e.dxftype() == "INSERT":
                d["codes"] += [("2", e.dxf.name), ("10", str(e.dxf.insert.x)), ("20", str(e.dxf.insert.y))]
            ents.append(d)
        header = {"insunits": doc.header.get("$INSUNITS", 0)}
    except ImportError:
        ents, header = entities_minimal(parse_pairs(a.dxf))
    res = build(ents, header)
    json.dump(res, open(a.o, "w"), ensure_ascii=False, indent=1)
    print(f"{len(res['spaces'])} spaces, {len(res['texts'])} texts, {len(res['openings'])} openings, units={res['units']} -> {a.o}")
    for w in res["warnings"]: print("WARNING:", w)

if __name__ == "__main__": main()
