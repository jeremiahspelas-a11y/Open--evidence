# Publication gate — proposed release protocol (not enabled)
Status: portal currently rejects all nonempty reviewed snapshots. No publication authority is granted by passing ordinary or trusted structural CI.

## Required controls before unlocking
1. Verify main-branch protection or ruleset via GitHub's actual settings. Require PRs, independent approving reviews, dismissal of stale approvals, required ordinary and trusted checks, no force pushes or deletion, and no unreviewed bypass. Review deployment protections separately. Documentation: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches
2. Merge security changes only after a maintainer evaluates and tests them. Keep archive PR #2 provisional and separate from portal PR #4.
3. Define an append-only human review event containing evidence ID, source blob hash, exact candidate commit, reviewer identity and review disposition, rationale, limitations, and any redactions. Never modify prior evidence to change its status.
4. Build the release exporter in a separate security-reviewed PR. It must read the protected Git objects and verify approved review events against the actual GitHub review metadata and exact source contents; reject missing reviews, stale commits, mismatches, dismissed reviews, duplicate IDs, unresolved conflicting corrections, or non-public personal information identified in review. A URL to a PR alone is not proof of approval.
5. Make the reviewed snapshot a generated artifact, with an auditable manifest recording source and review hashes, exporter revision and release commit. Do not deploy directly from a PR branch or hand-edited data.
6. Deploy only from protected main using a reviewed least-privilege workflow. Use a deployment environment restricted to the protected branch, with an authorized independent approver if available. No change to workflow permissions or security settings is authorized by this document.
7. Preserve older releases for audit; if safety or correctness requires withdrawal, publish a correction or withdrawal event and rebuild the current public view. Never silently rewrite history.
8. Validate with adversarial cases: forged review URL, stale approval, hash mismatch, unsupported relation, missing target, duplicate edge, and a nonempty unapproved snapshot. Demonstrate real CI and a browser smoke test before publication.

The current client-side lock is a temporary fail-closed defense, not a substitute for server-side trusted release controls or human review. No live deployment is configured here.
