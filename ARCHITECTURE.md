# DiagnoSense | From demo to a clinic product

## Current local implementation through Phase 6

The Next.js static export calls a FastAPI service on loopback. The Streamlit version remains a legacy demo. Only the Next.js workspace implements the account, comparison and review flows. See [README.md](README.md) for setup.

| Phase | Code | Behavior |
| --- | --- | --- |
| 3 | clinic.py, account.tsx | Local SQLite, scrypt password verifiers, one-time invitations, HTTP-only session cookies, shared clinic history and per-member bookmarks |
| 4 | labs.py, comparison.tsx | Labelled line extraction, printed ranges and source lines, date ordering and same-case differences with matching units |
| 5 | rag/retrieve.py, evaluate.py | Alias normalization, BM25 and dense scores, eligibility filters, redundant passage penalty, index fingerprint, benchmark and citation checks |
| 6 | clinic.py, review.tsx | Draft, pending, returned and approved states, independent reviewer, version checks, decision history and approval-gated JSON export |

Extraction supports hemoglobin, HbA1c, TSH, WBC, RBC, platelets, hematocrit, fasting glucose and glucose in common single-line formats. It does not infer missing values, convert units, reliably handle arbitrary tables or visually confirm OCR. Values and ranges need verification. Review approval applies to the submitted summary. The draft, supporting excerpts and audit trail accompany the export for inspection.

All members of a clinic can read its records. The owner invites users and can review another author’s work. The service checks membership on record access and never accepts an organization ID from a form for authorization. SQLite is local and unencrypted. The app is a synthetic-data demonstration. External deployment, operational monitoring and subscriptions are outside this implementation.

### Retrieval development results

| Method | Hit@3 | MRR@3 | Correct no-match |
| --- | ---: | ---: | ---: |
| Previous search | 59/64 | 0.922 | 36/36 |
| BM25 with aliases | 64/64 | 0.961 | 36/36 |
| Dense with aliases | 53/64 | 0.820 | 36/36 |
| Revised hybrid | 64/64 | 1.000 | 36/36 |

The development cases were used during tuning. Positive labels refer to source titles or exact passages. Four variants per positive target reuse a small library. This measures retrieval on known cases, not generalization, medical correctness or generated claim quality. A held-out expert review is still needed.

The following original product plan describes the baseline and longer-term work.

## The first customer and the job

Pilot with an outpatient clinic or diagnostic lab that answers repetitive questions after releasing reports. Interview the staff who handle those questions and collect a list of frequent topics without patient details. Start with CBC, TSH and HbA1c. Validate demand by timing a manual response and a reviewed draft on the same fictional cases.

A staff member selects a report, confirms the extracted test names and receives a plain-language draft with the relevant clinic references beside it. They edit, approve or reject the draft. A missing or conflicting reference routes the question to a human. The clinic controls which handouts are current. Never auto-send an answer.

Two useful follow-ons are a pre-visit question list based on patient-selected topics and an internal search tool for clinic instructions. Defer personalized diagnosis, symptom triage, medication advice and patient-facing automation. They require different evidence, oversight and risk analysis.

## Architecture audit

| Area | Original checkout | Local implementation | Product gap |
| --- | --- | --- | --- |
| Interface | Streamlit called Gemini directly. Fixed percentage bars appeared for every case. | Explicit submit, local search by default, optional Gemini, traceable excerpts. | Reviewer workspace, correction and approval history. |
| Service | Two independent prompts. backend.py failed at import without a key. | Both input paths call backend.analyze. Provider access is lazy. | Authenticated API, per-organization authorization and durable jobs. |
| Input | Duplicate PDF readers and incompatible image helpers. Upload reruns could call the model again. | Shared pypdf path and cloud image transcription, size checks and no automatic resubmission. | Sandboxed parsing, document quality detection, OCR confirmation and deletion policy. |
| Retrieval | Import-time indexing, no query path, inactive checkbox and an opaque pickle. | Versioned vector cache, local MiniLM, FAISS, keyword reranking, overlapping windows, top four and no-match handling. | Filter eligible sources before ranking, retain immutable versions, support revocation and evaluate with held-out cases. |
| Evidence | Three-page demo handbook and 22 toy CSV rows, no documented clinical review. | Four linked lab notes plus 12 selected handbook bullets. No medication table, treatment or remedy section. | Replace the handbook with clinic-approved material with an owner, scope, language, expiry date and review history. |
| Generation | Requested disease probabilities without a calibrated model. | Structured notes with source IDs and verbatim quote checks. Local fallback on failure. | Detect unsupported paraphrases, medication requests, missing context and conflicting evidence. Require human review. |
| State | Unused in-memory history, empty model and preprocessing modules. | Shared public reference cache only. No persistent user history. | Workspace membership, case ownership, tenant-scoped audit events, retention controls. |
| Operations | Incomplete dependencies, no tests, committed binary cache files. | Private environment, pinned direct dependencies, tests and a retrieval benchmark. | CI, deployment, monitoring, incident process, backups and recovery exercises. |

