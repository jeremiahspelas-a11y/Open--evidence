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
