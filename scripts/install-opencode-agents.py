#!/usr/bin/env python3
"""Install model-free OpenCode V2 subagents from a source checkout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import runpy
import sys

from opencode_workspace_profile import AGENT_NAMESPACE, ROLE_MARKER, run_opencode, write_generated
from path_safety import is_linklike, validate_generated_shell_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent.parent
    try:
        config = Path(run_opencode("debug", "paths", "config").strip())
        target = config / "agents" / AGENT_NAMESPACE
        for directory in (config, target.parent, target):
            if is_linklike(directory) or (directory.exists() and not directory.is_dir()):
                raise ValueError(f"Expected an ordinary directory: {directory}")

        # Reuse the canonical Markdown parser and reference rewriter, without the Codex renderer.
        exporter = runpy.run_path(str(root / "scripts/export-codex-agents.py"))
        support = validate_generated_shell_path(root, "OpenCode source checkout")
        outputs = {}
        for role in exporter["parse_source_agents"](root / "agents"):
            if role.kind != "subagent":
                continue
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", role.name) or role.name != role.file_stem:
                raise ValueError(f"Unsafe or mismatched role name in {role.path}")
            path = target / f"{role.name}.md"
            if is_linklike(path) or (path.exists() and not path.is_file()):
                raise ValueError(f"Expected an ordinary agent file: {path}")
            previous = path.read_bytes() if path.exists() else None
            if previous is not None and ROLE_MARKER.encode() not in previous.splitlines():
                raise ValueError(f"Unmanaged agent file already exists: {path}")
            body = exporter["rewrite_neutral_refs"](role.body, support)
            content = "\n".join((
                "---",
                f"description: {json.dumps(role.description, ensure_ascii=False)}",
                "mode: subagent",
                "permissions:",
                "  - { action: subagent, resource: '*', effect: deny }",
                "---",
                "",
                ROLE_MARKER,
                "",
                body.lstrip("\n"),
            ))
            outputs[path] = (previous, content)

        if not outputs:
            raise ValueError("No subagent definitions found.")
        if not args.dry_run:
            for path, (previous, content) in outputs.items():
                write_generated(path, content, previous)
        action = "Would install" if args.dry_run else "Installed"
        print(f"{action} {len(outputs)} model-free OpenCode V2 subagents in {target}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"install-opencode-agents: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
