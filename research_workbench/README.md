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
