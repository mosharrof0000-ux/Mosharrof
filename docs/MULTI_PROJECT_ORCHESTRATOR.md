# Multi-project automation orchestrator

## Purpose
A registry-driven, fail-closed control layer for the existing 15-minute heartbeat.
It validates the worker registry and provides a read-only plan. The existing
heartbeat dispatcher remains responsible for starting only explicitly registered
workers, suppressing duplicate active runs, and applying each worker's stale
threshold.

## Safety boundary
- No direct writes to `main`; changes are proposed through pull requests.
- No deletes, force pushes, merges, deployments, or secret mutations.
- A worker must be explicitly registered with `dispatch: true` and a positive
  `stale_after_seconds` threshold.
- CI and evidence-only workflows stay `dispatch: false`.
- Missing credentials, missing permissions, unavailable workflows, and failed
  checks are blockers; the system must not bypass them.
- The planner makes no network calls and does not itself dispatch jobs.

## Current coverage
The registry currently marks the Mosharrof core backlog and Al-Quran Research
workers as dispatch-eligible. Video Processing is observation-only because its
current workflow is CI, not a video editing/export worker. Android build, real
chat QA, and work-ledger workflows are also observation-only.

Cross-repository dispatch still depends on a valid GitHub token with Actions
write access to the target repository. The orchestrator does not read, create,
or change secrets. Al-Quran Research's agent URL/token requirements must be
resolved by the repository owner before that worker can produce useful work.

## Commands
```bash
python3 scripts/automation/multi_project_orchestrator.py validate
python3 scripts/automation/multi_project_orchestrator.py plan
python3 -m unittest discover -s tests -p 'test_multi_project_orchestrator.py' -v
```

The 15-minute schedule only takes effect for code merged into the default branch.
A branch or draft PR is reviewable but is not a live scheduled deployment.
