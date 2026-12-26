# Local source intake and identity checks

This is a new, isolated workbench. It does not modify existing evidence, bypass the trusted validator, or automatically publish output. Use official public institutional records only; do not ingest victim records, private contact details, or sensitive material. Keep downloaded sources and generated reports outside the public repository. AI output is not independent verification.

## Run

```sh
python -m pip install -r research_workbench/requirements.txt
python -m unittest discover -s research_workbench -v
python research_workbench/workbench.py bmf /private/path/eo_pa.csv "Project Share" --source https://www.irs.gov/pub/irs-soi/eo_pa.csv
python research_workbench/workbench.py pdf /private/path/report.pdf "Project SHARE" --source https://example.org/report.pdf
python research_workbench/workbench.py compare /private/path/pa-report.json /private/path/ny-report.json
```

Obtain IRS BMF CSVs from the [official master file page](https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf). Replace example URLs with the actual source.

The BMF command keeps legal entity identifiers separate, emits only name, EIN, city, state, source and locator, and hashes input bytes. PDF search returns page locators and reports pages without extractable text. Same names with different EINs are explicitly reported, not merged.

For a candidate evidence record, independently check each source, context and competing explanation, then use the repository's existing contribution process and evidence schema. This tool cannot promote claims. No unreviewed output belongs in public git history.

## Integration status

pypdf and NetworkX are actual third-party integrations. The latter builds a provenance graph of source listings only, never inferring organization-to-organization relationships. The standard-library CSV source adapter and exact identity check are deliberately deterministic. FollowTheMoney, OpenAleph, Docling and Splink are subsequent integrations, not currently required or claimed as implemented. OCR, authenticated collection, full text indexing, graph publication, and AI orchestration are not yet implemented.

## Smoke test (2026-12-26)

Six offline tests passed. Live official BMF extracts from PA, NY, and CT were processed locally (40,675,975 bytes total). The token query PROJECT SHARE yielded 10 distinct EINs (PA 2, NY 7, CT 1). These are name-search results only, not validated affiliations. No downloaded CSV or unreviewed record was committed. The source-listing graph contained 10 organizations, 3 sources, and 10 listing edges. Splink was installed for evaluation but not integrated; FollowTheMoney installation was blocked by the missing ICU development dependency. No external service is deployed.

## Structured grants and selective IRS archive retrieval

Use the IRS annual index to identify an exact object ID and archive batch. The extractor only emits organization-to-organization Schedule I Part II rows with a recipient EIN; no addresses, individual assistance or personal contact data. Keep output private until independent review.

```sh
python research_workbench/fetch_return.py https://apps.irs.gov/pub/epostcard/990/xml/2025/2025_TEOS_XML_05A.zip 202501339349300625_public.xml /private/path/sample.xml
python research_workbench/grants.py /private/path/sample.xml --source https://apps.irs.gov/pub/epostcard/990/xml/2025/2025_TEOS_XML_05A.zip --member 202501339349300625_public.xml --summary
```

The fetcher uses RemoteZip and inflate64 because the IRS archive uses Deflate64 (ZIP method 9). It checks exact member identity, local header, decompressed size and CRC; the parser uses defusedxml, fingerprinting, and indexed locators. Archive inputs must name the member. Distinguish cash and noncash; absent amounts remain unknown. No cross-filing aggregation, inference of wrongdoing, or promotion to verified evidence.

Live smoke test: 90,743-byte official filing retrieved twice, byte-identical; SHA-256 ea3a16d71c3676992bee480f3f4512a5c4be0eccb48af8114813a8deb1c0c810. United Way of Greater Greensboro fiscal period ended 2024-06-30: 34 recipient rows and 34 distinct recipient EINs; $3,440,663 reported cash grants, $0 reported noncash, no missing dollar fields or omitted rows. Fourteen offline tests passed. These are parser outputs, not independent verification of payments. The requested sample from a different organization did not appear in its indexed archive; do not substitute another filing as evidence about that organization.

