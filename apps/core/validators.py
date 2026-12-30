import os
from django.conf import settings
from django.core.exceptions import ValidationError


def validate_image_file(file_obj):
    """Validate uploaded image extension and size (OWASP upload protection)."""
    ext = os.path.splitext(file_obj.name)[1].lower()
    allowed = getattr(settings, "ALLOWED_IMAGE_EXTENSIONS", {".jpg", ".jpeg", ".png", ".webp", ".avif"})
    if ext not in allowed:
        raise ValidationError(f"Unsupported image format '{ext}'. Allowed: {', '.join(sorted(allowed))}")
    max_size = 5 * 1024 * 1024  # 5 MB
    if file_obj.size > max_size:
        raise ValidationError("Image file size cannot exceed 5 MB.")


def validate_document_file(file_obj):
    """Validate uploaded document extension and size."""
    ext = os.path.splitext(file_obj.name)[1].lower()
    allowed = getattr(
        settings,
        "ALLOWED_DOCUMENT_EXTENSIONS",
        {".pdf", ".jpg", ".jpeg", ".png", ".webp", ".doc", ".docx", ".xlsx"},
    )
    if ext not in allowed:
        raise ValidationError(f"Unsupported document format '{ext}'. Allowed: {', '.join(sorted(allowed))}")
    max_size = 10 * 1024 * 1024  # 10 MB
    if file_obj.size > max_size:
        raise ValidationError("Document file size cannot exceed 10 MB.")
