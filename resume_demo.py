"""Resume an existing synthetic local DB on loopback without seeding or migration."""
import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def preview_path(value):
    path = Path(value).resolve(strict=True)
    local = (ROOT / 'local_data').resolve()
    if not path.is_relative_to(local) or not path.is_file() or path.suffix != '.sqlite3':
        raise ValueError('Use an existing synthetic .sqlite3 file inside this checkout\'s local_data directory')
    return path


def prepare(database):
    database = preview_path(database)
    os.environ['GALLERY_LOCAL_DB'] = str(database)
    os.environ['DJANGO_SETTINGS_MODULE'] = 'resume_settings'
    import django
    django.setup()
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor
    executor = MigrationExecutor(connection)
    executor.loader.check_consistent_history(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        connection.close()
        raise ValueError('Database schema needs a reviewed migration. Resume never migrates automatically.')
    connection.close()
    from rehearsal_wsgi import application
    return application


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--port', type=int, default=8084)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Port must be between 1 and 65535')
    application = prepare(args.database)
    from wsgiref.simple_server import make_server
    print(f'Resuming database: {preview_path(args.database)}', flush=True)
    print('Existing accounts, assignments and deadlines retained; schedule checks are active.', flush=True)
    print(f'Course: http://127.0.0.1:{args.port}/review-system/w13/course/', flush=True)
    with make_server('127.0.0.1', args.port, application) as server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print('\nLocal preview stopped. Database retained.', flush=True)


if __name__ == '__main__':
    main()
