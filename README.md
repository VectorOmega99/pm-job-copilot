# PM Job Copilot

A truth-first job-application system I built for my own job search, with Claude as my pair-builder. Every morning it turns new job descriptions into a tailored CV, a cover letter and an interview prep pack, and it **refuses to let anything go out that my own record doesn't support**.

I'm a product manager in regulated Indian fintech (broking, payments, digital banking). I built this because AI made tailoring fast, but fast tailoring tends to drift into claims you can't defend in an interview. So the core of this project is a quality gate, not a generator.

> In daily use since 24 Nov 2026. This repo holds the reusable parts. My own master resume, tracker, prompts and personal data are not in it; every example uses a fictional person.

## What it does, every morning

```mermaid
flowchart LR
    A[Job alerts and JDs<br/>email, portals, my own notes] --> B[Filter and dedupe]
    B --> C[Score 0-100<br/>lane, seniority, domain,<br/>location, company, referral]
    C -->|Tier C| L[Log and skip]
    C -->|Tier A / top B| D[Tailor CV from the<br/>master resume only]
    D --> E{ats_check.py<br/>PASS?}
    E -->|no: fix and rebuild| D
    E -->|yes| F[Cover letter]
    F --> G{ats_check.py --letter<br/>PASS?}
    G -->|no| F
    G -->|yes| H[Prep pack<br/>BLUF answers, company research,<br/>stories, HR round]
    H --> I[Log: tracker, skill gaps,<br/>questions for me]
    I --> J[Morning digest email]
```

## The product decisions behind it

1. **One source of truth.** `master_resume.json` holds every fact I'm allowed to claim. Each CV is rebuilt from it; never from a previous variant, because variants drift.
2. **A gate, not a suggestion.** `ats_check.py` blocks any number not in the master, any claim my policy file bans, and any job-description keyword the master supports but the CV forgot. It separates *"fix now"* (a tailoring miss) from *"genuine gap"* (never add it; log it).
3. **Gaps become a learning backlog.** Genuine gaps are logged by theme. A theme that keeps recurring across job descriptions becomes something to study or build.
4. **Questions instead of guesses.** When a fact is missing, the system asks me a short question instead of inventing an answer, and ranks the questions by which live application needs them.
5. **Apply now, answer later.** Open questions never block an application. The one exception is a 24-hour hold for a top-tier role, when a single answer would turn one of the job's top three requirements from a gap into a strength.
6. **Personal wording rules as code.** Claims I must never overstate (for example, full P&L ownership) live in a policy file and are enforced on every document.

## What's in this repo

| Path | What it is |
| --- | --- |
| `tools/ats_check.py` | The quality gate for CVs and cover letters (parse, keywords, facts, policy) |
| `tools/make_cv.js` | ATS-safe CV builder: single column, Calibri, A4, no tables or images |
| `tools/letter.js` | Cover-letter builder with the same look as the CV |
| `examples/` | A fictional master resume, job description, claims policy, the built CV and letter, and both check reports |
| `docs/pipeline.md` | How the daily pipeline, the question triage and the hold rule work |

## Try it

Needs Python 3, Node 18+ with the `docx` package, `pdftotext`/`pdfinfo` (poppler) and LibreOffice for PDF conversion.

```bash
npm install docx
node tools/make_cv.js examples/cv_spec.sample.json cv.docx
soffice --headless --convert-to pdf cv.docx
python3 tools/ats_check.py --cv cv.pdf --docx cv.docx \
  --master examples/master_resume.sample.json \
  --jd examples/jd.sample.txt \
  --policy examples/claims_policy.sample.json

node tools/letter.js examples/letter_spec.sample.json letter.docx
soffice --headless --convert-to pdf letter.docx
python3 tools/ats_check.py --letter letter.pdf --company "Acme Pay" --role "Product Manager" \
  --master examples/master_resume.sample.json --policy examples/claims_policy.sample.json
```

Sample result on the fictional CV (`examples/sample_cv_report.json`): **PASS**, 88% of the job description's terms matched exactly and 96% with synonyms, which equals the 96% ceiling the master resume can truthfully support. The one genuine gap is listed rather than added.

## What the checker catches

| Check | Example |
| --- | --- |
| Untraceable number | A CV says "cut costs by 42%" but no 42 exists in the master: **blocked** |
| Banned claim | "Owned the P&L" when the policy says only CAC and ROI: **blocked** |
| Tailoring miss | The job asks for "acceptance criteria", the master has it, the CV doesn't: **blocked** |
| Genuine gap | The job asks for something the master doesn't support: **listed, never added** |
| Cover-letter hygiene | Over one page, clichés ("I am writing to express my interest"), unfilled [placeholders], salary talk: **blocked** |
| Parse risk | Tables, images, text in headers, missing standard headings, more than 2 pages: **blocked** |

## What I'd do next

- Re-score the keyword lexicon from the roles that actually led to interviews.
- A small UI for answering the morning questions instead of replying by email.
- Run the gate as a pre-send hook in the email client, so nothing unchecked can be attached.

## Built with

Python, Node and the `docx` library; Claude (Anthropic) as pair-builder for code, prompts and the daily scheduled run. Product decisions, rules and data are mine.

MIT licence.
