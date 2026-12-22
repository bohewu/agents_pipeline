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

    def locate(self, *paths, expect_error=False, facts=None, path=""):
        options = ["--bootstrap-json", json.dumps(facts)] if facts is not None else []
        result = subprocess.run(
            [sys.executable, str(LOCATOR), "--root", str(self.root), *options, "--", *map(str, paths)],
            cwd=self.root, env={**os.environ, "PATH": path}, capture_output=True, text=True, timeout=10,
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

    def test_style_and_markup_evidence_is_scoped_and_separate_from_vue_checks(self):
        for path in (".github/workflows/web.yml", "pnpm-lock.yaml", "web/.stylelintrc.json",
                     "web/stylelint.config.mjs", "web/.stylelintignore", "web/.htmlvalidate.json",
                     "web/.htmlvalidateignore", "web/html-validate.config.cjs",
                     "web/node_modules/.bin/stylelint.cmd", "web/node_modules/.bin/html-validate.cmd",
                     "web/node_modules/.bin/vue-tsc.cmd", "other/.htmlvalidate.json"):
            self.write(path)
        script = "stylelint **/*.css && echo executed > side-effect"
        self.write("web/package.json", json.dumps({
            "packageManager": "pnpm@10.0.0",
            "stylelint": {"rules": {"color-no-invalid-hex": True}},
            "scripts": {
                "lint:js": "eslint .", "stylelint": script,
                "lint:html": "html-validate **/*.html", "html-validate": "html-validate .",
                "type-check": "vue-tsc --noEmit", "lint:all": "run-s lint:*",
            },
            "devDependencies": {
                "eslint": "1.0.0", "eslint-plugin-vue": "1.0.0", "vue-tsc": "1.0.0",
                "stylelint": "1.0.0", "stylelint-config-standard": "1.0.0",
                "html-validate": "1.0.0", "html-validate-vue": "1.0.0",
            },
        }))
        path_binary = "stylelint.cmd" if sys.platform == "win32" else "stylelint"
        self.write(f"path-bin/{path_binary}")
        (self.root / "path-bin" / path_binary).chmod(0o755)
        result = self.locate("web/src/App.vue", path=str(self.root / "path-bin"))
        self.assertEqual(result["targets"], {"web/src/App.vue": ["web", "."]})
        self.assertEqual(result["layers"]["."]["ci"], [".github/workflows/web.yml"])
        self.assertNotIn("other", result["layers"])
        web = result["layers"]["web"]
        self.assertEqual(web["inspect"]["stylelint"], [
            ".stylelintignore", ".stylelintrc.json", "package.json", "stylelint.config.mjs",
        ])
        self.assertEqual(web["inspect"]["html-validate"], [
            ".htmlvalidate.json", ".htmlvalidateignore", "html-validate.config.cjs",
        ])
        self.assertEqual(web["tool_scripts"], {
            "eslint": ["lint:js"], "stylelint": ["stylelint"],
            "html-validate": ["html-validate", "lint:html"], "vue-tsc": ["type-check"],
        })
        self.assertEqual(web["tool_dependencies"], {
            "eslint": ["eslint", "eslint-plugin-vue"], "stylelint": ["stylelint", "stylelint-config-standard"],
            "html-validate": ["html-validate", "html-validate-vue"], "vue-tsc": ["vue-tsc"],
        })
        self.assertEqual(web["ambiguous_scripts"], ["lint:all"])
        self.assertEqual(web["local"], [f"node_modules/.bin/{tool}.cmd" for tool in
                                        ("html-validate", "stylelint", "vue-tsc")])
        self.assertIn("stylelint", web["on_path"])
        self.assertNotIn(script, str(result))
        self.assertFalse((self.root / "web/side-effect").exists())

    def test_web_bootstrap_proposes_independent_setup_and_requires_authority(self):
        self.write("pnpm-lock.yaml")
        self.write("web/package.json", json.dumps({
            "packageManager": "pnpm@10.0.0", "eslintConfig": {"root": True},
            "scripts": {"lint": "eslint . && vue-tsc --noEmit", "lint:js": "pnpm exec eslint .",
                        "build": "vue-tsc --noEmit && vite build"},
            "devDependencies": {"eslint": "1.0.0", "vue-tsc": "1.0.0"},
        }))
        auth = {"authorized": True, "source": "explicit_user", "source_ref": "approve web development setup"}
        facts = {"state": "absent", "intent": "implement", "validation_infrastructure": auth}

        def decision(stack, **overrides):
            return self.locate("web/src/App.vue", facts={**facts, "stack": stack, **overrides})["bootstrap"]

        for stack, tool, dependency in (
            ("css", "Stylelint", "stylelint"), ("scss", "Stylelint", "postcss-scss"),
            ("vue-style", "Stylelint", "postcss-html"), ("html", "HTML-Validate", "html-validate"),
            ("vue-template", "HTML-Validate", "html-validate-vue"),
        ):
            with self.subTest(stack=stack):
                proposed = decision(stack)
                self.assertEqual((proposed["action"], proposed["tool"]), ("propose", tool))
                self.assertEqual(proposed["proposal"]["package_manager"], "pnpm")
                self.assertIn(dependency, proposed["proposal"]["dev_dependencies"])
                for intent in ("adopt", "scaffold"):
                    setup = decision(stack, intent=intent)
                    self.assertEqual(setup["action"], "setup")
                    self.assertFalse(setup["install_ref_present"])
                    self.assertEqual(setup["proposal"], proposed["proposal"])
                self.assertTrue(decision(stack, intent="scaffold", install_ref="install locked dev tooling")
                                ["install_ref_present"])
                self.assertEqual(decision(stack, intent="adopt", validation_infrastructure={})["action"], "propose")
        vue_style = decision("vue-style")["proposal"]
        self.assertEqual(vue_style["settings"]["overrides"], [{"files": ["**/*.vue"], "customSyntax": "postcss-html"}])
        self.assertIn("non-CSS", vue_style["prerequisite"])
        vue_markup = decision("vue-template")["proposal"]
        self.assertEqual(vue_markup["settings"]["transform"], {r"^.*\.vue$": "html-validate-vue"})
        self.assertIn("html-validate-vue:recommended", vue_markup["settings"]["extends"])
        self.assertEqual(decision("vue")["action"], "inspect")
        self.assertFalse((self.root / "web/node_modules").exists())
        self.assertEqual(self.locate("other.html", facts={"state": "absent", "stack": "html"})
                         ["bootstrap"]["proposal"]["package_manager"], "pnpm")

    def test_web_bootstrap_inspects_matching_evidence_and_ambiguity(self):
        facts = {"state": "absent", "intent": "adopt", "validation_infrastructure": {
            "authorized": True, "source": "explicit_user", "source_ref": "approve adoption",
        }}

        def decision(stack):
            return self.locate("web/App.vue", facts={**facts, "stack": stack})["bootstrap"]

        self.write("web/package.json", "{}")
        self.assertEqual(decision("css")["action"], "setup")
        self.assertIsNone(decision("css")["proposal"]["package_manager"])
        self.write("web/package.json", json.dumps({"devDependencies": {"stylelint": "1.0.0"}}))
        self.assertEqual(decision("css")["action"], "inspect")
        self.assertEqual(decision("html")["action"], "setup")
        self.write("web/package.json", json.dumps({"stylelint": {}}))
        self.assertEqual(decision("vue-style")["action"], "inspect")
        self.write("web/package.json", "{}")
        self.write("web/node_modules/.bin/html-validate.cmd")
        self.assertEqual(decision("html")["action"], "inspect")
        self.assertEqual(decision("css")["action"], "setup")
        (self.root / "web/node_modules/.bin/html-validate.cmd").unlink()
        self.write("web/package.json", json.dumps({"scripts": {"lint:html": "html-validate ."}}))
        self.assertEqual(decision("vue-template")["action"], "inspect")
        self.assertEqual(decision("scss")["action"], "setup")
        self.write("web/package.json", json.dumps({"scripts": {"lint": "run-s checks:*"}}))
        for stack in ("vue", "css", "html"):
            self.assertEqual(decision(stack)["action"], "inspect")
        self.write("web/package.json", "{}")
        self.write("web/.stylelintignore")
        self.write("web/.htmlvalidateignore")
        for stack in ("vue-style", "vue-template"):
            self.assertEqual(decision(stack)["action"], "inspect")

    def test_web_restore_uses_existing_locked_check_and_separate_install_authority(self):
        self.write("web/package.json", json.dumps({
            "packageManager": "npm@10.0.0", "devDependencies": {"stylelint": "1.0.0", "html-validate": "1.0.0"},
            "scripts": {"lint:css": "stylelint .", "lint:html": "html-validate ."},
        }))
        self.write("web/package-lock.json", json.dumps({"lockfileVersion": 3, "packages": {
            "node_modules/stylelint": {"version": "1.0.0"}, "node_modules/html-validate": {"version": "1.0.0"},
        }}))
        facts = {"state": "missing", "intent": "implement", "lockfile": "web/package-lock.json"}
        for stack in ("vue-style", "vue-template"):
            reviewed = {**facts, "stack": stack}
            self.assertEqual(self.locate("web/App.vue", facts=reviewed)["bootstrap"]["action"], "unavailable")
            reviewed["install_ref"] = "restore declared locked dev dependencies"
            self.assertEqual(self.locate("web/App.vue", facts=reviewed)["bootstrap"],
                             {"action": "restore", "lockfile": "web/package-lock.json"})
        self.write("web/yarn.lock")
        self.assertEqual(self.locate("web/App.vue", facts=reviewed)["bootstrap"]["action"], "unavailable")
        self.assertFalse((self.root / "web/node_modules").exists())

    def test_empty_project_and_invalid_manifest(self):
        self.assertEqual(self.locate("foo.py")["layers"], {})
        self.write("package.json", "{")
        self.assertIn("warning", self.locate(".")["layers"]["."])

    def test_framework_evidence_distinguishes_react_next_and_generic_typescript(self):
        self.write("react/package.json", json.dumps({
            "dependencies": {"react": "^19.0.0"},
            "devDependencies": {"typescript": "^5.9.3", "eslint": "9.39.5", "typescript-eslint": "^8.77.0",
                                "eslint-plugin-react-hooks": "^7.1.1", "eslint-plugin-jsx-a11y": "^6.10.2"},
            "scripts": {"lint": "eslint .", "typecheck": "tsc --noEmit"},
        }))
        self.write("react/eslint.config.mjs")
        self.write("react/tsconfig.json")
        self.write("react/node_modules/.bin/eslint")
        self.write("react/node_modules/eslint/package.json", json.dumps({"name": "eslint", "version": "9.39.5"}))
        self.write("next/package.json", json.dumps({
            "dependencies": {"next": "16.5.3", "react": "^19.0.0"},
            "scripts": {"build": "next build", "typecheck": "tsc --noEmit", "lint": "eslint ."},
            "devDependencies": {"eslint-config-next": "16.5.3"},
        }))
        self.write("next/next.config.mjs")
        self.write("next/eslint.config.mjs")
        self.write("generic/package.json", json.dumps({"devDependencies": {"typescript": "^5.9.3"}}))
        paths = ("react/src/App.jsx", "react/src/App.tsx", "next/app/page.tsx", "generic/index.ts", "generic/view.jsx")
        result = self.locate(*paths)
        checks = result["target_checks"]
        self.assertEqual([checks[path]["stack"] for path in paths],
                         ["react", "react", "nextjs", "typescript", "javascript"])
        self.assertEqual(checks[paths[1]]["project"], "react")
        self.assertTrue(checks[paths[1]]["jsx"])
        self.assertEqual(checks[paths[1]]["typecheck_candidates"], ["tsc"])
        self.assertNotIn("typecheck_candidates", checks[paths[0]])
        react = result["layers"]["react"]
        self.assertEqual(react["web_project"]["languages"], ["javascript", "typescript"])
        self.assertEqual(react["web_project"]["installed_versions"], {"eslint": "9.39.5"})
        self.assertIn("typescript-eslint", react["tool_dependencies"]["eslint"])
        self.assertEqual(react["tool_scripts"], {"eslint": ["lint"], "tsc": ["typecheck"]})
        self.assertIn("node_modules/.bin/eslint", react["local"])
        next_layer = result["layers"]["next"]
        self.assertEqual(next_layer["web_project"]["next_configs"], ["next.config.mjs"])
        self.assertEqual(next_layer["tool_scripts"], {"eslint": ["lint"], "tsc": ["typecheck"]})
        self.assertNotIn("build", next_layer["scripts"])

    def test_framework_proposals_preserve_legacy_and_select_compatible_flat_config(self):
        self.write("pnpm-lock.yaml")
        self.write("web/package.json", json.dumps({"dependencies": {"react": "^19.0.0"},
                                                  "devDependencies": {"typescript": "^5.9.3"}}))
        self.write("web/tsconfig.json")
        facts = {"state": "absent", "stack": "typescript", "intent": "adopt"}
        auth = {"authorized": True, "source": "explicit_user", "source_ref": "approve framework lint adoption"}

        def decision(**overrides):
            return self.locate("web/src/App.tsx", facts={**facts, **overrides})["bootstrap"]

        react = decision()
        self.assertEqual(react["action"], "propose")
        proposal = react["proposal"]
        self.assertEqual(proposal["package_root"], "web")
        self.assertEqual(proposal["package_manager"], "pnpm")
        self.assertEqual(proposal["config_file"], "eslint.config.mjs")
        self.assertIn("typescript-eslint@^8.77.0", proposal["dev_dependencies"])
        for text in ("ts.parser", "jsx: true", "react-hooks/rules-of-hooks", "jsx-a11y/alt-text"):
            self.assertIn(text, proposal["config_contents"])
        self.assertEqual(proposal["script"], {"lint": "eslint ."})
        self.assertEqual(proposal["typecheck"], "tsc --noEmit")
        self.assertFalse(decision(validation_infrastructure=auth)["install_ref_present"])
        self.assertTrue(decision(validation_infrastructure=auth, install_ref="install project dev dependencies")
                        ["install_ref_present"])
        self.write("web/package.json", json.dumps({"dependencies": {"react": "^19.0.0", "next": "^16.5.0"},
                                                  "scripts": {"build": "next build"}}))
        self.write("web/node_modules/next/package.json", json.dumps({"name": "next", "version": "16.5.3"}))
        next_proposal = decision()["proposal"]
        self.assertEqual(next_proposal["config_file"], "eslint.config.mjs")
        self.assertIn("eslint-config-next@16.5.3", next_proposal["dev_dependencies"])
        self.assertIn("eslint-config-next/core-web-vitals", next_proposal["config_contents"])
        self.assertIn("eslint-config-next/typescript", next_proposal["config_contents"])
        self.assertEqual(next_proposal["typecheck"], "tsc --noEmit")
        self.assertEqual(next_proposal["script"], {"lint": "eslint ."})
        self.write("web/package.json", json.dumps({"dependencies": {"next": "^15.1.0"},
                                                  "scripts": {"lint": "next lint", "build": "next build"}}))
        legacy = self.locate("web/app/page.tsx")["layers"]["web"]
        self.assertEqual(legacy["tool_scripts"], {"next-lint": ["lint"]})
        self.assertEqual(decision(stack="nextjs")["action"], "inspect")
        self.assertEqual(decision(stack="nextjs", state="ready"), {"action": "reuse"})
        self.write("web/package.json", json.dumps({"dependencies": {"next": "^15.1.0"}}))
        self.assertEqual(decision()["action"], "inspect")  # installed 16 conflicts
        (self.root / "web/node_modules/next/package.json").unlink()
        legacy = decision()["proposal"]
        self.assertEqual(legacy["config_file"], ".eslintrc.json")
        self.assertEqual(legacy["settings"]["extends"], ["next/core-web-vitals", "next/typescript"])
        self.write("web/.eslintrc.json")
        self.assertEqual(decision()["action"], "inspect")
        (self.root / "web/.eslintrc.json").unlink()
        self.write("web/biome.json")
        self.assertEqual(decision()["action"], "inspect")

    def test_operational_discovery_is_per_target_and_only_reports_candidates(self):
        for path, body in (
            ("script.sh", "#!/bin/sh\n"), ("bin/run", "#!/usr/bin/env -S bash -e\n"),
            ("bin/fish", "#!/usr/bin/env fish\n"), ("src/readme.txt", "normal text"),
            ("scripts/config.psd1", "@{}"), ("scripts/test.ps1", "#Requires -PSEdition Desktop\n#Requires -Version 5.1\n"),
            (".github/workflows/check.yml", ""), (".github/other.yml", ""),
            (".github/workflows/nested/no.yaml", ""), (".shellcheckrc", ""),
            ("scripts/PSScriptAnalyzerSettings.psd1", ""), (".github/actionlint.yaml", ""),
            ("other/.shellcheckrc", ""), ("tools/shellcheck", ""),
        ):
            self.write(path, body)
        paths = ("script.sh", "bin/run", "bin/fish", "src/readme.txt", "scripts/test.ps1",
                 "scripts/config.psd1", ".github/workflows/check.yml", ".github/other.yml", ".github/workflows/nested/no.yaml")
        result = self.locate(*paths)
        checks = result["target_checks"]
        self.assertEqual(set(checks), {paths[i] for i in (0, 1, 4, 5, 6)})
        self.assertEqual(checks["script.sh"]["lint_candidates"], ["shellcheck"])
        self.assertEqual(checks["scripts/test.ps1"]["host_candidates"], ["powershell", "pwsh"])
        self.assertEqual(checks["scripts/test.ps1"]["host_requirements"], ["5.1", "desktop"])
        self.assertEqual(checks[".github/workflows/check.yml"]["lint_candidates"], ["actionlint"])
        self.assertEqual(result["layers"]["."]["inspect"]["shellcheck"], [".shellcheckrc"])
        self.assertEqual(result["layers"]["."]["inspect"]["actionlint"], [".github/actionlint.yaml"])
        self.assertEqual(result["layers"]["scripts"]["inspect"]["pwsh"], ["PSScriptAnalyzerSettings.psd1"])
        self.assertEqual(result["layers"]["."]["local"], ["tools/shellcheck"])
        self.assertNotIn("other", result["layers"])
        self.assertEqual(checks["script.sh"]["on_path"], [])

    def test_operational_bootstrap_requires_reviewed_scope_host_and_authority(self):
        self.write("scripts/check.sh", "#!/bin/bash\n")
        self.write("scripts/check.ps1", "Write-Output 'hello'\n")
        self.write("scripts/legacy.ps1", "#requires -PSEdition Desktop\n")
        self.write(".github/workflows/check.yaml")
        auth = {"authorized": True, "source": "explicit_user", "source_ref": "approve operational lint"}

        def decision(path, stack, **overrides):
            return self.locate(path, facts={"state": "absent", "stack": stack, "intent": "adopt", **overrides})["bootstrap"]

        for path, stack, command in (("scripts/check.sh", "shell", "shellcheck"),
                                     (".github/workflows/check.yaml", "actions", "actionlint")):
            self.assertEqual(decision(path, stack)["action"], "propose")
            self.assertEqual(decision(path, stack)["proposal"]["command"], [command, "--", path])
            self.assertFalse(decision(path, stack, validation_infrastructure=auth)["install_ref_present"])
            self.assertEqual(decision(path, stack, state="unknown")["action"], "inspect")
        self.assertEqual(decision("scripts/check.ps1", "powershell")["proposal"]["host"], "pwsh")
        self.assertEqual(decision("scripts/legacy.ps1", "powershell")["action"], "inspect")
        desktop = {"edition": "Desktop", "version": "5.1.26100.10248"}
        self.assertEqual(decision("scripts/legacy.ps1", "powershell", powershell_host=desktop)["proposal"]["host"], "powershell")
        self.assertEqual(decision("scripts/legacy.ps1", "powershell", powershell_host={"edition": "Core", "version": "7.6.11"})["action"], "inspect")
        self.assertEqual(decision("scripts/missing.sh", "shell")["action"], "inspect")
        self.assertEqual(decision("scripts/check.ps1", "shell")["action"], "inspect")
        self.write("package.json", json.dumps({"scripts": {"lint:sh": "shellcheck scripts/check.sh",
                      "lint:workflow": "actionlint", "lint:ps": "pwsh -Command Invoke-ScriptAnalyzer -Path scripts/check.ps1"}}))
        layer = self.locate("scripts/check.ps1")["layers"]["."]
        self.assertEqual(layer["tool_scripts"], {"actionlint": ["lint:workflow"], "psscriptanalyzer": ["lint:ps"], "shellcheck": ["lint:sh"]})
        self.assertNotIn("-Path", str(layer))
        self.assertEqual(decision("scripts/check.ps1", "powershell", validation_infrastructure=auth)["action"], "inspect")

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
