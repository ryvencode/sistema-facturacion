from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import landscape, letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

def _format_price(centavos):
    """Convierte centavos enteros a pesos dominicanos."""
    centavos = int(centavos or 0)
    return f"RD$ {centavos // 100:,.2f}"

def _safe_text(value):
    """Prepara texto para mostrarlo dentro de un Paragraph."""
    if value is None or value == "":
        return "-"
    return escape(str(value))

def _business_header(business, styles):
    """Construye el encabezado con los datos del negocio."""
    business = business or {}

    commercial_name = business.get("nombre_comercial") or "Sistema de Facturación"
    legal_name = business.get("razon_social")
    rnc = business.get("rnc")
    phone = business.get("telefono")
    email = business.get("correo")
    address_parts = [
        business.get("direccion"),
        business.get("ciudad"),
        business.get("provincia"),
        business.get("pais"),
    ]
    address = ", ".join(str(part) for part in address_parts if part)

    details = [
        Paragraph(f"<b>{_safe_text(commercial_name)}</b>", styles["BusinessName"])
    ]

    if legal_name:
        details.append(Paragraph(_safe_text(legal_name), styles["SmallText"]))

    if rnc:
        details.append(Paragraph(f"RNC: {_safe_text(rnc)}", styles["SmallText"]))

    if phone:
        details.append(Paragraph(f"Teléfono: {_safe_text(phone)}", styles["SmallText"]))

    if email:
        details.append(Paragraph(f"Correo: {_safe_text(email)}", styles["SmallText"]))

    if address:
        details.append(Paragraph(_safe_text(address), styles["SmallText"]))

    logo_path = business.get("logo_path")
    logo = ""

    if logo_path:
        logo_file = Path(logo_path)
        if logo_file.is_file():
            try:
                logo = Image(str(logo_file), width=0.85 * inch, height=0.85 * inch)
                logo.hAlign = "LEFT"
            except (OSError, ValueError):
                logo = ""

    if logo:
        header = Table(
            [[logo, details]],
            colWidths=[1.05 * inch, 6.0 * inch],
        )
    else:
        header = Table([[details]], colWidths=[7.05 * inch])

    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LINEBELOW", (0, 0), (-1, -1), 1, colors.HexColor("#334155")),
            ]
        )
    )

    return header

def _footer(canvas, document):
    """Agrega numeración de páginas."""
    canvas.saveState()
    page_width, _ = document.pagesize

    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawString(
        document.leftMargin,
        0.35 * inch,
        "Sistema de Facturación",
    )
    canvas.drawRightString(
        page_width - document.rightMargin,
        0.35 * inch,
        f"Página {document.page}",
    )
    canvas.restoreState()


def _build_styles():
    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="BusinessName",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            textColor=colors.HexColor("#0F172A"),
            spaceAfter=3,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SmallText",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            textColor=colors.HexColor("#475569"),
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Heading1"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0F172A"),
            spaceBefore=12,
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="Metadata",
            parent=styles["Normal"],
            fontSize=8,
            leading=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#64748B"),
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableCell",
            parent=styles["Normal"],
            fontSize=7,
            leading=9,
            alignment=TA_LEFT,
        )
    )

    styles.add(
        ParagraphStyle(
            name="TableHeader",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=7,
            leading=9,
            textColor=colors.white,
            alignment=TA_LEFT,
        )
    )

    return styles

def _paragraph(value, style):
    return Paragraph(_safe_text(value), style)

def _report_columns(report_type, styles):
    """Define las columnas según el informe seleccionado."""
    definitions = {
        "Ventas": [
            ("numero_factura", "Factura", 1.00),
            ("cliente", "Cliente", 1.55),
            ("fecha_emision", "Fecha", 0.95),
            ("subtotal_centavos", "Subtotal", 1.00),
            ("impuesto_centavos", "ITBIS", 0.90),
            ("total_centavos", "Total", 1.00),
        ],
        "Compras": [
            ("numero_compra", "Compra", 1.00),
            ("proveedor", "Proveedor", 1.55),
            ("fecha", "Fecha", 0.95),
            ("subtotal_centavos", "Subtotal", 1.00),
            ("impuesto_centavos", "ITBIS", 0.90),
            ("total_centavos", "Total", 1.00),
        ],
        "Inventario": [
            ("codigo", "Código", 0.90),
            ("nombre", "Producto", 1.80),
            ("precio_centavos", "Precio de venta", 1.10),
            ("cantidad_existencias", "Existencias", 0.90),
            ("estado_inventario", "Estado", 1.00),
        ],
        "Clientes": [
            ("nombre", "Nombre", 1.30),
            ("documento", "Documento", 1.00),
            ("telefono", "Teléfono", 0.90),
            ("direccion", "Dirección", 1.45),
            ("correo", "Correo electrónico", 1.50),
            ("activo", "Estado", 0.75),
        ],
    }

    if report_type not in definitions:
        raise ValueError("El tipo de informe seleccionado no es válido.")

    columns = definitions[report_type]
    headers = [
        _paragraph(label, styles["TableHeader"])
        for _, label, _ in columns
    ]

    return columns, headers

