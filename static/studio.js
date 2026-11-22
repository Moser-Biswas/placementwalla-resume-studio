function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function createRemoveBtn(parentEl) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = "btn-del";
  btn.textContent = "Remove";
  btn.addEventListener("click", function () {
    parentEl.remove();
    renderLivePreview();
  });
  return btn;
}

function makeField(labelText, className, valueText, isTextarea, rows) {
  const wrap = document.createElement("div");
  wrap.className = "field";
  const lbl = document.createElement("label");
  lbl.textContent = labelText;
  wrap.appendChild(lbl);

  const inp = document.createElement(isTextarea ? "textarea" : "input");
  inp.className = className;
  if (isTextarea && rows) {
    inp.rows = rows;
    inp.value = valueText || "";
  } else {
    inp.value = valueText || "";
  }
  inp.addEventListener("input", renderLivePreview);
  wrap.appendChild(inp);
  return wrap;
}

function addExp(t, c, d, desc) {
  const div = document.createElement("div");
  div.className = "item-card exp-card";
  div.appendChild(createRemoveBtn(div));

  const topRow = document.createElement("div");
  topRow.className = "row-2";
  topRow.style.marginTop = "14px";
  topRow.appendChild(makeField("Role / Title", "e-t", t || "", false));
  topRow.appendChild(makeField("Company & City", "e-c", c || "", false));
  div.appendChild(topRow);

  div.appendChild(makeField("Duration", "e-d", d || "", false));
  const descField = makeField("Responsibilities", "e-desc", desc || "", true, 2);
  descField.style.marginBottom = "0";
  div.appendChild(descField);

  document.getElementById("expList").appendChild(div);
  renderLivePreview();
}

function addEdu(deg, inst, yr) {
  const div = document.createElement("div");
  div.className = "item-card edu-card";
  div.appendChild(createRemoveBtn(div));

  const topRow = document.createElement("div");
  topRow.className = "row-2";
  topRow.style.marginTop = "14px";
  topRow.appendChild(makeField("Degree / Qualification", "ed-deg", deg || "", false));
  topRow.appendChild(makeField("Year & Score", "ed-yr", yr || "", false));
  div.appendChild(topRow);

  const instField = makeField("Institute / University", "ed-inst", inst || "", false);
  instField.style.marginBottom = "0";
  div.appendChild(instField);

  document.getElementById("eduList").appendChild(div);
  renderLivePreview();
}

function addProj(title, desc) {
  const div = document.createElement("div");
  div.className = "item-card proj-card";
  div.appendChild(createRemoveBtn(div));

  const titleField = makeField("Project Title", "p-t", title || "", false);
  titleField.style.marginTop = "14px";
  div.appendChild(titleField);

  const descField = makeField("Details", "p-d", desc || "", true, 2);
  descField.style.marginBottom = "0";
  div.appendChild(descField);

  document.getElementById("projList").appendChild(div);
  renderLivePreview();
}

function collectData() {
  const exp = Array.from(document.querySelectorAll(".exp-card")).map(function (el) {
    return {
      title: el.querySelector(".e-t").value.trim(),
      comp: el.querySelector(".e-c").value.trim(),
      dur: el.querySelector(".e-d").value.trim(),
      desc: el.querySelector(".e-desc").value.trim()
    };
  });
  const edu = Array.from(document.querySelectorAll(".edu-card")).map(function (el) {
    return {
      deg: el.querySelector(".ed-deg").value.trim(),
      inst: el.querySelector(".ed-inst").value.trim(),
      yr: el.querySelector(".ed-yr").value.trim()
    };
  });
  const proj = Array.from(document.querySelectorAll(".proj-card")).map(function (el) {
    return {
      title: el.querySelector(".p-t").value.trim(),
      desc: el.querySelector(".p-d").value.trim()
    };
  });
  return {
    template: document.getElementById("tpl").value,
    accent: document.getElementById("accent").value,
    name: document.getElementById("name").value.trim() || "YOUR FULL NAME",
    role: document.getElementById("role").value.trim() || "Target Job Role",
    phone: document.getElementById("phone").value.trim(),
    email: document.getElementById("email").value.trim(),
    city: document.getElementById("city").value.trim(),
    link: document.getElementById("link").value.trim(),
    summary: document.getElementById("summary").value.trim(),
    skills: document.getElementById("skills").value.trim(),
    extra: document.getElementById("extra").value.trim(),
    experience: exp,
    education: edu,
    projects: proj
  };
}

