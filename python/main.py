"""Python FastAPI backend — scrape, extract, match, CV parse."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from cv.parse_profile import parse_cv_text
from cv.text_extract import extract_text
from extraction.requirements import extract_requirements
from matching.engine import match_profile_to_vacancy
from matching.models import (
    BatchMatchRequest,
    ExtractRequest,
    MatchRequest,
    ScrapeRequest,
)
from scraper.vacancies import scrape_vacancies

app = FastAPI(
    title="Institution Intelligence — Python Backend",
    version="1.1.0",
    description="Scraping, vacancy requirement extraction, qualification matching, CV parsing.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_CV_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/tiff",
    "image/bmp",
}
MAX_CV_BYTES = 12 * 1024 * 1024


@app.get("/health")
def health():
    return {"status": "ok", "service": "python-backend"}


@app.post("/scrape")
def scrape(req: ScrapeRequest):
    return scrape_vacancies(
        query=req.query,
        institution_types=req.institution_types,
        institution_sectors=req.institution_sectors,
        locations=req.locations,
        extra_sources=req.extra_sources,
    )


@app.get("/sources")
def list_sources():
    from scraper.sources import load_sources

    return {"count": len(load_sources()), "sources": load_sources()}


@app.post("/extract")
def extract(req: ExtractRequest):
    requirements = extract_requirements(req)
    return {"requirements": requirements.model_dump()}


@app.post("/match")
def match_one(req: MatchRequest):
    result = match_profile_to_vacancy(req.profile, req.vacancy)
    return result.model_dump()


@app.post("/match/batch")
def match_batch(req: BatchMatchRequest):
    results = [match_profile_to_vacancy(req.profile, v) for v in req.vacancies]
    vacancy_by_id = {v.id: v for v in req.vacancies}

    def sort_key(r):
        v = vacancy_by_id.get(r.vacancy_id)
        deadline = (v.deadline or "9999-99-99") if v else "9999-99-99"
        location = (v.location or "") if v else ""
        official = 0 if (v and v.official_source) else 1
        return (-r.score, deadline, location, official)

    results.sort(key=sort_key)
    return {"results": [r.model_dump() for r in results]}


@app.post("/cv/parse")
async def cv_parse(file: UploadFile = File(...)):
    filename = file.filename or "upload.bin"
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(data) > MAX_CV_BYTES:
        raise HTTPException(status_code=400, detail="File too large (max 12MB)")

    content_type = (file.content_type or "").lower()
    lower_name = filename.lower()
    ok_ext = lower_name.endswith(
        (".pdf", ".docx", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp")
    )
    if content_type and content_type not in ALLOWED_CV_TYPES and not ok_ext:
        raise HTTPException(status_code=400, detail=f"Unsupported type: {content_type}")

    extraction = extract_text(filename, data, content_type=content_type)
    if not extraction.text:
        return {
            "ok": False,
            "filename": filename,
            "extraction": {
                "method": extraction.method,
                "char_count": extraction.char_count,
                "page_count": extraction.page_count,
                "warnings": extraction.warnings,
            },
            "raw_text": "",
            "parsed": None,
            "accuracy_tips": [
                "Prefer a text-based PDF or DOCX over a scanned photo.",
                "If scanned, install Tesseract OCR and re-upload a clear, upright image.",
                "You can still fill the profile form manually.",
            ],
        }

    parsed = parse_cv_text(extraction.text)
    return {
        "ok": True,
        "filename": filename,
        "extraction": {
            "method": extraction.method,
            "char_count": extraction.char_count,
            "page_count": extraction.page_count,
            "warnings": extraction.warnings,
        },
        "raw_text": extraction.text[:20000],
        "parsed": parsed,
        "accuracy_tips": [
            "Digital PDF/DOCX text extraction is preferred over OCR.",
            "Always review suggested fields — do not save without checking.",
            "Industry experience is never auto-copied into teaching experience.",
        ],
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
