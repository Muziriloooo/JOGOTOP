import io, csv, zipfile
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph
from xml.sax.saxutils import escape
import qrcode, qrcode.image.svg
from fastapi import Response
from db import demo, base
from domain import require


def output(buf, ext):
    return Response(
        buf.getvalue(),
        media_type={
            "png": "image/png",
            "svg": "image/svg+xml",
            "pdf": "application/pdf",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }[ext],
        headers={"Content-Disposition": f'inline; filename="SIM.{ext}"'},
    )


def qr(r, ext="png"):
    buf = io.BytesIO()
    qrcode.make(
        base + "/e/" + r.qr,
        image_factory=qrcode.image.svg.SvgPathFillImage if ext == "svg" else None,
    ).save(buf)
    buf.seek(0)
    return buf


def labels(records, rows, size, a4, margin, gap, copies):
    require(
        size in ["40x25", "50x30", "60x40", "80x50", "100x60"]
        and 0 <= margin <= 30
        and 0 <= gap <= 15
        and 1 <= copies <= 20
        and len(records) * copies <= 500,
        "Dimensões ou quantidade inválidas",
    )
    w, h = [float(i) * mm for i in size.split("x")]
    W, H = A4 if a4 else (w, h)
    m = margin * mm if a4 else 0
    g = gap * mm
    nx = int((W - 2 * m + g + 0.001) / (w + g))
    ny = int((H - 2 * m + g + 0.001) / (h + g))
    buf = io.BytesIO()
    p = Canvas(buf, pagesize=(W, H))
    for j, r in enumerate(records * copies):
        if j and j % (nx * ny) == 0:
            p.showPage()
        x = m + j % nx * (w + g)
        y = H - m - h - (j // nx % ny) * (h + g)
        p.saveState()
        p.translate(x, y)
        p.setFillColorRGB(0, 0.18, 0.45)
        p.rect(0, h * 0.81, w, h * 0.19, fill=1, stroke=0)

        def line(text, x, y, width, sz, color):
            p.setFillColor(color)
            p.setFont(
                "Helvetica-Bold",
                min(sz, width / max(1, p.stringWidth(text, "Helvetica-Bold", 1))),
            )
            p.drawString(x, y, text)

        line(
            "SIM   /   MANUTENÇÃO" + ("   •   DEMO" if demo else ""),
            4,
            h * 0.86,
            w - 8,
            h * 0.1,
            "white",
        )
        p.setFillColorRGB(1, 0.79, 0)
        p.rect(0, 0, w, h * 0.14, fill=1, stroke=0)
        line(
            "ESCANEIE PARA SOLICITAR MANUTENÇÃO",
            3,
            h * 0.04,
            w - 6,
            h * 0.08,
            "#00265c",
        )
        q = h * 0.66
        p.drawImage(ImageReader(qr(r)), 0, h * 0.145, q, q)
        a = rows.get(r.body.get("Equipamento"))
        fields = (
            [
                a.id,
                "VOID " + (a.body.get("VOID") or "—"),
                rows[a.body["Modelo"]].body["Nome"],
            ]
            if a
            else ["LIVRE", r.id]
        )
        if a:
            fields.append(rows[rows[a.body["Modelo"]].body["Fabricante"]].body["Nome"])
        for i, t in enumerate(fields):
            line(t, q, h * (0.65 - 0.14 * i), w - q - 4, h * 0.09, "#00265c")
        p.restoreState()
        if a4 and margin >= 6:
            p.setFont("Helvetica", 7)
            p.line(m, 7, m + 50 * mm, 7)
            p.drawString(m + 51 * mm, 6, "50 mm")
    p.save()
    return output(buf, "pdf")


def export(title, items, ext, template=False):
    buf = io.BytesIO()
    if ext == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "SIM"
        ws.freeze_panes = "A2"
        headers = list(dict.fromkeys(k for row in items for k in row))
        for i, row in enumerate([dict(zip(headers, headers))] + items, 1):
            for j, k in enumerate(headers, 1):
                cell = ws.cell(i, j, str(row.get(k, "")))
                cell.data_type = "s"
                cell.number_format = "@"
                if i == 1:
                    cell.fill = PatternFill("solid", fgColor="003580")
                    cell.font = Font(color="FFFFFF", bold=True)
                    ws.column_dimensions[get_column_letter(j)].width = 26
        if template:
            ws.delete_rows(2)
            wb.create_sheet("Instruções").append(
                [
                    "Campos com * obrigatórios. Use texto para identificadores. Exemplo fictício de VOID: 0000123. Relações por ID ou nome único."
                ]
            )
        wb.save(buf)
    else:
        doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=28, rightMargin=28)
        styles = getSampleStyleSheet()
        pages = [
            Paragraph(
                "SIM   /   " + escape(title) + ("   ·   DEMONSTRAÇÃO" if demo else ""),
                styles["Heading1"],
            )
        ]
        for item in items:
            for k, v in item.items():
                if v is None or v == "":
                    continue
                pages.append(
                    Paragraph(
                        "<b>" + escape(k) + "</b>   " + escape(str(v)),
                        styles["Heading3" if k == "Código" else "BodyText"],
                    )
                )
        doc.build(pages)
    return output(buf, ext)


def sheet(data, name, index):
    if name.endswith(".csv"):
        text = data.decode("utf-8-sig")
        rows = list(
            csv.reader(
                io.StringIO(text), delimiter=";" if ";" in text.splitlines()[0] else ","
            )
        )
        names = ["CSV"]
    else:
        require(name.endswith(".xlsx"), "Use XLSX ou CSV")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            require(
                sum(x.file_size for x in z.infolist()) < 32000000,
                "Planilha muito grande",
            )
        wb = load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
        names = wb.sheetnames
        ws = wb.worksheets[index]
        require(
            (ws.max_row or 0) <= 1001 and (ws.max_column or 0) <= 100,
            "Limite de 1000 linhas e 100 colunas",
        )
        rows = []
        for line in ws:
            require(
                not any(c.data_type == "f" for c in line),
                "Substitua fórmulas por valores",
            )
            rows.append([c.value if c.value != None else "" for c in line])
    require(1 < len(rows) <= 1001, "Preencha entre 1 e 1000 linhas")
    return dict(names=names, rows=rows)
