#!/usr/bin/env python3
"""Capture reviewed ESLint/Ruff evidence and compare immutable snapshots (Python 3.10+)."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import sys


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


def reviewed_facts(facts):
    require(isinstance(facts, dict), "Expected reviewed evidence object")
    for name in ("repository", "version"):
        require(nonempty(facts.get(name)), f"Missing reviewed {name}")
    require(facts.get("tool") in ("eslint", "ruff"), "Unsupported lint tool")
    command = facts.get("command")
    require(isinstance(command, list) and command and all(nonempty(arg) for arg in command),
            "Missing reviewed command argv")
    for name in ("working_directory", "scope"):
        relative_path(facts.get(name), directory=True)
    for name in ("configuration_sha256", "dependencies_sha256", "environment_sha256", "report_sha256"):
        require(is_digest(facts.get(name)), f"Missing or invalid reviewed {name}")
    require(integer(facts.get("exit_status")) and facts["exit_status"] in (0, 1),
            "Unsupported lint exit status")
    max_warnings = facts.get("max_warnings", -1)
    require(integer(max_warnings, -1) and (facts["tool"] == "eslint" or max_warnings == -1),
            "Invalid effective ESLint warning limit")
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
    return {"repository": facts["repository"], "tool": facts["tool"], "version": facts["version"],
            "command": command, "working_directory": facts["working_directory"], "scope": facts["scope"],
            "configuration_sha256": facts["configuration_sha256"], "dependencies_sha256": facts["dependencies_sha256"],
            "environment_sha256": facts["environment_sha256"], "report_sha256": facts["report_sha256"],
            "exit_status": facts["exit_status"], "max_warnings": max_warnings,
            "report_root": report_root, "coverage": {"complete": True, "proof": coverage["proof"],
                                                      "files": files, "absent": sorted(absent)}}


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
        # ESLint positions use UTF-16 code units; Ruff positions use Unicode characters.
        eslint = facts["tool"] == "eslint"
        separator = r"\r\n|[\n\r\u2028\u2029]" if eslint else r"\r\n|[\n\r]"
        lines = re.split(separator, source)
        sources[name] = {"sha256": expected, "lines": [
            [digest(line.encode("utf-8")), len(line.encode("utf-16-le")) // 2 if eslint else len(line)]
            for line in lines]}
    for name in facts["coverage"]["absent"]:
        require(not local_path(root, name).exists(), "Claimed absent source exists")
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
    errors = sum(item["severity"] == 2 for item in diagnostics)
    warnings = len(diagnostics) - errors
    limit = facts["max_warnings"]
    expected = int(errors > 0 or (limit >= 0 and warnings > limit))
    require(facts["exit_status"] == expected, "Lint exit status conflicts with structured diagnostics")


def capture(root, facts, report_bytes):
    require(isinstance(facts, dict), "Expected reviewed evidence object")
    facts = reviewed_facts({"report_root": str(root), **facts})
    for directory in (facts["scope"], facts["working_directory"]):
        require(local_path(root, directory).is_dir(), "Missing reviewed scope or working directory")
    require(digest(report_bytes) == facts["report_sha256"], "Report bytes do not match reviewed command output")
    report = read_json(report_bytes)
    require(isinstance(report, list), "Expected complete structured lint report array")
    sources = source_evidence(root, facts)
    parse = eslint_diagnostics if facts["tool"] == "eslint" else ruff_diagnostics
    diagnostics = parse(report, facts, sources)
    check_exit_status(facts, diagnostics)
    diagnostics.sort(key=lambda item: (item["path"], item["rule"], item["identity"], item["start"], item["end"] or []))
    return {"snapshot_version": 1, "facts": facts, "sources": sources, "diagnostics": diagnostics}


def load_snapshot(path, expected):
    require(is_digest(expected), "Invalid snapshot SHA-256 reference")
    data = path.read_bytes()
    require(digest(data) == expected, "Snapshot bytes do not match immutable reference")
    snapshot = read_json(data)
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
                and integer(item.get("severity"), 1) and item["severity"] in (1, 2)
                and (facts["tool"] == "eslint" or item["severity"] == 2), "Invalid snapshot diagnostic")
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


def compare(baseline, current):
    result = result_shell(baseline, current)
    old, new = baseline["facts"], current["facts"]
    identity = ("repository", "tool", "version", "command", "working_directory", "scope",
                "configuration_sha256", "dependencies_sha256", "environment_sha256", "max_warnings")
    differences = [name for name in identity if old[name] != new[name]]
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


def print_result(result):
    print(json.dumps(result, indent=2, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    capture_parser = commands.add_parser("capture", help="Capture reviewed complete output and source fingerprints")
    capture_parser.add_argument("--root", type=Path, default=Path.cwd(), help="Checkout containing the reviewed sources")
    capture_parser.add_argument("--facts", type=Path, required=True, help="Reviewed command, identity and coverage JSON")
    capture_parser.add_argument("--report", type=Path, required=True, help="Unmodified structured stdout from the reviewed command")
    capture_parser.add_argument("--output", type=Path, required=True, help="New snapshot (exclusive creation)")
    compare_parser = commands.add_parser("compare", help="Compare two captured snapshots without modifying either")
    for side in ("baseline", "current"):
        compare_parser.add_argument("--" + side, type=Path, required=True)
        compare_parser.add_argument("--" + side + "-sha256", required=True, help="SHA-256 from capture output")
    args = parser.parse_args()
    if args.operation == "capture":
        lint = ordinary()
        try:
            facts = read_json(args.facts.read_bytes())
            if isinstance(facts, dict):
                lint = ordinary(facts.get("exit_status"))
            root = args.root.resolve()
            require(root.is_dir(), "Expected repository directory")
            snapshot = capture(root, facts, args.report.read_bytes())
            data = (json.dumps(snapshot, indent=2, sort_keys=True) + "\n").encode("utf-8")
            with args.output.open("xb") as file:
                file.write(data)
            print_result({"status": "captured", "snapshot": str(args.output), "sha256": digest(data), "ordinary_lint": lint})
            return 0
        except (Unavailable, OSError, RuntimeError, UnicodeError) as error:
            print_result({"status": "unavailable", "ordinary_lint": lint,
                          "evidence_limitations": [str(error) if isinstance(error, Unavailable) else "Cannot read or create capture evidence"]})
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
