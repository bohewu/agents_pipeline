"""Normalize warnings from reviewed single-unit Cargo Clippy JSON Lines evidence."""

from io import BytesIO
from pathlib import PurePosixPath
import re


def _text(value):
    return isinstance(value, str) and bool(value.strip()) and "\x00" not in value


def _explicit_package_name(package_id):
    # Cargo IDs are opaque except for these explicitly named forms. In particular,
    # a URL's last path component need not be the package name.
    named = re.fullmatch(r"([\w-]+) [0-9]\S* \(.+\)", package_id)
    source, separator, fragment = package_id.rpartition("#")
    if named is None and separator and "://" in source:
        named = re.fullmatch(r"([\w-]+)@[^@\s]+", fragment)
    return named.group(1) if named else None


def _warning(message, facts, sources, report_path, diagnostic, require):
    require(isinstance(message, dict) and message.get("level") == "warning",
            "Unsupported or failing Cargo compiler diagnostic")
    code = message.get("code")
    require(isinstance(code, dict) and _text(code.get("code")), "Unidentified Cargo compiler warning")
    children = message.get("children", [])
    require(isinstance(children, list) and all(
        isinstance(child, dict) and child.get("level") in ("note", "help") and child.get("children", []) == []
        for child in children
    ), "Unsupported Cargo compiler subdiagnostic")
    spans = message.get("spans")
    require(isinstance(spans, list) and all(
        isinstance(span, dict) and type(span.get("is_primary")) is bool for span in spans
    ), "Malformed Cargo diagnostic spans")
    primary = [span for span in spans if span["is_primary"]]
    require(len(primary) == 1 and primary[0].get("expansion") is None,
            "Cargo diagnostic needs one supported primary span")
    span = primary[0]
    path = report_path(span.get("file_name"), facts)
    return diagnostic(path, code["code"], message.get("message"), 1, None,
                      [span.get("line_start"), span.get("column_start")],
                      [span.get("line_end"), span.get("column_end")], sources)


def parse(report_bytes, facts, sources, *, read_json, report_path, diagnostic, require):
    """Parse Cargo stdout; the reviewed compilation proof covers cache use and input coverage."""
    unit = facts["compilation"]["unit"]
    manifest_facts = {**facts, "coverage": {"files": {unit["manifest"]: ""}}}
    diagnostics = []
    artifact_identity = None
    message_identity = None
    dependency_ids = set()
    finished = False
    for line in BytesIO(report_bytes):
        require(not finished, "Cargo build-finished record is not final")
        try:
            record = read_json(line)
        except RecursionError:
            require(False, "Cargo record exceeds JSON nesting limits")
        require(isinstance(record, dict), "Expected a Cargo JSON record")
        reason = record.get("reason")
        require(reason == "compiler-message" or "message" not in record, "Unexpected Cargo diagnostic payload")
        if reason == "build-finished":
            require(record.get("success") is True, "Cargo build did not complete successfully")
            finished = True
            continue

        require(reason in ("compiler-message", "compiler-artifact", "build-script-executed"),
                "Unsupported Cargo record reason")
        require("success" not in record, "Unexpected Cargo completion evidence")
        package_id = record.get("package_id")
        require(_text(package_id), "Missing Cargo package ID")
        if reason == "build-script-executed":
            dependency_ids.add(package_id)
            continue

        manifest = record.get("manifest_path")
        target = record.get("target")
        require(_text(manifest) and ".." not in PurePosixPath(manifest.replace("\\", "/")).parts,
                "Invalid Cargo manifest path")
        require(isinstance(target, dict) and _text(target.get("name")) and _text(target.get("src_path")),
                "Missing Cargo target identity")
        kind = target.get("kind")
        require(isinstance(kind, list) and kind and all(_text(name) for name in kind),
                "Invalid Cargo target kind")
        if reason == "compiler-artifact":
            features = record.get("features")
            require(isinstance(features, list) and all(_text(name) for name in features)
                    and len(set(features)) == len(features) and type(record.get("fresh")) is bool,
                    "Malformed Cargo artifact evidence")
            try:
                report_path(manifest, manifest_facts)
            except ValueError:
                # Other manifests may emit dependency artifacts. The reviewed
                # unit must still have its own artifact and no foreign diagnostics.
                dependency_ids.add(package_id)
                continue
            require(artifact_identity is None, "Multiple Cargo artifacts for the reviewed manifest")
            require(sorted(features) == unit["features"], "Cargo artifact features differ from the reviewed unit")
        else:
            report_path(manifest, manifest_facts)

        package_name = _explicit_package_name(package_id)
        require(package_name is None or package_name == unit["package"],
                "Cargo package name differs from the reviewed unit")
        require(target["name"] == unit["target_name"] and kind == unit["target_kind"],
                "Cargo target differs from the reviewed unit")
        identity = (package_id, report_path(target["src_path"], facts))
        if reason == "compiler-artifact":
            artifact_identity = identity
        else:
            require(message_identity is None or identity == message_identity,
                    "Cargo compiler messages span multiple compilation units")
            message_identity = identity
            diagnostics.append(_warning(record.get("message"), facts, sources, report_path, diagnostic, require))

    require(finished, "Missing final Cargo build-finished record")
    require(artifact_identity is not None, "Missing Cargo artifact for the reviewed unit")
    require(artifact_identity[0] not in dependency_ids, "Conflicting Cargo records for the reviewed package")
    require(message_identity is None or message_identity == artifact_identity,
            "Cargo compiler messages do not match the reviewed artifact")
    return diagnostics