Sources: [IRS filings](https://www.irs.gov/charities-non-profits/form-990-series-downloads); [annotated Schedule I](https://www.irs.gov/pub/irs-tege/revdec2024scheduleiform990annotated.pdf). No raw filings or extracts committed.

## Browser review screen

Open `research_workbench/review.html` as a local HTML file in a browser. It requires no server or external JavaScript. Load one or more raw grant JSON reports (not the `--summary` version), select a filing, search and filter entries, and expand their original locators. Distinct filings are not combined. Imported records remain in memory and are not transmitted. Use the synthetic example to explore without a source report.

Optional DOM tests: install jsdom@26.1.0 in a local Node development environment and run `node research_workbench/test_review.cjs`. DOM tests passed, including official filing import (34 rows, $3,440,663 reported cash), duplicate and invalid input handling, text-safe rendering, filtering and sorting. Full visual browser/device verification is pending because Chromium is unavailable in the local environment.

## Batch review and period comparison

Use a private manifest containing explicitly selected local XML inputs with an official source, exact archive member (for ZIP sources), expected filer EIN, period end, and optional expected SHA-256. The batch runner verifies those identities before creating any output. Example manifest (synthetic placeholder identifiers):

```json
{"filings":[{"path":"filing.xml","source":"https://example.org/filing.xml","expected_ein":"111111111","expected_period_end":"2024-06-30"}]}
```

```sh
python research_workbench/batch.py /private/manifest.json --output /private/new-batch
```

Paths are relative to the manifest (or absolute). The output directory must not already exist. Each distinct filing produces a grant report compatible with the offline browser screen; the audit log records successes, duplicates, failures and conflicting versions. Filings for the same EIN and period but different content are blocked from comparisons; no automatic amendment selection. The period-comparison output includes only same-filer, same-recipient matches for successive available nonconflicting periods, with separate cash/noncash amounts and exact provenance. Missing records are not treated as zero. Review whether periods are equivalent before interpreting differences. A nonzero exit signals a failure or unresolved version conflict; successful records remain available for review.

Tests: 20 Python unit tests passed. Live replay of the previously retrieved IRS filing and its byte-identical copy, plus a deliberately mismatched expected EIN, produced exactly one extracted filing, one duplicate, and one rejected item; the successful report retained its 34 rows and $3,440,663 reported cash. Period comparisons were tested using synthetic fixtures, not verified across two live IRS periods yet. No raw source data or generated reports are committed.

## Official IRS index lookup and exact-file retrieval

Search by an already known public institutional EIN, optionally restrict to a tax period (YYYYMM), and review all matching candidates. Lookup scans the official annual index and fingerprints its bytes. It uses a bounded temporary spool rather than keeping all raw index bytes in memory. Batch identifiers are normalized to uppercase to match published archive links. Older batch formats outside the supported TEOS pattern are reported as omitted, not guessed.

```sh
python research_workbench/filing_index.py find 2025 560668555 --period 202406 > /private/index-results.json
python research_workbench/filing_index.py retrieve /private/index-results.json 202501339349300625 /private/new-filing
python research_workbench/batch.py /private/new-filing/manifest.json --output /private/new-batch
````

The retrieval command requires an explicitly selected object ID, checks the official archive/member, compares actual XML EIN and period month against the index, and writes a hash-pinned manifest plus a provisional grant report. Missing members, ambiguous candidates and mismatched identities stop retrieval; no substitute filing is accepted.

Live test: 2024, 2025 and 2026 official indexes contained 728,719, 748,906 and 673,896 rows scanned respectively (2,151,521 total). The 2025 index discovered the same previously verified United Way of Greater Greensboro filing, which was retrieved again with identical SHA-256 and 34 grant rows; the real 2023 and 2025 fiscal-period candidates were indexed but their exact members were not found in the referenced archives. Cross-year live comparison remains unverified; do not infer absence of a filing from an archive mismatch. No raw indexes or filings committed. All 29 Python tests passed. [Official IRS index and archive links](https://www.irs.gov/charities-non-profits/form-990-series-downloads).
