"""Normalize complete reports from lint-psscriptanalyzer.ps1."""

from pathlib import PurePosixPath, PureWindowsPath
import re


SEVERITIES = {"Information": 0, "Info": 0, "Warning": 1, "Error": 2}


def validate_identity(facts, require):
    """Validate the reviewed module and actual host on capture and snapshot load."""
    version = facts.get("version")
    require(facts.get("tool") == "psscriptanalyzer" and isinstance(version, str)
            and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,3}", version),
            "Invalid reviewed PSScriptAnalyzer version")
    host = facts.get("powershell_host")
    require(isinstance(host, dict) and set(host) == {"edition", "version"}
            and isinstance(host["version"], str)
            and ((host["edition"] == "Desktop" and re.fullmatch(r"5\.1\.[0-9]+\.[0-9]+", host["version"]))
                 or (host["edition"] == "Core" and re.fullmatch(r"7\.[0-9]+\.[0-9]+", host["version"]))),
            "Unsupported or missing reviewed PowerShell host")


def parse(report_bytes, facts, sources, *, read_json, report_path, diagnostic, require):
    """Keep every reported extent in the original source's one-based UTF-16 units."""
    validate_identity(facts, require)
    coverage = facts.get("coverage")
    require(isinstance(coverage, dict) and coverage.get("complete") is True
            and isinstance(coverage.get("proof"), str) and coverage["proof"].strip(),
            "Missing reviewed complete PSScriptAnalyzer coverage proof")
    files = coverage.get("files")
    require(isinstance(files, dict) and files and files.keys() == sources.keys(),
            "Incomplete reviewed PSScriptAnalyzer inventory")
    try:
        report = read_json(report_bytes.decode("utf-8"))
    except UnicodeDecodeError:
        require(False, "Expected a UTF-8 PSScriptAnalyzer report")
    require(isinstance(report, dict) and set(report) == {"complete", "version", "powershell_host", "files"}
            and report["complete"] is True and isinstance(report["files"], list)
            and report["version"] == facts["version"] and report["powershell_host"] == facts["powershell_host"],
            "Incomplete PSScriptAnalyzer report or mismatched host or module")

    path_type = PureWindowsPath if PureWindowsPath(facts["report_root"]).drive else PurePosixPath

    def source_path(raw):
        require(isinstance(raw, str) and path_type(raw).is_absolute(),
                "Expected an absolute PSScriptAnalyzer source path")
        return report_path(raw, facts)

    diagnostics = []
    seen = set()
    for result in report["files"]:
        require(isinstance(result, dict) and set(result) == {"path", "sha256", "diagnostics"}
                and isinstance(result["diagnostics"], list), "Malformed PSScriptAnalyzer file result")
        path = source_path(result["path"])
        require(path not in seen and path.lower().endswith((".ps1", ".psm1", ".psd1"))
                and isinstance(result["sha256"], str) and re.fullmatch(r"[0-9a-f]{64}", result["sha256"])
                and result["sha256"] == files[path] == sources[path].get("sha256"),
                "Duplicate, unsupported or changed PSScriptAnalyzer source")
        seen.add(path)
        for record in result["diagnostics"]:
            require(isinstance(record, dict)
                    and set(record) == {"ScriptPath", "RuleName", "Severity", "Message", "Extent"}
                    and isinstance(record["Severity"], str) and record["Severity"] in SEVERITIES,
                    "Malformed, parse error or unsupported PSScriptAnalyzer diagnostic")
            extent = record["Extent"]
            require(isinstance(extent, dict)
                    and set(extent) == {"File", "StartLineNumber", "StartColumnNumber", "EndLineNumber", "EndColumnNumber"}
                    and source_path(record["ScriptPath"]) == source_path(extent["File"]) == path,
                    "Missing or inconsistent PSScriptAnalyzer source extent")
            start = [extent["StartLineNumber"], extent["StartColumnNumber"]]
            end = [extent["EndLineNumber"], extent["EndColumnNumber"]]
            diagnostics.append(diagnostic(path, record["RuleName"], record["Message"],
                                          SEVERITIES[record["Severity"]], None, start, end, sources))
    require(seen == files.keys(), "PSScriptAnalyzer report omits covered files (including clean files)")
    require(type(facts.get("exit_status")) is int and facts["exit_status"] == int(bool(diagnostics)),
            "PSScriptAnalyzer collection status conflicts with diagnostics")
    return diagnostics
