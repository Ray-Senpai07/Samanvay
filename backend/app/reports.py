"""Checklist audit report as a PDF (reportlab).

Generated on demand, so the chain-verification status printed in it is always
the status at the moment of download.
"""
import io
import uuid

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from . import audit, checklists
from .db import now_iso, read_conn
from .seed import CHECKLIST_TEMPLATE

RED_BG = colors.HexColor("#fdecea")
GREEN = colors.HexColor("#1b6e2b")
RED = colors.HexColor("#b00020")


def build_checklist_pdf(checklist_id: str) -> bytes:
    cl = checklists.get(checklist_id)
    template = {t["id"]: t for t in CHECKLIST_TEMPLATE["items"]}
    incident_ids = [str(uuid.uuid5(checklists._NS, f"{checklist_id}:{i['item_id']}")) for i in cl["items"]]

    with read_conn() as conn:
        chain = audit.verify(conn)
        marks = ",".join("?" * (len(incident_ids) + 1))
        related = conn.execute(
            f"SELECT * FROM audit_log WHERE entity_id IN ({marks}) ORDER BY idx",
            [checklist_id, *incident_ids],
        ).fetchall()

    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=8, leading=10)
    story = [
        Paragraph("SAMANVAY · Checklist Audit Report", styles["Title"]),
        Paragraph(CHECKLIST_TEMPLATE["title"], styles["Heading2"]),
        Spacer(1, 4 * mm),
    ]

    meta = [
        ["Sector", cl["sector_name"]],
        ["Submitted by", cl["submitted_by_name"]],
        ["Filled at (device time)", cl["client_time"]],
        ["Received at (server time)", cl["server_time"]],
        ["Result", f"{cl['passed_count']} passed / {cl['failed_count']} failed"],
        ["Checklist ID", cl["id"]],
    ]
    t = Table(meta, colWidths=[50 * mm, 120 * mm])
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story += [t, Spacer(1, 6 * mm), Paragraph("Items", styles["Heading3"])]

    rows = [["#", "Item", "Critical", "Result", "Note"]]
    style = [
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eeeeee")),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]
    for n, item in enumerate(cl["items"], start=1):
        tpl = template[item["item_id"]]
        rows.append([str(n), Paragraph(tpl["label"], small), "YES" if tpl["critical"] else "",
                     "PASS" if item["passed"] else "FAIL", Paragraph(item.get("note") or "", small)])
        if not item["passed"]:
            style += [("BACKGROUND", (0, n), (-1, n), RED_BG), ("TEXTCOLOR", (3, n), (3, n), RED),
                      ("FONTNAME", (3, n), (3, n), "Helvetica-Bold")]
        else:
            style.append(("TEXTCOLOR", (3, n), (3, n), GREEN))
    items_table = Table(rows, colWidths=[8 * mm, 80 * mm, 18 * mm, 16 * mm, 48 * mm], repeatRows=1)
    items_table.setStyle(TableStyle(style))
    story += [items_table, Spacer(1, 6 * mm), Paragraph("Related audit entries", styles["Heading3"])]

    audit_rows = [["Index", "Action", "Server time", "Entry hash (SHA-256)"]]
    for r in related:
        audit_rows.append([str(r["idx"]), r["action"], r["server_time"], Paragraph(r["entry_hash"], small)])
    at = Table(audit_rows, colWidths=[14 * mm, 40 * mm, 46 * mm, 70 * mm], repeatRows=1)
    at.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story += [at, Spacer(1, 6 * mm)]

    if chain["valid"]:
        verdict = f'<font color="#1b6e2b"><b>VALID</b></font> — {chain["checked"]} entries checked'
    else:
        verdict = (f'<font color="#b00020"><b>BROKEN at entry {chain["first_broken_index"]}</b></font> — '
                   f'the audit log has been altered after it was written')
    story += [
        Paragraph(f"Audit chain verification at {now_iso()}: {verdict}", styles["BodyText"]),
        Spacer(1, 3 * mm),
        Paragraph("Each audit entry contains the SHA-256 hash of the previous one. Changing any past entry "
                  "breaks every hash after it, so tampering is detectable.", small),
    ]

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, title="SAMANVAY Checklist Report",
                      leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm
                      ).build(story)
    return buf.getvalue()
