# Portal preview
Serve the directory with any static HTTP server, e.g. from repository root:
`python -m http.server 8000 --directory portal`.
Open the HTTP endpoint in a browser. No external dependencies, tracking or credentials are used at runtime.

Tests:
- `node --test portal/unit_test.cjs` (logic only).
- `python portal/smoke_test.py` with Playwright and a working Chromium executable (override CHROMIUM_PATH as needed). Uses synthetic in-memory fixtures only.

The real reviewed snapshot remains empty. A record entering this snapshot must have human-reviewed publication approval, exact evidence ID, claim, source, locator, limitations, status 'reviewed', and review PR URL. Client-side checks guard display shape and URLs, not the authenticity of approval. The base evidence schema only permits provisional records; a trusted publication/export mechanism and reviewer approval verification must be designed and independently reviewed before deploying a nonempty snapshot.

Do not publish a PR branch, enable Pages from an unreviewed branch or treat structural CI as factual approval. Use a reviewed deployment from a protected main branch when safeguards are confirmed.
