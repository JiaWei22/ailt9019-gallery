# Backup and recovery rehearsal

Run explicitly on an authorized database. These commands do not SSH, install a
timer, modify the source DB, delete files or overwrite an existing destination.
They use Python's SQLite backup API, verify integrity/foreign keys, record table
counts, migrations and SHA-256, then restore to a new path. Do not copy only the
main file of a live SQLite database: committed data can still be in its WAL.

## Local rehearsal

After the NEW_COURSE example:

```sh
python -m tools.sqlite_archive backup local_data/new-term.sqlite3 local_data/recovery-01.sqlite3
python -m tools.sqlite_archive verify local_data/recovery-01.sqlite3 --manifest local_data/recovery-01.sqlite3.manifest.json
python -m tools.sqlite_archive restore local_data/recovery-01.sqlite3 local_data/restored-01.sqlite3 --manifest local_data/recovery-01.sqlite3.manifest.json
python -m tools.export_results --database local_data/restored-01.sqlite3 --event 1 \
  --roster demo/official-roster.example.json --expected-students 6 \
  --output-dir local_data/restored-export-01
```

The initializer's empty course exports zero completed reviews/ballots. The
maintenance regression suite also rehearses filled reviews, changes, original
assignments, archived records, votes and restored export equivalence.

Use unique names for each backup/restore. A failed backup is not valid unless its
manifest exists AND verification passes. No retention/deletion policy is applied
automatically. Hash verification detects accidental changes, not malicious
replacement of both backup and manifest; store their inventory separately.

## Private recovery package for a real course

Keep these outside public GitHub, in approved access-controlled encrypted storage:

Copy [PRIVATE_RECOVERY.example.json](PRIVATE_RECOVERY.example.json) to private
storage as an inventory. Fill the actual references and verification results
there; never commit the completed inventory. Its default status explicitly says
that no backup is documented yet.

1. Verified DB snapshot + manifest, source commit/tag and dependency lockfile.
2. Protected `materials/reports`, submissions and any legacy W5 media required by
   the database; retain digest filenames. Include asset checksums and counts.
3. Official roster/identity/group mapping and the roster used for final exports.
4. Exact deployed env/service/proxy configuration. Store secret keys and credentials
   separately from the archive and document authorized recovery access.
5. Final Excel/JSON exports, the original/extended deadlines and rule decisions.
6. A recovery log: snapshot time, restored DB integrity, row counts, assignment
   identity comparison, reviewed sample comments/history, vote totals, login and
   protected media checks on an isolated instance.

Database backup is transactionally consistent; the external materials directory
is not covered by it. If materials can change, coordinate a maintenance window
or a filesystem snapshot with the server owner so DB references match the files.
Keep at least one verified private copy off the application host. This repository
does not claim that an actual final production backup or restore has been done.

## Migration and rollback order

1. Record running source revision, service/configuration and current DB migration
   list. Create and verify a fresh backup plus required private materials.
2. Restore into an independent directory. Use the old source to validate it.
3. With the proposed source and isolated settings, run `migrate --plan`, migrate,
   and check counts, unchanged assignment IDs, history, Staff exports and media.
4. Only after deployment authorization: arrange write pause/maintenance with the
   server owner; back up again before migration; follow DEPLOYMENT.md.
5. After new writes, do not restore the old DB as a code rollback: it would lose
   submissions. Retain the current DB/history and use a compatible code release
   or a reviewed forward fix. A DB recovery requires an explicit data-loss and
   reconciliation decision, not an automated reset.

Reference: [SQLite online backup API](https://www.sqlite.org/backup.html).
