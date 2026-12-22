# Portal preview
Serve the directory with any static HTTP server, e.g. from repository root:
`python -m http.server 8000 --directory portal`.
Open the HTTP endpoint in a browser. No external dependencies, tracking or credentials are used at runtime.

Tests:
- `node --test portal/unit_test.cjs` (logic only).
- `python portal/smoke_test.py` with Playwright and a working Chromium executable (override CHROMIUM_PATH as needed). Uses synthetic in-memory fixtures only.

The real reviewed snapshot remains empty. A record entering this snapshot must have human-reviewed publication approval, exact evidence ID, claim, source, locator, limitations, status 'reviewed', and review PR URL. Client-side checks guard display shape and URLs, not the authenticity of approval. The base evidence schema only permits provisional records; a trusted publication/export mechanism and reviewer approval verification must be designed and independently reviewed before deploying a nonempty snapshot.

Do not publish a PR branch, enable Pages from an unreviewed branch or treat structural CI as factual approval. Use a reviewed deployment from a protected main branch when safeguards are confirmed.

## Temporary publication lock
The production loader now rejects **every nonempty snapshot** even if individual record metadata passes validation. This intentionally blocks release until independent maintainers approve a trusted export workflow. The timeline uses explicit year fields only; the evidence relationship view uses explicitly recorded source-to-source edges (corroborates, contradicts, contextualizes). It never infers a relationship from names, dates or organizations. The data model is still provisional and the public snapshot remains empty.

Logic tests run with `node --test portal/unit_test.cjs`. Browser tests in `portal/smoke_test.py` require a working Chromium executable and verify the empty state and publication lock. Do not remove the lock as a workaround for previews; use synthetic test data in an isolated local preview only.
