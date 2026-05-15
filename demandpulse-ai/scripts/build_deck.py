"""Build outputs/ops_head_deck.pptx and convert to PDF."""
import sys, subprocess
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR

from src.preprocess import load_and_prepare, quick_summary
from src.analytics import detect_surge_waste, cuisine_analysis, city_volatility
from src.recommendations import generate_recommendations, _format_inr


# ---- palette: Midnight Executive ----
NAVY     = RGBColor(0x1C, 0x25, 0x41)
NAVY2    = RGBColor(0x2A, 0x3A, 0x6B)
ICE      = RGBColor(0xCA, 0xDC, 0xFC)
WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
GREY     = RGBColor(0x55, 0x55, 0x55)
LIGHT_BG = RGBColor(0xF5, 0xF7, 0xFB)
ACCENT   = RGBColor(0xE7, 0x6F, 0x51)
GREEN    = RGBColor(0x2E, 0x8B, 0x57)
ORANGE   = RGBColor(0xF4, 0xA2, 0x61)

HEADER_FONT = "Calibri"
BODY_FONT   = "Calibri"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)


def set_bg(slide, color: RGBColor):
    bg = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    bg.line.fill.background()
    bg.fill.solid()
    bg.fill.fore_color.rgb = color
    # send to back
    spTree = bg._element.getparent()
    spTree.remove(bg._element); spTree.insert(2, bg._element)
    return bg


def add_text(slide, left, top, width, height, text, *,
             size=14, bold=False, color=NAVY, font=BODY_FONT,
             align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Emu(0)
    tf.margin_top  = tf.margin_bottom = Emu(0)
    tf.vertical_anchor = anchor
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = color
    return tb


def add_rect(slide, left, top, width, height, fill_color, line=False):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill_color
    if not line:
        sh.line.fill.background()
    return sh


def add_image(slide, path, left, top, width=None, height=None):
    return slide.shapes.add_picture(str(path), left, top, width=width, height=height)


# ---------------------------------------------------------------------------

def slide_title(prs, s, waste):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, NAVY)

    # Accent rectangle on left
    add_rect(slide, Inches(0), Inches(0), Inches(0.45), SLIDE_H, ACCENT)

    add_text(slide, Inches(1.0), Inches(1.6), Inches(11), Inches(0.6),
             "DemandPulse AI", size=14, color=ICE, font=HEADER_FONT,
             bold=False)
    add_text(slide, Inches(1.0), Inches(2.0), Inches(11), Inches(1.2),
             "Adaptive Rider Incentive\nIntelligence",
             size=48, bold=True, color=WHITE, font=HEADER_FONT)
    add_text(slide, Inches(1.0), Inches(4.4), Inches(11), Inches(0.6),
             "An operational intelligence MVP for the Ops leadership team",
             size=18, color=ICE, font=BODY_FONT)

    # bottom KPI line
    add_text(slide, Inches(1.0), Inches(6.4), Inches(11), Inches(0.5),
             f"{s['total_orders']:,} orders   ·   {s['n_cities']} cities   ·   "
             f"{s['date_min']:%b %Y}–{s['date_max']:%b %Y}   ·   "
             f"{waste['waste_pct_of_surge']:.1f}% surge waste identified",
             size=12, color=ICE, font=BODY_FONT)


