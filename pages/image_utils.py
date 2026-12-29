import os
from io import BytesIO
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

RASTER_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.webp', '.bmp'}


def optimize_image_field(field_file, max_dimension: int, output_format: str = 'WEBP'):
    """Resize and compress raster image fields in-place before committing to storage."""
    if not field_file or getattr(field_file, '_committed', True):
        return

    name = field_file.name or ''
    stem, ext = os.path.splitext(name)
    if ext.lower() not in RASTER_EXTENSIONS:
        return

    try:
        field_file.seek(0)
        with Image.open(field_file) as img:
            img = ImageOps.exif_transpose(img)
            if img.mode not in ('RGBA', 'RGB'):
                img = img.convert('RGBA')
            img.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

            buf = BytesIO()
            fmt = output_format.upper()
            if fmt == 'WEBP':
                img.save(buf, format='WEBP', quality=88, method=6)
                new_ext = '.webp'
            else:
                img.save(buf, format='PNG', optimize=True)
                new_ext = '.png'

            new_name = f'{os.path.basename(stem)}{new_ext}'
            field_file.save(new_name, ContentFile(buf.getvalue()), save=False)
    except Exception:
        # Leave original file intact if image cannot be decoded
        try:
            field_file.seek(0)
        except Exception:
            pass
