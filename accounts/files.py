"""Checks on uploaded files. The type comes from the content, never from the name."""

from django.conf import settings
from django.utils.translation import gettext as _
from PIL import Image

from config.errors import Problem

IMAGE_TYPES = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


def check_size(upload):
    if upload.size > settings.MAX_UPLOAD_BYTES:
        raise Problem("file_too_large", _("The file is too large."))
    if not upload.size:
        raise Problem("bad_file", _("The file is empty."))


def check_image(upload):
    """Return the content type and an opened copy of a usable picture."""
    check_size(upload)
    try:
        with Image.open(upload, formats=list(IMAGE_TYPES)) as image:
            content_type, (width, height) = IMAGE_TYPES[image.format], image.size
            if width * height > settings.MAX_PHOTO_PIXELS:
                raise ValueError("too many pixels")
            image.load()
            picture = image.copy()
            picture.info = {}
            orientation = image.getexif().get(0x0112, 1)
    except Exception:  # Pillow raises many kinds of error on damaged files
        raise Problem("bad_file", _("This is not a usable JPEG, PNG or WebP picture."))
    finally:
        upload.seek(0)
    return content_type, upright(picture, orientation)


def upright(picture, orientation):
    turn = {
        2: Image.Transpose.FLIP_LEFT_RIGHT, 3: Image.Transpose.ROTATE_180, 4: Image.Transpose.FLIP_TOP_BOTTOM,
        5: Image.Transpose.TRANSPOSE, 6: Image.Transpose.ROTATE_270, 7: Image.Transpose.TRANSVERSE,
        8: Image.Transpose.ROTATE_90,
    }.get(orientation)
    return picture.transpose(turn) if turn is not None else picture


def check_document(upload):
    check_size(upload)
    head = upload.read(5)
    upload.seek(0)
    if head == b"%PDF-":
        return "application/pdf"
    return check_image(upload)[0]
