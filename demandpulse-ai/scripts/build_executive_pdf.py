"""Build outputs/executive_summary.pdf — one-page leadership summary."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle, KeepTogether
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# Register DejaVu Sans which includes the ₹ glyph (default Helvetica does not)
pdfmetrics.registerFont(TTFont("DejaVu",       "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Bold",  "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DejaVu-Italic","/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("DejaVu", normal="DejaVu", bold="DejaVu-Bold", italic="DejaVu-Italic")

from src.preprocess import load_and_prepare, quick_summary
from src.analytics import detect_surge_waste, cuisine_analysis, city_volatility
from src.recommendations import generate_recommendations, _format_inr


def build():
    df = load_and_prepare(ROOT / "data" / "case3_food_delivery_orders.csv")
    waste = detect_surge_waste(df, 30)
    s = quick_summary(df)
    cu = cuisine_analysis(df)
    vol = city_volatility(df)
    recs = generate_recommendations(df, waste, vol, cu)

    out_path = ROOT / "outputs" / "executive_summary.pdf"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        leftMargin=1.4*cm, rightMargin=1.4*cm,
        topMargin=1.1*cm, bottomMargin=1.1*cm,
    )
    styles = getSampleStyleSheet()
    title  = ParagraphStyle("T", parent=styles["Heading1"], fontSize=18, leading=21,
                            fontName="DejaVu-Bold",
                            textColor=HexColor("#1c2541"), spaceAfter=1)
    sub    = ParagraphStyle("S", parent=styles["Normal"], fontSize=8.5,
                            fontName="DejaVu",
                            textColor=HexColor("#666666"), spaceAfter=6)
    h2     = ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11, leading=13,
                            fontName="DejaVu-Bold",
                            textColor=HexColor("#1c2541"), spaceBefore=5, spaceAfter=2)
    body   = ParagraphStyle("B", parent=styles["Normal"], fontSize=8.8, leading=11.5,
                            fontName="DejaVu",
                            textColor=HexColor("#222"))
    bullet = ParagraphStyle("Bu", parent=body, leftIndent=10, spaceAfter=1,
                            fontName="DejaVu")

    story = []
    story.append(Paragraph("DemandPulse AI — Executive Summary", title))
    story.append(Paragraph(
        f"Adaptive Rider Incentive Intelligence MVP &nbsp;|&nbsp; "
        f"Data window: {s['date_min']:%d %b %Y} – {s['date_max']:%d %b %Y} &nbsp;|&nbsp; "
        f"{s['total_orders']:,} orders across {s['n_cities']} cities, {s['n_cuisines']} cuisines",
        sub,
    ))

    # KPI strip
    kpi_data = [[
        Paragraph(f"<font size=14><b>{s['total_orders']:,}</b></font><br/><font size=7 color='#cccccc'>TOTAL ORDERS</font>", body),
        Paragraph(f"<font size=14><b>{s['surge_pct']:.1f}%</b></font><br/><font size=7 color='#cccccc'>SURGE ACTIVATION</font>", body),
        Paragraph(f"<font size=14><b>{waste['waste_pct_of_surge']:.1f}%</b></font><br/><font size=7 color='#cccccc'>SURGE WASTE</font>", body),
        Paragraph(f"<font size=14><b>{_format_inr(waste['annualised_waste_inr'])}</b></font><br/><font size=7 color='#cccccc'>ANNUAL SAVINGS OPPTY</font>", body),
        Paragraph(f"<font size=14><b>{s['avg_delivery_time']:.1f}m</b></font><br/><font size=7 color='#cccccc'>AVG DELIVERY</font>", body),
    ]]
    kpi_tbl = Table(kpi_data, colWidths=[3.65*cm]*5)
    kpi_tbl.setStyle(TableStyle([
        ("BACKGROUND",    (0,0), (-1,-1), HexColor("#1c2541")),
        ("TEXTCOLOR",     (0,0), (-1,-1), HexColor("#ffffff")),
        ("FONTNAME",      (0,0), (-1,-1), "DejaVu"),
        ("ALIGN",         (0,0), (-1,-1), "CENTER"),
        ("VALIGN",        (0,0), (-1,-1), "MIDDLE"),
        ("INNERGRID",     (0,0), (-1,-1), 0.4, HexColor("#3a5fcd")),
        ("TOPPADDING",    (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    story.append(kpi_tbl)
    story.append(Spacer(1, 0.2*cm))

    # Headline finding
    story.append(Paragraph("Headline finding", h2))
    story.append(Paragraph(
        f"Surge incentives are firing on a fixed time-of-day rule, not on real demand. "
        f"<b>{waste['waste_pct_of_surge']:.1f}% of surge activations "
        f"({waste['total_waste_orders']:,} of {waste['total_surge_orders']:,} surge orders)</b> "
        f"happened during city-hours where demand sat below the city's own Q3 threshold. "
        f"At ₹{int(waste['assumed_incentive_inr'])}/surge order, this translates to "
        f"<b>{_format_inr(waste['annualised_waste_inr'])} of avoidable spend per year</b> "
        f"with no measurable loss in delivery performance.",
        body,
    ))

    # Surge waste image
    chart_path = ROOT / "outputs" / "charts" / "surge_vs_demand.png"
    if chart_path.exists():
        img = Image(str(chart_path), width=17.5*cm, height=5.8*cm)
        story.append(Spacer(1, 0.1*cm))
        story.append(img)

    # Key insights
    story.append(Paragraph("Key insights", h2))
    for line in [
        "All 7 cities peak at <b>19:00</b>. Dinner window (19–22h) drives ~32% of daily orders.",
        "Surge rate plateaus at <b>~52% across 19:00–21:00 every day</b> — irrespective of actual demand.",
        "Weekend vs weekday daily volume is essentially flat (&lt;1% delta) — flag for marketing-calendar review.",
        "<b>Bangalore</b> and <b>Mumbai</b> together account for ~41% of total volume — natural first-pilot candidates.",
        "Per-city forecast holdout MAPE: <b>6–10%</b>. Trustworthy enough to drive weekly shift planning.",
    ]:
        story.append(Paragraph("•&nbsp;&nbsp;" + line, bullet))

    # Recommendations table
    story.append(Paragraph("Top 3 recommendations", h2))
    rec_rows = [["#", "Recommendation", "Expected impact", "TTV", "Complexity"]]
    for r in recs:
        rec_rows.append([
            str(r.rank),
            Paragraph(f"<b>{r.title}</b>", body),
            Paragraph(r.expected_impact, body),
            r.time_to_value,
            r.complexity,
        ])
    tbl = Table(rec_rows, colWidths=[0.55*cm, 6.4*cm, 6.2*cm, 1.9*cm, 2.05*cm])
    tbl.setStyle(TableStyle([
        ("BACKGROUND",      (0,0), (-1,0), HexColor("#1c2541")),
        ("TEXTCOLOR",       (0,0), (-1,0), HexColor("#ffffff")),
        ("FONTNAME",        (0,0), (-1,0), "DejaVu-Bold"),
        ("FONTNAME",        (0,1), (-1,-1), "DejaVu"),
        ("FONTSIZE",        (0,0), (-1,0), 8.5),
        ("VALIGN",          (0,0), (-1,-1), "TOP"),
        ("ROWBACKGROUNDS",  (0,1), (-1,-1), [HexColor("#f5f7fb"), HexColor("#ffffff")]),
        ("FONTSIZE",        (0,1), (-1,-1), 7.8),
        ("TOPPADDING",      (0,0), (-1,-1), 3.5),
        ("BOTTOMPADDING",   (0,0), (-1,-1), 3.5),
        ("LEFTPADDING",     (0,0), (-1,-1), 4),
        ("RIGHTPADDING",    (0,0), (-1,-1), 4),
        ("LINEBELOW",       (0,0), (-1,0), 0.4, HexColor("#1c2541")),
    ]))
    story.append(tbl)

    # Next steps
    story.append(Paragraph("Next steps", h2))
    story.append(Paragraph(
        "Approve a 4-week pilot of demand-triggered surge in <b>Bangalore</b> "
        "(highest volume, stable forecast). In parallel, stand up the 7-day forward forecast "
        "feed for fleet ops as a weekly Monday-morning artifact. Re-evaluate cuisine-mix "
        "in the incentive model after the Week-4 baseline is established. "
        "Full productionisation roadmap detailed in README.md §Future Roadmap.",
        body,
    ))

    doc.build(story)
    print(f"Wrote {out_path.relative_to(ROOT)}")
    return out_path


if __name__ == "__main__":
    build()
