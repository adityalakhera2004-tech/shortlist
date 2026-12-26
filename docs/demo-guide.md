# Demo guide

A 7–8 minute walkthrough. With the TF-IDF engine (the default for the demo
launchers and Docker), every score on screen is deterministic and matches
[benchmarks.md](benchmarks.md).

## Start

| Option | Command | Opens |
|---|---|---|
| Docker | `docker compose up --build` | http://localhost:8080 |
| One-click (Windows) | `scripts\start-demo.bat` | http://localhost:5173 |
| One-click (macOS/Linux) | `./scripts/start-demo.sh` | http://localhost:5173 |

The one-click launchers need Python 3.10–3.13 and Node.js 18+. The first run
installs dependencies (2–4 minutes, needs internet); later runs start in
seconds and work offline. Check that the top-right badge reads **TF-IDF
cosine**.

## Script

**1. The problem (30 s).** Recruiters skim each resume for seconds, and
keyword filters reject people who describe the right skills in different
words. Shortlist ranks a batch in about a second and shows the evidence
behind every score.

**2. Job description analysis (1 min).** The *Senior React Developer*
template is loaded. Point at *Detected requirements*: 21 must-have, 3
nice-to-have (dashed, half weight), 2 soft skills, and key phrases. Click
*Data Scientist*: the tags update in about half a second. Optionally, type
`Nice to have: Rust` at the end and watch Rust appear under *Nice to have*.
Switch back to *Senior React Developer*.

**3. Upload and validation (1 min).** Drag in the 8 PDFs from
`samples/resumes/` and everything in `samples/error-tests/`. `resume.txt` is
rejected in the browser immediately. The other broken files look valid, so
the server will catch them.

**4. Live screening (1 min).** Click *Screen*. Status updates per file and
candidates appear as they are scored. Expected order: Maya Chen 70 ·
Sofia Alvarez 27 · Daniel Okafor 19 · Hannah Brooks 18 · Arjun Mehta 5 ·
Lukas Brandt 3 · Priya Raman 1 · Wei Zhang 1. Scroll down: each broken file
shows its exact reason (scanned image, password-protected, damaged, not a
real PDF, not a real Word file).

**5. Explainability (2 min).** Open Maya Chen:

* The header shows the formula, `60% × 64 semantic + 40% × 78 keyword = 69.5`.
* *Why this score*: 22 of 23 required skills.
* *Skills*: hover a green chip to see the resume sentence it came from.
  Dashed chips are inferred (server-side rendering via Next.js).
* *Requirement evidence*: the best resume line per requirement, with shared
  words highlighted.
* *Source*: the exact extracted text.
* Use `→` / `←` to move between candidates and `Esc` to close.

**6. Filters and re-weighting (1 min).** Set *Minimum match* to 20, and a
cut-off line appears on every bar. Move *Score weighting* to 40/60: Maya goes
from 70 to 72 and the list re-ranks without a server request. Filter
*has TypeScript*, then click the chip to flip it to *missing*. Click *Reset*,
then *Export CSV*.

**7. DOCX and a second role (30 s).** Drop
`samples/resumes/docx/priya_raman_resume.docx` alongside the PDFs, switch to
*Data Scientist* and click *Rescreen*. Priya's PDF (74.3) and her Word file
(74.1) take the top two places: same candidate, same result, whatever the
format.

**8. Under the hood (optional).**

* `http://localhost:8000/api/docs` lists the endpoints.
* `http://localhost:8000/api/metrics` shows stage latencies and failure
  counts.
* `make test` (or `scripts/run-tests.*`) runs the suites.

## Expected overall scores (TF-IDF, the 8 sample PDFs)

| Candidate | Senior React | Data Scientist | Backend (Python) | Platform |
|---|---|---|---|---|
| Maya Chen | **69.5** | 2.3 | 9.4 | 3.2 |
| Priya Raman | 1.3 | **74.9** | 2.6 | 3.2 |
| Arjun Mehta | 4.6 | 4.5 | **75.3** | 24.8 |
| Lukas Brandt | 2.5 | 1.8 | 23.6 | **88.1** |
| Wei Zhang | 1.3 | 36.5 | 5.2 | 6.3 |
| Daniel Okafor | 18.8 | 1.8 | 23.7 | 10.7 |
| Sofia Alvarez | 26.9 | 0.0 | 0.0 | 1.6 |
| Hannah Brooks | 17.6 | 1.0 | 0.8 | 0.0 |

These are pinned by `backend/tests/test_golden.py`. TF-IDF fits its
vocabulary per batch, so a different set of files shifts semantic scores by a
few tenths. Years of experience are computed from today's date and drift over
time.

## Troubleshooting

| Problem | Fix |
|---|---|
| Badge says **API offline** | The API process stopped; restart the launcher or `docker compose up` |
| Badge says **Loading model** | `--minilm` / `SHORTLIST_ENGINE=minilm` only: the model is loading (first run downloads it) |
| "Port 5173/8080 is already in use" | A previous run is still up; stop it (`docker compose down` or close its windows) |
| Python 3.14 errors | Some pinned packages don't support it yet; install Python 3.12 |
| Anything else | Delete `backend/.venv` and `frontend/node_modules`, then rerun the launcher with internet |
