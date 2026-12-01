# Continue development from this snapshot

For the complete handoff, maintenance commands and known reuse constraints, start
with [HANDOFF.md](HANDOFF.md). New courses use [NEW_COURSE.md](NEW_COURSE.md).

This snapshot includes the production application source inspected on 1 December
2026, the 2.5D exhibition, keyboard/floor/map movement, stable project codes,
two-video project and review pages, five-criterion rubric v4 (2 points each),
three external review assignments per participant, 1–5 project voting,
optimistic revisions, role switching, Staff project summaries and Excel exports,
protected report routes, and late-review timestamps and version history.

## Start locally

Follow README.md. The default demo generates 50 fictional projects and identities
from scratch. There is no copy of any live database. To exercise late submission
with real schedule checks, use `python run_demo.py --late-window` instead.
The simulated original deadline is yesterday and the final deadline is seven
days ahead. These are relative demo dates, not a new course policy.

Migration `0015` contains the audited one-off backfill for the original 2026
course deadline. Fresh databases apply it before seed creation. An older
database containing event 1 must satisfy its original cutoff precondition.
Rehearse `verify_current_release.py` and review existing data before upgrading a
differently configured course. Do not silently remove that safety assertion or
rewrite an already-applied migration.

Production had original Review cutoff 27 Nov 2026 23:59, extended Review cutoff
30 Nov 2026 23:59, and Vote cutoff 29 Nov 2026 23:59 (Hong Kong). These are database
configuration, not dates to hardcode into a new term. Existing on-time reviews
keep their original status after editing. Legacy records preserve the last
pre-extension saved timestamp; do not represent that as a known first submission.
Project peer scores are not the reviewer's participation grade. Do not halve
project scores to implement a late-participation grading policy.

## Where to work

| Area | Source |
|---|---|
| Exhibition / navigation | `showcase/exhibition.py`, `showcase/static/showcase/` |
| Student workflow and ballots | `showcase/views.py`, `showcase/student_ui.py` |
| Assignment preview / confirmation | `showcase/assignment_plans.py` |
| Rubric and historical labels | `showcase/peer_rubric.py` |
| First submission / edits / snapshots | `showcase/late_reviews.py`, migration `0015` |
| Staff summary and Excel export | `results.py`, `project_results.py` |
| Protected report permission | `showcase/private_reports.py` |
| Old W5 app / login | `reviews/`, `config/urls.py` |
| Production path / optional test routing | `school_*.py`, `acceptance.py`, `ta_practice.py`, `test_dispatch.py` |

Do not import production account lists, course PDFs, submissions, review text,
ballots or credentials into this public repo. Use synthetic fixtures for changes.
The source manifest records the inspected source hashes. The demo seed is
sanitized (including legacy tests), and production settings are replaced with environment configuration;
these adaptations intentionally differ from the source manifest. No shared
server was modified while preparing this repository update.

## Checks before a new release

Run the README checks in order on fresh demo databases. Verify all migrations
apply from empty, v4 scores and both comments survive submit/edit, stale pages
return 409, five-choice ballots save, sixth choices fail, and Staff exports
match saved records. Before production migration, take a consistent SQLite
backup with SQLite's backup API, verify restore separately, and preserve the
original participant-project assignment rows. Never recreate assignments as a
side effect of changing a deadline. Real course data must be restored separately
from an authorized private backup, not from this Git repository.

## Deployment layout

The sample `school_settings.py` reads `GALLERY_ROOT`, `GALLERY_ALLOWED_HOSTS` and
a secret outside the repo. It defaults writes and the student entrance to disabled.
Set `GALLERY_STUDENT_ACCESS=1` and `GALLERY_WRITES_ENABLED=1` for authorized use,
then open/confirm the intended event and its date windows. Set a new service's
environment explicitly; never replace a running school's settings with defaults.
Keep the existing W5 service and its paths independent. The optional acceptance
adapter expects acceptance event 2; the practice adapter expects event 3. Their
data must be created privately before those adapters are used.

```
python -m django migrate --settings=school_settings
python -m django collectstatic --noinput --settings=school_settings
gunicorn --env DJANGO_SETTINGS_MODULE=school_settings config.wsgi:application \
  --bind 127.0.0.1:8116 --workers 2
```

For this production URL configuration, Nginx forwards `/gallery-2026/` unchanged
to the service and serves `/gallery-2026/static/` from `GALLERY_ROOT/static/`.
Use TLS and only trust forwarded HTTPS headers from your own proxy. Configure
Nginx, OS service users and backups with the server owner. An application
rollback after new writes must retain the new database and history migration;
restoring an old snapshot would discard subsequent submissions.
