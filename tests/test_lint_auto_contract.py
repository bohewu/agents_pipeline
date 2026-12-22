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
        cls.definitions = ((PROTOCOL, source), ((REPO_ROOT / PROTOCOL).as_posix(), exported))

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
