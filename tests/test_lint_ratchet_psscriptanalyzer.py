import json
from pathlib import Path
import runpy
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools"
CORE = runpy.run_path(str(TOOLS / "lint-ratchet.py"))
PARSE = runpy.run_path(str(TOOLS / "lint_ratchet_psscriptanalyzer.py"))["parse"]
CALLBACKS = {name: CORE[name] for name in ("read_json", "report_path", "diagnostic", "require")}
DESKTOP = {"edition": "Desktop", "version": "5.1.26100.10248"}
CORE_HOST = {"edition": "Core", "version": "7.6.11"}
DIRTY = r"C:\repo\src\dirty.ps1"
CLEAN = r"C:\repo\src\clean.ps1"


def record(**overrides):
    return {"ScriptPath": DIRTY, "RuleName": "PSAvoidUsingWriteHost", "Severity": "Warning",
            "Message": "Avoid using Write-Host.",
            "Extent": {"File": DIRTY, "StartLineNumber": 2, "StartColumnNumber": 5,
                       "EndLineNumber": 2, "EndColumnNumber": 23}, **overrides}


class PSScriptAnalyzerTests(unittest.TestCase):
    def setUp(self):
        texts = {"src/dirty.ps1": "# test\r\n    Write-Host 'hello'\r\n'😀'; Write-Host 'hello'\r\n",
                 "src/clean.ps1": "Write-Output 'hello'\r\n"}
        self.sources = {
            path: {"sha256": CORE["digest"](text.encode("utf-8-sig")),
                   "lines": [[CORE["digest"](line.encode()), len(line.encode("utf-16-le")) // 2]
                             for line in text.split("\r\n")]}
            for path, text in texts.items()
        }
        files = {name: value["sha256"] for name, value in self.sources.items()}
        self.facts = {"tool": "psscriptanalyzer", "version": "1.25.0", "powershell_host": DESKTOP,
                      "report_root": r"C:\repo", "working_directory": "src", "exit_status": 1,
                      "coverage": {"complete": True, "proof": "Reviewed explicit files", "files": files}}
        self.dirty = {"path": DIRTY, "sha256": files["src/dirty.ps1"], "diagnostics": [record()]}
        self.clean = {"path": CLEAN, "sha256": files["src/clean.ps1"], "diagnostics": []}
        self.report = {"version": "1.25.0", "powershell_host": DESKTOP, "complete": True,
                       "files": [self.dirty, self.clean]}

    def parse(self, **changes):
        return PARSE(json.dumps({**self.report, **changes}).encode(), self.facts, self.sources, **CALLBACKS)

    def test_real_host_shapes_clean_inventory_and_single_diagnostic(self):
        for host in (DESKTOP, CORE_HOST):
            self.facts["powershell_host"] = host
            result = self.parse(powershell_host=host)
            self.assertEqual(result, [{
                "path": "src/dirty.ps1", "rule": "PSAvoidUsingWriteHost", "severity": 1,
                "identity": CORE["digest"](json.dumps([record()["Message"], None, 1]).encode()),
                "start": [2, 5], "end": [2, 23],
            }])
        self.facts["exit_status"] = 0
        del self.facts["coverage"]["files"]["src/dirty.ps1"], self.sources["src/dirty.ps1"]
        self.assertEqual(self.parse(powershell_host=CORE_HOST, files=[self.clean]), [])

    def test_all_severities_and_utf16_after_emoji(self):
        extent = {"File": DIRTY, "StartLineNumber": 3, "StartColumnNumber": 7,
                  "EndLineNumber": 3, "EndColumnNumber": 25}
        self.dirty["diagnostics"] = [record(Severity=value, Extent=extent)
                                     for value in ("Information", "Info", "Warning", "Error")]
        result = self.parse()
        self.assertEqual([item["severity"] for item in result], [0, 0, 1, 2])
        self.assertEqual(result[0]["start"], [3, 7])
        self.assertEqual(result[0]["end"], [3, 25])
        self.assertNotEqual(result[0]["identity"], result[2]["identity"])

    def test_mismatched_or_invalid_module_and_host(self):
        for changes in ({"version": "1.24.0"}, {"powershell_host": CORE_HOST},
                        {"powershell_host": {**DESKTOP, "version": "5.1.26100.1"}}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse(**changes)
        for changes in ({"powershell_host": None}, {"powershell_host": {**CORE_HOST, "edition": "Desktop"}},
                        {"powershell_host": {**CORE_HOST, "version": "6.2.7"}},
                        {"powershell_host": {**DESKTOP, "version": "unknown"}}, {"version": "unknown"}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.facts.update(changes)
                self.parse(**changes)

    def test_rejects_incomplete_duplicate_or_mismatched_sources_including_clean(self):
        for files in ([], [self.dirty], [self.dirty, self.clean, {**self.clean, "path": CLEAN.upper()}],
                      [self.dirty, {**self.clean, "path": r"C:\elsewhere\clean.ps1"}],
                      [self.dirty, {**self.clean, "path": "clean.ps1"}],
                      [self.dirty, {**self.clean, "sha256": "0" * 64}]):
            with self.subTest(files=files), self.assertRaises(CORE["Unavailable"]):
                self.parse(files=files)
        coverage = self.facts["coverage"]
        for override in ({"complete": False}, {"proof": ""}, {"files": {}},
                         {"files": {**coverage["files"], "src/dirty.ps1": "0" * 64}}):
            self.facts["coverage"] = {**coverage, **override}
            with self.subTest(override=override), self.assertRaises(CORE["Unavailable"]):
                self.parse()
        self.facts["coverage"] = coverage
        self.sources["src/clean.ps1"]["sha256"] = "0" * 64
        with self.assertRaises(CORE["Unavailable"]):
            self.parse()

    def test_rejects_parse_error_and_unresolved_diagnostics(self):
        for changes in ({"Severity": "ParseError", "RuleName": "MissingEndCurlyBrace"},
                        {"Severity": "Verbose"}, {"Severity": []}, {"Message": None}, {"RuleName": " "},
                        {"ScriptPath": CLEAN}, {"ScriptPath": r"C:\repo\src\other.ps1"}, {"Extent": None}):
            self.dirty["diagnostics"] = [record(**changes)]
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse()
        for changes in ({"File": CLEAN}, {"StartColumnNumber": 0}, {"EndLineNumber": True},
                        {"EndColumnNumber": 24}, {"EndColumnNumber": 4}, {"EndLineNumber": 5}):
            self.dirty["diagnostics"] = [record(Extent={**record()["Extent"], **changes})]
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse()

    def test_rejects_invalid_or_partial_collection(self):
        for changes in ({"complete": False}, {"complete": 1}, {"files": self.dirty},
                        {"files": [{**self.dirty, "diagnostics": record()}, self.clean]}, {"error": "failed"}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse(**changes)
        for data in (b"{", b'{"files":[],"files":[]}', b"\xff", json.dumps(self.report).encode("utf-8-sig")):
            with self.subTest(data=data), self.assertRaises(CORE["Unavailable"]):
                PARSE(data, self.facts, self.sources, **CALLBACKS)

    def test_exit_one_even_for_information_and_never_accepts_failed_collection(self):
        self.dirty["diagnostics"] = [record(Severity="Information")]
        self.assertEqual(self.parse()[0]["severity"], 0)
        for status in (0, 2, True, None):
            self.facts["exit_status"] = status
            with self.subTest(status=status), self.assertRaises(CORE["Unavailable"]):
                self.parse()
        self.dirty["diagnostics"] = []
        self.facts["exit_status"] = 1
        with self.assertRaises(CORE["Unavailable"]):
            self.parse()


if __name__ == "__main__":
    unittest.main()
