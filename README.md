# copilot-pr-activity-check

Check one saved per-user Copilot pull_requests object offline.

![Checks](https://github.com/bde-labs/copilot-pr-activity-check/actions/workflows/checks.yml/badge.svg) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/copilot-pr-activity-check copilot-pr-activity-check samples/clean.json
pipx install git+https://github.com/bde-labs/copilot-pr-activity-check
python3 -B -m copilot_pr_activity_check samples/clean.json
```

For the included clean record:

```sh
python3 -B -m copilot_pr_activity_check samples/clean.json
```

```text
client_telemetry_present: true
pull_requests: object
total_created: 1
total_created_by_copilot: 0
total_reviewed: 0
total_reviewed_by_copilot: 1
total_merged: 2
total_merged_created_by_copilot: 0
total_merged_reviewed_by_copilot: 1
```

## What it checks

The command validates one JSON user record, the telemetry flag, and the seven nonnegative integer pull request counts. It checks that Copilot-created counts do not exceed created or merged totals, and that Copilot-reviewed merged counts do not exceed merged totals. It reports the first failure and exits 1; unreadable paths and invalid invocation exit 2.

## Scope and non-goals

The command reads one saved file offline. It ignores other user fields and does not print the login or fetch reports. It does not compare reviewed counts or require merged counts to be at most created counts.

## Contributing

Issues, fixtures, and pull requests are welcome. Please file issues at https://github.com/bde-labs/copilot-pr-activity-check/issues. Run `bash check` before submitting changes.

Report bugs or request checks at https://github.com/bde-labs/copilot-pr-activity-check/issues. Ask questions and share fixtures at https://github.com/bde-labs/copilot-pr-activity-check/discussions.
