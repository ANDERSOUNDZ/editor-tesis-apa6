"""Lectura de fuentes (txt, docx, pdf) y exportación a .docx con formato APA 6."""
import io
import unicodedata
import zipfile
from xml.etree import ElementTree
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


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
        texto = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(datos)).pages)
        texto = texto.replace("-\n", "")
    elif ext in ("txt", "md"):
        try:
            texto = datos.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = datos.decode("cp1252", "replace")
    else:
        raise ValueError("Formato no admitido. Usa .pdf, .docx o .txt")
    if not texto.strip():
        raise ValueError("No se pudo extraer texto (¿es un PDF escaneado? Necesita OCR).")
    return unicodedata.normalize("NFC", texto)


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


def _estilos_xml():
    partes = [
        f'<w:styles xmlns:w="{W}"><w:docDefaults><w:rPrDefault><w:rPr>'
        '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman"/>'
        '<w:sz w:val="24"/><w:szCs w:val="24"/><w:lang w:val="es-ES"/></w:rPr></w:rPrDefault>'
        '<w:pPrDefault><w:pPr><w:spacing w:before="0" w:after="0" w:line="480" w:lineRule="auto"/>'
        "</w:pPr></w:pPrDefault></w:docDefaults>"]
    for clave, (sid, nombre, centro, b, i, izq, primera) in ESTILOS.items():
        sangria = f'w:left="{izq}" ' + (f'w:hanging="{-primera}"' if primera < 0 else f'w:firstLine="{primera}"')
        num = {"ul": 1, "ol": 2}.get(clave)
        ppr = ""
        if clave.startswith("h"):
            ppr += f'<w:keepNext/>'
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
    return escape("".join(c for c in texto if c >= " " or c == "\t"))


def _parrafo(bloque):
    sid = ESTILOS.get(bloque["estilo"], ESTILOS["p"])[0]
    salto = "<w:pageBreakBefore/>" if bloque.get("salto") else ""
    runs = ""
    for r in bloque["runs"]:
        rpr = ("<w:b/>" if r.get("b") else "") + ("<w:i/>" if r.get("i") else "") + \
              ('<w:u w:val="single"/>' if r.get("u") else "")
        runs += f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{_limpio(r["t"])}</w:t></w:r>'
    return f'<w:p><w:pPr><w:pStyle w:val="{sid}"/>{salto}</w:pPr>{runs}</w:p>'


def exportar(bloques, referencias):
    """referencias: lista de párrafos, cada uno una lista de runs."""
    cuerpo = "".join(_parrafo(b) for b in bloques)
    if referencias:
        cuerpo += _parrafo({"estilo": "h1", "salto": True, "runs": [{"t": "Referencias"}]})
        cuerpo += "".join(_parrafo({"estilo": "ref", "runs": r}) for r in referencias)
    documento = (
        f'<w:document xmlns:w="{W}" xmlns:r="{R}"><w:body>{cuerpo}<w:sectPr>'
        '<w:headerReference w:type="default" r:id="rId3"/><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
        "</w:sectPr></w:body></w:document>")
    encabezado = (f'<w:hdr xmlns:w="{W}"><w:p><w:pPr><w:ind w:firstLine="0"/><w:jc w:val="right"/></w:pPr>'
                  '<w:fldSimple w:instr="PAGE"><w:r><w:t>1</w:t></w:r></w:fldSimple></w:p></w:hdr>')
    base = "application/vnd.openxmlformats-officedocument.wordprocessingml."
    tipos = ('<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>' +
             "".join(f'<Override PartName="/word/{p}.xml" ContentType="{base}{t}+xml"/>' for p, t in
                     [("document", "document.main"), ("styles", "styles"),
                      ("numbering", "numbering"), ("header1", "header")]) + "</Types>")

    def rels(pares):
        return ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
                "".join(f'<Relationship Id="rId{i}" Type="{R}/{t}" Target="{d}"/>'
                        for i, (t, d) in enumerate(pares, 1)) + "</Relationships>")

    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipos)
        z.writestr("_rels/.rels", rels([("officeDocument", "word/document.xml")]))
        z.writestr("word/_rels/document.xml.rels", rels(
            [("styles", "styles.xml"), ("numbering", "numbering.xml"), ("header", "header1.xml")]))
        z.writestr("word/document.xml", documento)
        z.writestr("word/styles.xml", _estilos_xml())
        z.writestr("word/numbering.xml", _numeracion_xml())
        z.writestr("word/header1.xml", encabezado)
    return salida.getvalue()
