import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
try:
    from lint_ratchet_sarif import parse

    SPEC = importlib.util.spec_from_file_location("lint_ratchet_under_test", TOOLS / "lint-ratchet.py")
    CORE = importlib.util.module_from_spec(SPEC)
    SPEC.loader.exec_module(CORE)
finally:
    sys.path.remove(str(TOOLS))


def result(rule="CS0219", *, level="warning", artifact=None, region=None):
    return {
        "ruleId": rule,
        "level": level,
        "message": {"text": "Example diagnostic"},
        "locations": [{"physicalLocation": {
            "artifactLocation": {"uri": "src/Program.cs"} if artifact is None else artifact,
            "region": {"startLine": 1, "startColumn": 2, "endLine": 1, "endColumn": 5}
            if region is None else region,
        }}],
    }


def report(results, **run_overrides):
    run = {
        "tool": {"driver": {
            "name": "Microsoft (R) Visual C# Compiler",
            "rules": [{"id": rule} for rule in
                      ("CS0219", "CA1050", "CA1822", "IDE0051", "Vendor.Rule-1")],
        }},
        "columnKind": "utf16CodeUnits",
        "invocations": [{"executionSuccessful": True}],
        "results": results,
    }
    run.update(run_overrides)
    return {"version": "2.1.0", "runs": [run]}


