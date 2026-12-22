import json
from pathlib import Path
import runpy
import unittest


TOOLS = Path(__file__).resolve().parents[1] / "tools"
CORE = runpy.run_path(str(TOOLS / "lint-ratchet.py"))
PARSE = runpy.run_path(str(TOOLS / "lint_ratchet_web.py"))["parse"]
CALLBACKS = {name: CORE[name] for name in ("read_json", "report_path", "diagnostic", "require")}
ROOT = "/checkout"
CSS = "web/main.css"
CLEAN_CSS = "web/clean.css"
HTML = "web/index.html"
CLEAN_HTML = "web/clean.html"
VUE = "web/Example.vue"
CSS_SOURCE = "/*😀*/ a { color: #zz; }\r\n"
HTML_SOURCE = "<img src=x>\r\n"
VUE_SOURCE = ('<script setup>\r\nconst title = "😀";\r\n</script>\r\n'
              '<template>\r\n  <div>🍊<span\r\n    id="x"></span></div>\r\n</template>\r\n')


def utf16_length(text):
    return len(text.encode("utf-16-le")) // 2


def stylelint_warning(**overrides):
    return {"rule": "color-no-invalid-hex", "text": 'Unexpected invalid hex color "#zz" (color-no-invalid-hex)',
            "severity": "warning", "line": 1, "column": 19, "endLine": 1, "endColumn": 22, **overrides}


def stylelint_file(source, *warnings, **overrides):
    return {"source": source, "deprecations": [], "invalidOptionWarnings": [], "parseErrors": [],
            "errored": any(warning["severity"] == "error" for warning in warnings),
            "warnings": list(warnings), **overrides}


def html_message(**overrides):
    return {"ruleId": "attr-quotes", "message": "Attribute value must be quoted", "severity": 1,
            "line": 1, "column": 10, "offset": 9, "size": 1, "selector": "img", "related": [], **overrides}


def html_file(path, source, *messages, **overrides):
    return {"filePath": path, "source": source, "messages": list(messages),
            "errorCount": sum(message["severity"] == 2 for message in messages),
            "warningCount": sum(message["severity"] == 1 for message in messages),
            "fixableErrorCount": 0, "fixableWarningCount": 0, **overrides}


