# Read-only final results and statistics

Prefer a verified snapshot. The tool opens SQLite in `mode=ro`, sets
`query_only`, and reads in one transaction. It does not log in as students, write
an export audit row to the source, submit anything or load server settings.

```sh
python -m tools.export_results --database local_data/new-term.sqlite3 --event 1 \
  --roster demo/official-roster.example.json --expected-students 6 \
  --output-dir local_data/results-01
```

For a real course use a private JSON array of ONLY its official Reviewer IDs.
Cross-check it against the authorized student roster. Never use all account IDs
or a test event. `--expected-students` detects a wrong roster size; it does not
replace the identity check. No course ID, student count or deadline is assumed:
event is explicit and dates come from that event's saved configuration.

Output directory must be new. Files are private and include:

- `results.json`: complete underlying scoped data and exclusion counts.
- `results.xlsx`: Summary, Students, Projects, Criterion averages, Reviews,
  Review history, Ballots. It includes all five scores, both comments, timestamps,
  per-group averages and votes, with filters and a native Excel vote chart.
- `votes.svg`: standalone vote-distribution chart, sorted by votes then group.
- `manifest.json`: output hashes, roster hash and snapshot/check time.

Only active, published, external assignments count as current completion. The
tool requires exactly three of these per official student. Non-roster/test-event
records do not enter the official rows; inactive/withdrawn/self reviews and
non-roster ballots are counted under exclusions. Vote choices for withdrawn,
unknown or pre-republication projects are excluded explicitly. A saved ballot
with zero still-valid choices remains a saved ballot with zero valid votes.
The latest ballot saved at/after its independent deadline is excluded and counted.

Unknown provenance, score/comment errors, late-flag/history mismatches, unexpected
post-cutoff review writes or malformed ballots stop the final export. Investigate
the source instead of silently changing the data. Every timestamp includes the
Hong Kong UTC offset. Exact cutoff timestamps are closed, matching the app's
`now < end` policy. Editing an on-time Review does not make its first submission
late. A legacy pre-extension save is shown separately from a first submission.

Criterion means are separated by rubric version. Total scores remain out of 10;
the workbook does not calculate participation grades or halve project scores.
Comments are literal strings, not executable spreadsheet formulas. JSON preserves
the source text as well. Full historical ballot changes cannot be reconstructed
because only the latest ballot is stored by the application.

This is an offline official-roster export. It does not change the Staff web export
or its audit behavior. Reusing the tool on a new course does not require the
original machine, monitoring directory or SSH credentials.
