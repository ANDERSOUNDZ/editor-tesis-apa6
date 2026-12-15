"""Búsqueda de fuentes abiertas en internet. Solo se usa cuando tú lo pides.

Envía palabras clave de tus oraciones a Wikipedia, OpenAlex, Crossref, DOAJ y Europe PMC, sin datos personales,
y devuelve los textos para compararlos en tu equipo.
"""
import html
import json
import re
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
import urllib.request

import similitud

VACIAS = set("""sobre entre desde hasta porque cuando donde aunque tambien ademas durante mediante segun
contra hacia estos estas aquellos aquellas nuestro nuestra puede pueden tiene tienen siendo manera forma
través traves parte mismo misma otros otras cada todo todos toda todas mucho muchos""".split())


def consulta(frase, maximo=7):
    """Las palabras más distintivas de la oración, en su orden original."""
    palabras = [frase[a:z] for t, a, z in similitud.tokens(frase) if len(t) > 4 and t not in VACIAS]
    elegidas = set(sorted(set(palabras), key=len, reverse=True)[:maximo])
    return " ".join(dict.fromkeys(p for p in palabras if p in elegidas))


def _json(base, **parametros):
    peticion = urllib.request.Request(
        base + "?" + urllib.parse.urlencode(parametros), headers={"User-Agent": "EditorTesisLocal/1.0"})
    with urllib.request.urlopen(peticion, timeout=15) as r:
        return json.load(r)


def wikipedia(q):
    api = "https://es.wikipedia.org/w/api.php"
    hallados = _json(api, action="query", format="json", list="search", srsearch=q, srlimit=2)
    for h in hallados["query"]["search"]:
        datos = _json(api, action="query", format="json", prop="extracts", explaintext=1, pageids=h["pageid"])
        texto = datos["query"]["pages"][str(h["pageid"])].get("extract", "")
        url = "https://es.wikipedia.org/?curid=" + str(h["pageid"])
        yield f"web: Wikipedia — {h['title']} ({url})", texto[:20000]


def openalex(q):
    datos = _json("https://api.openalex.org/works", search=q, **{"per-page": 3})
    for obra in datos["results"]:
        indice = obra.get("abstract_inverted_index")
        if not indice:
            continue
        posiciones = sorted((i, palabra) for palabra, sitios in indice.items() for i in sitios)
        titulo = (obra.get("title") or "sin título")[:90]
        yield f"web: {titulo} ({obra.get('doi') or obra['id']})", " ".join(p for _, p in posiciones)


def crossref(q):
    datos = _json("https://api.crossref.org/works", rows=3, filter="has-abstract:true",
                  select="title,abstract,DOI", **{"query.bibliographic": q})
    for obra in datos["message"]["items"]:
        texto = html.unescape(re.sub(r"<[^>]+>", " ", obra.get("abstract", "")))
        titulo = " ".join(obra.get("title") or ["sin título"])[:90]
        yield f"web: {titulo} (https://doi.org/{obra['DOI']})", texto


def doaj(q):
    datos = _json("https://doaj.org/api/search/articles/" + urllib.parse.quote(q, safe=""), pageSize=3)
    for r in datos["results"]:
        b = r["bibjson"]
        yield f"web: {(b.get('title') or 'sin título')[:90]} (https://doaj.org/article/{r['id']})", b.get("abstract", "")


def europepmc(q):
    datos = _json("https://www.ebi.ac.uk/europepmc/webservices/rest/search",
                  query=q, format="json", resultType="core", pageSize=3)
    for r in datos["resultList"]["result"]:
        texto = html.unescape(re.sub(r"<[^>]+>", " ", r.get("abstractText", "")))
        yield f"web: {r.get('title', 'sin título')[:90]} (https://europepmc.org/article/{r['source']}/{r['id']})", texto


SERVICIOS = (("Wikipedia", wikipedia), ("OpenAlex", openalex), ("Crossref", crossref),
             ("DOAJ", doaj), ("Europe PMC", europepmc))


def buscar(frases):
    """(lista de fuentes nuevas, nombres de los servicios que fallaron)."""
    consultas = [q for q in (consulta(f) for f in frases[:8]) if q]

    def recorrer(par):
        nombre, servicio = par
        halladas = {}
        for q in consultas:
            try:
                halladas.update((t, x) for t, x in servicio(q) if x.strip())
            except Exception:
                return halladas, nombre
        return halladas, None

    fuentes, errores = {}, []
    with ThreadPoolExecutor(len(SERVICIOS)) as hilos:
        for halladas, fallo in hilos.map(recorrer, SERVICIOS):
            fuentes.update(halladas)
            if fallo:
                errores.append(fallo)
    return [{"nombre": n, "texto": t} for n, t in fuentes.items()], errores
