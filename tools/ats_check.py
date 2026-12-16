#!/usr/bin/env python3
"""
ats_check.py: a truth-first quality gate for tailored CVs and cover letters.

Usage:
  python3 ats_check.py --cv CV.pdf [--docx CV.docx] --master master_resume.json [--jd JD.txt|JD.pdf] [--policy claims_policy.json] [--json out.json]
  python3 ats_check.py --letter CL.pdf --company "Acme" --role "Product Manager" --master master_resume.json [--jd JD.txt] [--policy claims_policy.json]

What it checks
  1. PARSE   : what an ATS reads from the PDF (pdftotext), page count, contact details in the body,
               standard section headings, date format, tables/images/header-footer text in the .docx.
  2. KEYWORDS: JD terms found by a PM + fintech lexicon (with synonyms) and the JD's own tools/acronyms.
               Exact = the JD's own wording is in the CV. Synonym = only a variant is (some ATS miss it).
               Every missing term is split into:
                 FIX NOW  - the master resume supports it, so the CV must carry it (a tailoring miss)
                 GAP      - the master does not support it (never add; log it as a skill gap)
  3. FACTS   : every number in the CV must exist in the master; every bullet must trace to a master
               bullet or summary; claims banned by your policy file are flagged.
Exit code 0 = PASS, 1 = has blocking issues (FIX NOW keywords, untraceable numbers, banned claims, parse fails).
"""
import argparse, json, re, subprocess, sys, zipfile, difflib, os

