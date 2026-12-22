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
python -I scripts/publication_export.py --repo /path/to/trusted-clone --release FULL_MAIN_SHA --reviewer-id TRUSTED_NUMERIC_ID --check-app-id VERIFIED_CHECK_APP_ID

The output is a JSON envelope with explicit candidate-only mode, records, manifest,
release commit and exporter digest. It is NOT the reviewed.json format and must not be
served or copied into the portal. An empty result does not imply all records were reviewed.
Nonzero exit means no candidate output. If GitHub API or relevant Git history is unavailable,
the tool fails closed. This proposal does not establish actual branch protection settings.

## Remaining hard blockers before any real release

- Verify the full main ruleset, not just the API protected flag: required reviews and
  status checks, stale review dismissal, no unreviewed bypass, no force push or deletion.
- Establish controlled human reviewer enrollment/revocation and independent maintainer review.
- Independently review and merge the proposed append-only validator and withdrawal
  enforcement. Trusted base has not yet installed it; no production gate is enabled.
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

## Append-only ledger enforcement (candidate implementation)

The candidate exporter now walks the complete first-parent history of the proposed
main release, comparing exact Git blob identities for evidence, correction, review
and withdrawal files. A changed or removed entry fails even if a later commit restores
the original bytes. The walk refuses shallow clones and histories over 10,000 first-parent
commits; a future audited checkpoint design is needed for greater scale. This check
requires trusted complete history: it cannot establish that an admin has never rewritten
remote history. Separate backups, protected branches and external signed release
manifests remain important.

The proposed structural validator also calls these checks and validates the current
ledger format and explicit source hash bindings. It compares the candidate to its
trusted base when provided. It does not query GitHub approvals or authorize publication;
the existing trusted workflow will block this security-sensitive change until separately
reviewed. No workflow permissions or branch protections have changed.

To withdraw an approved record, append exactly one file
publication/withdrawals/EVIDENCE-ID.json with:
- id: exact existing evidence ID
- review_sha256: SHA-256 of the exact original review event bytes
- reason: one of privacy, accuracy, source-unavailable, review-revoked, other

Never put personal information or free-text allegations in a withdrawal event.
A structurally valid withdrawal on protected main excludes the record and includes only
its ID and hashes in the candidate withdrawal audit manifest. Withdrawal is deliberately
fail-safe: it cannot cause publication and does not require a second positive publication
approval in the exporter. The protected-main merge itself must be authorized by an
independent maintainer. An orphan or mismatched withdrawal denies the entire candidate.
No reactivation is supported for the same ID. Old review records remain intact.
Any unresolved correction blocks export, including a malformed correction or a deleted
historical correction; withdrawn records stay omitted. Publication still requires actual
independent reviewer approval, release authorization and a final live pre-deployment check.

## Classic branch-protection and reviewer permissions preflight

The candidate exporter now requires the live GitHub classic branch-protection endpoint
to return a complete supported policy: administrator enforcement, no force pushes or
deletion, required conversation resolution, normal merge commits allowed, strict required
checks named validate and trusted both pinned to the operator-verified check producer
app ID, at least one required review, stale approval dismissal, last-push approval and no
explicit PR bypass actor. Missing, inaccessible or incompatible policy denies the export.
Ruleset-only configurations are not supported by this initial implementation.
The trusted operator must verify the check producer app ID independently, outside candidate
inputs. The read-only token needs appropriate Administration read, Contents read, Pull
requests read and Metadata read access; do not grant or acquire permissions automatically.

A decisive review must also match an active collaborator account with write/admin base
permission, exact login and numeric ID, in addition to the independently enrolled human
reviewer allowlist. Review submissions and collaborator permission are rechecked before
returning; the branch SHA and protection response digest must also remain unchanged.
This is not atomic with deployment and cannot rule out administrative policy changes
outside its read interval. No release or publication authorization is granted by this tool.

## Live read-only inspection, 2026-12-22

Authenticated connector observations: repository public, default main, current owner
account has admin permission, merge/squash/rebase enabled, auto-merge disabled.
Open PRs #2–#5 were drafts with no submitted reviews. None can serve as an approved
publication review. The logged-out cloud browser returned HTTP 404 for Settings/Branches;
the actual policy, required check app ID, and deployment protections are therefore
unverified. Connector lacks the branch-protection endpoint. No settings, credentials,
reviewer enrollment, approvals or permissions were changed. Tests below use simulated
API responses, not positive live approval. The real release must remain locked.

References: https://docs.github.com/en/rest/branches/branch-protection
https://docs.github.com/en/rest/collaborators/collaborators
