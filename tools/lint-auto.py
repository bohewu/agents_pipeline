#!/usr/bin/env python3
"""Locate lint evidence and advise on bootstrap without running project code."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import sys

LOCKS = {
    "pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "package-lock.json": "npm",
    "npm-shrinkwrap.json": "npm", "bun.lock": "bun", "bun.lockb": "bun",
}
OTHER_LOCKS = ("uv.lock", "poetry.lock", "Pipfile.lock", "pdm.lock", "requirements.lock",
               "Cargo.lock", "packages.lock.json")
CI = (".github/workflows/*.yml", ".github/workflows/*.yaml", ".gitlab-ci.yml",
      ".circleci/config.yml", "azure-pipelines.yml", "Jenkinsfile")
TASKS = ("Makefile", "GNUmakefile", "Taskfile.yml", "Taskfile.yaml", "justfile", "Justfile")
DEFAULTS = {
    "javascript": "ESLint", "typescript": "ESLint", "vue": "ESLint", "react": "ESLint",
    "python": "Ruff", "dotnet": ".NET analyzers", "rust": "Clippy", "go": "golangci-lint",
    "powershell": "PSScriptAnalyzer", "shell": "ShellCheck", "actions": "actionlint",
}
# These names point to files to inspect. A manifest alone does not enable a tool.
HINTS = {
    "eslint": ("eslint.config.*", ".eslintrc*", "package.json"),
    "biome": ("biome.json", "biome.jsonc"),
    "ruff": ("ruff.toml", ".ruff.toml", "pyproject.toml"),
    "pylint": (".pylintrc", "pylintrc", "pyproject.toml", "setup.cfg"),
    "dotnet": ("*.csproj", "*.fsproj", "*.vbproj", "Directory.Build.props", ".editorconfig"),
    "cargo": ("Cargo.toml", "clippy.toml", ".clippy.toml"),
    "golangci-lint": (".golangci.*",),
    "clang-tidy": (".clang-tidy",),
    "shellcheck": (".shellcheckrc", "shellcheckrc"),
    "pwsh": ("*ScriptAnalyzerSettings.psd1",),
    "actionlint": (".github/actionlint.yaml", ".github/actionlint.yml"),
}


def inside(path: Path, root: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root)
    except (OSError, RuntimeError):
        return False


def inspect_module(folder: Path, root: Path) -> dict:
    def files(patterns):
        return sorted({file.relative_to(folder).as_posix()
                       for pattern in patterns for file in folder.glob(pattern)
                       if inside(file, root) and file.is_file()})

    layer = {"instructions": files(["AGENTS.md"]), "ci": files(CI), "tasks": files(TASKS)}
    layer["lockfiles"] = files([*LOCKS, *OTHER_LOCKS])
    managers = sorted({LOCKS[name] for name in layer["lockfiles"] if name in LOCKS})
    if files(["package.json"]):
        layer["package"] = "package.json"
        try:
            package = json.loads((folder / "package.json").read_text(encoding="utf-8-sig"))
            if not isinstance(package, dict) or not isinstance(package.get("scripts", {}), dict):
                raise ValueError
            layer["scripts"] = sorted(name for name, body in package.get("scripts", {}).items()
                                      if (name == "lint" or name.startswith("lint:"))
                                      and isinstance(body, str) and body.strip())
            if "eslintConfig" in package:
                layer["eslintConfig"] = True
            if "packageManager" in package:
                manager = str(package["packageManager"]).split("@")[0]
                if manager in LOCKS.values():
                    if managers and managers != [manager]:
                        layer["warning"] = "Check packageManager against lockfiles"
                    managers = [manager]
                else:
                    layer["warning"] = "Check unrecognized packageManager"
        except (ValueError, OSError):
            layer["warning"] = "Cannot read package.json"
    if managers:
        layer["package_managers"] = managers
    if len(managers) > 1:
        layer["warning"] = "Conflicting lockfiles"
    hints = {tool: matches for tool, patterns in HINTS.items() if (matches := files(patterns))}
    if hints:
        layer["inspect"] = hints
    tools = set(hints).union(managers)
    # Report local and PATH candidates separately. Neither proves tool readiness.
    if tools:
        layer["on_path"] = sorted(tool for tool in tools if shutil.which(tool))
    local = files([f"{directory}/{tool}{extension}" for tool in HINTS
                   for directory in ("node_modules/.bin", ".venv/bin", ".venv/Scripts")
                   for extension in ("", ".exe", ".cmd")])
    if local:
        layer["local"] = local
    return {key: value for key, value in layer.items() if value or key in ("on_path", "scripts")}


def bootstrap(facts: dict, folders: list[Path], root: Path, layers: dict) -> dict:
    """Evaluate one reviewed handoff. Discovery alone cannot establish authority."""
    state = facts.get("state")
    intent = facts.get("intent", "inspect")
    if state == "ready":
        return {"action": "reuse"}
    if state not in ("absent", "missing"):
        return {"action": "inspect", "reason": "Confirm the module's lint setup"}

    def has_ref(value):
        return isinstance(value, str) and bool(value.strip())

    install = has_ref(facts.get("install_ref"))
    scoped = [layers[folder.relative_to(root).as_posix()] for folder in folders]
    if state == "absent":
        stack = facts.get("stack")
        tool = DEFAULTS.get(stack) if isinstance(stack, str) else None
        if not tool:
            return {"action": "inspect", "reason": "Confirm a compatible project tool"}
        for layer in scoped:
            hints = layer.get("inspect", {})
            if tool == "ESLint" and (layer.get("warning") or layer.get("scripts")
                                     or layer.get("eslintConfig") or "biome" in hints
                                     or set(hints.get("eslint", [])) - {"package.json"}):
                return {"action": "inspect", "reason": "Resolve existing web project evidence"}
            if tool == "Ruff" and (set(hints.get("ruff", [])) - {"pyproject.toml"}
                                   or set(hints.get("pylint", [])) - {"pyproject.toml", "setup.cfg"}):
                return {"action": "inspect", "reason": "Resolve existing Python project evidence"}
        auth = facts.get("validation_infrastructure")
        if (intent in ("scaffold", "adopt") and isinstance(auth, dict)
                and auth.get("authorized") is True and has_ref(auth.get("source_ref"))
                and (auth.get("source") == "explicit_user"
                     or (intent == "scaffold" and auth.get("source") == "existing_contract"))):
            return {"action": "setup", "tool": tool, "install_ref_present": install}
        return {"action": "propose", "tool": tool}

    # A declared check is never replaced by a default. The worker has to verify
    # the actual declaration, locked resolution and safe restore command.
    if intent not in ("implement", "scaffold", "adopt") or not install:
        return {"action": "unavailable", "reason": "No authorized restore in this handoff"}
    name = facts.get("lockfile")
    if not has_ref(name):
        return {"action": "unavailable", "reason": "No reviewed lockfile"}
    relative = Path(name)
    lock = root / relative
    if (relative.anchor or ".." in relative.parts or lock.parent not in folders
            or lock.name not in (*LOCKS, *OTHER_LOCKS)
            or not inside(lock, root) or lock.is_symlink() or not lock.is_file()):
        return {"action": "unavailable", "reason": "Expected a lockfile in this module or its workspace"}
    if lock.name in LOCKS:
        for folder, layer in zip(folders, scoped):
            managers = layer.get("package_managers", [])
            locks = [path for path in layer.get("lockfiles", []) if path in LOCKS]
            if (layer.get("warning") or (managers and managers != [LOCKS[lock.name]])
                    or (locks and (folder != lock.parent or locks != [lock.name]))):
                return {"action": "unavailable", "reason": "Resolve package manager evidence"}
            if folder == lock.parent:
                break
    return {"action": "restore", "lockfile": relative.as_posix()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Target repository root")
    parser.add_argument("--bootstrap-json", type=json.loads, default=argparse.SUPPRESS,
                        help="Reviewed inputs for one module, as described in LINT_AUTO.md")
    parser.add_argument("paths", nargs="+", type=Path, help="Relative task paths, including removed files")
    args = parser.parse_args()
    if hasattr(args, "bootstrap_json") and (not isinstance(args.bootstrap_json, dict) or len(args.paths) != 1):
        parser.error("Expected one bootstrap object and one module path")
    root = args.root.resolve()
    if not root.is_dir():
        parser.error("Expected a repository directory")
    layers = {}
    targets = {}
    result = {"platform": sys.platform, "targets": targets}
    for path in args.paths:
        target = root / path
        if path.anchor or ".." in path.parts or not inside(target, root):
            parser.error(f"Expected a path inside the repository: {path}")
        folder = target if target.is_dir() else target.parent
        ancestry = []
        folders = []
        while True:
            folders.append(folder)
            name = folder.relative_to(root).as_posix()
            if name not in layers:
                layers[name] = inspect_module(folder, root)
            if layers[name]:
                ancestry.append(name)
            if folder == root:
                break
            folder = folder.parent
        targets[path.as_posix()] = ancestry
        if hasattr(args, "bootstrap_json"):
            result["bootstrap"] = bootstrap(args.bootstrap_json, folders, root, layers)
    result["layers"] = {name: data for name, data in layers.items() if data}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
