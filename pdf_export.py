


import calendar as _cal
import hashlib
from datetime import date
from io import BytesIO

import streamlit as st

COLUMNA_SUPER = "super"

AZUL = "#60a5fa"
AZUL_OSCURO = "#3b82f6"

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}

ENCABEZADOS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
DIAS_SEMANA = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves",
               4: "Viernes", 5: "Sábado", 6: "Domingo"}

FORMATOS = {
    "lista": "Tabla",
    "grilla": "Calendario",
}

MAX_CARACTERES_NOTA = 400



def _conexion():
    return st.connection("mysql", type="sql")


def _limpio(valor):
    if valor is None:
        return ""
    texto = str(valor)
    if texto.lower() in ("nan", "none", "nat"):
        return ""
    return texto


def _es_super(valor):
    return _limpio(valor).strip().lower() not in ("", "0", "0.0", "false", "no")


def _clave_fecha(valor):
    if hasattr(valor, "strftime"):
        return valor.strftime("%Y-%m-%d")
    texto = str(valor)
    if " " in texto:
        texto = texto.split(" ")[0]
    return texto[:10]


def _hora_corta(valor):
    if valor is None:
        return ""
    if hasattr(valor, "strftime"):
        return valor.strftime("%H:%M")
    texto = str(valor)
    return texto[11:16] if len(texto) >= 16 else texto


def _fecha_hora(valor):
    if valor is None:
        return ""
    if hasattr(valor, "strftime"):
        return valor.strftime("%d/%m %H:%M")
    texto = str(valor)
    if len(texto) >= 16:
        return f"{texto[8:10]}/{texto[5:7]} {texto[11:16]}"
    return texto


def _xml(texto):
    texto = _limpio(texto)
    texto = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return texto.replace("\r\n", "\n").replace("\n", "<br/>")


def _html(texto):
    texto = _limpio(texto)
    texto = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return texto.replace("\r\n", "\n").replace("\n", "<br>")


def _acortar(texto, limite=MAX_CARACTERES_NOTA):
    texto = _limpio(texto)
    return texto if len(texto) <= limite else texto[:limite].rstrip() + "…"


def _primer_dia_siguiente(anio, mes):
    return date(anio + 1, 1, 1) if mes == 12 else date(anio, mes + 1, 1)


def _meses_en_rango(anio_ini, mes_ini, anio_fin, mes_fin):
    meses, a, m = [], anio_ini, mes_ini
    while (a, m) <= (anio_fin, mes_fin):
        meses.append((a, m))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return meses


def _soporta_esquinas():
    try:
        from reportlab import Version
        return tuple(int(p) for p in str(Version).split(".")[:2]) >= (3, 6)
    except Exception:
        return False



def _rgb(hex_color):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i + 2], 16) for i in (0, 2, 4))


def _mezclar(rgb_frente, alpha, rgb_fondo):
    from reportlab.lib import colors
    return colors.Color(*[
        (alpha * f + (1 - alpha) * b) / 255.0
        for f, b in zip(rgb_frente, rgb_fondo)
    ])


def _hex(hex_color):
    from reportlab.lib import colors
    return colors.HexColor(hex_color)


def _rgb_usuario(real_name):
    base = (real_name or "").strip().lower() or "usuario"
    digest = hashlib.md5(base.encode("utf-8")).hexdigest()
    return (
        80 + int(digest[0:2], 16) // 2,
        80 + int(digest[2:4], 16) // 2,
        80 + int(digest[4:6], 16) // 2,
    )


def _css_usuario(real_name):
    r, g, b = _rgb_usuario(real_name)
    return {"hex": f"#{r:02x}{g:02x}{b:02x}", "bg": f"rgba({r}, {g}, {b}, 0.22)"}


