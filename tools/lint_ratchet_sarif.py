"""Normalize complete, reviewed Roslyn SARIF 2.1 evidence."""

from pathlib import PurePosixPath, PureWindowsPath
import re
from urllib.parse import unquote, urlsplit


# These warning/note IDs can mean an analyzer or source generator did not run.
FAILED_RULES = {"AD0001", "AD0002", "CS8032", "CS8033", "CS8034", "CS8784", "CS8785", "CS9057"}


def text(value):
    return isinstance(value, str) and bool(value.strip())


def rule_id(value):
    return text(value) and all(not char.isspace() and ord(char) >= 32 for char in value)


def local_uri_path(uri, windows, require):
    """Decode only unambiguous local paths and file URI references."""
    require(text(uri) and not uri.startswith((" ", "//", "\\\\"))
            and not any(ord(char) < 32 for char in uri)
            and "?" not in uri and "#" not in uri, "Invalid SARIF artifact URI")
    require(not re.search(r"%(?![0-9a-fA-F]{2})|%2[fF]|%5[cC]", uri),
            "Malformed or ambiguous SARIF URI escaping")
    if windows and re.match(r"^[A-Za-z]:", uri):
        path = uri
    else:
        try:
            parts = urlsplit(uri)
        except ValueError:
            require(False, "Invalid SARIF artifact URI")
        require(parts.scheme in ("", "file") and
                (not parts.netloc or (parts.scheme == "file" and parts.netloc.lower() == "localhost")),
                "Remote or unsupported SARIF artifact URI")
        path = parts.path
        if parts.scheme == "file":
            require(path.startswith("/"), "Relative SARIF file URI")
            if windows:
                require(re.match(r"^/[A-Za-z]:/", path), "Invalid Windows SARIF file URI")
                path = path[1:]
    try:
        path = unquote(path, errors="strict")
    except UnicodeError:
        require(False, "Invalid SARIF URI encoding")
    path_type = PureWindowsPath if windows else PurePosixPath
    parsed = path_type(path)
    require(text(path) and not any(ord(char) < 32 for char in path)
            and not path.startswith(("//", "\\\\"))
            and (windows or "\\" not in path) and ".." not in parsed.parts,
            "Ambiguous or traversing SARIF artifact path")
    require(not parsed.anchor or parsed.is_absolute(), "Ambiguous rooted SARIF artifact path")
    return path


def artifact_resolver(run, facts, report_path, require):
    bases = run.get("originalUriBaseIds", {})
    artifacts = run.get("artifacts", [])
    require(isinstance(bases, dict) and all(text(key) and isinstance(value, dict)
                                           for key, value in bases.items()), "Malformed SARIF URI bases")
    require(isinstance(artifacts, list) and all(isinstance(item, dict) for item in artifacts),
            "Malformed SARIF artifacts")
    windows = bool(PureWindowsPath(facts["report_root"]).drive)
    path_type = PureWindowsPath if windows else PurePosixPath

    def direct_path(location, active=()):
        path = local_uri_path(location.get("uri"), windows, require)
        if "uriBaseId" in location:
            base_id = location["uriBaseId"]
            require(text(base_id) and base_id in bases and base_id not in active
                    and not path_type(path).anchor, "Unknown, cyclic or conflicting SARIF URI base")
            base_location = bases[base_id]
            require("index" not in base_location, "Unsupported SARIF URI base index")
            base = direct_path(base_location, (*active, base_id))
            require(path_type(base).is_absolute() and base.endswith(("/", "\\")),
                    "SARIF URI base must identify an absolute directory")
            path = base + path
        return path

    def resolve(location):
        require(isinstance(location, dict), "Missing SARIF artifact location")
        require("uri" in location or "index" in location, "Missing SARIF artifact path")
        require("uriBaseId" not in location or "uri" in location, "Unresolved SARIF artifact URI base")
        direct = report_path(direct_path(location), facts) if "uri" in location else None
        if "index" in location:
            index = location["index"]
            require(type(index) is int and 0 <= index < len(artifacts), "Unresolved SARIF artifact index")
            indexed = artifacts[index].get("location")
            require(isinstance(indexed, dict) and "index" not in indexed,
                    "Missing or ambiguous indexed SARIF artifact location")
            path = report_path(direct_path(indexed), facts)
            require(direct is None or direct == path, "Conflicting SARIF artifact URI and index")
            return path
        return direct

    return resolve


