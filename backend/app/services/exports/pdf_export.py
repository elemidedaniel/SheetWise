"""PDF reports built with ReportLab: data quality reports and analysis summaries."""

import io
from datetime import UTC, datetime
from xml.sax.saxutils import escape

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.services.analysis.executor import fmt

INDIGO = colors.HexColor("#4F46E5")
INK = colors.HexColor("#1F2937")
MUTED = colors.HexColor("#6B7280")
LINE = colors.HexColor("#E5E7EB")
SEV_COLORS = {"high": "#B91C1C", "medium": "#B45309", "low": "#4B5563", "info": "#2563EB"}


def _styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=base["Title"], fontName="Helvetica-Bold", fontSize=18, textColor=INK, alignment=0, spaceAfter=4),
        "meta": ParagraphStyle("m", parent=base["Normal"], fontSize=9, textColor=MUTED, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=12.5, textColor=INK, spaceBefore=12, spaceAfter=6),
        "h3": ParagraphStyle("h3", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=10.5, textColor=INK, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("b", parent=base["Normal"], fontSize=9.5, leading=13.5, textColor=INK),
        "small": ParagraphStyle("s", parent=base["Normal"], fontSize=8.5, leading=11.5, textColor=MUTED),
        "cell": ParagraphStyle("c", parent=base["Normal"], fontSize=8, leading=10, textColor=INK),
    }


def _p(text, style) -> Paragraph:
    return Paragraph(escape(str(text)), style)


def _cell(v) -> str:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return fmt(v)
    return "" if v is None else str(v)