def _tema(oscuro=True):
    if oscuro:
        return {
            "oscuro": True,
            "pagina": "#0e1117",
            "caja": "#111827",
            "borde": "#374151",
            "pill_bg": "#1f2937",
            "titulo": "#f9fafb",
            "encabezado": "#d1d5db",
            "numero": "#f9fafb",
            "texto": "#f3f4f6",
            "meta": "#9ca3af",
            "feriado_texto": "#fecaca",
            "cebra": "#0f1623",
            "base_evento": _rgb("111827"),
        }
    return {
        "oscuro": False,
        "pagina": "#ffffff",
        "caja": "#ffffff",
        "borde": "#d1d5db",
        "pill_bg": "#f3f4f6",
        "titulo": "#111827",
        "encabezado": "#374151",
        "numero": "#111827",
        "texto": "#1f2937",
        "meta": "#6b7280",
        "feriado_texto": "#991b1b",
        "cebra": "#f9fafb",
        "base_evento": _rgb("ffffff"),
    }


def _colores_usuario(real_name, tema):
    from reportlab.lib import colors
    r, g, b = _rgb_usuario(real_name)
    return {
        "borde": colors.Color(r / 255.0, g / 255.0, b / 255.0),
        "fondo": _mezclar((r, g, b), 0.22, tema["base_evento"]),
    }


def _fondo_feriado(tema):
    return _mezclar(_rgb("dc2626"), 0.18, _rgb(tema["pagina"]))


def _borde_feriado(tema):
    return _mezclar(_rgb("f87171"), 0.55, _rgb(tema["pagina"]))



def obtener_usuarios_exportables():
    conn = _conexion()
    try:
        df = conn.query(
            f"""
            SELECT id, username, real_name, `{COLUMNA_SUPER}` AS es_super
            FROM users
            WHERE deleted_at IS NULL
            ORDER BY real_name ASC, username ASC
            """,
            ttl=0,
        )
        tiene_columna = True
    except Exception:
        df = conn.query(
            """
            SELECT id, username, real_name
            FROM users
            WHERE deleted_at IS NULL
            ORDER BY real_name ASC, username ASC
            """,
            ttl=0,
        )
        tiene_columna = False

    usuarios = []
    if df is None or df.empty:
        return usuarios, tiene_columna

    for _, row in df.iterrows():
        if tiene_columna and _es_super(row["es_super"]):
            continue
        nombre = _limpio(row["real_name"]).strip() or _limpio(row["username"]).strip()
        usuarios.append({"id": int(row["id"]), "real_name": nombre})
    return usuarios, tiene_columna


def obtener_entradas_rango(fecha_inicio, fecha_fin, user_ids):
    if not user_ids:
        return {}

    params = {"fecha_inicio": fecha_inicio, "fecha_fin": fecha_fin}
    marcadores = []
    for i, uid in enumerate(user_ids):
        clave = f"uid_{i}"
        marcadores.append(f":{clave}")
        params[clave] = int(uid)

    conn = _conexion()
    df = conn.query(
        f"""
        SELECT ce.id, ce.entry_date, ce.content, ce.updated_at, u.username, u.real_name
        FROM calendar_entries ce
        INNER JOIN users u ON u.id = ce.user_id
        WHERE ce.entry_date >= :fecha_inicio
          AND ce.entry_date <  :fecha_fin
          AND ce.user_id IN ({", ".join(marcadores)})
          AND u.deleted_at IS NULL
        ORDER BY ce.entry_date ASC, ce.created_at ASC, ce.id ASC
        """,
        params=params,
        ttl=0,
    )

    entradas = {}
    if df is None or df.empty:
        return entradas

    for _, row in df.iterrows():
        nombre = _limpio(row["real_name"]).strip() or _limpio(row["username"]).strip()
        entradas.setdefault(_clave_fecha(row["entry_date"]), []).append({
            "id": int(row["id"]),
            "real_name": nombre,
            "content": _limpio(row["content"]),
            "hora": _hora_corta(row["updated_at"]),
            "actualizado": _fecha_hora(row["updated_at"]),
        })
    return entradas


def obtener_feriados_rango(fecha_inicio, fecha_fin):
    conn = _conexion()
    df = conn.query(
        """
        SELECT holiday_date
        FROM holidays
        WHERE holiday_date >= :fecha_inicio AND holiday_date < :fecha_fin
        """,
        params={"fecha_inicio": fecha_inicio, "fecha_fin": fecha_fin},
        ttl=0,
    )
    if df is None or df.empty:
        return set()
    return {_clave_fecha(row["holiday_date"]) for _, row in df.iterrows()}


