"""Lectura de fuentes (txt, docx, pdf), importación y exportación a .docx con formato APA 6."""
import base64
import html
import io
import re
import unicodedata
import zipfile
from xml.etree import ElementTree
from xml.sax.saxutils import escape

import ocr

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
TWIPS_CM = 1440 / 2.54
PAPELES = {"carta": (12240, 15840), "a4": (11906, 16838)}


def extraer(nombre, datos):
    ext = nombre.lower().rsplit(".", 1)[-1]
    if ext == "docx":
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            raiz = ElementTree.fromstring(z.read("word/document.xml"))
        texto = "\n".join(
            "".join(t.text or "" for t in p.iter(f"{{{W}}}t")) for p in raiz.iter(f"{{{W}}}p"))
    elif ext == "pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError("Para leer PDF instala pypdf:  pip install pypdf")
        paginas = [p.extract_text() or "" for p in PdfReader(io.BytesIO(datos)).pages]
        escaneadas = [n for n, t in enumerate(paginas) if len(t.strip()) < 40]
        for n, leido in ocr.reconocer(datos, escaneadas).items():
            if len(leido.strip()) > len(paginas[n].strip()):
                paginas[n] = leido
        texto = "\n".join(paginas).replace("-\n", "")
    elif ext in ("txt", "md"):
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252", "replace")
    else:
        raise ValueError("Formato no admitido. Usa .pdf, .docx o .txt")
    if not texto.strip():
        raise ValueError("No se pudo extraer texto. Si es un escaneo, se necesita el OCR de Windows en español.")
    return unicodedata.normalize("NFC", texto)


# ---------- Abrir un documento en el editor ----------
def _w(etiqueta):
    return f"{{{W}}}{etiqueta}"


def _activo(rpr, etiqueta):
    e = rpr.find(_w(etiqueta)) if rpr is not None else None
    return e is not None and e.get(_w("val")) not in ("0", "false", "none")


def _parrafo_html(p):
    cuerpo = ""
    for run in p.iter(_w("r")):
        texto = "".join(
            (t.text or "") if t.tag == _w("t") else "\t" if t.tag == _w("tab") else "" for t in run)
        texto = html.escape(texto)
        if not texto:
            continue
        rpr = run.find(_w("rPr"))
        for marca, etiqueta in (("b", "b"), ("i", "i"), ("u", "u"), ("strike", "s")):
            if _activo(rpr, marca):
                texto = f"<{etiqueta}>{texto}</{etiqueta}>"
        cuerpo += texto
    ppr = p.find(_w("pPr"))
    estilo = jc = ""
    lista = False
    if ppr is not None:
        if ppr.find(_w("pStyle")) is not None:
            estilo = ppr.find(_w("pStyle")).get(_w("val"), "")
        if ppr.find(_w("jc")) is not None:
            jc = ppr.find(_w("jc")).get(_w("val"), "")
        lista = ppr.find(_w("numPr")) is not None
    nivel = re.match(r"(?:heading|ttulo|titulo|título)\s?([1-5])$", estilo, re.I)
    etiqueta = f"h{nivel[1]}" if nivel else "li" if lista else \
        "blockquote" if estilo in ("Quote", "Cita") else "p"
    alinear = {"center": "center", "right": "right", "end": "right", "both": "justify"}.get(jc)
    atributo = f' style="text-align: {alinear}"' if alinear and not nivel else ""
    return etiqueta, f"<{etiqueta}{atributo}>{cuerpo or '<br>'}</{etiqueta}>"


def importar(nombre, datos):
    """Devuelve el HTML editable de un .docx o .txt (no conserva imágenes)."""
    if not nombre.lower().endswith(".docx"):
        return "".join(f"<p>{html.escape(l) or '<br>'}</p>" for l in extraer(nombre, datos).splitlines())
    with zipfile.ZipFile(io.BytesIO(datos)) as z:
        cuerpo = ElementTree.fromstring(z.read("word/document.xml")).find(_w("body"))
    partes, en_lista = [], False
    for nodo in cuerpo:
        if nodo.tag == _w("p"):
            etiqueta, trozo = _parrafo_html(nodo)
            if (etiqueta == "li") != en_lista:
                partes.append("<ul>" if not en_lista else "</ul>")
                en_lista = not en_lista
            partes.append(trozo)
        elif nodo.tag == _w("tbl"):
            if en_lista:
                partes.append("</ul>")
                en_lista = False
            filas = "".join(
                "<tr>" + "".join(
                    "<td>" + "".join(_parrafo_html(p)[1] for p in celda.findall(_w("p"))) + "</td>"
                    for celda in fila.findall(_w("tc"))) + "</tr>"
                for fila in nodo.findall(_w("tr")))
            partes.append(f"<table><tbody>{filas}</tbody></table>")
    if en_lista:
        partes.append("</ul>")
    return "".join(partes)


