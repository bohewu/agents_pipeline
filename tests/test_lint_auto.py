import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

LOCATOR = Path(__file__).resolve().parents[1] / "tools/lint-auto.py"


class LintAutoTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "my repo"
        self.root.mkdir()

    def write(self, relative, body=""):
        file = self.root / relative
        file.parent.mkdir(exist_ok=True, parents=True)
        file.write_text(body, encoding="utf-8")

    def locate(self, *paths, expect_error=False, facts=None):
        options = ["--bootstrap-json", json.dumps(facts)] if facts is not None else []
        result = subprocess.run(
            [sys.executable, str(LOCATOR), "--root", str(self.root), *options, "--", *map(str, paths)],
            cwd=self.root, env={**os.environ, "PATH": ""}, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 2 if expect_error else 0, result.stderr)
        if not expect_error:
            return json.loads(result.stdout)

    def test_bootstrap_requires_prior_setup_authority_and_distinct_install_permission(self):
        auth = {"authorized": True, "source": "explicit_user", "source_ref": "new dev environment"}
        facts = {"state": "absent", "stack": "vue", "intent": "scaffold"}
        self.assertNotIn("bootstrap", self.locate("."))
        for invalid in ({}, dict(auth, authorized=False), dict(auth, source_ref=" "),
                        dict(auth, source="generated_plan")):
            proposal = self.locate(".", facts=dict(facts, validation_infrastructure=invalid))
            self.assertEqual(proposal["bootstrap"], {"action": "propose", "tool": "ESLint"})
        facts["validation_infrastructure"] = auth
        self.assertEqual(self.locate(".", facts=facts)["bootstrap"],
                         {"action": "setup", "tool": "ESLint", "install_ref_present": False})
        facts.update(stack="python", install_ref="install project dev dependencies")
        self.assertEqual(self.locate(".", facts=facts)["bootstrap"],
                         {"action": "setup", "tool": "Ruff", "install_ref_present": True})
        self.assertEqual(list(self.root.iterdir()), [])

    def test_adoption_requires_user_and_ready_or_ambiguous_modules_do_not_bootstrap(self):
        auth = {"authorized": True, "source": "existing_contract", "source_ref": "project setup"}
        facts = {"state": "absent", "stack": "rust", "validation_infrastructure": auth}
        for intent in ("inspect", "implement", "adopt"):
            self.assertEqual(self.locate(".", facts=dict(facts, intent=intent))["bootstrap"],
                             {"action": "propose", "tool": "Clippy"})
        facts["intent"] = "adopt"
        auth.update(source="explicit_user", source_ref="approved adoption")
        self.assertEqual(self.locate(".", facts=facts)["bootstrap"]["action"], "setup")
        for state, action in (("ready", "reuse"), ("unknown", "inspect")):
            self.assertEqual(self.locate(".", facts=dict(facts, state=state))["bootstrap"]["action"], action)
        self.write("web/biome.json")
        self.write("api/ruff.toml")
        for stack, module in (("react", "web"), ("python", "api")):
            self.assertEqual(self.locate(module, facts=dict(facts, stack=stack))["bootstrap"]["action"],
                             "inspect")
        self.locate("web", "api", facts=facts, expect_error=True)

    def test_restore_uses_only_reviewed_in_scope_lock_without_installing(self):
        self.write("pnpm-lock.yaml")
        self.write("web/package.json", json.dumps({"packageManager": "pnpm@10.0.0",
                                                   "scripts": {"lint": "eslint ."}}))
        facts = {"state": "missing", "intent": "implement", "lockfile": "pnpm-lock.yaml"}

        def decision(**overrides):
            return self.locate("web/app.ts", facts={**facts, **overrides})["bootstrap"]

        self.assertEqual(decision()["action"], "unavailable")
        facts["install_ref"] = "restore existing dependencies"
        self.assertEqual(decision(), {"action": "restore", "lockfile": "pnpm-lock.yaml"})
        self.assertEqual(decision(intent="inspect")["action"], "unavailable")
        self.write("api/uv.lock")
        for path in ("", "../pnpm-lock.yaml", "api/uv.lock", "web/package.json", "web/yarn.lock"):
            self.assertEqual(decision(lockfile=path)["action"], "unavailable")
        self.write("web/yarn.lock")
        self.assertEqual(decision()["action"], "unavailable")
        self.assertEqual(decision(lockfile="web/yarn.lock")["action"], "unavailable")
        self.assertFalse((self.root / "web/node_modules").exists())

    def test_nearest_sources_per_module_including_deleted_files(self):
        for path in ("AGENTS.md", ".github/workflows/check.yml", "pnpm-lock.yaml", "web/AGENTS.md",
                     "web/eslint.config.mjs", "web/node_modules/.bin/eslint.cmd", "api/ruff.toml",
                     "api/.venv/bin/ruff", "other/Makefile"):
            self.write(path)
        self.write("web/package.json", json.dumps({"scripts": {"lint": "eslint .", "build": "build"}}))
        data = self.locate("web/src/app.ts", "api/deleted.py", "README.md")
        self.assertEqual(data["targets"], {
            "web/src/app.ts": ["web", "."], "api/deleted.py": ["api", "."], "README.md": ["."],
        })
        layers = data["layers"]
        self.assertEqual(layers["."]["package_managers"], ["pnpm"])
        self.assertEqual(layers["."]["ci"], [".github/workflows/check.yml"])
        self.assertEqual(layers["web"]["instructions"], ["AGENTS.md"])
        self.assertEqual(layers["web"]["scripts"], ["lint"])
        self.assertEqual(layers["web"]["local"], ["node_modules/.bin/eslint.cmd"])
        self.assertEqual(layers["api"]["inspect"], {"ruff": ["ruff.toml"]})
        self.assertEqual(layers["api"]["local"], [".venv/bin/ruff"])
        self.assertNotIn("other", layers)
        self.assertEqual(self.locate(".")["targets"], {".": ["."]})

    def test_reports_ambiguous_or_declared_manager_without_running_scripts(self):
        self.write("yarn.lock")
        self.write("package-lock.json")
        root = self.locate(".")["layers"]["."]
        self.assertIn("warning", root)
        self.assertEqual(root["package_managers"], ["npm", "yarn"])
        self.assertEqual(root["on_path"], [])
        script = "echo executed > side-effect"
        self.write("package.json", json.dumps({
            "packageManager": "yarn@4.0.0",
            "scripts": {"lint": script, "prelint": script, "lint:fix": "eslint --fix ."},
        }))
        root = self.locate(".")["layers"]["."]
        self.assertEqual(root["package_managers"], ["yarn"])
        self.assertEqual(root["scripts"], ["lint", "lint:fix"])
        self.assertNotIn(script, str(root))
        self.assertFalse((self.root / "side-effect").exists())

    def test_empty_project_and_invalid_manifest(self):
        self.assertEqual(self.locate("foo.py")["layers"], {})
        self.write("package.json", "{")
        self.assertIn("warning", self.locate(".")["layers"]["."])

    def test_rejects_outside_paths_and_ignores_external_config(self):
        for path in ("../other", self.root.parent):
            self.locate(path, expect_error=True)
        outside = self.root.parent / "outside"
        outside.mkdir()
        (outside / "package.json").write_text("{}", encoding="utf-8")
        try:
            (self.root / "link").symlink_to(outside, target_is_directory=True)
            (self.root / "package.json").symlink_to(outside / "package.json")
        except OSError as error:
            self.skipTest(str(error))
        self.locate("link/app.py", expect_error=True)
        self.assertEqual(self.locate(".")["layers"], {})


if __name__ == "__main__":
    unittest.main()
