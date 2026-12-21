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

    def locate(self, *paths, expect_error=False):
        result = subprocess.run(
            [sys.executable, str(LOCATOR), "--root", str(self.root), "--", *map(str, paths)],
            cwd=self.root, env={**os.environ, "PATH": ""}, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 2 if expect_error else 0, result.stderr)
        if not expect_error:
            return json.loads(result.stdout)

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
