"""Read-only, explicitly roster-scoped Gallery export (JSON, Excel and vote chart)."""
import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo
from tools.common import private_file, setup_django, write_json

HK = ZoneInfo('Asia/Hong_Kong')


def local(dt):
    return dt.astimezone(HK).isoformat() if dt else None


def group_order(value):
    match = re.fullmatch(r'Group\s+(\d+)', value, re.I)
    return (0, int(match[1]), '') if match else (1, 0, value.casefold())


def collect(event_id, codes, expected_students=None):
    from django.db import connection
    from reviews.models import ReviewerIdentity
    from showcase.models import Event, EventConfig, Assignment, Project, Review, ReviewHistory, Ballot
    from showcase.peer_rubric import labels_for, limits_for
    from showcase.late_reviews import snapshot
    if not isinstance(codes, list) or not codes or any(not isinstance(c, str) or not c for c in codes) or len(codes) != len(set(codes)):
        raise ValueError('Roster must be a non-empty JSON list of unique official reviewer codes')
    if expected_students is not None and len(codes) != expected_students:
        raise ValueError('Official roster size differs from --expected-students')
    event = Event.objects.get(pk=event_id); cfg = EventConfig.objects.get(event=event)
    if cfg.participant_codes is not None and not set(codes) <= set(cfg.participant_codes):
        raise ValueError('Official roster includes a person outside the event participants')
    people = list(ReviewerIdentity.objects.filter(code__in=codes).select_related('student__team'))
    if len(people) != len(codes):
        raise ValueError('Some official reviewer codes were not found')
    original = cfg.review_original_end or cfg.review_end
    if not original or not cfg.review_end or not cfg.vote_end:
        raise ValueError('Explicit Review and Vote deadlines are required')
    if original > cfg.review_end:
        raise ValueError('Original Review deadline cannot be after the extended deadline')
    person_by_id = {p.pk: p for p in people}
    def identity(pk):
        p = person_by_id[pk]
        return dict(student_id=p.student.student_id, reviewer_id=p.code, name=p.student.name, group=p.student.team.name)
    projects = {p.pk: p for p in Project.objects.filter(event=event).select_related('team')}
    assignments = list(Assignment.objects.filter(project__event=event, reviewer_id__in=person_by_id).select_related('project', 'reviewer__student'))
    valid = {a.pk: a for a in assignments if a.active and a.project.published and a.project.team_id != a.reviewer.student.team_id}
    assigned = Counter(a.reviewer_id for a in valid.values())
    if any(assigned[p.pk] != 3 for p in people):
        raise ValueError('Official students do not all have exactly three current external assignments; no final export produced')
    all_reviews = list(Review.objects.filter(assignment__project__event=event).select_related('assignment'))
    current = [r for r in all_reviews if r.assignment_id in valid]
    histories = list(ReviewHistory.objects.filter(review_id__in=[r.pk for r in current]).order_by('id'))
    history_by_review = defaultdict(list)
    for h in histories: history_by_review[h.review_id].append(h)
    rows = []; reviews_by_person = defaultdict(list); reviews_by_project = defaultdict(list)
    for r in current:
        a = valid[r.assignment_id]; p = projects[a.project_id]
        labels, limits = labels_for(r), limits_for(r)
        if not isinstance(r.scores, list) or len(r.scores) != len(limits) or any(type(v) is not int or not 0 <= v <= limit for v, limit in zip(r.scores, limits)):
            raise ValueError('Invalid review scores; inspect source before export')
        if not r.strength.strip() or not r.improvement.strip():
            raise ValueError('Review missing one of the two comments')
        submitted = r.first_submitted_at or r.pre_extension_submitted_at
        if submitted is None:
            raise ValueError('Unknown first/pre-extension timestamp; do not infer it from the last edit')
        if submitted >= cfg.review_end or r.submitted >= cfg.review_end or submitted > r.submitted:
            raise ValueError('Review timestamp outside the accepted window/order')
        late = submitted >= original
        if late != r.is_late:
            raise ValueError('Late flag disagrees with original submission timestamp')
        hs = history_by_review[r.pk]
        final_versions = [h for h in hs if h.kind in ('first_submission', 'pre_extension', 'edit')]
        if not final_versions or final_versions[-1].saved_at != r.submitted or final_versions[-1].snapshot != snapshot(r):
            raise ValueError('Latest review history disagrees with the saved review')
        row = {**identity(a.reviewer_id), 'review_id': r.pk, 'assignment_id': a.pk, 'project_id': p.pk,
               'project_group': p.team.name, 'project_code': p.code, 'project_title': p.title,
               'rubric_version': r.rubric_version or 1, 'labels': labels, 'limits': limits,
               'scores': r.scores, 'total': sum(r.scores), 'strength': r.strength, 'improvement': r.improvement,
               'timing': 'late' if late else 'on_time', 'first_submitted_at': local(r.first_submitted_at),
               'pre_extension_saved_at': local(r.pre_extension_submitted_at), 'last_saved_at': local(r.submitted),
               'edit_count': sum(h.kind == 'edit' for h in hs)}
        rows.append(row); reviews_by_person[a.reviewer_id].append(row); reviews_by_project[p.pk].append(row)
    reviews_by_id = {r['review_id']: r for r in rows}
    history_rows = []
    for h in histories:
        r = reviews_by_id[h.review_id]
        history_rows.append({**{k: r[k] for k in ('reviewer_id', 'student_id', 'name', 'group', 'project_id', 'project_code', 'project_group')},
                             'review_id': h.review_id, 'history_id': h.pk, 'kind': h.kind,
                             'saved_at': local(h.saved_at), 'recorded_at': local(h.recorded_at), 'snapshot': h.snapshot})
    ballots = list(Ballot.objects.filter(event=event)); ballot_rows = []; votes = Counter(); excluded_choices = Counter()
    after_deadline = nonroster_ballots = 0
    for b in ballots:
        if b.reviewer_id not in person_by_id:
            nonroster_ballots += 1; continue
        if b.submitted >= cfg.vote_end:
            after_deadline += 1; continue
        if not isinstance(b.choices, list) or not 1 <= len(b.choices) <= 5 or any(type(i) is not int for i in b.choices) or len(set(b.choices)) != len(b.choices):
            raise ValueError('Invalid official ballot; inspect source before export')
        kept = []; excluded = []
        for pk in b.choices:
            p = projects.get(pk)
            reason = ('unknown_or_other_event' if not p else 'withdrawn' if not p.published else
                      'before_republication' if p.vote_reset_at and b.submitted <= p.vote_reset_at else None)
            if not reason and not cfg.allow_self_vote and p.team_id == person_by_id[b.reviewer_id].student.team_id:
                reason = 'self_vote_disabled'
            if reason:
                excluded_choices[reason] += 1; excluded.append({'project_id': pk, 'reason': reason}); continue
            votes[pk] += 1
            kept.append({'project_id': pk, 'group': p.team.name, 'code': p.code, 'title': p.title})
        ballot_rows.append({**identity(b.reviewer_id), 'saved_at': local(b.submitted), 'choices': kept, 'excluded_choices': excluded})
    ballot_by_code = {b['reviewer_id']: b for b in ballot_rows}
    students = []
    for p in sorted(people, key=lambda p: (group_order(p.student.team.name), p.student.student_id)):
        rs = reviews_by_person[p.pk]; ballot = ballot_by_code.get(p.code)
        students.append({**identity(p.pk), 'assigned': assigned[p.pk], 'completed': len(rs), 'missing': 3 - len(rs),
                         'on_time': sum(r['timing'] == 'on_time' for r in rs), 'late': sum(r['timing'] == 'late' for r in rs),
                         'ballot_saved': bool(ballot), 'valid_choices': len(ballot['choices']) if ballot else 0,
                         'assignments': [{'assignment_id': a.pk, 'project_code': a.project.code, 'project_group': a.project.team.name}
                                         for a in valid.values() if a.reviewer_id == p.pk]})
    project_rows = []
    for p in sorted(projects.values(), key=lambda p: (group_order(p.team.name), p.number)):
        rs = reviews_by_project[p.pk]
        by_version = defaultdict(list)
        for r in rs: by_version[r['rubric_version']].append(r)
        # Keep criterion means separated by rubric; old labels/weights are not interchangeable.
        means = {str(v): {'labels': items[0]['labels'], 'limits': items[0]['limits'], 'count': len(items),
                         'means': [sum(r['scores'][i] for r in items) / len(items) for i in range(5)]}
                 for v, items in by_version.items()}
        project_rows.append({'project_id': p.pk, 'group': p.team.name, 'code': p.code, 'title': p.title, 'published': p.published,
                             'reviews': len(rs), 'on_time': sum(r['timing'] == 'on_time' for r in rs),
                             'late': sum(r['timing'] == 'late' for r in rs), 'mean_total': sum(r['total'] for r in rs) / len(rs) if rs else None,
                             'criterion_means_by_version': means, 'votes': votes[p.pk]})
    distribution = Counter(s['completed'] for s in students)
    ballot_dist = Counter(len(b['choices']) for b in ballot_rows)
    summary = {'checked_at_hkt': local(datetime.now(HK)), 'event': event.pk, 'event_title': event.title,
               'roster_sha256': hashlib.sha256(json.dumps(sorted(codes)).encode()).hexdigest(),
               'students': len(students), 'reviewers': sum(s['completed'] > 0 for s in students), 'reviews': len(rows),
               'review_distribution': {str(i): distribution[i] for i in range(4)},
               'on_time_reviews': sum(r['timing'] == 'on_time' for r in rows), 'late_reviews': sum(r['timing'] == 'late' for r in rows),
               'review_history_rows': len(histories), 'ballot_students': len(ballot_rows), 'valid_selections': sum(votes.values()),
               'ballot_distribution': {str(i): ballot_dist[i] for i in range(6)},
               'review_original_end_hkt': local(original), 'review_end_hkt': local(cfg.review_end), 'vote_end_hkt': local(cfg.vote_end),
               'exclusions': {'nonroster_reviews': sum(r.assignment.reviewer_id not in person_by_id for r in all_reviews),
                              'inactive_withdrawn_or_self_reviews': sum(r.assignment.reviewer_id in person_by_id and r.assignment_id not in valid for r in all_reviews),
                              'nonroster_ballots': nonroster_ballots, 'after_deadline_ballots': after_deadline,
                              'choices': dict(excluded_choices)},
               'notes': ['Only the supplied official roster and selected event are included.',
                         'A pre-extension saved timestamp is not a reconstructed first submission time.',
                         'Project scores are not participation grades; no late grade multiplier is applied.',
                         'Current latest ballots only: the application does not retain full ballot edit history.']}
    if sum(s['completed'] for s in students) != len(rows) or sum(p['votes'] for p in project_rows) != sum(len(b['choices']) for b in ballot_rows):
        raise ValueError('Aggregate reconciliation failed')
    connection.close()
    return {'summary': summary, 'students': students, 'projects': project_rows, 'reviews': rows,
            'review_history': history_rows, 'ballots': ballot_rows}


