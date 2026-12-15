import io
import unittest
import zipfile
from xml.etree import ElementTree

import documento
import ocr
import parafrasis
import senales
import similitud
import verificar
import web

FUENTE = [{"nombre": "f.txt", "texto": "La evaluación formativa permite mejorar el aprendizaje de los estudiantes universitarios."}]
FRASE = "la evaluación formativa permite mejorar el aprendizaje de los estudiantes universitarios"


def p(texto, estilo="p"):
    return {"estilo": estilo, "texto": texto}


def tipos(texto, estilo="p"):
    return [h["tipo"] for h in similitud.analizar([p(texto, estilo)], FUENTE)["hallazgos"]]


class Similitud(unittest.TestCase):
    def test_clasificacion(self):
        self.assertEqual(tipos(FRASE), ["sin_atribuir"])
        self.assertEqual(tipos(FRASE + " (Pérez, 2015)."), ["faltan_comillas"])
        self.assertEqual(tipos(f'"{FRASE}"'), ["falta_cita"])
        self.assertEqual(tipos(f'"{FRASE}" (Pérez, 2015).'), ["falta_pagina"])
        self.assertEqual(tipos(f'"{FRASE}" (Pérez, 2015, p. 4).'), ["correcta"])

    def test_porcentaje_y_posiciones(self):
        texto = "😀 Inicio. " + FRASE.upper()
        res = similitud.analizar([p("Título", "h1"), p(texto)], FUENTE)
        h = res["hallazgos"][0]
        utf16 = texto.encode("utf-16-le")
        self.assertEqual(utf16[h["inicio"] * 2:h["fin"] * 2].decode("utf-16-le"), FRASE.upper())
        self.assertEqual(res["porcentaje"], round(100 * 11 / 12, 1))

    def test_palabra_cambiada(self):
        texto = "La evaluación formativa permite mejorar el rendimiento de los estudiantes universitarios peruanos."
        fuente = [{"nombre": "f", "texto": "La evaluación formativa permite mejorar el aprendizaje de los estudiantes universitarios peruanos."}]
        hallazgos = similitud.analizar([p(texto)], fuente)["hallazgos"]
        self.assertEqual(len(hallazgos), 1)
        self.assertTrue(hallazgos[0]["con_cambios"])

    def test_sin_fuentes(self):
        self.assertEqual(similitud.analizar([p(FRASE)], [])["porcentaje"], 0.0)

    def test_apa(self):
        ref = {"autores": ["Pérez, J."], "anio": "2015", "titulo": "Evaluar"}
        self.assertEqual(similitud.revisar_apa([p("Según Pérez (2015) es útil.")], [ref]), [])
        self.assertEqual(similitud.revisar_apa([p("Es útil (Pérez, 2015).")], [ref]), [])
        avisos = similitud.revisar_apa([p("Es útil (Gómez, 2018).")], [ref])
        self.assertEqual(len(avisos), 2)


def falso_modelo(textos):
    """Sustituye al modelo real: dos ejes, "evaluación" y "clima"."""
    return [[1.0, 0.0] if ("evalu" in t.lower() or "valorar" in t.lower()) else [0.0, 1.0] for t in textos]


class Parafrasis(unittest.TestCase):
    PARAFRASIS = "Valorar de forma continua ayuda a que el alumnado de la universidad aprenda más."

    def revisar(self, texto):
        literales = similitud.analizar([p(texto)], FUENTE)["hallazgos"]
        return parafrasis.analizar([p(texto)], FUENTE, literales, embed=falso_modelo)["hallazgos"]

    def test_sin_y_con_cita(self):
        self.assertEqual(self.revisar(self.PARAFRASIS)[0]["tipo"], "parafrasis_sin_cita")
        citado = self.PARAFRASIS[:-1] + " (Pérez, 2015)."
        self.assertEqual(self.revisar(citado)[0]["tipo"], "parafrasis_citada")

    def test_no_repite_lo_literal_ni_marca_lo_ajeno(self):
        self.assertEqual(self.revisar(FRASE + "."), [])
        self.assertEqual(self.revisar("El clima de la región andina es muy variado durante todo el año."), [])

    def test_no_corta_abreviaturas(self):
        texto = "Según García et al. (2015, p. 4) y J. Pérez, esto funciona. Otra frase."
        self.assertEqual(len(list(parafrasis.oraciones(texto))), 2)


