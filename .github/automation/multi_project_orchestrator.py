#!/usr/bin/env python3
"""Fail-closed validator and planner for the multi-project automation registry.

This module deliberately performs no network calls and never dispatches, merges,
deploys, edits secrets, or deletes resources. The existing heartbeat remains the
only dispatcher; this layer validates its input and makes the approved scope
auditable before dispatch begins.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
WORKFLOW_RE = re.compile(r"^[A-Za-z0-9_.-]+\.yml$")


class RegistryError(ValueError):
    """Raised when the registry is unsafe or structurally invalid."""


def load_registry(path: str | Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegistryError(f"cannot read valid registry: {exc}") from exc

    if not isinstance(data, dict) or data.get("version") != 1:
        raise RegistryError("registry version must be 1")
    if not isinstance(data.get("cadence_minutes"), int) or data["cadence_minutes"] < 1:
        raise RegistryError("cadence_minutes must be a positive integer")

    policy = data.get("policy")
    required_policy = {
        "dispatch_only_registered_workers": True,
        "suppress_if_active": True,
        "never_dispatch_ci_as_a_task_worker": True,
        "never_merge_or_deploy": True,
    }
    if not isinstance(policy, dict) or any(policy.get(k) is not v for k, v in required_policy.items()):
        raise RegistryError("required safety policy is missing or disabled")

    workers = data.get("workers")
    if not isinstance(workers, list):
        raise RegistryError("workers must be an array")

    seen: set[tuple[str, str]] = set()
    for index, worker in enumerate(workers):
        prefix = f"workers[{index}]"
        if not isinstance(worker, dict):
            raise RegistryError(f"{prefix} must be an object")
        for key in ("project", "repository", "workflow", "purpose"):
            if not isinstance(worker.get(key), str) or not worker[key].strip():
                raise RegistryError(f"{prefix}.{key} must be a non-empty string")
        if not REPO_RE.fullmatch(worker["repository"]):
            raise RegistryError(f"{prefix}.repository is not owner/repo")
        if not WORKFLOW_RE.fullmatch(worker["workflow"]):
            raise RegistryError(f"{prefix}.workflow must be a workflow filename")
        stale = worker.get("stale_after_seconds")
        if not isinstance(stale, int) or stale < 0:
            raise RegistryError(f"{prefix}.stale_after_seconds must be >= 0")
        dispatch = worker.get("dispatch")
        if not isinstance(dispatch, bool):
            raise RegistryError(f"{prefix}.dispatch must be boolean")
        if dispatch and stale == 0:
            raise RegistryError(f"{prefix}: dispatchable workers need a positive stale threshold")
        key = (worker["repository"].lower(), worker["workflow"].lower())
        if key in seen:
            raise RegistryError(f"{prefix}: duplicate repository/workflow registration")
        seen.add(key)
    return data


def plan(registry: dict[str, Any]) -> list[dict[str, str]]:
    """Return a read-only plan; no worker is started by this function."""
    result = []
    for worker in registry["workers"]:
        result.append({
            "project": worker["project"],
            "repository": worker["repository"],
            "workflow": worker["workflow"],
            "mode": "dispatch-eligible" if worker["dispatch"] else "observe-only",
            "safety": "active-run-suppression; stale-threshold; review-only",
        })
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("validate", "plan"))
    parser.add_argument("--registry", default=".github/automation/project-workers.json")
    args = parser.parse_args(argv)
    try:
        registry = load_registry(args.registry)
    except RegistryError as exc:
        print(f"REGISTRY=BLOCKED: {exc}", file=sys.stderr)
        return 2

    print(f"REGISTRY=VALID cadence={registry['cadence_minutes']}m workers={len(registry['workers'])}")
    if args.command == "plan":
        for item in plan(registry):
            print("{project}: {mode} — {repository} / {workflow}".format(**item))
    print("SAFETY=NO_DIRECT_MAIN_WRITE,NO_DELETE,NO_MERGE,NO_DEPLOY")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
