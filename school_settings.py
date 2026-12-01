"""Production layout. Supply deployment secrets and paths outside the repository."""
import json
import os
from config.settings import *

ROOT_URLCONF = 'school_urls'
ROOT = Path(os.environ['GALLERY_ROOT']).resolve()
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY') or (ROOT / 'secret').read_text().strip()
if not SECRET_KEY or SECRET_KEY == 'demo-only-not-for-production':
    raise RuntimeError('Configure a unique production secret')
ALLOWED_HOSTS = os.environ['GALLERY_ALLOWED_HOSTS'].split(',')
INSTALLED_APPS = [*INSTALLED_APPS, 'showcase']
DATABASES['default']['NAME'] = ROOT / 'state/gallery.sqlite3'
MIDDLEWARE = [*MIDDLEWARE, 'acceptance.AcceptanceGate', 'showcase.middleware.AvailabilityMiddleware']
W13_PRIVATE_REPORT_ROOT = ROOT / 'materials/reports'
W13_TEAM_PACKAGE_DIR = ROOT / 'materials/submissions'
W13_TEAM_PACKAGE_EVENT = 1
W13_ENABLED = True
W13_WRITES_ENABLED = os.environ.get('GALLERY_WRITES_ENABLED', '0') == '1'
GALLERY_STUDENT_ACCESS = os.environ.get('GALLERY_STUDENT_ACCESS', '0') == '1'
W13_EXTERNAL_VIDEO_ENABLED = True
W13_LOCAL_DEMO = False
W13_DEMO_IGNORE_SCHEDULE = False
SESSION_COOKIE_NAME = 'gallery_session'
CSRF_COOKIE_NAME = 'gallery_csrf'
SESSION_COOKIE_PATH = CSRF_COOKIE_PATH = '/gallery-2026/'
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
STATIC_URL = '/gallery-2026/static/'
STATIC_ROOT = ROOT / 'static'
MEDIA_ROOT = ROOT / 'materials/media'
STAFF_PASSWORD = None
W13_REPORT_VIEWERS = {int(k): frozenset(v) for k, v in json.loads(os.environ.get('GALLERY_REPORT_VIEWERS', '{}')).items()}
W13_PRACTICE_ACCOUNTS = frozenset(json.loads(os.environ.get('GALLERY_PRACTICE_ACCOUNTS', '[]')))
MIDDLEWARE = [*MIDDLEWARE, 'ta_practice.PracticeRouting']
# Optional isolated same-path worker, default disabled; configure its separate
# service and session names before enabling this deployment-specific adapter.
if os.environ.get('GALLERY_ENABLE_TEST_DISPATCH') == '1':
    MIDDLEWARE = ['test_dispatch.StudentTestDispatch', *MIDDLEWARE]
