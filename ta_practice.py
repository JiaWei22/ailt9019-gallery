"""Route the named TA testers to a separate activity on the normal student URLs."""
from decimal import Decimal
from time import sleep

from django.conf import settings
from django.db import OperationalError, transaction
from django.http import HttpResponseForbidden
from showcase.authentication import staff_identity
from showcase.models import Event, Project, ProjectDetails
from showcase.views import identity

COURSE = 1
PRACTICE = 3
EVENT_VIEWS = {'gallery', 'tasks', 'exhibition', 'openvgal', 'activity',
               'student_guide', 'my_project', 'my_package', 'vote', 'vote_preview'}
PROJECT_FIELDS = ('team_id', 'title', 'description', 'short_description', 'video',
                  'demo_video', 'published', 'vote_reset_at')
DETAIL_FIELDS = tuple(field.name for field in ProjectDetails._meta.fields
                      if field.name not in ('id', 'project'))
SCHEDULE_FIELDS = ('review_start', 'review_end', 'vote_start', 'vote_end', 'confirmed',
                   'allow_vote_edit', 'allow_review_edit', 'allow_self_vote')


def catalog(event_id):
    result = {}
    for project in Project.objects.filter(event_id=event_id).select_related('projectdetails'):
        details = getattr(project, 'projectdetails', None)
        result[project.number] = (project, tuple(getattr(project, k) for k in PROJECT_FIELDS),
                                  tuple(getattr(details, k) for k in DETAIL_FIELDS) if details else None)
    return result


def refresh_catalog():
    """Read current formal materials; write only changed practice records."""
    with transaction.atomic():
        course = Event.objects.select_related('eventconfig').get(pk=COURSE)
        practice = Event.objects.select_related('eventconfig').get(pk=PRACTICE)
        for field in ('deadline', 'opened'):
            if getattr(practice, field) != getattr(course, field):
                setattr(practice, field, getattr(course, field))
                practice.save(update_fields=[field])
        cfg = practice.eventconfig
        changed = [k for k in SCHEDULE_FIELDS if getattr(cfg, k) != getattr(course.eventconfig, k)]
        if changed:
            for k in changed:
                setattr(cfg, k, getattr(course.eventconfig, k))
            cfg.save(update_fields=changed)
        source, target = catalog(COURSE), catalog(PRACTICE)
        for number, (_, values, details) in source.items():
            current = target.get(number)
            if current is None:
                p = Project(event=practice, number=number, **dict(zip(PROJECT_FIELDS, values)))
                Project.objects.bulk_create([p])
            else:
                p, old_values, old_details = current
                if old_values != values:
                    Project.objects.filter(pk=p.pk).update(**dict(zip(PROJECT_FIELDS, values)))
                if old_details == details:
                    continue
            if details is not None:
                ProjectDetails.objects.update_or_create(project=p, defaults=dict(zip(DETAIL_FIELDS, details)))
            elif current and current[2] is not None:
                # The source now has no materials. Expire its previous public URLs.
                ProjectDetails.objects.filter(project=p).update(project_url='', repository_url='', report_url='')
        retired = [p.pk for n, (p, _, _) in target.items() if n not in source and p.published]
        if retired:
            Project.objects.filter(pk__in=retired).update(published=False)
        latest = max(source, default=0)
        if practice.project_counter < latest:
            Event.objects.filter(pk=PRACTICE).update(project_counter=latest)


class PracticeRouting:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view, args, kwargs):
        match = request.resolver_match
        if not match or match.app_name != 'showcase' or request.path.startswith(
                ('/gallery-2026/manage/', '/gallery-2026/acceptance/')):
            return None
        name = match.url_name
        if name not in EVENT_VIEWS | {'project', 'exhibit_detail', 'review'}:
            return None
        if staff_identity(request):
            return None
        person = identity(request)
        tester = person and person.code in settings.W13_PRACTICE_ACCOUNTS
        if not tester:
            requested = request.GET.getlist('event') + request.POST.getlist('event')
            if any(v.isdecimal() and Decimal(v) == PRACTICE for v in requested):
                return HttpResponseForbidden()
            if name in ('project', 'exhibit_detail') and Project.objects.filter(
                    pk=kwargs['pk'], event_id=PRACTICE).exists():
                return HttpResponseForbidden()
            return None
        for attempt in range(3):
            try:
                refresh_catalog()
                break
            except OperationalError as exc:
                if 'locked' not in str(exc).lower() or attempt == 2:
                    raise
                sleep(0.05 * (attempt + 1))
        if name in EVENT_VIEWS:
            query = request.GET.copy()
            query['event'] = str(PRACTICE)
            request.GET = query
            if request.method == 'POST':
                form = request.POST.copy()
                form['event'] = str(PRACTICE)
                request.POST = form
        elif name in ('project', 'exhibit_detail'):
            original = Project.objects.filter(pk=kwargs['pk'], event_id=COURSE).first()
            if original:
                kwargs['pk'] = Project.objects.get(event_id=PRACTICE, number=original.number).pk
        return None
