from collections import Counter
from contextlib import asynccontextmanager
import base64
import json
import os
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
import requests

from utils.pdf_builder import render_resume_html
from utils.resume_parser import extract_text_from_file, parse_resume_text
from utils.storage import init_db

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


class ApplicationScoreRequest(BaseModel):
    jobTitle: str = ""
    jobDescription: str = ""
    jobLocation: str = ""
    jobExperience: str = ""
    screeningQuestion: str = ""
    candidateName: str = ""
    candidateCity: str = ""
    candidateQualification: str = ""
    candidateExperience: str = ""
    candidateSkills: List[str] = []
    screeningAnswer: str = ""
    coverPitch: str = ""


class TailorWorkItem(BaseModel):
    company: str = ""
    jobTitle: str = ""
    duration: str = ""
    rolesResponsibilities: str = ""


class TailorEduItem(BaseModel):
    degree: str = ""
    institution: str = ""
    specialization: str = ""
    passingYear: str = ""


class TailorProofItem(BaseModel):
    title: str = ""
    url: str = ""
    description: str = ""


class TailorResumeRequest(BaseModel):
    jobTitle: str = ""
    jobCompany: str = ""
    jobLocation: str = ""
    jobDescription: str = ""
    candidateName: str = "Candidate"
    candidatePhone: str = ""
    candidateEmail: str = ""
    candidateCity: str = ""
    candidateQualification: str = ""
    candidateExperience: str = ""
    candidatePreferredRoles: str = ""
    candidateSkills: List[str] = []
    workExperiences: List[TailorWorkItem] = []
    educationHistory: List[TailorEduItem] = []
    proofOfWork: List[TailorProofItem] = []
    template: str = "classic"
    accent: str = "#0d47a1"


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


def _fallback_score(req: ApplicationScoreRequest) -> dict:
    jd_text = f"{req.jobTitle} {req.jobDescription} {req.jobExperience}".lower()
    matched = [
        s.strip()
        for s in req.candidateSkills
        if s and s.strip() and s.strip().lower() in jd_text
    ]

    score = 52 + min(30, len(matched) * 10)
    if (
        req.candidateCity
        and req.jobLocation
        and req.candidateCity.strip().lower() in req.jobLocation.strip().lower()
    ):
        score += 10
    if req.screeningQuestion.strip() and req.screeningAnswer.strip():
        score += 6
    score = max(20, min(96, score))

    skills_part = (
        f"Matches skills: {', '.join(matched[:3])}."
        if matched
        else "General profile match."
    )
    summary = (
        f"{req.candidateExperience or 'Fresher'} candidate "
        f"({req.candidateQualification or 'Graduate'}) in "
        f"{req.candidateCity or 'India'}. {skills_part}"
    )

    flags: list[str] = []
    if req.screeningQuestion.strip() and not req.screeningAnswer.strip():
        flags.append("No screening answer provided")

    return {
        "aiMatchScore": score,
        "aiSummary": summary[:220],
        "aiFlags": flags,
    }


def _fallback_tailor(req: TailorResumeRequest) -> dict:
    jd_lower = f"{req.jobTitle} {req.jobDescription}".lower()
    matched_skills = [
        s.strip()
        for s in req.candidateSkills
        if s and s.strip() and s.strip().lower() in jd_lower
    ]
    other_skills = [
        s.strip()
        for s in req.candidateSkills
        if s and s.strip() and s not in matched_skills
    ]
    ordered_skills = matched_skills + other_skills

    exp_label = req.candidateExperience.strip() or "Motivated"
    qual_label = req.candidateQualification.strip() or "graduate"
    city_label = f" based in {req.candidateCity.strip()}" if req.candidateCity.strip() else ""
    target_role = req.jobTitle.strip() or req.candidatePreferredRoles.strip() or "the target role"
    top_skill_str = (
        f" Skilled in {', '.join(ordered_skills[:5])}."
        if ordered_skills
        else ""
    )

    summary = (
        f"{exp_label} {qual_label} professional{city_label} applying for {target_role}"
        f"{f' at {req.jobCompany.strip()}' if req.jobCompany.strip() else ''}.{top_skill_str}"
    )

    experiences = [
        {
            "title": w.jobTitle,
            "comp": w.company,
            "dur": w.duration,
            "desc": w.rolesResponsibilities,
        }
        for w in req.workExperiences
        if w.jobTitle.strip() or w.company.strip() or w.rolesResponsibilities.strip()
    ]

    highlights = []
    if matched_skills:
        highlights.append(f"Prioritized {len(matched_skills)} JD-matching skill(s)")
    highlights.append("Aligned career summary to target job title")

    return {
        "summary": summary[:450],
        "skills": ", ".join(ordered_skills),
        "experience": experiences,
        "highlights": highlights,
    }


