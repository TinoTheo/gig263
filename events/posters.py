"""Poster renditions: 4:5 JPEG crops made with Pillow when a poster is saved.

Renditions sit next to the original with a suffix, e.g.
posters/2026/12/afro.png -> posters/2026/12/afro__thumb.jpg, so no extra
database fields are needed. Small phones on patchy data get the thumbnail;
the event page and WhatsApp preview get the large one (well under 300 KB).
"""

import io
import os

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image, ImageOps

SIZES = {"thumb": (176, 220), "large": (800, 1000)}  # 4:5; thumb is 2x the 88px row image


def rendition_name(poster_name: str, size: str) -> str:
    base, _ = os.path.splitext(poster_name)
    return f"{base}__{size}.jpg"


def make_renditions(poster_name: str) -> None:
    with default_storage.open(poster_name, "rb") as fh:
        img = Image.open(fh)
        img = ImageOps.exif_transpose(img).convert("RGB")
    for size, box in SIZES.items():
        out = ImageOps.fit(img, box, method=Image.Resampling.LANCZOS, centering=(0.5, 0.4))
        buf = io.BytesIO()
        out.save(buf, "JPEG", quality=80, optimize=True, progressive=True)
        name = rendition_name(poster_name, size)
        if default_storage.exists(name):
            default_storage.delete(name)
        default_storage.save(name, ContentFile(buf.getvalue()))


def rendition_url(poster, size: str) -> str:
    """URL of a rendition, falling back to the original if it is missing."""
    if not poster:
        return ""
    name = rendition_name(poster.name, size)
    return default_storage.url(name) if default_storage.exists(name) else poster.url


def delete_renditions(poster_name: str) -> None:
    for size in SIZES:
        name = rendition_name(poster_name, size)
        if default_storage.exists(name):
            default_storage.delete(name)