class Senales(unittest.TestCase):
    def test_restos_de_asistente(self):
        res = senales.senales_ia([p("Como modelo de lenguaje, no puedo opinar.")])
        self.assertEqual(res["nivel"], "Hay restos de un asistente de IA")

    def test_frases_hechas(self):
        texto = "En este sentido, es importante destacar que en la actualidad esto resulta fundamental."
        self.assertTrue(senales.senales_ia([p(texto)])["parrafos"])

    def test_texto_normal_y_alteraciones(self):
        self.assertEqual(senales.senales_ia([p("Medimos 40 alumnos en Lima.")])["restos"], [])
        self.assertEqual(senales.alteraciones([p("El α de Cronbach fue 0,8.")]), [])
        self.assertEqual(len(senales.alteraciones([p("ca\u200bsa y c\u043esa")])), 2)


class Referencias(unittest.TestCase):
    REF = {"autores": ["García López, M."], "anio": "2015", "titulo": "La evaluación formativa en la universidad"}

    def obra(self, **cambios):
        return {"titulo": "La evaluación formativa en la universidad: un estudio", "autores": ["María García López"],
                "anio": 2015, "url": "u", "catalogo": "X", **cambios}

    def test_veredictos(self):
        self.assertEqual(verificar.comparar(self.REF, [self.obra()])["estado"], "encontrada")
        self.assertEqual(verificar.comparar(self.REF, [self.obra(anio=2001)])["estado"], "datos_distintos")
        self.assertEqual(verificar.comparar(self.REF, [self.obra(autores=["Juan Pérez"])])["estado"], "datos_distintos")
        self.assertIsNone(verificar.comparar(self.REF, [self.obra(titulo="Química de la biomasa")]))


class PdfEscaneado(unittest.TestCase):
    def test_ocr(self):
        try:
            from PIL import Image, ImageDraw, ImageFont
            fuente = ImageFont.truetype("arial.ttf", 48)
            self.assertIsNotNone(ocr._motor())
        except Exception:
            self.skipTest("OCR de Windows no disponible")
        hoja = Image.new("RGB", (1700, 500), "white")
        ImageDraw.Draw(hoja).text((80, 200), "La evaluación formativa mejora el aprendizaje", "black", fuente)
        datos = io.BytesIO()
        hoja.save(datos, "PDF", resolution=150)
        self.assertIn("formativa mejora el aprendizaje", documento.extraer("e.pdf", datos.getvalue()))


class Documento(unittest.TestCase):
    def test_exportar_y_releer(self):
        datos = documento.exportar(
            [{"estilo": "h1", "runs": [{"t": "Introducción"}]},
             {"estilo": "p", "runs": [{"t": "A < B & C", "i": True}]}],
            [[{"t": "Pérez, J. (2015). "}, {"t": "Evaluar.", "i": True}]])
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            for nombre in z.namelist():
                ElementTree.fromstring(z.read(nombre))
        texto = documento.extraer("t.docx", datos)
        self.assertIn("A < B & C", texto)
        self.assertIn("Referencias", texto)

    def test_formato_tabla_imagen_indice(self):
        png = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJ"
               "AAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")
        datos = documento.exportar(
            [{"estilo": "indice", "entradas": [{"nivel": 1, "texto": "Introducción"}]},
             {"estilo": "p", "alineacion": "justify", "sangria": 1.27, "interlineado": 1.5, "runs": [
                 {"t": "x", "color": "ff0000", "fondo": "ffff00", "fuente": "Arial", "tam": 14, "sup": True, "s": True}]},
             {"estilo": "imagen", "imagen": {"datos": png, "ancho": 100, "alto": 50}},
             {"estilo": "p", "tabla": 1, "fila": 0, "col": 0, "runs": [{"t": "celda A"}]},
             {"estilo": "p", "tabla": 1, "fila": 0, "col": 1, "runs": []}],
            [], {"papel": "a4", "margen": 3, "fuente": "Arial", "tamano": "11"})
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            for nombre in z.namelist():
                if nombre.endswith((".xml", ".rels")):
                    ElementTree.fromstring(z.read(nombre))
            self.assertIn("word/media/imagen1.png", z.namelist())
        html = documento.importar("t.docx", datos)
        self.assertIn("<table>", html)
        self.assertIn("celda A", html)

    def test_importar_escapa_html(self):
        self.assertEqual(documento.importar("a.txt", b"<script>"), "<p>&lt;script&gt;</p>")

    def test_consulta_web(self):
        q = web.consulta("La evaluación formativa permite mejorar el aprendizaje de los estudiantes.")
        self.assertIn("formativa", q)
        self.assertNotIn(" los ", f" {q} ")

    def test_formato_no_admitido(self):
        with self.assertRaises(ValueError):
            documento.extraer("a.exe", b"x")


if __name__ == "__main__":
    unittest.main()
