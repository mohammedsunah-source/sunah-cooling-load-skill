#!/usr/bin/env python3
"""Cooling-load heat map drawn on the DXF floor plan (matplotlib, scipy).
Usage: plan_heatmap.py extracted.json values.json -o plan_heatmap.png [--metric w_m2|kw] [--crop x0,y0,x1,y1]
values.json: {"title": "...", "rooms":[{"name","label_xy":[x,y] (DXF units),"area_m2","total_kw","glass_w"(optional)}]}
or build it from engine output with values_from_result(inp, res) (rooms need "plan_xy": [x,y] inside the room on the drawing).
HOW THE MAP IS MADE (state this in the figure caption):
 1. wall polygons + door and glazing lines are rasterised (50 mm cells); the free space is split into regions; each region takes the room whose label point lies inside it
    (rooms not separated by walls are split by nearest label and reported as a warning);
 2. every room is coloured by its calculated load density; room totals are exact;
 3. inside a room the glazing-related share of the load (solar + glass conduction) is spread with distance from that room's glazing, the remainder uniformly, preserving the room total.
    This intra-room gradient is INDICATIVE, not a CFD or air-distribution result."""
import json, argparse, math, sys
import numpy as np
from scipy import ndimage as ndi
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.patches import Polygon
from PIL import Image, ImageDraw

CELL = 50.0   # drawing units per cell (mm when the DXF is in mm)

def values_from_result(inp, res, include_ventilation=False, title="Cooling load distribution"):
    pl = {(r.get("floor"), r.get("apartment"), r["name"]): r.get("plan_xy") for r in inp["rooms"]}
    out = []
    for x in res["rooms"]:
        xy = pl.get((x["floor"], x["apartment"], x["name"]))
        if not xy: continue
        tot = x["total_kw"] - (0 if include_ventilation else x["vent_kw"]); g = x["components_kw"]["solar_glass"] + x["components_kw"]["glass_cond"]
        out.append(dict(name=f"{x['apartment']} {x['name']}", label_xy=xy, area_m2=x["area_m2"], total_kw=tot, glass_w=max(g, 0) * 1000))
    return dict(title=title, rooms=out)

