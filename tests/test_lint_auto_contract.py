import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
PROTOCOL = "protocols/LINT_AUTO.md"
EXECUTION_SECTIONS = {
    "simple": ("12. Use `@test-runner`", "# OPTIONAL DIRECT REVIEW"),
    "general": ("## Stage 4 — Execution", "## Stage 5 — Summary"),
    "flow": ("Stage 3 — Dispatch & Execution", "# EXECUTOR OUTPUT CONTRACT"),
    "pipeline": ("Stage 5: Execute batches", "Stage 6: @reviewer"),
}
PLANNING_WORKFLOWS = ("spec", "analysis", "ux", "committee", "ci", "modernize")
WORKFLOWS = (*EXECUTION_SECTIONS, *PLANNING_WORKFLOWS)
WORKERS = ("executor", "generalist", "doc-writer", "peon", "test-runner", "reviewer")


def section(text: str, start: str, end: str) -> str:
    start_at = text.index(start)
    return " ".join(text[start_at:text.index(end, start_at)].split())


def initialization(workflow: str, text: str) -> str:
    if workflow == "simple":
        return section(text, "# DISPATCH POLICY", "2. Split the request")
    return section(text, "# PRE-FLIGHT (before Stage 0)", "# CHECKPOINT PROTOCOL")


class LintAutoContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        source = {
            name: (REPO_ROOT / f"agents/orchestrator-{name}.md").read_text(encoding="utf-8")
            for name in WORKFLOWS
        }
        source_workers = {
            name: (REPO_ROOT / f"agents/{name}.md").read_text(encoding="utf-8")
            for name in WORKERS
        }
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "codex"
            result = subprocess.run(
                [
                    sys.executable,
                    "scripts/export-codex-agents.py",
                    "--strict",
                    "--target-dir",
                    str(target),
                    "--resolve-support-refs-to",
                    str(REPO_ROOT),
                ],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode:
                raise AssertionError(result.stderr or result.stdout)
            exported = {
                name: tomllib.loads(
                    (target / f"agents/orchestrator-{name}.toml").read_text(encoding="utf-8")
                )["developer_instructions"]
                for name in WORKFLOWS
            }
            exported_workers = {
                name: tomllib.loads(
                    (target / f"agents/{name}.toml").read_text(encoding="utf-8")
                )["developer_instructions"]
                for name in WORKERS
            }
        cls.definitions = ((PROTOCOL, source), ((REPO_ROOT / PROTOCOL).as_posix(), exported))
        cls.worker_definitions = (source_workers, exported_workers)

    def test_pre_edit_capture_and_immutable_reference(self) -> None:
        for protocol, definitions in self.definitions:
            for workflow, bounds in EXECUTION_SECTIONS.items():
                with self.subTest(workflow=workflow, protocol=protocol):
                    handoff = section(definitions[workflow], *bounds)
                    capture = (
                        section(definitions[workflow], "2. Split the request", "3. Prefer")
                        if workflow == "simple" else handoff
                    )
                    self.assertIn("Before the first implementation dispatch", capture)
                    self.assertIn("before any task edit or Lint Bootstrap mutation", capture)
                    self.assertIn("in-scope user changes", capture)
                    self.assertIn("Serialize shared-root capture, edits and verification", capture)
                    self.assertIn("selected policy", handoff)
                    self.assertIn("original acceptance reference", handoff)
                    self.assertIn("same immutable baseline", handoff)
                    self.assertIn("Refresh current evidence when inputs change", handoff)
                    self.assertIn("uses Observe with disclosure and cannot satisfy Ratchet", handoff)
                    self.assertIn("ordinary lint exit verdict", handoff)
                    self.assertIn("comparison outcome, occurrence counts and limitations", handoff)
                    self.assertIn("temporary evidence" if workflow == "simple" else "run-local evidence", capture)
            with self.subTest(protocol=protocol):
                self.assertIn("then clean up at terminal completion", definitions["simple"])
                self.assertIn("Never invent a pre-edit baseline in test-only mode", definitions["pipeline"])
                self.assertIn("immutable baseline/current references", definitions["flow"])
                self.assertIn("Stage 6 reviewer and re-review handoffs", definitions["pipeline"])
                generate = section(definitions["ci"], "5) **generate**", "If `generate_mode = false`")
                self.assertIn("Before generation dispatch", generate)
                self.assertIn("limited to authorized configuration changes and before any task edit", generate)
                self.assertIn("same immutable baseline path and SHA-256", generate)
                self.assertIn("Planning stays read-only", definitions["modernize"])
        adaptive = (REPO_ROOT / "skills/run-adaptive/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("pre-edit baseline capture and immutable baseline handoffs", adaptive)
        self.assertIn("retain temporary evidence through wrapper completion and clean it up then", adaptive)

    def test_worker_and_review_policy_evidence(self) -> None:
        for workers in self.worker_definitions:
            for role, body in workers.items():
                with self.subTest(role=role):
                    self.assertIn("immutable", body)
                    self.assertIn("ordinary lint exit verdict", body)
                    self.assertIn("comparison outcome", body)
                    self.assertIn("existing/introduced/resolved/unknown counts", body)
                    self.assertIn("limitations", body)
            self.assertIn("before any task edit or Lint Bootstrap mutation", workers["executor"])
            self.assertIn("never replace it after edits", workers["test-runner"])
            self.assertIn("zero introduced and unknown occurrences", workers["reviewer"])
            self.assertIn("Preserve existing required lint and CI verdicts", workers["reviewer"])

    def test_policy_and_capture_protocol_survives_support_projection(self) -> None:
        protocol = (REPO_ROOT / PROTOCOL).read_text(encoding="utf-8")
        prepared_guidance = (
            '"identity_inputs":', '"planned":', "including clean files",
            "prepare --root .", "--prepared-sha256", "--exit-status",
            "actual successful compilation", "reuse --root .", "--snapshot-sha256",
            "Exit 0 means reusable, including when ordinary lint failed",
            "Never revalidate historical baseline facts against the edited checkout",
            "same original baseline", "reuse reference and basis", "capture --facts",
        )
        summary_guidance = (
            'summary \\', '--module frontend --tool eslint --policy ratchet --state reused',
            '--comparison "$evidence/current.compare.json"', 'TestReport.evidence',
            'Interpret `null` counts as unknown', 'label any `observed_counts` as partial',
        )
        for phrase in (
            "| Strict |", "| Observe |", "| Ratchet |",
            "explicitly accepts existing lint debt in the specified module",
            "cannot satisfy an accepted Ratchet requirement",
            "Never reconstruct a baseline from an already modified task state",
            "A subsequent separately accepted run captures a fresh baseline",
            "PR merge-base only when comparison to that PR is explicitly authorized",
            "without switching, resetting, stashing or otherwise modifying the user's checkout",
            "never append an absence claim after edits",
            "Test-only verification may compare with an existing valid baseline",
            "zero introduced diagnostics and zero unknown diagnostics",
            "report_sha256", "--baseline-sha256", "--current-sha256",
            "A Ratchet pass never waives an existing required lint check or CI failure",
            ".NET Roslyn SARIF 2.1 and Cargo Clippy JSON Lines",
            "actual successful process exit status of 0",
            '"project":', '"target_framework":', '"configuration":', '"platform":',
            '"manifest":', '"package":', '"target_name":', '"target_kind":',
            '"features":', '"target_triple":', '"profile":',
            "--no-restore --no-incremental", "%2cversion=2.1",
            "--locked --offline --message-format=json",
            "including clean files", "single final successful",
            *prepared_guidance,
            *summary_guidance,
        ):
            self.assertIn(phrase, protocol)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "support"
            sync = subprocess.run(
                [
                    sys.executable, "scripts/sync-runtime-support.py",
                    "--source-root", str(REPO_ROOT), "--target-root", str(target),
                ],
                cwd=REPO_ROOT, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(sync.returncode, 0, sync.stderr or sync.stdout)
            helper = target / "tools/lint-ratchet.py"
            self.assertEqual(helper.read_bytes(), (REPO_ROOT / "tools/lint-ratchet.py").read_bytes())
            for adapter in (
                "lint_ratchet_sarif.py",
                "lint_ratchet_clippy.py",
                "lint_ratchet_web.py",
                "lint_ratchet_script.py",
                "lint_ratchet_psscriptanalyzer.py",
                "lint-psscriptanalyzer.ps1",
            ):
                self.assertEqual((helper.parent / adapter).read_bytes(), (REPO_ROOT / "tools" / adapter).read_bytes())
            cli = subprocess.run([sys.executable, str(helper), "--help"], cwd=target,
                                 capture_output=True, text=True, timeout=10)
            self.assertEqual(cli.returncode, 0, cli.stderr or cli.stdout)
            for operation, flags in (
                ("prepare", ("--root", "--inputs", "--output")),
                ("capture", ("--facts", "--prepared", "--prepared-sha256", "--exit-status", "--report")),
                ("reuse", ("--root", "--inputs", "--snapshot", "--snapshot-sha256")),
                ("summary", ("--module", "--tool", "--policy", "--state", "--comparison",
                             "--exit-status", "--findings-count", "--reason")),
            ):
                self.assertIn(operation, cli.stdout)
                help_result = subprocess.run([sys.executable, str(helper), operation, "--help"], cwd=target,
                                             capture_output=True, text=True, timeout=10)
                self.assertEqual(help_result.returncode, 0, help_result.stderr or help_result.stdout)
                for flag in flags:
                    self.assertIn(flag, help_result.stdout)
            projected_protocol = (target / PROTOCOL).read_text(encoding="utf-8")
            self.assertIn(helper.as_posix(), projected_protocol)
            for phrase in (*prepared_guidance, *summary_guidance):
                self.assertIn(phrase, projected_protocol)
            self.assertIn("stylelint --formatter json --output-file", projected_protocol)
            self.assertIn('html-validate --formatter "json=', projected_protocol)
            self.assertIn("postcss-html", projected_protocol)
            self.assertIn("html-validate-vue", projected_protocol)
            self.assertIn("same immutable baseline", (target / "agents/orchestrator-pipeline.md").read_text(encoding="utf-8"))

    def test_initialization_discovers_after_target_and_profile_checks(self) -> None:
        for protocol, definitions in self.definitions:
            for workflow, text in definitions.items():
                with self.subTest(workflow=workflow, protocol=protocol):
                    init = initialization(workflow, text)
                    entry = "entry and any continuation" if workflow == "simple" else "fresh entry and resume"
                    self.assertIn(f"After target and profile checks, on {entry}, read `{protocol}`", init)
                    self.assertIn("read-only discovery in in-scope repositories only", init)

    def test_implementation_handoffs_cover_changed_modules_and_reuse_evidence(self) -> None:
        for protocol, definitions in self.definitions:
            for workflow, bounds in EXECUTION_SECTIONS.items():
                with self.subTest(workflow=workflow, protocol=protocol):
                    handoff = section(definitions[workflow], *bounds)
                    self.assertIn(f"`{protocol}`", handoff)
                    self.assertIn("discovery context", handoff)
                    self.assertIn("actual changed modules after implementation", handoff)
                    self.assertIn("Reuse unchanged valid lint evidence", handoff)
                    self.assertIn("assigned worker" if workflow == "flow" else "@test-runner", handoff)
                    if workflow in ("simple", "general"):
                        self.assertIn("give the test runner the changed paths and prior evidence", handoff)
                    elif workflow == "flow":
                        self.assertNotIn("@test-runner", handoff)

    def test_review_and_repair_stay_within_existing_routes(self) -> None:
        for protocol, definitions in self.definitions:
            with self.subTest(protocol=protocol):
                simple = section(definitions["simple"], *EXECUTION_SECTIONS["simple"])
                self.assertIn(
                    "any permitted repair, before review or re-review, including Adaptive's wrapper",
                    simple,
                )
                general = section(definitions["general"], *EXECUTION_SECTIONS["general"])
                self.assertIn("any permitted in-place correction, before review", general)
                self.assertIn("Do NOT create retries", general)
                flow = section(
                    definitions["flow"], "# Stage 4.5 — Optional Review Gate", "Optional terminal helper behavior:"
                )
                self.assertIn("Before review, including on resume, use current Stage 3 lint evidence", flow)
                self.assertIn("lint-auto verification rule before re-running `@reviewer` once", flow)
                pipeline = section(definitions["pipeline"], "# RETRY POLICY", "# DELTA TASK SCOPE")
                self.assertIn("including a narrow artifact/evidence repair", pipeline)
                self.assertIn("lint-auto verification and evidence reuse before re-review, honoring `skip_tests`", pipeline)

    def test_bootstrap_stays_with_implementation_and_out_of_ci_generation(self) -> None:
        for protocol, definitions in self.definitions:
            for workflow, bounds in EXECUTION_SECTIONS.items():
                with self.subTest(workflow=workflow, protocol=protocol):
                    handoff = section(definitions[workflow], *bounds)
                    self.assertIn("Lint Bootstrap only to the implementation owner", handoff)
                    self.assertIn("original setup authority and separate install permission", handoff)
            for workflow in ("flow", "pipeline"):
                self.assertIn("Forward the Lint Bootstrap decision and original authority", definitions[workflow])
            self.assertIn("CI generation permission alone never authorizes Lint Bootstrap", definitions["ci"])

    def test_pipeline_preserves_no_test_and_test_only(self) -> None:
        for protocol, definitions in self.definitions:
            with self.subTest(protocol=protocol):
                pipeline = definitions["pipeline"]
                handoff = section(pipeline, *EXECUTION_SECTIONS["pipeline"])
                flags = section(pipeline, "# TEST FLAG RULES", "# BLOCKER RECOVERY POLICY")
                self.assertIn(f"when `skip_tests = false`, pass `{protocol}`", handoff)
                self.assertIn(f"Pass `{protocol}`, its discovery context, and the actual changed modules", handoff)
                self.assertIn("Before Stage 6 on resume, use the existing `@test-runner` handoff", handoff)
                self.assertIn("Skip automatic lint execution through task workers as well", flags)
                self.assertIn("skip executor dispatch and run only @test-runner", handoff)
                self.assertIn("Limit lint auto to actual changed modules within the existing validation scope", handoff)
                self.assertIn("skip retry/compression stages", flags)

    def test_planning_uses_discovery_without_expanding_authority(self) -> None:
        for protocol, definitions in self.definitions:
            for workflow in PLANNING_WORKFLOWS:
                with self.subTest(workflow=workflow, protocol=protocol):
                    init = initialization(workflow, definitions[workflow])
                    self.assertIn(
                        "Discovery does not authorize running checks or changing validation infrastructure",
                        init,
                    )
            with self.subTest(protocol=protocol):
                self.assertIn("keep any discovery controller-only in blind mode", definitions["ux"])
                self.assertIn(
                    "Pass the discovered existing checks to the worker to use in the CI plan",
                    definitions["ci"],
                )
                generate = section(definitions["ci"], "5) **generate**", "If `generate_mode = false`")
                self.assertIn(f"Pass `{protocol}` and the discovery context", generate)
                self.assertIn("even when tasks 1–4 are skipped", generate)
                self.assertIn("verify the configuration actually changed before delivery", generate)
                self.assertIn("report lint results or skip reasons", generate)
                transition = section(
                    definitions["modernize"], "In-place transition rules:", "If `target_project_dir` is missing:"
                )
                self.assertIn(
                    "testing (including lint auto), review, retries, and synthesis remain governed by the adopted Pipeline definition",
                    transition,
                )


if __name__ == "__main__":
    unittest.main()