function applyPayloadToForm(p) {
  document.getElementById("tpl").value = p.template || "classic";
  document.getElementById("accent").value = p.accent || "#15803d";
  document.getElementById("name").value = p.name || "";
  document.getElementById("role").value = p.role || "";
  document.getElementById("phone").value = p.phone || "";
  document.getElementById("email").value = p.email || "";
  document.getElementById("city").value = p.city || "";
  document.getElementById("link").value = p.link || "";
  document.getElementById("summary").value = p.summary || "";
  document.getElementById("skills").value = p.skills || "";
  document.getElementById("extra").value = p.extra || "";

  document.getElementById("expList").innerHTML = "";
  document.getElementById("eduList").innerHTML = "";
  document.getElementById("projList").innerHTML = "";

  (p.experience || []).forEach(function (x) {
    addExp(x.title || "", x.comp || "", x.dur || "", x.desc || "");
  });
  (p.education || []).forEach(function (x) {
    addEdu(x.deg || "", x.inst || "", x.yr || "");
  });
  (p.projects || []).forEach(function (x) {
    addProj(x.title || "", x.desc || "");
  });
  renderLivePreview();
}

function buildPreviewDocument(d) {
  const accent = escapeHtml(d.accent || "#15803d");
  const name = escapeHtml(d.name);
  const role = escapeHtml(d.role);
  const contactsList = [d.phone, d.email, d.city, d.link].filter(Boolean).map(escapeHtml);
  const contactsLine = contactsList.join("  |  ");

  const expRows = d.experience.filter(function (x) { return x.title || x.comp || x.desc; }).map(function (x) {
    return '<div class="entry"><div class="etop"><span>' + escapeHtml(x.title) + '</span><span>' + escapeHtml(x.dur) + '</span></div>' +
      (x.comp ? '<div class="esub">' + escapeHtml(x.comp) + '</div>' : '') +
      (x.desc ? '<p class="desc">' + escapeHtml(x.desc) + '</p>' : '') + '</div>';
  }).join("");

  const eduRows = d.education.filter(function (x) { return x.deg || x.inst || x.yr; }).map(function (x) {
    return '<div class="entry"><div class="etop"><span>' + escapeHtml(x.deg) + '</span><span>' + escapeHtml(x.yr) + '</span></div>' +
      (x.inst ? '<div class="esub">' + escapeHtml(x.inst) + '</div>' : '') + '</div>';
  }).join("");

  const projRows = d.projects.filter(function (x) { return x.title || x.desc; }).map(function (x) {
    return '<div class="entry"><div class="etop"><span>' + escapeHtml(x.title) + '</span></div>' +
      (x.desc ? '<p class="desc">' + escapeHtml(x.desc) + '</p>' : '') + '</div>';
  }).join("");

  const skillsArray = d.skills.split(",").map(function (s) { return s.trim(); }).filter(Boolean).map(escapeHtml);
  const skillsText = skillsArray.join(" • ");

  if (d.template === "modern") {
    const contactItems = contactsList.map(function (c) { return '<div class="s-item">' + c + '</div>'; }).join("");
    const skillItems = skillsArray.map(function (s) { return '<div class="s-item">• ' + s + '</div>'; }).join("");
    return '<!DOCTYPE html><html><head><meta charset="UTF-8"><style>' +
      'body{font-family:"Segoe UI",Arial,sans-serif;margin:0;display:grid;grid-template-columns:33% 67%;min-height:100vh;--acc:' + accent + ';}' +
      '.sb{background:#0f172a;color:#f8fafc;padding:18px 16px;}.snm{font-size:16pt;font-weight:800;margin:0 0 3px;}' +
      '.srl{font-size:10pt;color:#86efac;font-weight:600;margin-bottom:14px;}' +
      '.st{font-size:9pt;font-weight:800;text-transform:uppercase;color:#86efac;border-bottom:1px solid #334155;padding-bottom:2px;margin:12px 0 6px;}' +
      '.s-item{font-size:9pt;color:#cbd5e1;margin-bottom:4px;word-break:break-word;}' +
      '.mn{padding:18px 20px;color:#111827;}' +
      '.mt{font-size:10.5pt;font-weight:800;text-transform:uppercase;color:var(--acc);border-bottom:2px solid var(--acc);padding-bottom:2px;margin:12px 0 7px;}' +
      '.mt:first-child{margin-top:0;}.entry{margin-bottom:8px;}.etop{display:flex;justify-content:space-between;font-weight:700;font-size:10pt;}' +
      '.esub{font-size:9pt;font-weight:600;color:#4b5563;}.desc{margin:2px 0 0;white-space:pre-line;font-size:9.5pt;color:#1f2937;}' +
      '</style></head><body>' +
      '<div class="sb"><h1 class="snm">' + name + '</h1><div class="srl">' + role + '</div>' +
      '<div class="st">Contact</div>' + contactItems +
      (skillItems ? '<div class="st">Key Skills</div>' + skillItems : '') +
      (d.extra ? '<div class="st">Additional</div><div class="s-item">' + escapeHtml(d.extra) + '</div>' : '') +
      '</div><div class="mn">' +
      (d.summary ? '<div class="mt">Summary</div><p class="desc">' + escapeHtml(d.summary) + '</p>' : '') +
      (expRows ? '<div class="mt">Experience</div>' + expRows : '') +
      (eduRows ? '<div class="mt">Education</div>' + eduRows : '') +
      (projRows ? '<div class="mt">Projects</div>' + projRows : '') +
      '</div></body></html>';
  }

  if (d.template === "executive") {
    return '<!DOCTYPE html><html><head><meta charset="UTF-8"><style>' +
      'body{font-family:"Segoe UI",Arial,sans-serif;color:#111827;margin:0;font-size:10.2pt;line-height:1.42;--acc:' + accent + ';}' +
      '.bn{background:var(--acc);color:#fff;padding:16px 22px;}.nm{font-size:20pt;font-weight:800;margin:0;}' +
      '.rl{font-size:11pt;font-weight:600;opacity:0.92;margin:2px 0 6px;}.ct{font-size:9.2pt;opacity:0.95;}' +
      '.cnt{padding:14px 22px 18px;}' +
      '.sec{font-size:10pt;font-weight:800;text-transform:uppercase;color:var(--acc);border-bottom:1.5px solid #e2e8f0;padding-bottom:2px;margin:11px 0 6px;}' +
      '.entry{margin-bottom:8px;}.etop{display:flex;justify-content:space-between;font-weight:700;}' +
      '.esub{font-size:9.4pt;font-weight:600;color:#4b5563;}.desc{margin:2px 0 0;white-space:pre-line;font-size:9.6pt;color:#1f2937;}' +
      '</style></head><body>' +
      '<div class="bn"><h1 class="nm">' + name + '</h1><div class="rl">' + role + '</div><div class="ct">' + contactsList.join("  •  ") + '</div></div>' +
      '<div class="cnt">' +
      (d.summary ? '<div class="sec">Executive Profile</div><p class="desc">' + escapeHtml(d.summary) + '</p>' : '') +
      (expRows ? '<div class="sec">Leadership &amp; Work Experience</div>' + expRows : '') +
      (eduRows ? '<div class="sec">Education</div>' + eduRows : '') +
      (projRows ? '<div class="sec">Key Initiatives &amp; Projects</div>' + projRows : '') +
      (skillsText ? '<div class="sec">Core Competencies</div><p class="desc">' + skillsText + '</p>' : '') +
      (d.extra ? '<div class="sec">Certifications &amp; Languages</div><p class="desc">' + escapeHtml(d.extra) + '</p>' : '') +
      '</div></body></html>';
  }

  if (d.template === "fresher") {
    return '<!DOCTYPE html><html><head><meta charset="UTF-8"><style>' +
      'body{font-family:"Segoe UI",Arial,sans-serif;color:#111827;margin:0;padding:18px 22px;font-size:10.2pt;line-height:1.42;--acc:' + accent + ';}' +
      '.tb{text-align:center;background:#f8fafc;border-top:4px solid var(--acc);border-bottom:1px solid #cbd5e1;padding:10px 14px;margin-bottom:12px;}' +
      '.nm{font-size:19pt;font-weight:800;color:#0f172a;margin:0;}.rl{font-size:11pt;font-weight:700;color:var(--acc);margin:2px 0 4px;}' +
      '.ct{font-size:9.2pt;color:#475569;}' +
      '.sec{font-size:10pt;font-weight:800;text-transform:uppercase;color:#0f172a;background:#f1f5f9;border-left:4px solid var(--acc);padding:3px 8px;margin:11px 0 6px;}' +
      '.entry{margin-bottom:7px;}.etop{display:flex;justify-content:space-between;font-weight:700;}' +
      '.esub{font-size:9.4pt;font-weight:600;color:#4b5563;}.desc{margin:2px 0 0;white-space:pre-line;font-size:9.6pt;color:#1f2937;}' +
      '</style></head><body>' +
      '<div class="tb"><h1 class="nm">' + name + '</h1><div class="rl">' + role + '</div><div class="ct">' + contactsLine + '</div></div>' +
      (d.summary ? '<div class="sec">Career Objective</div><p class="desc">' + escapeHtml(d.summary) + '</p>' : '') +
      (eduRows ? '<div class="sec">Education</div>' + eduRows : '') +
      (expRows ? '<div class="sec">Internships &amp; Experience</div>' + expRows : '') +
      (projRows ? '<div class="sec">Academic Projects</div>' + projRows : '') +
      (skillsText ? '<div class="sec">Skills</div><p class="desc">' + skillsText + '</p>' : '') +
      (d.extra ? '<div class="sec">Certifications &amp; Languages</div><p class="desc">' + escapeHtml(d.extra) + '</p>' : '') +
      '</body></html>';
  }

  return '<!DOCTYPE html><html><head><meta charset="UTF-8"><style>' +
    'body{font-family:"Segoe UI",Arial,sans-serif;color:#111827;margin:0;padding:18px 22px;font-size:10.5pt;line-height:1.42;--acc:' + accent + ';}' +
    '.hdr{border-bottom:2px solid var(--acc);padding-bottom:8px;margin-bottom:12px;}' +
    '.nm{font-size:20pt;font-weight:800;margin:0;color:#0f172a;text-transform:uppercase;}' +
    '.rl{font-size:11.5pt;font-weight:700;color:var(--acc);margin:2px 0 4px;}' +
    '.ct{font-size:9.5pt;color:#374151;}' +
    '.sec{font-size:10.5pt;font-weight:800;text-transform:uppercase;letter-spacing:0.5px;color:var(--acc);border-bottom:1px solid #cbd5e1;padding-bottom:2px;margin:12px 0 6px;}' +
    '.entry{margin-bottom:8px;}.etop{display:flex;justify-content:space-between;font-weight:700;color:#0f172a;}' +
    '.esub{font-size:9.5pt;font-weight:600;color:#4b5563;}.desc{margin:2px 0 0;white-space:pre-line;font-size:9.8pt;color:#1f2937;}' +
    '</style></head><body>' +
    '<div class="hdr"><h1 class="nm">' + name + '</h1><div class="rl">' + role + '</div><div class="ct">' + contactsLine + '</div></div>' +
    (d.summary ? '<div class="sec">Professional Summary</div><p class="desc">' + escapeHtml(d.summary) + '</p>' : '') +
    (expRows ? '<div class="sec">Work Experience</div>' + expRows : '') +
    (eduRows ? '<div class="sec">Education</div>' + eduRows : '') +
    (projRows ? '<div class="sec">Projects &amp; Highlights</div>' + projRows : '') +
    (skillsText ? '<div class="sec">Core Skills</div><p class="desc">' + skillsText + '</p>' : '') +
    (d.extra ? '<div class="sec">Certifications &amp; Languages</div><p class="desc">' + escapeHtml(d.extra) + '</p>' : '') +
    '</body></html>';
}

