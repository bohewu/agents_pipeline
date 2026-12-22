"""Normalize reviewed ShellCheck JSON1 and actionlint JSON reports."""


SHELLCHECK_SEVERITIES = {"error": 2, "warning": 1, "info": 0, "style": 0}
# Unknown target shell or an ash script analyzed as dash.
SHELLCHECK_INCOMPLETE = {2148, 2187}
# Direct rules in actionlint 1.7.12. Parser and nested-linter diagnostics
# cannot establish complete analysis at a trustworthy workflow location.
ACTIONLINT_RULES = {
    "action", "credentials", "deprecated-commands", "env-var", "events",
    "expression", "glob", "id", "if-cond", "job-needs", "matrix",
    "permissions", "runner-label", "shell-name", "workflow-call",
}


def _shellcheck_finding(item, facts, sources, report_path, diagnostic, require):
    require(isinstance(item, dict)
            and item.keys() <= {"file", "line", "column", "endLine", "endColumn",
                                "level", "code", "message", "fix"},
            "Malformed or unsupported ShellCheck comment")
    code = item.get("code")
    # The SC1000 series includes parser failures and unfollowed sources.
    require(type(code) is int and code >= 2000 and code not in SHELLCHECK_INCOMPLETE,
            "Unidentified ShellCheck rule or incomplete shell analysis")
    level = item.get("level")
    require(isinstance(level, str) and level in SHELLCHECK_SEVERITIES, "Invalid ShellCheck severity")
    fix = item.get("fix")
    require(fix is None or (isinstance(fix, dict) and fix.keys() == {"replacements"}
                            and isinstance(fix["replacements"], list)
                            and all(isinstance(replacement, dict) for replacement in fix["replacements"])),
            "Malformed ShellCheck fix metadata")
    raw_path = item.get("file")
    require(raw_path not in ("-", "<stdin>"), "ShellCheck comment has no file input")
    path = report_path(raw_path, facts)
    # JSON1 reports original code-point columns, counting a tab as one.
    return diagnostic(path, f"SC{code}", item.get("message"), SHELLCHECK_SEVERITIES[level],
                      None, [item.get("line"), item.get("column")],
                      [item.get("endLine"), item.get("endColumn")], sources)


def _actionlint_finding(item, facts, sources, report_path, diagnostic, require):
    require(isinstance(item, dict)
            and item.keys() <= {"filepath", "line", "column", "kind", "message", "snippet", "end_column"},
            "Malformed or unsupported actionlint finding")
    rule = item.get("kind")
    require(isinstance(rule, str) and rule in ACTIONLINT_RULES,
            "Unknown actionlint rule, workflow syntax error or nested-linter finding")
    require("snippet" not in item or isinstance(item["snippet"], str), "Malformed actionlint snippet")
    require("end_column" not in item or (type(item["end_column"]) is int and item["end_column"] >= 1),
            "Malformed actionlint display end column")
    raw_path = item.get("filepath")
    require(raw_path not in ("-", "<stdin>"), "actionlint finding has no file input")
    path = report_path(raw_path, facts)
    # end_column is derived from the display underline, so only use the point.
    finding = diagnostic(path, rule, item.get("message"), 2, None,
                         [item.get("line"), item.get("column")], None, sources)
    row, column = finding["start"]
    # The core checks byte-length bounds and supplies extra boundaries only
    # for non-ASCII rows. Every in-bounds column on an ASCII row is valid.
    columns = sources[path]["utf8_columns"]
    if row in columns:
        require(isinstance(columns[row], list) and column in columns[row],
                "actionlint column is not on a UTF-8 source boundary")
    return finding


def parse(report_bytes, facts, sources, *, read_json, report_path, diagnostic, require):
    """Parse direct reports; clean inputs are established by reviewed coverage."""
    tool = facts.get("tool")
    require(tool in ("shellcheck", "actionlint"), "Unsupported script lint tool")
    coverage = facts.get("coverage")
    require(isinstance(coverage, dict) and coverage.get("complete") is True,
            "Missing reviewed complete script lint coverage")
    proof = coverage.get("proof")
    require(isinstance(proof, str) and bool(proof.strip()), "Missing reviewed script lint coverage proof")
    files = coverage.get("files")
    require(isinstance(files, dict) and files and files.keys() == sources.keys(),
            "Incomplete reviewed script lint source inventory")

    report = read_json(report_bytes)
    if tool == "shellcheck":
        require(isinstance(report, dict) and report.keys() == {"comments"}
                and isinstance(report["comments"], list), "Expected ShellCheck JSON1 comments object")
        return [_shellcheck_finding(item, facts, sources, report_path, diagnostic, require)
                for item in report["comments"]]
    require(isinstance(report, list), "Expected actionlint JSON findings array")
    require(all(isinstance(source.get("utf8_columns"), dict) for source in sources.values()),
            "Missing capture-time actionlint UTF-8 column evidence")
    return [_actionlint_finding(item, facts, sources, report_path, diagnostic, require) for item in report]
