from pathlib import Path
from jinja2 import Environment, FileSystemLoader

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = BASE_DIR / "templates"

env = Environment(loader=FileSystemLoader(str(TEMPLATES_DIR)), autoescape=True)

TEMPLATE_MAP = {
    "classic": "classic_ats.html",
    "modern": "modern_split.html",
    "fresher": "fresher_focus.html",
    "executive": "executive.html",
}


def render_resume_html(data: dict) -> str:
    template_name = TEMPLATE_MAP.get(data.get("template", "classic"), "classic_ats.html")
    template = env.get_template(template_name)

    skills_raw = data.get("skills", "")
    skills_list = [s.strip() for s in skills_raw.split(",") if s.strip()]

    contacts = [
        item.strip()
        for item in [
            data.get("phone", ""),
            data.get("email", ""),
            data.get("city", ""),
            data.get("link", ""),
        ]
        if item and item.strip()
    ]

    return template.render(
        name=data.get("name") or "YOUR FULL NAME",
        role=data.get("role") or "Target Job Role",
        accent=data.get("accent") or "#15803d",
        contacts=contacts,
        summary=(data.get("summary") or "").strip(),
        experience=data.get("experience") or [],
        education=data.get("education") or [],
        projects=data.get("projects") or [],
        skills=skills_list,
        extra=(data.get("extra") or "").strip(),
    )
