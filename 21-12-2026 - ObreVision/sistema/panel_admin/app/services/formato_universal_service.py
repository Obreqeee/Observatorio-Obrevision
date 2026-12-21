"""Formato Universal ObreVision V1.

Una foto se considera adaptada SOLO si contiene una marca EXIF interna,
usa JPEG, cumple la resolucion exacta y no excede el peso permitido.

Esta identificacion es una comprobacion de integridad de flujo, NO una firma
criptografica ni un control antimanipulacion frente a atacantes.
No depende de internet ni modifica MySQL.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps, UnidentifiedImageError

VERSION = 1
MARCA = "OBREVISION_UNIVERSAL"
EXIF_USER_COMMENT = 37510
CABECERA_EXIF = b"ASCII\x00\x00\x00"

# Perfil unico utilizado en adaptacion y validacion. Editar estos valores
# implica una nueva version de formato y una migracion de ficheros previa.
PERFILES = {
    "ficha": {"ancho_px": 1024, "alto_px": 768, "max_kb": 420, "etiqueta": "Fotografía"},
    "icono": {"ancho_px": 512, "alto_px": 512, "max_kb": 180, "etiqueta": "Ícono"},
}

# Limite preventivo en imagenes originales para evitar entradas gigantes.
PIXELES_ORIGEN_MAXIMOS = 50_000_000


class FormatoUniversalError(ValueError):
    """La imagen original o adaptada no satisface el formato universal."""


def obtener_perfil(tipo_imagen: str) -> dict:
    if tipo_imagen not in PERFILES:
        raise FormatoUniversalError("Tipo no admitido: selecciona 'ficha' o 'icono'.")
    return dict(PERFILES[tipo_imagen])


def _marca(tipo: str) -> str:
    p = obtener_perfil(tipo)
    return f"{MARCA}|{VERSION}|{tipo}|{p['ancho_px']}x{p['alto_px']}|JPEG"


def _leer_marca(img: Image.Image) -> str:
    valor = img.getexif().get(EXIF_USER_COMMENT)
    if isinstance(valor, bytes):
        if valor.startswith(CABECERA_EXIF):
            valor = valor[len(CABECERA_EXIF):]
        try:
            return valor.decode("ascii", errors="strict").rstrip("\x00")
        except UnicodeError:
            return ""
    if isinstance(valor, str):
        return valor
    return ""


def verificar_archivo_adaptado(
    ruta: str | Path,
    tipo_esperado: str | None = None,
    incluir_bytes: bool = False,
) -> dict:
    """Verifica formato, marca interna, perfil y tamaño, sin reoptimizar.

    El tipo se lee del contenido del JPEG, nunca de su nombre de archivo.
    Retorna metadatos, y 'bytes' solamente si incluir_bytes=True.
    """
    ruta = Path(ruta)
    if tipo_esperado is not None:
        obtener_perfil(tipo_esperado)
    if ruta.suffix.lower() not in (".jpg", ".jpeg"):
        raise FormatoUniversalError("El archivo adaptado debe tener extensión .jpg o .jpeg.")
    try:
        tamanio = ruta.stat().st_size
    except OSError as exc:
        raise FormatoUniversalError(f"No se puede leer el archivo: {exc}") from exc
    if tamanio == 0 or tamanio > max(p["max_kb"] for p in PERFILES.values()) * 1024:
        raise FormatoUniversalError("El archivo está vacío o supera el peso máximo universal.")

    try:
        with Image.open(ruta) as img:
            if img.format != "JPEG":
                raise FormatoUniversalError("El contenido no es JPEG válido para ObreVision.")
            identificador = _leer_marca(img)
            partes = identificador.split("|")
            if len(partes) != 5 or partes[0] != MARCA or partes[1] != str(VERSION):
                raise FormatoUniversalError(
                    "Archivo sin marca válida del Formato Universal V1. "
                    "Pásalo primero por 'Adaptar Formato de Imágenes'."
                )
            tipo = partes[2]
            if tipo not in PERFILES:
                raise FormatoUniversalError("El tipo de la marca interna no es válido.")
            if tipo_esperado and tipo != tipo_esperado:
                raise FormatoUniversalError(
                    f"Este archivo fue adaptado como '{tipo}', pero el espacio requiere "
                    f"'{tipo_esperado}'. Vuelve al adaptador y selecciona el tipo correcto."
                )
            p = obtener_perfil(tipo)
            if identificador != _marca(tipo) or img.size != (p["ancho_px"], p["alto_px"]):
                raise FormatoUniversalError("Marca o resolución incompatibles con el Formato Universal V1.")
            if tamanio > p["max_kb"] * 1024:
                raise FormatoUniversalError(f"Archivo supera el límite de {p['max_kb']} KB para {tipo}.")
            # Forzar decodificacion: no dar por valido un JPEG truncado con EXIF.
            img.load()
            ancho, alto = img.size
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise FormatoUniversalError(f"El archivo JPEG está dañado o no puede abrirse: {exc}") from exc

    resultado = {
        "tipo_imagen": tipo,
        "version_formato": VERSION,
        "tipo_mime": "image/jpeg",
        "ancho_px": ancho,
        "alto_px": alto,
        "peso_kb": (tamanio + 1023) // 1024,
        "peso_bytes": tamanio,
        "ruta_destino": str(ruta),
    }
    if incluir_bytes:
        try:
            resultado["bytes"] = ruta.read_bytes()
        except OSError as exc:
            raise FormatoUniversalError(f"No se pudieron leer los bytes: {exc}") from exc
    return resultado


def _crear_lienzo(origen: Image.Image, ancho: int, alto: int) -> Image.Image:
    """Escalar sin recorte ni deformacion; centrar con bordes blancos.

    Normaliza transparencia sobre blanco, pues JPEG no admite alfa.
    """
    original = ImageOps.exif_transpose(origen)
    rgba = original.convert("RGBA")
    fondo = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    fondo.alpha_composite(rgba)
    visible = fondo.convert("RGB")
    reducido = ImageOps.contain(visible, (ancho, alto), method=Image.Resampling.LANCZOS)
    lienzo = Image.new("RGB", (ancho, alto), (255, 255, 255))
    lienzo.paste(reducido, ((ancho - reducido.width) // 2, (alto - reducido.height) // 2))
    return lienzo


def adaptar_imagen_universal(
    ruta_origen: str | Path,
    ruta_destino: str | Path,
    tipo_imagen: str,
) -> dict:
    """Produce una sola imagen JPEG marcada y comprobada; nunca altera el origen."""
    perfil = obtener_perfil(tipo_imagen)
    origen = Path(ruta_origen)
    destino = Path(ruta_destino)
    if origen.resolve() == destino.resolve():
        raise FormatoUniversalError("La salida debe ser distinta del archivo original.")
    if destino.suffix.lower() not in (".jpg", ".jpeg"):
        destino = destino.with_suffix(".jpg")
    if origen.resolve() == destino.resolve():
        raise FormatoUniversalError("La salida JPEG debe ser distinta del archivo original.")

    try:
        with Image.open(origen) as src:
            if src.width * src.height > PIXELES_ORIGEN_MAXIMOS:
                raise FormatoUniversalError("La imagen original supera 50 megapíxeles.")
            src.load()
            lienzo = _crear_lienzo(src, perfil["ancho_px"], perfil["alto_px"])
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise FormatoUniversalError(f"No se pudo abrir la imagen original: {exc}") from exc

    exif = Image.Exif()
    exif[EXIF_USER_COMMENT] = CABECERA_EXIF + _marca(tipo_imagen).encode("ascii")
    exif[305] = "ObreVision - Formato Universal V1"
    contenido = None
    # Ajustar calidad, manteniendo el lienzo de resolucion exacta.
    for calidad in (90, 85, 80, 75, 70, 65, 60, 55, 50, 45, 40, 35):
        buffer = BytesIO()
        lienzo.save(buffer, format="JPEG", quality=calidad, optimize=True,
                     subsampling=0 if tipo_imagen == "icono" else 2, exif=exif)
        candidatos = buffer.getvalue()
        if len(candidatos) <= perfil["max_kb"] * 1024:
            contenido = candidatos
            break
    if contenido is None:
        raise FormatoUniversalError(
            f"No fue posible mantener la resolución exacta dentro de "
            f"{perfil['max_kb']} KB. Selecciona una imagen menos compleja."
        )

    # Escribir a un temporal y validar antes del reemplazo definitivo.
    # Si hay un error no se pierde un archivo adaptado previo.
    temporal = None
    try:
        with NamedTemporaryFile(
            mode="wb", dir=destino.parent, prefix=".obv_universal_",
            suffix=".jpg", delete=False,
        ) as archivo:
            temporal = Path(archivo.name)
            archivo.write(contenido)
        verificar_archivo_adaptado(temporal, tipo_esperado=tipo_imagen)
        temporal.replace(destino)
        temporal = None
        return verificar_archivo_adaptado(destino, tipo_esperado=tipo_imagen)
    finally:
        if temporal is not None:
            temporal.unlink(missing_ok=True)



__all__ = [
    "FormatoUniversalError", "PERFILES", "obtener_perfil",
    "adaptar_imagen_universal", "verificar_archivo_adaptado",
]
