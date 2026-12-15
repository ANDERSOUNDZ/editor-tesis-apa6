"""Coincidencias literales por n-gramas y revisión básica de citas APA 6."""
import re
import unicodedata

PALABRA = re.compile(r"[^\W_]+(?:[̀-ͯ]+[^\W_]*)*")
COMILLAS = re.compile(r'“[^”]*”|«[^»]*»|"[^"]*"')
ANIO = r"(?:(?:19|20)\d{2}[a-z]?|s\.\s?f\.)"
PARENTESIS = re.compile(r"\(([^()]*?\b" + ANIO + r"[^()]*)\)")
NARRATIVA = re.compile(
    r"\b([A-ZÁÉÍÓÚÑ][\w'’-]+)(?:\s+et al\.|\s+(?:y|&)\s+[A-ZÁÉÍÓÚÑ][\w'’-]+)?\s*\((" + ANIO + r")[^()]*\)")
PAGINA = re.compile(r"\b(?:pp?\.|párr\.)\s*\d+")
NO_EVALUABLES = {"h1", "h2", "h3", "h4", "h5", "centro"}


def normalizar(texto):
    descompuesto = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in descompuesto if not unicodedata.combining(c))


def tokens(texto):
    return [(normalizar(m.group()), m.start(), m.end()) for m in PALABRA.finditer(texto)]


def indice(fuentes, n):
    """n-grama -> conjunto de posiciones de fuente que lo contienen."""
    idx = {}
    for i, fuente in enumerate(fuentes):
        palabras = [t[0] for t in tokens(fuente["texto"])]
        for j in range(len(palabras) - n + 1):
            idx.setdefault(tuple(palabras[j:j + n]), set()).add(i)
    return idx


def utf16(texto, pos):
    """Posición tal como la cuenta JavaScript."""
    return len(texto[:pos].encode("utf-16-le")) // 2


def clasificar(texto, estilo, inicio, fin):
    """Dice si un fragmento coincidente está bien atribuido."""
    entrecomillado = estilo == "cita" or any(
        m.start() <= inicio and fin <= m.end() for m in COMILLAS.finditer(texto))
    cercano = texto[max(0, inicio - 120):fin + 150]
    con_cita = bool(PARENTESIS.search(cercano) or NARRATIVA.search(cercano))
    if entrecomillado and con_cita:
        return "correcta" if PAGINA.search(cercano) else "falta_pagina"
    if entrecomillado:
        return "falta_cita"
    return "faltan_comillas" if con_cita else "sin_atribuir"


def analizar(bloques, fuentes, n=5):
    idx = indice(fuentes, n)
    hallazgos, total, coincidentes = [], 0, 0
    por_fuente = [0] * len(fuentes)
    for b, bloque in enumerate(bloques):
        if bloque["estilo"] in NO_EVALUABLES:
            continue
        texto = bloque["texto"]
        toks = tokens(texto)
        total += len(toks)
        marcas = [set() for _ in toks]
        for j in range(len(toks) - n + 1):
            origen = idx.get(tuple(t[0] for t in toks[j:j + n]))
            if origen:
                for k in range(j, j + n):
                    marcas[k] |= origen
        tramos = []  # [primera palabra, siguiente a la última, fuentes, con cambios]
        k = 0
        while k < len(toks):
            if not marcas[k]:
                k += 1
                continue
            fin, origen = k, set()
            while fin < len(toks) and marcas[fin]:
                origen |= marcas[fin]
                fin += 1
            coincidentes += fin - k
            for i in origen:
                por_fuente[i] += sum(1 for m in marcas[k:fin] if i in m)
            if tramos and k - tramos[-1][1] <= 2 and tramos[-1][2] & origen:
                tramos[-1][1:] = [fin, tramos[-1][2] | origen, True]
            else:
                tramos.append([k, fin, origen, False])
            k = fin
        for k, fin, origen, con_cambios in tramos:
            a, z = toks[k][1], toks[fin - 1][2]
            hallazgos.append({
                "bloque": b,
                "inicio": utf16(texto, a),
                "fin": utf16(texto, z),
                "texto": texto[a:z],
                "palabras": sum(1 for m in marcas[k:fin] if m),
                "con_cambios": con_cambios,
                "fuentes": [fuentes[i]["nombre"] for i in sorted(origen)],
                "tipo": clasificar(texto, bloque["estilo"], a, z),
            })
    porcentaje = lambda x: round(100 * x / total, 1) if total else 0.0
    return {
        "palabras": total,
        "porcentaje": porcentaje(coincidentes),
        "porcentaje_mal_atribuido": porcentaje(
            sum(h["palabras"] for h in hallazgos if h["tipo"] != "correcta")),
        "por_fuente": sorted(
            ({"nombre": f["nombre"], "porcentaje": porcentaje(por_fuente[i])}
             for i, f in enumerate(fuentes) if por_fuente[i]),
            key=lambda x: -x["porcentaje"]),
        "hallazgos": hallazgos,
    }


def citas_en(texto):
    """(autor, año, texto de la cita) de cada cita del texto."""
    for m in PARENTESIS.finditer(texto):
        for parte in m.group(1).split(";"):
            anio = re.search(ANIO, parte)
            if not anio:
                continue
            autor = re.split(r",|\s&\s|\sy\s(?=[A-ZÁÉÍÓÚÑ])|\set al", parte[:anio.start()])[0].strip()
            if autor[:1].isupper():
                yield autor, anio.group(), m.group()
    for m in NARRATIVA.finditer(texto):
        yield m.group(1), m.group(2), m.group()


def revisar_apa(bloques, referencias):
    avisos = []
    claves = []
    for r in referencias:
        autor = r["autores"][0].split(",")[0] if r.get("autores") else r.get("titulo", "")
        claves.append((normalizar(autor), normalizar(r.get("anio") or "s.f.").replace(" ", ""), r))
    usadas = set()
    for bloque in bloques:
        texto = bloque["texto"]
        for autor, anio, cita in citas_en(texto):
            a, y = normalizar(autor), normalizar(anio).replace(" ", "")
            halladas = [i for i, c in enumerate(claves) if c[1] == y and (a in c[0] or c[0] in a)]
            usadas.update(halladas)
            if not halladas:
                avisos.append(f"La cita {cita} no tiene referencia en la lista.")
        for m in COMILLAS.finditer(texto):
            cuantas = len(PALABRA.findall(m.group()))
            resumen = m.group()[:60] + "…"
            if cuantas >= 40:
                avisos.append(f"Cita de {cuantas} palabras: con 40 o más va en «Cita en bloque», sin comillas ({resumen})")
            elif cuantas >= 8 and not PAGINA.search(texto[max(0, m.start() - 100):m.end() + 100]):
                avisos.append(f"Cita textual sin número de página o párrafo ({resumen})")
        if bloque["estilo"] == "cita" and texto.strip() and not PAGINA.search(texto):
            avisos.append(f"Cita en bloque sin número de página ({texto[:60]}…)")
    for i, (_, _, r) in enumerate(claves):
        if i not in usadas:
            avisos.append(f"La referencia «{r.get('titulo', '')}» no está citada en el texto.")
    return list(dict.fromkeys(avisos))
