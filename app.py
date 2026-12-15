"""Servidor local. Nada sale de tu equipo.  Uso:  python app.py"""
import base64
import json
import os
import socket
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import documento
import parafrasis
import senales
import similitud
import verificar
import web

RAIZ = Path(__file__).parent
DATOS = Path(os.environ.get("TESIS_DATOS", RAIZ / "datos"))
PUERTO = int(os.environ.get("TESIS_PUERTO", "8765"))
MAXIMO = 60 * 1024 * 1024
ESTATICOS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/editor.js": ("editor.js", "text/javascript"),
    "/estilo.css": ("estilo.css", "text/css"),
}
candado = threading.Lock()


def leer(nombre, defecto):
    ruta = DATOS / nombre
    return json.loads(ruta.read_text("utf-8")) if ruta.exists() else defecto


def escribir(nombre, valor):
    ruta = DATOS / nombre
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(valor, ensure_ascii=False), "utf-8")
    os.replace(temporal, ruta)


def guardar(proyecto):
    """Guarda y conserva versiones fechadas: tu prueba de autoría."""
    forzar = proyecto.pop("version", False)
    escribir("proyecto.json", proyecto)
    versiones = sorted((DATOS / "historial").glob("*.json"))
    if forzar or not versiones or time.time() - versiones[-1].stat().st_mtime > 120:
        escribir(f"historial/{datetime.now():%Y%m%d-%H%M%S}.json", proyecto)


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def responder(self, codigo, cuerpo, tipo="application/json"):
        if not isinstance(cuerpo, bytes):
            cuerpo = json.dumps(cuerpo, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo + "; charset=utf-8" if "json" in tipo or "text" in tipo else tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(cuerpo)

    def local(self):
        # Impide que otra página web lea o escriba tu tesis (DNS rebinding).
        return self.headers.get("Host") in (f"127.0.0.1:{PUERTO}", f"localhost:{PUERTO}")

    def do_GET(self):
        if not self.local():
            return self.responder(403, {"error": "Origen no permitido"})
        if self.path in ESTATICOS:
            nombre, tipo = ESTATICOS[self.path]
            return self.responder(200, (RAIZ / "static" / nombre).read_bytes(), tipo)
        if self.path == "/api/proyecto":
            with candado:
                return self.responder(200, {
                    "proyecto": leer("proyecto.json", None),
                    "fuentes": [f["nombre"] for f in leer("fuentes.json", [])],
                })
        self.responder(404, {"error": "No existe"})

    def do_POST(self):
        # Exigir JSON obliga al navegador a bloquear peticiones de otros sitios.
        if not self.local() or self.headers.get("Content-Type") != "application/json":
            return self.responder(403, {"error": "Petición no permitida"})
        largo = int(self.headers.get("Content-Length", 0))
        if largo > MAXIMO:
            return self.responder(413, {"error": "Archivo demasiado grande"})
        try:
            d = json.loads(self.rfile.read(largo))
            if self.path in ("/api/revisar", "/api/web", "/api/referencia"):  # lentos; no deben frenar el guardado
                self.atender(d)
            else:
                with candado:
                    self.atender(d)
        except Exception as e:
            self.responder(400, {"error": str(e)})

    def atender(self, d):
        if self.path == "/api/proyecto":
            guardar(d)
            return self.responder(200, {"ok": True})
        if self.path == "/api/revisar":
            fuentes = leer("fuentes.json", [])
            res = similitud.analizar(d["bloques"], fuentes, max(4, min(12, int(d.get("n", 5)))))
            res["avisos"] = similitud.revisar_apa(d["bloques"], d["referencias"])
            res["fuentes_cargadas"] = len(fuentes)
            umbral = max(0.6, min(0.95, float(d.get("umbral", 0.72))))
            res["parafrasis"] = parafrasis.analizar(d["bloques"], fuentes, res["hallazgos"], umbral)
            res["ia"] = senales.senales_ia(d["bloques"])
            res["alteraciones"] = senales.alteraciones(d["bloques"])
            return self.responder(200, res)
        if self.path == "/api/referencia":
            return self.responder(200, verificar.verificar(d["ref"]))
        if self.path == "/api/web":
            nuevas, errores = web.buscar(d["frases"])
            with candado:
                nombres = {f["nombre"] for f in nuevas}
                fuentes = [f for f in leer("fuentes.json", []) if f["nombre"] not in nombres] + nuevas
                escribir("fuentes.json", fuentes)
            return self.responder(200, {"fuentes": [f["nombre"] for f in fuentes],
                                        "nuevas": len(nuevas), "errores": errores})
        if self.path == "/api/importar":
            return self.responder(200, {"html": documento.importar(d["nombre"], base64.b64decode(d["datos"]))})
        if self.path in ("/api/fuente", "/api/quitar-fuente"):
            fuentes = [f for f in leer("fuentes.json", []) if f["nombre"] != d["nombre"]]
            if self.path == "/api/fuente":
                texto = documento.extraer(d["nombre"], base64.b64decode(d["datos"]))
                fuentes.append({"nombre": d["nombre"], "texto": texto})
            escribir("fuentes.json", fuentes)
            return self.responder(200, {"fuentes": [f["nombre"] for f in fuentes]})
        if self.path == "/api/exportar":
            return self.responder(
                200, documento.exportar(d["bloques"], d["referencias"], d.get("config")),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        self.responder(404, {"error": "No existe"})


if __name__ == "__main__":
    url = f"http://127.0.0.1:{PUERTO}"
    with socket.socket() as prueba:  # ¿ya está abierto en otra ventana?
        if prueba.connect_ex(("127.0.0.1", PUERTO)) == 0:
            print(f"El editor ya está abierto en {url}")
            if "--sin-navegador" not in sys.argv:
                webbrowser.open(url)
            sys.exit()
    servidor = ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador)
    print(f"Editor de tesis en {url}  (Ctrl+C para cerrar)")
    if "--sin-navegador" not in sys.argv:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