def slide_exec_summary(prs, s, waste):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, WHITE)

    add_text(slide, Inches(0.6), Inches(0.4), Inches(12), Inches(0.7),
             "Executive summary", size=30, bold=True, color=NAVY, font=HEADER_FONT)
    add_text(slide, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             "One headline finding, four supporting insights, one decision required",
             size=13, color=GREY, font=BODY_FONT)

    # KPI strip
    kpis = [
        (f"{s['total_orders']:,}",                                 "Total orders"),
        (f"{s['surge_pct']:.1f}%",                                 "Surge rate"),
        (f"{waste['waste_pct_of_surge']:.1f}%",                    "Surge waste"),
        (f"{_format_inr(waste['annualised_waste_inr'])}",          "Annual savings opp."),
        (f"{s['avg_delivery_time']:.1f} min",                       "Avg delivery"),
    ]
    kpi_top = Inches(1.7); kpi_h = Inches(1.2)
    kpi_w = Inches(2.4); gap = Inches(0.07)
    start_left = (SLIDE_W - (kpi_w * 5 + gap * 4)) / 2
    for i, (val, lab) in enumerate(kpis):
        x = start_left + (kpi_w + gap) * i
        add_rect(slide, x, kpi_top, kpi_w, kpi_h, NAVY)
        add_text(slide, x, kpi_top + Inches(0.15), kpi_w, Inches(0.7),
                 val, size=24, bold=True, color=WHITE, font=HEADER_FONT,
                 align=PP_ALIGN.CENTER)
        add_text(slide, x, kpi_top + Inches(0.78), kpi_w, Inches(0.35),
                 lab.upper(), size=9, color=ICE, font=BODY_FONT,
                 align=PP_ALIGN.CENTER)

    # Headline finding box
    box_top = Inches(3.3)
    add_rect(slide, Inches(0.6), box_top, Inches(12.1), Inches(1.3), LIGHT_BG)
    add_rect(slide, Inches(0.6), box_top, Inches(0.12), Inches(1.3), ACCENT)
    add_text(slide, Inches(0.95), box_top + Inches(0.15), Inches(11.5), Inches(0.4),
             "HEADLINE FINDING", size=10, bold=True, color=ACCENT, font=BODY_FONT)
    add_text(slide, Inches(0.95), box_top + Inches(0.5), Inches(11.5), Inches(0.8),
             f"~{waste['waste_pct_of_surge']:.0f}% of surge activations "
             f"({waste['total_waste_orders']:,} of {waste['total_surge_orders']:,} surge orders) "
             f"happened in city-hours where demand was below the city's own Q3 threshold. "
             f"Translates to {_format_inr(waste['annualised_waste_inr'])} of avoidable spend per year.",
             size=14, color=NAVY, font=BODY_FONT)

    # Four insight bullets in 2x2 grid
    insights = [
        ("Universal dinner peak",  "All 7 cities peak at 19:00. Dinner (19–22h) ≈ 32% of daily orders."),
        ("Surge is rule-based",    "Surge fires at ~52% across 19:00–21:00 every day, regardless of actual demand."),
        ("Forecast is trustworthy","Holdout MAPE of 6–10% across cities — usable for weekly planning today."),
        ("Where to pilot first",   "Bangalore + Mumbai = ~41% of volume. Lowest delivery-time variance — clean baseline."),
    ]
    grid_top = Inches(4.85); cell_h = Inches(1.15); cell_w = Inches(5.95); gap = Inches(0.2)
    for i, (head, body) in enumerate(insights):
        col = i % 2; row = i // 2
        x = Inches(0.6) + (cell_w + gap) * col
        y = grid_top + (cell_h + Inches(0.15)) * row
        add_rect(slide, x, y, Inches(0.08), cell_h, NAVY2)
        add_text(slide, x + Inches(0.2), y + Inches(0.1), cell_w - Inches(0.25), Inches(0.4),
                 head, size=13, bold=True, color=NAVY, font=HEADER_FONT)
        add_text(slide, x + Inches(0.2), y + Inches(0.5), cell_w - Inches(0.25), Inches(0.7),
                 body, size=11, color=GREY, font=BODY_FONT)


def slide_demand(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, WHITE)

    add_text(slide, Inches(0.6), Inches(0.4), Inches(12), Inches(0.7),
             "Where demand actually happens",
             size=30, bold=True, color=NAVY, font=HEADER_FONT)
    add_text(slide, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             "Two universal peaks across every city: lunch and dinner",
             size=13, color=GREY, font=BODY_FONT)

    # left: hourly chart
    chart = ROOT / "outputs" / "charts" / "hourly_demand.png"
    add_image(slide, chart, Inches(0.6), Inches(1.7), width=Inches(7.8))

    # right: takeaways
    rx = Inches(8.7)
    add_text(slide, rx, Inches(1.8), Inches(4.3), Inches(0.4),
             "Takeaways", size=16, bold=True, color=NAVY, font=HEADER_FONT)

    points = [
        ("19:00", "Universal dinner peak across all 7 cities"),
        ("12–13h", "Sharp lunch peak — second-highest demand window"),
        ("32%",   "Of daily demand falls inside 19–22h dinner window"),
        ("<1%",   "Weekend vs weekday daily delta — unusual; needs validation"),
    ]
    y = Inches(2.4)
    for kpi, txt in points:
        add_text(slide, rx, y, Inches(1.4), Inches(0.5),
                 kpi, size=22, bold=True, color=ACCENT, font=HEADER_FONT)
        add_text(slide, rx + Inches(1.5), y + Inches(0.05), Inches(2.8), Inches(0.7),
                 txt, size=11, color=NAVY, font=BODY_FONT)
        y += Inches(0.95)

    # bottom insight bar
    add_rect(slide, Inches(0.6), Inches(6.4), Inches(12.1), Inches(0.7), NAVY)
    add_text(slide, Inches(0.8), Inches(6.55), Inches(11.8), Inches(0.45),
             "💡  Peaks are recurring and predictable — a strong operational case "
             "for forecast-driven rider pre-positioning instead of reactive surge.",
             size=12, color=WHITE, font=BODY_FONT, anchor=MSO_ANCHOR.MIDDLE)


