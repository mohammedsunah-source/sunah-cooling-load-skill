#!/usr/bin/env python3
"""SUNAH Cooling Load AI logo: original mark (a snowflake with a sun core = cooling + SUN).
Used by build_report.py (cover and every page header). CLI: sunah_logo.py <out_dir> writes logo.svg / logo.pdf / logo.png."""
import math, os, sys, subprocess
NAVY = "#12355B"; ORANGE = "#F28C28"; GREY = "#5B6B7F"

def arms():
    out = []
    for k in range(6):
        a = math.radians(90 + 60 * k)
        out.append(((0.5, 0.5), (0.5 + 0.34 * math.cos(a), 0.5 + 0.34 * math.sin(a)), 0.048))
        for d, L, w in ((0.21, 0.12, 0.034), (0.29, 0.07, 0.03)):
            bx, by = 0.5 + d * math.cos(a), 0.5 + d * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.radians(50)
                out.append(((bx, by), (bx + L * math.cos(b), by + L * math.sin(b)), w))
    return out

def draw_badge(c, x, y, size, inverse=False):
    from reportlab.lib import colors
    bg = colors.white if inverse else colors.HexColor(NAVY)
    fg = colors.HexColor(NAVY) if inverse else colors.white
    c.saveState(); c.translate(x, y); c.scale(size, size)
    c.setFillColor(bg); c.roundRect(0, 0, 1, 1, 0.22, stroke=0, fill=1)
    c.setStrokeColor(fg); c.setLineCap(1)
    for p, q, w in arms():
        c.setLineWidth(w); c.line(p[0], p[1], q[0], q[1])
    c.setFillColor(colors.HexColor(ORANGE)); c.setStrokeColor(bg); c.setLineWidth(0.03)
    c.circle(0.5, 0.5, 0.115, stroke=1, fill=1)
    c.restoreState()

def draw_logo(c, x, y, h, inverse=False, tagline=True, font_bold="Helvetica-Bold", font="Helvetica"):
    """Badge of height h at (x, y) with the wordmark to its right."""
    from reportlab.lib import colors
    draw_badge(c, x, y, h, inverse)
    tx = x + h * 1.2
    c.setFillColor(colors.white if inverse else colors.HexColor(NAVY))
    c.setFont(font_bold, h * 0.56); c.drawString(tx, y + h * (0.38 if tagline else 0.24), "SUNAH")
    if tagline:
        c.setFillColor(colors.HexColor("#CFE0F2") if inverse else colors.HexColor(GREY))
        c.setFont(font, h * 0.2)
        c.drawString(tx + h * 0.01, y + h * 0.12, "COOLING LOAD AI")
    return tx + h * 2.4  # approximate right edge

def svg(inverse=False):
    bg, fg = ("#FFFFFF", NAVY) if inverse else (NAVY, "#FFFFFF")
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3.6 1" width="720" height="200">',
         f'<g transform="scale(1,-1) translate(0,-1)"><rect x="0" y="0" width="1" height="1" rx="0.22" fill="{bg}"/>']
    for p, q, w in arms():
        s.append(f'<line x1="{p[0]:.4f}" y1="{p[1]:.4f}" x2="{q[0]:.4f}" y2="{q[1]:.4f}" stroke="{fg}" stroke-width="{w}" stroke-linecap="round"/>')
    s.append(f'<circle cx="0.5" cy="0.5" r="0.115" fill="{ORANGE}" stroke="{bg}" stroke-width="0.03"/></g>')
    s.append(f'<text x="1.2" y="0.62" font-family="Arial, Helvetica, sans-serif" font-weight="700" font-size="0.56" fill="{NAVY}">SUNAH</text>')
    s.append(f'<text x="1.21" y="0.88" font-family="Arial, Helvetica, sans-serif" font-size="0.2" letter-spacing="0.02" fill="{GREY}">COOLING LOAD AI</text></svg>')
    return "\n".join(s)

def export(out_dir):
    from reportlab.pdfgen import canvas
    os.makedirs(out_dir, exist_ok=True)
    open(os.path.join(out_dir, "logo.svg"), "w").write(svg())
    pdf = os.path.join(out_dir, "logo.pdf")
    c = canvas.Canvas(pdf, pagesize=(260, 80)); draw_logo(c, 8, 8, 64); c.save()
    try:
        subprocess.run(["pdftoppm", "-r", "300", "-png", "-singlefile", pdf, os.path.join(out_dir, "logo")], check=True)
    except Exception as e:
        print("PNG export skipped:", e)

if __name__ == "__main__":
    export(sys.argv[1] if len(sys.argv) > 1 else ".")
