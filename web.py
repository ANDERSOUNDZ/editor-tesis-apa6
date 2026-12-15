"""Búsqueda de fuentes abiertas en internet. Solo se usa cuando tú lo pides.

Envía palabras clave de tus oraciones a Wikipedia y OpenAlex, sin datos personales,
y devuelve los textos para compararlos en tu equipo.
"""
import json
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


def buscar(frases):
    """(lista de fuentes nuevas, nombres de los servicios que fallaron)."""
    fuentes, errores = {}, set()
    consultas = [q for q in (consulta(f) for f in frases[:8]) if q]
    for nombre, servicio in (("Wikipedia", wikipedia), ("OpenAlex", openalex)):
        for q in consultas:
            try:
                for titulo, texto in servicio(q):
                    if texto.strip():
                        fuentes[titulo] = texto
            except Exception:
                errores.add(nombre)
                break
    return [{"nombre": n, "texto": t} for n, t in fuentes.items()], sorted(errores)