def workbook(data, path):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    book = Workbook(); book.remove(book.active)
    def sheet(name, headers, rows):
        s = book.create_sheet(name); s.append(headers)
        for row in rows:
            values = [json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for v in row]
            if any(isinstance(v, str) and len(v) > 32767 for v in values):
                raise ValueError('Excel cell text exceeds 32,767 characters; full text retained in JSON, workbook not finalized')
            s.append(values)
            for c in s[s.max_row]:
                if isinstance(c.value, str):
                    # Preserve student text literally, never execute spreadsheet formulas.
                    c.data_type = 's'
        s.freeze_panes = 'A2'; s.auto_filter.ref = s.dimensions
        for i, header in enumerate(headers, 1):
            s.column_dimensions[get_column_letter(i)].width = 60 if any(w in header.lower() for w in ('strength', 'improvement', 'snapshot')) else 26
        for cells in s:
            for c in cells:
                c.alignment = Alignment(wrap_text=True, vertical='top')
                if c.row == 1: c.font = Font(color='FFFFFF', bold=True); c.fill = PatternFill('solid', fgColor='142647')
        s.row_dimensions[1].height = 36
        return s
    sheet('Summary', ['Metric', 'Value'], list(data['summary'].items()))
    keys = ['student_id', 'reviewer_id', 'name', 'group', 'assigned', 'completed', 'on_time', 'late', 'missing', 'ballot_saved', 'valid_choices', 'assignments']
    sheet('Students', keys, [[r[k] for k in keys] for r in data['students']])
    keys = ['group', 'code', 'title', 'published', 'reviews', 'on_time', 'late', 'mean_total', 'votes']
    ps = sheet('Projects', keys, [[r[k] for k in keys] for r in data['projects']])
    criteria_rows = [[p['group'], p['code'], p['title'], version, v['count'], label, maximum, mean]
                     for p in data['projects'] for version, v in p['criterion_means_by_version'].items()
                     for label, maximum, mean in zip(v['labels'], v['limits'], v['means'])]
    sheet('Criterion averages', ['Group', 'Code', 'Project', 'Rubric version', 'Reviews', 'Criterion', 'Maximum', 'Mean'], criteria_rows)
    keys = ['review_id', 'assignment_id', 'student_id', 'name', 'group', 'project_group', 'project_code', 'project_title', 'rubric_version', 'timing', 'first_submitted_at', 'pre_extension_saved_at', 'last_saved_at', 'edit_count']
    headers = keys + [f'Criterion {i} {field}' for i in range(1, 6) for field in ('label', 'score', 'maximum')] + ['Total / 10', 'Strength', 'Improvement']
    sheet('Reviews', headers, [[*[r[k] for k in keys], *[x for triplet in zip(r['labels'], r['scores'], r['limits']) for x in triplet], r['total'], r['strength'], r['improvement']] for r in data['reviews']])
    keys = ['history_id', 'review_id', 'student_id', 'name', 'group', 'project_group', 'project_code', 'kind', 'saved_at', 'recorded_at']
    sheet('Review history', keys + ['Strength', 'Improvement', 'Snapshot'], [[*[r[k] for k in keys], r['snapshot'].get('strength'), r['snapshot'].get('improvement'), r['snapshot']] for r in data['review_history']])
    keys = ['student_id', 'name', 'group', 'saved_at', 'choices', 'excluded_choices']
    sheet('Ballots', keys, [[r[k] for k in keys] for r in data['ballots']])
    if data['projects']:
        chart = BarChart(); chart.title = 'Valid votes by group'; chart.y_axis.title = 'Votes'; chart.x_axis.title = 'Group'
        chart.add_data(Reference(ps, min_col=9, min_row=1, max_row=ps.max_row), titles_from_data=True)
        chart.set_categories(Reference(ps, min_col=1, min_row=2, max_row=ps.max_row)); chart.width = 28; chart.height = 12
        ps.add_chart(chart, 'K2')
    with private_file(path, 'wb') as stream: book.save(stream)