def _fallback_voice_review() -> dict:
    return {
        "transcript": "Audio recorded clearly. Configure GEMINI_API_KEY on the server for live multi-language transcription.",
        "tips": [
            "Open with your current role, years of experience, and location in the first 10 seconds.",
            "Mention 1 concrete metric or achievement (e.g., daily orders handled, inventory accuracy).",
            "End clearly by confirming shift flexibility and immediate availability.",
        ],
        "overallFeedback": "Good effort! Keep a steady pace and highlight practical work experience.",
    }


async def html_to_pdf_bytes_async(html_content: str) -> bytes:
    if not html_content or not html_content.strip():
        raise ValueError("Rendered resume HTML is empty.")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        try:
            page = await browser.new_page(viewport={"width": 794, "height": 1123})
            await page.set_content(html_content, wait_until="load")
            await page.evaluate(
                "async () => { if (document.fonts && document.fonts.ready) await document.fonts.ready; }"
            )
            await page.wait_for_timeout(150)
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
        pdf_bytes = await html_to_pdf_bytes_async(html)
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", (payload.name or "Resume").strip()) or "Resume"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="{safe_name}_Resume.pdf"',
            },
        )
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"PDF generation failed: {exc}")


@app.get("/api/resumes")
def get_resumes(limit: int = 50):
    raise HTTPException(status_code=404, detail="Not found")


@app.get("/api/resumes/{record_id}/pdf")
def get_resume_pdf(record_id: int):
    raise HTTPException(status_code=404, detail="Not found")


@app.get("/api/resumes/{record_id}")
def get_resume(record_id: int):
    raise HTTPException(status_code=404, detail="Not found")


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


@app.post("/api/score-application")
async def score_application(req: ApplicationScoreRequest):
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _fallback_score(req)

    prompt = f"""You are an Indian hiring assistant for PlacementWalla across operations, logistics, retail, MSME, analytics, and corporate roles.
Score this candidate for the opening. Return ONLY valid JSON with exact keys:
- "aiMatchScore": integer from 0 to 100
- "aiSummary": concise 2-sentence digest (max 210 characters) covering relevant experience, location/role alignment, key skills, and screening answer
- "aiFlags": list of 0 to 2 short strings noting gaps (e.g., "Missing screening answer", "City mismatch"), or [] if none.

JOB:
Title: {req.jobTitle}
Location: {req.jobLocation}
Required Experience: {req.jobExperience}
Description: {req.jobDescription[:1200]}
Screening Question: {req.screeningQuestion}

CANDIDATE:
Name: {req.candidateName}
City: {req.candidateCity}
Qualification: {req.candidateQualification}
Experience: {req.candidateExperience}
Skills: {", ".join(req.candidateSkills)}
Screening Answer: {req.screeningAnswer}
Candidate Note: {req.coverPitch}
"""

    try:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={api_key}"
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        resp = requests.post(url, json=payload, timeout=12)
        resp.raise_for_status()

        raw_text = (
            resp.json()
            .get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "{}")
        )
        parsed = json.loads(raw_text)

        score = max(0, min(100, int(parsed.get("aiMatchScore", 65))))
        summary = str(parsed.get("aiSummary", "")).strip()[:240]
        flags = [
            str(f).strip()
            for f in (parsed.get("aiFlags") or [])
            if str(f).strip()
        ][:2]

        if not summary:
            return _fallback_score(req)

        return {
            "aiMatchScore": score,
            "aiSummary": summary,
            "aiFlags": flags,
        }
    except Exception:
        return _fallback_score(req)