function renderLivePreview() {
  const d = collectData();
  const frame = document.getElementById("previewFrame");
  frame.srcdoc = buildPreviewDocument(d);
  document.getElementById("previewState").textContent = "Updated";
}

function loadSample() {
  applyPayloadToForm({
    template: "classic",
    accent: "#15803d",
    name: "Ananya Das",
    role: "Operations & Inventory Executive",
    phone: "+91 98300 12345",
    email: "ananya.das@email.com",
    city: "Kolkata, West Bengal",
    link: "linkedin.com/in/ananyadas",
    summary: "Operations professional experienced in inventory control, cycle audits, and MIS reporting.",
    skills: "Inventory Control, MS Excel, SAP ERP, Cycle Counting, MIS Reporting",
    extra: "Languages: English, Hindi, Bengali | Certified in Advanced Excel",
    experience: [{
      title: "Senior Executive - Operations",
      comp: "Logistics Hub, Kolkata",
      dur: "2024 - Present",
      desc: "- Conducted daily stock audits and inventory reconciliation.\n- Prepared MIS variance reports and coordinated dispatch schedules."
    }],
    education: [{
      deg: "B.Com Honours",
      inst: "University of Kalyani",
      yr: "2023 | 76%"
    }],
    projects: []
  });
}

async function loadSavedResumes() {
  const box = document.getElementById("savedList");
  try {
    const res = await fetch("/api/resumes?limit=20");
    if (!res.ok) return;
    const data = await res.json();
    const items = data.items || [];
    if (!items.length) {
      box.innerHTML = '<div style="font-size:12.5px;color:#64748b;">No saved resumes yet. Generate a PDF to save its JSON &amp; PDF archive.</div>';
      return;
    }
    box.innerHTML = items.map(function (it) {
      return '<div class="saved-item">' +
        '<div><strong>#' + it.id + ' ' + escapeHtml(it.name) + '</strong> — ' + escapeHtml(it.role || "") +
        '<div style="font-size:11px;color:#64748b;">' + escapeHtml(it.email || "") + ' • Template: ' + escapeHtml(it.template || "classic") + '</div></div>' +
        '<div class="saved-actions">' +
          '<button type="button" class="btn-mini" data-load-id="' + it.id + '">Load</button>' +
          '<a class="btn-mini" style="text-decoration:none;" href="/api/resumes/' + it.id + '/pdf" target="_blank">PDF</a>' +
        '</div></div>';
    }).join("");

    box.querySelectorAll("button[data-load-id]").forEach(function (btn) {
      btn.addEventListener("click", async function () {
        const id = this.getAttribute("data-load-id");
        const r = await fetch("/api/resumes/" + id);
        if (r.ok) {
          const rec = await r.json();
          if (rec.payload) applyPayloadToForm(rec.payload);
        }
      });
    });
  } catch (e) {
    box.innerHTML = '<div style="font-size:12px;color:#b91c1c;">Could not load saved resumes.</div>';
  }
}

