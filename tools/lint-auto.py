#!/usr/bin/env python3
"""Locate lint evidence for a workflow without running project code or linters."""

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
CI = (".github/workflows/*.yml", ".github/workflows/*.yaml", ".gitlab-ci.yml",
      ".circleci/config.yml", "azure-pipelines.yml", "Jenkinsfile")
TASKS = ("Makefile", "GNUmakefile", "Taskfile.yml", "Taskfile.yaml", "justfile", "Justfile")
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
    managers = sorted({LOCKS[name] for name in files(LOCKS)})
    if files(["package.json"]):
        layer["package"] = "package.json"
        try:
            package = json.loads((folder / "package.json").read_text(encoding="utf-8-sig"))
            if not isinstance(package, dict) or not isinstance(package.get("scripts", {}), dict):
                raise ValueError
            layer["scripts"] = sorted(name for name, body in package.get("scripts", {}).items()
                                      if (name == "lint" or name.startswith("lint:"))
                                      and isinstance(body, str) and body.strip())
            if "packageManager" in package:
                manager = str(package["packageManager"]).split("@")[0]
                if manager in LOCKS.values():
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Target repository root")
    parser.add_argument("paths", nargs="+", type=Path, help="Relative task paths, including removed files")
    args = parser.parse_args()
    root = args.root.resolve()
    if not root.is_dir():
        parser.error("Expected a repository directory")
    layers = {}
    targets = {}
    for path in args.paths:
        target = root / path
        if path.anchor or ".." in path.parts or not inside(target, root):
            parser.error(f"Expected a path inside the repository: {path}")
        folder = target if target.is_dir() else target.parent
        ancestry = []
        while True:
            name = folder.relative_to(root).as_posix()
            if name not in layers:
                layers[name] = inspect_module(folder, root)
            if layers[name]:
                ancestry.append(name)
            if folder == root:
                break
            folder = folder.parent
        targets[path.as_posix()] = ancestry
    print(json.dumps({"platform": sys.platform, "targets": targets,
                      "layers": {name: data for name, data in layers.items() if data}}, indent=2))


if __name__ == "__main__":
    main()