@app.post("/api/tailor-resume")
async def tailor_resume(req: TailorResumeRequest):
    tailored = _fallback_tailor(req)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    if api_key and (req.jobTitle.strip() or req.jobDescription.strip()):
        work_json = json.dumps(
            [w.model_dump() for w in req.workExperiences],
            ensure_ascii=False,
        )
        prompt = f"""You are an ATS resume specialist for PlacementWalla (India).
Tailor this candidate's existing profile to the target job WITHOUT fabricating any fake companies, job titles, dates, degrees, or unverified skills.
Return ONLY valid JSON with exact keys:
- "summary": 2-3 sentence ATS-ready career summary (max 380 characters) highlighting real strengths aligned to the target role
- "skills": comma-separated string reordering the candidate's existing skills so JD-relevant skills appear first
- "experience": array of objects with exact keys "title", "comp", "dur", "desc" preserving every real company, job title, and duration while refining "desc" bullets to mirror JD keywords truthfully
- "highlights": array of 2-3 short bullet strings (max 80 chars each) explaining what was tailored.

TARGET JOB:
Title: {req.jobTitle}
Company: {req.jobCompany}
Location: {req.jobLocation}
Description: {req.jobDescription[:1600]}

CANDIDATE REAL DATA:
Name: {req.candidateName}
City: {req.candidateCity}
Qualification: {req.candidateQualification}
Experience Level: {req.candidateExperience}
Preferred Roles: {req.candidatePreferredRoles}
Existing Skills: {", ".join(req.candidateSkills)}
Work History: {work_json}
"""
        try:
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.5-flash:generateContent?key={api_key}"
            )
            payload = {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.25,
                    "responseMimeType": "application/json",
                },
            }
            resp = requests.post(url, json=payload, timeout=15)
            resp.raise_for_status()
            raw_text = (
                resp.json()
                .get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "{}")
            )
            parsed = json.loads(raw_text)

            ai_summary = str(parsed.get("summary", "")).strip()
            ai_skills = str(parsed.get("skills", "")).strip()
            ai_exp_raw = parsed.get("experience")
            ai_highlights = parsed.get("highlights")

            if ai_summary:
                tailored["summary"] = ai_summary[:450]
            if ai_skills:
                tailored["skills"] = ai_skills[:500]
            if isinstance(ai_exp_raw, list) and len(ai_exp_raw) > 0:
                cleaned_exp = []
                for idx, item in enumerate(ai_exp_raw):
                    if not isinstance(item, dict):
                        continue
                    orig = (
                        req.workExperiences[idx]
                        if idx < len(req.workExperiences)
                        else None
                    )
                    cleaned_exp.append({
                        "title": (orig.jobTitle if orig else str(item.get("title", ""))).strip(),
                        "comp": (orig.company if orig else str(item.get("comp", ""))).strip(),
                        "dur": (orig.duration if orig else str(item.get("dur", ""))).strip(),
                        "desc": str(
                            item.get("desc")
                            or (orig.rolesResponsibilities if orig else "")
                        ).strip(),
                    })
                if cleaned_exp:
                    tailored["experience"] = cleaned_exp
            if isinstance(ai_highlights, list):
                cleaned_hl = [str(h).strip() for h in ai_highlights if str(h).strip()][:3]
                if cleaned_hl:
                    tailored["highlights"] = cleaned_hl
        except Exception:
            pass

    education_items = [
        {
            "deg": (
                f"{ed.degree.strip()} ({ed.specialization.strip()})"
                if ed.degree.strip() and ed.specialization.strip()
                else ed.degree.strip()
            ),
            "inst": ed.institution.strip(),
            "yr": ed.passingYear.strip(),
        }
        for ed in req.educationHistory
        if ed.degree.strip() or ed.institution.strip()
    ]

    if not education_items and req.candidateQualification.strip():
        education_items.append({
            "deg": req.candidateQualification.strip(),
            "inst": "",
            "yr": "",
        })

    project_items = [
        {
            "title": p.title.strip(),
            "desc": " — ".join(
                part for part in [p.description.strip(), p.url.strip()] if part
            ),
        }
        for p in req.proofOfWork
        if p.title.strip() or p.description.strip()
    ]

    resume_data = {
        "template": req.template or "classic",
        "accent": req.accent or "#0d47a1",
        "name": req.candidateName.strip() or "Candidate",
        "role": req.jobTitle.strip() or req.candidatePreferredRoles.strip(),
        "phone": req.candidatePhone.strip(),
        "email": req.candidateEmail.strip(),
        "city": req.candidateCity.strip(),
        "link": req.proofOfWork[0].url.strip() if req.proofOfWork and req.proofOfWork[0].url else "",
        "summary": tailored["summary"],
        "skills": tailored["skills"],
        "extra": "",
        "experience": tailored["experience"],
        "education": education_items,
        "projects": project_items,
    }

    try:
        html = render_resume_html(resume_data)
        pdf_bytes = await html_to_pdf_bytes_async(html)
        safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", (req.candidateName or "Candidate").strip()) or "Candidate"
        safe_role = re.sub(r"[^a-zA-Z0-9_-]+", "_", (req.jobTitle or "Tailored").strip())[:28] or "Tailored"
        filename = f"{safe_name}_{safe_role}_Resume.pdf"

        return {
            "pdfBase64": base64.b64encode(pdf_bytes).decode("ascii"),
            "filename": filename,
            "tailoredSummary": tailored["summary"],
            "tailoredSkills": tailored["skills"],
            "highlights": tailored["highlights"],
        }
    except Exception as exc:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Tailored PDF generation failed: {exc}")


