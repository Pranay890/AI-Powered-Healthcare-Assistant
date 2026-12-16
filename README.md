# DiagnoSense

**A local clinic workspace for exploring lab reports, checking sources and reviewing AI-assisted summaries.**

A reviewer can trace a measurement to the line it came from, compare it with a previous report and inspect the passage behind a generated explanation. A second person must approve a submitted summary before the application will export it.

[Quick start](#quick-start) · [Walkthrough](#walkthrough) · [Architecture](#architecture) · [Evaluation](#evaluation) · [Data handling](#data-handling)

![DiagnoSense dashboard showing the guest workspace, report and symptom actions, sample activity and reference library](docs/screenshots/dashboard.png)

> [!IMPORTANT]
> **Use synthetic data only.** This educational project has no clinical validation. It cannot diagnose conditions, assess emergencies or recommend treatment. Its local SQLite database is unencrypted.

## What you can do

| Workflow | What the application does |
| --- | --- |
| Review reports | Accepts pasted text, selectable-text PDFs, and JPEG or PNG images. Extracts labelled results, units, printed ranges and source lines for nine lab measurements. |
| Explore symptoms | Searches a shared reference library from a plain-language description. Users can restrict results to linked MedlinePlus summaries. |
| Inspect evidence | Shows up to four matching passages. Optional Gemini drafts include numbered citations and supporting quotations. Each quote must appear in the cited passage. |
| Compare reports | Orders two reports for the same case by collection date. Calculates differences only for unambiguous numeric pairs with matching units. |
| Organize clinic work | Supports clinic accounts, owner invitations, staff and reviewer roles, shared history, personal bookmarks, filters and workspace search with **Ctrl/Cmd + K**. |
| Approve a summary | Records submissions, requests for changes, revisions and independent approval. Approved JSON exports include the reviewed text, source snapshots and event history. |

## Quick start

Tested on Windows with Python 3.11, Node.js 24, npm 11 and Git. Chrome is required for the automated browser test. Local search works without a Gemini key. The first run needs network access for dependencies and MiniLM weights.

From PowerShell, run the following commands in a new checkout.

```powershell
git clone https://github.com/Pranay890/GenAI-Powered-Multimodal-Healthcare-Assistant-with-RAG.git DiagnoSense
Set-Location DiagnoSense
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m rag.indexer
.\run-clinic.cmd
```

Open [the dashboard](http://127.0.0.1:8000) or [interactive API docs](http://127.0.0.1:8000/docs). The launcher builds the Next.js export if missing, then starts FastAPI on loopback. Stop it with **Ctrl+C**. On later runs, launch `run-clinic.cmd` directly.

<details>
<summary><strong>Enable Gemini for image transcription and cited explanations</strong></summary>

Copy the blank template once. Preserve any existing configuration.

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item .env.example .env }
```

Edit `.env` locally. Set `GOOGLE_API_KEY` and optionally `GEMINI_MODEL`. Run `.\.venv\Scripts\python.exe check_models.py` to list models available to your account. Restart the service and choose **Use Gemini for cited explanations** in the form. Provider requests may consume API quota.

The server reads the key. Keep it out of frontend configuration, screenshots, issues and commits. Review [data handling](#data-handling) before enabling cloud processing.

</details>

<details>
<summary><strong>Run the frontend in development mode</strong></summary>

Keep FastAPI running on port 8000. In a second PowerShell window, start the Next.js development server from the repository root.

```powershell
Set-Location frontend
npm ci
npm run dev
```

Use [127.0.0.1:3000](http://127.0.0.1:3000) consistently for local development. Run `npm run check` and `npm run build` after frontend changes to update the static site on port 8000. Restart FastAPI after Python changes.

The original [Streamlit demo](app.py) is still available with `.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1`. The clinic account, comparison and approval features use the Next.js workspace.

</details>

## Walkthrough

### 1. Check a source

Open **Report analysis** and load **Baseline measurements**. Choose **Search references**. Expand a test name to check the source line. Open a matched passage to inspect or bookmark it. Try an unrelated request such as `reset my password` in **Symptom review** to see the no-match behavior.

![Report results showing extracted values, units, printed ranges and the local references used for a fictional case](docs/screenshots/evidence.png)

The parser recognizes hemoglobin, HbA1c, TSH, WBC, RBC, platelets, hematocrit, fasting glucose and glucose. It works best with one labelled measurement per line. Complex tables, scanned PDFs and OCR errors can cause missing or incorrect results.

| Input | Supported limits |
| --- | --- |
| Text | Up to 24,000 report characters or 2,250 symptom characters |
| PDF | Up to 5 MiB, 1–20 readable pages, no encryption or blank pages |
| JPEG or PNG | Up to 5 MiB and 12 megapixels, with Gemini enabled |

### 2. Compare two visits

Choose **Sign in → Create clinic**. Set a username and a password of at least 12 characters. There are no default accounts. Guest work is temporary, so create the following two reports after signing in.

| Sample | Case code | Collection date |
| --- | --- | --- |
| Baseline measurements | `CASE-12` | 2026-01-02 |
| Follow-up measurements | `CASE-12` | 2026-02-02 |

Open **Compare**, select both reports and choose **Compare results**. The sample HbA1c values move from 5.7% to 5.9%, a difference of **0.2 percentage points**. The application skips arithmetic for repeated tests, missing units, unequal units and qualified values such as `<0.1`. It does not convert units or interpret the change.

![Comparison of two dated sample reports for CASE-12 with TSH and HbA1c values shown in chronological order](docs/screenshots/compare.png)

### 3. Test independent review

1. In **Account**, the owner creates a single-use reviewer invitation. It expires after 24 hours.
2. In a separate browser profile or private window, select **Sign in → Join clinic** and register the reviewer using the invitation.
3. As the author, open **History**, select a report with supporting sources, write a summary and choose **Submit for review**.
4. As the reviewer, open **Review queue**. Check the measurements and evidence. Enter a decision note and approve the summary or return it for edits. Use **Refresh** to retrieve another member’s changes.

![Clinic review queue showing the approved sample report after revision](docs/screenshots/queue.png)

[View the mobile queue](docs/screenshots/mobilequeue.png) · [View the report input form](docs/screenshots/report.png)

## Architecture

The [Next.js interface](frontend/app) calls [FastAPI](api.py) on the same origin in the built application. The server handles file parsing, retrieval, optional generation and clinic access. Reference material and clinic records follow separate paths.

```mermaid
flowchart TB
    UI["Next.js clinic workspace"] <--> API["FastAPI"]
    API --> Cases["Report and symptom intake"]
    API --> Auth["Clinic membership and review"]
    API --> Search["Reference search"]
    Cases --> PDF["Text and PDF parsing"]
    Cases -.->|Opt-in| OCR["Gemini transcription"]
    PDF --> Labs["Lab measurements"]
    OCR --> Labs
    Auth <--> DB[("SQLite · clinic records")]
    Search <--> Index[("Shared reference index")]
    classDef local fill:#e4f6f3,stroke:#088479,color:#143d42
    classDef cloud fill:#eeeafe,stroke:#7052b2,color:#402c72
    class UI,API,DB,Index local
    class OCR cloud
```

### Retrieval and generation

```mermaid
flowchart TB
    Query["Report or symptom text"] --> Normalize["Expand aliases and split windows"]
    Corpus["Shared documents"] --> Passages["Passages with source labels"]
    Normalize --> Dense["MiniLM and FAISS"]
    Normalize --> Lexical["BM25 term matching"]
    Passages --> Dense
    Passages --> Lexical
    Dense --> Rank["Filter and rerank up to four matches"]
    Lexical --> Rank
    Rank -->|No match| Stop["Skip generation"]
    Rank -->|Local search| Evidence["Show excerpts"]
    Rank -->|Cloud enabled| Gemini["Gemini structured draft"]
    Gemini --> Check{"Valid IDs and quotes?"}
    Check -->|No| Evidence
    Check -->|Yes| Notes["Show cited notes and excerpts"]
    classDef local fill:#e4f6f3,stroke:#088479,color:#143d42
    classDef cloud fill:#eeeafe,stroke:#7052b2,color:#402c72
    class Rank,Evidence,Notes local
    class Gemini cloud
```

1. **Index.** [The indexer](rag/indexer.py) builds 16 passages from four [linked lab summaries](Data/lab_notes.json) and 12 selected entries in the [sample handbook](Data/medical_guidelines.pdf). It normalizes 384-dimensional MiniLM embeddings, caches vectors and source metadata locally, and rebuilds the FAISS inner-product index when needed.
2. **Retrieve.** [The retriever](rag/retrieve.py) normalizes aliases, splits long queries into overlapping 64-word windows and scores candidates using cosine similarity and BM25. It can limit matches to linked summaries, penalizes redundant passages and returns up to four distinct matches.
3. **Generate or abstain.** [The backend](backend.py) skips draft generation when retrieval finds no matches. With cloud mode enabled, Gemini receives the input and selected excerpts. Malformed responses, unsupported citation IDs, quote mismatches and provider failures leave the local evidence available.
4. **Verify.** A matching quote proves only that the text exists in the retrieved passage. The reviewer must still check whether it supports the explanation. MedlinePlus passages are local paraphrases with links to the originals.

To extend the shared library, put reviewed, non-patient, text-based PDFs in `Data/references/`. The indexer records filenames and page numbers, splits additional PDFs into 90-word windows with 15 words of overlap, and fingerprints the input files. Run `python -m rag.indexer` inside the virtual environment to force a rebuild. The bundled CSV examples do not drive the answers.

### Review lifecycle

```mermaid
flowchart LR
    Draft -->|Submit| Pending["In review"]
    Pending -->|Return| Edits["Needs edits"]
    Edits -->|Resubmit| Pending
    Pending -->|Approve| Approved
    Approved --> Export["JSON export"]
    classDef done fill:#e4f6f3,stroke:#088479,color:#143d42
    class Approved,Export done
```

[Clinic rules](clinic.py) check membership, authorship, role and record version on the server. Staff can submit their own work. Owners and reviewers can decide on someone else’s submission. The service rejects stale decisions, self-approval and attempts to export unapproved records.

| Module | Responsibility |
| --- | --- |
| [`api.py`](api.py) | Request validation, upload routing, analysis and serving the static frontend |
| [`clinic.py`](clinic.py) | Sessions, invitations, clinic-scoped history, bookmarks, review events and export |
| [`labs.py`](labs.py) | Deterministic extraction and decimal arithmetic for comparable measurements |
| [`utils/`](utils/) | Text extraction from [PDFs](utils/pdf_utils.py) and [images](utils/ocr.py) |
| [`evaluate.py`](evaluate.py) | Reproducible comparison of four retrieval strategies |

See [architecture and product notes](ARCHITECTURE.md) for implementation details, historical context and proposed future work.

## Evaluation

### Verification results

| Check | Result | Scope |
| --- | --- | --- |
| Python suite | **22 passed** | [Retrieval and citations](test_rag.py), [API validation](test_api.py), [clinic isolation, comparison and review](test_clinic.py) |
| Frontend | **Passed** | Clean dependency install, strict TypeScript check and Next.js production build |
| Browser workflow | **Passed** | Two independent Chrome sessions, reviewer invitation, persistence, comparison, return, resubmission, approval, JSON export, re-login and mobile width |
| Original retrieval smoke test | **10/10 hits · 5/5 correct no-matches** | Original 15 synthetic prompts |

The automated run uses temporary clinic databases. Browser tests disable Gemini, and the Python suite simulates provider responses for generation and failure cases. Live model availability and image transcription are outside these results.

### Retrieval benchmark

The [development set](evaluate.py) has 64 supported prompts across 16 targets and 36 unsupported prompts. All four strategies run against the same bundled corpus.

| Search strategy | Hit@3 | MRR@3 | Correct no-match |
| --- | ---: | ---: | ---: |
| Previous search | 59/64 | 0.922 | 36/36 |
| BM25 with aliases | 64/64 | 0.961 | 36/36 |
| Dense with aliases | 53/64 | 0.820 | 36/36 |
| **Hybrid with reranking** | **64/64** | **1.000** | **36/36** |

**Hit@3** counts prompts whose expected label appears in a source title or passage among the top three. **MRR@3** averages the reciprocal of the first matching rank, with zero for misses. **Correct no-match** counts unsupported requests that returned no passages.

The examples informed tuning. The scores describe this small development set and do not establish generalization, clinical accuracy or the quality of generated explanations.

### Reproduce the checks

Run from the repository root after setup. The browser test uses installed Chrome and `playwright-core`. It opens a temporary server and disables the Gemini key for that process.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe evaluate.py
npm --prefix frontend run check
npm --prefix frontend run build
.\.venv\Scripts\python.exe browser_test.py
```

To regenerate the screenshots, set `CLINIC_SCREENSHOTS` to an empty local directory before running [the browser test](frontend/clinic-test.cjs). Review each image before publishing it.

## Data handling

| Mode | What leaves the application or persists |
| --- | --- |
| Guest | Analyses and bookmarks stay in tab memory until reload. Activity charts use simulated dates and counts. |
| Signed in | Clinic members share saved cases. Bookmarks belong to individual accounts. SQLite stores account data, case codes, extracted lines, results, citations, summaries and review events. |
| Local search | After model setup, retrieval runs locally. The application does not add uploads to the reference index or save original files as case attachments. |
| Gemini opt-in | Google receives submitted text and matched passages for generation. For image input, Google receives the image for transcription before retrieval. API usage may incur charges. |
| Approved export | A downloaded JSON file contains the approved summary, record and review history. Keep exports private. |

The default database is `.clinic/clinic.db`. `CLINIC_DB` can override its path. Sessions expire after eight hours. Passwords use salted scrypt verifiers. The shared reference library is visible to guests and all clinics. Keep credentials, databases, backups, exports and private documents outside version control. The service is intended for local demonstrations only.

## License

[MIT](LICENSE) · [Pranay Patil](https://github.com/Pranay890)
