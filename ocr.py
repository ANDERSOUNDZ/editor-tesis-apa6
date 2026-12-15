"""Lee páginas escaneadas con el OCR que ya trae Windows. Todo en local."""
import asyncio

LADO_MAXIMO = 2500  # píxeles


def _motor():
    from winrt.windows.globalization import Language
    from winrt.windows.media.ocr import OcrEngine
    for idioma in OcrEngine.available_recognizer_languages:
        if idioma.language_tag.lower().startswith("es"):
            return OcrEngine.try_create_from_language(Language(idioma.language_tag))
    return OcrEngine.try_create_from_user_profile_languages()


async def _leer(motor, imagen):
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.storage.streams import DataWriter
    escritor = DataWriter()
    escritor.write_bytes(imagen.convert("RGBA").tobytes("raw", "BGRA"))
    mapa = SoftwareBitmap.create_copy_from_buffer(
        escritor.detach_buffer(), BitmapPixelFormat.BGRA8, imagen.width, imagen.height)
    resultado = await motor.recognize_async(mapa)
    return "\n".join(linea.text for linea in resultado.lines)


def reconocer(datos, paginas):
    """{número de página: texto} de las páginas pedidas. Vacío si no hay OCR disponible."""
    try:
        import pypdfium2
        motor = _motor()
    except Exception:
        return {}
    if motor is None:
        return {}
    textos = {}
    pdf = pypdfium2.PdfDocument(datos)
    try:
        for n in paginas:
            pagina = pdf[n]
            escala = min(3.0, LADO_MAXIMO / max(pagina.get_size()))
            textos[n] = asyncio.run(_leer(motor, pagina.render(scale=escala).to_pil()))
    finally:
        pdf.close()
    return textos