def slide_surge(prs, df, waste):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, WHITE)

    add_text(slide, Inches(0.6), Inches(0.4), Inches(12), Inches(0.7),
             "Surge fires by time-of-day — not by demand",
             size=30, bold=True, color=NAVY, font=HEADER_FONT)
    add_text(slide, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             "The headline operational finding. Surge rate plateaus regardless of underlying volume.",
             size=13, color=GREY, font=BODY_FONT)

    # left: surge_vs_demand chart (slightly shorter to leave room for city strip)
    chart = ROOT / "outputs" / "charts" / "surge_vs_demand.png"
    add_image(slide, chart, Inches(0.4), Inches(1.6), width=Inches(7.7))

    # right: callout panel
    rx = Inches(8.3); rw = Inches(4.7)
    add_rect(slide, rx, Inches(1.6), rw, Inches(4.3), NAVY)
    add_text(slide, rx + Inches(0.3), Inches(1.75), rw - Inches(0.4), Inches(0.5),
             "Where waste happens", size=15, bold=True, color=ICE, font=HEADER_FONT)

    # Big number
    add_text(slide, rx + Inches(0.3), Inches(2.2), rw - Inches(0.4), Inches(1.2),
             f"{waste['waste_pct_of_surge']:.1f}%", size=58, bold=True, color=ACCENT,
             font=HEADER_FONT)
    add_text(slide, rx + Inches(0.3), Inches(3.3), rw - Inches(0.4), Inches(0.6),
             "of all surge orders happened during below-Q3 demand hours.",
             size=11, color=WHITE, font=BODY_FONT)

    # Annual savings
    add_text(slide, rx + Inches(0.3), Inches(4.05), rw - Inches(0.4), Inches(0.35),
             "ESTIMATED ANNUAL SAVINGS", size=10, bold=True, color=ICE, font=BODY_FONT)
    add_text(slide, rx + Inches(0.3), Inches(4.35), rw - Inches(0.4), Inches(0.8),
             f"{_format_inr(waste['annualised_waste_inr'])}",
             size=30, bold=True, color=WHITE, font=HEADER_FONT)
    add_text(slide, rx + Inches(0.3), Inches(5.15), rw - Inches(0.4), Inches(0.5),
             f"at ₹{int(waste['assumed_incentive_inr'])} avg incentive/surge order",
             size=11, color=ICE, font=BODY_FONT)

    # ---- bottom strip: city waste ranking as inline bars ----
    from src.analytics import surge_waste_by_city
    city_df = surge_waste_by_city(waste).sort_values("waste_pct", ascending=False).reset_index(drop=True)

    strip_top = Inches(6.15)
    add_text(slide, Inches(0.6), strip_top, Inches(12), Inches(0.35),
             "Where to focus first — surge waste % by city",
             size=13, bold=True, color=NAVY, font=HEADER_FONT)

    n = len(city_df)
    total_w = 12.1
    gap = 0.15
    card_w = (total_w - gap * (n - 1)) / n
    y0 = 6.55
    card_h = 0.75
    max_pct = float(city_df["waste_pct"].max())

    for i, row in city_df.iterrows():
        x = 0.6 + i * (card_w + gap)
        # background
        add_rect(slide, Inches(x), Inches(y0), Inches(card_w), Inches(card_h), ICE)
        # filled bar inside (proportional)
        fill_frac = float(row["waste_pct"]) / max_pct
        bar_w = card_w * fill_frac
        # color: top 2 highest = ACCENT, rest = NAVY
        bar_color = ACCENT if i < 2 else NAVY
        add_rect(slide, Inches(x), Inches(y0), Inches(bar_w), Inches(card_h), bar_color)
        # city + pct text (white on filled portion looks bad if bar is short; just overlay text on top centered)
        add_text(slide, Inches(x), Inches(y0 + 0.05), Inches(card_w), Inches(0.32),
                 row["city"], size=11, bold=True, color=WHITE if fill_frac > 0.55 else NAVY,
                 font=HEADER_FONT, align=PP_ALIGN.CENTER)
        add_text(slide, Inches(x), Inches(y0 + 0.36), Inches(card_w), Inches(0.34),
                 f"{row['waste_pct']:.1f}%", size=13, bold=True,
                 color=WHITE if fill_frac > 0.55 else NAVY, font=HEADER_FONT, align=PP_ALIGN.CENTER)