def segment(ex, rooms, warns):
    xs0, ys0, xs1, ys1 = ex["bbox"]; pad = 1000
    x0, y0 = xs0 - pad, ys0 - pad; W = int((xs1 - xs0 + 2 * pad) / CELL) + 1; H = int((ys1 - ys0 + 2 * pad) / CELL) + 1
    to_px = lambda p: ((p[0] - x0) / CELL, (p[1] - y0) / CELL)
    wall = Image.new("L", (W, H), 0); d = ImageDraw.Draw(wall)
    for c in ex["wall_polygons"]:
        if c.get("pts"): d.polygon([to_px(p) for p in c["pts"]], fill=1)
    bar = Image.new("L", (W, H), 0); db = ImageDraw.Draw(bar)
    for l in ex["door_lines"] + ex["glazing_lines"]: db.line([to_px(l["a"]), to_px(l["b"])], fill=1, width=3)
    for pts in ex.get("door_polylines_raw", []): db.line([to_px(p) for p in pts] + [to_px(pts[0])], fill=1, width=3)
    glz = Image.new("L", (W, H), 0); dg = ImageDraw.Draw(glz)
    for l in ex["glazing_lines"]: dg.line([to_px(l["a"]), to_px(l["b"])], fill=1, width=3)
    solid = (np.array(wall) > 0) | (np.array(bar) > 0); free = ~solid
    # close tiny gaps so doors/windows do not merge rooms
    lab, n = ndi.label(free); ext = lab[0, 0]
    pts = np.array([[to_px(r["label_xy"])[1], to_px(r["label_xy"])[0]] for r in rooms]).round().astype(int)
    owner = np.full(lab.shape, -1, int); comp_rooms = {}
    for i, (py, px) in enumerate(pts):
        c = lab[py, px] if 0 <= py < H and 0 <= px < W else 0
        if c == 0: warns.append(f"Label of '{rooms[i]['name']}' falls on a wall/door line: shifted search."); 
        if c == 0 or c == ext:
            near = ndi.distance_transform_edt(lab == 0, return_indices=True)[1]; py2, px2 = near[0][py, px], near[1][py, px]; c = lab[py2, px2]
        comp_rooms.setdefault(c, []).append(i)
    for c, ids in comp_rooms.items():
        if c == ext or c == 0: continue
        m = lab == c
        if len(ids) == 1: owner[m] = ids[0]
        else:
            warns.append("Open-plan rooms with no wall between them on the drawing: " + ", ".join(rooms[i]["name"] for i in ids) + "; boundary placed so each room matches its stated area.")
            yy, xx = np.nonzero(m); d2 = np.stack([(yy - pts[i][0]) ** 2 + (xx - pts[i][1]) ** 2 for i in ids]).astype(float)
            tgt = np.array([rooms[i]["area_m2"] for i in ids], float); tgt = tgt / tgt.sum() * len(yy); wgt = np.zeros(len(ids)); lr = np.median(d2) * 0.6 / max(len(yy), 1)
            for _ in range(600):
                a = np.bincount((d2 - wgt[:, None]).argmin(0), minlength=len(ids)).astype(float); wgt += 0.5 * lr * (tgt - a)
                if np.abs(tgt - a).max() < 0.01 * len(yy): break
            owner[yy, xx] = np.array(ids)[(d2 - wgt[:, None]).argmin(0)]
    # fill door/window barrier pixels (not walls) with the nearest room so no white halos remain
    wallmask = np.array(wall) > 0; gap = (owner < 0) & ~wallmask & (S_bar := (np.array(bar) > 0))
    if gap.any() and (owner >= 0).any():
        dist, idx = ndi.distance_transform_edt(owner < 0, return_indices=True); near = owner[idx[0], idx[1]]
        owner = np.where(gap & (dist < 10), near, owner)
    return dict(x0=x0, y0=y0, W=W, H=H, owner=owner, solid=solid, glz=np.array(glz) > 0, lab=lab, ext=ext)