# ---------- Exportar ----------
# Estilos APA 6: (id, nombre, centrado, negrita, cursiva, sangría izq., primera línea)
ESTILOS = {
    "p": ("Normal", "Normal", False, False, False, 0, 720),
    "h1": ("Heading1", "heading 1", True, True, False, 0, 0),
    "h2": ("Heading2", "heading 2", False, True, False, 0, 0),
    "h3": ("Heading3", "heading 3", False, True, False, 0, 720),
    "h4": ("Heading4", "heading 4", False, True, True, 0, 720),
    "h5": ("Heading5", "heading 5", False, False, True, 0, 720),
    "cita": ("Quote", "Quote", False, False, False, 720, 0),
    "centro": ("Centrado", "Centrado", True, False, False, 0, 0),
    "ref": ("Referencia", "Referencia", False, False, False, 720, -720),
    "ul": ("Vineta", "Vineta", False, False, False, 0, 0),
    "ol": ("Numerada", "Numerada", False, False, False, 0, 0),
}
ALINEAR = {"left": "left", "start": "left", "center": "center", "right": "right", "justify": "both"}


def _estilos_xml(fuente, tamano):
    medio = int(float(tamano) * 2)
    f = _limpio(fuente)
    partes = [
        f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}"/>'
        f'<w:sz w:val="{medio}"/><w:szCs w:val="{medio}"/><w:lang w:val="es-ES"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="480" w:lineRule="auto"/>'
        "</w:pPr></w:pPrDefault></w:docDefaults>"]
    for clave, (sid, nombre, centro, b, i, izq, primera) in ESTILOS.items():
        sangria = f'w:left="{izq}" ' + (f'w:hanging="{-primera}"' if primera < 0 else f'w:firstLine="{primera}"')
        num = {"ul": 1, "ol": 2}.get(clave)
        ppr = ""
        if clave.startswith("h"):
            ppr += "<w:keepNext/>"
        if num:
            ppr += f'<w:numPr><w:numId w:val="{num}"/></w:numPr>'
        else:
            ppr += f"<w:ind {sangria}/>"
        if centro:
            ppr += '<w:jc w:val="center"/>'
        if clave.startswith("h"):
            ppr += f'<w:outlineLvl w:val="{int(clave[1]) - 1}"/>'
        partes.append(
            f'<w:style w:type="paragraph" w:styleId="{sid}"' + (' w:default="1"' if clave == "p" else "") + ">"
            f'<w:name w:val="{nombre}"/>' + ("" if clave == "p" else '<w:basedOn w:val="Normal"/>') +
            f"<w:qFormat/><w:pPr>{ppr}</w:pPr><w:rPr>{'<w:b/>' if b else ''}{'<w:i/>' if i else ''}</w:rPr></w:style>")
    partes.append("</w:styles>")
    return "".join(partes)


def _numeracion_xml():
    def lista(n, formato, texto):
        return (f'<w:abstractNum w:abstractNumId="{n}"><w:lvl w:ilvl="0"><w:start w:val="1"/>'
                f'<w:numFmt w:val="{formato}"/><w:lvlText w:val="{texto}"/>'
                '<w:pPr><w:ind w:left="1440" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>')
    return (f'<w:numbering xmlns:w="{W}">' + lista(1, "bullet", "•") + lista(2, "decimal", "%1.") +
            '<w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num>'
            '<w:num w:numId="2"><w:abstractNumId w:val="2"/></w:num></w:numbering>')


def _limpio(texto):
    return escape("".join(c for c in str(texto) if c >= " " or c == "\t"), {'"': "&quot;"})