def cargar_datos(anio_ini, mes_ini, anio_fin, mes_fin, user_ids, incluir_feriados):
    fecha_inicio = date(anio_ini, mes_ini, 1)
    fecha_fin = _primer_dia_siguiente(anio_fin, mes_fin)
    return {
        "entradas": obtener_entradas_rango(fecha_inicio, fecha_fin, user_ids),
        "feriados": obtener_feriados_rango(fecha_inicio, fecha_fin) if incluir_feriados else set(),
    }


def _filtrar(entradas, excluidas):
    filtradas = {}
    for clave, lista in entradas.items():
        visibles = [e for e in lista if e["id"] not in excluidas]
        if visibles:
            filtradas[clave] = visibles
    return filtradas



def _estilos_pdf(tema):
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet

    normal = getSampleStyleSheet()["Normal"]
    return {
        "titulo": ParagraphStyle("titulo", parent=normal, fontName="Helvetica-Bold",
                                 fontSize=15, leading=18, alignment=1, spaceAfter=8,
                                 textColor=_hex(tema["titulo"])),
        "head": ParagraphStyle("head", parent=normal, fontName="Helvetica-Bold",
                               fontSize=8, leading=10, alignment=1,
                               textColor=_hex(tema["encabezado"])),
        "num": ParagraphStyle("num", parent=normal, fontName="Helvetica",
                              fontSize=8, leading=10, alignment=1,
                              textColor=_hex(tema["numero"])),
        "autor": ParagraphStyle("autor", parent=normal, fontName="Helvetica-Bold",
                                fontSize=6.6, leading=8, textColor=_hex(tema["texto"])),
        "meta": ParagraphStyle("meta", parent=normal, fontName="Helvetica",
                               fontSize=5.8, leading=7.5, textColor=_hex(tema["meta"])),
        "cuerpo": ParagraphStyle("cuerpo", parent=normal, fontName="Helvetica",
                                 fontSize=6.4, leading=8, textColor=_hex(tema["texto"])),
        "fer": ParagraphStyle("fer", parent=normal, fontName="Helvetica-Bold",
                              fontSize=6.4, leading=8, alignment=1,
                              textColor=_hex(tema["feriado_texto"])),
        "celda": ParagraphStyle("celda", parent=normal, fontName="Helvetica",
                                fontSize=8, leading=10, textColor=_hex(tema["texto"])),
        "celda_bold": ParagraphStyle("celdaBold", parent=normal, fontName="Helvetica-Bold",
                                     fontSize=8, leading=10, textColor=_hex(tema["texto"])),
        "celda_head": ParagraphStyle("celdaHead", parent=normal, fontName="Helvetica-Bold",
                                     fontSize=8, leading=10,
                                     textColor=_hex(tema["encabezado"])),
    }


def _fondo_pagina(tema):
    def pintar(canvas, documento):
        canvas.saveState()
        canvas.setFillColor(_hex(tema["pagina"]))
        canvas.rect(0, 0, documento.pagesize[0], documento.pagesize[1], stroke=0, fill=1)
        canvas.restoreState()
    return pintar



