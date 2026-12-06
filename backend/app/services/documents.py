"""CSV / Excel / PDF generation using only free libraries (openpyxl, reportlab)."""
import csv
import io
from datetime import date, datetime
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from ..common import d
from .stock import fmt_qty

NAVY = colors.HexColor("#0f1f3d")
GREEN = colors.HexColor("#16a34a")
GREY = colors.HexColor("#e5e7eb")
RS = "Rs."  # core PDF fonts have no rupee glyph


def money(v) -> str:
    return f"{d(v):,.2f}"


def cell(v, type_="text") -> str:
    if v is None:
        return ""
    if type_ == "money":
        return money(v)
    if type_ == "qty":
        return fmt_qty(v)
    if type_ == "date" and isinstance(v, (date, datetime)):
        return v.strftime("%d/%m/%Y")
    if type_ == "datetime" and isinstance(v, datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    return str(v)


def _raw(v, type_):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.replace(tzinfo=None)
    return v


def report_csv(rep) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow([rep["title"]])
    if rep.get("start") or rep.get("end"):
        w.writerow(["Period", f"{rep.get('start') or ''} to {rep.get('end') or ''}"])
    w.writerow([c["label"] for c in rep["columns"]])
    for r in rep["rows"]:
        w.writerow([cell(r.get(c["key"]), c["type"]).replace("\n", " ") if c["type"] in ("date", "datetime") else
                    (float(r[c["key"]]) if isinstance(r.get(c["key"]), Decimal) else r.get(c["key"], ""))
                    for c in rep["columns"]])
    w.writerow([])
    for s in rep["summary"]:
        w.writerow([s["label"], float(s["value"]) if isinstance(s["value"], Decimal) else s["value"]])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")  # BOM so Excel opens UTF-8 correctly


def report_xlsx(rep) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = rep["title"][:31]
    ws.append([rep["title"]])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([f"Period: {rep.get('start') or 'all'} to {rep.get('end') or 'all'}"])
    ws.append([])
    ws.append([c["label"] for c in rep["columns"]])
    hdr = ws.max_row
    for c in ws[hdr]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F1F3D")
    for r in rep["rows"]:
        ws.append([_raw(r.get(c["key"]), c["type"]) for c in rep["columns"]])
        row = ws.max_row
        for i, c in enumerate(rep["columns"], start=1):
            if c["type"] == "money":
                ws.cell(row, i).number_format = "#,##0.00"
            elif c["type"] == "date":
                ws.cell(row, i).number_format = "DD/MM/YYYY"
            elif c["type"] == "datetime":
                ws.cell(row, i).number_format = "DD/MM/YYYY HH:MM"
    ws.append([])
    for s in rep["summary"]:
        ws.append([s["label"], _raw(s["value"], s["type"])])
        ws.cell(ws.max_row, 1).font = Font(bold=True)
        if s["type"] == "money":
            ws.cell(ws.max_row, 2).number_format = "#,##0.00"
    for i, c in enumerate(rep["columns"], start=1):
        width = max([len(str(c["label"]))] + [len(cell(r.get(c["key"]), c["type"])) for r in rep["rows"][:200]]) + 2
        ws.column_dimensions[ws.cell(hdr, i).column_letter].width = min(max(width, 10), 45)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def _table_style(header_bg=NAVY):
    return TableStyle([("BACKGROUND", (0, 0), (-1, 0), header_bg), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                       ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8),
                       ("GRID", (0, 0), (-1, -1), 0.25, GREY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                       ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")])])


def report_pdf(rep, business_name) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm,
                            bottomMargin=12 * mm, title=rep["title"])
    st = getSampleStyleSheet()
    el = [Paragraph(f"<b>{business_name}</b>", st["Title"]), Paragraph(rep["title"], st["Heading2"]),
          Paragraph(f"Period: {rep.get('start') or 'all time'} to {rep.get('end') or 'today'}", st["Normal"]), Spacer(1, 6)]
    data = [[c["label"] for c in rep["columns"]]]
    for r in rep["rows"]:
        data.append([cell(r.get(c["key"]), c["type"])[:60] for c in rep["columns"]])
    t = Table(data, repeatRows=1)
    ts = _table_style()
    for i, c in enumerate(rep["columns"]):
        if c["type"] in ("money", "qty", "int"):
            ts.add("ALIGN", (i, 0), (i, -1), "RIGHT")
    t.setStyle(ts)
    el += [t, Spacer(1, 10)]
    for s in rep["summary"]:
        v = money(s["value"]) if s["type"] == "money" else cell(s["value"], s["type"])
        el.append(Paragraph(f"<b>{s['label']}:</b> {v}", st["Normal"]))
    doc.build(el)
    return buf.getvalue()


def _party_block(title, party, st):
    if not party:
        return Paragraph(f"<b>{title}</b><br/>Walk-in customer", st["Normal"])
    lines = [party.get("name"), party.get("address"), f"Phone: {party['phone']}" if party.get("phone") else None,
             f"GSTIN: {party['gstin']}" if party.get("gstin") else None]
    return Paragraph(f"<b>{title}</b><br/>" + "<br/>".join(x.replace("\n", "<br/>") for x in lines if x), st["Normal"])


def _doc_pdf(business, kind_title, number, date_, party_title, party, items, totals, paid, extra_lines, terms=None):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title=f"{kind_title} {number}")
    st = getSampleStyleSheet()
    biz = [f"<b><font size=14>{business.name}</font></b>", business.address, f"Phone: {business.phone}" if business.phone else None,
           f"Email: {business.email}" if business.email else None, f"GSTIN: {business.gstin}" if business.gstin else None]
    head = Table([[Paragraph("<br/>".join(x.replace("\n", "<br/>") for x in biz if x), st["Normal"]),
                   Paragraph(f"<para align=right><b><font size=16>{kind_title}</font></b><br/>No: {number}<br/>Date: {date_.strftime('%d/%m/%Y')}</para>", st["Normal"])]],
                 colWidths=[100 * mm, 82 * mm])
    el = [head, Spacer(1, 8), _party_block(party_title, party, st), Spacer(1, 8)]
    data = [["#", "Item", "SKU", "Qty", f"Unit price ({RS})", f"Disc ({RS})", "Tax %", f"Total ({RS})"]]
    for i, it in enumerate(items, 1):
        data.append([i, it["name"][:40], it["sku"], fmt_qty(it["quantity"]), money(it["unit_price"]), money(it["discount"]),
                     f"{d(it['tax_rate']):g}", money(it["line_total"])])
    t = Table(data, repeatRows=1, colWidths=[8 * mm, 56 * mm, 24 * mm, 14 * mm, 25 * mm, 20 * mm, 12 * mm, 23 * mm])
    ts = _table_style()
    ts.add("ALIGN", (3, 0), (-1, -1), "RIGHT")
    t.setStyle(ts)
    el += [t, Spacer(1, 8)]
    rows = [["Subtotal", money(totals["subtotal"])], ["Discount", f"- {money(totals['discount_total'])}"],
            ["Tax (GST)", money(totals["tax_total"])], ["Grand total", money(totals["total"])],
            ["Paid", money(paid)], ["Outstanding", money(d(totals["total"]) - d(paid))]]
    tt = Table(rows, colWidths=[40 * mm, 32 * mm], hAlign="RIGHT")
    tt.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), 9), ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                            ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"), ("LINEABOVE", (0, 3), (-1, 3), 0.5, NAVY)]))
    el += [tt, Spacer(1, 8)]
    for line in extra_lines:
        el.append(Paragraph(line, st["Normal"]))
    if terms:
        el += [Spacer(1, 10), Paragraph("<b>Terms &amp; conditions</b>", st["Normal"]), Paragraph(terms.replace("\n", "<br/>"), st["Normal"])]
    doc.build(el)
    return buf.getvalue()


