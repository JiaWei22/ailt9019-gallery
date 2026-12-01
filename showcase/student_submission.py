"""Team-scoped direct publication. All writes are confined to showcase tables."""
import uuid
import re
from pathlib import Path
from django.conf import settings
from django.http import FileResponse
from django.views.decorators.cache import never_cache
from django.core import signing
from django.db import transaction, OperationalError
from django.db.models import F
from django.http import HttpResponse, HttpResponseForbidden, Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from .models import Event, EventConfig, Project, ProjectDetails, ProjectSubmission, Audit
from .forms import StudentProjectForm
from .views import identity, page, event_for, event_url, video_id
from .admin_views import revision_for
from .assignment_plans import eligible


def closed_reason(config, project=None):
    if project and not project.published and project.vote_reset_at is not None:
        return 'Course staff withdrew this project. Contact staff to restore publication before submitting changes.'
    if not config or not config.confirmed or not config.submissions_enabled:
        return 'Project submissions are not enabled for this event.'
    if config.content_frozen:
        return 'Project content is frozen.'
    from .demo_mode import ignore_schedule
    if ignore_schedule():return ''
    if not config.submission_deadline or timezone.now() >= config.submission_deadline:
        return 'The submission deadline has passed or has not been configured.'
    if config.review_start and timezone.now() >= config.review_start:
        return 'Reviews have started. Project submissions are closed.'
    return ''


@require_http_methods(['GET', 'POST'])
def my_project(req):
    person = identity(req)
    if not person:
        return redirect('showcase:login')
    if req.method == "POST":
        return HttpResponseForbidden("Submit both video links on Moodle. Only course staff can publish Gallery projects.")
    event = event_for(req)
    if not event:
        return HttpResponse('No event is available.', status=404)

    config = EventConfig.objects.filter(event=event).first()
    project = Project.objects.filter(event=event, team_id=person.student.team_id).first()
    package = own_submission_path(event, person)
    return page(req, "moodle_submission", event=event, config=config, project=project,
                submission_record_known=package is not None,
                has_team_package=package is not None and package.is_file())


def own_submission_path(event, person):
    root = getattr(settings, 'W13_TEAM_PACKAGE_DIR', None)
    if not root or not event or event.pk != getattr(settings, 'W13_TEAM_PACKAGE_EVENT', None):
        return None
    if not eligible(event, person):
        return None
    group = re.fullmatch(r'Group ([1-9][0-9]*)', person.student.team.name)
    return Path(root) / f'group-{group[1]}.zip' if group else None


@never_cache
@require_http_methods(['GET', 'HEAD'])
def my_package(req):
    person = identity(req)
    if not person:
        return redirect('showcase:login')
    package = own_submission_path(event_for(req), person)
    if not package or not package.is_file():
        raise Http404
    return FileResponse(package.open('rb'), as_attachment=True, filename=package.name,
                        content_type='application/zip')