def _table(columns, rows, st, max_rows=40, col_widths=None) -> Table:
    data = [[_p(c, st["cell"]) for c in columns]]
    for row in rows[:max_rows]:
        data.append([_p(_cell(v), st["cell"]) for v in row])
    t = Table(data, repeatRows=1, colWidths=col_widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F3F4F6")),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, LINE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def _kv_table(pairs: dict, st) -> Table:
    rows = [[_p(k, st["cell"]), _p(_cell(v), st["cell"])] for k, v in pairs.items()]
    t = Table(rows, colWidths=[85 * mm, 80 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, LINE), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return t


def _chart_drawing(chart: dict | None) -> Drawing | None:
    if not chart or not chart.get("data") or chart.get("type") not in ("bar", "line", "area", "pie"):
        return None
    data = chart["data"][:24]
    xk, yks = chart["x_key"], chart["y_keys"][:4]
    series = []
    for yk in yks:
        vals = [d.get(yk) if isinstance(d.get(yk), (int, float)) else 0 for d in data]
        series.append(vals)
    if not series or not any(any(v for v in s) for s in series):
        return None
    labels = [str(d.get(xk))[:12] for d in data]
    w, h = 170 * mm, 70 * mm
    drawing = Drawing(w, h)
    palette = [INDIGO, colors.HexColor("#0EA5E9"), colors.HexColor("#F59E0B"), colors.HexColor("#10B981")]
    if chart["type"] in ("line", "area"):
        lp = LinePlot()
        lp.x, lp.y, lp.width, lp.height = 40, 30, w - 60, h - 50
        lp.data = [[(i, v) for i, v in enumerate(s)] for s in series]
        for i in range(len(series)):
            lp.lines[i].strokeColor = palette[i % 4]
            lp.lines[i].strokeWidth = 1.5
        lp.xValueAxis.valueSteps = list(range(len(labels)))
        lp.xValueAxis.labelTextFormat = lambda v: labels[int(v)] if 0 <= int(v) < len(labels) and int(v) % max(1, len(labels) // 8) == 0 else ""
        lp.xValueAxis.labels.fontSize = 6
        lp.yValueAxis.labels.fontSize = 7
        drawing.add(lp)
    else:
        bc = VerticalBarChart()
        bc.x, bc.y, bc.width, bc.height = 40, 35, w - 60, h - 55
        bc.data = series
        bc.categoryAxis.categoryNames = labels
        bc.categoryAxis.labels.angle = 30 if len(labels) > 6 else 0
        bc.categoryAxis.labels.boxAnchor = "ne" if len(labels) > 6 else "n"
        bc.categoryAxis.labels.fontSize = 6
        bc.valueAxis.labels.fontSize = 7
        bc.valueAxis.valueMin = min(0, min(min(s) for s in series))
        for i in range(len(series)):
            bc.bars[i].fillColor = palette[i % 4]
            bc.bars[i].strokeColor = None
        drawing.add(bc)
    if chart.get("y_label"):
        drawing.add(String(40, h - 10, str(chart["y_label"])[:80], fontSize=7, fillColor=MUTED))
    return drawing


def _doc(buf, title):
    return SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                             title=title, author="SheetWise")


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, "Generated by SheetWise. Figures are calculated from the uploaded data.")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def quality_report_pdf(dataset, sheet) -> bytes:
    st = _styles()
    buf = io.BytesIO()
    doc = _doc(buf, f"Data quality report: {dataset.name}")
    report = sheet.quality_report or {}
    schema = sheet.schema_metadata or {}
    s = report.get("summary", {})
    story = [
        _p("Data quality report", st["title"]),
        _p(f"{dataset.name}  |  sheet: {sheet.sheet_name}  |  file: {dataset.original_filename}  |  generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC", st["meta"]),
        _p("Summary", st["h2"]),
        _kv_table({
            "Quality score (out of 100)": s.get("score"), "Rows": s.get("rows"), "Columns": s.get("columns"),
            "Missing cells": f"{fmt(s.get('missing_cells'))} ({s.get('missing_pct', 0)}%)", "Duplicate rows": s.get("duplicate_rows"),
            "Issues (high / medium / low / info)": " / ".join(str((s.get("issues_by_severity") or {}).get(k, 0)) for k in ("high", "medium", "low", "info")),
        }, st),
        _p("Issues", st["h2"]),
    ]
    issues = report.get("issues", [])
    if not issues:
        story.append(_p("No issues found.", st["body"]))
    for issue in issues:
        sev = issue["severity"]
        block = [Paragraph(f'<font color="{SEV_COLORS[sev]}"><b>{sev.upper()}</b></font>  <b>{escape(issue["title"])}</b>', st["body"]),
                 _p(issue["description"], st["small"])]
        if issue.get("examples"):
            ex = []
            for e in issue["examples"][:5]:
                if "variants" in e:
                    ex.append(" / ".join(f"'{v['value']}' ({v['count']})" for v in e["variants"]))
                else:
                    ex.append(", ".join(f"{k} {v}" for k, v in e.items()))
            block.append(_p("Examples: " + "; ".join(ex), st["small"]))
        if issue.get("suggestion"):
            block.append(_p(f"Suggested fix: {issue['suggestion'].get('label')}", st["small"]))
        block.append(Spacer(1, 5))
        story.append(KeepTogether(block))

    story.append(_p("Columns", st["h2"]))
    rows = []
    for c in schema.get("columns", []):
        stats = c.get("stats") or {}
        if c["dtype"] == "number":
            detail = f"min {fmt(stats.get('min'))}, max {fmt(stats.get('max'))}, mean {fmt(stats.get('mean'))}"
        elif c["dtype"] == "date":
            detail = f"{stats.get('min')} to {stats.get('max')}"
        elif stats.get("top_values"):
            detail = "top: " + ", ".join(f"{t['value']} ({t['count']})" for t in stats["top_values"][:3])
        else:
            detail = ""
        rows.append([c["name"], c["dtype"], c["missing"], c.get("unique"), detail])
    story.append(_table(["Column", "Type", "Missing", "Distinct", "Details"], rows, st, max_rows=300,
                        col_widths=[38 * mm, 18 * mm, 16 * mm, 16 * mm, 86 * mm]))
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def _analysis_block(a, st, index: int | None = None) -> list:
    story = []
    heading = f"{index}. {a.question}" if index else a.question
    story.append(_p(heading, st["h2"]))
    story.append(_p(f"{a.created_at:%Y-%m-%d %H:%M} UTC  |  status: {a.execution_status}  |  explanation: {a.explanation_source or 'n/a'}", st["small"]))
    expl = a.ai_explanation or {}
    if expl.get("answer"):
        story.append(Spacer(1, 4))
        story.append(_p(expl["answer"], st["body"]))
    if a.error_message:
        story.append(_p(a.error_message, st["body"]))
    for key, label in (("findings", "Verified findings"), ("possible_explanations", "Possible explanations (not verified)"),
                       ("recommendations", "Recommendations"), ("limitations", "Limitations")):
        items = expl.get(key) or []
        if items:
            story.append(_p(label, st["h3"]))
            for item in items:
                story.append(_p(f"- {item}", st["body"]))
    result = a.computed_result or {}
    if result.get("summary"):
        story.append(_p("Key figures", st["h3"]))
        story.append(_kv_table(result["summary"], st))
    drawing = _chart_drawing(result.get("chart"))
    if drawing:
        story.append(Spacer(1, 6))
        story.append(drawing)
    table = result.get("table")
    if table and table.get("rows"):
        story.append(_p("Results table" + (f" (first 40 of {table['total_rows']:,} rows)" if table["total_rows"] > 40 else ""), st["h3"]))
        story.append(_table(table["columns"], table["rows"], st))
    if result.get("calculation"):
        story.append(_p("How this was calculated", st["h3"]))
        for step in result["calculation"]:
            story.append(_p(f"- {step}", st["small"]))
    return story


def analyses_pdf(title: str, dataset_name: str, analyses: list) -> bytes:
    st = _styles()
    buf = io.BytesIO()
    doc = _doc(buf, title)
    story = [
        _p(title, st["title"]),
        _p(f"Dataset: {dataset_name}  |  {len(analyses)} question(s)  |  generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC", st["meta"]),
    ]
    for i, a in enumerate(analyses, start=1):
        story.extend(_analysis_block(a, st, i if len(analyses) > 1 else None))
        story.append(Spacer(1, 8))
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()


def insights_pdf(dataset, sheet, payload: dict) -> bytes:
    st = _styles()
    buf = io.BytesIO()
    doc = _doc(buf, f"Insights: {dataset.name}")
    story = [_p("Insights report", st["title"]),
             _p(f"{dataset.name}  |  sheet: {sheet.sheet_name}  |  generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC", st["meta"])]
    if payload.get("narrative"):
        story += [_p("Summary", st["h2"]), _p(payload["narrative"], st["body"])]
    labels = {"summary": "Overview", "performance": "Performance", "trend": "Trends", "pattern": "Patterns",
              "quality": "Data quality", "recommendation": "Recommendations"}
    for cat, label in labels.items():
        items = [i for i in payload.get("insights", []) if i["category"] == cat]
        if not items:
            continue
        story.append(_p(label, st["h2"]))
        for i in items:
            block = [_p(i["title"], st["h3"]), _p(i["detail"], st["body"])]
            if i.get("figures"):
                block.append(_p("  |  ".join(f"{k}: {_cell(v)}" for k, v in i["figures"].items()), st["small"]))
            story.append(KeepTogether(block))
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
