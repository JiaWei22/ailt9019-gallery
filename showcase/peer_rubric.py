"""Project assessment criteria and the labels used for each submitted version."""
VERSION = 4
REVISION_KIND = f'review-rubric-{VERSION}'
CRITERIA = (
    ('Problem & Purpose', 2,
     'Who faces the problem, in what setting, and what would a successful outcome look like?',
     'Award 1 point for a specific user, setting and problem. Award 1 for a clear task and a description of success.'),
    ('Functional Demonstration', 2,
     'Follow one task in the demo video. What goes in, what does the system actually do, and does its output complete that task?',
     'Award 1 point for showing the core function in action on a concrete task, and 1 for showing an output that completes that task.'),
    ('Team Contribution & AI Design', 2,
     'What came from existing AI tools? What did the team build or adapt, and why did that choice matter for this task?',
     'Award 1 point for distinguishing the team’s work from existing tools, and 1 for an example explaining how a team design choice helps with the task.'),
    ('Evaluation & Findings', 2,
     'How did the team check its results? What did it learn about when the system works or fails?',
     'Award 1 point for a relevant test, comparison, metric or user feedback, and 1 for interpreting the outcome or limits using that evidence.'),
    ('Presentation Clarity', 2,
     'After watching the presentation, could a classmate seeing this project for the first time explain its main idea and result?',
     'Award 1 point for explaining the central idea clearly to a first-time viewer, and 1 for communicating the main result with a specific example.'),
)
LABELS = [label for label, _, _, _ in CRITERIA]
LIMITS = [maximum for _, maximum, _, _ in CRITERIA]
_PREVIOUS = ['User value', 'Working system', 'Evidence', 'Communication']
LABELS_BY_VERSION = {
    1: [*_PREVIOUS, 'Constructive comment'],
    2: [*_PREVIOUS, 'Risks and safeguards'],
    3: LABELS,
    VERSION: LABELS,
}


def labels_for(review):
    return LABELS_BY_VERSION[review.rubric_version or 1]


def limits_for(review):
    if review.rubric_version == VERSION:
        return LIMITS
    return [2, 3, 2, 2, 1]


def export_columns(versions):
    columns = list(LABELS)
    for version in sorted({v or 1 for v in versions}):
        for label in LABELS_BY_VERSION[version]:
            if label not in columns:
                columns.append(label)
    return columns


def export_scores(review, columns):
    scores = dict(zip(labels_for(review), review.scores))
    return [scores.get(label) for label in columns]
