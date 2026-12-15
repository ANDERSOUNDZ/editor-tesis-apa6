"""Comprueba que una referencia exista en catálogos académicos abiertos.

Envía título, autor o DOI de la referencia (datos ya publicados) a Crossref,
OpenAlex, DOAJ y Open Library. No envía nada de tu texto.
"""
import difflib
import re
import urllib.error
import urllib.parse

import similitud
import web

DOI = re.compile(r"10\.\d{4,9}/[^\s\"<>]+")


def _plano(texto):
    return " ".join(t[0] for t in similitud.tokens(texto or ""))


def mismo_titulo(citado, hallado):
    a, b = _plano(citado), _plano(hallado)
    if not a or not b:
        return False
    # El catálogo puede añadir un subtítulo (o la referencia omitirlo).
    corto, largo = sorted((a, b), key=len)
    if len(corto.split()) >= 4 and largo.startswith(corto):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.88


def comparar(ref, obras):
    """obras: [{titulo, autores: [str], anio, url, catalogo}] -> veredicto."""
    apellido = _plano(ref["autores"][0].split(",")[0]) if ref.get("autores") else ""
    anio = re.match(r"\d{4}", ref.get("anio") or "")
    parciales = []
    for o in obras:
        if not mismo_titulo(ref["titulo"], o["titulo"]):
            continue
        diferencias = []
        if apellido and o["autores"] and not any(apellido in _plano(a) for a in o["autores"]):
            diferencias.append("autor: " + "; ".join(o["autores"][:3]))
        if anio and o["anio"] and abs(int(anio[0]) - int(o["anio"])) > 1:
            diferencias.append(f"año: {o['anio']}")
        if not diferencias:
            return {"estado": "encontrada", "detalle": f"Coincide en {o['catalogo']}.", "url": o["url"]}
        parciales.append((len(diferencias), diferencias, o))
    if parciales:
        _, diferencias, o = min(parciales, key=lambda x: x[0])
        return {"estado": "datos_distintos", "url": o["url"],
                "detalle": f"Existe el título en {o['catalogo']}, pero figura {', '.join(diferencias)}. "
                           "Puede ser otra edición: compruébalo."}
    return None


def _crossref(obra):
    return {"titulo": " ".join(obra.get("title") or [""]) , "catalogo": "Crossref",
            "autores": [a.get("family") or a.get("name", "") for a in obra.get("author", [])],
            "anio": ((obra.get("issued") or {}).get("date-parts") or [[None]])[0][0],
            "url": "https://doi.org/" + obra.get("DOI", "")}


def buscar_crossref(ref):
    autor = ref["autores"][0] if ref.get("autores") else ""
    datos = web._json("https://api.crossref.org/works", rows=5, **{"query.bibliographic": f"{ref['titulo']} {autor}"})
    return [_crossref(o) for o in datos["message"]["items"]]


def buscar_openalex(ref):
    datos = web._json("https://api.openalex.org/works", search=ref["titulo"], **{"per-page": 5})
    return [{"titulo": o.get("title"), "catalogo": "OpenAlex", "anio": o.get("publication_year"),
             "autores": [a["author"]["display_name"] for a in o.get("authorships", [])],
             "url": o.get("doi") or o["id"]} for o in datos["results"]]


def buscar_doaj(ref):
    q = urllib.parse.quote(_plano(ref["titulo"]), safe="")
    datos = web._json("https://doaj.org/api/search/articles/" + q, pageSize=5)
    salida = []
    for r in datos["results"]:
        b = r["bibjson"]
        salida.append({"titulo": b.get("title"), "catalogo": "DOAJ", "anio": b.get("year"),
                       "autores": [a.get("name", "") for a in b.get("author", [])],
                       "url": "https://doaj.org/article/" + r["id"]})
    return salida


def buscar_openlibrary(ref):
    datos = web._json("https://openlibrary.org/search.json", title=ref["titulo"], limit=5,
                      fields="key,title,author_name,first_publish_year")
    return [{"titulo": o.get("title"), "catalogo": "Open Library", "anio": o.get("first_publish_year"),
             "autores": o.get("author_name", []), "url": "https://openlibrary.org" + o["key"]}
            for o in datos["docs"]]


def verificar(ref):
    doi = DOI.search(ref.get("url") or "")
    if doi:
        codigo = doi[0].rstrip(".,);")
        try:
            obra = _crossref(web._json("https://api.crossref.org/works/" + urllib.parse.quote(codigo))["message"])
            return comparar(ref, [obra]) or {
                "estado": "datos_distintos", "url": obra["url"],
                "detalle": f"Ese DOI pertenece a otro trabajo: «{obra['titulo']}»."}
        except (urllib.error.URLError, OSError, KeyError, ValueError):
            pass  # puede ser un DOI de otra agencia: se busca por título
    if ref.get("tipo") == "web":
        return {"estado": "sin_comprobar", "url": ref.get("url", ""),
                "detalle": "Las páginas web no están en catálogos: abre el enlace y compruébalo."}
    servicios = [buscar_openalex, buscar_crossref,
                 buscar_openlibrary if ref.get("tipo") == "libro" else buscar_doaj]
    obras, fallos = [], 0
    for servicio in servicios:
        try:
            obras += servicio(ref)
        except Exception:
            fallos += 1
        veredicto = comparar(ref, obras)
        if veredicto and veredicto["estado"] == "encontrada":
            return veredicto
    if comparar(ref, obras):
        return comparar(ref, obras)
    if fallos == len(servicios):
        return {"estado": "error", "url": "", "detalle": "Ningún catálogo respondió. Revisa tu conexión."}
    return {"estado": "no_encontrada", "url": "", "detalle":
            "No aparece en los catálogos consultados. Puede ser una fuente local, una tesis o un libro "
            "sin registro, estar mal escrita o no existir: compruébala."}