def invoice_pdf(business, sale, payments) -> bytes:
    items = [dict(name=i.name, sku=i.sku, quantity=i.quantity, unit_price=i.unit_price, discount=i.discount,
                  tax_rate=i.tax_rate, line_total=i.line_total) for i in sale.items]
    party = None
    if sale.customer:
        c = sale.customer
        party = dict(name=c.name, address=c.address, phone=c.phone, gstin=c.gstin)
    methods = ", ".join(sorted({p.method for p in payments})) or "-"
    extra = [f"Payment method: {methods}", f"Status: {sale.status}"]
    return _doc_pdf(business, "TAX INVOICE", sale.number, sale.sale_date, "Bill to", party, items,
                    dict(subtotal=sale.subtotal, discount_total=sale.discount_total, tax_total=sale.tax_total, total=sale.total),
                    sale.paid_amount, extra, business.terms)


def purchase_pdf(business, po) -> bytes:
    items = [dict(name=i.product.name, sku=i.product.sku, quantity=i.quantity, unit_price=i.unit_price,
                  discount=i.discount, tax_rate=i.tax_rate, line_total=i.line_total) for i in po.items]
    s = po.supplier
    party = dict(name=s.name, address=s.address, phone=s.phone, gstin=s.gstin) if s else None
    return _doc_pdf(business, "PURCHASE ORDER", po.number, po.order_date, "Supplier", party, items,
                    dict(subtotal=po.subtotal, discount_total=po.discount_total, tax_total=po.tax_total, total=po.total),
                    po.paid_amount, [f"Status: {po.status}"] + ([f"Notes: {po.notes}"] if po.notes else []))
