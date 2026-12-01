"""Persistent synthetic preview only; explicitly name a DB under local_data/."""
import hashlib
import os
from local_settings import *
from resume_demo import preview_path

database = preview_path(os.environ['GALLERY_LOCAL_DB'])
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3',
                        'NAME': database.as_uri() + '?mode=rw',
                        'OPTIONS': {'uri': True, 'timeout': 30}}}
MIGRATION_MODULES = {}
ROOT_URLCONF = 'integration_urls'
FORCE_SCRIPT_NAME = '/review-system'
STATIC_URL = '/review-system/static/'
W13_EXTERNAL_VIDEO_ENABLED = True
W13_DEMO_IGNORE_SCHEDULE = False
W13_PRIVATE_REPORT_ROOT = BASE_DIR / 'local_data' / 'private_gallery_reports'
SESSION_COOKIE_NAME = 'gallery_local_' + hashlib.sha256(str(database).encode()).hexdigest()[:12]