## Target architecture

~~~text
Staff browser -> authenticated application API -> organization membership and role check
                         |             |
                         |             +-> PostgreSQL + pgvector with tenant policies
                         +-> private object storage -> queued parsing worker
                                                       |
                review queue <- cited draft <- retrieval from active approved sources
                     |
                approved export + minimal audit event
~~~

Keep the FastAPI application modular. Introduce one worker for long-running jobs and extend the Next.js interface with a clinical review queue. Measure demand before moving to a distributed system.

* Separate the knowledge ingestion job from case processing. Ingestion creates a document version, page spans, embeddings and a review record. Only approved, active versions are searchable. Patient documents never enter this shared corpus.
* Record organizations, memberships, cases, uploads, document versions, passages, drafts, citations, reviews and audit events. Derive tenant identity from authenticated membership. Apply it to database rows, files, jobs, caches and retrieval. Test isolation across two fictional organizations.
* Keep original PDF page coordinates, OCR confidence where available, units and the printed comparison range. Present uncertain fields for correction. Pass the minimum confirmed text to the language model. Preserve the source version, quote, prompt version and model on each draft.
* Handle retries with idempotent job IDs, bounded backoff, a failed-job queue and human fallback. Track latency and provider cost per approved draft without storing patient text in metrics. Set organization quotas before enabling paid usage.
* Before processing real records, arrange clinical review, jurisdiction-specific privacy and regulatory review, provider and retention review, access controls, deletion testing and an incident plan. This repo is not approved for patient use.

## Portfolio and pilot milestones

1. **Show retrieval quality.** Demonstrate one lab explanation, one out-of-scope request and one rejected citation. Expand to a frozen, independently labelled set of 100 or more synthetic questions with abbreviations, OCR mistakes, multiple findings, negation and unrelated queries. Split by document. Compare keyword-only, dense-only and hybrid retrieval on identical cases. Report passage Hit@3, MRR, unsupported answer rate, p95 latency and cost.
2. **Show review quality.** Add a report viewer with source highlighting and correction controls. Have reviewers label each claim supported, unsupported or missing context. Count wrong units, changed values, unsupported claims and corrections. Exact quote validation alone cannot measure these failures.
3. **Show a viable service.** Add tenant boundaries, document approval, queue handling, review records and a usage ledger. Test replayed jobs, revoked sources and access across organizations. Keep a recorded synthetic demo and reproducible evaluation in the repository.
4. **Validate willingness to pay.** Compare median handling time, reviewer edits, rejection rate, repeat questions and cost per approved draft against the manual workflow. Test a monthly clinic subscription with a volume allowance only after the clinic confirms measurable value. Stop the pilot for isolation failures or harmful drafts and investigate.

## Evidence and current limits

The development set in evaluate.py includes ten positive prompts and five negative prompts. The local run achieved 10/10 Hit@3, 1.000 MRR@3 and 5/5 no-match decisions. Several positives use a whole handbook section as the label. This is a regression check on a small known corpus. It does not measure correctness on new reports, clinical accuracy or real-world risk.

The four summaries in Data/lab_notes.json link to MedlinePlus pages on [CBC](https://medlineplus.gov/lab-tests/complete-blood-count-cbc/), [TSH](https://medlineplus.gov/lab-tests/tsh-thyroid-stimulating-hormone-test/), [HbA1c](https://medlineplus.gov/lab-tests/hemoglobin-a1c-hba1c-test/) and [lab results](https://medlineplus.gov/lab-tests/how-to-understand-your-lab-results/). Quotes shown in the application refer to local passages, which may be summaries. Follow each link to inspect the original publication.
