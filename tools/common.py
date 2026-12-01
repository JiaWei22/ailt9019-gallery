"""Shared offline helpers. Output files are private and never overwritten."""
import json
import os
from pathlib import Path


def private_file(path, mode='w'):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    return os.fdopen(fd, mode, **({} if 'b' in mode else {'encoding': 'utf-8', 'newline': ''}))


def write_json(path, value):
    with private_file(path) as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')


def setup_django(database, readonly=True):
    """Ignore live settings/env. No secret, middleware, startup job or HTTP server."""
    from django.conf import settings
    if settings.configured:
        raise RuntimeError('Run this tool in a fresh Python process.')
    path = Path(database).resolve(strict=True)
    name = path.as_uri() + '?mode=ro' if readonly else str(path)
    settings.configure(
        SECRET_KEY='offline-tools-only-not-an-http-service',
        INSTALLED_APPS=['django.contrib.admin', 'django.contrib.auth',
                        'django.contrib.contenttypes', 'django.contrib.sessions',
                        'django.contrib.messages', 'django.contrib.staticfiles',
                        'reviews', 'showcase'],
        DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': name,
                              'OPTIONS': {'uri': readonly, 'timeout': 30}}},
        DEFAULT_AUTO_FIELD='django.db.models.BigAutoField',
        USE_TZ=True, TIME_ZONE='Asia/Hong_Kong',
        PASSWORD_HASHERS=['django.contrib.auth.hashers.PBKDF2PasswordHasher',
                          'reviews.hashers.IssuedPasswordHasher'],
    )
    import django
    django.setup()
    if readonly:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute('PRAGMA query_only=ON')
            cursor.execute('BEGIN')
            cursor.execute('PRAGMA quick_check')
            if cursor.fetchall() != [('ok',)]:
                raise ValueError('SQLite integrity check failed.')
