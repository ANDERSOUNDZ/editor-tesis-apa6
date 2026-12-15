"""Revisión de estilo, restos de asistentes de IA y alteraciones de texto.

Las reglas de estilo NO detectan IA: en una prueba en español no marcaron ninguno
de 10 párrafos de IA y sí 9 de 30 escritos por personas. Sirven para pulir la
redacción. Solo los restos de asistente son un indicio claro.
"""
import re
import statistics

import parafrasis
import similitud

MULETILLAS = [similitud.normalizar(x) for x in (
    "en este sentido", "es importante destacar", "es importante señalar", "cabe destacar",
    "cabe señalar", "cabe mencionar", "en conclusión", "en definitiva", "en resumen",
    "por otro lado", "por otra parte", "en la actualidad", "hoy en día", "en el ámbito de",
    "juega un papel fundamental", "desempeña un papel crucial", "resulta fundamental",
    "de manera significativa", "en un mundo cada vez más", "no solo", "sino también",
    "se erige como", "un pilar fundamental", "en última instancia",
)]
CONECTORES = re.compile(
    r"^(además|asimismo|sin embargo|por lo tanto|por ende|en consecuencia|de igual manera|"
    r"de este modo|en este sentido|por otro lado|por otra parte|finalmente|en conclusión|"
    r"en definitiva|no obstante|así pues|del mismo modo)\b", re.I)
RESTOS = re.compile(
    r"como (?:un )?modelo de lenguaje|como inteligencia artificial|como una ia\b|"
    r"espero que (?:esto )?te (?:ayude|sirva)|¡?claro[,!] aquí|aquí tienes (?:un|una|el|la)\b|"
    r"\[(?:inserte|insertar|nombre|añadir)[^\]]*\]|\*\*[^*]+\*\*|^#{1,4} |utm_source=chatgpt|turn\d+search\d+",
    re.I | re.M)
INVISIBLES = re.compile("[­​-‏‪-‮⁠-⁤﻿]")
CIRILICO_U_OMICRON = re.compile("[Ѐ-ӿοΟ]")
LATINO = re.compile("[A-Za-zÁÉÍÓÚÑáéíóúñ]")


def senales_ia(bloques):
    parrafos = [(b, x["texto"]) for b, x in enumerate(bloques) if x["estilo"] in ("p", "ul", "ol")]
    frases, detalle, restos = [], [], []
    for b, x in enumerate(bloques):
        for m in RESTOS.finditer(x["texto"]):
            restos.append({"bloque": b, "texto": m.group()})
    total_palabras = total_muletillas = 0
    for b, texto in parrafos:
        propias = [o for _, _, o in parafrasis.oraciones(texto)]
        frases += propias
        palabras = len(similitud.tokens(texto))
        plano = " ".join(t[0] for t in similitud.tokens(texto))
        usadas = [m for m in MULETILLAS if f" {m} " in f" {plano} "]
        veces = sum(f" {plano} ".count(f" {m} ") for m in usadas)
        total_palabras += palabras
        total_muletillas += veces
        motivos = []
        if veces >= 2 and veces * 100 / max(palabras, 1) > 2:
            motivos.append("muchas frases hechas: " + ", ".join(usadas))
        largos = [len(similitud.tokens(o)) for o in propias]
        if len(largos) >= 4 and statistics.pstdev(largos) / statistics.mean(largos) < 0.2:
            motivos.append("todas las oraciones miden casi lo mismo")
        concreto = re.search(r"\d", texto) or re.search(r"[a-záéíóúñ,]\s+[A-ZÁÉÍÓÚÑ]\w+", texto)
        if palabras >= 60 and not concreto:
            motivos.append("sin datos, nombres ni citas que lo concreten")
        if motivos:
            detalle.append({"bloque": b, "inicio": texto[:70], "motivos": motivos})

    globales = []
    largos = [len(similitud.tokens(o)) for o in frases]
    if len(largos) >= 8:
        variacion = statistics.pstdev(largos) / statistics.mean(largos)
        if variacion < 0.3:
            globales.append(f"Ritmo muy uniforme: las oraciones varían poco (índice {variacion:.2f}).")
        con = sum(1 for o in frases if CONECTORES.match(o))
        if con / len(frases) > 0.3:
            globales.append(f"{con} de {len(frases)} oraciones empiezan con un conector.")
    if total_palabras >= 100 and total_muletillas * 100 / total_palabras > 1.5:
        globales.append(f"{total_muletillas} frases hechas en {total_palabras} palabras.")

    puntos = len(globales) + (len(detalle) > len(parrafos) / 3 if parrafos else 0)
    if restos:
        nivel = "Hay restos de un asistente de IA"
    elif total_palabras < 150:
        nivel = "Texto insuficiente para valorar"
    else:
        nivel = "Muchas señales" if puntos >= 3 else "Algunas señales" if puntos else "Pocas señales"
    return {"nivel": nivel, "globales": globales, "parrafos": detalle, "restos": restos}


def alteraciones(bloques):
    """Lo que un antiplagio marca como manipulación; suele colarse al pegar desde PDF."""
    avisos = []
    for x in bloques:
        texto = x["texto"]
        ocultos = len(INVISIBLES.findall(texto))
        if ocultos:
            avisos.append(f"{ocultos} carácter(es) invisible(s) en «{INVISIBLES.sub('', texto)[:50]}…»")
        for palabra in similitud.PALABRA.findall(texto):
            if CIRILICO_U_OMICRON.search(palabra) and LATINO.search(palabra):
                avisos.append(f"La palabra «{palabra}» mezcla letras de otro alfabeto. Vuelve a escribirla.")
    return list(dict.fromkeys(avisos))
