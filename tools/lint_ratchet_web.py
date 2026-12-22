"""Normalize reviewed Stylelint and HTML-Validate JSON reports."""

from bisect import bisect_right
from collections import Counter
import hashlib


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _rule_id(value):
    return _text(value) and all(not char.isspace() and ord(char) >= 32 for char in value)


def _stylelint_file(result, path, sources, diagnostic, require):
    require(result.keys() <= {"source", "ignored", "autofixed", "errored", "deprecations",
                              "invalidOptionWarnings", "parseErrors", "warnings"}
            and result.get("ignored", False) is False and result.get("autofixed", False) is False,
            "Ignored, autofixed or unsupported Stylelint file result")
    require(result.get("parseErrors") == [] and result.get("invalidOptionWarnings") == [],
            "Malformed, parser or configuration errors in Stylelint file result")
    deprecations = result.get("deprecations")
    require(isinstance(deprecations, list) and all(
        isinstance(item, dict) and item.keys() <= {"text", "reference"} and _text(item.get("text"))
        and ("reference" not in item or _text(item["reference"]))
        for item in deprecations
    ), "Malformed Stylelint deprecations")
    warnings = result.get("warnings")
    require(isinstance(warnings, list), "Missing Stylelint warnings")
    diagnostics = []
    for warning in warnings:
        require(isinstance(warning, dict)
                and warning.keys() <= {"line", "column", "endLine", "endColumn", "rule",
                                       "severity", "text", "fix", "url"},
                "Malformed or unsupported Stylelint warning")
        rule = warning.get("rule")
        message = warning.get("text")
        require(_rule_id(rule) and rule != "CssSyntaxError" and _text(message)
                and not message.startswith("Unknown rule ") and not message.endswith(" (CssSyntaxError)"),
                "Unknown rule, parser error or unidentified Stylelint warning")
        severity = warning.get("severity")
        require(severity in ("warning", "error"), "Invalid Stylelint severity")
        start = [warning.get("line"), warning.get("column")]
        end = None
        if "endLine" in warning or "endColumn" in warning:
            end = [warning.get("endLine"), warning.get("endColumn")]
        diagnostics.append(diagnostic(path, rule, message, 2 if severity == "error" else 1,
                                      None, start, end, sources))
    require(result.get("errored") is any(item["severity"] == 2 for item in diagnostics),
            "Inconsistent Stylelint errored flag")
    return diagnostics


def _html_line_offsets(source, expected_digest, require):
    require(isinstance(source, str) and not source.startswith("\ufeff")
            and "\r" not in source.replace("\r\n", ""),
            "HTML-Validate needs original UTF-8 report source with unambiguous line breaks")
    try:
        actual_digest = hashlib.sha256(source.encode("utf-8")).hexdigest()
    except UnicodeEncodeError:
        require(False, "HTML-Validate report source is not valid UTF-8 text")
    require(actual_digest == expected_digest, "HTML-Validate report source differs from reviewed source")

    # HTML-Validate advances the line on LF and counts CRLF as two UTF-16 units.
    # The final entry is one unit past EOF.
    offsets = [0]
    for line in source.split("\n"):
        offsets.append(offsets[-1] + len(line.encode("utf-16-le")) // 2 + 1)
    return offsets


def _html_position(offset, line_offsets):
    line = bisect_right(line_offsets, offset)
    return [line, offset - line_offsets[line - 1] + 1]


def _html_file(result, path, expected_digest, sources, diagnostic, require):
    require(result.keys() <= {"filePath", "source", "messages", "errorCount", "warningCount",
                              "fixableErrorCount", "fixableWarningCount"},
            "Unsupported HTML-Validate file result")
    messages = result.get("messages")
    require(isinstance(messages, list) and bool(messages), "Expected HTML-Validate findings for reported file")
    line_offsets = _html_line_offsets(result.get("source"), expected_digest, require)
    counts = Counter()
    diagnostics = []
    for message in messages:
        require(isinstance(message, dict)
                and message.keys() <= {"ruleId", "message", "severity", "offset", "line", "column",
                                       "size", "selector", "related", "ruleUrl", "context", "suggestions"},
                "Malformed or unsupported HTML-Validate diagnostic")
        rule = message.get("ruleId")
        text = message.get("message")
        require(_rule_id(rule) and rule != "parser-error" and _text(text)
                and not text.startswith("Definition for rule '"),
                "Unknown rule, parser error or unidentified HTML-Validate diagnostic")
        severity = message.get("severity")
        require(type(severity) is int and severity in (1, 2), "Invalid HTML-Validate severity")
        offset, size = message.get("offset"), message.get("size")
        require(type(offset) is int and type(size) is int and offset >= 0 and size >= 0
                and offset + size < line_offsets[-1], "Unresolved HTML-Validate offset or size")
        start = [message.get("line"), message.get("column")]
        require(all(type(value) is int for value in start) and start == _html_position(offset, line_offsets),
                "HTML-Validate line or column conflicts with source offset")
        end = _html_position(offset + size, line_offsets)
        diagnostics.append(diagnostic(path, rule, text, severity, None, start, end, sources))
        counts[severity] += 1

    # JSON.stringify omits the fix callbacks. Only the aggregate bounds are visible.
    for severity, label in ((2, "Error"), (1, "Warning")):
        count = result.get(label.lower() + "Count")
        fixable = result.get("fixable" + label + "Count")
        require(type(count) is int and count == counts[severity]
                and type(fixable) is int and 0 <= fixable <= count,
                "Inconsistent HTML-Validate diagnostic counts")
    return diagnostics


def parse(report_bytes, facts, sources, *, read_json, report_path, diagnostic, require):
    """Use shared evidence for reviewed file coverage and diagnostic normalization."""
    tool = facts.get("tool")
    require(tool in ("stylelint", "html-validate"), "Unsupported web lint tool")
    coverage = facts.get("coverage")
    require(isinstance(coverage, dict) and coverage.get("complete") is True and _text(coverage.get("proof")),
            "Missing reviewed complete web lint coverage proof")
    files = coverage.get("files")
    require(isinstance(files, dict) and files.keys() == sources.keys(), "Incomplete reviewed web lint inventory")
    report = read_json(report_bytes)
    require(isinstance(report, list), "Expected web lint report array")

    stylelint = tool == "stylelint"
    path_key = "source" if stylelint else "filePath"
    diagnostics = []
    seen = set()
    for result in report:
        require(isinstance(result, dict), "Malformed web lint file result")
        path = report_path(result.get(path_key), facts)
        require(path not in seen, "Duplicate web lint file result")
        seen.add(path)
        if stylelint:
            diagnostics.extend(_stylelint_file(result, path, sources, diagnostic, require))
        else:
            diagnostics.extend(_html_file(result, path, files[path], sources, diagnostic, require))
    # For HTML-Validate, the reviewed explicit invocation proves coverage of
    # files with no findings, which the formatter omits.
    if stylelint:
        require(seen == files.keys(), "Stylelint report omits reviewed covered files (including clean files)")
    return diagnostics
