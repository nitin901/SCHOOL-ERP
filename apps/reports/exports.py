import io
import mimetypes
from django.http import HttpResponse
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def export_queryset_to_excel(filename: str, sheet_title: str, headers: list[str], rows: list[list]):
    if not mimetypes.inited:
        try:
            mimetypes.init()
        except PermissionError:
            mimetypes.inited = True
            mimetypes.types_map.setdefault(".xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            mimetypes.types_map.setdefault(".xml", "application/xml")
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = sheet_title[:31]
    ws.append(headers)
    for row in rows:
        ws.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    response = HttpResponse(
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def render_simple_pdf(filename: str, title: str, lines: list[str]) -> HttpResponse:
    buf = io.BytesIO()
    p = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    p.setFont("Helvetica-Bold", 16)
    p.drawString(50, height - 55, title)
    p.setFont("Helvetica", 10)
    y = height - 90
    for line in lines:
        if y < 60:
            p.showPage()
            p.setFont("Helvetica", 10)
            y = height - 55
        p.drawString(50, y, str(line)[:110])
        y -= 18
    p.showPage()
    p.save()
    buf.seek(0)
    response = HttpResponse(buf.getvalue(), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response
