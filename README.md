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

1. Pulsa «Plantilla de tesis» y escribe tus secciones.
2. Registra tus libros y artículos en «Referencias» e inserta las citas.
3. Carga en «Fuentes para comparar» los PDF, Word o TXT que consultaste.
4. Pulsa «Revisar»: rojo es sin atribuir, amarillo cita incompleta, verde correcta, azul paráfrasis.
5. «Exportar Word» genera la tesis en `.docx`.

## Qué hace
- Editor con estilos APA 6 (títulos 1-5, cita en bloque, portada, listas, saltos de página).
- Referencias (libro, artículo, web, tesis) e inserción de citas en el texto.
- Revisión de coincidencias literales (5 palabras seguidas) contra las fuentes que cargues,
  separando lo bien citado de lo que falta atribuir.
- Avisos APA: citas sin referencia, referencias sin citar, citas textuales sin página, 40+ palabras.
- Exportación a Word: carta, márgenes 2,54 cm, Times New Roman 12, doble espacio, número de página.
- Paráfrasis y traducciones.
  El parecido es orientativo: revisa cada caso.
- Señales de redacción tipo IA: frases hechas, ritmo uniforme, restos de asistente.
  Son reglas de estilo sin validación, **no un detector**.
- Texto alterado: caracteres invisibles o letras de otro alfabeto.
- Informe de revisión descargable.

## Qué no hace
- No compara automáticamente con internet (solo búsqueda manual, frase por frase).
- No predice el resultado de Compilatio ni certifica que un texto sea humano.
- No reescribe ni altera el texto para evadir detectores.

## Tus datos
Todo queda en `datos/`. `datos/historial/` guarda versiones fechadas (una cada 2 minutos
como máximo): consérvalas, sirven para demostrar cómo escribiste la tesis.

## Antes de entregar
Confirma con tu universidad el formato de portada y encabezado, y si aún exige APA 6
(la edición vigente es la 7). Los títulos 3-5 quedan en línea propia, no seguidos del párrafo.