class WebAdapterTests(unittest.TestCase):
    def parse(self, tool, payload, *, texts=None, **coverage_overrides):
        if texts is None:
            texts = ({CSS: CSS_SOURCE, CLEAN_CSS: "a {}\n"} if tool == "stylelint"
                     else {HTML: HTML_SOURCE, CLEAN_HTML: "<div></div>\n", VUE: VUE_SOURCE})
        sources = {
            path: {"sha256": CORE["digest"](text.encode()),
                   "lines": [[CORE["digest"](line.encode()), utf16_length(line)]
                             for line in text.replace("\r\n", "\n").split("\n")]}
            for path, text in texts.items()
        }
        command = [tool, "--formatter", "json"]
        if tool == "stylelint":
            command.extend(["--output-file", "stylelint.json"])
        command.extend(Path(path).relative_to("web").as_posix() for path in texts)
        facts = {"tool": tool, "command": command, "report_root": ROOT, "working_directory": "web",
                 "coverage": {"complete": True, "proof": "Reviewed every explicitly selected input and output",
                              "files": {path: evidence["sha256"] for path, evidence in sources.items()},
                              **coverage_overrides}}
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        return PARSE(data, facts, sources, **CALLBACKS)

    def test_stylelint_includes_clean_files_and_normalizes_both_severities(self):
        warning = stylelint_warning()
        error = stylelint_warning(severity="error")
        del error["endLine"], error["endColumn"]
        clean = stylelint_file("clean.css", deprecations=[
            {"text": 'The "old-rule" rule is deprecated.'},
            {"text": "Use the replacement rule", "reference": "https://example.test/rule"},
        ])
        self.assertEqual(self.parse("stylelint", [stylelint_file("main.css"), clean]), [])
        result = self.parse("stylelint", [stylelint_file(f"{ROOT}/{CSS}", warning, error), clean])
        self.assertEqual([(item["path"], item["rule"], item["severity"], item["start"], item["end"])
                          for item in result],
                         [(CSS, "color-no-invalid-hex", 1, [1, 19], [1, 22]),
                          (CSS, "color-no-invalid-hex", 2, [1, 19], None)])
        self.assertNotEqual(result[0]["identity"], result[1]["identity"])
        self.assertEqual(self.parse("stylelint", [stylelint_file("main.css", warning), clean]), result[:1])

    def test_stylelint_rejects_missing_duplicate_ignored_or_foreign_files(self):
        main = stylelint_file("main.css")
        for payload in ([], [main], [main, stylelint_file(f"{ROOT}/{CSS}")],
                        [main, stylelint_file("clean.css", ignored=True)],
                        [main, stylelint_file("clean.css", ignored=0)],
                        [main, stylelint_file("clean.css", autofixed=True)],
                        [main, stylelint_file("clean.css", unexpected=True)],
                        [main, stylelint_file("other.css")], [main, stylelint_file("/elsewhere/clean.css")]):
            with self.subTest(payload=payload), self.assertRaises(CORE["Unavailable"]):
                self.parse("stylelint", payload)

    def test_stylelint_rejects_invalid_parser_or_configuration_evidence(self):
        clean = stylelint_file("clean.css")
        for overrides in ({"errored": 0}, {"errored": True}, {"parseErrors": [{}]}, {"parseErrors": None},
                          {"invalidOptionWarnings": [{"text": "Invalid option"}]},
                          {"deprecations": None}, {"deprecations": [{}]},
                          {"deprecations": [{"text": "Deprecated", "reference": 42}]}):
            with self.subTest(overrides=overrides), self.assertRaises(CORE["Unavailable"]):
                self.parse("stylelint", [stylelint_file("main.css", **overrides), clean])
        for warning in (
            stylelint_warning(rule="CssSyntaxError"),
            stylelint_warning(text="Unknown rule color-no-invalid-hex.", severity="error"),
            stylelint_warning(fatal=True),
            stylelint_warning(rule=" "), stylelint_warning(text=[]),
            stylelint_warning(severity=2), stylelint_warning(severity="note"),
            stylelint_warning(line=True), stylelint_warning(column=0), stylelint_warning(column=26),
            stylelint_warning(endLine=3), stylelint_warning(endColumn=18),
        ):
            with self.subTest(warning=warning), self.assertRaises(CORE["Unavailable"]):
                self.parse("stylelint", [stylelint_file("main.css", warning), clean])
        unpaired = stylelint_warning()
        del unpaired["endLine"]
        with self.assertRaises(CORE["Unavailable"]):
            self.parse("stylelint", [stylelint_file("main.css", unpaired), clean])
        with self.assertRaises(CORE["Unavailable"]):
            self.parse("stylelint", [stylelint_file("main.css", stylelint_warning(severity="error"),
                                                   errored=False), clean])

    def test_html_clean_and_warning_only_use_reviewed_explicit_coverage(self):
        self.assertEqual(self.parse("html-validate", []), [])
        warning = html_message()
        # The stock formatter leaves out the callback even when it counts a fix.
        result = self.parse("html-validate", [html_file(f"{ROOT}/{HTML}", HTML_SOURCE, warning,
                                                      fixableWarningCount=1)])
        self.assertEqual(result[0], {
            "path": HTML, "rule": "attr-quotes", "severity": 1, "start": [1, 10], "end": [1, 11],
            "identity": CORE["digest"](json.dumps([warning["message"], None, 1]).encode()),
        })
        for overrides in ({"complete": False}, {"complete": 1}, {"proof": " "}, {"files": {}}):
            with self.subTest(overrides=overrides), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [], **overrides)

    def test_html_vue_checks_original_utf16_source_and_multiline_range(self):
        prefix = VUE_SOURCE.split("<span", 1)[0]
        message = html_message(ruleId="project/no-inline-id", severity=2, line=5, column=10,
                               offset=utf16_length(prefix), size=utf16_length('<span\r\n    id="x">'))
        result = self.parse("html-validate", [html_file("Example.vue", VUE_SOURCE, message)])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["path"], VUE)
        self.assertEqual(result[0]["severity"], 2)
        self.assertEqual(result[0]["start"], [5, 10])
        self.assertEqual(result[0]["end"], [6, 12])
        self.assertNotIn("source", result[0])
        for source in (VUE_SOURCE[prefix.index("<template>"):], VUE_SOURCE.replace("\r\n", "\n"), None):
            with self.subTest(source=source), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("Example.vue", source, message)])
        for changes in ({"offset": len(prefix)}, {"column": 9}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("Example.vue", VUE_SOURCE, {**message, **changes})])

    def test_html_rejects_bad_source_and_unresolved_positions(self):
        for source in ("<img src=y>\r\n", 42, "\ud800", None):
            with self.subTest(source=source), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("index.html", source, html_message())])
        for source in ("\ufeff" + HTML_SOURCE, HTML_SOURCE.replace("\r\n", "\r")):
            with self.subTest(source=source), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("index.html", source, html_message())],
                           texts={HTML: source})
        for changes in ({"offset": -1}, {"offset": 8}, {"offset": 9.0}, {"offset": None},
                        {"size": -1}, {"size": False}, {"size": None}, {"size": 5}, {"size": 3},
                        {"line": True}, {"line": 2}, {"column": "10"}, {"column": 0}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("index.html", HTML_SOURCE, html_message(**changes))])
        for size, end in ((0, [1, 10]), (4, [2, 1])):
            result = self.parse("html-validate", [html_file("index.html", HTML_SOURCE, html_message(size=size))])
            self.assertEqual(result[0]["end"], end)

    def test_html_rejects_parser_unknown_rule_and_bad_counts(self):
        for changes in ({"ruleId": "parser-error", "severity": 2}, {"ruleId": None},
                        {"message": "Definition for rule 'attr-quotes' was not found"},
                        {"fatal": True}, {"message": " "}, {"severity": True}, {"severity": 1.0},
                        {"severity": "error"}, {"severity": 0}):
            with self.subTest(changes=changes), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("index.html", HTML_SOURCE, html_message(**changes))])
        for counts in ({"errorCount": 1}, {"warningCount": 0}, {"warningCount": True},
                       {"fixableWarningCount": 2}, {"fixableWarningCount": -1},
                       {"fixableErrorCount": 1}, {"fixableErrorCount": False}, {"fixableErrorCount": None}):
            with self.subTest(counts=counts), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", [html_file("index.html", HTML_SOURCE, html_message(), **counts)])

    def test_html_rejects_duplicate_foreign_and_empty_records(self):
        result = html_file("index.html", HTML_SOURCE, html_message())
        cases = ([result, {**result, "filePath": f"{ROOT}/{HTML}"}],
                 [{**result, "filePath": "other.html"}], [{**result, "filePath": "/elsewhere/index.html"}],
                 [{**result, "filePath": "../web/index.html"}], [html_file("index.html", HTML_SOURCE)])
        for payload in cases:
            with self.subTest(payload=payload), self.assertRaises(CORE["Unavailable"]):
                self.parse("html-validate", payload)

    def test_both_adapters_reject_malformed_json_or_report_shape(self):
        for tool in ("stylelint", "html-validate"):
            for payload in ({}, [None], b"[", b'[{"line":1,"line":2}]', b"[]\nextra stdout"):
                with self.subTest(tool=tool, payload=payload), self.assertRaises(CORE["Unavailable"]):
                    self.parse(tool, payload)


if __name__ == "__main__":
    unittest.main()
