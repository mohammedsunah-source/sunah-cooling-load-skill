#!/usr/bin/env python3
"""Build the final SUNAH cooling-load PDF from report.json (see references/report-structure.md).
Usage: build_report.py report.json -o report.pdf [--lang ar|en]"""
import json, argparse, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sunah_logo import draw_badge, draw_logo
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_RIGHT, TA_LEFT
from reportlab.platypus import BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

NAVY = colors.HexColor("#12355B"); LIGHT = colors.HexColor("#EAF0F7")
FONT, FONTB = "SunahFont", "SunahFont-Bold"
for reg, bold in [("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")]:
    pdfmetrics.registerFont(TTFont(FONT, reg)); pdfmetrics.registerFont(TTFont(FONTB, bold))

CONTACT = "mohammed.sunah@gmail.com"

def make_shaper(lang):
    if lang != "ar": return lambda s: s
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
    except ImportError:
        sys.exit("ERROR: Arabic report needs arabic-reshaper and python-bidi (pip install arabic-reshaper python-bidi). Refusing to emit broken Arabic.")
    return lambda s: get_display(arabic_reshaper.reshape(str(s)))

L = {
 "en": dict(summary="Executive Summary", values="Input Values and Sources", rooms="Room Results", bld="Building Results", assume="Design Assumptions",
            limit="Limitations and Unverified Data", refs="References", page="Page", withheld="FINAL LOAD WITHHELD", status="Status",
            cols_v=["Parameter","Value","Unit","Tag","Source","Use"], cols_r=["Room","Area m2","Sensible kW","Latent kW","Total kW","Total TR"],
            tot=["Sensible kW","Latent kW","Total kW","Total BTU/h","Total TR"], project="Project", client="Client", loc="Location", no="Report No.", rev="Rev.", date="Date"),
 "ar": dict(summary="الملخص التنفيذي", values="القيم المدخلة ومصادرها", rooms="نتائج الغرف", bld="نتائج المبنى", assume="الافتراضات التصميمية",
            limit="القيود والبيانات غير المؤكدة", refs="المراجع", page="صفحة", withheld="تم حجب الحمل النهائي", status="الحالة",
            cols_v=["المعامل","القيمة","الوحدة","التصنيف","المصدر","الاستخدام"], cols_r=["الغرفة","المساحة م²","محسوس kW","كامن kW","إجمالي kW","إجمالي TR"],
            tot=["محسوس kW","كامن kW","إجمالي kW","إجمالي BTU/h","إجمالي TR"], project="المشروع", client="العميل", loc="الموقع", no="رقم التقرير", rev="الإصدار", date="التاريخ"),
}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("json"); ap.add_argument("-o", default="SUNAH_Cooling_Load_Report.pdf"); ap.add_argument("--lang", default="en", choices=["en","ar"])
    a = ap.parse_args(); d = json.load(open(a.json, encoding="utf-8")); t = L[a.lang]; sh = make_shaper(a.lang)
    al = TA_RIGHT if a.lang == "ar" else TA_LEFT
    body = ParagraphStyle("b", fontName=FONT, fontSize=9.5, leading=14, alignment=al)
    h1 = ParagraphStyle("h1", fontName=FONTB, fontSize=14, textColor=NAVY, spaceBefore=10, spaceAfter=6, alignment=al)
    cell = ParagraphStyle("c", fontName=FONT, fontSize=7.5, leading=9.5, alignment=al)
    cellh = ParagraphStyle("ch", fontName=FONTB, fontSize=7.5, leading=9.5, textColor=colors.white, alignment=al)
    P = lambda s, st=body: Paragraph(sh(str(s)).replace("&","&amp;").replace("<","&lt;"), st)
    meta = d["meta"]

    def footer(c, doc):
        c.saveState(); draw_logo(c, 18*mm, A4[1]-15*mm, 9*mm)
        c.setFont(FONT, 7.5); c.setFillColor(colors.grey); c.drawRightString(A4[0]-18*mm, A4[1]-10*mm, meta.get("title","")[:70])
        c.setStrokeColor(colors.HexColor("#B8C4D2")); c.line(18*mm, A4[1]-17*mm, A4[0]-18*mm, A4[1]-17*mm); c.restoreState(); c.saveState(); c.setFont(FONT, 8); c.setFillColor(colors.grey)
        c.drawString(18*mm, 10*mm, f"SUNAH | {meta.get('report_no','')} | {CONTACT}"); c.drawRightString(A4[0]-18*mm, 10*mm, f"{t['page']} {doc.page}")
        c.setStrokeColor(NAVY); c.line(18*mm, 14*mm, A4[0]-18*mm, 14*mm); c.restoreState()
    def cover(c, doc):
        c.saveState(); c.setFillColor(NAVY); c.rect(0, A4[1]-90*mm, A4[0], 90*mm, fill=1, stroke=0)
        draw_logo(c, 22*mm, A4[1]-62*mm, 30*mm, inverse=True)
        c.setFillColor(colors.white); c.setFont(FONT, 12); c.drawString(22*mm, A4[1]-76*mm, "Cooling Load Engineering Study"); c.setFont(FONT, 9); c.drawString(22*mm, A4[1]-84*mm, f"Contact / enquiries: {CONTACT}"); c.restoreState()

    doc = BaseDocTemplate(a.o, pagesize=A4, leftMargin=18*mm, rightMargin=18*mm, topMargin=24*mm, bottomMargin=20*mm, title=meta.get("title","Cooling Load Report"), author="SUNAH")
    fr = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="cover", frames=[fr], onPage=cover), PageTemplate(id="main", frames=[fr], onPage=footer)])
    W = doc.width

    def chart(ch):
        dw = Drawing(W, 175); dw.add(String(0, 163, ch["title"], fontName=FONTB, fontSize=9, fillColor=NAVY))
        if ch["type"] == "hourly":
            lp = LinePlot(); lp.x, lp.y, lp.width, lp.height = 38, 25, W - 55, 125
            names = list(ch["series"]); lp.data = [[(i + 1, v) for i, v in enumerate(ch["series"][n])] for n in names]
            pal = [NAVY, colors.HexColor("#F28C28"), colors.HexColor("#2E8B57")]
            for i in range(len(names)): lp.lines[i].strokeColor = pal[i % 3]; lp.lines[i].strokeWidth = 1.6
            lp.xValueAxis.valueMin, lp.xValueAxis.valueMax, lp.xValueAxis.valueSteps = 1, 24, list(range(2, 25, 2))
            for ax in (lp.xValueAxis, lp.yValueAxis): ax.labels.fontName = FONT; ax.labels.fontSize = 7
            lp.yValueAxis.valueMin = 0; lp.xValueAxis.visibleGrid = lp.yValueAxis.visibleGrid = True
            lp.xValueAxis.gridStrokeColor = lp.yValueAxis.gridStrokeColor = colors.HexColor("#DDE3EA"); dw.add(lp); dw.add(String(W / 2 - 20, 4, "Hour of day", fontName=FONT, fontSize=7))
        else:
            bc = VerticalBarChart(); bc.x, bc.y, bc.width, bc.height = 38, 38, W - 55, 112; bc.data = [ch["values"]]
            bc.categoryAxis.categoryNames = ch["labels"]; bc.categoryAxis.labels.fontName = FONT; bc.categoryAxis.labels.fontSize = 6.5; bc.categoryAxis.labels.angle = 20; bc.categoryAxis.labels.dy = -8; bc.categoryAxis.labels.boxAnchor = "ne"
            bc.valueAxis.labels.fontName = FONT; bc.valueAxis.labels.fontSize = 7; bc.valueAxis.valueMin = 0; bc.bars[0].fillColor = NAVY; bc.barLabelFormat = "%.2f"; bc.barLabels.fontSize = 6.5; bc.barLabels.fontName = FONT; bc.barLabels.nudge = 5
            dw.add(bc)
        return dw

    def table(cols, rows, widths=None, total_row=False):
        data = [[P(c, cellh) for c in cols]] + [[P(x, cell) for x in r] for r in rows]
        tb = Table(data, colWidths=widths, repeatRows=1)
        st = [("BACKGROUND",(0,0),(-1,0),NAVY),("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#B8C4D2")),("VALIGN",(0,0),(-1,-1),"TOP"),
              ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, LIGHT])]
        if total_row: st.append(("FONTNAME",(0,-1),(-1,-1),FONTB))
        tb.setStyle(TableStyle(st)); return tb

    from reportlab.platypus import NextPageTemplate
    s = [Spacer(1, 76*mm), P(meta.get("title","Cooling Load Report"), ParagraphStyle("t", fontName=FONTB, fontSize=20, textColor=NAVY, alignment=al, leading=26)), Spacer(1, 10)]
    info = [[t["project"], meta.get("project","")],[t["client"], meta.get("client","")],[t["loc"], meta.get("location","")],
            [t["no"], meta.get("report_no","")],[t["rev"], meta.get("revision","")],[t["date"], meta.get("date","")],[t["status"], meta.get("status","")]]
    itb = Table([[P(a_, cell), P(b_, cell)] for a_, b_ in info], colWidths=[45*mm, W-45*mm])
    itb.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.3,colors.HexColor("#B8C4D2")),("BACKGROUND",(0,0),(0,-1),LIGHT),("VALIGN",(0,0),(-1,-1),"TOP")]))
    s += [itb, NextPageTemplate("main"), PageBreak()]

    s.append(P(t["summary"], h1)); s += [P("• " + x) for x in d.get("summary", [])]
    res = d.get("results", {}); bld = res.get("building")
    if meta.get("status") == "preliminary":
        s += [Spacer(1,6), P("PRELIMINARY - CLEAR-SKY MODEL. " + meta.get("preliminary_reason", "Solar irradiance is estimated using the open clear-sky model, not a retrieved hourly weather series. Not for equipment selection or code submission."), ParagraphStyle("p", parent=body, fontName=FONTB, textColor=colors.HexColor('#B45309')))]
    if meta.get("status") == "weather_based":
        wsrc = res.get("weather_source") or {}
        wlabel = wsrc.get("provider", "Open weather source")
        wdate = wsrc.get("date", "date not recorded")
        s += [Spacer(1,6), P("WEATHER-BASED HISTORICAL EXTREME-DAY STRESS TEST. " + wlabel + " / " + wdate + ". ERA5 is gridded historical reanalysis, not measured station data or an ASHRAE/NOAA percentile design condition. This extreme-day stress test is not a code design condition. Construction and internal-load inputs remain subject to their source tags; not for equipment selection or code submission while critical inputs remain assumed or unverified.", ParagraphStyle("p", parent=body, fontName=FONTB, textColor=colors.HexColor('#B45309')))]
    if meta.get("status") == "partial":
        s += [Spacer(1,6), P(f"{t['withheld']}: {meta.get('withheld_reason','core inputs unresolved')}", ParagraphStyle("w", parent=body, fontName=FONTB, textColor=colors.HexColor('#9B1C1C')))]
    from reportlab.platypus import Image as RLImage, KeepTogether
    for fg in d.get("figures", []):
        iw, ih = __import__("PIL.Image", fromlist=["Image"]).open(fg["path"]).size; sc = min(W / iw, 190*mm / ih)
        s += [PageBreak(), P(fg["title"], h1), RLImage(fg["path"], width=iw * sc, height=ih * sc), Spacer(1, 4), P(fg.get("caption", ""), ParagraphStyle("cap", parent=body, fontSize=8, textColor=colors.HexColor("#444")))]
    for ch in d.get("charts", []): s += [Spacer(1, 6), chart(ch)]
    for sec in d.get("sections", []):
        s.append(P(sec["title"], h1)); s += [P(x) for x in sec.get("paragraphs", [])]
        if sec.get("table"): s += [Spacer(1,4), table(sec["table"]["columns"], sec["table"]["rows"])]
    if d.get("values"):
        s.append(P(t["values"], h1))
        s.append(table(t["cols_v"], [[v["name"], v["value"], v.get("unit",""), v["tag"], v.get("source",""), v.get("use","")] for v in d["values"]],
                       [32*mm, 18*mm, 14*mm, 24*mm, W-32*mm-18*mm-14*mm-24*mm-30*mm, 30*mm]))
    if res.get("rooms"):
        s.append(P(t["rooms"], h1)); rows = []
        for r in res["rooms"]:
            tot = r["total_kw"]; rows.append([r["name"], f"{r['area_m2']:.1f}", f"{r['sensible_kw']:.2f}", f"{r['latent_kw']:.2f}", f"{tot:.2f}", f"{tot/3.517:.2f}"])
        s.append(table(t["cols_r"], rows))
    if bld:
        s.append(P(t["bld"], h1)); k = bld["total_kw"]
        s.append(table(t["tot"], [[f"{bld['sensible_kw']:.2f}", f"{bld['latent_kw']:.2f}", f"{k:.2f}", f"{k*3412.14:,.0f}", f"{k/3.517:.2f}"]]))
    for key, title in [("assumptions", t["assume"]), ("limitations", t["limit"]), ("references", t["refs"])]:
        if d.get(key): s.append(P(title, h1)); s += [P(f"{i+1}. {x}") for i, x in enumerate(d[key])]
    doc.build(s); print("PDF written:", a.o)

if __name__ == "__main__": main()