def _pdf_grilla(meses, entradas, feriados, tema):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        LongTable,
        PageBreak,
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    est = _estilos_pdf(tema)
    redondear = _soporta_esquinas()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=9 * mm,
        rightMargin=9 * mm,
        topMargin=9 * mm,
        bottomMargin=9 * mm,
        title="Calendario",
        author="UF por Ascensor",
    )

    ancho_col = doc.width / 7.0
    ancho_interno = ancho_col - 10

    ALTO_CABECERA = 16
    ALTO_DIA = 14

    def tarjeta(entrada):
        col = _colores_usuario(entrada["real_name"], tema)

        interior = [
            Paragraph(_xml(entrada["real_name"]), est["autor"]),
            Paragraph(_xml(entrada["hora"]), est["meta"]),
            Spacer(1, 1.5),
            Paragraph(
                _xml(_acortar(entrada["content"])),
                est["cuerpo"],
            ),
        ]

        estilo = [
            ("BACKGROUND", (0, 0), (-1, -1), col["fondo"]),
            ("LINEBEFORE", (0, 0), (0, -1), 2.5, col["borde"]),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]

        if redondear:
            estilo.append(("ROUNDEDCORNERS", [4, 4, 4, 4]))

        tabla_tarjeta = Table(
            [[interior]],
            colWidths=[ancho_interno],
        )
        tabla_tarjeta.setStyle(TableStyle(estilo))
        return tabla_tarjeta

    story = []

    for indice, (anio, mes) in enumerate(meses):
        if indice > 0:
            story.append(PageBreak())

        story.append(
            Paragraph(
                f"{MESES[mes]} {anio}",
                est["titulo"],
            )
        )

        semanas = _cal.monthcalendar(anio, mes)

        filas = [
            [Paragraph(nombre, est["head"]) for nombre in ENCABEZADOS]
        ]

        alturas = [ALTO_CABECERA]
        estilos = []

        for semana in semanas:
            fila_dias = []
            fila_texto = []

            indice_fila_dia = len(filas)
            indice_fila_texto = indice_fila_dia + 1



            estilos.append(
                (
                    "NOSPLIT",
                    (0, indice_fila_dia),
                    (-1, indice_fila_texto),
                )
            )

            for columna, dia in enumerate(semana):
                if dia == 0:
                    fila_dias.append("")
                    fila_texto.append("")

                    for fila in (indice_fila_dia, indice_fila_texto):
                        estilos.append(
                            (
                                "BACKGROUND",
                                (columna, fila),
                                (columna, fila),
                                _hex(tema["pagina"]),
                            )
                        )

                        for linea in (
                            "LINEABOVE",
                            "LINEBELOW",
                            "LINEBEFORE",
                            "LINEAFTER",
                        ):
                            estilos.append(
                                (
                                    linea,
                                    (columna, fila),
                                    (columna, fila),
                                    0.6,
                                    _hex(tema["pagina"]),
                                )
                            )

                    continue

                clave = f"{anio:04d}-{mes:02d}-{dia:02d}"
                es_feriado = clave in feriados
                entradas_dia = [] if es_feriado else entradas.get(clave, [])

                fila_dias.append(
                    Paragraph(
                        f"{dia:02d}",
                        est["num"],
                    )
                )

                contenido_celda = []

                if es_feriado:
                    contenido_celda.append(
                        Paragraph("FERIADO", est["fer"])
                    )

                for posicion, entrada in enumerate(entradas_dia):
                    if posicion > 0:
                        contenido_celda.append(Spacer(1, 3))

                    contenido_celda.append(
                        tarjeta(entrada)
                    )



                fila_texto.append(
                    contenido_celda if contenido_celda else ""
                )

                if es_feriado:
                    estilos.append(
                        (
                            "BACKGROUND",
                            (columna, indice_fila_dia),
                            (columna, indice_fila_texto),
                            _fondo_feriado(tema),
                        )
                    )
                else:
                    estilos.append(
                        (
                            "BACKGROUND",
                            (columna, indice_fila_dia),
                            (columna, indice_fila_dia),
                            _hex(tema["pill_bg"]),
                        )
                    )
                    estilos.append(
                        (
                            "BACKGROUND",
                            (columna, indice_fila_texto),
                            (columna, indice_fila_texto),
                            _hex(tema["caja"]),
                        )
                    )

            filas.append(fila_dias)
            filas.append(fila_texto)


            alturas.append(ALTO_DIA)

            alturas.append(None)

        tabla = LongTable(
            filas,
            colWidths=[ancho_col] * 7,
            rowHeights=alturas,
            repeatRows=1,
            splitByRow=1,
        )

        tabla.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 1), (-1, -1), 0.6, _hex(tema["borde"])),
                    ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
                    ("VALIGN", (0, 1), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]
                + estilos
            )
        )

        story.append(tabla)

    doc.build(
        story,
        onFirstPage=_fondo_pagina(tema),
        onLaterPages=_fondo_pagina(tema),
    )

    buffer.seek(0)
    return buffer.getvalue()



