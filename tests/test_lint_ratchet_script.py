from itertools import accumulate
import json
from pathlib import Path
import runpy
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools"
CORE = runpy.run_path(str(TOOLS / "lint-ratchet.py"))
PARSE = runpy.run_path(str(TOOLS / "lint_ratchet_script.py"))["parse"]
CALLBACKS = {name: CORE[name] for name in ("read_json", "report_path", "diagnostic", "require")}
ROOT = "/checkout"
SCRIPT = "scripts/sample.sh"
WORKFLOW = "workflow/unicode.yml"
CLEAN_WORKFLOW = "workflow/clean.yml"
SCRIPT_SOURCE = "#!/bin/bash\nname=example\n \tprintf '😀 %s' $name\n"
WORKFLOW_SOURCE = ("name: unicode\non: push\njobs:\n  test:\n    runs-on: ubuntu-latest\n"
                   "    steps:\n      - run: echo '😀 ${{ github.invalid }}'\n")


def shellcheck_comment(**overrides):
    return {"file": "sample.sh", "line": 3, "endLine": 3, "column": 17, "endColumn": 22,
            "level": "info", "code": 2086, "message": "Double quote to prevent globbing and word splitting.",
            "fix": {"replacements": [
                {"line": 3, "column": 17, "endLine": 3, "endColumn": 17, "replacement": '"',
                 "precedence": 7, "insertionPoint": "beforeStart"},
                {"line": 3, "column": 22, "endLine": 3, "endColumn": 22, "replacement": '"',
                 "precedence": 7, "insertionPoint": "afterEnd"},
            ]}, **overrides}


def actionlint_finding(**overrides):
    return {"filepath": WORKFLOW, "line": 7, "column": 29, "kind": "expression",
            "message": 'property "invalid" is not defined in object type', "end_column": 52,
            "snippet": "      - run: echo '😀 ${{ github.invalid }}'\n" + " " * 26 + "^~~~",
            **overrides}


def source_evidence(text, *, byte_columns):
    lines = text.split("\n")
    source = {
        "sha256": CORE["digest"](text.encode()),
        "lines": [[CORE["digest"](line.encode()), len(line.encode()) if byte_columns else len(line)]
                  for line in lines],
    }
    if byte_columns:
        source["utf8_columns"] = {
            row: list(accumulate((len(char.encode()) for char in line), initial=1))
            for row, line in enumerate(lines, 1) if not line.isascii()
        }
    return source


