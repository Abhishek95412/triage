"""PDF report rendering."""

from __future__ import annotations

import json
from io import BytesIO
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


def _safe(value: Any) -> str:
    text = "" if value is None else str(value)
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_pdf_report(
    case: dict[str, Any],
    scan: dict[str, Any],
    findings: list[dict[str, Any]],
    tool_version: str,
) -> bytes:
    """Build an in-memory PDF report with case, scan, hashes, findings and errors."""
    buffer = BytesIO()
    page_size = landscape(A4)
    doc = BaseDocTemplate(buffer, pagesize=page_size, title="ForensiScan triage report")
    frame = Frame(12 * mm, 12 * mm, page_size[0] - 24 * mm, page_size[1] - 24 * mm)
    doc.addPageTemplates([PageTemplate(id="report", frames=[frame])])
    styles = getSampleStyleSheet()
    compact = ParagraphStyle(
        "Compact",
        parent=styles["BodyText"],
        fontSize=7,
        leading=9,
        wordWrap="CJK",
    )
    story = [
        Paragraph("ForensiScan Evidence Triage Report", styles["Title"]),
        Paragraph(
            "Flagged items are leads for examiner review, not proof of wrongdoing. "
            "Scores are review priorities, not probabilities.",
            styles["BodyText"],
        ),
        Spacer(1, 6 * mm),
    ]
    metadata = [
        ["Case ID", case["id"], "Tool version", tool_version],
        ["Examiner", case["examiner_name"], "Description", case["description"]],
        ["Evidence folder", case["evidence_path"], "Model", scan["model_version"]],
        ["Scan start", scan["started_at"], "Scan end", scan["ended_at"]],
        ["Input hashes", scan["input_hashes_json"], "Errors", scan["errors_json"]],
    ]
    metadata_cells = [
        [Paragraph(_safe(value), compact) for value in row]
        for row in metadata
    ]
    table = Table(metadata_cells, colWidths=[26 * mm, 90 * mm, 24 * mm, 120 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eaf0f6")),
                ("BACKGROUND", (2, 0), (2, -1), colors.HexColor("#eaf0f6")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.extend([table, Spacer(1, 6 * mm), Paragraph("Findings", styles["Heading2"])])
    headers = ["Priority", "Category", "File", "Modified", "SHA-256", "Reasons / examiner review"]
    rows = [[Paragraph(_safe(value), compact) for value in headers]]
    for item in findings:
        reasons = json.loads(item["reasons_json"])
        details = "; ".join(reasons)
        details += f" | Review: {item['review_status']} {item['review_notes']}"
        rows.append(
            [
                Paragraph(str(item["score"]), compact),
                Paragraph(_safe(item["category"]), compact),
                Paragraph(_safe(item["full_path"]), compact),
                Paragraph(_safe(item["modified_at"]), compact),
                Paragraph(_safe(item["sha256"]), compact),
                Paragraph(_safe(details), compact),
            ]
        )
    findings_table = Table(
        rows,
        repeatRows=1,
        colWidths=[15 * mm, 22 * mm, 65 * mm, 35 * mm, 48 * mm, 75 * mm],
    )
    findings_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17324d")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 6),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f8fb")]),
            ]
        )
    )
    story.append(findings_table)
    doc.build(story)
    return buffer.getvalue()