class SarifTests(unittest.TestCase):
    def setUp(self):
        source = "a😀b"
        self.sources = {name: {"lines": [
            [CORE.digest(source.encode()), len(source.encode("utf-16-le")) // 2],
            [CORE.digest(b""), 0],
        ]} for name in ("src/Program.cs", "src/Two Words.cs", "src/Clean.cs")}
        self.facts = {
            "tool": "dotnet", "exit_status": 0, "report_root": "/repo", "working_directory": ".",
            "coverage": {"files": {name: "reviewed" for name in self.sources}},
            "compilation": {"complete": True, "proof": "reviewed complete compiler inputs and completion",
                            "unit": {"project": "app.csproj", "target_framework": "net10.0",
                                     "configuration": "Debug", "platform": "AnyCPU"}},
        }

    def parse(self, payload):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return parse(data, self.facts, self.sources, read_json=CORE.read_json,
                     report_path=CORE.report_path, diagnostic=CORE.diagnostic, require=CORE.require)

    def unavailable(self, payload):
        with self.assertRaises(CORE.Unavailable):
            self.parse(payload)

    def test_real_shape_and_distinct_note_and_warning(self):
        self.facts["report_root"] = r"C:\repo"
        uri = {"uri": "file:///C:/REPO/src/program.cs"}
        results = [
            result("CS0219", artifact=uri),
            result("CA1050", level="note", artifact=uri),
            result("CA1822", level="note", artifact=uri),
            result("IDE0051", artifact=uri),
            result("Vendor.Rule-1", artifact=uri),
            result("CS0219", level="note", artifact=uri),
        ]
        for index, item in enumerate(results[:5]):
            item["ruleIndex"] = index
        payload = report(results)
        payload["runs"][0]["tool"]["driver"]["name"] = "Microsoft (R) Visual C# 編譯器"
        diagnostics = self.parse(payload)
        self.assertEqual([item["severity"] for item in diagnostics], [1, 0, 0, 1, 1, 0])
        self.assertEqual([item["rule"] for item in diagnostics], [item["ruleId"] for item in results])
        self.assertTrue(all(item["path"] == "src/Program.cs" for item in diagnostics))
        self.assertEqual(diagnostics[0]["start"], [1, 2])
        self.assertEqual(diagnostics[0]["end"], [1, 5])
        self.assertNotEqual(diagnostics[0]["identity"], diagnostics[-1]["identity"])

    def test_clean_evidence_with_independently_reviewed_completion(self):
        self.assertEqual(self.parse(report([])), [])
        payload = report([])
        del payload["runs"][0]["invocations"]
        del payload["runs"][0]["tool"]["driver"]["rules"]
        self.assertEqual(self.parse(payload), [])

    def test_rule_index_only_rule_id_only_and_default_level(self):
        indexed = result()
        del indexed["ruleId"]
        indexed["ruleIndex"] = 1
        del indexed["level"]
        payload = report([indexed])
        payload["runs"][0]["tool"]["driver"]["rules"][1]["defaultConfiguration"] = {"level": "note"}
        self.assertEqual(self.parse(payload)[0]["rule"], "CA1050")
        self.assertEqual(self.parse(payload)[0]["severity"], 0)
        payload = report([result("Vendor.Rule-1")])
        del payload["runs"][0]["tool"]["driver"]["rules"]
        self.assertEqual(self.parse(payload)[0]["rule"], "Vendor.Rule-1")

    def test_local_path_uri_base_chains_and_artifact_index(self):
        variants = [
            {"uri": "/repo/src/Two Words.cs"},
            {"uri": "src/Two%20Words.cs"},
            {"uri": "file:///repo/src/Two%20Words.cs"},
            {"uri": "file://localhost/repo/src/Two%20Words.cs"},
            {"uri": "Two%20Words.cs", "uriBaseId": "SRC"},
            {"index": 0},
            {"uri": "/repo/src/Two%20Words.cs", "index": 0},
        ]
        for artifact in variants:
            with self.subTest(artifact=artifact):
                payload = report([result(artifact=artifact)],
                                 originalUriBaseIds={"ROOT": {"uri": "file:///repo/"},
                                                     "SRC": {"uri": "src/", "uriBaseId": "ROOT"}},
                                 artifacts=[{"location": {"uri": "Two%20Words.cs", "uriBaseId": "SRC"}}])
                self.assertEqual(self.parse(payload)[0]["path"], "src/Two Words.cs")
        self.facts["working_directory"] = "src"
        self.assertEqual(self.parse(report([result(artifact={"uri": "Program.cs"})]))[0]["path"],
                         "src/Program.cs")

    def test_windows_paths_and_based_file_uri(self):
        self.facts["report_root"] = r"C:\Repo"
        for artifact in (
                {"uri": r"c:\repo\src\PROGRAM.cs"},
                {"uri": "C:/repo/src/Program.cs"},
                {"uri": "Program.cs", "uriBaseId": "SRC"}):
            with self.subTest(artifact=artifact):
                payload = report([result(artifact=artifact)],
                                 originalUriBaseIds={"SRC": {"uri": "file:///C:/Repo/src/"}})
                self.assertEqual(self.parse(payload)[0]["path"], "src/Program.cs")

    def test_default_utf16_and_optional_same_line_end(self):
        payload = report([result(region={"startLine": 1, "startColumn": 4, "endColumn": 5})])
        del payload["runs"][0]["columnKind"]
        self.assertEqual(self.parse(payload)[0]["end"], [1, 5])
        payload = report([result(region={"startLine": 2, "startColumn": 1})])
        self.assertIsNone(self.parse(payload)[0]["end"])

    def test_reject_unavailable_compilation_or_invocation(self):
        original = copy.deepcopy(self.facts)
        for compilation in (None, {"complete": False, "proof": "partial", "unit": {}},
                            {"complete": True, "proof": "", "unit": {}}):
            with self.subTest(compilation=compilation):
                self.facts["compilation"] = compilation
                self.unavailable(report([]))
        self.facts = original
        self.facts["exit_status"] = 1
        self.unavailable(report([]))
        self.facts["exit_status"] = 0
        for invocations in ([], [{}], [{"executionSuccessful": False}],
                            [{"executionSuccessful": True, "exitCode": 1}],
                            [{"executionSuccessful": True}, {"executionSuccessful": True}],
                            [{"executionSuccessful": True, "toolExecutionNotifications": [{"level": "error"}]}],
                            [{"executionSuccessful": True, "toolConfigurationNotifications": [{"level": "warning"}]}]):
            with self.subTest(invocations=invocations):
                self.unavailable(report([], invocations=invocations))

    def test_reject_malformed_incomplete_or_wrong_driver(self):
        incomplete = report([])
        del incomplete["runs"][0]["results"]
        for payload in (b'{"version": "2.1.0",', b'{"version":"2.1.0","version":"2.1.0"}',
                        [], {}, {"version": "2.1.0", "runs": []},
                        {"version": "2.1.0", "runs": [{}, {}]}, {"version": "1.0.0", "runs": [{}]},
                        incomplete):
            with self.subTest(payload=payload):
                self.unavailable(payload)
        for driver in ({}, {"name": "Other SARIF engine"}, {"name": "Microsoft (R) Visual Basic Compiler"}):
            self.unavailable(report([], tool={"driver": driver}))
        self.unavailable(report([], externalPropertyFileReferences={"results": [{}]}))
        self.unavailable(report([], columnKind="unicodeCodePoints"))

    def test_reject_wrong_rule_id_or_index(self):
        for changes in ({"ruleId": None}, {"ruleId": ""}, {"ruleId": "bad id"},
                        {"ruleId": "UNKNOWN"}, {"ruleIndex": 1}, {"ruleIndex": -1},
                        {"ruleIndex": 99}, {"ruleIndex": True}, {"rule": {"id": "CS0219"}}):
            with self.subTest(changes=changes):
                item = result()
                item.update(changes)
                self.unavailable(report([item]))
        payload = report([result()])
        payload["runs"][0]["tool"]["driver"]["rules"].append({"id": "CS0219"})
        self.unavailable(payload)

    def test_reject_failures_suppressions_and_unsupported_severity(self):
        for rule in ("AD0001", "AD0002", "CS8032", "CS8033", "CS8034", "CS8784", "CS8785", "CS9057"):
            payload = report([result(rule)])
            payload["runs"][0]["tool"]["driver"]["rules"] = [{"id": rule}]
            with self.subTest(rule=rule):
                self.unavailable(payload)
        for changes in ({"level": "error"}, {"level": "none"}, {"level": "info"},
                        {"suppressions": [{"kind": "inSource", "status": "accepted"}]},
                        {"baselineState": "new"}, {"kind": "pass"}, {"message": {}}, {"locations": []}):
            with self.subTest(changes=changes):
                item = result()
                item.update(changes)
                self.unavailable(report([item]))

    def test_reject_missing_or_ambiguous_locations_and_coordinates(self):
        item = result()
        item["locations"] *= 2
        self.unavailable(report([item]))
        for region in ({}, {"startLine": 1}, {"startLine": True, "startColumn": 1},
                       {"startLine": 1, "startColumn": 6}, {"startLine": 3, "startColumn": 1},
                       {"startLine": 1, "startColumn": 4, "endLine": 1, "endColumn": 3},
                       {"startLine": 1, "startColumn": 1, "endLine": 2},
                       {"startLine": 1, "startColumn": 1, "charOffset": 0}):
            with self.subTest(region=region):
                self.unavailable(report([result(region=region)]))
        del self.sources["src/Program.cs"]
        self.unavailable(report([result()]))

    def test_reject_remote_out_of_scope_or_ambiguous_paths(self):
        for uri in ("https://example.com/Program.cs", "file://server/repo/src/Program.cs",
                    "//server/repo/src/Program.cs", "file:///other/src/Program.cs",
                    "src/Missing.cs", "src/../src/Program.cs", "src/%2e%2e/src/Program.cs",
                    "src%2FProgram.cs", "src/Program.cs?query", "src/Program.cs#fragment",
                    "src/%Q0Program.cs", "src/%00Program.cs", " src/Program.cs"):
            with self.subTest(uri=uri):
                self.unavailable(report([result(artifact={"uri": uri})]))
        self.facts["report_root"] = r"C:\repo"
        self.facts["coverage"]["files"]["src/PROGRAM.cs"] = "also reviewed"
        self.unavailable(report([result(artifact={"uri": "file:///C:/repo/src/Program.cs"})]))

    def test_reject_unresolved_or_conflicting_bases_and_indices(self):
        bases = {"CYCLE": {"uri": "src/", "uriBaseId": "CYCLE"},
                 "AMBIGUOUS": {"uri": "file:///repo/src"},
                 "RELATIVE": {"uri": "src/"},
                 "SRC": {"uri": "file:///repo/src/"}}
        artifacts = [{"location": {"uri": "src/Two%20Words.cs"}}]
        for artifact in (
                {"uri": "Program.cs", "uriBaseId": "UNKNOWN"},
                {"uri": "Program.cs", "uriBaseId": "CYCLE"},
                {"uri": "Program.cs", "uriBaseId": "AMBIGUOUS"},
                {"uri": "Program.cs", "uriBaseId": "RELATIVE"},
                {"uri": "/repo/src/Program.cs", "uriBaseId": "SRC"},
                {"index": -1}, {"index": 1}, {"index": True}, {"index": 0, "uriBaseId": "SRC"},
                {"uri": "/repo/src/Program.cs", "index": 0}, {}):
            with self.subTest(artifact=artifact):
                self.unavailable(report([result(artifact=artifact)], originalUriBaseIds=bases, artifacts=artifacts))


if __name__ == "__main__":
    unittest.main()
