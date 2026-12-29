"""User-uploaded photos go to Cloudinary; only URLs/IDs are saved in SQLite."""
import io
import logging
from urllib.parse import urlparse, unquote
from django.conf import settings
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

def configure():
    import cloudinary
    parsed = urlparse(settings.CLOUDINARY_URL)
    if parsed.scheme != "cloudinary" or not parsed.hostname or not parsed.username or not parsed.password:
        raise ValueError("Invalid CLOUDINARY_URL")
    cloudinary.config(cloud_name=parsed.hostname, api_key=unquote(parsed.username),
                      api_secret=unquote(parsed.password), secure=True)


def upload_avatar(file):
    if not settings.CLOUDINARY_URL:
        raise ValueError("Photo uploads are not configured.")
    import cloudinary
    import cloudinary.uploader
    configure()
    # Re-encode as a small raster image and remove metadata. No originals on disk.
    file.seek(0)
    with Image.open(file) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((512, 512))
        output = io.BytesIO()
        image.save(output, format="JPEG", quality=85)
    output.seek(0)
    result = cloudinary.uploader.upload(output, resource_type="image", folder="skillswap/avatars", timeout=15)
    url = result["secure_url"]
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "res.cloudinary.com":
        raise ValueError("Unexpected image URL")
    return url, result["public_id"]

def remove_avatar(public_id):
    if public_id and settings.CLOUDINARY_URL:
        try:
            import cloudinary
            import cloudinary.uploader
            configure()
            cloudinary.uploader.destroy(public_id, resource_type="image", invalidate=True, timeout=15)
        except Exception:
            logger.warning("Cloudinary cleanup failed for a replaced image.")
