"""Consistent SQLite backup, verification and restore to a NEW path only."""
import argparse
import hashlib
import json
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tools.common import private_file, write_json


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inspect(path):
    uri = Path(path).resolve(strict=True).as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('SQLite integrity check failed')
        if db.execute('PRAGMA foreign_key_check').fetchall():
            raise ValueError('SQLite foreign-key check failed')
        tables = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {t: db.execute('SELECT count(*) FROM "' + t.replace('"', '""') + '"').fetchone()[0]
                  for t in tables}
        migrations = list(db.execute('SELECT app, name FROM django_migrations ORDER BY app, name')) if 'django_migrations' in tables else []
    return {'table_counts': counts, 'migrations': migrations}


def copy_database(source, destination):
    source = Path(source).resolve(strict=True)
    destination = Path(destination).absolute()
    if source == destination.resolve():
        raise ValueError('Source and destination must differ')
    # Reserve exclusively; refusing even an empty target prevents accidental restore-over-live.
    with private_file(destination, 'wb'):
        pass
    started = time.monotonic()
    def progress(status, remaining, total):
        if time.monotonic() - started > 120:
            raise TimeoutError('Backup exceeded 120 seconds; incomplete destination retained for inspection')
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True, timeout=30)) as src:
        src.execute('PRAGMA query_only=ON')
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst, pages=256, progress=progress, sleep=0.1)
    return inspect(destination)


def backup(source, destination):
    manifest = Path(str(destination) + '.manifest.json')
    if manifest.exists():
        raise FileExistsError(manifest)
    details = copy_database(source, destination)
    result = {'format': 1, 'created_utc': datetime.now(timezone.utc).isoformat(),
              'database_file': Path(destination).name, 'sha256': digest(destination),
              'bytes': Path(destination).stat().st_size, **details}
    write_json(manifest, result)
    return result


def verify(database, manifest):
    expected = json.loads(Path(manifest).read_text())
    if expected.get('format') != 1 or digest(database) != expected['sha256']:
        raise ValueError('Backup manifest/hash mismatch')
    details = inspect(database)
    if details['table_counts'] != expected['table_counts'] or [list(x) for x in details['migrations']] != expected['migrations']:
        raise ValueError('Backup counts/migrations mismatch')
    return details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    b = commands.add_parser('backup'); b.add_argument('source'); b.add_argument('destination')
    v = commands.add_parser('verify'); v.add_argument('database'); v.add_argument('--manifest', required=True)
    r = commands.add_parser('restore'); r.add_argument('backup'); r.add_argument('destination'); r.add_argument('--manifest', required=True)
    args = parser.parse_args()
    if args.command == 'backup':
        result = backup(args.source, args.destination)
    elif args.command == 'verify':
        result = verify(args.database, args.manifest)
    else:
        expected = verify(args.backup, args.manifest)
        result = copy_database(args.backup, args.destination)
        if result != expected:
            raise ValueError('Restored database differs from the verified backup')
    print(json.dumps({'status': 'ok', 'command': args.command, 'tables': len(result['table_counts'])}))


if __name__ == '__main__':
    main()