class ScriptAdapterTests(unittest.TestCase):
    def setUp(self):
        self.sources = {
            "shellcheck": {
                SCRIPT: source_evidence(SCRIPT_SOURCE, byte_columns=False),
                "scripts/clean.sh": source_evidence("#!/bin/bash\ntrue\n", byte_columns=False),
            },
            "actionlint": {
                WORKFLOW: source_evidence(WORKFLOW_SOURCE, byte_columns=True),
                CLEAN_WORKFLOW: source_evidence(WORKFLOW_SOURCE.replace("😀 ${{ github.invalid }}", "hello"),
                                                byte_columns=True),
            },
        }

    def parse(self, tool, payload, **coverage_overrides):
        sources = self.sources[tool]
        facts = {
            "tool": tool, "report_root": ROOT, "working_directory": "scripts" if tool == "shellcheck" else ".",
            "coverage": {"complete": True, "proof": "Reviewed all inputs and unmodified command output",
                         "files": {path: source["sha256"] for path, source in sources.items()},
                         **coverage_overrides},
        }
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return PARSE(data, facts, sources, **CALLBACKS)

    def test_shellcheck_json1_codepoint_range_and_severities(self):
        comment = shellcheck_comment()
        findings = self.parse("shellcheck", {"comments": [
            comment, shellcheck_comment(level="warning", file=f"{ROOT}/{SCRIPT}", fix=None),
            shellcheck_comment(level="error", code=3001, fix=None),
            shellcheck_comment(level="style", code=2006, fix=None),
        ]})
        self.assertEqual(findings[0], {
            "path": SCRIPT, "rule": "SC2086", "severity": 0, "start": [3, 17], "end": [3, 22],
            "identity": CORE["digest"](json.dumps([comment["message"], None, 0]).encode()),
        })
        self.assertEqual([(item["path"], item["rule"], item["severity"]) for item in findings[1:]],
                         [(SCRIPT, "SC2086", 1), (SCRIPT, "SC3001", 2), (SCRIPT, "SC2006", 0)])
        self.assertNotEqual(findings[0]["identity"], findings[1]["identity"])

    def test_actionlint_uses_byte_point_and_discards_presentation_fields(self):
        finding = actionlint_finding()
        result = self.parse("actionlint", [finding])
        self.assertEqual(result, [{
            "path": WORKFLOW, "rule": "expression", "severity": 2, "start": [7, 29], "end": None,
            "identity": CORE["digest"](json.dumps([finding["message"], None, 2]).encode()),
        }])
        # Display coordinates may be before the byte start or beyond the byte line length.
        for end_column in (26, 100):
            with self.subTest(end_column=end_column):
                self.assertEqual(self.parse("actionlint", [actionlint_finding(end_column=end_column)]), result)
        del finding["snippet"], finding["end_column"]
        self.assertEqual(self.parse("actionlint", [finding, finding]), result * 2)

    def test_actionlint_ascii_rows_use_shared_bounds(self):
        findings = self.parse("actionlint", [
            actionlint_finding(line=5, column=14, kind="runner-label"),
            actionlint_finding(filepath=CLEAN_WORKFLOW, line=5, column=14, kind="runner-label"),
        ])
        self.assertEqual([(item["path"], item["rule"], item["start"]) for item in findings],
                         [(WORKFLOW, "runner-label", [5, 14]), (CLEAN_WORKFLOW, "runner-label", [5, 14])])

    def test_clean_reports_need_independently_reviewed_complete_inventory(self):
        for tool, report in (("shellcheck", {"comments": []}), ("actionlint", [])):
            self.assertEqual(self.parse(tool, report), [])
            first_path = next(iter(self.sources[tool]))
            for changes in ({"complete": False}, {"complete": 1}, {"proof": " "}, {"files": None},
                            {"files": {first_path: self.sources[tool][first_path]["sha256"]}}):
                with self.subTest(tool=tool, changes=changes), self.assertRaises(CORE["Unavailable"]):
                    self.parse(tool, report, **changes)
            self.sources[tool].clear()
            with self.subTest(tool=tool, empty_inventory=True), self.assertRaises(CORE["Unavailable"]):
                self.parse(tool, report)

    def test_shellcheck_rejects_incomplete_analysis_and_invalid_comment_fields(self):
        for code in (1008, 1071, 1090, 1091, 1093, 1094, 2148, 2187, 0, True, 2086.0, "2086", None):
            with self.subTest(code=code), self.assertRaises(CORE["Unavailable"]):
                self.parse("shellcheck", {"comments": [shellcheck_comment(code=code)]})
        for changes in ({"level": "note"}, {"level": []}, {"message": " "}, {"fatal": True},
                        {"line": True}, {"line": 0}, {"line": 5}, {"column": 23},
                        {"endLine": None}, {"endLine": 2}, {"endLine": 5}, {"endColumn": 23},
                        {"endColumn": 16}, {"fix": {"replacements": "bad"}}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse("shellcheck", {"comments": [shellcheck_comment(**changes)]})
        for field in ("endLine", "endColumn"):
            comment = shellcheck_comment()
            del comment[field]
            with self.subTest(field=field), self.assertRaises(CORE["Unavailable"]):
                self.parse("shellcheck", {"comments": [comment]})

    def test_actionlint_rejects_unknown_parser_and_nested_linter_findings(self):
        for changes in ({"kind": "syntax-check", "line": 0, "column": 0, "end_column": 0},
                        {"kind": "syntax-check"}, {"kind": "shellcheck", "column": 9},
                        {"kind": "pyflakes", "column": 9}, {"kind": "future-rule"}, {"kind": []},
                        {"message": ""}, {"message": None}, {"snippet": []}, {"end_column": "52"},
                        {"status": "unavailable"}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse("actionlint", [actionlint_finding(**changes)])

    def test_actionlint_rejects_invalid_positions_and_missing_boundary_evidence(self):
        for changes in ({"line": True}, {"line": 0}, {"line": 9}, {"column": 0}, {"column": 29.0},
                        {"column": 21}, {"column": 22}, {"column": 23}, {"column": 100},
                        {"line": 5, "column": 100}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse("actionlint", [actionlint_finding(**changes)])
        # A missing map even for an omitted clean file makes capture evidence incomplete.
        del self.sources["actionlint"][CLEAN_WORKFLOW]["utf8_columns"]
        with self.assertRaises(CORE["Unavailable"]):
            self.parse("actionlint", [])

    def test_reject_non_source_foreign_and_ambiguous_paths(self):
        for path in (None, [], "", "-", "<stdin>", "name\x00.yml", "missing.yml",
                     "/elsewhere/unicode.yml", "../scripts/sample.sh"):
            with self.subTest(tool="shellcheck", path=path), self.assertRaises(CORE["Unavailable"]):
                self.parse("shellcheck", {"comments": [shellcheck_comment(file=path)]})
            with self.subTest(tool="actionlint", path=path), self.assertRaises(CORE["Unavailable"]):
                self.parse("actionlint", [actionlint_finding(filepath=path)])

    def test_reject_malformed_json_and_unknown_collection_shapes(self):
        for tool, bad_reports in (
            ("shellcheck", ([], {}, {"comments": None}, {"comments": [None]}, {"comments": [], "errors": []},
                            b'{"comments":[],"comments":[]}')),
            ("actionlint", ({}, None, {"findings": []}, [None], b'[{"line":1,"line":2}]')),
        ):
            for report in (*bad_reports, b"[", b"[]\nextra stdout"):
                with self.subTest(tool=tool, report=report), self.assertRaises(CORE["Unavailable"]):
                    self.parse(tool, report)


if __name__ == "__main__":
    unittest.main()