function getPlacementWallaSearchUrl() {
  const rawRole = document.getElementById("role").value.trim();
  const rawSkills = document.getElementById("skills").value.trim();
  const firstSkill = rawSkills ? rawSkills.split(",")[0].trim() : "";
  const query = (rawRole && rawRole !== "Target Job Role") ? rawRole : (firstSkill || "Jobs");
  return "https://www.placementwalla.com/search?q=" + encodeURIComponent(query);
}

function openMatchingJobs() {
  window.open(getPlacementWallaSearchUrl(), "_blank", "noopener");
}

async function runAtsCheck() {
  const jdText = document.getElementById("jdText").value.trim();
  const resBox = document.getElementById("atsResult");
  if (!jdText) {
    resBox.innerHTML = '<div class="ats-box" style="color:#b91c1c;font-weight:600;">Please paste a job description first.</div>';
    return;
  }
  const d = collectData();
  resBox.innerHTML = '<div class="ats-box">Analyzing phrases, keywords &amp; bullets...</div>';
  try {
    const res = await fetch("/api/ats-check", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        jd_text: jdText,
        role: d.role,
        summary: d.summary,
        skills: d.skills,
        extra: d.extra,
        experience: d.experience,
        education: d.education,
        projects: d.projects
      })
    });
    if (!res.ok) {
      resBox.innerHTML = '<div class="ats-box" style="color:#b91c1c;">ATS check failed: ' + escapeHtml(await res.text()) + '</div>';
      return;
    }
    const data = await res.json();
    const missingChips = (data.missing || []).map(function (kw) {
      return '<button type="button" class="btn-add" style="margin:2px;" data-kw="' + escapeHtml(kw) + '">+ ' + escapeHtml(kw) + '</button>';
    }).join(" ");

    const tipsHtml = (data.tips || []).length
      ? '<div style="margin-top:8px;padding-top:6px;border-top:1px solid #e2e8f0;font-size:12px;color:#334155;"><strong>Audit Tips:</strong><ul style="margin:4px 0 0 18px;padding:0;">' +
        data.tips.map(function (t) { return '<li>' + escapeHtml(t) + '</li>'; }).join("") +
        '</ul></div>'
      : "";

    const metricsLine = data.total_entries
      ? '<div style="font-size:12px;color:#475569;margin-bottom:6px;">Quantified Entries: <strong>' + data.quantified_entries + '/' + data.total_entries + '</strong> contain numbers/metrics</div>'
      : "";

    const pwSearchUrl = getPlacementWallaSearchUrl();
    const jobLoopHtml =
      '<div style="margin-top:10px;padding-top:8px;border-top:1px solid #cbd5e1;display:flex;gap:8px;flex-wrap:wrap;align-items:center;">' +
        '<a href="' + escapeHtml(pwSearchUrl) + '" target="_blank" rel="noopener" class="btn-green" style="text-decoration:none;padding:6px 11px;border-radius:6px;font-size:12px;">Search Matching Jobs on PlacementWalla &rarr;</a>' +
        '<a href="https://www.placementwalla.com/p/upload-resume.html" target="_blank" rel="noopener" class="btn-mini" style="text-decoration:none;padding:6px 10px;">Upload Resume to Recruiter Network</a>' +
      '</div>';

    resBox.innerHTML =
      '<div class="ats-box">' +
        '<div style="font-weight:700;font-size:13.5px;margin-bottom:4px;">JD Keyword Score: <span style="color:#15803d;">' + data.score + '%</span> (' + data.matched_count + '/' + data.total_checked + ' matched)</div>' +
        metricsLine +
        '<div style="margin-bottom:6px;font-size:12.5px;"><strong>Matched:</strong> ' + (data.matched.length ? escapeHtml(data.matched.join(", ")) : "None yet") + '</div>' +
        '<div style="font-size:12.5px;"><strong>Missing (click to add to Skills):</strong><div id="missingChips" style="margin-top:4px;">' + (missingChips || "Great keyword coverage!") + '</div></div>' +
        tipsHtml +
        jobLoopHtml +
      '</div>';

    document.querySelectorAll("#missingChips button[data-kw]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        const kw = this.getAttribute("data-kw");
        const skillsInput = document.getElementById("skills");
        const current = skillsInput.value.split(",").map(function (s) { return s.trim(); }).filter(Boolean);
        if (!current.some(function (s) { return s.toLowerCase() === kw.toLowerCase(); })) {
          current.push(kw);
          skillsInput.value = current.join(", ");
          renderLivePreview();
        }
        this.remove();
      });
    });
  } catch (e) {
    resBox.innerHTML = '<div class="ats-box" style="color:#b91c1c;">Error running ATS check: ' + escapeHtml(e) + '</div>';
  }
}

