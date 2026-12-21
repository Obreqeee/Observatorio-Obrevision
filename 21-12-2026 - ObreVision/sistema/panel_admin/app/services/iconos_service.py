"""Política independiente para ICONOS de especies, sin Formato Universal.

Admite imagen raster identificada por Pillow, con tamaño EXACTO 512×512.
Mantiene PNG y su transparencia, así como JPEG y WebP originales.
Otros formatos legibles (BMP, TIFF, GIF, etc.) se guardan como PNG estático.
Las fotografías de ficha continúan en formato universal JPEG con EXIF.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

ANCHO_ICONO = 512
ALTO_ICONO = 512
MAX_BYTES_ICONO = 8 * 1024 * 1024
FORMATOS_DIRECTOS = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}


class IconoInvalido(ValueError):
    pass


def preparar_icono(ruta, incluir_bytes=False):
    """Valida sin marcas EXIF. No altera el archivo de origen."""
    path = Path(ruta)
    try:
        size = path.stat().st_size
    except OSError as exc:
        raise IconoInvalido(f"No se puede leer el archivo: {exc}") from exc
    if not 0 < size <= MAX_BYTES_ICONO:
        raise IconoInvalido("El ícono debe ocupar entre 1 byte y 8 MB.")
    try:
        with Image.open(path) as img:
            if getattr(img, "is_animated", False):
                raise IconoInvalido("Los íconos animados no están admitidos; utiliza un PNG estático.")
            formato = img.format
            if img.size != (ANCHO_ICONO, ALTO_ICONO):
                raise IconoInvalido(
                    f"El ícono debe medir exactamente 512 × 512 píxeles; "
                    f"el archivo seleccionado mide {img.width} × {img.height}."
                )
            img.load()  # Detecta archivos truncados y contenido incorrecto
            if formato in FORMATOS_DIRECTOS:
                mime = FORMATOS_DIRECTOS[formato]
                contenido = path.read_bytes() if incluir_bytes else None
                nombre = path.name
            else:
                # Convertir al vuelo los formatos raster adicionales a PNG,
                # conservando alfa si existe en lugar de aplanarlo sobre blanco.
                rgba = ImageOps.exif_transpose(img).convert("RGBA")
                buffer = BytesIO()
                rgba.save(buffer, format="PNG", optimize=True)
                contenido = buffer.getvalue()
                mime, nombre = "image/png", f"{path.stem}.png"
                if len(contenido) > MAX_BYTES_ICONO:
                    raise IconoInvalido("El PNG convertido supera el límite de 8 MB.")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        if isinstance(exc, IconoInvalido):
            raise
        raise IconoInvalido(f"No se pudo leer la imagen: {exc}") from exc

    tamaño = len(contenido) if contenido is not None else size
    resultado = {
        "tipo_imagen": "icono", "tipo_mime": mime, "nombre_archivo": nombre,
        "ancho_px": ANCHO_ICONO, "alto_px": ALTO_ICONO,
        "peso_kb": (tamaño + 1023) // 1024,
        "peso_bytes": tamaño, "ruta_destino": str(path),
    }
    if incluir_bytes:
        resultado["bytes"] = contenido
    return resultado


def adaptar_icono_512(origen, destino):
    """Crea opcionalmente un PNG 512×512 sin deformar ni perder alfa.

    Los iconos ya preparados de 512×512 pueden subirse DIRECTAMENTE
    al Banco de Imágenes sin pasar por este adaptador.
    """
    from tempfile import NamedTemporaryFile

    ruta_origen, ruta_destino = Path(origen), Path(destino).with_suffix(".png")
    if ruta_origen.resolve() == ruta_destino.resolve():
        raise IconoInvalido("Guarda el resultado con otro nombre para conservar el original.")
    try:
        with Image.open(ruta_origen) as src:
            if src.width * src.height > 50_000_000:
                raise IconoInvalido("La imagen supera los 50 megapíxeles.")
            if getattr(src, "is_animated", False):
                raise IconoInvalido("Selecciona una imagen estática para el ícono.")
            src.load()
            visible = ImageOps.exif_transpose(src).convert("RGBA")
            ajuste = ImageOps.contain(
                visible, (ANCHO_ICONO, ALTO_ICONO), method=Image.Resampling.LANCZOS,
            )
            lienzo = Image.new("RGBA", (ANCHO_ICONO, ALTO_ICONO), (0, 0, 0, 0))
            lienzo.alpha_composite(ajuste, (
                (ANCHO_ICONO - ajuste.width) // 2, (ALTO_ICONO - ajuste.height) // 2,
            ))
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        if isinstance(exc, IconoInvalido):
            raise
        raise IconoInvalido(f"No se pudo adaptar el ícono: {exc}") from exc
    temporal = None
    try:
        with NamedTemporaryFile(prefix=".obv_icono_", suffix=".png", dir=ruta_destino.parent,
                                 delete=False) as archivo:
            temporal = Path(archivo.name)
        lienzo.save(temporal, format="PNG", optimize=True)
        preparar_icono(temporal)
        temporal.replace(ruta_destino)
        temporal = None
        return preparar_icono(ruta_destino)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)