@app.post("/api/review-voice-intro")
async def review_voice_intro(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No audio file provided.")

    audio_bytes = await file.read()
    if len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Audio file too large (max 10 MB).")

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return _fallback_voice_review()

    ext = Path(file.filename).suffix.lower()
    mime_map = {
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".aac": "audio/aac",
        ".webm": "audio/webm",
    }
    mime_type = mime_map.get(ext, file.content_type or "audio/mp4")
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii")

    prompt = """You are an Indian HR interview coach on PlacementWalla helping operations, retail, logistics, BFSI, and MSME candidates.
Listen to this candidate's 30–60 second voice introduction (they may speak in English, Hindi, Bengali, or Hinglish).
Return ONLY valid JSON with exact keys:
- "transcript": clean, accurate English translation/transcript of what the candidate said (max 450 chars)
- "tips": array of up to 3 short, actionable coaching tips (max 95 chars each) on clarity, pace, structure, and confidence
- "overallFeedback": 1 encouraging summary sentence (max 140 chars).
"""

    try:
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"gemini-2.5-flash:generateContent?key={api_key}"
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {
                            "inline_data": {
                                "mime_type": mime_type,
                                "data": audio_b64,
                            }
                        },
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.25,
                "responseMimeType": "application/json",
            },
        }
        resp = requests.post(url, json=payload, timeout=25)
        resp.raise_for_status()

        raw_text = (
            resp.json()
            .get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "{}")
        )
        parsed = json.loads(raw_text)

        transcript = str(parsed.get("transcript", "")).strip()[:500]
        tips = [
            str(t).strip()[:120]
            for t in (parsed.get("tips") or [])
            if str(t).strip()
        ][:3]
        overall = str(parsed.get("overallFeedback", "")).strip()[:180]

        if not transcript or not tips:
            return _fallback_voice_review()

        return {
            "transcript": transcript,
            "tips": tips,
            "overallFeedback": overall or "Clear introduction—ready to attach to your profile!",
        }
    except Exception:
        return _fallback_voice_review()


@app.get("/")
def studio_ui():
    return FileResponse(STATIC_DIR / "studio.html", media_type="text/html")