# ---------------------------------------------------------------- lexicon
# canonical term -> regex (case-insensitive). The first alternative should be the most common JD wording.
LEX = {
 # PM craft
 "product strategy": r"product strateg|strateg(y|ic) (for|of) (the )?product",
 "product vision": r"product vision|\bvision\b",
 "roadmap": r"road-?maps?",
 "prioritisation": r"prioriti[sz]",
 "product discovery": r"(product )?discovery",
 "user research": r"user research|customer research|user interviews?|customer interviews?",
 "usability testing": r"usability",
 "personas": r"personas?",
 "market research": r"market research|market analysis|competitive analysis|competitor",
 "PRD": r"\bprds?\b|product requirements? doc",
 "requirements": r"requirements?",
 "user stories": r"user stor(y|ies)",
 "acceptance criteria": r"acceptance criteria",
 "agile": r"\bagile\b",
 "scrum": r"\bscrum\b|sprints?\b",
 "backlog": r"backlog",
 "go-to-market": r"go-to-market|\bgtm\b|launch(es|ed|ing)?\b",
 "0-to-1": r"0-to-1|zero[- ]to[- ]one|0 to 1|greenfield|new products?",
 "A/B testing": r"a/b test|experiment",
 "OKRs": r"\bokrs?\b",
 "north-star metric": r"north[- ]star",
 "KPIs": r"\bkpis?\b|metrics",
 "data-driven": r"data[- ]driven|data[- ]informed|analytic",
 "funnel": r"funnels?|conversion",
 "retention": r"retention|stickiness",
 "growth": r"\bgrowth\b",
 "customer experience": r"customer experience|\bcx\b|user experience|\bux\b",
 "wireframes": r"wire-?frames?|mock-?ups?|prototyp",
 "stakeholder management": r"stakeholders?",
 "cross-functional": r"cross-functional|cross functional|cross-platform",
 "engineering": r"engineering|engineers",
 "design": r"\bdesign(ers?)?\b",
 "go/no-go decisions": r"trade-?offs?",
 "P&L": r"p&l|p & l|profit and loss|profitab",
 "unit economics": r"unit economics|\bcac\b|\bltv\b|\broi\b|cost per",
 "revenue": r"revenue|monetis|monetiz",
 "business case": r"business case|cost-benefit",
 "team leadership": r"lead(s|ing)? a team|team of \d|mentor|people manag|managing (a )?team",
 "ownership": r"end[- ]to[- ]end|own(ed|s|ership)?\b",
 "execution": r"execution|deliver(y|ed)",
 "documentation": r"documentation|\bprds?\b|product requirements? doc",
 "SQL": r"\bsql\b",
 "Python": r"\bpython\b",
 "JIRA": r"\bjira\b",
 "Confluence": r"confluence",
 "Figma": r"figma",
 "Amplitude": r"amplitude",
 "Mixpanel": r"mixpanel",
 "CleverTap": r"clevertap",
 "Tableau": r"tableau",
 "Power BI": r"power bi",
 "Excel": r"\bexcel\b",
 "Databricks": r"databricks",
 "Salesforce": r"salesforce|\bsfdc\b",
 "APIs": r"\bapis?\b|rest api|webhooks?",
 "integrations": r"integrat",
 "platform": r"platforms?",
 "microservices": r"microservices?",
 "system design": r"system design|architecture",
 "scalability": r"scal(e|able|ability|ing)",
 "reliability": r"reliab|uptime|success rates?|availability",
 "SLA": r"\bslas?\b|\btat\b",
 "automation": r"automat|\brpa\b",
 # AI
 "AI": r"\bai\b|artificial intelligence",
 "machine learning": r"machine learning|\bml\b",
 "LLM": r"\bllms?\b|large language|gpt|gemini|generative ai|genai",
 "chatbot": r"chat-?bots?|conversational",
 "AI evaluation": r"\bevals?\b|evaluation|test sets?|golden set",
 "guardrails": r"guardrails?",
 "RAG": r"\brag\b|retrieval",
 "agentic AI": r"agentic|ai agents?|\bagents?\b",
 "human-in-the-loop": r"human[- ]in[- ]the[- ]loop|fallback to (a )?human|human review",
 "MLOps": r"mlops",
 # fintech domain
 "fintech": r"fintech|financial services|\bbfsi\b",
 "payments": r"payments?",
 "UPI": r"\bupi\b",
 "AePS": r"\baeps\b",
 "cards": r"\bcards?\b|debit card|credit card",
 "merchant": r"merchants?",
 "acquiring": r"acquir(ing|er)",
 "settlement": r"settlement",
 "reconciliation": r"reconcil",
 "payment gateway": r"payment gateway|\bpg\b|payouts?",
 "BBPS": r"\bbbps\b",
 "wallets": r"wallets?",
 "onboarding": r"onboard",
 "KYC": r"\bkyc\b|\bckyc\b|video kyc|\bvkyc\b|\bekyc\b",
 "KYB": r"\bkyb\b",
 "AML": r"\baml\b|anti-money",
 "fraud": r"fraud",
 "risk": r"\brisk\b",
 "compliance": r"complian|regulat",
 "RBI": r"\brbi\b",
 "SEBI": r"\bsebi\b",
 "lending": r"lending|loans?|credit\b",
 "underwriting": r"underwrit",
 "credit bureau": r"bureau",
 "collections": r"collections",
 "banking": r"banking|\bbank\b",
 "broking": r"brok(ing|er|erage)|stockbrok|trading",
 "mutual funds": r"mutual funds?|\bmf\b|\bsip\b",
 "wealth": r"wealth|investments?",
 "derivatives": r"\bf&o\b|derivatives|options|futures",
 "margin": r"margin",
 "insurance": r"insurance",
 "cross-border": r"cross-border|remittance|\bfx\b|forex",
 "B2B": r"\bb2b\b|enterprise",
 "SaaS": r"\bsaas\b",
 "B2C": r"\bb2c\b|consumer",
 "mobile app": r"mobile app|\bapps?\b|android|ios",
 "campaigns": r"campaigns?",
 "CRM": r"\bcrm\b",
 "personalisation": r"personali[sz]",
 "recommendations": r"recommendation",
 "CSAT": r"\bcsat\b|\bnps\b|customer satisfaction",
}

SECTION_HEADINGS = ["summary|profile", "experience", "education", "skills|competencies"]
BANNED = []          # filled from --policy (see examples/claims_policy.sample.json)
HEADER_FORBIDDEN = []  # titles that must not appear in the CV header, from the policy file

def load_policy(path):
    global BANNED, HEADER_FORBIDDEN
    if not path:
        here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "claims_policy.json")
        path = here if os.path.exists(here) else None
    if not path:
        return
    p = json.load(open(path, encoding="utf-8"))
    BANNED = [(r["pattern"], r["why"]) for r in p.get("banned_claims", [])]
    HEADER_FORBIDDEN = p.get("header_forbidden_titles", [])

def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout

def pdf_text(p):
    return sh(["pdftotext", "-enc", "UTF-8", p, "-"])

def pdf_pages(p):
    m = re.search(r"Pages:\s+(\d+)", sh(["pdfinfo", p]))
    return int(m.group(1)) if m else None

def file_text(p):
    if p.lower().endswith(".pdf"):
        return pdf_text(p)
    if p.lower().endswith(".docx"):
        return sh(["pandoc", "-t", "plain", "--wrap=none", p])
    return open(p, encoding="utf-8", errors="ignore").read()

