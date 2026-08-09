"""Extract text from CV files with accuracy-first strategy.

Priority:
1. Native digital text (PDF text layer / DOCX) — most accurate
2. OCR only when little/no text is available (scanned PDF pages / images)
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field


@dataclass
class TextExtraction:
    text: str
    method: str  # pdf_text | docx | ocr_image | ocr_pdf | empty
    warnings: list[str] = field(default_factory=list)
    page_count: int | None = None
    char_count: int = 0


MIN_USEFUL_CHARS = 80
MAX_OCR_PAGES = 8


def _clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


def extract_from_pdf(data: bytes) -> TextExtraction:
    warnings: list[str] = []
    try:
        import pymupdf
    except ImportError:
        return TextExtraction(
            text="",
            method="empty",
            warnings=["PyMuPDF not installed; cannot read PDF"],
        )

    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        return TextExtraction(
            text="",
            method="empty",
            warnings=[f"Could not open PDF: {exc}"],
        )

    parts: list[str] = []
    try:
        for page in doc:
            parts.append(page.get_text("text") or "")
        native = _clean("\n".join(parts))
        page_count = doc.page_count
    except Exception as exc:  # noqa: BLE001
        doc.close()
        return TextExtraction(
            text="",
            method="empty",
            warnings=[f"PDF text extraction failed: {exc}"],
        )

    if len(native) >= MIN_USEFUL_CHARS:
        doc.close()
        return TextExtraction(
            text=native,
            method="pdf_text",
            page_count=page_count,
            char_count=len(native),
            warnings=warnings,
        )

    warnings.append(
        "Little/no selectable text in PDF — attempting OCR on rendered pages"
    )
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        doc.close()
        return TextExtraction(
            text=native,
            method="pdf_text" if native else "empty",
            page_count=page_count,
            char_count=len(native),
            warnings=warnings
            + [
                "OCR libraries unavailable (Pillow/pytesseract). "
                "Install Tesseract OCR for scanned PDFs."
            ],
        )

    ocr_parts: list[str] = []
    pages_to_ocr = min(page_count, MAX_OCR_PAGES)
    if page_count > MAX_OCR_PAGES:
        warnings.append(
            f"OCR limited to first {MAX_OCR_PAGES} of {page_count} pages for speed"
        )

    for i in range(pages_to_ocr):
        page = doc[i]
        pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
        img = Image.open(io.BytesIO(pix.tobytes("png")))
        try:
            page_text = pytesseract.image_to_string(img)
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"OCR failed on page {i + 1}: {exc}")
            page_text = ""
        ocr_parts.append(page_text)

    doc.close()
    ocr_text = _clean("\n".join(ocr_parts))
    best = ocr_text if len(ocr_text) > len(native) else native
    method = "ocr_pdf" if len(ocr_text) > len(native) else ("pdf_text" if best else "empty")
    if method == "ocr_pdf":
        warnings.append(
            "OCR used — please review extracted fields carefully before saving"
        )
    if not best:
        warnings.append(
            "No text could be extracted. Re-export as text PDF/DOCX or install Tesseract."
        )
    return TextExtraction(
        text=best,
        method=method,
        page_count=page_count,
        char_count=len(best),
        warnings=warnings,
    )


def extract_from_docx(data: bytes) -> TextExtraction:
    try:
        from docx import Document
    except ImportError:
        return TextExtraction(
            text="",
            method="empty",
            warnings=["python-docx not installed"],
        )
    try:
        document = Document(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        return TextExtraction(
            text="",
            method="empty",
            warnings=[f"Could not read DOCX: {exc}"],
        )

    parts = [p.text for p in document.paragraphs if p.text and p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    # Headers / footers often hold contact lines; include lightly
    try:
        for section in document.sections:
            for hdr in (section.header, section.footer):
                for p in hdr.paragraphs:
                    if p.text and p.text.strip():
                        parts.append(p.text.strip())
    except Exception:  # noqa: BLE001
        pass

    text = _clean("\n".join(parts))
    return TextExtraction(
        text=text,
        method="docx",
        char_count=len(text),
        warnings=[] if text else ["DOCX contained no readable text"],
    )


def extract_from_image(data: bytes, filename: str = "") -> TextExtraction:
    warnings: list[str] = []
    try:
        from PIL import Image, ImageOps, ImageFilter
        import pytesseract
    except ImportError:
        return TextExtraction(
            text="",
            method="empty",
            warnings=[
                "OCR requires Pillow + pytesseract and system Tesseract OCR"
            ],
        )

    try:
        img = Image.open(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        return TextExtraction(
            text="",
            method="empty",
            warnings=[f"Could not open image: {exc}"],
        )

    img = ImageOps.exif_transpose(img)
    img = img.convert("L")
    img = ImageOps.autocontrast(img)
    img = img.filter(ImageFilter.SHARPEN)

    try:
        text = pytesseract.image_to_string(img, config="--psm 6")
    except Exception as exc:  # noqa: BLE001
        return TextExtraction(
            text="",
            method="empty",
            warnings=[f"OCR failed: {exc}. Is Tesseract installed and on PATH?"],
        )

    text = _clean(text)
    warnings.append(
        "Image OCR used — please review every field before saving to your profile"
    )
    return TextExtraction(
        text=text,
        method="ocr_image",
        char_count=len(text),
        warnings=warnings,
    )


def _guess_kind(filename: str, content_type: str = "") -> str:
    name = (filename or "").lower()
    mime = (content_type or "").lower().split(";")[0].strip()
    if name.endswith(".pdf") or mime == "application/pdf":
        return "pdf"
    if name.endswith(".docx") or mime in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        return "docx"
    if name.endswith(".doc") or mime == "application/msword":
        return "doc"
    if name.endswith((".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")) or mime.startswith(
        "image/"
    ):
        return "image"
    return "unknown"


def extract_text(
    filename: str, data: bytes, content_type: str = ""
) -> TextExtraction:
    kind = _guess_kind(filename, content_type)
    if kind == "pdf":
        return extract_from_pdf(data)
    if kind == "docx":
        return extract_from_docx(data)
    if kind == "doc":
        return TextExtraction(
            text="",
            method="empty",
            warnings=[
                "Legacy .doc is not supported. Please upload PDF or .docx"
            ],
        )
    if kind == "image":
        return extract_from_image(data, filename)
    return TextExtraction(
        text="",
        method="empty",
        warnings=[f"Unsupported file type: {filename or content_type or 'unknown'}"],
    )