def _pdf_lista(meses, entradas, feriados, tema=None):
    """Tabla clásica: fondo blanco, cabecera oscura y filas alternadas."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        PageBreak, Paragraph, SimpleDocTemplate, Table, TableStyle,
    )

    normal = getSampleStyleSheet()["Normal"]
    est_celda = ParagraphStyle("celda", parent=normal, fontName="Helvetica",
                               fontSize=8.5, leading=11)
    est_head = ParagraphStyle("head", parent=est_celda, fontName="Helvetica-Bold",
                              textColor=colors.white)
    est_bold = ParagraphStyle("bold", parent=est_celda, fontName="Helvetica-Bold")
    est_titulo = ParagraphStyle("titulo", parent=normal, fontName="Helvetica-Bold",
                                fontSize=16, leading=19, spaceAfter=10)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=16 * mm, bottomMargin=16 * mm,
        title="Calendario", author="UF por Ascensor",
    )
    anchos = [22 * mm, 22 * mm, 35 * mm, 69 * mm, 26 * mm]
    encabezado = [Paragraph(t, est_head)
                  for t in ("Fecha", "Día", "Usuario", "Texto", "Actualizado")]

    story = []
    for indice, (anio, mes) in enumerate(meses):
        if indice > 0:
            story.append(PageBreak())

        story.append(Paragraph(f"{MESES[mes]} {anio}", est_titulo))

        filas = [encabezado]
        estilos = []
        dias_mes = _cal.monthrange(anio, mes)[1]

        for dia in range(1, dias_mes + 1):
            clave = f"{anio:04d}-{mes:02d}-{dia:02d}"
            nombre_dia = DIAS_SEMANA[date(anio, mes, dia).weekday()]
            es_feriado = clave in feriados
            del_dia = [] if es_feriado else entradas.get(clave, [])

            if not del_dia and not es_feriado:
                continue

            if es_feriado:
                filas.append([
                    Paragraph(f"{dia:02d}/{mes:02d}/{anio}", est_celda),
                    Paragraph(nombre_dia, est_celda),
                    Paragraph("—", est_celda),
                    Paragraph("FERIADO", est_bold),
                    Paragraph("", est_celda),
                ])
                f = len(filas) - 1
                estilos.append(("BACKGROUND", (0, f), (-1, f), colors.HexColor("#fee2e2")))
                continue

            for entrada in del_dia:
                filas.append([
                    Paragraph(f"{dia:02d}/{mes:02d}/{anio}", est_celda),
                    Paragraph(nombre_dia, est_celda),
                    Paragraph(_xml(entrada["real_name"]), est_celda),
                    Paragraph(_xml(_acortar(entrada["content"])), est_celda),
                    Paragraph(_xml(entrada.get("actualizado", entrada.get("hora", ""))), est_celda),
                ])

        if len(filas) == 1:
            story.append(Paragraph("Sin registros para este mes.", est_celda))
            continue

        tabla = Table(filas, colWidths=anchos, repeatRows=1)
        tabla.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111827")),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9ca3af")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [colors.white, colors.HexColor("#f3f4f6")]),
        ] + estilos))
        story.append(tabla)

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def generar_pdf(anio_ini, mes_ini, anio_fin, mes_fin, entradas, feriados,
                formato="grilla", oscuro=True):
    meses = _meses_en_rango(anio_ini, mes_ini, anio_fin, mes_fin)
    tema = _tema(oscuro)
    if formato == "lista":
        return _pdf_lista(meses, entradas, feriados, tema)
    return _pdf_grilla(meses, entradas, feriados, tema)



def _estilos_dialogo():
    st.markdown(
        f"""
        <style>
        :root, .stApp {{
            --primary-color: {AZUL} !important;
        }}
        [data-baseweb="tag"] {{
            background-color: {AZUL_OSCURO} !important;
            border-color: {AZUL_OSCURO} !important;
        }}
        [data-baseweb="tag"] span, [data-baseweb="tag"] svg, [data-baseweb="tag"] div {{
            color: #ffffff !important;
            fill: #ffffff !important;
        }}
        button[kind="primary"],
        button[data-testid="baseButton-primary"],
        button[data-testid="stBaseButton-primary"] {{
            background-color: {AZUL} !important;
            border-color: {AZUL} !important;
            color: #0b1220 !important;
        }}
        button[kind="primary"]:hover,
        button[data-testid="baseButton-primary"]:hover,
        button[data-testid="stBaseButton-primary"]:hover {{
            background-color: {AZUL_OSCURO} !important;
            border-color: {AZUL_OSCURO} !important;
            color: #ffffff !important;
        }}
        .pdf-fecha {{
            color: #9ca3af;
            font-size: 0.82rem;
            font-weight: 700;
            margin: 10px 0 2px 0;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }}
        .pdf-card {{
            border-radius: 10px;
            padding: 7px 10px;
            color: #f3f4f6;
            font-size: 0.82rem;
            line-height: 1.15rem;
        }}
        .pdf-card.off {{
            opacity: 0.28;
            filter: grayscale(0.4);
        }}
        .pdf-card .autor {{ font-weight: 700; }}
        .pdf-card .hora {{ font-size: 0.72rem; opacity: 0.8; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _alternar(entry_id):
    excluidas = st.session_state.pdf_excluidas
    if entry_id in excluidas:
        excluidas.discard(entry_id)
    else:
        excluidas.add(entry_id)


def _quitar_todas(ids):
    st.session_state.pdf_excluidas = set(ids)


def _restaurar_todas():
    st.session_state.pdf_excluidas = set()


def _lista_seleccion(datos):
    entradas = datos["entradas"]
    claves = sorted(entradas.keys())
    ids = [e["id"] for c in claves for e in entradas[c]]

    if not ids:
        st.info("No hay notas en el rango y usuarios seleccionados.")
        return ids

    excluidas = st.session_state.pdf_excluidas
    incluidas = len(ids) - len([i for i in ids if i in excluidas])
    st.caption(f"{incluidas} de {len(ids)} notas se incluirán en el PDF.")

    col_a, col_b = st.columns(2)
    with col_a:
        st.button("Quitar todas", use_container_width=True,
                  on_click=_quitar_todas, args=(ids,), key="pdf_quitar_todas")
    with col_b:
        st.button("Restaurar todas", use_container_width=True,
                  on_click=_restaurar_todas, key="pdf_restaurar_todas")

    contenedor = st.container(height=430)
    with contenedor:
        for clave in claves:
            anio, mes, dia = (int(p) for p in clave.split("-"))
            etiqueta = f"{dia:02d}/{mes:02d}/{anio} · {DIAS_SEMANA[date(anio, mes, dia).weekday()]}"
            st.markdown(f"<div class='pdf-fecha'>{etiqueta}</div>", unsafe_allow_html=True)

            for entrada in entradas[clave]:
                fuera = entrada["id"] in excluidas
                col = _css_usuario(entrada["real_name"])
                c_btn, c_card = st.columns([1, 6])
                with c_btn:
                    st.button("↩" if fuera else "✕", key=f"pdf_tog_{entrada['id']}",
                              on_click=_alternar, args=(entrada["id"],),
                              use_container_width=True,
                              help="Volver a incluir" if fuera else "Quitar del PDF")
                with c_card:
                    st.markdown(
                        f"<div class='pdf-card{' off' if fuera else ''}' "
                        f"style='background:{col['bg']}; border-left:4px solid {col['hex']};'>"
                        f"<div class='autor'>{_html(entrada['real_name'])}</div>"
                        f"<div class='hora'>{_html(entrada['hora'])}</div>"
                        f"<div>{_html(entrada['content'])}</div>"
                        f"</div>",
                        unsafe_allow_html=True,
                    )
    return ids


def _cargar_entradas(anio_ini, mes_ini, anio_fin, mes_fin, ids_usuarios,
                     incluir_feriados, firma):
    cargados = cargar_datos(anio_ini, mes_ini, anio_fin, mes_fin,
                            ids_usuarios, incluir_feriados)
    cargados["firma"] = firma
    st.session_state.pdf_datos = cargados
    st.session_state.pdf_excluidas = set()


def _reiniciar_datos():
    st.session_state.pdf_datos = None


@st.dialog("Exportar calendario a PDF", width="large")
def dialogo_exportar_pdf():
    if not st.session_state.get("usuario_actual"):
        st.error("Debes iniciar sesión para exportar el calendario.")
        return

    _estilos_dialogo()

    st.session_state.setdefault("pdf_datos", None)
    st.session_state.setdefault("pdf_excluidas", set())

    INCLUIR_FERIADOS = True
    OSCURO = False

    hoy = date.today()
    anios = list(range(min(2025, hoy.year), max(2025, hoy.year) + 1))
    mes_ui = st.session_state.get("calendario_mes", hoy.month)
    anio_ui = st.session_state.get("calendario_anio", hoy.year)
    idx_anio = anios.index(anio_ui) if anio_ui in anios else len(anios) - 1

    col_cfg, col_sel = st.columns([1, 1], gap="large")

    with col_cfg:
        formato = st.radio("Formato", options=list(FORMATOS.keys()),
                           format_func=lambda x: FORMATOS[x], key="pdf_formato")

        c_desde, c_hasta = st.columns(2)
        with c_desde:
            mes_ini = st.selectbox("Mes", list(MESES.keys()), index=mes_ui - 1,
                                   format_func=lambda x: MESES[x], key="pdf_mes_ini")
            anio_ini = st.selectbox("Año", anios, index=idx_anio, key="pdf_anio_ini")
        with c_hasta:
            mes_fin = st.selectbox("Mes ", list(MESES.keys()), index=mes_ui - 1,
                                   format_func=lambda x: MESES[x], key="pdf_mes_fin")
            anio_fin = st.selectbox("Año ", anios, index=idx_anio, key="pdf_anio_fin")

        usuarios, tiene_columna = obtener_usuarios_exportables()
        if not tiene_columna:
            st.warning(
                f"No se encontró la columna `{COLUMNA_SUPER}` en `users`; "
                "se listan todos los usuarios activos."
            )
        if not usuarios:
            st.error("No hay usuarios disponibles para exportar.")
            return

        mapa = {u["real_name"]: u for u in usuarios}
        seleccion = st.multiselect("Usuarios a incluir", options=list(mapa.keys()),
                                   default=list(mapa.keys()), key="pdf_usuarios")

        rango_invalido = (anio_ini, mes_ini) > (anio_fin, mes_fin)
        if rango_invalido:
            st.error("El mes inicial no puede ser posterior al final.")
        elif not seleccion:
            st.info("Selecciona al menos un usuario.")

        ids_usuarios = tuple(sorted(mapa[n]["id"] for n in seleccion))
        firma = (anio_ini, mes_ini, anio_fin, mes_fin, ids_usuarios, INCLUIR_FERIADOS)

        datos = st.session_state.pdf_datos
        if datos is not None and datos["firma"] != firma:
            datos = None
            st.session_state.pdf_datos = None

        st.divider()

        if rango_invalido or not seleccion:
            return

        if datos is None:
            st.button("Generar  ", use_container_width=True, type="primary",
                      key="pdf_cargar", on_click=_cargar_entradas,
                      args=(anio_ini, mes_ini, anio_fin, mes_fin,
                            ids_usuarios, INCLUIR_FERIADOS, firma))
        else:
            try:
                pdf = generar_pdf(
                    anio_ini, mes_ini, anio_fin, mes_fin,
                    _filtrar(datos["entradas"], st.session_state.pdf_excluidas),
                    datos["feriados"], formato, OSCURO,
                )
                st.download_button(
                    "Descargar",
                    data=pdf,
                    file_name=(f"calendario_{anio_ini:04d}-{mes_ini:02d}"
                               f"_{anio_fin:04d}-{mes_fin:02d}.pdf"),
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                    key="pdf_descargar",
                )
            except ImportError:
                st.error("Falta la librería `reportlab`. Agrégala a requirements.txt.")
            except Exception as e:
                st.error(f"No se pudo generar el PDF: {e}")

            st.button("Cambiar filtros", use_container_width=True,
                      on_click=_reiniciar_datos, key="pdf_volver")

    with col_sel:
        if datos is None:
            st.info("Carga las entradas.")
        else:
            _lista_seleccion(datos)