def norm(t):
    t = t.replace("’", "'").replace("–", "-").replace("—", "-").replace(" ", " ")
    t = re.sub(r"-\n", "-", t)
    return re.sub(r"\s+", " ", t)

def master_text(m):
    parts = []
    for k in ("headline_variants", "summary_variants"):
        v = m.get(k, {})
        parts += list(v.values()) if isinstance(v, dict) else list(v)
    for v in m.get("skills", {}).values():
        parts += v
    for e in m.get("experience", []):
        parts += [e.get("company", ""), e.get("title", "")]
        parts += [b["text"] if isinstance(b, dict) else b for b in e["bullets"]]
    for k in ("education", "certifications", "achievements", "projects", "internship"):
        parts.append(json.dumps(m.get(k, ""), ensure_ascii=False))
    parts.append(m.get("experience_totals", ""))
    parts.append(m.get("_readme", ""))
    return parts

def master_bullets(m):
    out = []
    for e in m.get("experience", []):
        out += [b["text"] if isinstance(b, dict) else b for b in e["bullets"]]
    v = m.get("summary_variants", {})
    out += list(v.values()) if isinstance(v, dict) else list(v)
    for k in ("achievements", "certifications"):
        x = m.get(k, [])
        out += [json.dumps(i, ensure_ascii=False) if not isinstance(i, str) else i for i in (x if isinstance(x, list) else [x])]
    return out

def find(rx, text):
    return re.search(rx, text, re.I) is not None

def jd_terms(jd):
    hits = {}
    for term, rx in LEX.items():
        n = len(re.findall(rx, jd, re.I))
        if n:
            hits[term] = n
    # JD-specific tools / acronyms not in the lexicon (review list)
    extra = set()
    for w in re.findall(r"\b([A-Z]{2,}[A-Za-z0-9+&]*|[A-Z][a-z]+[A-Z][A-Za-z]*)\b", jd):
        lw = w.lower().strip("./-")
        if len(lw) < 2 or any(find(rx, w) for rx in LEX.values()):
            continue
        if lw in STOP:
            continue
        extra.add(w.strip("./-"))
    return hits, sorted(extra)

STOP = set("""the a an and or of for to in on with we you our your is are be will as at by from this that these those it its
about job role team company india bengaluru bangalore mumbai delhi gurgaon noida hyderabad pune chennai remote hybrid
apply experience years responsibilities requirements qualifications preferred required skills ability strong excellent
good work working who what why how when where must should can may also including such other new key etc ltd pvt inc
product manager senior lead principal manage managing build building drive driving own owning define defining
about us benefits equal opportunity employer location salary ctc lpa we're you'll we'll if not all any more most
""".split())

def jd_wording(term, jd):
    m = re.search(LEX[term], jd, re.I)
    return m.group(0).lower() if m else term.lower()

def check_parse(cv_pdf, cv_docx, txt):
    issues, notes = [], []
    pages = pdf_pages(cv_pdf)
    notes.append(f"pages: {pages}")
    if pages and pages > 2:
        issues.append(f"PDF is {pages} pages (max 2)")
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", txt): issues.append("email not found in parsed text")
    if not re.search(r"\+?\d[\d\s-]{9,}", txt): issues.append("phone not found in parsed text")
    low = txt.lower()
    for h in SECTION_HEADINGS:
        if not re.search(r"(^|\n)\s*([a-z]+ )?(" + h + r")\b", low):
            issues.append(f"standard heading missing: {h}")
    if not re.search(r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4}\s*[-–]\s*(present|(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4})", low):
        issues.append("no 'Mon YYYY – Mon YYYY/Present' date ranges found")
    if cv_docx:
        z = zipfile.ZipFile(cv_docx)
        doc = z.read("word/document.xml").decode("utf8", "ignore")
        if "<w:tbl>" in doc or "<w:tbl " in doc: issues.append("docx contains a table (ATS risk)")
        if "<w:drawing" in doc or "<w:pict" in doc: issues.append("docx contains an image/drawing")
        for n in z.namelist():
            if re.match(r"word/(header|footer)\d*\.xml", n):
                t = re.sub(r"<[^>]+>", "", z.read(n).decode("utf8", "ignore")).strip()
                if t: issues.append(f"text inside {n} (ATS may drop it): {t[:60]}")
    return issues, notes