def parse(report_bytes, facts, sources, *, read_json, report_path, diagnostic, require):
    """Use the common capture contract for covered paths and UTF-16 source positions."""
    compilation = facts.get("compilation")
    require(facts.get("tool") == "dotnet" and isinstance(compilation, dict)
            and compilation.get("complete") is True and text(compilation.get("proof"))
            and isinstance(compilation.get("unit"), dict)
            and type(facts.get("exit_status")) is int and facts["exit_status"] == 0,
            "Missing reviewed successful .NET compilation")
    report = read_json(report_bytes)
    require(isinstance(report, dict) and report.get("version") == "2.1.0"
            and report.get("inlineExternalProperties", []) == [], "Unsupported or incomplete SARIF report")
    runs = report.get("runs")
    require(isinstance(runs, list) and len(runs) == 1 and isinstance(runs[0], dict),
            "Expected exactly one reviewed SARIF compilation run")
    run = runs[0]
    require(run.get("externalPropertyFileReferences", {}) == {}
            and run.get("columnKind", "utf16CodeUnits") == "utf16CodeUnits",
            "External SARIF evidence or unsupported source column convention")
    tool = run.get("tool")
    driver = tool.get("driver") if isinstance(tool, dict) else None
    name = driver.get("name") if isinstance(driver, dict) else None
    require(text(name) and (name == "Microsoft.CodeAnalysis.CSharp"
                            or re.fullmatch(r"Microsoft \(R\) Visual C#[ -]\S.*", name)),
            "Expected Roslyn C# SARIF driver")
    if "invocations" in run:
        invocations = run["invocations"]
        require(isinstance(invocations, list) and len(invocations) == 1
                and isinstance(invocations[0], dict), "Ambiguous SARIF compiler invocation evidence")
        invocation = invocations[0]
        exit_code = invocation.get("exitCode", 0)
        require(invocation.get("executionSuccessful") is True and type(exit_code) is int and exit_code == 0
                and invocation.get("toolExecutionNotifications", []) == []
                and invocation.get("toolConfigurationNotifications", []) == [],
                "Unsuccessful or unproven SARIF compiler invocation")

    rules = driver.get("rules", [])
    require(isinstance(rules, list), "Malformed SARIF driver rules")
    indexed_rules = {}
    for item in rules:
        require(isinstance(item, dict) and rule_id(item.get("id")) and item["id"] not in indexed_rules,
                "Missing or ambiguous SARIF rule ID")
        indexed_rules[item["id"]] = item

    results = run.get("results")
    require(isinstance(results, list), "Missing complete SARIF results")
    resolve_artifact = artifact_resolver(run, facts, report_path, require)
    diagnostics = []
    for result in results:
        require(isinstance(result, dict) and result.get("kind", "fail") == "fail"
                and "rule" not in result and "baselineState" not in result
                and result.get("suppressions", []) == [], "Unsupported SARIF diagnostic evidence")
        rule = result.get("ruleId")
        if "ruleId" in result:
            require(rule_id(rule), "Invalid SARIF result rule ID")
        if "ruleIndex" in result:
            index = result["ruleIndex"]
            require(type(index) is int and 0 <= index < len(rules), "Unresolved SARIF rule index")
            indexed = rules[index]["id"]
            require(rule is None or rule == indexed, "Conflicting SARIF rule ID and index")
            rule = indexed
        require(rule_id(rule) and (not rules or rule in indexed_rules) and rule not in FAILED_RULES,
                "Unresolved SARIF rule or failed analyzer or source generator")
        configuration = indexed_rules.get(rule, {}).get("defaultConfiguration", {})
        require(isinstance(configuration, dict), "Malformed SARIF default rule configuration")
        level = result.get("level", configuration.get("level", "warning"))
        require(level in ("note", "warning"), "Compiler failure or unsupported SARIF severity")

        locations = result.get("locations")
        require(isinstance(locations, list) and len(locations) == 1 and isinstance(locations[0], dict),
                "Missing or ambiguous SARIF source location")
        physical = locations[0].get("physicalLocation")
        require(isinstance(physical, dict) and "address" not in physical, "Unsupported SARIF source location")
        path = resolve_artifact(physical.get("artifactLocation"))
        require(path in sources, "Unproven SARIF source evidence")
        region = physical.get("region")
        require(isinstance(region, dict)
                and not any(key in region for key in ("charOffset", "charLength", "byteOffset", "byteLength")),
                "Unsupported SARIF source region")
        start = [region.get("startLine"), region.get("startColumn")]
        end = None
        if "endLine" in region or "endColumn" in region:
            end = [region.get("endLine", start[0]), region.get("endColumn")]
        message = result.get("message")
        require(isinstance(message, dict), "Missing SARIF diagnostic message")
        diagnostics.append(diagnostic(path, rule, message.get("text"), 0 if level == "note" else 1,
                                      message.get("id"), start, end, sources))
    return diagnostics
