# Initialize a new course without touching the previous course

The offline initializer only creates a NEW database. It refuses an existing path,
even an empty file, and never modifies another course's assignments. It migrates
an empty schema first, then creates one event, explicit participants, projects
and exactly three external assignments per student in one transaction.

## Rehearse with fictional data

From the repository root in the README virtual environment:

```sh
python -m tools.initialize_course demo/course.example.json
python -m tools.initialize_course demo/course.example.json --create \
  --database local_data/new-term.sqlite3 \
  --credentials local_data/new-term-credentials.csv \
  --receipt local_data/new-term-receipt.json
```

The first command only validates/counts; it creates no database. The second
refuses to overwrite any of its three output paths. All output files use mode
0600. Repeat with different output names. Failed artifacts are retained for
inspection; no deletion or automatic cleanup is performed.

## Prepare the private input

Copy the example to an ignored `private-exports/` directory. Replace its fictional
students and projects with the authorized roster/materials. The manifest uses:

- `format: 1`; `assignment_seed` for reproducible allocation.
- `event`: title, review_start, review_original_end, review_end, vote_start,
  vote_end, optional contact. Use ISO timestamps with explicit offsets such as
  `2027-11-27T23:59:00+08:00`. The example's dates are NOT course policy.
- `students`: student_id, name, email, group, reviewer_id. All must be unique where
  applicable. Reviewer IDs must use uppercase `R-...` with letters/digits and
  optional internal hyphens. Student UIDs must not start with `R-`, which the
  login parser reserves for reviewer codes. Never invent identity mappings for a
  real roster. Invalid identifiers are rejected before a database is created.
- Optional private `password_hash` retains an existing W5 PBKDF2 hash and its
  password. Obtain it only from an authorized private export. Plaintext passwords
  in the manifest are rejected. Omit it to generate a new individual password;
  generated credentials appear only in the private credentials CSV, not stdout.
  Hash structure and digest length are validated; this cannot verify the unknown
  original password itself. Preserve the entire authorized hash unchanged.
- `projects`: group, title, description, short_description, published,
  presentation_url, demo_url, optional project_url/repository_url/report_url.
  List them in the intended stable exhibit-number order. Group 11 need not be A11:
  the group name and allocated exhibition code are separate identifiers.

This tool requires each student's own group project and at least three published
external projects. Missing video URLs are reported as warnings, not secretly
filled with another group's link. Playback status remains unchecked. New group
projects absent from the manifest need human material review before use.

The event starts `opened=False`, `confirmed=False`, submissions disabled. There
are no copied real grades or votes, no default Staff account and no active test
dispatch. Configure a new service using docs/DEPLOYMENT.md; create Staff with the
interactive `create_w13_staff` command. Inspect imported groups, both videos,
reports (if used), assignments, independent deadlines and test export before
confirming/opening the event in Staff. `GALLERY_WRITES_ENABLED=1` allows login
POSTs; `GALLERY_STUDENT_ACCESS=1` enables the student entrance. Event opening and
confirmation still control Review/Vote availability. Once the student entrance is
enabled, published project pages can be viewed even while Review/Vote are closed.
Use the separate isolated instance for pre-opening student tests.

For local synthetic preview, `python resume_demo.py --database local_data/new-term.sqlite3`
opens the already-created DB without regenerating anything. See
[TROUBLESHOOTING.md](TROUBLESHOOTING.md) for creating a local Staff login. The
initializer's closed state and example future dates remain in effect until you
explicitly configure that synthetic event.

The receipt stores allocation counts and the exact generated assignment plan.
Archive it privately. Do NOT run the initializer to extend a deadline or add a
late project to an existing course. Use an explicitly reviewed, backed-up change
on that existing database while preserving assignment rows. See the Staff
preview/confirmation workflow and `showcase/assignment_plans.py`.

Fresh-instance initialization is not a lossless transfer of an existing course.
To continue the SAME course with all history, use a verified private full backup
instead (docs/BACKUP_RESTORE.md).
