# How the pipeline works

The pipeline runs as a scheduled AI task at 6:51 AM IST every day, with a short "questions to confirm" email at 6:04 AM. Both are written as plain-language instructions to Claude, with the tools in this repo doing the deterministic checks.

## 1. Collect
New roles come from job-alert emails, recruiter mails and links I email myself. Login-walled job pages are never scraped: when a listing needs a login, the run looks for the same role on the company's careers page or an applicant-tracking site, or keeps just the link.

## 2. Score (0–100) and tier

| Part | Points | What earns them |
| --- | --- | --- |
| Lane fit | 30 | Core lane (fintech PM, AI PM in financial services) 30; adjacent 20; generalist 10 |
| Seniority | 20 | Matches 6–10 years 20; one level off 12; two levels off 5 |
| Domain match | 20 | Share of the role's domain must-haves my master resume genuinely covers |
| Location | 10 | Home city or remote 10; another city hybrid 6; relocation abroad 2 |
| Company tier | 10 | Strong product company or top bank digital team 10; mid-size 6; unknown 3 |
| Referral path | 10 | Connections shown on the alert 10; a likely alumni path 5 |

Tier A is 75 and above, Tier B 60–74, Tier C below 60 (logged and skipped).

## 3. Prepare (Tier A, plus the best Tier B on a quiet day)
Six files per role, in the role's own folder: CV (.docx and .pdf), cover letter (.docx and .pdf), the prep pack (PDF) and a JD link file.

- **CV:** tailored from the master resume only, then gated by `ats_check.py` until it prints PASS (at most 3 rounds; a failure is reported, never hidden).
- **Cover letter:** one page, five short paragraphs (result first, the top requirement with proof, two more requirements, why this company, close), gated by `ats_check.py --letter`.
- **Prep pack:** a snapshot with the fit score and check results; the job description decoded into Strong / Bridge / Gap rows with proof for each; company research with dated, linked sources; six likely questions, each answer opening with a one-line conclusion; a 60-second pitch; "why leave, why us" and the HR round; a referral note; a product pitch for the company.

## 4. Learn
- **Skill gaps log:** every genuine gap is logged by theme. A theme becomes "worth working on" once it appears in 3+ roles in 30 days, or in any Tier A role.
- **Questions sheet:** a question is created whenever a gap might really be a wording problem ("do you do this, but the master doesn't say so?"). Each question lists the job-description signals that make it urgent.

## 5. Ask only what matters today

| Field | Values |
| --- | --- |
| Status | Pending · Needed now · Answered, to fold in · Done |
| Before applying? | Apply now, answer later (the default) · Answer first (hold, max 24h) · Hold expired, applied anyway |
| Answer by | A date, only for holds |

- A question becomes **Needed now** when a live role's description matches its signals; it drops back to Pending when all those roles are skipped, rejected or more than 21 days old.
- **Holds** are rare by design: only a Tier A role, only when the answer could turn one of the job's top three requirements from Bridge or Gap to Strong, at most two per role, and they expire after 24 hours. Then the application goes out with the files already built.
- I answer by replying to the morning email with lines like `Q05: ...`. The next run records the answer. Answers are folded into the master resume by hand, after review, never automatically.
- **Refresh:** once an answer is in the master, roles not yet applied to get a new CV and cover letter, and roles in interviews get a refreshed prep pack. Old files are kept, never overwritten.

## 6. Digest
One email to me: questions to answer today (holds first), the day's roles with check results and links, follow-ups, gaps worth working on, and a timed practice case.

## Guardrails
The run never applies on my behalf, never emails anyone but me, never signs in to job sites, and never edits the master resume.
