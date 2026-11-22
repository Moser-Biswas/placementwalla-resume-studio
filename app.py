import tempfile
from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
import re
import traceback
from typing import List, Optional

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from playwright.async_api import async_playwright
from pydantic import BaseModel

from utils.pdf_builder import render_resume_html
from utils.resume_parser import extract_text_from_file, parse_resume_text
from utils.storage import get_resume_record, init_db, list_generated_resumes, save_generated_resume

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="PlacementWalla Resume Studio", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "had",
    "are", "was", "were", "will", "would", "should", "could", "can", "may",
    "your", "you", "our", "their", "they", "them", "who", "whom", "which",
    "what", "when", "where", "why", "how", "all", "any", "both", "each",
    "few", "more", "most", "other", "some", "such", "no", "nor", "not",
    "only", "own", "same", "so", "than", "too", "very", "just", "into",
    "over", "after", "before", "between", "under", "again", "further",
    "then", "once", "here", "there", "about", "above", "below", "to", "of",
    "in", "on", "at", "by", "as", "an", "be", "is", "it", "or", "if", "we",
    "us", "role", "job", "work", "working", "team", "teams", "experience",
    "years", "year", "candidate", "candidates", "ability", "skills", "skill",
    "strong", "good", "required", "preferred", "including", "using", "based",
    "responsible", "responsibilities", "duties", "knowledge", "understanding",
    "excellent", "join", "seeking", "looking", "company", "organization",
}


class ExpItem(BaseModel):
    title: Optional[str] = ""
    comp: Optional[str] = ""
    dur: Optional[str] = ""
    desc: Optional[str] = ""


class EduItem(BaseModel):
    deg: Optional[str] = ""
    inst: Optional[str] = ""
    yr: Optional[str] = ""


class ProjItem(BaseModel):
    title: Optional[str] = ""
    desc: Optional[str] = ""


class ResumePayload(BaseModel):
    template: str = "classic"
    accent: str = "#15803d"
    name: Optional[str] = "Candidate"
    role: Optional[str] = ""
    phone: Optional[str] = ""
    email: Optional[str] = ""
    city: Optional[str] = ""
    link: Optional[str] = ""
    summary: Optional[str] = ""
    skills: Optional[str] = ""
    extra: Optional[str] = ""
    experience: List[ExpItem] = []
    education: List[EduItem] = []
    projects: List[ProjItem] = []


class AtsCheckPayload(BaseModel):
    jd_text: str
    role: Optional[str] = ""
    summary: Optional[str] = ""
    skills: Optional[str] = ""
    extra: Optional[str] = ""
    experience: List[ExpItem] = []
    education: List[EduItem] = []
    projects: List[ProjItem] = []


def _clean_terms(text: str) -> list[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9+#./\s-]", " ", (text or "").lower())
    tokens = []
    for raw in cleaned.split():
        tok = raw.strip("-./")
        if len(tok) >= 2 and tok not in STOP_WORDS and not tok.isdigit():
            tokens.append(tok)
    return tokens


def _extract_ngrams(tokens: list[str], n: int) -> list[str]:
    phrases = []
    for i in range(len(tokens) - n + 1):
        gram = tokens[i : i + n]
        if all(len(w) >= 2 and w not in STOP_WORDS for w in gram):
            phrase = " ".join(gram)
            if len(phrase) >= 5:
                phrases.append(phrase)
    return phrases


async def html_to_pdf_bytes_async(html_content: str) -> bytes:
    if not html_content or not html_content.strip():
        raise ValueError("Rendered resume HTML is empty.")

    with tempfile.NamedTemporaryFile(mode="w", suffix=".html", encoding="utf-8", delete=True) as tmp:
        tmp.write(html_content)
        tmp.flush()
        file_url = Path(tmp.name).as_uri()

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                channel="chromium",
                args=[
                    "--no-sandbox",
                    "--disable-setuid-sandbox",
                    "--disable-dev-shm-usage",
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                ],
            )
            try:
                page = await browser.new_page(viewport={"width": 794, "height": 1123})
                await page.goto(file_url, wait_until="networkidle")
                await page.evaluate(
                    "async () => { if (document.fonts && document.fonts.ready) await document.fonts.ready; }"
                )
                await page.wait_for_timeout(200)
                pdf_bytes = await page.pdf(
                    format="A4",
                    print_background=True,
                    margin={"top": "10mm", "right": "10mm", "bottom": "10mm", "left": "10mm"},
                )
                if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
                    raise RuntimeError("Chromium produced empty or invalid PDF output.")
                return pdf_bytes
            finally:
                await browser.close()


@app.get("/api/test-pdf")
async def test_pdf():
    sample_html = render_resume_html({
        "name": "Test User",
        "role": "Software Engineer",
        "skills": "Python, FastAPI",
    })
    pdf_bytes = await html_to_pdf_bytes_async(sample_html)
    return Response(content=pdf_bytes, media_type="application/pdf")
