from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_SOURCE_BYTES = 5 * 1024 * 1024
MAX_SOURCE_PIXELS = 16_000_000


def normalize_community_photo(upload: UploadFile) -> bytes:
    data = upload.file.read(MAX_SOURCE_BYTES + 1)
    if not data or len(data) > MAX_SOURCE_BYTES:
        raise HTTPException(422, "Choose a photo up to 5 MB.")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            if source.width * source.height > MAX_SOURCE_PIXELS:
                raise HTTPException(422, "Choose a photo with at most 16 megapixels.")
            if getattr(source, "is_animated", False):
                raise HTTPException(422, "Choose a still photo.")
            source.verify()
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as source:
            image = ImageOps.exif_transpose(source)
            image.thumbnail((1200, 1200), Image.Resampling.LANCZOS)
            rgba = image.convert("RGBA")
            clean = Image.new("RGB", rgba.size, "white")
            clean.paste(rgba, mask=rgba.getchannel("A"))
            result = BytesIO()
            clean.save(result, format="JPEG", quality=85, optimize=True)
            return result.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as error:
        raise HTTPException(422, "Choose a valid JPEG, PNG, or WebP photo.") from error