def _row_values(report_type, row, columns, styles):
    values = []

    for key, _, _ in columns:
        value = row.get(key)

        if key in (
            "subtotal_centavos",
            "impuesto_centavos",
            "total_centavos",
            "precio_centavos",
        ):
            value = _format_price(value)

        elif key == "activo":
            value = "Activo" if value == 1 else "Inactivo"

        values.append(_paragraph(value, styles["TableCell"]))

    return values


def _summary_section(summary, styles):
    if not summary:
        return []

    values = [
        ["Resumen de ventas", ""],
        ["Cantidad de facturas", str(summary.get("cantidad_facturas", 0))],
        ["Subtotal", _format_price(summary.get("subtotal_centavos", 0))],
        ["ITBIS", _format_price(summary.get("impuesto_centavos", 0))],
        ["Total", _format_price(summary.get("total_centavos", 0))],
    ]

    table = Table(values, colWidths=[2.0 * inch, 1.5 * inch])

    table.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (1, 0)),
                ("BACKGROUND", (0, 0), (1, 0), colors.HexColor("#334155")),
                ("TEXTCOLOR", (0, 0), (1, 0), colors.white),
                ("FONTNAME", (0, 0), (1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (0, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 1), (1, -1), "RIGHT"),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    return [table, Spacer(1, 14)]


def generate_report_pdf(
    output_path,
    report_type,
    rows,
    business=None,
    start_date=None,
    end_date=None,
    summary=None,
):
    """
    Genera un PDF con los datos de un informe.

    output_path: destino del archivo PDF.
    report_type: Ventas, Compras, Inventario o Clientes.
    rows: lista de diccionarios devuelta por report_repository.
    business: diccionario devuelto por business_repository.get_business().
    start_date/end_date: fechas opcionales para Ventas y Compras.
    summary: resumen opcional del informe de ventas.
    """
    output_path = Path(output_path)

    if report_type not in ("Ventas", "Compras", "Inventario", "Clientes"):
        raise ValueError("El tipo de informe seleccionado no es válido.")

    if not output_path.parent.exists():
        raise FileNotFoundError("La carpeta de destino no existe.")

    styles = _build_styles()
    columns, headers = _report_columns(report_type, styles)

    document = SimpleDocTemplate(
        str(output_path),
        pagesize=landscape(letter),
        rightMargin=0.55 * inch,
        leftMargin=0.55 * inch,
        topMargin=0.55 * inch,
        bottomMargin=0.65 * inch,
        title=f"Informe de {report_type}",
        author=(business or {}).get("nombre_comercial", "Sistema de Facturación"),
    )

    story = [
        _business_header(business, styles),
        Paragraph(f"INFORME DE {escape(report_type.upper())}", styles["ReportTitle"]),
    ]

    metadata = [
        f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    ]

    if start_date is not None and end_date is not None:
        metadata.append(
            f"Período: {escape(str(start_date))} al {escape(str(end_date))}"
        )

    story.append(Paragraph(" | ".join(metadata), styles["Metadata"]))
    story.append(Spacer(1, 16))

    story.extend(_summary_section(summary, styles))

    table_data = [headers]

    for row in rows:
        table_data.append(_row_values(report_type, row, columns, styles))

    if not rows:
        table_data.append(
            [
                _paragraph("No se encontraron registros para este informe.", styles["TableCell"]),
                *[
                    _paragraph("", styles["TableCell"])
                    for _ in range(len(columns) - 1)
                ],
            ]
        )

    available_width = landscape(letter)[0] - document.leftMargin - document.rightMargin
    total_weight = sum(weight for _, _, weight in columns)
    column_widths = [
        available_width * weight / total_weight
        for _, _, weight in columns
    ]

    results_table = Table(
        table_data,
        colWidths=column_widths,
        repeatRows=1,
        hAlign="LEFT",
    )

    results_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#334155")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
                    colors.white,
                    colors.HexColor("#F1F5F9"),
                ]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    story.append(results_table)

    document.build(
        story,
        onFirstPage=_footer,
        onLaterPages=_footer,
    )

    return output_path