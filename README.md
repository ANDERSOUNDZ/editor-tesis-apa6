# Editor de tesis APA 6

Editor local para escribir una tesis con formato APA 6 y revisar coincidencias,
paráfrasis y señales de redacción antes de entregarla.

## Instalación (Windows)

1. **[Descarga el ZIP](https://github.com/ANDERSOUNDZ/editor-tesis-apa6/archive/refs/heads/main.zip)**
2. **Descomprímelo** en una carpeta, por ejemplo `Documentos`. No lo ejecutes desde dentro del ZIP.
3. **Doble clic en `iniciar.bat`.**

La primera vez prepara todo solo y tarda varios minutos. Después abre en segundos y
funciona sin internet. El editor se abre en tu navegador en http://127.0.0.1:8765.
**No cierres la ventana negra** mientras trabajas.

Si Windows muestra «Windows protegió su PC», es porque el archivo viene de internet:
«Más información» → «Ejecutar de todas formas».

## Qué se instala

| Componente | Para qué | Cómo |
|---|---|---|
| Python 3.10 o superior | Ejecutar el programa | Si falta, `iniciar.bat` ofrece instalarlo con winget |
| `pypdf` | Leer tus fuentes en PDF | Automático, en la carpeta `.venv` |
| `fastembed` | Detectar paráfrasis | Automático, en la carpeta `.venv` |
| `pypdfium2` y `winrt-*` | Leer PDF escaneados | Automático. Usa el OCR de Windows (conviene tener el idioma español) |
| Modelo `paraphrase-multilingual-MiniLM-L12-v2` | Comparar significados, también entre idiomas | Automático, en `modelos/` (unos 240 MB) |

Necesitas un navegador actual (Chrome, Edge o Firefox) e internet solo la primera vez.
No hace falta Java, Docker ni base de datos. Microsoft Word solo para abrir lo exportado.

## Problemas frecuentes

| Problema | Solución |
|---|---|
| «No hay Python» | Instálalo desde [python.org](https://www.python.org/downloads/) marcando **Add python.exe to PATH** y vuelve a abrir `iniciar.bat` |
| Falló la instalación o la descarga | Revisa internet y vuelve a abrir `iniciar.bat`: continúa donde quedó |
| Algo quedó mal instalado | Borra las carpetas `.venv` y `modelos` (no `datos`) y vuelve a abrir `iniciar.bat` |
| No se abre el navegador | Entra a mano a http://127.0.0.1:8765 |

## Mac o Linux

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python parafrasis.py
.venv/bin/python app.py
```

## Cómo se usa

1. Pestaña **Referencias** → «Plantilla de tesis» y escribe tus secciones.
2. Registra tus libros y artículos en el panel «Referencias» e inserta las citas.
3. En «Fuentes para comparar» añade archivos o una carpeta completa (PDF, Word, TXT).
4. Pestaña **Revisión** → «Revisar documento»: rojo es sin atribuir, amarillo cita incompleta,
   verde correcta, azul paráfrasis.
5. Pestaña **Archivo** → «Exportar Word».

## Editor

| Pestaña | Herramientas |
|---|---|
| Archivo | Nuevo, abrir Word/TXT, guardar y recuperar copia, exportar Word, imprimir/PDF |
| Inicio | Pegar, cortar, copiar, clonar y borrar formato, fuente, tamaño, negrita, cursiva, subrayado, tachado, subíndice, superíndice, color, resaltado, viñetas, numeración, sangría, interlineado, alineación, marcas ¶, estilos APA, buscar y reemplazar |
| Insertar | Imágenes, tablas, salto de página, fecha, símbolos |
| Diseño | Papel carta o A4, márgenes, fuente y tamaño del documento |
| Referencias | Plantilla de tesis, índice, referencias y citas |
| Revisión | Coincidencias, paráfrasis, búsqueda en internet, informe, ortografía |
| Ver | Zoom, panel lateral |

No tiene notas al pie, columnas ni encabezados personalizados. Al abrir un Word no se
conservan imágenes, colores ni fuentes. En Word, pulsa F9 sobre el índice para ver los números de página.

## Qué revisa

- Copias literales, también con una o dos palabras cambiadas.
- Paráfrasis y traducciones, comparando significados. Orientativo: revisa cada caso.
- Citas APA: sin referencia, referencias sin citar, textuales sin página, 40+ palabras.
- Internet, **solo si pulsas el botón**: envía palabras clave de hasta 8 oraciones a
  Wikipedia, OpenAlex, Crossref, DOAJ y Europe PMC y añade lo hallado a tus fuentes.
- Que las referencias existan (pestaña Referencias): envía título, autor y DOI a
  Crossref, OpenAlex, DOAJ y Open Library. «No encontrada» no significa que sea falsa.
- Restos de asistentes de IA olvidados en el texto y consejos de estilo.
- Texto alterado: caracteres invisibles o letras de otro alfabeto.

## Qué no hace

- **No detecta si un texto lo escribió una IA.** Probé un modelo abierto y marcó como IA los
  30 textos humanos en español de la prueba, así que no se incluye.
- No rastrea toda la web ni las bases de tesis que usa Compilatio.
- No predice el resultado de Compilatio ni certifica que un texto sea humano.
- No reescribe ni altera el texto para evadir detectores.

## Tus datos
Todo queda en `datos/`. `datos/historial/` guarda versiones fechadas (una cada 2 minutos
como máximo): consérvalas, sirven para demostrar cómo escribiste la tesis.

## Antes de entregar
Confirma con tu universidad el formato de portada y encabezado, y si aún exige APA 6
(la edición vigente es la 7). Los títulos 3-5 quedan en línea propia, no seguidos del párrafo.
