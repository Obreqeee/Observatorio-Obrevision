"""Content-addressed thumbnail cache; no dependency on static ID/version maps."""
from hashlib import sha256
from functools import lru_cache
from io import BytesIO
import re
from collections import OrderedDict
from threading import Lock

_cache = OrderedDict()
_lock = Lock()
_LIMIT = 64

def media_url(kind, ident, version, digest=None):
    value = str(digest or '').lower()
    url = f'/api/{kind}/{int(ident)}?v={int(version or 1)}'
    return url + ('&h=' + value if re.fullmatch(r'[0-9a-f]{64}', value) else '')

def image_response(data, mime, *, thumbnail=False, expected_hash=None):
    """Validate hash against the actual bytes before allowing browser caching.

    Cache entries only store the generated WebP, never unbounded originals.
    Non-image resources are passed through unchanged.
    """
    digest = sha256(data).hexdigest()
    if expected_hash is not None and expected_hash != digest:
        # A request raced with publication of a new version. Do not serve or cache
        # new bytes under the old content identity.
        return None
    original = (data, mime)
    if thumbnail and mime in ('image/png','image/jpeg','image/webp'):
        key = (digest, 384)
        with _lock:
            cached = _cache.get(key)
            if cached is not None:
                _cache.move_to_end(key)
        if cached is None:
            try:
                from PIL import Image, ImageOps
                with Image.open(BytesIO(data)) as im:
                    if im.width*im.height > 25_000_000:
                        raise ValueError('oversized source')
                    im = ImageOps.exif_transpose(im)
                    im = im.convert('RGBA' if 'A' in im.getbands() or 'transparency' in im.info else 'RGB')
                    im.thumbnail((384,384), Image.Resampling.LANCZOS)
                    out = BytesIO(); im.save(out, 'WEBP', quality=86, method=3)
                    cached = (out.getvalue(), 'image/webp')
                with _lock:
                    _cache[key] = cached
                    _cache.move_to_end(key)
                    while len(_cache)>_LIMIT: _cache.popitem(last=False)
            except (OSError, ValueError, ImportError):
                cached = original
        original = cached
    return (*original, bool(expected_hash))
