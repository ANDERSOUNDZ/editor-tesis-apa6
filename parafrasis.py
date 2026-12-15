"""Paráfrasis y traducciones: compara el significado de cada oración con el de tus fuentes.

Usa un modelo multilingüe local. Se instala aparte con instalar_parafrasis.bat;
al revisar nunca se descarga nada ni sale texto de tu equipo.
"""
import hashlib
import os
import re
from pathlib import Path

import similitud

MODELO = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
CARPETA = Path(__file__).parent / "modelos"
ABREVIATURA = re.compile(r"(?:\b(?:p|pp|al|Dr|Dra|Sr|Sra|Lic|Mg|etc|vs|párr|ed|Ed|núm|vol|fig|Fig|cf)|\b[A-ZÁÉÍÓÚÑ])\.$")
FIN = re.compile(r"[.!?…]+[\"”»)]*(?=\s|$)")
MINIMO = 8  # palabras; las oraciones más cortas dan falsos positivos

_modelo = None
_cache = {}


def oraciones(texto):
    """(inicio, fin, oración) sin cortar en abreviaturas ni iniciales."""
    inicio = 0
    for m in FIN.finditer(texto):
        if ABREVIATURA.search(texto[inicio:m.start() + 1]):
            continue
        yield from _recortar(texto, inicio, m.end())
        inicio = m.end()
    yield from _recortar(texto, inicio, len(texto))


def _recortar(texto, a, z):
    trozo = texto[a:z]
    limpio = trozo.strip()
    if limpio:
        a += len(trozo) - len(trozo.lstrip())
        yield a, a + len(limpio), limpio


def descargar():
    """Única función que usa la red. La llama instalar_parafrasis.bat."""
    from fastembed import TextEmbedding
    TextEmbedding(MODELO, cache_dir=str(CARPETA))


def cargar():
    """Devuelve una función textos -> vectores, o None si no está instalado."""
    global _modelo
    if _modelo is None:
        try:
            os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
            from fastembed import TextEmbedding
            _modelo = TextEmbedding(MODELO, cache_dir=str(CARPETA), local_files_only=True)
        except Exception:
            return None
    return lambda textos: list(_modelo.embed(textos))


def _normales(vectores):
    import numpy as np
    m = np.array(vectores, dtype="float32")
    return m / np.clip(np.linalg.norm(m, axis=1, keepdims=True), 1e-9, None)


def _fuente(embed, fuente):
    clave = hashlib.sha1(fuente["texto"].encode()).hexdigest()
    if clave not in _cache:
        plano = " ".join(fuente["texto"].split())
        frases = [o for _, _, o in oraciones(plano) if len(similitud.tokens(o)) >= MINIMO]
        _cache[clave] = (frases, _normales(embed(frases)) if frases else None)
    return _cache[clave]


def analizar(bloques, fuentes, literales, umbral=0.72, embed=None):
    """literales: hallazgos de similitud.analizar, para no informar lo mismo dos veces."""
    embed = embed or cargar()
    if embed is None:
        return {"disponible": False, "hallazgos": []}
    origen = [(f["nombre"], *_fuente(embed, f)) for f in fuentes]
    origen = [o for o in origen if o[1]]
    pendientes = []
    for b, bloque in enumerate(bloques):
        if bloque["estilo"] in similitud.NO_EVALUABLES or bloque["estilo"] == "cita":
            continue
        texto = bloque["texto"]
        copiados = [(h["inicio"], h["fin"]) for h in literales if h["bloque"] == b]
        for a, z, oracion in oraciones(texto):
            toks = similitud.tokens(oracion)
            if len(toks) < MINIMO:
                continue
            ini, fin = similitud.utf16(texto, a), similitud.utf16(texto, z)
            cubiertos = sum(1 for _, x, y in toks if any(
                i <= similitud.utf16(texto, a + x) and similitud.utf16(texto, a + y) <= f for i, f in copiados))
            if cubiertos < 0.6 * len(toks):
                pendientes.append((b, ini, fin, a, z, oracion))
    hallazgos = []
    if origen and pendientes:
        vectores = _normales(embed([p[5] for p in pendientes]))
        parecidos = [(nombre, frases, vectores @ matriz.T) for nombre, frases, matriz in origen]
        for i, (b, ini, fin, a, z, oracion) in enumerate(pendientes):
            puntaje, nombre, frase = max(
                (float(s[i].max()), nombre, frases[int(s[i].argmax())]) for nombre, frases, s in parecidos)
            if puntaje < umbral:
                continue
            cercano = bloques[b]["texto"][max(0, a - 120):z + 150]
            citado = similitud.PARENTESIS.search(cercano) or similitud.NARRATIVA.search(cercano)
            hallazgos.append({
                "bloque": b, "inicio": ini, "fin": fin, "texto": oracion,
                "fuente": nombre, "original": frase, "parecido": round(100 * puntaje),
                "tipo": "parafrasis_citada" if citado else "parafrasis_sin_cita",
            })
    return {"disponible": True, "hallazgos": hallazgos}


if __name__ == "__main__":
    descargar()
    assert cargar() is not None, "El modelo no se pudo cargar"
    print("Detección de paráfrasis lista.")