CONTACT_RX = r"(\+?\d[\d\s-]{9,}\d)|([\w.+-]+@[\w-]+\.[\w.]+)|(linkedin\.com/\S+)|(https?://\S+)"
EXP_ALLOW = set()  # total-experience figures come from the master's experience_totals

def bullets_from_raw(raw):
    out = []
    for chunk in raw.split("\u2022")[1:]:
        keep = []
        for line in chunk.split("\n"):
            if keep and (re.search(r"(19|20)\d\d\s*[-\u2013]\s*(present|[a-z]{3})", line, re.I) or re.fullmatch(r"\s*[A-Z &]{4,}\s*", line) or not line.strip()):
                break
            keep.append(line.strip())
        b = norm(" ".join(keep)).strip()
        if len(b.split()) >= 6: out.append(b)
    return out

def check_facts(cv_norm, m, raw=""):
    issues, reviews = [], []
    cv_norm = re.sub(CONTACT_RX, " ", cv_norm)
    mt = norm(" ".join(master_text(m)))
    mt_nums = set(re.findall(r"\d[\d,.]*\d|\d", mt))
    # numbers in CV not in master (ignore phone, years and GPA handled via master text)
    for n in sorted(set(re.findall(r"\d[\d,.]*\d|\d", cv_norm))):
        if n not in mt_nums and n.replace(",", "") not in {x.replace(",", "") for x in mt_nums}:
            if re.fullmatch(r"(19|20)\d\d", n) or n in EXP_ALLOW:
                continue
            issues.append(f"number '{n}' is not in the master resume")
    # bullets trace
    mb = [norm(b).lower() for b in master_bullets(m)]
    sents = bullets_from_raw(raw)
    summ = re.search(r"summary\s*(.*?)\s*(core competencies|skills|experience)\b", norm(raw), re.I)
    if summ:
        sents += ["[summary] " + x for x in re.split(r"(?<=[.!?])\s+(?=[A-Z])", summ.group(1)) if len(x.split()) >= 8]
    for s in sents:
        best = max((difflib.SequenceMatcher(None, s.lower(), b).ratio() for b in mb), default=0)
        tok = set(re.findall(r"[a-z]{4,}", s.lower()))
        cov = max((len(tok & set(re.findall(r"[a-z]{4,}", b))) / max(1, len(tok)) for b in mb), default=0)
        if best < 0.45 and cov < 0.55:
            reviews.append(f"check this line traces to the master: {s[:140]}")
    for rx, why in BANNED:
        mm = re.search(rx, cv_norm, re.I)
        if mm:
            issues.append(f"banned claim ({why}): ...{cv_norm[max(0, mm.start()-40):mm.end()+40]}...")
    head = cv_norm[:400].split("Summary")[0].split("SUMMARY")[0]
    for t in HEADER_FORBIDDEN:
        if re.search(re.escape(t), head, re.I):
            issues.append(f"header/headline says '{t}' (your policy forbids it)")
    return issues, reviews

LETTER_BANNED = [
 (r"writing to express my (keen )?interest|to whom it may concern|dear sir|dear madam|esteemed (organi[sz]ation|company)|i am passionate|passionate about|hard[- ]working|team player|go-getter|synerg", "generic cover-letter cliche"),
 (r"no (one|manager|tech lead) (reviews|checks)|pure execution|just execution", "never frame a move as a complaint about your current job"),
 (r"\bsalary|\bctc\b|\bhike\b|\bpolitics|\btoxic|\bboss\b", "never mention money or politics"),
 (r"\[[^\]]{0,40}\]|<[^>]{0,40}>|\bxx+\b|lorem|tbd\b", "unfilled placeholder"),
]

