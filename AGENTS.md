# Work on this repository

Start with README.md, docs/HANDOFF.md and docs/NEW_COURSE.md. This is a public,
sanitized application snapshot. The repository is not a production data backup.

## Scope and safety

- Work locally with fictional fixtures unless the user explicitly authorizes a
  particular production operation. Publishing code to GitHub is not deployment.
- Never upload databases, rosters, real comments/votes, student materials,
  credentials, session cookies, private exports, or server secrets.
- No bulk deletion, recursive/directory deletion or wildcard deletion. Every
  single-file deletion needs its explicit path, justification and confirmation.
- Never overwrite a live database, reset assignments, clear student records,
  kill jobs or change a shared server without explicit authorization.
- Do not recreate retired monitoring automations unless requested.
- Keep tests synthetic. Do not test by submitting as a real student.

## Invariants

- Preserve the existing student–project assignment rows when changing dates.
- Three active external projects per student; project codes stay fixed after
  withdrawal. Actual group names and allocated exhibition codes are different.
- A ballot accepts 1–5 distinct projects. Review and Vote have separate deadlines.
- Both free-text review comments and versioned score meanings must survive edits.
- On-time reviews stay on-time after editing. Preserve first-submission and
  pre-extension provenance; never invent an unknown historical first timestamp.
- Participation grades are separate from project peer scores.
- Formal exports require an explicit official roster; never assume every account
  or every event is a formal student/course.
- Keep W5 URL space, permissions and migrations intact.

## Checks

Use a fresh environment and the README commands. Run `python -m unittest
tools.test_reuse -v` for maintenance tool changes. Run the student/Staff journeys
for application changes. No secrets are needed for these checks. Never alter an
already-applied migration to make a rehearsal pass. Migration 0015 has a specific
historical precondition documented in docs/REUSE.md.

When handing off, record the exact commit, checks actually run, remaining limits
and the private backup location separately. Do not claim browser/production
validation based solely on unit tests.
