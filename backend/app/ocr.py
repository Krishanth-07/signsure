"""OCR with Tesseract (eng + tam). Never raises: returns (text, warnings)."""
from __future__ import annotations

import io
import logging

log = logging.getLogger("signsure.ocr")


def run_ocr(image_bytes: bytes) -> tuple[str, list[str]]:
    warnings: list[str] = []
    try:
        from PIL import Image, ImageOps
        import pytesseract
    except Exception as e:  # pragma: no cover
        log.warning("OCR libraries missing: %s", e)
        return "", ["ocr_unavailable"]
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = ImageOps.exif_transpose(img).convert("L")
        # small phone photos: upscale so Tesseract can read the letters
        if max(img.size) < 1600:
            scale = 1600 / max(img.size)
            img = img.resize((int(img.width * scale), int(img.height * scale)))
        img = ImageOps.autocontrast(img)
    except Exception as e:
        log.warning("Could not open image: %s", e)
        return "", ["bad_image"]
    try:
        langs = pytesseract.get_languages(config="")
        lang = "eng+tam" if "tam" in langs else "eng"
        text = pytesseract.image_to_string(img, lang=lang, config="--psm 4")
    except Exception as e:
        log.warning("Tesseract failed: %s", e)
        return "", ["ocr_unavailable"]
    return text, warnings