def _color(valor):
    return valor if isinstance(valor, str) and re.fullmatch("[0-9a-fA-F]{6}", valor) else None


def _run(r):
    rpr = ""
    if r.get("fuente"):
        f = _limpio(r["fuente"])
        rpr += f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}"/>'
    rpr += ("<w:b/>" if r.get("b") else "") + ("<w:i/>" if r.get("i") else "") + \
           ("<w:strike/>" if r.get("s") else "")
    if _color(r.get("color")):
        rpr += f'<w:color w:val="{r["color"]}"/>'
    if r.get("tam"):
        rpr += f'<w:sz w:val="{int(float(r["tam"]) * 2)}"/>'
    if r.get("u"):
        rpr += '<w:u w:val="single"/>'
    if _color(r.get("fondo")):
        rpr += f'<w:shd w:val="clear" w:color="auto" w:fill="{r["fondo"]}"/>'
    if r.get("sub") or r.get("sup"):
        rpr += f'<w:vertAlign w:val="{"subscript" if r.get("sub") else "superscript"}"/>'
    return f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{_limpio(r["t"])}</w:t></w:r>'


def _ppr(bloque, extra=""):
    sid = ESTILOS.get(bloque["estilo"], ESTILOS["p"])[0]
    x = f'<w:pStyle w:val="{sid}"/>' + ("<w:pageBreakBefore/>" if bloque.get("salto") else "")
    if bloque.get("interlineado"):
        x += f'<w:spacing w:line="{int(240 * float(bloque["interlineado"]))}" w:lineRule="auto"/>'
    sangria = ""
    if bloque.get("sangria"):
        sangria += f' w:left="{int(float(bloque["sangria"]) * TWIPS_CM)}"'
    if bloque.get("tabla"):
        sangria += ' w:firstLine="0"'
    if sangria:
        x += f"<w:ind{sangria}/>"
    if bloque.get("alineacion") in ALINEAR:
        x += f'<w:jc w:val="{ALINEAR[bloque["alineacion"]]}"/>'
    return f"<w:pPr>{x}{extra}</w:pPr>"


def _parrafo(bloque):
    return f'<w:p>{_ppr(bloque)}{"".join(_run(r) for r in bloque.get("runs", []))}</w:p>'


def _imagen(bloque, n, ancho_max):
    """Devuelve (xml del párrafo, extensión, bytes) o None si la imagen no es válida."""
    imagen = bloque["imagen"]
    m = re.match(r"data:image/(png|jpeg);base64,(.+)", imagen.get("datos", ""), re.S)
    if not m:
        return None
    ancho = max(1.0, float(imagen.get("ancho") or 300))
    alto = max(1.0, float(imagen.get("alto") or 200))
    cx = min(int(ancho * 9525), ancho_max * 635)
    cy = int(cx * alto / ancho)
    xml = (
        f'<w:p>{_ppr({**bloque, "estilo": "centro"})}<w:r><w:drawing>'
        '<wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
        f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="{n}" name="Imagen {n}"/>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{n}" name="imagen{n}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="img{n}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic>'
        "</a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>")
    return xml, m[1], base64.b64decode(m[2])


def _indice(bloque):
    """Campo TOC con las entradas ya escritas; en Word, F9 añade los números de página."""
    def campo(tipo):
        return f'<w:r><w:fldChar w:fldCharType="{tipo}"/></w:r>'
    titulo = _parrafo({"estilo": "centro", "salto": bloque.get("salto"), "runs": [{"t": "Índice", "b": True}]})
    entradas = bloque.get("entradas") or [{"nivel": 1, "texto": "Actualiza este índice con F9"}]
    partes = []
    for i, e in enumerate(entradas):
        antes = (campo("begin") + '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-3" \\h </w:instrText></w:r>'
                 + campo("separate")) if i == 0 else ""
        despues = campo("end") if i == len(entradas) - 1 else ""
        sangria = (int(e["nivel"]) - 1) * 720
        partes.append(f'<w:p><w:pPr><w:ind w:left="{sangria}" w:firstLine="0"/></w:pPr>'
                      f'{antes}{_run({"t": e["texto"]})}{despues}</w:p>')
    return titulo + "".join(partes)