@app.post("/api/preview-html", response_class=HTMLResponse)
async def preview_html(payload: ResumePayload):
    try:
        rendered = render_resume_html(payload.model_dump())
        return HTMLResponse(content=rendered, status_code=200)
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Preview failed: {exc}")


@app.post("/api/generate-pdf")
async def generate_pdf(payload: ResumePayload):
    try:
        data = payload.model_dump()
        html = render_resume_html(data)
        print(
            f"PDF_RENDER name={data.get('name')!r} template={data.get('template')!r} html_len={len(html)}"
        )
        pdf_bytes = await html_to_pdf_bytes_async(html)
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", (payload.name or "Resume").strip()) or "Resume"
        record_id = save_generated_resume(data, pdf_bytes, safe_name)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}_Resume.pdf"',
                "X-Resume-Id": str(record_id),
            },
        )
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")


@app.get("/api/resumes")
def get_resumes(limit: int = 50):
    return {"items": list_generated_resumes(limit=limit)}


@app.get("/api/resumes/{record_id}/pdf")
def get_resume_pdf(record_id: int):
    rec = get_resume_record(record_id)
    if not rec or not rec.get("pdf_path"):
        raise HTTPException(status_code=404, detail="Saved PDF not found")
    full_path = BASE_DIR / rec["pdf_path"]
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk")
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", (rec.get("name") or "Resume").strip()) or "Resume"
    return FileResponse(full_path, media_type="application/pdf", filename=f"{safe_name}_Resume.pdf")


@app.get("/api/resumes/{record_id}")
def get_resume(record_id: int):
    rec = get_resume_record(record_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Resume record not found")
    return rec


@app.post("/api/ats-check")
async def ats_check(payload: AtsCheckPayload):
    jd_tokens = _clean_terms(payload.jd_text)
    if not jd_tokens:
        raise HTTPException(status_code=400, detail="Please paste a valid job description first.")

    jd_phrases = _extract_ngrams(jd_tokens, 2) + _extract_ngrams(jd_tokens, 3)
    phrase_counts = Counter(jd_phrases)
    top_phrases = [p for p, c in phrase_counts.most_common(12) if c >= 1]

    word_counts = Counter(jd_tokens)
    top_words = [w for w, _ in word_counts.most_common(25)]

    target_terms: list[str] = []
    for term in top_phrases + top_words:
        if term not in target_terms:
            target_terms.append(term)
        if len(target_terms) >= 25:
            break

    resume_parts = [
        payload.role or "",
        payload.summary or "",
        payload.skills or "",
        payload.extra or "",
    ]
    quantified_entries = 0
    total_entries = 0

    for item in payload.experience:
        desc = (item.desc or "").strip()
        resume_parts.extend([item.title or "", item.comp or "", desc])
        if item.title or desc:
            total_entries += 1
            if re.search(r"(\d+\s*%|\b\d+[\d,]*\+?\b)", desc):
                quantified_entries += 1

    for edu in payload.education:
        resume_parts.extend([edu.deg or "", edu.inst or ""])

    for proj in payload.projects:
        desc = (proj.desc or "").strip()
        resume_parts.extend([proj.title or "", desc])
        if proj.title or desc:
            total_entries += 1
            if re.search(r"(\d+\s*%|\b\d+[\d,]*\+?\b)", desc):
                quantified_entries += 1

    resume_blob = re.sub(r"\s+", " ", " ".join(resume_parts).lower())
    resume_tokens = set(_clean_terms(" ".join(resume_parts)))

    matched = []
    missing = []
    for term in target_terms:
        if " " in term:
            found = term in resume_blob
        else:
            found = (term in resume_tokens) or bool(
                re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", resume_blob)
            )
        if found:
            matched.append(term)
        else:
            missing.append(term)

    score = round((len(matched) / len(target_terms)) * 100) if target_terms else 0

    tips = []
    if not (payload.summary or "").strip():
        tips.append("Add a 2–3 line Career Summary tailored to the target role.")
    if not (payload.skills or "").strip():
        tips.append("List core tools and skills in Key Skills for ATS parsing.")
    if total_entries > 0 and quantified_entries == 0:
        tips.append("Add numbers, percentages (%), or volume metrics to your experience/project bullets.")
    if not payload.education:
        tips.append("Add at least one Education entry.")

    return {
        "score": score,
        "matched_count": len(matched),
        "total_checked": len(target_terms),
        "matched": matched,
        "missing": missing[:15],
        "quantified_entries": quantified_entries,
        "total_entries": total_entries,
        "tips": tips,
    }


@app.post("/api/parse-resume")
async def parse_resume_endpoint(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file selected.")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 5 MB).")
    try:
        raw_text = extract_text_from_file(file.filename, content)
        if not raw_text.strip():
            raise HTTPException(status_code=400, detail="Could not extract readable text from this file.")
        return parse_resume_text(raw_text)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Resume parsing failed: {exc}")


@app.get("/")
def studio_ui():
    return FileResponse(STATIC_DIR / "studio.html", media_type="text/html")