def render(ex, vals, out, metric="w_m2", crop=None, dpi=170, grey_labels=True):
    rooms = vals["rooms"]; warns = []; S = segment(ex, rooms, warns); owner = S["owner"]; H, W = owner.shape
    field = np.full((H, W), np.nan); info = []
    for i, r in enumerate(rooms):
        m = owner == i
        if not m.any(): warns.append(f"No region found for {r['name']}."); continue
        A_cells = m.sum(); A_m = A_cells * (CELL / 1000.0) ** 2; tot_w = r["total_kw"] * 1000; gw = min(r.get("glass_w", 0.0), tot_w)
        dens = tot_w / r["area_m2"]
        if metric == "kw": base = r["total_kw"]; scale = 1.0
        near = ndi.binary_dilation(m, iterations=8) & S["glz"]
        if gw > 0 and near.any():
            dist = ndi.distance_transform_edt(~near) * CELL / 1000.0; K = np.exp(-dist / 1.8) * m; K /= K.sum()
            f = (tot_w - gw) / A_m / (1.0) * m / A_cells * A_cells + gw * K / ((CELL / 1000.0) ** 2)     # W per m2 per cell
            f = np.where(m, (tot_w - gw) / A_m + gw * K / ((CELL / 1000.0) ** 2), np.nan)
        else: f = np.where(m, tot_w / A_m, np.nan)
        field = np.where(m, f, field); info.append((i, m))
    # figure
    allv = field[~np.isnan(field)]; vmax = float(np.percentile(allv, 99.5)) if allv.size else 1.0
    bw = ex['bbox'][2] - ex['bbox'][0]; bh = ex['bbox'][3] - ex['bbox'][1]; fig, ax = plt.subplots(figsize=(12, 12 * bh / bw + 0.3)); ax.set_facecolor("white")
    ext = [S["x0"] / 1000, (S["x0"] + W * CELL) / 1000, S["y0"] / 1000, (S["y0"] + H * CELL) / 1000]
    shown = np.ma.masked_invalid(field)
    im = ax.imshow(shown, origin="lower", extent=ext, cmap="turbo", vmin=0, vmax=vmax, interpolation="bilinear", zorder=2)
    un = np.where((S["lab"] != S["ext"]) & (S["lab"] > 0) & (owner < 0), 1.0, np.nan)
    ax.imshow(np.ma.masked_invalid(un), origin="lower", extent=ext, cmap="Greys", vmin=0, vmax=4, interpolation="nearest", zorder=1)
    k = 1000.0
    for c in ex["wall_polygons"]:
        if c.get("pts"): ax.add_patch(Polygon([(p[0] / k, p[1] / k) for p in c["pts"]], closed=True, fc="#2b3440", ec="#2b3440", lw=0.5, zorder=4))
    ax.add_collection(LineCollection([[(l["a"][0] / k, l["a"][1] / k), (l["b"][0] / k, l["b"][1] / k)] for l in ex["glazing_lines"]], colors="#00B7FF", linewidths=1.6, zorder=5))
    ax.add_collection(LineCollection([[(l["a"][0] / k, l["a"][1] / k), (l["b"][0] / k, l["b"][1] / k)] for l in ex["door_lines"]], colors="#6b7785", linewidths=0.7, zorder=4))
    for r in rooms:
        x, y = r["label_xy"][0] / k, r["label_xy"][1] / k
        small = r["area_m2"] < 8; txt = f"{r['name'].split(' ',1)[1] if small else r['name']}\n{r['total_kw']:.2f} kW" + ("" if small else f" | {r['total_kw']*1000/r['area_m2']:.0f} W/m²")
        ax.text(x, y, txt, ha="center", va="center", fontsize=3.6 if small else 4.6, color="black", zorder=7, linespacing=1.15,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.72))
    if grey_labels:
        known = {r["label_xy"][0] // 100 for r in rooms}
        for t in ex["texts"]:
            if t["layer"] == "A-TEXT" and t["text"].isupper() and len(t["text"]) < 26 and any(w in t["text"] for w in ("STAIR", "LIFT", "CORRIDOR", "LOBBY")): ax.text(t["x"] / k, t["y"] / k, t["text"].split("  ")[0], ha="center", va="center", fontsize=4.2, color="#555", zorder=7)
    if crop: ax.set_xlim(crop[0] / k, crop[2] / k); ax.set_ylim(crop[1] / k, crop[3] / k)
    else: ax.set_xlim(ex["bbox"][0] / k - 0.5, ex["bbox"][2] / k + 0.5); ax.set_ylim(ex["bbox"][1] / k - 0.5, ex["bbox"][3] / k + 0.5)
    ax.set_aspect("equal"); ax.axis("off")
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01, shrink=0.85); cb.set_label("Space cooling-load density at each room's peak (W/m²)", fontsize=8); cb.ax.tick_params(labelsize=7)
    ax.set_title(vals.get("title", "Cooling load distribution"), fontsize=10, loc="left", color="#12355B", fontweight="bold")
    fig.savefig(out, dpi=dpi, bbox_inches="tight", facecolor="white"); plt.close(fig)
    im_ = Image.open(out).convert("RGB"); bb = Image.eval(im_, lambda v: 255 - v).getbbox()      # crop white margins
    if bb: pad = 24; Image.open(out).convert("RGB").crop((max(bb[0] - pad, 0), max(bb[1] - pad, 0), min(bb[2] + pad, im_.width), min(bb[3] + pad, im_.height))).save(out)
    return dict(vmax_w_m2=vmax, rooms_drawn=len(info), warnings=warns)

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("extracted"); ap.add_argument("values"); ap.add_argument("-o", default="plan_heatmap.png"); ap.add_argument("--crop"); a = ap.parse_args()
    ex = json.load(open(a.extracted)); v = json.load(open(a.values)); crop = [float(x) for x in a.crop.split(",")] if a.crop else None
    r = render(ex, v, a.o, crop=crop); print(json.dumps(r, indent=1))