def slide_forecast_recs(prs, df, waste):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    set_bg(slide, WHITE)

    add_text(slide, Inches(0.6), Inches(0.4), Inches(12), Inches(0.7),
             "Forecast & top 3 recommendations",
             size=30, bold=True, color=NAVY, font=HEADER_FONT)
    add_text(slide, Inches(0.6), Inches(1.05), Inches(12), Inches(0.4),
             "Three operational moves, sized by impact and time-to-value.",
             size=13, color=GREY, font=BODY_FONT)

    # top — forecast chart on left (sized so its bottom sits above rec cards at y=4.4)
    add_image(slide, ROOT / "outputs" / "charts" / "forecast_bangalore.png",
              Inches(0.5), Inches(1.65), width=Inches(6.4))

    # top — context callout right
    rx = Inches(7.1); rw = Inches(5.9)
    add_rect(slide, rx, Inches(1.65), rw, Inches(2.5), LIGHT_BG)
    add_rect(slide, rx, Inches(1.65), Inches(0.1), Inches(2.5), NAVY)
    add_text(slide, rx + Inches(0.25), Inches(1.78), rw - Inches(0.3), Inches(0.4),
             "FORECAST QUALITY", size=10, bold=True, color=NAVY, font=BODY_FONT)
    add_text(slide, rx + Inches(0.25), Inches(2.15), rw - Inches(0.3), Inches(0.7),
             "Single-digit MAPE across cities",
             size=18, bold=True, color=NAVY, font=HEADER_FONT)
    add_text(slide, rx + Inches(0.25), Inches(2.85), rw - Inches(0.3), Inches(1.3),
             "Holdout MAPE: 6.1% (Mumbai) – 10.3% (Kolkata).\n"
             "Prophet captures weekly cycles cleanly. Daily granularity is enough "
             "for rider shift planning and surge threshold setting.",
             size=11, color=NAVY, font=BODY_FONT)

    # bottom — 3 rec cards
    cu = cuisine_analysis(df); vol = city_volatility(df)
    recs = generate_recommendations(df, waste, vol, cu)

    card_top = Inches(4.4); card_h = Inches(2.8); card_w = Inches(4.05); gap = Inches(0.15)
    for i, r in enumerate(recs):
        x = Inches(0.5) + (card_w + gap) * i
        # card body
        add_rect(slide, x, card_top, card_w, card_h, WHITE)
        # left accent
        add_rect(slide, x, card_top, Inches(0.08), card_h, ACCENT)
        # rank circle
        circle = slide.shapes.add_shape(MSO_SHAPE.OVAL,
                                        x + Inches(0.18), card_top + Inches(0.15),
                                        Inches(0.4), Inches(0.4))
        circle.fill.solid(); circle.fill.fore_color.rgb = NAVY
        circle.line.fill.background()
        tf = circle.text_frame; tf.margin_left = tf.margin_top = tf.margin_right = tf.margin_bottom = Emu(0)
        tf.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        rn = p.add_run(); rn.text = str(r.rank); rn.font.bold = True
        rn.font.size = Pt(13); rn.font.color.rgb = WHITE; rn.font.name = HEADER_FONT

        # Title
        add_text(slide, x + Inches(0.65), card_top + Inches(0.12), card_w - Inches(0.75), Inches(0.85),
                 r.title, size=12, bold=True, color=NAVY, font=HEADER_FONT)

        # Body — impact + complexity + ttv
        impact_text = (
            f"Impact: {r.expected_impact}\n\n"
            f"Complexity: {r.complexity}    ·    TTV: {r.time_to_value}\n"
            f"Owner: {r.owner_hint}"
        )
        add_text(slide, x + Inches(0.25), card_top + Inches(1.0), card_w - Inches(0.4), Inches(1.7),
                 impact_text, size=9.5, color=GREY, font=BODY_FONT)

    # bottom decision bar
    add_rect(slide, Inches(0.5), Inches(7.3), Inches(12.3), Inches(0.13), NAVY)


def build():
    df = load_and_prepare(ROOT / "data" / "case3_food_delivery_orders.csv")
    waste = detect_surge_waste(df, 30)
    s = quick_summary(df)

    prs = Presentation()
    prs.slide_width  = SLIDE_W
    prs.slide_height = SLIDE_H

    slide_title(prs, s, waste)
    slide_exec_summary(prs, s, waste)
    slide_demand(prs)
    slide_surge(prs, df, waste)
    slide_forecast_recs(prs, df, waste)

    out_pptx = ROOT / "outputs" / "ops_head_deck.pptx"
    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(out_pptx)
    print(f"Wrote {out_pptx.relative_to(ROOT)}")

    # Convert to PDF
    out_pdf  = ROOT / "outputs" / "ops_head_deck.pdf"
    print("Converting to PDF (LibreOffice)...")
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf",
         "--outdir", str(out_pdf.parent), str(out_pptx)],
        check=True, capture_output=True,
    )
    print(f"Wrote {out_pdf.relative_to(ROOT)}")
    return out_pptx, out_pdf


if __name__ == "__main__":
    build()
