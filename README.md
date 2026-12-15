# Editor de tesis APA 6

Requiere Python 3.10 o superior. Doble clic en `iniciar.bat` (o `python app.py`) y abre http://127.0.0.1:8765.
Para leer fuentes en PDF: `pip install -r requirements.txt`.

## Qué hace
- Editor con estilos APA 6 (títulos 1-5, cita en bloque, portada, listas, saltos de página).
- Referencias (libro, artículo, web, tesis) e inserción de citas en el texto.
- Revisión de coincidencias literales (5 palabras seguidas) contra las fuentes que cargues,
  separando lo bien citado de lo que falta atribuir.
- Avisos APA: citas sin referencia, referencias sin citar, citas textuales sin página, 40+ palabras.
- Exportación a Word: carta, márgenes 2,54 cm, Times New Roman 12, doble espacio, número de página.
- Paráfrasis y traducciones (opcional: ejecuta una vez `instalar_parafrasis.bat`).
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