def _tabla(celdas, columnas):
    filas = {}
    for b in celdas:
        filas.setdefault(b["fila"], {}).setdefault(b["col"], []).append(b)
    borde = "".join(f'<w:{lado} w:val="single" w:sz="4" w:color="000000"/>' for lado in ("top", "bottom", "insideH"))
    xml = (f'<w:tbl><w:tblPr><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>{borde}</w:tblBorders></w:tblPr>'
           "<w:tblGrid>" + "<w:gridCol/>" * columnas + "</w:tblGrid>")
    for f in sorted(filas):
        xml += "<w:tr>" + "".join(
            "<w:tc>" + ("".join(_parrafo(b) for b in filas[f].get(c, [])) or "<w:p/>") + "</w:tc>"
            for c in range(columnas)) + "</w:tr>"
    return xml + "</w:tbl>"


def exportar(bloques, referencias, config=None):
    """referencias: lista de párrafos, cada uno una lista de runs."""
    config = config or {}
    ancho, alto = PAPELES.get(config.get("papel"), PAPELES["carta"])
    margen = int(float(config.get("margen") or 2.54) * TWIPS_CM)
    cuerpo, imagenes, i = [], [], 0
    while i < len(bloques):
        b = bloques[i]
        if b.get("tabla"):
            j = i
            while j < len(bloques) and bloques[j].get("tabla") == b["tabla"]:
                j += 1
            celdas = bloques[i:j]
            cuerpo.append(_tabla(celdas, max(c["col"] for c in celdas) + 1))
            i = j
            continue
        if b["estilo"] == "imagen":
            resultado = _imagen(b, len(imagenes) + 1, ancho - 2 * margen)
            if resultado:
                cuerpo.append(resultado[0])
                imagenes.append(resultado[1:])
        elif b["estilo"] == "indice":
            cuerpo.append(_indice(b))
        else:
            cuerpo.append(_parrafo(b))
        i += 1
    if referencias:
        cuerpo.append(_parrafo({"estilo": "h1", "salto": True, "runs": [{"t": "Referencias"}]}))
        cuerpo += [_parrafo({"estilo": "ref", "runs": r}) for r in referencias]
    documento = (
        f'<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>{"".join(cuerpo)}<w:sectPr>'
        f'<w:headerReference w:type="default" r:id="rId3"/><w:pgSz w:w="{ancho}" w:h="{alto}"/>'
        f'<w:pgMar w:top="{margen}" w:right="{margen}" w:bottom="{margen}" w:left="{margen}" '
        'w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>')
    encabezado = (f'<w:hdr xmlns:w="{W}"><w:p><w:pPr><w:ind w:firstLine="0"/><w:jc w:val="right"/></w:pPr>'
                  '<w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:hdr>')
    base = "application/vnd.openxmlformats-officedocument.wordprocessingml."
    tipos = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Default Extension="png" ContentType="image/png"/>'
             '<Default Extension="jpeg" ContentType="image/jpeg"/>' +
             "".join(f'<Override PartName="/word/{p}.xml" ContentType="{base}{t}+xml"/>' for p, t in
                     [("document", "document.main"), ("styles", "styles"),
                      ("numbering", "numbering"), ("header1", "header")]) + "</Types>")

    def rels(filas):
        return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
                "".join(f'<Relationship Id="{i}" Type="{R}/{t}" Target="{d}"/>' for i, t, d in filas) +
                "</Relationships>")

    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipos)
        z.writestr("_rels/.rels", rels([("rId1", "officeDocument", "word/document.xml")]))
        z.writestr("word/_rels/document.xml.rels", rels(
            [("rId1", "styles", "styles.xml"), ("rId2", "numbering", "numbering.xml"),
             ("rId3", "header", "header1.xml")] +
            [(f"img{n}", "image", f"media/imagen{n}.{ext}") for n, (ext, _) in enumerate(imagenes, 1)]))
        for n, (ext, datos) in enumerate(imagenes, 1):
            z.writestr(f"word/media/imagen{n}.{ext}", datos)
        z.writestr("word/document.xml", documento)
        z.writestr("word/styles.xml", _estilos_xml(config.get("fuente") or "Times New Roman",
                                                   config.get("tamano") or 12))
        z.writestr("word/numbering.xml", _numeracion_xml())
        z.writestr("word/header1.xml", encabezado)
    return salida.getvalue()