def vote_chart(data, path):
    rows = sorted((p for p in data['projects'] if p['published']), key=lambda p: (-p['votes'], group_order(p['group'])))
    maximum = max((p['votes'] for p in rows), default=1) or 1
    lines = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{100 + 28 * len(rows)}" role="img" aria-label="Final valid votes by group">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<g font-family="Arial,sans-serif" fill="#142647"><text x="24" y="35" font-size="22">Valid votes by group</text>']
    for i, p in enumerate(rows):
        y = 75 + i * 28; width = 650 * p['votes'] / maximum
        lines += [f'<text x="24" y="{y}">{escape(p["group"])} · {escape(p["code"])}</text>',
                  f'<rect x="225" y="{y - 16}" width="{width:.2f}" height="20" fill="#244775"/>',
                  f'<text x="{235 + width:.2f}" y="{y}">{p["votes"]}</text>']
    lines += ['</g></svg>']
    with private_file(path) as stream: stream.write('\n'.join(lines))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True); parser.add_argument('--event', required=True, type=int)
    parser.add_argument('--roster', required=True, help='Private JSON array of official reviewer IDs; exclude TA/test accounts')
    parser.add_argument('--expected-students', type=int); parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    output = Path(args.output_dir)
    if output.exists(): parser.error('Output directory must be new; never overwrite an earlier export')
    setup_django(args.database)
    data = collect(args.event, json.loads(Path(args.roster).read_text()), args.expected_students)
    output.mkdir(parents=True, mode=0o700)
    write_json(output / 'results.json', data)
    workbook(data, output / 'results.xlsx'); vote_chart(data, output / 'votes.svg')
    from tools.sqlite_archive import digest
    write_json(output / 'manifest.json', {'checked_at_hkt': data['summary']['checked_at_hkt'],
               'event': args.event, 'roster_sha256': data['summary']['roster_sha256'],
               'files': {name: digest(output / name) for name in ('results.json', 'results.xlsx', 'votes.svg')}})
    # Counts only on stdout: never print student names, reviewer codes or comments.
    print(json.dumps({k: data['summary'][k] for k in ('event', 'students', 'reviewers', 'reviews', 'ballot_students', 'valid_selections')}))


if __name__ == '__main__':
    main()