async function downloadPDF() {
  const btn = document.getElementById("dlBtn");
  const status = document.getElementById("status");
  const payload = collectData();
  btn.disabled = true;
  status.textContent = "Generating & saving PDF...";
  try {
    const res = await fetch("/api/generate-pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    if (!res.ok) {
      const errText = await res.text();
      status.textContent = "PDF Error";
      alert("PDF generation error: " + errText);
      return;
    }
    const savedId = res.headers.get("X-Resume-Id");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = payload.name.replace(/[^a-zA-Z0-9_-]+/g, "_") + "_Resume.pdf";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    const pwUrl = getPlacementWallaSearchUrl();
    status.innerHTML =
      (savedId ? ("Saved #" + savedId + " &amp; Downloaded! ") : "Downloaded! ") +
      '<a href="' + escapeHtml(pwUrl) + '" target="_blank" rel="noopener" style="color:#fef08a;text-decoration:underline;margin-left:6px;">Browse Matching Jobs &rarr;</a>';
    loadSavedResumes();
  } catch (e) {
    status.textContent = "Network Error";
    alert("Request failed: " + e);
  } finally {
    btn.disabled = false;
  }
}

async function handleResumeUpload(event) {
  const file = event.target.files[0];
  if (!file) return;
  const status = document.getElementById("status");
  status.textContent = "Parsing " + file.name + "...";
  const formData = new FormData();
  formData.append("file", file);
  try {
    const res = await fetch("/api/parse-resume", {
      method: "POST",
      body: formData
    });
    if (!res.ok) {
      status.textContent = "Import failed";
      alert(await res.text());
      return;
    }
    const parsed = await res.json();
    applyPayloadToForm(parsed);
    status.textContent = "Imported " + file.name + "!";
  } catch (e) {
    status.textContent = "Upload error";
    alert("Could not parse resume: " + e);
  } finally {
    event.target.value = "";
  }
}

document.getElementById("tpl").addEventListener("change", renderLivePreview);
document.getElementById("accent").addEventListener("change", renderLivePreview);
document.getElementById("sampleBtn").addEventListener("click", loadSample);
document.getElementById("importBtn").addEventListener("click", function () {
  document.getElementById("resumeFile").click();
});
document.getElementById("resumeFile").addEventListener("change", handleResumeUpload);
document.getElementById("dlBtn").addEventListener("click", downloadPDF);
document.getElementById("findJobsBtn").addEventListener("click", openMatchingJobs);
document.getElementById("atsBtn").addEventListener("click", runAtsCheck);
document.getElementById("refreshSavedBtn").addEventListener("click", loadSavedResumes);
document.getElementById("addExpBtn").addEventListener("click", function () { addExp("", "", "", ""); });
document.getElementById("addEduBtn").addEventListener("click", function () { addEdu("", "", ""); });
document.getElementById("addProjBtn").addEventListener("click", function () { addProj("", ""); });

["name", "role", "phone", "email", "city", "link", "summary", "skills", "extra"].forEach(function (id) {
  document.getElementById(id).addEventListener("input", renderLivePreview);
});

loadSample();
loadSavedResumes();