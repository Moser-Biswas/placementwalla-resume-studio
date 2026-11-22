import io
import re
from docx import Document
from pypdf import PdfReader

SECTION_ALIASES = {
    "summary": {"summary", "professional summary", "career objective", "objective", "profile", "about me"},
    "experience": {"experience", "work experience", "employment", "work history", "internships", "internship"},
    "education": {"education", "academic", "academic background", "qualifications", "educational qualification"},
    "projects": {"projects", "academic projects", "key projects", "personal projects", "highlights"},
    "skills": {"skills", "core skills", "technical skills", "key skills", "competencies", "expertise"},
    "extra": {"certifications", "certificates", "languages", "achievements", "awards", "additional"},
}


def extract_text_from_file(filename: str, content: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    if lower.endswith(".docx"):
        doc = Document(io.BytesIO(content))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_vals = [c.text.strip() for c in row.cells if c.text.strip()]
                if row_vals:
                    parts.append(" | ".join(row_vals))
        return "\n".join(parts)
    raise ValueError("Unsupported file format. Please upload a .pdf or .docx file.")


def _detect_section(line: str) -> str | None:
    cleaned = re.sub(r"[:\-–—•|]+$", "", line.strip()).strip().lower()
    if len(cleaned) > 40:
        return None
    for sec, names in SECTION_ALIASES.items():
        if cleaned in names:
            return sec
    return None


def parse_resume_text(raw_text: str) -> dict:
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    full_text = "\n".join(lines)

    # 1. Email, Phone, LinkedIn/Portfolio
    email_match = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", full_text)
    email = email_match.group(0) if email_match else ""

    phone_match = re.search(r"(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}|\+?\d[\d\s\-()]{8,15}\d", full_text)
    phone = phone_match.group(0).strip() if phone_match else ""

    link_match = re.search(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[a-zA-Z0-9_-]+|github\.com/[a-zA-Z0-9_-]+)", full_text, re.I)
    link = link_match.group(0) if link_match else ""

    # 2. Guess Name & Target Role from top non-contact lines
    header_candidates = []
    for ln in lines[:6]:
        if email and email in ln:
            continue
        if phone and phone in ln:
            continue
        if "linkedin.com" in ln.lower() or "http" in ln.lower():
            continue
        if _detect_section(ln):
            break
        header_candidates.append(ln)

    name = header_candidates[0][:60] if len(header_candidates) >= 1 else "Candidate"
    role = header_candidates[1][:80] if len(header_candidates) >= 2 else ""

    # 3. Bucket lines by detected headings
    buckets: dict[str, list[str]] = {
        "summary": [],
        "experience": [],
        "education": [],
        "projects": [],
        "skills": [],
        "extra": [],
    }
    current_sec = None
    for ln in lines[len(header_candidates):]:
        sec = _detect_section(ln)
        if sec:
            current_sec = sec
            continue
        if current_sec:
            buckets[current_sec].append(ln)

    summary = " ".join(buckets["summary"])[:600]

    # 4. Skills (split by commas, bullets, or pipes)
    skills_raw = ", ".join(buckets["skills"])
    skills_items = [
        re.sub(r"^[•\-*▪]+\s*", "", s).strip()
        for s in re.split(r"[,|•;/]+", skills_raw)
        if s.strip()
    ]
    skills = ", ".join(dict.fromkeys(skills_items))[:400]

    # 5. Experience items (split blocks on date ranges or bullet groups)
    experience = []
    if buckets["experience"]:
        date_pat = re.compile(r"(?:20\d{2}|19\d{2})\s*[-–to]+\s*(?:20\d{2}|present|current|till date)", re.I)
        curr = {"title": "", "comp": "", "dur": "", "desc_lines": []}
        for ln in buckets["experience"]:
            m = date_pat.search(ln)
            if m and (curr["title"] or curr["desc_lines"]):
                experience.append({
                    "title": curr["title"] or "Role",
                    "comp": curr["comp"],
                    "dur": curr["dur"],
                    "desc": "\n".join(curr["desc_lines"]),
                })
                curr = {"title": "", "comp": "", "dur": "", "desc_lines": []}
            if not curr["title"]:
                curr["title"] = date_pat.sub("", ln).strip(" |-–")[:80]
                if m:
                    curr["dur"] = m.group(0)
            elif not curr["comp"] and not ln.startswith(("-", "•", "*")):
                curr["comp"] = date_pat.sub("", ln).strip(" |-–")[:80]
                if m and not curr["dur"]:
                    curr["dur"] = m.group(0)
            else:
                if m and not curr["dur"]:
                    curr["dur"] = m.group(0)
                curr["desc_lines"].append(ln)
        if curr["title"] or curr["desc_lines"]:
            experience.append({
                "title": curr["title"] or "Role",
                "comp": curr["comp"],
                "dur": curr["dur"],
                "desc": "\n".join(curr["desc_lines"]),
            })

    # 6. Education items
    education = []
    for ln in buckets["education"][:4]:
        yr_m = re.search(r"(?:20\d{2}|19\d{2})(?:\s*[-–]\s*(?:20\d{2}|present))?", ln)
        yr = yr_m.group(0) if yr_m else ""
        deg_part = ln.replace(yr, "").strip(" |-–,")
        education.append({"deg": deg_part[:80], "inst": "", "yr": yr})

    # 7. Projects
    projects = []
    if buckets["projects"]:
        projects.append({
            "title": buckets["projects"][0][:80],
            "desc": "\n".join(buckets["projects"][1:5]),
        })

    extra = " | ".join(buckets["extra"])[:300]

    return {
        "template": "classic",
        "accent": "#15803d",
        "name": name,
        "role": role,
        "phone": phone,
        "email": email,
        "city": "",
        "link": link,
        "summary": summary,
        "skills": skills,
        "extra": extra,
        "experience": experience[:5],
        "education": education[:4],
        "projects": projects[:3],
    }