def check_letter(a, m):
    raw = pdf_text(a.letter) if a.letter.endswith(".pdf") else file_text(a.letter)
    txt = norm(raw)
    report = {"blocking": [], "review": [], "notes": []}
    if a.letter.endswith(".pdf"):
        pages = pdf_pages(a.letter)
        report["notes"].append(f"pages: {pages}")
        if pages != 1:
            report["blocking"].append(f"LETTER: must be 1 page (is {pages})")
    body = re.sub(CONTACT_RX, " ", txt)
    words = len(re.findall(r"[A-Za-z][A-Za-z'-]*", body))
    report["notes"].append(f"words: {words}")
    if not 220 <= words <= 420:
        report["blocking"].append(f"LETTER: {words} words; keep it 220-420")
    for label, val in (("company", a.company), ("role", a.role)):
        if val and val.lower() not in txt.lower():
            report["blocking"].append(f"LETTER: {label} '{val}' is never named")
    dated = re.sub(r"\b\d{1,2}(st|nd|rd|th)? (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4}\b", " ", txt, flags=re.I)  # the letter's own date
    fi, _ = check_facts(dated, m, "")
    fi = [x for x in fi if "header/headline" not in x]   # the role applied for may itself be 'Senior Product Manager'
    report["blocking"] += [f"FACT: {x}" for x in fi]
    for t in HEADER_FORBIDDEN:
        if re.search(re.escape(t), raw[:200], re.I):
            report["blocking"].append(f"FACT: the letter header says '{t}' (your policy forbids it)")
    for rx, why in LETTER_BANNED:
        mm = re.search(rx, txt, re.I)
        if mm:
            report["blocking"].append(f"LETTER: {why}: ...{txt[max(0, mm.start()-30):mm.end()+30]}...")
    if not re.search(r"\d", body):
        report["review"].append("LETTER: no number in the letter; lead with one measured result")
    if a.jd:
        jd = norm(file_text(a.jd)); hits, _ = jd_terms(jd)
        top = [t for t, n in sorted(hits.items(), key=lambda x: -x[1])][:8]
        covered = [t for t in top if find(LEX[t], txt)]
        report["notes"].append(f"top JD themes covered: {len(covered)}/{len(top)} ({', '.join(covered)})")
        if len(covered) < min(3, len(top)):
            report["review"].append("LETTER: touches fewer than 3 of the JD's top themes: " + ", ".join(t for t in top if t not in covered))
    ok = not report["blocking"]
    report["result"] = "PASS" if ok else "FIX BEFORE SENDING"
    if a.json:
        json.dump(report, open(a.json, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(report, indent=1, ensure_ascii=False))
    sys.exit(0 if ok else 1)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cv"); ap.add_argument("--docx"); ap.add_argument("--master", required=True)
    ap.add_argument("--jd"); ap.add_argument("--json")
    ap.add_argument("--letter"); ap.add_argument("--company"); ap.add_argument("--role")
    ap.add_argument("--policy", help="claims policy JSON (banned claims, forbidden header titles)")
    a = ap.parse_args()
    load_policy(a.policy)
    m = json.load(open(a.master))
    if a.letter:
        return check_letter(a, m)
    if not a.cv:
        ap.error("--cv or --letter is required")
    raw = pdf_text(a.cv) if a.cv.endswith(".pdf") else file_text(a.cv)
    cv = norm(raw)
    report = {"blocking": [], "review": [], "notes": []}
    pi, pn = check_parse(a.cv if a.cv.endswith(".pdf") else None, a.docx, raw) if a.cv.endswith(".pdf") else ([], [])
    report["blocking"] += [f"PARSE: {x}" for x in pi]; report["notes"] += pn
    fi, fr = check_facts(cv, m, raw)
    report["blocking"] += [f"FACT: {x}" for x in fi]; report["review"] += fr
    if a.jd:
        jd = norm(file_text(a.jd))
        hits, extra = jd_terms(jd)
        mt = norm(" ".join(master_text(m)))
        exact, syn, fix, gap = [], [], [], []
        for term, n in sorted(hits.items(), key=lambda x: -x[1]):
            w = jd_wording(term, jd)
            if w in cv.lower():
                exact.append(term)
            elif find(LEX[term], cv):
                syn.append(f"{term} (JD says '{w}')")
            elif find(LEX[term], mt):
                fix.append(f"{term} (JD says '{w}', x{n})")
            else:
                gap.append(f"{term} (x{n})")
        tot = len(hits) or 1
        report["keywords"] = {
            "jd_terms": len(hits),
            "exact_pct": round(100 * len(exact) / tot),
            "with_synonyms_pct": round(100 * (len(exact) + len(syn)) / tot),
            "master_supported_ceiling_pct": round(100 * (tot - len(gap)) / tot),
            "synonym_only": syn, "fix_now_supported_by_master": fix, "genuine_gaps": gap,
            "jd_tools_acronyms_to_review": [e for e in extra if e.lower() not in cv.lower()][:40],
        }
        report["blocking"] += [f"KEYWORD missing but master supports it: {x}" for x in fix]
        report["review"] += [f"KEYWORD only as synonym, mirror JD wording if true: {x}" for x in syn]
    ok = not report["blocking"]
    report["result"] = "PASS" if ok else "FIX BEFORE SENDING"
    if a.json:
        json.dump(report, open(a.json, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(report, indent=1, ensure_ascii=False))
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
