from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install-codex.sh"
WORKFLOW_SKILLS = (
    "run-adaptive",
    "run-simple",
    "run-flow",
    "run-pipeline",
    "run-general",
    "run-spec",
    "run-ci",
    "run-modernize",
    "run-analysis",
    "run-ux",
    "run-committee",
)
CAPABILITY_SKILLS = (
    "agy-exec",
    "artgen-scaffold",
    "decide",
    "design-system-advisor",
    "devtools-ux-audit",
    "frontend-aesthetic-director",
    "opencode-exec",
    "ui-communication-designer",
    "ui-ux-workflow",
)
MANAGED_SKILLS = WORKFLOW_SKILLS + CAPABILITY_SKILLS


class CodexSkillInstallerIntegrationTest(unittest.TestCase):
    def run_installer(
        self,
        home: Path,
        *args: str,
        check: bool = True,
        env_overrides: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        home.mkdir(parents=True, exist_ok=True)
        return subprocess.run(
            ["bash", str(INSTALLER), *args],
            cwd=REPO_ROOT,
            env={
                **os.environ,
                "HOME": str(home),
                **(env_overrides or {}),
            },
            check=check,
            capture_output=True,
            text=True,
        )

    def assert_managed_collection(self, user_skills_root: Path) -> None:
        for name in MANAGED_SKILLS:
            with self.subTest(skill=name):
                skill_root = user_skills_root / name
                self.assertTrue((skill_root / "SKILL.md").is_file())
                skill_text = (skill_root / "SKILL.md").read_text(encoding="utf-8")
                if name == "design-system-advisor":
                    self.assertIn(f"\nname: {name}\n", skill_text)
                    for reference in (
                        "chooser.md", "foundations-and-patterns.md", "ant-design.md",
                        "apple-hig.md", "atlassian.md", "carbon.md", "fluent-2.md",
                        "material-3.md", "scenario-examples.md", "spectrum-2.md",
                    ):
                        path = skill_root / "references" / reference
                        source = REPO_ROOT / "skills" / name / "references" / reference
                        self.assertEqual(path.read_bytes(), source.read_bytes(), reference)
                if name == "decide":
                    self.assertTrue((skill_root / "references" / "setup.md").is_file())
                    self.assertIn("decisions.js", skill_text)
                    self.assertIn("decide.py", skill_text)
                    self.assertIn("decide.sh", skill_text)
                    self.assertIn("decide.ps1", skill_text)
                if name == "artgen-scaffold":
                    full_handoff = (
                        skill_root / "references" / "full-handoff.md"
                    ).read_text(encoding="utf-8")
                    for heading in (
                        "### Request Record",
                        "### Asset Brief",
                        "### Reusable Prompt",
                        "### Suggested Outputs",
                        "### Manual Checks",
                        "### External Handoff Package",
                        "### Direct Use Prompt",
                    ):
                        self.assertIn(heading, full_handoff)
                    for identifier in (
                        "request_id = <asset_slug>-request-v001",
                        "brief_id = <asset_slug>-brief-v001",
                        "prompt_id = <asset_slug>-prompt-v001",
                        "output_id = <asset_slug>-output-v001",
                    ):
                        self.assertIn(identifier, full_handoff)
                    for entry_label in (
                        "`asset style or visible style assumption`",
                        "`size input or visible size assumption`",
                        "`asset style`",
                        "`size input or stated size assumption`",
                        "`prompt`",
                    ):
                        self.assertIn(entry_label, full_handoff)
                    self.assertIn(
                        "a non-empty `prompt` containing the full reusable prompt text",
                        full_handoff,
                    )
                    self.assertIn(
                        "a `prompt_reference` that explicitly targets this response's "
                        "Reusable Prompt or Direct Use Prompt for the same `prompt_id` "
                        "and `version_marker`",
                        full_handoff,
                    )
                if name in WORKFLOW_SKILLS:
                    mode = name.removeprefix("run-")
                    if name == "run-adaptive":
                        for target in ("simple", "flow", "pipeline"):
                            self.assertIn(f"orchestrator-{target}.toml", skill_text)
                        self.assertNotIn("orchestrator-adaptive.toml", skill_text)
                        self.assertIn("--prompt=off|on", skill_text)
                        self.assertIn(
                            "--preset=balanced|autonomous|careful|delivery|interactive",
                            skill_text,
                        )
                    else:
                        self.assertIn(
                            "${CODEX_HOME:-$HOME/.codex}/agents/"
                            f"orchestrator-{mode}.toml",
                            skill_text,
                        )
                    self.assertIn("profile_eligibility", skill_text)
                    self.assertIn("Always query", skill_text)
                    self.assertIn("workspace without a profile reports global inheritance", skill_text)
                    self.assertIn("status cannot be verified", skill_text)
                    self.assertIn("`health` is not `ok`", skill_text)
                    self.assertIn("never dispatch through an unhealthy or orphaned profile", skill_text)
                    self.assertNotIn("Read `.codex/agents/", skill_text)
                    self.assertNotIn("first consult `.codex/agents/", skill_text)
                openai_metadata = (
                    skill_root / "agents" / "openai.yaml"
                ).read_text(encoding="utf-8")
                self.assertIn(f"${name}", openai_metadata)
                if name in WORKFLOW_SKILLS or name in {"agy-exec", "opencode-exec"}:
                    self.assertIn("allow_implicit_invocation: false", openai_metadata)
                if name in {"agy-exec", "opencode-exec"}:
                    self.assertTrue((skill_root / "references" / "auto-models.md").is_file())
                    self.assertIn("(references/auto-models.md)", skill_text)
                marker = json.loads(
                    (skill_root / ".agents-pipeline-skill.json").read_text(
                        encoding="utf-8"
                    )
                )
                self.assertEqual(marker["skill_name"], name)
                self.assertEqual(marker["version"], 2)
                self.assertRegex(marker["content_sha256"], r"^[0-9a-f]{64}$")
        self.assertFalse((user_skills_root / "run-goal").exists())

    def test_default_global_install_places_formal_skills_in_user_discovery_root(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            home = Path(raw_temp) / "home"

            home.mkdir(parents=True)
            credential_file = home / ".env.local"
            credential_contents = "OPENAI_API_KEY=" + "-".join(("sk", "synthetic", "install", "fixture")) + "\n"
            credential_file.write_text(credential_contents, encoding="utf-8")
            credential_file.chmod(0o600)

            result = self.run_installer(home, "--no-backup")

            self.assert_managed_collection(home / ".agents" / "skills")
            self.assertIn("`$run-adaptive`", result.stdout)
            self.assertIn("`$run-pipeline <task>`", result.stdout)
            self.assertIn("`$agy-exec`", result.stdout)
            self.assertIn("`$design-system-advisor`", result.stdout)
            self.assertIn("`$opencode-exec`", result.stdout)
            self.assertIn("compatibility aliases", result.stdout)
            manifest = json.loads(
                (home / ".codex" / ".agents-pipeline-codex-manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(manifest["version"], 4)
            self.assertEqual(manifest["managed_skill_names"], sorted(MANAGED_SKILLS))
            self.assertEqual(manifest["managed_skill_sync_state"], "ready")
            self.assertEqual(
                manifest["managed_user_skills_root"],
                (home / ".agents" / "skills").resolve().as_posix(),
            )
            installed_ui_skill = (
                home / ".agents" / "skills" / "ui-ux-workflow" / "SKILL.md"
            ).read_text(encoding="utf-8")
            self.assertIn(
                (home / ".codex" / "agents-pipeline" / "protocols").as_posix(),
                installed_ui_skill,
            )
            self.assertNotIn("../../protocols/", installed_ui_skill)
            support = home / ".codex" / "agents-pipeline"
            installed_decide = (home / ".agents" / "skills" / "decide" / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn((support / "tools" / "decisions.js").as_posix(), installed_decide)
            self.assertIn((support / "scripts" / "decide.py").as_posix(), installed_decide)
            self.assertIn((support / "scripts" / "decide.sh").as_posix(), installed_decide)
            self.assertIn((support / "scripts" / "decide.ps1").as_posix(), installed_decide)
            request = json.dumps({"input": "fixture", "questions": [
                {"type": "predicate", "name": "q", "instructions": "Question"}
            ]})
            for command in (["node", str(support / "tools" / "decisions.js")],
                            [sys.executable, str(support / "scripts" / "decide.py"), "run"],
                            ["bash", str(support / "scripts" / "decide.sh"), "run"]):
                smoke = subprocess.run(command + ["--input", "-", "--dry-run"], input=request,
                                       cwd=home, capture_output=True, text=True, check=False)
                self.assertEqual(smoke.returncode, 0, smoke.stderr)
                self.assertEqual(json.loads(smoke.stdout)["status"], "dry_run")
            binding = home / ".agents-pipeline" / "decide.json"
            entrypoint = ["bash", str(support / "scripts" / "decide.sh"), "--config-file", str(binding)]
            bound = subprocess.run(entrypoint + ["set", "--env-file", str(credential_file)], cwd=home,
                                   capture_output=True, text=True, check=False)
            self.assertEqual(bound.returncode, 0, bound.stderr)
            saved_binding = binding.read_bytes()
            self.run_installer(home, "--no-backup")
            after_update = subprocess.run(entrypoint + ["status"], cwd=home, capture_output=True, text=True, check=False)
            self.assertEqual(after_update.returncode, 0, after_update.stderr)
            self.assertTrue(json.loads(after_update.stdout)["configured"])
            self.assertEqual(binding.read_bytes(), saved_binding)
            self.assertEqual(credential_file.read_text(encoding="utf-8"), credential_contents)
            installed_art_director = (
                home / ".codex" / "agents" / "art-director.toml"
            ).read_text(encoding="utf-8")
            self.assertIn(
                "SKILL.md` solely to perform the same role",
                installed_art_director,
            )
            self.assertIn(
                "Treat the root read as mandatory in any requested or required execution evidence",
                installed_art_director,
            )

    def test_upgrade_from_shipped_skill_manifests_preserves_settings_and_adds_skills(
        self,
    ) -> None:
        for catalog, missing_skills in (
            ("pre-Decide", ("agy-exec", "decide", "design-system-advisor", "opencode-exec")),
            ("pre-OpenCode", ("agy-exec", "design-system-advisor", "opencode-exec")),
            ("v0.49.1", ("agy-exec", "design-system-advisor")),
            ("pre-Advisor", ("design-system-advisor",)),
        ):
            with self.subTest(catalog=catalog), tempfile.TemporaryDirectory() as raw_temp:
                home = Path(raw_temp) / "home"
                self.run_installer(home, "--no-backup")
                target = home / ".codex"
                skills = home / ".agents" / "skills"
                manifest_path = target / ".agents-pipeline-codex-manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                for name in missing_skills:
                    manifest["managed_skill_names"].remove(name)
                    shutil.rmtree(skills / name)
                manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
                config_path = target / "config.toml"
                before_config = config_path.read_bytes()
                before_manifest = manifest_path.read_bytes()

                self.run_installer(home, "--no-backup", "--dry-run")
                self.assertEqual(manifest_path.read_bytes(), before_manifest)
                self.assertEqual(config_path.read_bytes(), before_config)
                for name in missing_skills:
                    self.assertFalse((skills / name).exists())
                self.run_installer(home, "--no-backup")
                updated = json.loads(manifest_path.read_text(encoding="utf-8"))
                self.assertEqual(updated["managed_skill_names"], sorted(MANAGED_SKILLS))
                self.assertEqual(updated["managed_skill_sync_state"], "ready")
                self.assertEqual(config_path.read_bytes(), before_config)
                self.assert_managed_collection(skills)

    def test_explicit_custom_global_target_requires_explicit_user_skill_root(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            target = root / "custom-codex"

            self.run_installer(home, "--target", str(target), "--no-backup")
            self.assertFalse((home / ".agents" / "skills").exists())

            user_skills = root / "custom-user-skills"
            self.run_installer(
                home,
                "--target",
                str(target),
                "--user-skills-root",
                str(user_skills),
                "--no-backup",
            )
            self.assert_managed_collection(user_skills)

    def test_direct_workspace_materialization_never_installs_user_skills(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            workspace = root / "workspace"
            target = workspace / ".codex"

            self.run_installer(
                home,
                "--target",
                str(target),
                "--workspace-root",
                str(workspace),
                "--no-backup",
            )

            self.assertFalse((home / ".agents" / "skills").exists())
            self.assertFalse((workspace / ".agents" / "skills").exists())
            self.assertTrue((target / "agents-pipeline" / "skills").is_dir())

            rejected = self.run_installer(
                home,
                "--target",
                str(target),
                "--workspace-root",
                str(workspace),
                "--user-skills-root",
                str(root / "must-not-write"),
                "--no-backup",
                check=False,
            )
            self.assertEqual(rejected.returncode, 2)
            self.assertIn("never installs user skills", rejected.stderr)
            self.assertFalse((root / "must-not-write").exists())

    def test_unmarked_managed_skill_is_replaced_and_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            target = root / "custom-codex"
            user_skills = root / "user-skills"
            collision = user_skills / "run-pipeline"
            collision.mkdir(parents=True)
            (collision / "SKILL.md").write_text("user-owned\n", encoding="utf-8")

            self.run_installer(
                home,
                "--target",
                str(target),
                "--user-skills-root",
                str(user_skills),
                "--no-backup",
            )

            self.assert_managed_collection(user_skills)
            self.assertTrue((target / "agents-pipeline").is_dir())
            self.assertNotEqual(
                (collision / "SKILL.md").read_text(encoding="utf-8"),
                "user-owned\n",
            )
            backups = list(
                (
                    user_skills.parent
                    / f".{user_skills.name}.agents-pipeline-backups"
                ).glob("agents-pipeline-skills-*")
            )
            self.assertEqual(len(backups), 1)
            self.assertEqual(
                (backups[0] / "run-pipeline" / "SKILL.md").read_text(
                    encoding="utf-8"
                ),
                "user-owned\n",
            )

    def test_unmarked_support_root_is_replaced_before_skill_install(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            target = root / "custom-codex"
            support = target / "agents-pipeline"
            support.mkdir(parents=True)
            (support / "user.txt").write_text("preserve\n", encoding="utf-8")
            user_skills = root / "user-skills"

            self.run_installer(
                home,
                "--target",
                str(target),
                "--user-skills-root",
                str(user_skills),
                "--no-backup",
            )

            self.assert_managed_collection(user_skills)
            self.assertTrue((support / ".agents-pipeline-support.json").is_file())
            self.assertFalse((support / "user.txt").exists())

    def test_actual_role_export_failure_leaves_discovery_skills_untouched(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            fake_bin = root / "bin"
            fake_bin.mkdir()
            python_wrapper = fake_bin / "python3"
            python_wrapper.write_text(
                f"""#!{sys.executable}
import os
import sys

if (
    len(sys.argv) > 1
    and sys.argv[1].endswith("/scripts/install-codex-config.py")
    and "--dry-run" not in sys.argv[2:]
):
    raise SystemExit(97)
os.execv({sys.executable!r}, [{sys.executable!r}, *sys.argv[1:]])
""",
                encoding="utf-8",
            )
            python_wrapper.chmod(0o755)

            result = self.run_installer(
                home,
                "--no-backup",
                check=False,
                env_overrides={
                    "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}"
                },
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Codex role export", result.stderr)
            self.assertFalse((home / ".agents" / "skills").exists())
            self.assertFalse((home / ".codex" / "agents-pipeline").exists())

    def test_skill_sync_failure_leaves_manifest_pending_and_health_incomplete(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            self.run_installer(home, "--no-backup")
            fake_bin = root / "bin"
            fake_bin.mkdir()
            python_wrapper = fake_bin / "python3"
            python_wrapper.write_text(
                f"""#!{sys.executable}
import os
import sys

if (
    len(sys.argv) > 1
    and sys.argv[1].endswith("/scripts/sync-codex-skills.py")
    and "--dry-run" not in sys.argv[2:]
):
    raise SystemExit(98)
os.execv({sys.executable!r}, [{sys.executable!r}, *sys.argv[1:]])
""",
                encoding="utf-8",
            )
            python_wrapper.chmod(0o755)

            failed = self.run_installer(
                home,
                "--no-backup",
                check=False,
                env_overrides={
                    "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}"
                },
            )

            self.assertNotEqual(failed.returncode, 0)
            self.assertIn("Codex skill sync failed", failed.stderr)
            target = home / ".codex"
            manifest = json.loads(
                (target / ".agents-pipeline-codex-manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(manifest["managed_skill_sync_state"], "pending")
            status = subprocess.run(
                [
                    sys.executable,
                    str(target / "agents-pipeline" / "tools" / "agent-profile.py"),
                    "status",
                    "--runtime",
                    "codex",
                    "--scope",
                    "global",
                    "--target",
                    str(target),
                    "--json",
                ],
                cwd=REPO_ROOT,
                env={**os.environ, "HOME": str(home)},
                check=True,
                capture_output=True,
                text=True,
            )
            payload = json.loads(status.stdout)
            self.assertEqual(payload["health"], "incomplete")
            self.assertIn("skills:sync-pending", payload["missing_generated_files"])

    def test_legacy_capability_skill_is_replaced_without_migration_flag(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            root = Path(raw_temp)
            home = root / "home"
            legacy = home / ".agents" / "skills" / "artgen-scaffold"
            legacy.mkdir(parents=True)
            legacy_text = (
                "---\nname: artgen-scaffold\ndescription: Legacy copy.\n---\n\nLegacy.\n"
            )
            (legacy / "SKILL.md").write_text(legacy_text, encoding="utf-8")

            self.run_installer(home, "--no-backup")
            self.assert_managed_collection(home / ".agents" / "skills")
            backups = list(
                (home / ".agents" / ".skills.agents-pipeline-backups").glob(
                    "agents-pipeline-skills-*"
                )
            )
            self.assertEqual(len(backups), 1)
            self.assertEqual(
                (backups[0] / "artgen-scaffold" / "SKILL.md").read_text(
                    encoding="utf-8"
                ),
                legacy_text,
            )

    def test_global_status_detects_modified_discovery_skill(self) -> None:
        with tempfile.TemporaryDirectory() as raw_temp:
            home = Path(raw_temp) / "home"
            self.run_installer(home, "--no-backup")
            target = home / ".codex"
            profile_tool = target / "agents-pipeline" / "tools" / "agent-profile.py"

            def status() -> dict[str, object]:
                result = subprocess.run(
                    [
                        sys.executable,
                        str(profile_tool),
                        "status",
                        "--runtime",
                        "codex",
                        "--scope",
                        "global",
                        "--target",
                        str(target),
                        "--json",
                    ],
                    cwd=REPO_ROOT,
                    env={**os.environ, "HOME": str(home)},
                    check=True,
                    capture_output=True,
                    text=True,
                )
                return json.loads(result.stdout)

            healthy = status()
            self.assertEqual(healthy["health"], "ok")
            self.assertEqual(healthy["managed_skill_count"], len(MANAGED_SKILLS))

            modified = home / ".agents" / "skills" / "ui-ux-workflow" / "SKILL.md"
            modified.write_text(
                modified.read_text(encoding="utf-8") + "\nlocal mutation\n",
                encoding="utf-8",
            )
            unhealthy = status()
            self.assertEqual(unhealthy["health"], "incomplete")
            self.assertIn(
                "skills:ui-ux-workflow/integrity",
                unhealthy["missing_generated_files"],
            )

            self.run_installer(home, "--no-backup")
            repaired = status()
            self.assertEqual(repaired["health"], "ok")
            backups = list(
                (home / ".agents" / ".skills.agents-pipeline-backups").glob(
                    "agents-pipeline-skills-*"
                )
            )
            self.assertEqual(len(backups), 1)
            self.assertIn(
                "local mutation",
                (backups[0] / "ui-ux-workflow" / "SKILL.md").read_text(
                    encoding="utf-8"
                ),
            )


if __name__ == "__main__":
    unittest.main()
