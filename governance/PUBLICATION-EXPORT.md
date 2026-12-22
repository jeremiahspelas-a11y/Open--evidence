# Candidate publication exporter — security review required

This is intentionally a **candidate-only** tool, not a production release system.
No workflow, secret, branch rule, reviewer permission, public snapshot, or legacy record
is changed by this proposal. The portal remains locked to the empty snapshot.

## Trust boundary

Execute an independently reviewed exporter and trusted Git binary in a clean isolated
runner, using trusted Git objects fetched from this repository, with a trusted operator
supplied allowlist of independently verified human reviewer numeric GitHub account IDs.
The allowlist must not be taken from candidate branch files, PR input or unreviewed
configuration. A GitHub account type of User is not by itself proof of human review.
Do not pass tokens on the command line; only a read-only token in GITHUB_TOKEN if needed.
The API adapter uses fixed HTTPS GitHub paths, refuses redirects, limits response size
and fails if pagination is exhausted. Tests use a simulated API, not live credentials.

## Review event

A future review PR should add a file at publication/reviews/EVIDENCE-ID.json (one per ID),
with exactly:

- id: existing permanent evidence ID
- record_sha256: SHA-256 of the exact original provisional JSON bytes
- pull_request: positive integer for that review PR
- reviewer_id: trusted reviewer numeric account ID, not PR author
- decision: approve
- rationale: nonempty independent assessment
- privacy_checked: true (human attestation; not an automated privacy guarantee)

The reviewer must inspect the exact event and source, then submit a GitHub approving
review on the final commit with the exact body:
Open Evidence publication approval: sha256:<SHA-256 of exact event file bytes>

An ordinary approval without this explicit binding does not qualify. The PR must be
merged into main by a normal two-parent merge commit. Squash/rebase are unsupported
by design; the exporter requires the reviewed head to be the second parent, the merge
to be an ancestor of the current main commit, and the record and event bytes identical
at all three commits. It verifies the latest decisive review is APPROVED at the exact
head, not dismissed or superseded, and that the authorized reviewer is not PR author.

Any correction targeting a record blocks its export, including provisional corrections.
Source and review hashes are included in the candidate manifest. The original evidence
records stay provisional. No inference, redaction, or factual verification is automatic;
only fully public source records approved as-is are supported in this initial version.

## Running the candidate

From trusted code, a trusted operator can run:
python -I scripts/publication_export.py --repo /path/to/trusted-clone --release FULL_MAIN_SHA --reviewer-id TRUSTED_NUMERIC_ID

The output is a JSON envelope with explicit candidate-only mode, records, manifest,
release commit and exporter digest. It is NOT the reviewed.json format and must not be
served or copied into the portal. An empty result does not imply all records were reviewed.
Nonzero exit means no candidate output. If GitHub API or relevant Git history is unavailable,
the tool fails closed. This proposal does not establish actual branch protection settings.

## Remaining hard blockers before any real release

- Verify the full main ruleset, not just the API protected flag: required reviews and
  status checks, stale review dismissal, no unreviewed bypass, no force push or deletion.
- Establish controlled human reviewer enrollment/revocation and independent maintainer review.
- Extend trusted validation to make review events append-only, add explicit withdrawal
  events, and handle conflicting or malformed corrections under the existing schema.
  Until then removing an event removes it from the candidate; Git history remains,
  but the exporter must not be treated as an append-only policy enforcer.
- Add deployment authorization, immutable artifact verification and a final review/
  branch recheck immediately before serving any public snapshot. The candidate check
  is not atomic with later publication; reviews and branches may change.
- Account for privacy review and redaction policy, actual GitHub API integration tests,
  independent code review, adversarial runtime testing and browser smoke testing.
- Retain the temporary portal lock throughout. Do not enable Pages or alter workflows here.

Official API references:
https://docs.github.com/en/rest/pulls/reviews
https://docs.github.com/en/rest/pulls/pulls
https://docs.github.com/en/rest/branches/branches

Testing: python -m unittest discover -s tests -p test_publication_export.py -v
