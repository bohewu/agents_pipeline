#!/usr/bin/env python3
"""Capture reviewed lint evidence and compare immutable snapshots (Python 3.10+)."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
from itertools import accumulate
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import lint_ratchet_clippy
import lint_ratchet_psscriptanalyzer
import lint_ratchet_sarif
import lint_ratchet_script
import lint_ratchet_web


COMPILER_TOOLS = ("dotnet", "clippy")
WEB_TOOLS = ("stylelint", "html-validate")
SCRIPT_TOOLS = ("shellcheck", "actionlint", "psscriptanalyzer")
SEVERITIES = {"eslint": (1, 2), "stylelint": (1, 2), "html-validate": (1, 2),
              "ruff": (2,), "dotnet": (0, 1), "clippy": (1,),
              "shellcheck": (0, 1, 2), "actionlint": (2,), "psscriptanalyzer": (0, 1, 2)}
ADAPTERS = {"dotnet": lint_ratchet_sarif.parse, "clippy": lint_ratchet_clippy.parse,
            "stylelint": lint_ratchet_web.parse, "html-validate": lint_ratchet_web.parse,
            "shellcheck": lint_ratchet_script.parse, "actionlint": lint_ratchet_script.parse,
            "psscriptanalyzer": lint_ratchet_psscriptanalyzer.parse}


class Unavailable(ValueError):
    """Evidence cannot establish a comparison."""


def require(condition, reason):
    if not condition:
        raise Unavailable(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def is_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def read_json(data):
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON object key")
            result[key] = value
        return result

    def invalid_constant(_value):
        raise Unavailable("Invalid JSON number")

    try:
        return json.loads(data, object_pairs_hook=object_pairs, parse_constant=invalid_constant)
    except (ValueError, UnicodeError) as error:
        raise Unavailable("Invalid JSON evidence") from error


def relative_path(value, directory=False):
    require(nonempty(value) and "\\" not in value and ":" not in value and "\x00" not in value,
            "Expected canonical repository-relative path")
    path = PurePosixPath(value)
    require(not path.is_absolute() and ".." not in path.parts and path.as_posix() == value
            and (directory or value != "."), "Expected canonical repository-relative path")
    return path


def in_scope(path, scope):
    return PurePosixPath(path).is_relative_to(PurePosixPath(scope))


def local_path(root, name):
    path = root
    for part in relative_path(name, directory=True).parts:
        path = path / part
        require(not path.is_symlink(), "Symlink paths cannot establish source identity")
    require(path.resolve().is_relative_to(root), "Path escapes repository")
    return path


def ordinary(exit_status=None):
    if not integer(exit_status):
        return {"status": "unavailable", "exit_status": None}
    return {"status": "pass" if exit_status == 0 else "fail", "exit_status": exit_status}


def findings_exit_status(tool):
    return 2 if tool == "stylelint" else 1


def reviewed_compilation(facts, prepared):
    compilation = facts.get("compilation")
    require(isinstance(compilation, dict) and (
            (prepared and set(compilation) == {"unit"}) or
            (set(compilation) == {"complete", "proof", "unit"}
             and compilation["complete"] is True and nonempty(compilation["proof"]))),
            "Missing reviewed complete compilation proof")
    unit = compilation["unit"]
    require(isinstance(unit, dict), "Missing reviewed compilation unit")
    dotnet = facts["tool"] == "dotnet"
    strings = ("project", "target_framework", "configuration", "platform") if dotnet else (
        "manifest", "package", "target_name", "target_triple", "profile")
    lists = () if dotnet else ("target_kind", "features")
    require(set(unit) == set(strings + lists)
            and all(nonempty(unit[name]) and "\x00" not in unit[name] for name in strings),
            "Invalid reviewed compilation unit identity")
    manifest = unit["project" if dotnet else "manifest"]
    path = relative_path(manifest)
    require(in_scope(manifest, facts["scope"])
            and (path.suffix == ".csproj" if dotnet else path.name == "Cargo.toml"),
            "Invalid scoped compilation project or manifest")
    for name in lists:
        values = unit[name]
        require(isinstance(values, list) and all(nonempty(value) and "\x00" not in value for value in values)
                and len(set(values)) == len(values), "Invalid reviewed compilation unit list")
    if not dotnet:
        require(bool(unit["target_kind"]) and unit["features"] == sorted(unit["features"]),
                "Invalid target kind or noncanonical compilation features")
    return {"unit": unit} if prepared else compilation


def reviewed_facts(facts, *, prepared=False):
    require(isinstance(facts, dict), "Expected reviewed evidence object")
    for name in ("repository", "version"):
        require(nonempty(facts.get(name)), f"Missing reviewed {name}")
    require(nonempty(facts.get("tool")) and facts["tool"] in SEVERITIES, "Unsupported lint tool")
    command = facts.get("command")
    require(isinstance(command, list) and command and all(nonempty(arg) for arg in command),
            "Missing reviewed command argv")
    for name in ("working_directory", "scope"):
        relative_path(facts.get(name), directory=True)
    for name in ("configuration_sha256", "dependencies_sha256", "environment_sha256"):
        require(is_digest(facts.get(name)), f"Missing or invalid reviewed {name}")
    max_warnings = facts.get("max_warnings", -1)
    require(integer(max_warnings, -1) and (facts["tool"] in ("eslint", *WEB_TOOLS) or max_warnings == -1),
            "Invalid effective warning limit")
    coverage = facts.get("coverage")
    require(isinstance(coverage, dict) and coverage.get("complete") is True
            and nonempty(coverage.get("proof")), "Missing reviewed complete coverage proof")
    files = coverage.get("files")
    absent = coverage.get("absent", [])
    require(isinstance(files, dict) and isinstance(absent, list), "Missing covered source inventory")
    for name in files:
        relative_path(name)
        require(in_scope(name, facts["scope"]) and is_digest(files[name]), "Invalid covered source")
    for name in absent:
        relative_path(name)
        require(in_scope(name, facts["scope"]) and name not in files, "Invalid absent source")
    require(len(set(absent)) == len(absent), "Duplicate absent sources")
    report_root = facts.get("report_root")
    require(nonempty(report_root), "Missing actual report repository root")
    windows = bool(PureWindowsPath(report_root).drive)
    root = PureWindowsPath(report_root) if windows else PurePosixPath(report_root)
    require(root.is_absolute() and ".." not in root.parts, "Invalid report repository root")
    if windows:
        names = [name.casefold() for name in [*files, *absent]]
        require(len(set(names)) == len(names), "Ambiguous Windows source paths")
    # Persist only the reviewed inputs used by this contract.
    reviewed = {"repository": facts["repository"], "tool": facts["tool"], "version": facts["version"],
            "command": command, "working_directory": facts["working_directory"], "scope": facts["scope"],
            "configuration_sha256": facts["configuration_sha256"], "dependencies_sha256": facts["dependencies_sha256"],
            "environment_sha256": facts["environment_sha256"], "max_warnings": max_warnings,
            "report_root": report_root, "coverage": {"complete": True, "proof": coverage["proof"],
                                                      "files": files, "absent": sorted(absent)}}
    if not prepared:
        require(is_digest(facts.get("report_sha256")), "Missing or invalid reviewed report_sha256")
        require(integer(facts.get("exit_status")) and facts["exit_status"] in (0, findings_exit_status(facts["tool"])),
                "Unsupported lint exit status")
        if facts["tool"] in COMPILER_TOOLS:
            require(facts["exit_status"] == 0, "Compiler lint check did not complete successfully")
        reviewed.update(report_sha256=facts["report_sha256"], exit_status=facts["exit_status"])
    if facts["tool"] in COMPILER_TOOLS:
        reviewed["compilation"] = reviewed_compilation(facts, prepared)
    if facts["tool"] == "psscriptanalyzer":
        lint_ratchet_psscriptanalyzer.validate_identity(facts, require)
        reviewed["powershell_host"] = facts["powershell_host"]
    return reviewed


def reviewed_paths(names):
    require(isinstance(names, list) and all(nonempty(name) for name in names)
            and len(set(names)) == len(names), "Expected a list of unique reviewed paths")
    return names


def file_hashes(root, names, scope=None):
    files = {}
    for name in reviewed_paths(names):
        path = local_path(root, name)
        require(scope is None or in_scope(name, scope), "Covered source outside reviewed scope")
        require(path.is_file(), "Reviewed input is missing or not a regular file")
        files[name] = digest(path.read_bytes())
    return files


def live_inputs(root, path):
    """Hash the reviewed selection and identities without inferring either from a report."""
    inputs = read_json(path.read_bytes())
    require(isinstance(inputs, dict), "Expected reviewed inputs")
    require(inputs.get("report_root", str(root)) == str(root), "Report root differs from actual checkout")
    inputs["report_root"] = str(root)
    relative_path(inputs.get("scope"), directory=True)
    coverage = inputs.get("coverage")
    require(isinstance(coverage, dict) and set(coverage) <= {"complete", "proof", "files", "planned"},
            "Invalid reviewed coverage")
    files = file_hashes(root, coverage.get("files"), inputs["scope"])
    planned = reviewed_paths(coverage.get("planned", []))
    coverage.update(files=files, absent=sorted(set(planned) - files.keys()))

    identities = inputs.get("identity_inputs")
    require(isinstance(identities, dict) and set(identities) == {"configuration", "dependencies", "environment"},
            "Missing or invalid reviewed identity inputs")
    for name, identity in identities.items():
        require(isinstance(identity, dict) and set(identity) == {"files", "values"}
                and isinstance(identity["values"], dict) and all(nonempty(key) for key in identity["values"])
                and (identity["files"] or identity["values"]), f"Missing or invalid {name} inputs")
        content = {"files": file_hashes(root, identity["files"]), "values": identity["values"]}
        inputs[name + "_sha256"] = digest(json.dumps(content, sort_keys=True, separators=(",", ":"),
                                                    allow_nan=False).encode())
    return inputs


def report_path(raw, facts):
    """Resolve only against the reviewed report root/cwd and explicit covered paths."""
    require(nonempty(raw) and "\x00" not in raw, "Missing report source path")
    report_root = facts["report_root"]
    windows = bool(PureWindowsPath(report_root).drive)
    path_type = PureWindowsPath if windows else PurePosixPath
    root = path_type(report_root)
    path = path_type(raw)
    require(".." not in path.parts, "Report path contains unresolved traversal")
    if not path.is_absolute():
        require(not path.anchor and (windows or "\\" not in raw), "Ambiguous relative report path")
        path = root / facts["working_directory"] / path
    require(path.is_relative_to(root), "Report path escapes repository")
    relative = path.relative_to(root).as_posix()
    relative_path(relative)
    files = facts["coverage"]["files"]
    if windows:
        matches = [name for name in files if name.casefold() == relative.casefold()]
        require(len(matches) == 1, "Report path has no unambiguous covered source")
        return matches[0]
    require(relative in files, "Report path has no covered source")
    return relative


def source_evidence(root, facts):
    sources = {}
    for name, expected in sorted(facts["coverage"]["files"].items()):
        path = local_path(root, name)
        require(path.is_file(), "Covered source is missing or not a regular file")
        content = path.read_bytes()
        require(digest(content) == expected, "Covered source changed since reviewed lint inputs")
        try:
            source = content.decode("utf-8-sig")
        except UnicodeError as error:
            raise Unavailable("Unsupported source encoding") from error
        # Ruff, Clippy and ShellCheck count code points. actionlint counts UTF-8 bytes.
        utf16 = facts["tool"] in ("eslint", "dotnet", "psscriptanalyzer", *WEB_TOOLS)
        separator = r"\r\n|[\n\r]"
        if facts["tool"] == "eslint":
            separator = r"\r\n|[\n\r\u2028\u2029]"
        elif facts["tool"] == "dotnet":
            separator = r"\r\n|[\n\r\u0085\u2028\u2029]"
        lines = []
        columns = {}
        for row, line in enumerate(re.split(separator, source), 1):
            encoded = line.encode("utf-8")
            length = len(line)
            if utf16:
                length = len(line.encode("utf-16-le")) // 2
            elif facts["tool"] == "actionlint":
                length = len(encoded)
                if not line.isascii():
                    # One-based starts and the position just beyond the last character.
                    columns[row] = list(accumulate((len(ch.encode("utf-8")) for ch in line), initial=1))
            lines.append([digest(encoded), length])
        sources[name] = {"sha256": expected, "lines": lines}
        if facts["tool"] == "actionlint":
            sources[name]["utf8_columns"] = columns
    return sources


def position(value, source):
    lines = source["lines"]
    require(isinstance(value, list) and len(value) == 2 and all(integer(n, 1) for n in value)
            and value[0] <= len(lines) and value[1] <= lines[value[0] - 1][1] + 1,
            "Unresolved diagnostic source position")
    return value


def diagnostic(path, rule, message, severity, identifier, start, end, sources):
    require(nonempty(rule) and nonempty(message), "Unidentified or parser diagnostic")
    require(identifier is None or nonempty(identifier), "Invalid diagnostic identifier")
    start = position(start, sources[path])
    if end is not None:
        end = position(end, sources[path])
        require(end >= start, "Invalid diagnostic source range")
    identity = digest(json.dumps([message, identifier, severity], ensure_ascii=True).encode("utf-8"))
    return {"path": path, "rule": rule, "identity": identity, "severity": severity, "start": start, "end": end}


def eslint_diagnostics(report, facts, sources):
    diagnostics = []
    covered = set()
    for result in report:
        require(isinstance(result, dict), "Malformed ESLint file result")
        path = report_path(result.get("filePath"), facts)
        require(path not in covered, "Duplicate ESLint file result")
        covered.add(path)
        messages = result.get("messages")
        require(isinstance(messages, list), "Missing ESLint messages")
        counts = Counter()
        fixable = Counter()
        for message in messages:
            require(isinstance(message, dict) and message.get("fatal", False) is False,
                    "Fatal or malformed ESLint diagnostic")
            severity = message.get("severity")
            require(integer(severity, 1) and severity in (1, 2), "Invalid ESLint severity")
            counts[severity] += 1
            if "fix" in message:
                require(isinstance(message["fix"], dict), "Malformed ESLint fix evidence")
                fixable[severity] += 1
            end = None
            if "endLine" in message or "endColumn" in message:
                end = [message.get("endLine"), message.get("endColumn")]
            diagnostics.append(diagnostic(path, message.get("ruleId"), message.get("message"), severity,
                                          message.get("messageId"), [message.get("line"), message.get("column")],
                                          end, sources))
        expected = {"errorCount": counts[2], "warningCount": counts[1], "fatalErrorCount": 0,
                    "fixableErrorCount": fixable[2], "fixableWarningCount": fixable[1]}
        for name, count in expected.items():
            require(integer(result.get(name)) and result[name] == count, "Inconsistent ESLint diagnostic counts")
    require(covered == set(sources), "ESLint report omits reviewed covered files (including clean files)")
    return diagnostics


def ruff_diagnostics(report, facts, sources):
    diagnostics = []
    for message in report:
        require(isinstance(message, dict), "Malformed Ruff diagnostic")
        rule = message.get("code")
        require(nonempty(rule) and re.fullmatch(r"[A-Z]+[0-9]+", rule) is not None
                and rule not in ("E902", "E999") and message.get("cell") is None
                and not str(message.get("message", "")).lower().startswith("syntaxerror"),
                "Unsupported, notebook, I/O or parser Ruff diagnostic")
        path = report_path(message.get("filename"), facts)
        start = message.get("location")
        end = message.get("end_location")
        require(isinstance(start, dict) and isinstance(end, dict), "Missing Ruff source range")
        diagnostics.append(diagnostic(path, rule, message.get("message"), 2, None,
                                      [start.get("row"), start.get("column")],
                                      [end.get("row"), end.get("column")], sources))
    return diagnostics


def check_exit_status(facts, diagnostics):
    if facts["tool"] in SCRIPT_TOOLS:
        require(facts["exit_status"] == int(bool(diagnostics)), "Lint exit status conflicts with structured diagnostics")
        return
    if facts["tool"] in COMPILER_TOOLS:
        require(facts["exit_status"] == 0, "Compiler lint check did not complete successfully")
        return
    if facts["tool"] == "eslint":
        require(all(item["rule"] != "vue/no-parsing-error" for item in diagnostics),
                "ESLint reported a Vue template parse error")
    errors = sum(item["severity"] == 2 for item in diagnostics)
    warnings = len(diagnostics) - errors
    limit = facts["max_warnings"]
    failed = errors > 0 or (limit >= 0 and warnings > limit)
    expected = findings_exit_status(facts["tool"]) if failed else 0
    require(facts["exit_status"] == expected, "Lint exit status conflicts with structured diagnostics")


def check_checkout(root, facts):
    for directory in (facts["scope"], facts["working_directory"]):
        require(local_path(root, directory).is_dir(), "Missing reviewed scope or working directory")
    if facts["tool"] in COMPILER_TOOLS:
        unit = facts["compilation"]["unit"]
        unit_path = unit["project"] if facts["tool"] == "dotnet" else unit["manifest"]
        require(local_path(root, unit_path).is_file(), "Missing reviewed compilation project or manifest")
    for name in facts["coverage"]["absent"]:
        try:
            local_path(root, name).stat()
        except FileNotFoundError:
            continue
        raise Unavailable("Claimed absent source exists")


def capture(root, facts, report_bytes):
    require(isinstance(facts, dict), "Expected reviewed evidence object")
    facts = reviewed_facts({"report_root": str(root), **facts})
    check_checkout(root, facts)
    require(digest(report_bytes) == facts["report_sha256"], "Report bytes do not match reviewed command output")
    sources = source_evidence(root, facts)
    if facts["tool"] in ADAPTERS:
        parse = ADAPTERS[facts["tool"]]
        diagnostics = parse(report_bytes, facts, sources, read_json=read_json,
                            report_path=report_path, diagnostic=diagnostic, require=require)
        if facts["tool"] == "actionlint":
            for source in sources.values():
                del source["utf8_columns"]
    else:
        report = read_json(report_bytes)
        require(isinstance(report, list), "Expected complete structured lint report array")
        parse = eslint_diagnostics if facts["tool"] == "eslint" else ruff_diagnostics
        diagnostics = parse(report, facts, sources)
    check_exit_status(facts, diagnostics)
    diagnostics.sort(key=lambda item: (item["path"], item["rule"], item["identity"], item["start"], item["end"] or []))
    return {"snapshot_version": 1, "facts": facts, "sources": sources, "diagnostics": diagnostics}


def load_immutable(path, expected):
    require(is_digest(expected), "Invalid evidence SHA-256 reference")
    data = path.read_bytes()
    require(digest(data) == expected, "Evidence bytes do not match immutable reference")
    return read_json(data)


def load_snapshot(path, expected):
    snapshot = load_immutable(path, expected)
    require(isinstance(snapshot, dict) and type(snapshot.get("snapshot_version")) is int
            and snapshot["snapshot_version"] == 1, "Unsupported snapshot format")
    facts = reviewed_facts(snapshot.get("facts"))
    sources = snapshot.get("sources")
    files = facts["coverage"]["files"]
    require(isinstance(sources, dict) and set(sources) == set(files), "Incomplete snapshot source inventory")
    for name, source in sources.items():
        require(isinstance(source, dict) and source.get("sha256") == files[name]
                and isinstance(source.get("lines"), list) and source["lines"], "Invalid snapshot source evidence")
        for line in source["lines"]:
            require(isinstance(line, list) and len(line) == 2 and is_digest(line[0]) and integer(line[1]),
                    "Invalid snapshot line evidence")
    diagnostics = snapshot.get("diagnostics")
    require(isinstance(diagnostics, list), "Missing snapshot diagnostics")
    for item in diagnostics:
        require(isinstance(item, dict) and nonempty(item.get("path")) and item["path"] in sources
                and nonempty(item.get("rule")) and is_digest(item.get("identity"))
                and integer(item.get("severity")) and item["severity"] in SEVERITIES[facts["tool"]],
                "Invalid snapshot diagnostic")
        position(item.get("start"), sources[item["path"]])
        if item.get("end") is not None:
            position(item["end"], sources[item["path"]])
            require(item["end"] >= item["start"], "Invalid snapshot diagnostic range")
    check_exit_status(facts, diagnostics)
    return {"facts": facts, "sources": sources, "diagnostics": diagnostics}


def unique_map(before, after):
    """Map unchanged lines only where their hash or immediate context is unique on both sides."""
    def unique(values):
        counts = Counter(values)
        return {value: i for i, value in enumerate(values, 1) if counts[value] == 1}

    previous = [line[0] for line in before]
    current = [line[0] for line in after]
    old_positions = unique(previous)
    new_positions = unique(current)
    mapping = {index: new_positions[key] for key, index in old_positions.items() if key in new_positions}

    def contexts(lines):
        padded = [None, *lines, None]
        return [tuple(padded[i:i + 3]) for i in range(len(lines))]

    old_contexts = unique(contexts(previous))
    new_contexts = unique(contexts(current))
    mapped_current = set(mapping.values())
    for key, index in old_contexts.items():
        if key in new_contexts and index not in mapping and new_contexts[key] not in mapped_current:
            mapping[index] = new_contexts[key]
    return mapping


def occurrence(item, mapping=None):
    start = item["start"]
    end = item.get("end")
    if mapping is None:
        return (tuple(start), tuple(end) if end is not None else None)
    last = end[0] if end is not None else start[0]
    mapped = mapping.get(start[0])
    if mapped is None or any(mapping.get(row) != mapped + row - start[0] for row in range(start[0], last + 1)):
        return None
    return ((mapped, start[1]), (mapped + last - start[0], end[1]) if end is not None else None)


def grouped(snapshot):
    groups = defaultdict(list)
    for item in snapshot["diagnostics"]:
        groups[(item["path"], item["rule"], item["identity"])].append(item)
    return groups


def result_shell(baseline, current):
    return {"comparison": "unavailable", "comparable": False,
            "ordinary_lint": {"baseline": ordinary(baseline["facts"]["exit_status"]) if baseline else ordinary(),
                              "current": ordinary(current["facts"]["exit_status"]) if current else ordinary()},
            "counts": dict.fromkeys(("existing", "introduced", "resolved", "unknown"), 0),
            "findings": [], "evidence_limitations": []}


def add_finding(result, classification, before=None, after=None):
    result["counts"][classification] += 1
    result["findings"].append({"classification": classification, "baseline": before, "current": after})


def identity_differences(old, new):
    identity = ("repository", "tool", "version", "command", "working_directory", "scope",
                "configuration_sha256", "dependencies_sha256", "environment_sha256", "max_warnings")
    differences = [name for name in identity if old[name] != new[name]]
    if old.get("compilation", {}).get("unit") != new.get("compilation", {}).get("unit"):
        differences.append("compilation.unit")
    if old.get("powershell_host") != new.get("powershell_host"):
        differences.append("powershell_host")
    return differences


def require_equivalent(saved, live):
    differences = identity_differences(saved, live)
    if saved["report_root"] != live["report_root"]:
        differences.append("report_root")
    for name in ("files", "absent"):
        if saved["coverage"][name] != live["coverage"][name]:
            differences.append("coverage." + name)
    require(not differences, "Changed lint inputs: " + ", ".join(differences))


def compare(baseline, current):
    result = result_shell(baseline, current)
    old, new = baseline["facts"], current["facts"]
    differences = identity_differences(old, new)
    old_sources, new_sources = baseline["sources"], current["sources"]
    removed = set(old_sources) - set(new_sources)
    added = set(new_sources) - set(old_sources)
    if differences:
        result["evidence_limitations"].append("Incompatible reviewed identity: " + ", ".join(differences))
    unproven = (removed - set(new["coverage"]["absent"])) | (added - set(old["coverage"]["absent"]))
    if unproven:
        result["evidence_limitations"].append("Changed coverage without proof of source absence: " + ", ".join(sorted(unproven)))
    if differences or unproven:
        for item in baseline["diagnostics"]:
            add_finding(result, "unknown", before=item)
        for item in current["diagnostics"]:
            add_finding(result, "unknown", after=item)
        return result

    mappings = {}
    for path in set(old_sources) & set(new_sources):
        before, after = old_sources[path], new_sources[path]
        if before["sha256"] == after["sha256"]:
            require(before["lines"] == after["lines"], "Inconsistent line evidence for unchanged file")
            mappings[path] = None
        else:
            mappings[path] = unique_map(before["lines"], after["lines"])

    before_groups, after_groups = grouped(baseline), grouped(current)
    for key in sorted(before_groups.keys() | after_groups.keys()):
        path = key[0]
        before, after = before_groups[key], after_groups[key]
        if path in removed or path in added:
            # An added and removed path may be a rename. There is no reviewed cross-file mapping.
            for item in before:
                add_finding(result, "unknown" if added else "resolved", before=item)
            for item in after:
                add_finding(result, "unknown" if removed else "introduced", after=item)
            continue
        mapping = mappings[path]
        available = defaultdict(list)
        for item in after:
            available[occurrence(item)].append(item)
        unmatched_before = []
        for item in before:
            location = occurrence(item, mapping)
            if location is not None and available[location]:
                add_finding(result, "existing", item, available[location].pop())
            else:
                unmatched_before.append(item)
        unmatched_after = [item for items in available.values() for item in items]
        ambiguous = bool(unmatched_before and unmatched_after and
                         any(occurrence(item, mapping) is None for item in unmatched_before))
        for item in unmatched_before:
            add_finding(result, "unknown" if ambiguous else "resolved", before=item)
        for item in unmatched_after:
            add_finding(result, "unknown" if ambiguous else "introduced", after=item)
    if result["counts"]["unknown"]:
        result["evidence_limitations"].append("Unproven source occurrence or rename mapping")
    else:
        result["comparable"] = True
        result["comparison"] = "fail" if result["counts"]["introduced"] else "pass"
    return result


def comparison_summary(result):
    """Select display fields from the existing comparison output."""
    require(isinstance(result, dict), "Expected comparison JSON object")
    lint = result.get("ordinary_lint")
    require(isinstance(lint, dict) and set(lint) == {"baseline", "current"},
            "Missing comparison ordinary lint evidence")
    for verdict in lint.values():
        require(isinstance(verdict, dict), "Invalid ordinary lint evidence")
        status = verdict.get("exit_status")
        require((status is None or integer(status)) and verdict == ordinary(status),
                "Inconsistent ordinary lint verdict")

    counts = result.get("counts")
    require(isinstance(counts, dict) and set(counts) == {"existing", "introduced", "resolved", "unknown"}
            and all(integer(count) for count in counts.values()), "Invalid comparison counts")
    limitations = result.get("evidence_limitations")
    require(isinstance(limitations, list) and all(nonempty(reason) for reason in limitations),
            "Invalid comparison evidence limitations")
    comparable = result.get("comparable")
    comparison = result.get("comparison")
    require(type(comparable) is bool, "Invalid comparison comparability")
    if comparable:
        require(comparison == ("fail" if counts["introduced"] else "pass") and not counts["unknown"]
                and not limitations and all(verdict["exit_status"] is not None for verdict in lint.values()),
                "Inconsistent comparable result")
    else:
        require(comparison == "unavailable" and limitations, "Missing unavailable comparison limitation")

    findings = result.get("findings")
    require(isinstance(findings, list), "Missing comparison findings")
    tally = Counter()
    priority = {"introduced": [], "unknown": []}
    current_count = 0
    for finding in findings:
        require(isinstance(finding, dict) and {"classification", "baseline", "current"} <= finding.keys(),
                "Invalid comparison finding")
        classification = finding["classification"]
        require(isinstance(classification, str) and classification in counts, "Invalid finding classification")
        sides = tuple(side for side in ("baseline", "current") if finding[side] is not None)
        allowed = {"existing": [("baseline", "current")], "introduced": [("current",)],
                   "resolved": [("baseline",)], "unknown": [("baseline",), ("current",)]}
        require(sides in allowed[classification], "Inconsistent finding sides")
        for side in sides:
            item = finding[side]
            require(isinstance(item, dict) and nonempty(item.get("rule"))
                    and integer(item.get("severity")) and item["severity"] in (0, 1, 2)
                    and isinstance(item.get("start"), list) and len(item["start"]) == 2
                    and all(integer(n, 1) for n in item["start"])
                    and lint[side]["exit_status"] is not None, "Invalid finding point")
            relative_path(item.get("path"))
            if classification in priority and len(priority[classification]) < 10:
                point = {name: item[name] for name in ("path", "rule", "start", "severity")}
                priority[classification].append({"classification": classification, "side": side, **point})
        current_count += "current" in sides
        tally[classification] += 1
    require(all(tally[name] == count for name, count in counts.items()), "Inconsistent comparison finding counts")
    return {"ordinary_lint": lint["current"], "comparison": comparison, "comparable": comparable,
            "counts": counts if comparable else None,
            "observed_counts": None if comparable else ({name: count for name, count in counts.items() if count} or None),
            "findings_count": current_count if comparable else None,
            "priority_findings": priority["introduced"] + priority["unknown"],
            "omitted_findings": {name: counts[name] - len(points) for name, points in priority.items()},
            "evidence_limitations": limitations}, current_count


def summary(args):
    require(nonempty(args.module) and nonempty(args.tool), "Missing reviewed module or tool")
    require(args.reason is None or nonempty(args.reason), "Expected a nonempty reviewed reason")
    require(args.exit_status is None or integer(args.exit_status), "Invalid ordinary lint exit status")
    require(args.findings_count is None or integer(args.findings_count), "Invalid ordinary findings count")
    if args.state in ("stale", "skipped"):
        require(args.reason and args.comparison is None and args.exit_status is None and args.findings_count is None,
                "Stale or skipped evidence requires a reason and cannot supply current results")

    result = {"ordinary_lint": ordinary(args.exit_status),
              "comparison": "unavailable" if args.policy == "ratchet" else "not_requested",
              "comparable": False, "counts": None, "observed_counts": None, "findings_count": args.findings_count,
              "priority_findings": [], "omitted_findings": {"introduced": 0, "unknown": 0},
              "evidence_limitations": []}
    if args.comparison is not None:
        result, current_count = comparison_summary(read_json(args.comparison.read_bytes()))
        require(args.state != "unavailable" or not result["comparable"],
                "Unavailable evidence cannot contain a comparable result")
        if args.exit_status is not None:
            require(result["ordinary_lint"]["exit_status"] is None, "Comparison already supplies ordinary lint verdict")
            result["ordinary_lint"] = ordinary(args.exit_status)
        if args.findings_count is not None:
            require(not result["comparable"] and args.findings_count >= current_count,
                    "Reviewed findings count duplicates or conflicts with comparison evidence")
            result["findings_count"] = args.findings_count
    if args.state in ("fresh", "reused"):
        require(result["ordinary_lint"]["exit_status"] is not None, "Fresh or reused evidence requires actual ordinary lint verdict")
    if args.state == "unavailable":
        require(args.reason or result["evidence_limitations"], "Unavailable evidence requires a reviewed reason or actual limitation")
    if args.reason:
        result["evidence_limitations"].append(args.reason)
    if args.policy == "ratchet" and not result["comparable"]:
        result["evidence_limitations"].append("Ratchet unverified: no comparison evidence supplied" if args.comparison is None
                                              else "Ratchet comparison is unverified")
    return {"module": args.module, "tool": args.tool, "policy": args.policy, "state": args.state, **result}


def print_result(result):
    print(json.dumps(result, indent=2, sort_keys=True))


def seal(path, evidence):
    data = (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with path.open("xb") as file:
        file.write(data)
    return digest(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    prepare_parser = commands.add_parser("prepare", help="Seal reviewed lint inputs before the command")
    capture_parser = commands.add_parser("capture", help="Capture reviewed complete output and source fingerprints")
    reuse_parser = commands.add_parser("reuse", help="Check current evidence against freshly reviewed inputs")
    for command in (prepare_parser, capture_parser, reuse_parser):
        command.add_argument("--root", type=Path, default=Path.cwd(), help="Checkout containing the reviewed sources")
        command.add_argument("--inputs", type=Path, required=command is not capture_parser,
                             help="Independently reviewed selection and effective identity inputs JSON")
    prepare_parser.add_argument("--output", type=Path, required=True, help="New prepared facts (exclusive creation)")
    source = capture_parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--facts", type=Path, help="Reviewed command, identity and coverage JSON")
    source.add_argument("--prepared", type=Path, help="Sealed pre-command facts")
    capture_parser.add_argument("--prepared-sha256", help="SHA-256 from prepare output")
    capture_parser.add_argument("--exit-status", type=int, help="Actual lint exit status")
    capture_parser.add_argument("--report", type=Path, required=True, help="Unmodified structured report from the reviewed command")
    capture_parser.add_argument("--output", type=Path, required=True, help="New snapshot (exclusive creation)")
    reuse_parser.add_argument("--snapshot", type=Path, required=True, help="Current snapshot from this run")
    reuse_parser.add_argument("--snapshot-sha256", required=True, help="SHA-256 from capture output")
    compare_parser = commands.add_parser("compare", help="Compare two captured snapshots without modifying either")
    for side in ("baseline", "current"):
        compare_parser.add_argument("--" + side, type=Path, required=True)
        compare_parser.add_argument("--" + side + "-sha256", required=True, help="SHA-256 from capture output")
    summary_parser = commands.add_parser("summary", help="Summarize reviewed lint evidence without running a check")
    summary_parser.add_argument("--module", required=True)
    summary_parser.add_argument("--tool", required=True)
    summary_parser.add_argument("--policy", choices=("strict", "observe", "ratchet"), required=True)
    summary_parser.add_argument("--state", choices=("fresh", "reused", "stale", "skipped", "unavailable"), required=True)
    summary_parser.add_argument("--comparison", type=Path, help="Existing compare JSON")
    summary_parser.add_argument("--exit-status", type=int, help="Actual ordinary lint exit status when not supplied by comparison")
    summary_parser.add_argument("--findings-count", type=int, help="Reviewed ordinary findings count when not supplied by comparison")
    summary_parser.add_argument("--reason", help="Reviewed evidence limitation or reason")
    args = parser.parse_args()
    if args.operation == "summary":
        try:
            print_result(summary(args))
            return 0
        except (ValueError, OSError, RuntimeError) as error:
            print_result({"status": "unavailable", "evidence_limitations": [
                str(error) if isinstance(error, Unavailable) else "Cannot read comparison evidence"]})
            return 2
    if args.operation != "compare":
        lint = ordinary(getattr(args, "exit_status", None))
        try:
            if args.operation == "capture" and args.facts:
                require(args.inputs is None and args.prepared_sha256 is None and args.exit_status is None,
                        "Cannot combine --facts with prepared capture options")
                facts = read_json(args.facts.read_bytes())
                if isinstance(facts, dict):
                    lint = ordinary(facts.get("exit_status"))
            root = args.root.resolve()
            require(root.is_dir(), "Expected repository directory")
            if args.operation in ("prepare", "reuse"):
                live = reviewed_facts(live_inputs(root, args.inputs), prepared=True)
                check_checkout(root, live)
                if args.operation == "prepare":
                    print_result({"status": "prepared", "prepared": str(args.output), "sha256": seal(args.output, live)})
                else:
                    saved = load_snapshot(args.snapshot, args.snapshot_sha256)["facts"]
                    require_equivalent(saved, live)
                    print_result({"status": "reusable", "snapshot": str(args.snapshot), "sha256": args.snapshot_sha256,
                                  "ordinary_lint": ordinary(saved["exit_status"]),
                                  "equivalence": "Verified snapshot, matching command and identities, checkout, "
                                                 "full covered file hashes and verified absences"})
                return 0

            report = args.report.read_bytes()
            if args.prepared:
                require(args.inputs and args.prepared_sha256 and args.exit_status is not None,
                        "Prepared capture requires --inputs, --prepared-sha256 and --exit-status")
                prepared = load_immutable(args.prepared, args.prepared_sha256)
                require(prepared == reviewed_facts(prepared, prepared=True), "Invalid prepared evidence")
                facts = live_inputs(root, args.inputs)
                facts.update(report_sha256=digest(report), exit_status=args.exit_status)
            snapshot = capture(root, facts, report)
            if args.prepared:
                require_equivalent(prepared, snapshot["facts"])
            print_result({"status": "captured", "snapshot": str(args.output), "sha256": seal(args.output, snapshot),
                          "ordinary_lint": lint})
            return 0
        except (ValueError, OSError, RuntimeError) as error:
            print_result({"status": "unavailable", "ordinary_lint": lint,
                          "evidence_limitations": [str(error) if isinstance(error, Unavailable) else "Cannot read or create lint evidence"]})
            return 2

    snapshots = {}
    limitations = []
    for side in ("baseline", "current"):
        try:
            snapshots[side] = load_snapshot(getattr(args, side), getattr(args, side + "_sha256"))
        except (Unavailable, OSError, RuntimeError) as error:
            snapshots[side] = None
            reason = str(error) if isinstance(error, Unavailable) else "Cannot read snapshot evidence"
            limitations.append(f"{side}: {reason}")
    try:
        result = compare(**snapshots) if not limitations else result_shell(**snapshots)
    except Unavailable as error:
        result = result_shell(**snapshots)
        limitations.append(str(error))
    if limitations:
        result["evidence_limitations"] = limitations
        for side in ("baseline", "current"):
            if snapshots[side]:
                for item in snapshots[side]["diagnostics"]:
                    add_finding(result, "unknown", before=item if side == "baseline" else None,
                                after=item if side == "current" else None)
    print_result(result)
    return {"pass": 0, "fail": 1, "unavailable": 2}[result["comparison"]]


if __name__ == "__main__":
    sys.exit(main())
