import json
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".github" / "automation"))
from multi_project_orchestrator import RegistryError, load_registry, plan


BASE = {
    "version": 1,
    "cadence_minutes": 15,
    "policy": {
        "dispatch_only_registered_workers": True,
        "suppress_if_active": True,
        "never_dispatch_ci_as_a_task_worker": True,
        "never_merge_or_deploy": True,
    },
    "workers": [{
        "project": "Core",
        "repository": "owner/repo",
        "workflow": "worker.yml",
        "stale_after_seconds": 900,
        "dispatch": True,
        "purpose": "bounded tasks",
    }],
}


class RegistryTests(unittest.TestCase):
    def load(self, value):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            return load_registry(path)

    def test_valid_registry_is_loaded(self):
        self.assertEqual(self.load(BASE)["workers"][0]["project"], "Core")

    def test_plan_never_claims_to_dispatch(self):
        item = plan(self.load(BASE))[0]
        self.assertEqual(item["mode"], "dispatch-eligible")
        self.assertIn("review-only", item["safety"])

    def test_rejects_disabled_safety_policy(self):
        value = json.loads(json.dumps(BASE))
        value["policy"]["never_merge_or_deploy"] = False
        with self.assertRaises(RegistryError):
            self.load(value)

    def test_rejects_unsafe_repository_path(self):
        value = json.loads(json.dumps(BASE))
        value["workers"][0]["repository"] = "../other/repo"
        with self.assertRaises(RegistryError):
            self.load(value)

    def test_rejects_dispatch_without_stale_threshold(self):
        value = json.loads(json.dumps(BASE))
        value["workers"][0]["stale_after_seconds"] = 0
        with self.assertRaises(RegistryError):
            self.load(value)

    def test_rejects_duplicate_worker(self):
        value = json.loads(json.dumps(BASE))
        value["workers"].append(dict(value["workers"][0]))
        with self.assertRaises(RegistryError):
            self.load(value)


if __name__ == "__main__":
    unittest.main()
