import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

RATCHET = Path(__file__).resolve().parents[1] / "tools/lint-ratchet.py"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def ruff(path="src/app.py", row=1, rule="F821", message="Undefined name `x`"):
    return {"filename": path, "code": rule, "message": message,
            "location": {"row": row, "column": 1}, "end_location": {"row": row, "column": 2},
            "cell": None}


def eslint_message(line=1, rule="no-unused-vars", message="Unused variable", severity=2):
    return {"ruleId": rule, "message": message, "severity": severity, "line": line, "column": 1,
            "endLine": line, "endColumn": 2, "messageId": "unusedVar"}


def eslint_file(path, messages):
    return {"filePath": path, "messages": messages, "errorCount": sum(m["severity"] == 2 for m in messages),
            "warningCount": sum(m["severity"] == 1 for m in messages), "fatalErrorCount": 0,
            "fixableErrorCount": 0, "fixableWarningCount": 0, "source": "do not preserve raw source"}


def dotnet_report(*rows, level="warning"):
    results = [
        {"ruleId": "CA1822", "level": level, "message": {"text": "Make static"},
         "locations": [{"physicalLocation": {"artifactLocation": {"uri": "src/app.cs"},
                         "region": {"startLine": row, "startColumn": 6, "endColumn": 7}}}]}
        for row in rows
    ]
    return {"version": "2.1.0", "runs": [{"tool": {"driver": {"name": "Microsoft (R) Visual C# 編譯器"}},
                                        "results": results}]}


def clippy_report(*rows, finished=True):
    identity = {"package_id": "path+file:///repo/src#example@0.1.0", "manifest_path": "src/Cargo.toml",
                "target": {"name": "example", "kind": ["lib"], "src_path": "src/lib.rs"}}
    records = [
        {"reason": "compiler-message", **identity,
         "message": {"level": "warning", "message": "Unnecessary operation", "code": {"code": "clippy::identity_op"},
                     "spans": [{"file_name": "src/lib.rs", "is_primary": True, "line_start": row,
                                "line_end": row, "column_start": 5, "column_end": 6}]}}
        for row in rows
    ]
    records.append({"reason": "compiler-artifact", **identity, "features": [], "fresh": False})
    if finished:
        records.append({"reason": "build-finished", "success": True})
    return b"".join(json.dumps(record).encode() + b"\n" for record in records)


class LintRatchetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.artifacts = Path(tmp.name)
        self.root = self.artifacts / "repo"
        self.root.mkdir()
        self.write("src/app.py", "x()\n")
        self.write("src/clean.py", "pass\n")

    def write(self, name, content):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def cli(self, *args, exit_code):
        process = subprocess.run([sys.executable, str(RATCHET), *map(str, args)], capture_output=True,
                                 text=True, timeout=10)
        self.assertEqual(process.returncode, exit_code, process.stdout + process.stderr)
        return json.loads(process.stdout)

    def capture(self, name, report, *, tool="ruff", files=("src/app.py", "src/clean.py"),
                absent=(), exit_status=1, exit_code=0, overrides=None, coverage_overrides=None):
        report_path = self.artifacts / (name + ".report.json")
        report_bytes = json.dumps(report).encode() if not isinstance(report, bytes) else report
        report_path.write_bytes(report_bytes)
        facts = {"repository": "test repository", "tool": tool, "version": "reviewed version",
                 "command": [tool, "structured", "src"], "working_directory": ".", "scope": "src",
                 "exit_status": exit_status, "configuration_sha256": sha(b"config"),
                 "dependencies_sha256": sha(b"deps"), "environment_sha256": sha(b"environment"),
                 "report_sha256": sha(report_bytes), "coverage": {"complete": True, "proof": "reviewed lint inventory",
                                  "files": {path: sha((self.root / path).read_bytes()) for path in files},
                                  "absent": list(absent)}}
        facts["coverage"].update(coverage_overrides or {})
        facts.update(overrides or {})
        facts_path = self.artifacts / (name + ".facts.json")
        facts_path.write_text(json.dumps(facts), encoding="utf-8")
        output = self.artifacts / (name + ".snapshot.json")
        result = self.cli("capture", "--root", self.root, "--facts", facts_path, "--report", report_path,
                          "--output", output, exit_code=exit_code)
        if exit_code:
            self.assertEqual(result["status"], "unavailable")
            self.assertTrue(result["evidence_limitations"])
            return result
        self.assertEqual(result["status"], "captured")
        self.assertEqual(result["sha256"], sha(output.read_bytes()))
        return output, result["sha256"]

    def compare(self, baseline, current, *, exit_code, counts=None):
        result = self.cli("compare", "--baseline", baseline[0], "--baseline-sha256", baseline[1],
                          "--current", current[0], "--current-sha256", current[1], exit_code=exit_code)
        self.assertEqual(result["comparison"], {0: "pass", 1: "fail", 2: "unavailable"}[exit_code])
        self.assertEqual(result["comparable"], exit_code != 2)
        if counts is not None:
            self.assertEqual(result["counts"], dict(zip(("existing", "introduced", "resolved", "unknown"), counts)))
        return result

    def summary(self, *args, policy="ratchet", state="fresh", tool="ruff", comparison=None, exit_code=0):
        if isinstance(comparison, dict):
            path = self.artifacts / "comparison.json"
            path.write_text(json.dumps(comparison), encoding="utf-8")
            comparison = path
        if comparison is not None:
            args = ("--comparison", comparison, *args)
        return self.cli("summary", "--module", "src", "--tool", tool, "--policy", policy,
                        "--state", state, *args, exit_code=exit_code)

    def inputs(self, tool="ruff", files=("src/app.py", "src/clean.py")):
        self.write("rules", "reviewed settings")
        self.write("deps.lock", "resolved versions")
        return {"repository": "test repository", "tool": tool, "version": "1.2.3",
                "command": [tool, "structured", "src"], "working_directory": ".", "scope": "src",
                "identity_inputs": {"configuration": {"files": ["rules"], "values": {"mode": "reviewed settings"}},
                                    "dependencies": {"files": ["deps.lock"], "values": {}},
                                    "environment": {"files": [], "values": {"target": "reviewed platform"}}},
                "coverage": {"complete": True, "proof": "reviewed selection", "files": list(files)}}

    def manifest(self, inputs):
        path = self.artifacts / "reviewed.json"
        path.write_text(json.dumps(inputs), encoding="utf-8")
        return path

    def prepare(self, name, inputs, exit_code=0):
        output = self.artifacts / (name + ".prepared.json")
        result = self.cli("prepare", "--root", self.root, "--inputs", self.manifest(inputs),
                          "--output", output, exit_code=exit_code)
        if exit_code:
            self.assertEqual(result["status"], "unavailable")
            return
        self.assertEqual(result, {"status": "prepared", "prepared": str(output), "sha256": sha(output.read_bytes())})
        return output, result["sha256"]

    def capture_prepared(self, name, inputs, report, *, prepared=None, exit_status=0, exit_code=0):
        path, reference = prepared or self.prepare(name, inputs)
        raw = self.artifacts / (name + ".report")
        raw.write_bytes(report if isinstance(report, bytes) else json.dumps(report).encode())
        output = self.artifacts / (name + ".snapshot.json")
        result = self.cli("capture", "--root", self.root, "--prepared", path, "--prepared-sha256", reference,
                          "--inputs", self.manifest(inputs), "--exit-status", exit_status,
                          "--report", raw, "--output", output, exit_code=exit_code)
        self.assertEqual(result["ordinary_lint"], {"status": "fail" if exit_status else "pass", "exit_status": exit_status})
        if exit_code:
            self.assertEqual(result["status"], "unavailable")
            self.assertFalse(output.exists())
            return
        self.assertEqual(result["sha256"], sha(output.read_bytes()))
        return output, result["sha256"]

    def reuse(self, snapshot, inputs, exit_code=0, root=None):
        result = self.cli("reuse", "--root", root or self.root, "--inputs", self.manifest(inputs),
                          "--snapshot", snapshot[0], "--snapshot-sha256", snapshot[1], exit_code=exit_code)
        if exit_code:
            self.assertEqual(result["status"], "unavailable")
            self.assertTrue(result["evidence_limitations"])
        else:
            self.assertEqual(result["status"], "reusable")
            self.assertEqual((result["snapshot"], result["sha256"]), (str(snapshot[0]), snapshot[1]))
            self.assertTrue(result["equivalence"])
        return result

    def test_prepared_facts_seal_real_inputs_and_reuse_ordinary_failure(self):
        inputs = self.inputs()
        prepared = self.prepare("current", inputs)
        self.prepare("current", inputs, exit_code=2)
        before = json.loads(prepared[0].read_bytes())
        self.assertNotIn("exit_status", before)
        self.assertNotIn("report_sha256", before)
        self.assertEqual(before["coverage"]["files"], {name: sha((self.root / name).read_bytes())
                                                     for name in inputs["coverage"]["files"]})
        config = {"files": {"rules": sha(b"reviewed settings")}, "values": {"mode": "reviewed settings"}}
        self.assertEqual(before["configuration_sha256"], sha(json.dumps(config, separators=(",", ":")).encode()))
        inputs["coverage"].update(proof="independent recheck", files=["src/clean.py", "src/app.py"])
        raw = json.dumps([ruff()], indent=2).encode() + b"\n"
        current = self.capture_prepared("current", inputs, raw, prepared=prepared, exit_status=1)
        saved = json.loads(current[0].read_bytes())
        self.assertEqual(saved["snapshot_version"], 1)
        self.assertEqual(saved["facts"]["report_sha256"], sha(raw))
        self.assertEqual(saved["facts"]["coverage"]["proof"], "independent recheck")
        for evidence in (before, saved):
            self.assertNotIn("reviewed settings", str(evidence))
            self.assertNotIn("reviewed platform", str(evidence))
        inputs["coverage"]["proof"] = "verified for reuse"
        result = self.reuse(current, inputs)
        self.assertEqual(result["ordinary_lint"], {"status": "fail", "exit_status": 1})
        self.assertEqual(sha(current[0].read_bytes()), current[1])
        self.capture_prepared("inconsistent", inputs, raw, prepared=prepared, exit_code=2)
        self.capture_prepared("failed", inputs, raw, prepared=prepared, exit_status=2, exit_code=2)
        prepared[0].write_bytes(prepared[0].read_bytes() + b"\n")
        self.capture_prepared("changed", inputs, raw, prepared=prepared, exit_status=1, exit_code=2)
        current[0].write_bytes(current[0].read_bytes() + b"\n")
        self.reuse(current, inputs, exit_code=2)
        current[0].unlink()
        self.reuse(current, inputs, exit_code=2)

    def test_capture_and_reuse_recheck_checkout_and_reviewed_identity(self):
        inputs = self.inputs()
        inputs["coverage"]["planned"] = ["src/new.py"]
        prepared = self.prepare("reviewed", inputs)
        current = self.capture_prepared("reviewed", inputs, [], prepared=prepared)
        other = shutil.copytree(self.root, self.artifacts / "other")
        self.reuse(current, inputs, root=other, exit_code=2)
        for path in ("src/clean.py", "rules", "deps.lock"):
            with self.subTest(path=path):
                original = (self.root / path).read_bytes()
                self.write(path, "changed")
                self.capture_prepared("stale", inputs, [], prepared=prepared, exit_code=2)
                self.reuse(current, inputs, exit_code=2)
                (self.root / path).write_bytes(original)
        for key, value in (("repository", "other"), ("version", "1.2.4"), ("tool", "eslint"),
                           ("command", ["ruff", "check", "."]), ("working_directory", "src"), ("scope", ".")):
            with self.subTest(key=key):
                self.reuse(current, {**inputs, key: value}, exit_code=2)
        self.write("src/new.py", "pass\n")
        self.reuse(current, inputs, exit_code=2)  # Present planned source omitted from selection.
        inputs["coverage"]["files"].append("src/new.py")
        self.capture_prepared("added", inputs, [], prepared=prepared, exit_code=2)
        self.reuse(current, inputs, exit_code=2)
        (self.root / "src/new.py").unlink()
        inputs["coverage"]["files"].pop()
        inputs["identity_inputs"]["environment"]["values"]["target"] = "another platform"
        self.capture_prepared("environment", inputs, [], prepared=prepared, exit_code=2)
        self.reuse(current, inputs, exit_code=2)

    def test_planned_additions_and_deletions_keep_original_baseline(self):
        inputs = self.inputs()
        coverage = inputs["coverage"]
        coverage["planned"] = ["src/new.py", "src/app.py"]
        baseline = self.capture_prepared("baseline", inputs, [ruff()], exit_status=1)
        self.assertEqual(json.loads(baseline[0].read_bytes())["facts"]["coverage"]["absent"], ["src/new.py"])
        self.write("src/new.py", "x()\n")
        coverage["files"].append("src/new.py")
        added = self.capture_prepared("added", inputs, [ruff(), ruff(path="src/new.py")], exit_status=1)
        self.compare(baseline, added, exit_code=1, counts=(1, 1, 0, 0))
        (self.root / "src/new.py").unlink()
        (self.root / "src/app.py").unlink()
        coverage["files"] = ["src/clean.py"]
        removed = self.capture_prepared("removed", inputs, [])
        self.compare(baseline, removed, exit_code=0, counts=(0, 0, 1, 0))
        self.write("src/unplanned.py", "pass\n")
        coverage["files"].append("src/unplanned.py")
        unforeseen = self.capture_prepared("unforeseen", inputs, [])
        self.compare(baseline, unforeseen, exit_code=2, counts=(0, 0, 0, 1))
        self.assertEqual(sha(baseline[0].read_bytes()), baseline[1])

    def test_prepare_requires_verifiable_selection_and_identities(self):
        inputs = self.inputs()
        for change in ({"complete": False}, {"proof": ""}, {"files": ["src/clean.py"] * 2},
                       {"files": ["src/missing.py"]}, {"files": ["rules"]}, {"files": ["src/./app.py"]},
                       {"planned": ["src/new.py"] * 2}, {"planned": ["src/../other"]},
                       {"files": ["src/app.py"], "planned": ["src/clean.py"]}):
            with self.subTest(change=change):
                self.prepare("invalid", dict(inputs, coverage={**inputs["coverage"], **change}), exit_code=2)
        self.prepare("invalid", dict(inputs, identity_inputs={}), exit_code=2)
        self.prepare("invalid", dict(inputs, working_directory="missing"), exit_code=2)
        try:
            (self.root / "link").symlink_to(self.root / "rules")
        except OSError as error:
            self.skipTest(str(error))
        inputs["identity_inputs"]["configuration"]["files"] = ["link"]
        self.prepare("invalid", inputs, exit_code=2)

    def compiler_unit(self, tool):
        if tool == "dotnet":
            return {"project": "src/Example.csproj", "target_framework": "net10.0",
                    "configuration": "Debug", "platform": "AnyCPU"}
        return {"manifest": "src/Cargo.toml", "package": "example", "target_name": "example",
                "target_kind": ["lib"], "features": [], "target_triple": "x86_64-unknown-linux-gnu",
                "profile": "dev"}

    def prepare_compiler(self, tool):
        if tool == "dotnet":
            files = ("src/app.cs", "src/clean.cs")
            self.write("src/Example.csproj", "<Project />")
        else:
            files = ("src/lib.rs", "src/clean.rs")
            self.write("src/Cargo.toml", "[package]\nname = \"example\"\n")
        self.write(files[0], "// 😀x\n")
        self.write(files[1], "// clean\n")
        return files

    def compiler_capture(self, name, tool, report, files, **kwargs):
        overrides = {"compilation": {"complete": True, "proof": "reviewed successful unit and coverage",
                                     "unit": self.compiler_unit(tool)}}
        overrides.update(kwargs.pop("overrides", {}))
        exit_status = kwargs.pop("exit_status", 0)
        return self.capture(name, report, tool=tool, files=files, exit_status=exit_status,
                            overrides=overrides, **kwargs)

    def test_prepared_compiler_needs_actual_completion_and_same_unit(self):
        for tool, report in (("dotnet", dotnet_report), ("clippy", clippy_report)):
            with self.subTest(tool=tool):
                inputs = self.inputs(tool, self.prepare_compiler(tool))
                inputs["compilation"] = {"unit": self.compiler_unit(tool)}
                prepared = self.prepare(tool, inputs)
                self.capture_prepared(tool, inputs, report(), prepared=prepared, exit_code=2)
                completed = dict(inputs, compilation={**inputs["compilation"], "complete": True,
                                                      "proof": "observed complete build"})
                current = self.capture_prepared(tool, completed, report(), prepared=prepared)
                self.assertEqual(json.loads(current[0].read_bytes())["facts"]["compilation"], completed["compilation"])
                self.reuse(current, inputs)
                inputs["compilation"]["unit"]["configuration" if tool == "dotnet" else "profile"] = "Release"
                self.reuse(current, inputs, exit_code=2)

    def test_reuse_checks_host_and_effective_warning_limit(self):
        self.write("src/test.ps1", "'hello'\n")
        inputs = self.inputs("psscriptanalyzer", ["src/test.ps1"])
        self.prepare("missing-host", inputs, exit_code=2)
        inputs["powershell_host"] = {"edition": "Core", "version": "7.5.1"}
        path = self.root / "src/test.ps1"
        report = {"version": inputs["version"], "powershell_host": inputs["powershell_host"], "complete": True,
                  "files": [{"path": str(path), "sha256": sha(path.read_bytes()), "diagnostics": []}]}
        current = self.capture_prepared("powershell", inputs, report)
        inputs["powershell_host"]["version"] = "7.5.2"
        self.reuse(current, inputs, exit_code=2)
        self.write("src/app.js", "unused();\n")
        inputs = self.inputs("eslint", ["src/app.js"])
        inputs["max_warnings"] = 0
        report = [eslint_file("src/app.js", [eslint_message(severity=1)])]
        current = self.capture_prepared("eslint", inputs, report, exit_status=1)
        self.reuse(current, dict(inputs, max_warnings=1), exit_code=2)

    def test_compiler_clean_shifted_repeated_and_resolved_occurrences(self):
        for tool, report in (("dotnet", dotnet_report), ("clippy", clippy_report)):
            with self.subTest(tool=tool):
                files = self.prepare_compiler(tool)
                clean = self.compiler_capture(tool + "-clean", tool, report(), files)
                baseline = self.compiler_capture(tool + "-baseline", tool, report(1, 1), files)
                baseline_bytes = baseline[0].read_bytes()
                snapshot = json.loads(baseline_bytes)
                self.assertEqual(snapshot["facts"]["compilation"]["unit"], self.compiler_unit(tool))
                self.assertEqual(set(snapshot["sources"]), set(files))
                self.assertEqual(snapshot["sources"][files[0]]["lines"][0][1], 6 if tool == "dotnet" else 5)
                self.compare(clean, baseline, exit_code=1, counts=(0, 2, 0, 0))
                self.write(files[0], "// inserted\n// 😀x\n")
                compilation = {"complete": True, "proof": "reviewed later successful run",
                               "unit": self.compiler_unit(tool)}
                shifted = self.compiler_capture(tool + "-shifted", tool, report(2, 2), files,
                                                overrides={"compilation": compilation})
                self.compare(baseline, shifted, exit_code=0, counts=(2, 0, 0, 0))
                introduced = self.compiler_capture(tool + "-introduced", tool, report(2, 2, 2), files)
                result = self.compare(baseline, introduced, exit_code=1, counts=(2, 1, 0, 0))
                self.assertEqual(result["ordinary_lint"]["current"], {"status": "pass", "exit_status": 0})
                resolved = self.compiler_capture(tool + "-resolved", tool, report(2), files)
                self.compare(baseline, resolved, exit_code=0, counts=(1, 0, 1, 0))
                self.assertEqual(baseline[0].read_bytes(), baseline_bytes)
                missing_clean = self.compiler_capture(tool + "-missing-clean", tool, report(2), files[:1])
                self.compare(baseline, missing_clean, exit_code=2, counts=(0, 0, 0, 3))

    def test_compiler_unit_mismatch_and_invalid_completion_or_coverage(self):
        for tool, report, changed in (("dotnet", dotnet_report, {"configuration": "Release"}),
                                      ("clippy", clippy_report, {"target_triple": "aarch64-unknown-linux-gnu"})):
            with self.subTest(tool=tool):
                files = self.prepare_compiler(tool)
                baseline = self.compiler_capture(tool + "-unit", tool, report(1), files)
                compilation = {"complete": True, "proof": "reviewed complete alternate unit",
                               "unit": {**self.compiler_unit(tool), **changed}}
                different = self.compiler_capture(tool + "-different", tool, report(1), files,
                                                  overrides={"compilation": compilation})
                result = self.compare(baseline, different, exit_code=2, counts=(0, 0, 0, 2))
                self.assertIn("compilation.unit", result["evidence_limitations"][0])
                for index, facts in enumerate((None, {**compilation, "complete": False},
                                                {**compilation, "proof": ""},
                                                {**compilation, "unit": {}},
                                                {**compilation, "unit": {**compilation["unit"], "extra": True}})):
                    self.compiler_capture(f"{tool}-invalid-unit-{index}", tool, report(1), files,
                                          overrides={"compilation": facts}, exit_code=2)
                self.compiler_capture(tool + "-incomplete-coverage", tool, report(1), files,
                                      coverage_overrides={"complete": False}, exit_code=2)
                self.compiler_capture(tool + "-stale-source", tool, report(1), files,
                                      coverage_overrides={"files": {files[0]: sha(b"stale")}}, exit_code=2)
                self.compiler_capture(tool + "-malformed", tool, b"{", files, exit_code=2)
                result = self.compiler_capture(tool + "-failed", tool, report(), files,
                                               exit_status=1, exit_code=2)
                self.assertEqual(result["ordinary_lint"], {"status": "fail", "exit_status": 1})
                unit_path = "project" if tool == "dotnet" else "manifest"
                for index, path in enumerate(("../external.csproj", "outside/Example.csproj", "src/missing.csproj")
                                             if tool == "dotnet" else
                                             ("../Cargo.toml", "outside/Cargo.toml", "src/missing/Cargo.toml")):
                    invalid = {**compilation, "unit": {**self.compiler_unit(tool), unit_path: path}}
                    self.compiler_capture(f"{tool}-invalid-path-{index}", tool, report(1), files,
                                          overrides={"compilation": invalid}, exit_code=2)

    def test_dotnet_notes_and_compiler_failure(self):
        tool = "dotnet"
        files = self.prepare_compiler(tool)
        note = self.compiler_capture("note", tool, dotnet_report(1, level="note"), files)
        self.assertEqual(json.loads(note[0].read_bytes())["diagnostics"][0]["severity"], 0)
        self.compare(note, note, exit_code=0, counts=(1, 0, 0, 0))
        warning = self.compiler_capture("warning", tool, dotnet_report(1), files)
        self.compare(note, warning, exit_code=1, counts=(0, 1, 1, 0))
        incomplete = dotnet_report()
        incomplete["runs"][0]["invocations"] = [{"executionSuccessful": False}]
        self.compiler_capture("incomplete-build", tool, incomplete, files, exit_code=2)

    def test_clippy_incomplete_stream_and_noncanonical_features(self):
        tool = "clippy"
        files = self.prepare_compiler(tool)
        self.compiler_capture("missing-completion", tool, clippy_report(1, finished=False), files, exit_code=2)
        for index, features in enumerate((["z", "a"], ["a", "a"], "a")):
            compilation = {"complete": True, "proof": "reviewed successful unit",
                           "unit": {**self.compiler_unit(tool), "features": features}}
            self.compiler_capture(f"bad-features-{index}", tool, clippy_report(), files,
                                  overrides={"compilation": compilation}, exit_code=2)

    def test_compiler_snapshot_revalidates_unit_and_supported_severity(self):
        for tool, report in (("dotnet", dotnet_report), ("clippy", clippy_report)):
            with self.subTest(tool=tool):
                files = self.prepare_compiler(tool)
                baseline = self.compiler_capture(tool + "-valid-snapshot", tool, report(1), files)
                for name in ("missing-unit", "bad-severity"):
                    snapshot = json.loads(baseline[0].read_bytes())
                    if name == "missing-unit":
                        del snapshot["facts"]["compilation"]
                    else:
                        snapshot["diagnostics"][0]["severity"] = 2
                    data = json.dumps(snapshot).encode()
                    path = self.artifacts / f"{tool}-{name}.snapshot.json"
                    path.write_bytes(data)
                    self.compare(baseline, (path, sha(data)), exit_code=2, counts=(0, 0, 0, 1))

    def test_ruff_unchanged_shifted_repeated_and_fresh_baseline(self):
        baseline = self.capture("before", [ruff(), ruff()])
        before_bytes = baseline[0].read_bytes()
        snapshot = json.loads(before_bytes)
        self.assertEqual(set(snapshot["sources"]), {"src/app.py", "src/clean.py"})
        self.assertNotIn("Undefined name", before_bytes.decode())
        self.assertNotIn("x()", before_bytes.decode())
        same = self.capture("same", [ruff(), ruff()])
        self.compare(baseline, same, exit_code=0, counts=(2, 0, 0, 0))
        self.write("src/app.py", "# inserted\nx()\n")
        shifted = self.capture("shifted", [ruff(row=2), ruff(row=2), ruff(row=2)])
        result = self.compare(baseline, shifted, exit_code=1, counts=(2, 1, 0, 0))
        self.assertEqual(result["ordinary_lint"]["current"], {"status": "fail", "exit_status": 1})
        self.assertEqual(baseline[0].read_bytes(), before_bytes)
        improved = self.capture("improved", [ruff(row=2)])
        self.compare(baseline, improved, exit_code=0, counts=(1, 0, 1, 0))
        self.compare(improved, shifted, exit_code=1, counts=(1, 2, 0, 0))

    def test_summary_prioritizes_new_findings_and_preserves_full_evidence(self):
        self.write("src/app.py", "x()\ny()\nz()\n")
        historical = [ruff()] * 12
        baseline = self.capture("before", historical + [ruff(row=2, rule="F401")])
        current = self.capture("after", historical + [ruff(row=3)])
        result = self.compare(baseline, current, exit_code=1, counts=(12, 1, 1, 0))
        comparison = self.artifacts / "comparison.json"
        comparison.write_text(json.dumps(result), encoding="utf-8")
        # Summary only needs comparison JSON, even if the reviewed source tree is gone.
        shutil.rmtree(self.root)
        before = {path: sha(path.read_bytes()) for path in self.artifacts.iterdir() if path.is_file()}
        summary = self.summary(comparison=comparison)
        self.assertEqual(summary, {"module": "src", "tool": "ruff", "policy": "ratchet", "state": "fresh",
                                  "ordinary_lint": {"exit_status": 1, "status": "fail"},
                                  "comparison": "fail", "comparable": True, "counts": result["counts"],
                                  "findings_count": 13, "observed_counts": None,
                                  "priority_findings": [{"classification": "introduced", "side": "current",
                                                         "path": "src/app.py", "rule": "F821",
                                                         "start": [3, 1], "severity": 2}],
                                  "omitted_findings": {"introduced": 0, "unknown": 0}, "evidence_limitations": []})
        self.assertEqual({path: sha(path.read_bytes()) for path in self.artifacts.iterdir() if path.is_file()}, before)

    def test_summary_incomparable_findings_are_partial_and_bounded(self):
        self.write("src/app.py", "a\nx()\nb\na\nx()\nb\n")
        unchanged = ruff(path="src/clean.py")
        baseline = self.capture("before", [ruff(row=2)] * 3 + [unchanged, ruff(path="src/clean.py", rule="F401")])
        self.write("src/app.py", "# added\na\nx()\nb\na\nx()\nb\n")
        current = self.capture("after", [ruff(row=3)] * 12 + [ruff(rule="F401")] * 12 + [unchanged])
        result = self.compare(baseline, current, exit_code=2, counts=(1, 12, 1, 15))
        summary = self.summary(comparison=result, state="unavailable")
        self.assertEqual(summary["comparison"], "unavailable")
        self.assertFalse(summary["comparable"])
        self.assertIsNone(summary["counts"])
        self.assertIsNone(summary["findings_count"])
        self.assertEqual(summary["observed_counts"], result["counts"])
        self.assertEqual(summary["ordinary_lint"], result["ordinary_lint"]["current"])
        self.assertEqual(summary["omitted_findings"], {"introduced": 2, "unknown": 5})
        self.assertEqual(summary["evidence_limitations"], result["evidence_limitations"] + ["Ratchet comparison is unverified"])
        self.assertEqual(len(summary["priority_findings"]), 20)
        self.assertEqual([point["classification"] for point in summary["priority_findings"]],
                         ["introduced"] * 10 + ["unknown"] * 10)
        self.assertEqual([point["side"] for point in summary["priority_findings"]], ["current"] * 10 + ["baseline"] * 3 + ["current"] * 7)
        self.assertTrue(all(set(point) == {"classification", "side", "path", "rule", "start", "severity"}
                            for point in summary["priority_findings"]))
        self.assertEqual(self.summary("--findings-count", 25, comparison=result)["findings_count"], 25)
        self.summary("--findings-count", 24, comparison=result, exit_code=2)

    def test_summary_preserves_verified_reuse_and_comparable_clean_counts(self):
        inputs = self.inputs()
        baseline = self.capture_prepared("before", inputs, [ruff()], exit_status=1)
        current = self.capture_prepared("after", inputs, [ruff()], exit_status=1)
        reuse = self.reuse(current, inputs)
        result = self.compare(baseline, current, exit_code=0, counts=(1, 0, 0, 0))
        summary = self.summary(comparison=result, state="reused")
        self.assertEqual(summary["state"], "reused")
        self.assertEqual(summary["ordinary_lint"], reuse["ordinary_lint"])
        self.assertEqual(summary["comparison"], "pass")
        self.assertTrue(summary["comparable"])
        self.assertEqual(summary["counts"], result["counts"])
        self.assertEqual(summary["findings_count"], 1)
        self.assertEqual(summary["priority_findings"], [])
        clean = self.capture_prepared("clean", inputs, [], exit_status=0)
        result = self.compare(current, clean, exit_code=0, counts=(0, 0, 1, 0))
        summary = self.summary(comparison=result)
        self.assertEqual(summary["findings_count"], 0)
        self.assertEqual(summary["counts"], result["counts"])
        self.assertEqual(summary["ordinary_lint"], {"status": "pass", "exit_status": 0})

    def test_summary_ordinary_unavailable_stale_and_skipped_evidence(self):
        for policy, status in (("strict", 0), ("observe", 1), ("ratchet", 1)):
            with self.subTest(policy=policy):
                summary = self.summary("--exit-status", status, "--findings-count", status, policy=policy, tool="golangci-lint")
                self.assertEqual(summary["ordinary_lint"], {"status": "pass" if status == 0 else "fail", "exit_status": status})
                self.assertEqual(summary["findings_count"], status)
                self.assertEqual(summary["comparison"], "unavailable" if policy == "ratchet" else "not_requested")
                self.assertIsNone(summary["counts"])
                self.assertIsNone(summary["observed_counts"])
        for state, reason in (("stale", "inputs changed"), ("skipped", "optional check"), ("unavailable", "missing tool")):
            with self.subTest(state=state):
                summary = self.summary("--reason", reason, state=state)
                self.assertEqual(summary["state"], state)
                self.assertEqual(summary["ordinary_lint"], {"status": "unavailable", "exit_status": None})
                self.assertEqual(summary["comparison"], "unavailable")
                self.assertIsNone(summary["counts"])
                self.assertIsNone(summary["findings_count"])
                self.assertIn(reason, summary["evidence_limitations"])
                self.assertIn("Ratchet unverified: no comparison evidence supplied", summary["evidence_limitations"])
                self.summary(state=state, exit_code=2)
        for state in ("fresh", "reused"):
            self.summary(state=state, exit_code=2)
        summary = self.summary("--reason", "incomplete structured lint report", "--exit-status", 2, state="unavailable")
        self.assertEqual(summary["ordinary_lint"], {"status": "fail", "exit_status": 2})
        self.assertIsNone(summary["findings_count"])
        missing = self.artifacts / "absent.snapshot.json", sha(b"absent")
        incomplete = self.compare(missing, missing, exit_code=2, counts=(0, 0, 0, 0))
        summary = self.summary(comparison=incomplete, state="unavailable")
        self.assertIsNone(summary["counts"])
        self.assertIsNone(summary["observed_counts"])
        self.assertIsNone(summary["findings_count"])
        self.assertEqual(summary["ordinary_lint"], incomplete["ordinary_lint"]["current"])
        summary = self.summary("--exit-status", 2, "--findings-count", 3, comparison=incomplete, state="unavailable")
        self.assertEqual(summary["ordinary_lint"], {"status": "fail", "exit_status": 2})
        self.assertEqual(summary["findings_count"], 3)
        self.summary(comparison=incomplete, state="fresh", exit_code=2)

    def test_summary_rejects_conflicting_and_malformed_evidence(self):
        baseline = self.capture("before", [], exit_status=0)
        current = self.capture("after", [ruff()])
        result = self.compare(baseline, current, exit_code=1, counts=(0, 1, 0, 0))
        for flag, value in (("--exit-status", 0), ("--exit-status", 1), ("--findings-count", 0), ("--findings-count", 1)):
            self.summary(flag, value, comparison=result, exit_code=2)
        self.summary("--reason", "unavailable", comparison=result, state="unavailable", exit_code=2)
        for state in ("stale", "skipped"):
            self.summary("--reason", "no current check", comparison=result, state=state, exit_code=2)
            for flag in ("--exit-status", "--findings-count"):
                self.summary("--reason", "no current check", flag, 0, state=state, exit_code=2)
        for flag in ("--exit-status", "--findings-count"):
            self.summary("--exit-status", 1, flag, -1, exit_code=2)
        finding = result["findings"][0]
        malformed = [dict(result, comparable=False), dict(result, comparison="pass"),
                     dict(result, counts=dict(result["counts"], introduced=0)),
                     dict(result, ordinary_lint=dict(result["ordinary_lint"], current={"status": "pass", "exit_status": 1})),
                     dict(result, findings=[dict(finding, current=None)]),
                     dict(result, findings=[dict(finding, current=dict(finding["current"], start=[0, 1]))]),
                     dict(result, evidence_limitations="missing")]
        for evidence in malformed:
            with self.subTest(evidence=evidence):
                self.summary(comparison=evidence, exit_code=2)
        malformed_json = self.artifacts / "malformed.json"
        malformed_json.write_text('{"counts": {}, "counts": {}}', encoding="utf-8")
        self.summary(comparison=malformed_json, exit_code=2)
        self.summary(comparison=self.artifacts / "missing.json", exit_code=2)

    def test_eslint_clean_files_windows_path_normalization_equal_total_swap(self):
        self.write("src/app.js", "unused();\nother();\n")
        self.write("src/clean.js", "export {};\n")
        files = ("src/app.js", "src/clean.js")
        base = [eslint_file(r"c:\REPO\SRC\APP.js", [eslint_message()]), eslint_file(r"C:\repo\src\clean.js", [])]
        before = self.capture("win", base, tool="eslint", files=files, overrides={"report_root": r"C:\repo"})
        linux = [eslint_file(str(self.root / "src/app.js"), [eslint_message()]), eslint_file("src/clean.js", [])]
        after = self.capture("linux", linux, tool="eslint", files=files)
        self.compare(before, after, exit_code=0, counts=(1, 0, 0, 0))
        linux[0] = eslint_file("src/app.js", [eslint_message(line=2, rule="no-undef", message="Undefined")])
        other = self.capture("other", linux, tool="eslint", files=files)
        self.compare(before, other, exit_code=1, counts=(0, 1, 1, 0))
        self.assertNotIn("do not preserve raw source", before[0].read_text())
        self.capture("missing-clean", linux[:1], tool="eslint", files=files, exit_code=2)

    def test_unique_context_and_ambiguous_duplicate_occurrences(self):
        self.write("src/app.py", "head\nx()\nnext\nother\nx()\nend\n")
        before = self.capture("context-before", [ruff(row=2)])
        self.write("src/app.py", "# added\nhead\nx()\nnext\nother\nx()\nend\n")
        after = self.capture("context-after", [ruff(row=3)])
        self.compare(before, after, exit_code=0, counts=(1, 0, 0, 0))
        self.write("src/app.py", "a\nx()\nb\na\nx()\nb\n")
        before = self.capture("duplicate-before", [ruff(row=2)])
        self.write("src/app.py", "# added\na\nx()\nb\na\nx()\nb\n")
        after = self.capture("duplicate-after", [ruff(row=3)])
        self.compare(before, after, exit_code=2, counts=(0, 0, 0, 2))

    def test_coverage_changes_and_immutable_reference(self):
        before = self.capture("before", [], exit_status=0, absent=("src/new.py",))
        self.write("src/new.py", "x()\n")
        current = self.capture("new", [ruff(path="src/new.py")], files=("src/app.py", "src/clean.py", "src/new.py"))
        self.compare(before, current, exit_code=1, counts=(0, 1, 0, 0))
        (self.root / "src/new.py").unlink()
        removed = self.capture("removed", [], exit_status=0, absent=("src/new.py",))
        self.compare(current, removed, exit_code=0, counts=(0, 0, 1, 0))
        missing = self.capture("missing", [], exit_status=0)
        self.compare(current, missing, exit_code=2, counts=(0, 0, 0, 1))
        self.capture("before", [], exit_status=0, exit_code=2)  # Exclusive creation.
        self.compare(before, removed, exit_code=0)
        before[0].write_bytes(before[0].read_bytes() + b"\n")
        self.compare(before, removed, exit_code=2)

    def test_incompatible_identity_and_unproven_rename(self):
        before = self.capture("before", [ruff()], absent=("src/new.py",))
        for name, value in (("version", "changed version"), ("configuration_sha256", sha(b"new config")),
                            ("environment_sha256", sha(b"new environment"))):
            current = self.capture(name, [ruff()], overrides={name: value})
            self.compare(before, current, exit_code=2, counts=(0, 0, 0, 2))
        (self.root / "src/app.py").rename(self.root / "src/new.py")
        renamed = self.capture("renamed", [ruff(path="src/new.py")], files=("src/clean.py", "src/new.py"),
                               absent=("src/app.py",))
        self.compare(before, renamed, exit_code=2, counts=(0, 0, 0, 2))

    def test_invalid_reports_and_incomplete_facts_cannot_capture(self):
        invalid = [b"[{", {}, [], [ruff(row=10)], [ruff(rule="invalid-syntax")],
                   [ruff(rule="E999")], [ruff(rule="E902", message="Permission denied (os error 13)")],
                   [ruff(path="../external.py")], [ruff(path="src/missing.py")]]
        for index, report in enumerate(invalid):
            with self.subTest(report=index):
                result = self.capture(f"bad-{index}", report, exit_code=2)
                self.assertEqual(result["ordinary_lint"], {"status": "fail", "exit_status": 1})
        self.capture("unsupported", [ruff()], overrides={"tool": "pylint"}, exit_code=2)
        self.capture("fatal-code", [ruff()], exit_status=2, exit_code=2)
        self.capture("bad-status", [ruff()], exit_status=0, exit_code=2)
        self.capture("bad-report-hash", [ruff()], overrides={"report_sha256": sha(b"other")}, exit_code=2)
        self.capture("bad-config", [ruff()], overrides={"configuration_sha256": None}, exit_code=2)
        self.capture("not-complete", [ruff()], coverage_overrides={"complete": False}, exit_code=2)
        self.capture("no-proof", [ruff()], coverage_overrides={"proof": ""}, exit_code=2)
        self.capture("changed-source", [ruff()], coverage_overrides={"files": {"src/app.py": sha(b"old")}}, exit_code=2)
        self.capture("absent-exists", [], files=("src/clean.py",), absent=("src/app.py",), exit_code=2)

    def test_eslint_exit_status_fatal_and_invalid_counts(self):
        files = ("src/app.py", "src/clean.py")
        warning = [eslint_file("src/app.py", [eslint_message(severity=1)]), eslint_file("src/clean.py", [])]
        before = self.capture("warning", warning, tool="eslint", files=files, exit_status=0)
        self.compare(before, before, exit_code=0, counts=(1, 0, 0, 0))
        self.capture("warning-limit", warning, tool="eslint", files=files, overrides={"max_warnings": 0})
        self.capture("inconsistent", warning, tool="eslint", files=files, exit_status=1, exit_code=2)
        warning[0]["warningCount"] = 0
        self.capture("bad-count", warning, tool="eslint", files=files, exit_status=0, exit_code=2)
        fatal = [eslint_file("src/app.py", [dict(eslint_message(), fatal=True, ruleId=None)]),
                 eslint_file("src/clean.py", [])]
        self.capture("fatal-parse", fatal, tool="eslint", files=files, exit_code=2)
        self.capture("duplicate-result", warning + warning, tool="eslint", files=files, exit_code=2)

    def test_vue_eslint_nonfatal_parse_error_cannot_be_accepted_as_debt(self):
        path = "src/Card.vue"
        self.write(path, "<template><div></template>")
        message = eslint_message(rule="vue/no-parsing-error", message="Parsing error", severity=1)
        report = [eslint_file(path, [dict(message, fatal=False)])]
        self.capture("vue-parse", report, tool="eslint", files=(path,), exit_status=0, exit_code=2)

    def test_eslint_react_next_jsx_and_tsx_use_the_same_inventory_and_occurrences(self):
        files = ("src/Card.jsx", "src/page.tsx", "src/Clean.tsx")
        for path in files:
            self.write(path, "export default () => <img />;\n")
        jsx = eslint_file(files[0], [eslint_message(rule="jsx-a11y/alt-text")])
        tsx = eslint_file(files[1], [eslint_message(rule="@next/next/no-img-element", severity=1)])
        clean = eslint_file(files[2], [])
        baseline = self.capture("jsx", [jsx, tsx, clean], tool="eslint", files=files)
        self.write(files[1], "// shifted\nexport default () => <img />;\n")
        tsx = eslint_file(files[1], [dict(tsx["messages"][0], line=2, endLine=2)])
        shifted = self.capture("tsx", [jsx, tsx, clean], tool="eslint", files=files)
        self.compare(baseline, shifted, exit_code=0, counts=(2, 0, 0, 0))
        self.capture("tsx-missing", [jsx, tsx], tool="eslint", files=files, exit_code=2)

    def test_shellcheck_and_actionlint_coordinates_exit_status_and_clean_inputs(self):
        for tool in ("shellcheck", "actionlint"):
            with self.subTest(tool=tool):
                if tool == "shellcheck":
                    files = ("src/app.sh", "src/clean.sh")
                    line = " \tprintf '😀 %s' $name"
                    self.write(files[1], "#!/bin/bash\ntrue\n")
                    finding = {"file": files[0], "line": 1, "column": 17, "endLine": 1, "endColumn": 22,
                               "level": "info", "code": 2086, "message": "Double quote to prevent globbing."}
                    report, clean = {"comments": [finding]}, {"comments": []}
                    invalid = {"comments": [dict(finding, endColumn=23)]}
                    expected_length = 21
                else:
                    files = ("src/app.yml", "src/clean.yml")
                    line = "      - run: echo '😀 ${{ github.invalid }}'"
                    self.write(files[1], "name: clean\n")
                    finding = {"filepath": files[0], "line": 1, "column": 29, "end_column": 52,
                               "kind": "expression", "message": "Unknown property", "snippet": line}
                    report, clean = [finding], []
                    invalid = [dict(finding, column=21)]  # Inside the emoji's UTF-8 encoding.
                    expected_length = len(line.encode())
                options = {"tool": tool, "files": files}
                self.write(files[0], line + "\n")
                baseline = self.capture(tool, report, **options)
                snapshot = json.loads(baseline[0].read_bytes())
                self.assertEqual(set(snapshot["sources"]), set(files))
                self.assertEqual(snapshot["sources"][files[0]]["lines"][0][1], expected_length)
                self.assertNotIn("utf8_columns", str(snapshot))
                self.assertNotIn(line, str(snapshot))
                self.assertEqual(snapshot["diagnostics"][0]["end"], [1, 22] if tool == "shellcheck" else None)
                self.capture(tool + "-invalid", invalid, **options, exit_code=2)
                self.capture(tool + "-zero", report, **options, exit_status=0, exit_code=2)
                self.capture(tool + "-one", clean, **options, exit_code=2)
                self.capture(tool + "-failed", clean, **options, exit_status=2, exit_code=2)
                self.capture(tool + "-limit", report, **options, overrides={"max_warnings": 0}, exit_code=2)
                self.write(files[0], "# inserted\n" + line + "\n")
                finding["line"] = 2
                if tool == "shellcheck":
                    finding["endLine"] = 2
                shifted = self.capture(tool + "-shifted", report, **options)
                result = self.compare(baseline, shifted, exit_code=0, counts=(1, 0, 0, 0))
                self.assertEqual(result["ordinary_lint"]["current"], {"status": "fail", "exit_status": 1})
                self.write(files[0], (self.root / files[1]).read_text(encoding="utf-8"))
                resolved = self.capture(tool + "-clean", clean, **options, exit_status=0)
                self.compare(baseline, resolved, exit_code=0, counts=(0, 0, 1, 0))
                self.compare(resolved, shifted, exit_code=1, counts=(0, 1, 0, 0))

    def test_psscriptanalyzer_host_is_required_and_part_of_snapshot_identity(self):
        files = ("src/test.ps1", "src/clean.ps1")
        self.write(files[0], "\ufeff'😀'; Write-Host 'hello'\n")
        self.write(files[1], "Write-Output 'hello'\n")
        path = r"C:\repo\src\test.ps1"
        record = {"ScriptPath": path, "RuleName": "PSAvoidUsingWriteHost", "Message": "Avoid Write-Host",
                  "Severity": "Information", "Extent": {"File": path, "StartLineNumber": 1,
                  "StartColumnNumber": 7, "EndLineNumber": 1, "EndColumnNumber": 25}}
        results = [{"path": path, "sha256": sha((self.root / files[0]).read_bytes()), "diagnostics": [record]},
                   {"path": r"C:\repo\src\clean.ps1", "sha256": sha((self.root / files[1]).read_bytes()),
                    "diagnostics": []}]
        desktop = {"edition": "Desktop", "version": "5.1.26100.10248"}
        identity = {"powershell_host": desktop, "version": "1.25.0"}
        report = {**identity, "complete": True, "files": results}
        options = {"tool": "psscriptanalyzer", "files": files}
        facts = {**identity, "report_root": r"C:\repo"}
        baseline = self.capture("desktop", report, **options, overrides=facts)
        snapshot = json.loads(baseline[0].read_bytes())
        self.assertEqual(snapshot["facts"]["powershell_host"], desktop)
        self.assertEqual(snapshot["sources"][files[0]]["lines"][0][1], 24)
        self.assertEqual(snapshot["diagnostics"][0]["severity"], 0)
        result = self.compare(baseline, baseline, exit_code=0, counts=(1, 0, 0, 0))
        self.assertEqual(result["ordinary_lint"]["current"], {"status": "fail", "exit_status": 1})
        self.capture("ps-zero", report, **options, overrides=facts, exit_status=0, exit_code=2)
        for host in ({"edition": "Core", "version": "7.6.11"}, {**desktop, "version": "5.1.26100.1"}):
            changed = self.capture(host["version"], dict(report, powershell_host=host), **options,
                                   overrides=dict(facts, powershell_host=host))
            result = self.compare(baseline, changed, exit_code=2, counts=(0, 0, 0, 2))
            self.assertIn("powershell_host", result["evidence_limitations"][0])
        del snapshot["facts"]["powershell_host"]
        invalid = self.artifacts / "missing-host.json"
        invalid.write_text(json.dumps(snapshot), encoding="utf-8")
        self.compare(baseline, (invalid, sha(invalid.read_bytes())), exit_code=2, counts=(0, 0, 0, 1))

    def test_web_cli_snapshots_and_ordinary_exits(self):
        css = "/*😀*/a{color:#zz}"
        html = "😀<img>"
        style_file = {"source": "src/app.css", "errored": False, "deprecations": [],
                      "invalidOptionWarnings": [], "parseErrors": [], "warnings": []}
        style_warning = {"line": 1, "column": 15, "endLine": 1, "endColumn": 18, "severity": "warning",
                         "rule": "color-no-invalid-hex", "text": "Unexpected invalid hex color"}
        html_file = {"filePath": "src/app.html", "source": html, "errorCount": 0, "warningCount": 1,
                     "fixableErrorCount": 0, "fixableWarningCount": 0}
        html_warning = {"line": 1, "column": 4, "offset": 3, "size": 3, "severity": 1,
                        "ruleId": "wcag/h37", "message": "Image is missing alt text"}
        for tool, failure, extension, source in (("stylelint", 2, "css", css), ("html-validate", 1, "html", html)):
            with self.subTest(tool=tool):
                files = (f"src/app.{extension}", f"src/clean.{extension}")
                self.write(files[0], source)
                self.write(files[1], "a{}" if tool == "stylelint" else "<p></p>")
                options = {"tool": tool, "files": files}
                if tool == "stylelint":
                    clean = dict(style_file, source=files[1])
                    warnings = [dict(style_file, warnings=[style_warning]), clean]
                    errors = [dict(style_file, warnings=[dict(style_warning, severity="error")], errored=True), clean]
                    self.capture("missing-style", warnings[:1], **options, exit_status=0, exit_code=2)
                else:
                    warnings = [dict(html_file, messages=[html_warning])]
                    errors = [dict(html_file, messages=[dict(html_warning, severity=2)], errorCount=1, warningCount=0)]
                    self.capture("clean-html", [], **options, exit_status=0)
                    self.capture("unproven-html", [], **options, exit_status=0, exit_code=2,
                                 coverage_overrides={"proof": ""})
                baseline = self.capture(tool + "-base", warnings, **options, exit_status=0,
                                        overrides={"max_warnings": 1})
                data = baseline[0].read_bytes()
                snapshot = json.loads(data)
                self.assertEqual(snapshot["snapshot_version"], 1)
                self.assertEqual(set(snapshot["sources"]), set(files))
                self.assertEqual(snapshot["sources"][files[0]]["lines"][0][1], len(source.encode("utf-16-le")) // 2)
                self.assertNotIn(source, str(snapshot))
                exceeded = self.capture(tool + "-limit", warnings, **options, exit_status=failure,
                                        overrides={"max_warnings": 0})
                result = self.compare(exceeded, exceeded, exit_code=0, counts=(1, 0, 0, 0))
                self.assertEqual(result["ordinary_lint"]["current"], {"status": "fail", "exit_status": failure})
                self.compare(baseline, exceeded, exit_code=2, counts=(0, 0, 0, 2))
                changed = self.capture(tool + "-error", errors, **options, exit_status=failure,
                                       overrides={"max_warnings": 1})
                self.compare(baseline, changed, exit_code=1, counts=(0, 1, 1, 0))
                self.assertEqual(baseline[0].read_bytes(), data)
                self.capture(tool + "-unexpected-failure", warnings, **options, exit_status=failure, exit_code=2)
                invalid_status = 1 if tool == "stylelint" else 2
                self.capture(tool + "-wrong-status", errors, **options, exit_status=invalid_status, exit_code=2)
                self.capture(tool + "-bad-success", errors, **options, exit_status=0, exit_code=2)

    def test_path_resolution_scope_escapes_and_symlinks(self):
        before = self.capture("cwd", [ruff(path="app.py")], overrides={"working_directory": "src"})
        current = self.capture("absolute", [ruff(path=str(self.root / "src/app.py"))],
                               overrides={"working_directory": "src"})
        self.compare(before, current, exit_code=0)
        for index, path in enumerate((r"D:\repo\src\app.py", r"C:src\app.py", r"C:\repo\src\..\app.py")):
            self.capture(f"windows-bad-{index}", [ruff(path=path)], overrides={"report_root": r"C:\repo"}, exit_code=2)
        self.write("other.py", "x()\n")
        self.capture("out-of-scope", [ruff(path="other.py")], files=("other.py",), exit_code=2)
        outside = self.artifacts / "outside.py"
        outside.write_text("x()\n", encoding="utf-8")
        try:
            (self.root / "src/link.py").symlink_to(outside)
        except OSError as error:
            self.skipTest(str(error))
        self.capture("symlink", [ruff(path="src/link.py")], files=("src/link.py",), exit_code=2)


if __name__ == "__main__":
    unittest.main()
