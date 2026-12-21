"""Normalización de imágenes de entrada. Publicación interna únicamente WebP.
Los formatos heredados permanecen legibles. Sin acceso a red ni escritura del original.
"""
from io import BytesIO
from pathlib import Path
import re
import warnings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_ENTRADA = 6_000_000
MAX_PIXELES = 25_000_000
# lado máximo, calidad inicial, límite de publicación en bytes
PERFILES = {
    'icono': (1536, 95, 2_900_000), 'ficha': (1920, 90, 2_900_000),
    'fondo_categoria': (3840, 90, 2_900_000), 'fondo_general': (3840, 90, 2_900_000),
    'icono_categoria': (512, 95, 2_900_000), 'icono_interfaz': (512, 95, 2_900_000),
    'imagen_juego': (1920, 90, 2_900_000),
}
RASTER = {'PNG','JPEG','WEBP','ICO','BMP','TIFF','GIF','AVIF','HEIF','HEIC'}
SVG_TAGS = {'svg','g','path','rect','circle','ellipse','line','polyline','polygon','defs',
            'linearGradient','radialGradient','stop','clipPath','mask','title','desc'}
SVG_NS = 'http://www.w3.org/2000/svg'


def _svg(raw, max_side):
    # Subconjunto estático deliberado: sin CSS, imágenes incrustadas, fuentes, enlaces,
    # referencias remotas, scripts, filtros, entidades ni expansiones por <use>.
    try:
        from defusedxml.ElementTree import fromstring
        import cairosvg
    except (ImportError, OSError) as exc:
        raise ValueError('SVG requiere CairoSVG y Cairo; instala las dependencias opcionales o usa PNG.') from exc
    if len(raw)>256_000: raise ValueError('SVG demasiado grande; exporta a PNG.')
    from xml.etree.ElementTree import tostring
    root = fromstring(raw, forbid_dtd=True, forbid_entities=True, forbid_external=True)
    if root.tag not in ('svg', '{'+SVG_NS+'}svg'):
        raise ValueError('No es un SVG válido.')
    stack=[(root,0)]
    while stack:
        node, depth=stack.pop()
        if depth>32: raise ValueError('SVG demasiado anidado.')
        stack.extend((child,depth+1) for child in node)
    for index, node in enumerate(root.iter()):
        if index >= 2000 or node.tag.split('}')[-1] not in SVG_TAGS or ('}' in node.tag and not node.tag.startswith('{'+SVG_NS+'}')):
            raise ValueError('SVG demasiado complejo o con elementos no admitidos.')
        for k, v in node.attrib.items():
            key = k.split('}')[-1].lower()
            # Sin estilos CSS ni mecanismos de referencia; se permiten colores y geometría.
            if key.startswith('on') or key in ('href','src','style','base') or '\\' in v or '@' in v or 'url' in v.lower():
                raise ValueError('SVG con estilos o referencias no admitidos; exporta a PNG.')
    view = root.get('viewBox')
    if view:
        nums = [float(s) for s in re.split(r'[\s,]+', view.strip())]
        if len(nums)!=4: raise ValueError('viewBox SVG inválido.')
        w,h = nums[2:]
    else:
        def dim(value):
            if not re.fullmatch(r'\d+(?:\.\d+)?(?:px)?', value or ''):
                raise ValueError('SVG requiere viewBox o dimensiones en píxeles.')
            return float(value.removesuffix('px'))
        w,h = dim(root.get('width')),dim(root.get('height'))
    if not (0 < w <= 100000 and 0 < h <= 100000): raise ValueError('Dimensiones SVG inválidas.')
    scale=min(max_side/max(w,h), 1.0)
    outw,outh=max(1,round(w*scale)),max(1,round(h*scale))
    root.set('width',str(outw));root.set('height',str(outh))
    if not view: root.set('viewBox',f'0 0 {w} {h}')
    # Solo se entrega el árbol comprobado, sin instrucciones de procesamiento XML.
    return cairosvg.svg2png(bytestring=tostring(root),output_width=outw,output_height=outh,unsafe=False)


def normalizar(raw, tipo, nombre='imagen'):
    if tipo not in PERFILES: raise ValueError('Tipo de imagen no admitido.')
    if not raw or len(raw)>MAX_ENTRADA: raise ValueError('Selecciona una imagen de hasta 6 MB.')
    max_side, quality, max_bytes = PERFILES[tipo]
    try:
        # El contenido, no la extensión ni el MIME del navegador, determina el formato.
        if raw.lstrip(b'\xef\xbb\xbf\x00 \r\n\t').startswith(b'<') or raw.startswith((b'\xff\xfe',b'\xfe\xff')):
            raw = _svg(raw,max_side)
        elif len(raw)>=16 and raw[4:8]==b'ftyp' and raw[8:12] in (b'heic',b'heix',b'hevc',b'hevx',b'mif1',b'msf1',b'heim',b'heis',b'hevm',b'hevs'):
            try:
                from pillow_heif import register_heif_opener
                register_heif_opener()
            except (ImportError,OSError) as exc:
                raise ValueError('HEIC/HEIF requiere pillow-heif; instala las dependencias opcionales.') from exc
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as src:
                if src.format not in RASTER: raise ValueError('Formato de imagen no admitido.')
                if src.width*src.height>MAX_PIXELES: raise ValueError('La imagen supera 25 megapíxeles.')
                src.seek(0)  # GIF/TIFF/WebP animado: primera imagen/página.
                src.load()
                im=ImageOps.exif_transpose(src)
                # También preserva transparencia indexada de PNG/GIF.
                im=im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
        im.thumbnail((max_side,max_side),Image.Resampling.LANCZOS)
        for q in range(quality,44,-5):
            output=BytesIO();im.save(output,format='WEBP',quality=q,method=4,alpha_quality=100)
            data=output.getvalue()
            if len(data)<=max_bytes: break
        else: raise ValueError('La imagen optimizada excede el límite de 2,9 MB.')
        with Image.open(BytesIO(data)) as check:
            check.load()
            if check.format!='WEBP' or check.size!=im.size: raise ValueError('No se pudo verificar WebP.')
    except (UnidentifiedImageError, OSError, SyntaxError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError('Imagen dañada, demasiado grande o formato no disponible en esta instalación.') from exc
    stem=Path(str(nombre).replace('\\','/')).stem[:140] or 'imagen'
    return {'bytes':data,'tipo_mime':'image/webp','nombre_archivo':stem+'.webp',
            'ancho_px':im.width,'alto_px':im.height,'peso_bytes':len(data),'peso_kb':(len(data)+1023)//1024}
