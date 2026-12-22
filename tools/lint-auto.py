#!/usr/bin/env python3
"""Locate lint evidence and advise on bootstrap without running project code."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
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
    "javascript": "ESLint", "typescript": "ESLint", "vue": "ESLint", "react": "ESLint", "nextjs": "ESLint",
    "css": "Stylelint", "scss": "Stylelint", "vue-style": "Stylelint",
    "html": "HTML-Validate", "vue-template": "HTML-Validate",
    "python": "Ruff", "dotnet": ".NET analyzers", "rust": "Clippy", "go": "golangci-lint",
    "powershell": "PSScriptAnalyzer", "shell": "ShellCheck", "actions": "actionlint",
}
# These names point to files to inspect. A manifest alone does not enable a tool.
HINTS = {
    "eslint": ("eslint.config.*", ".eslintrc*", ".eslintignore", "package.json"),
    "biome": ("biome.json", "biome.jsonc"),
    "stylelint": ("stylelint.config.*", ".stylelintrc*", ".stylelintignore"),
    "html-validate": (".htmlvalidate.*", "html-validate.config.*", ".htmlvalidateignore"),
    "vue-tsc": (),
    "tsc": (),
    "ruff": ("ruff.toml", ".ruff.toml", "pyproject.toml"),
    "pylint": (".pylintrc", "pylintrc", "pyproject.toml", "setup.cfg"),
    "dotnet": ("*.csproj", "*.fsproj", "*.vbproj", "Directory.Build.props", ".editorconfig"),
    "cargo": ("Cargo.toml", "clippy.toml", ".clippy.toml"),
    "golangci-lint": (".golangci.*",),
    "clang-tidy": (".clang-tidy",),
    "shellcheck": (".shellcheckrc", "shellcheckrc"),
    "pwsh": ("*ScriptAnalyzerSettings.psd1", "PSScriptAnalyzer.psd1"),
    "actionlint": (".github/actionlint.yaml", ".github/actionlint.yml"),
}
SCRIPT_TOOLS = ("eslint", "biome", "stylelint", "html-validate", "vue-tsc", "tsc", "shellcheck", "actionlint")
TOOL_NAMES = "|".join(SCRIPT_TOOLS)
TOOL_REFERENCE = re.compile(rf"(?<![\w.-])({TOOL_NAMES})(?:\.cmd|\.exe)?(?![\w.-])")
NEXT_LINT = re.compile(r"(?<![\w.-])next(?:\.cmd|\.exe)?\s+lint(?![\w.-])")
PSSA_REFERENCE = re.compile(r"(?<![\w.-])Invoke-ScriptAnalyzer(?![\w.-])", re.IGNORECASE)
DIRECT_TOOL = re.compile(
    rf"^\s*(?:(?:npm exec --|pnpm exec|yarn exec|npx|bunx)\s+)?"
    rf"(?:(?:\.[/\\])?node_modules[/\\]\.bin[/\\])?"
    rf"(?:(?:{TOOL_NAMES})(?:\.cmd|\.exe)?|next(?:\.cmd|\.exe)?\s+lint|Invoke-ScriptAnalyzer)(?:\s|$)",
    re.IGNORECASE,
)
DEPENDENCY_GROUPS = ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
WEB_FRAMEWORK_DEPS = ("next", "react", "typescript", "vue")
LOCAL_TOOLS = (*HINTS, "next", "powershell")
OPERATIONAL_STACKS = {"shell": "shellcheck", "powershell": "psscriptanalyzer", "actions": "actionlint"}


def inspect_web_package(package: dict, layer: dict) -> dict:
    """Return candidate script and package names, without exposing command bodies."""
    scripts = []
    tool_scripts = {}
    ambiguous_scripts = []
    for name, body in package.get("scripts", {}).items():
        if not isinstance(body, str) or not body.strip():
            continue
        references = set(TOOL_REFERENCE.findall(body))
        if NEXT_LINT.search(body):
            references.add("next-lint")
        if PSSA_REFERENCE.search(body):
            references.add("psscriptanalyzer")
        lint_name = name == "lint" or name.startswith(("lint:", "lint-"))
        if not (lint_name or name in SCRIPT_TOOLS or name in ("typecheck", "type-check") or references):
            continue
        scripts.append(name)
        if name in SCRIPT_TOOLS:
            references.add(name)
        for tool in references:
            tool_scripts.setdefault(tool, []).append(name)
        # An unresolved lint entry point may wrap more tools than it names.
        # Simple chains of named commands are independent candidates; other
        # wrappers and shell syntax require inspection of the actual script.
        if lint_name and any(not DIRECT_TOOL.match(part) or re.search(r"[;&|<>\r\n`$]", part)
                             for part in re.split(r"&&|\|\||;", body)):
            ambiguous_scripts.append(name)
    layer["scripts"] = sorted(scripts)
    layer["tool_scripts"] = {tool: sorted(tool_scripts[tool]) for tool in sorted(tool_scripts)}
    layer["ambiguous_scripts"] = sorted(ambiguous_scripts)

    dependencies = {}
    for group in DEPENDENCY_GROUPS:
        entries = package.get(group, {})
        if not isinstance(entries, dict):
            raise ValueError
        dependencies.update(entries)
    related = {
        "eslint": ("eslint-", "@eslint/", "@typescript-eslint/", "typescript-eslint", "vue-eslint-parser"),
        "biome": ("@biomejs/biome",),
        "stylelint": ("stylelint-",),
        "html-validate": ("html-validate-",),
        "vue-tsc": (),
        "tsc": (),
    }
    layer["tool_dependencies"] = {
        tool: matches for tool, prefixes in related.items()
        if (matches := sorted(name for name in dependencies if name == tool or name.startswith(prefixes)))
    }
    if "typescript" in dependencies:
        layer["tool_dependencies"]["tsc"] = sorted({*layer["tool_dependencies"].get("tsc", []), "typescript"})
    return dependencies


def inside(path: Path, root: Path) -> bool:
    try:
        return path.resolve().is_relative_to(root)
    except (OSError, RuntimeError):
        return False


def version_hint(value) -> str:
    # Retain version hints for compatibility review without emitting arbitrary
    # registry URLs, tokens, or other manifest strings.
    if isinstance(value, str) and re.fullmatch(r"[\d.xX*~^<>=| v+-]+", value):
        return value
    return "unresolved"


def inspect_web_project(folder: Path, root: Path, layer: dict, dependencies: dict, files) -> None:
    next_configs = files(["next.config.js", "next.config.mjs", "next.config.ts", "next.config.cjs"])
    ts_configs = files(["tsconfig.json", "tsconfig.*.json"])
    if not (layer.get("package") or next_configs or ts_configs):
        return
    framework = ("nextjs" if "next" in dependencies or next_configs
                 else "react" if "react" in dependencies
                 else "vue" if "vue" in dependencies else "javascript")
    names = set(WEB_FRAMEWORK_DEPS).intersection(dependencies)
    names.update(layer.get("tool_dependencies", {}).get("eslint", []))
    declared = {name: version_hint(dependencies[name]) for name in sorted(names)}
    installed = {}
    # Only known, declared packages are inspected. Never load config modules.
    for name in sorted(names | {"next", "react", "typescript"}):
        if not re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", name) or ".." in Path(name).parts:
            continue
        manifest = folder / "node_modules" / name / "package.json"
        if inside(manifest, root) and manifest.is_file():
            try:
                package = json.loads(manifest.read_text(encoding="utf-8-sig"))
                if isinstance(package, dict) and package.get("name") == name:
                    installed[name] = version_hint(package.get("version"))
            except (ValueError, OSError):
                installed[name] = "unresolved"
    layer["web_project"] = {
        "framework": framework,
        "languages": ["javascript", "typescript"] if "typescript" in dependencies or ts_configs else ["javascript"],
        "next_configs": next_configs,
        "ts_configs": ts_configs,
        "declared_versions": declared,
        "installed_versions": installed,
    }


def inspect_module(folder: Path, root: Path) -> dict:
    def files(patterns):
        return sorted({file.relative_to(folder).as_posix()
                       for pattern in patterns for file in folder.glob(pattern)
                       if inside(file, root) and file.is_file()})

    layer = {"instructions": files(["AGENTS.md"]), "ci": files(CI), "tasks": files(TASKS)}
    layer["lockfiles"] = files([*LOCKS, *OTHER_LOCKS])
    managers = sorted({LOCKS[name] for name in layer["lockfiles"] if name in LOCKS})
    dependencies = {}
    if files(["package.json"]):
        layer["package"] = "package.json"
        try:
            package = json.loads((folder / "package.json").read_text(encoding="utf-8-sig"))
            if not isinstance(package, dict) or not isinstance(package.get("scripts", {}), dict):
                raise ValueError
            dependencies = inspect_web_package(package, layer)
            if "eslintConfig" in package:
                layer["eslintConfig"] = True
            if "stylelint" in package:
                layer["stylelintConfig"] = True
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
    inspect_web_project(folder, root, layer, dependencies, files)
    hints = {tool: matches for tool, patterns in HINTS.items() if (matches := files(patterns))}
    if layer.get("stylelintConfig"):
        hints["stylelint"] = sorted([*hints.get("stylelint", []), "package.json"])
    if hints:
        layer["inspect"] = hints
    local = files([f"{directory}/{tool}{extension}" for tool in LOCAL_TOOLS
                   for directory in ("node_modules/.bin", ".venv/bin", ".venv/Scripts")
                   for extension in ("", ".exe", ".cmd")]
                  + [f"{directory}/{tool}{extension}" for tool in ("shellcheck", "actionlint", "pwsh", "powershell")
                     for directory in ("bin", "tools", ".local/bin") for extension in ("", ".exe", ".cmd")])
    if local:
        layer["local"] = local
    tools = set(hints).union(managers, layer.get("tool_scripts", {}), layer.get("tool_dependencies", {}),
                            (Path(path).stem for path in local))
    if "next-lint" in tools:
        tools.remove("next-lint")
        tools.add("next")
    if "psscriptanalyzer" in tools or "pwsh" in tools:
        tools.discard("psscriptanalyzer")
        tools.update(("pwsh", "powershell"))
    # Report local and PATH candidates separately. Neither proves tool readiness.
    if tools:
        layer["on_path"] = sorted(tool for tool in tools if shutil.which(tool))
    return {key: value for key, value in layer.items() if value or key in ("on_path", "scripts")}


def web_owner(folders: list[Path], root: Path, layers: dict) -> tuple[str | None, dict]:
    for folder in folders:
        name = folder.relative_to(root).as_posix()
        layer = layers[name]
        project = layer.get("web_project", {})
        if layer.get("package") or project.get("next_configs"):
            return name, project
    return None, {}


def scoped_check(target: Path, folders: list[Path], root: Path, layers: dict) -> dict:
    """Classify the supplied input only. No recursive source inventory or execution."""
    relative = target.relative_to(root)
    suffix = target.suffix.lower()
    if target.is_dir():
        return {}
    if suffix in (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts"):
        owner, project = web_owner(folders, root, layers)
        language = "typescript" if suffix in (".ts", ".tsx", ".mts", ".cts") else "javascript"
        framework = project.get("framework")
        stack = framework if framework in ("react", "nextjs") else language
        tools = set()
        for folder in folders:
            layer = layers[folder.relative_to(root).as_posix()]
            hints = layer.get("inspect", {})
            tools.update({"eslint", "biome", "next-lint"} & (
                set(layer.get("tool_scripts", {})) | set(layer.get("tool_dependencies", {}))
                | {Path(path).stem for path in layer.get("local", [])}))
            if layer.get("eslintConfig") or set(hints.get("eslint", [])) - {"package.json"}:
                tools.add("eslint")
            if "biome" in hints:
                tools.add("biome")
        result = {"stack": stack, "language": language, "jsx": suffix in (".jsx", ".tsx"),
                  "project": owner, "lint_candidates": sorted(tools or {"eslint"})}
        if language == "typescript":
            vue_types = any("vue-tsc" in layers[folder.relative_to(root).as_posix()].get("tool_scripts", {})
                            or "vue-tsc" in layers[folder.relative_to(root).as_posix()].get("tool_dependencies", {})
                            for folder in folders)
            result["typecheck_candidates"] = ["vue-tsc" if framework == "vue" and vue_types else "tsc"]
        return result

    if suffix in (".yml", ".yaml") and relative.parent == Path(".github/workflows"):
        stack = "actions"
    elif suffix in (".ps1", ".psm1", ".psd1"):
        stack = "powershell"
    elif suffix in (".sh", ".bash", ".dash", ".ksh"):
        stack = "shell"
    else:
        # Extensionless scripts or explicitly supplied paths with other suffixes
        # may have a supported shell shebang. Read only a bounded first line.
        try:
            if not target.is_file():
                return {}
            with target.open("rb") as source:
                first_line = source.readline(1024).decode("utf-8", errors="replace")
        except OSError:
            return {}
        if not re.match(r"^#!\s*/(?:[^ /]+/)*(?:sh|bash|dash|ksh)(?:\s|$)|"
                        r"^#!\s*/(?:[^ /]+/)*env\s+(?:-S\s+)?(?:sh|bash|dash|ksh)(?:\s|$)", first_line):
            return {}
        stack = "shell"
    tool = OPERATIONAL_STACKS[stack]
    commands = ("powershell", "pwsh") if stack == "powershell" else (tool,)
    result = {"stack": stack, "lint_candidates": [tool],
              "on_path": sorted(command for command in commands if shutil.which(command))}
    if stack == "powershell":
        # A minimum version or edition directive is a hint; the host actually
        # required by scoped guidance and CI must still be reviewed.
        result["host_candidates"] = list(commands)
        if target.is_file():
            try:
                with target.open("rb") as source:
                    raw = source.read(65537)
                encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
                body = raw[:65536].decode(encoding)
                directives = re.findall(r"(?im)^\s*#requires\s+-(?:version|psedition)\s+['\"]?"
                                        r"(desktop|core|\d+(?:\.\d+)*)(?=\s|['\"]|$)", body)
                result["host_requirements"] = sorted({value.lower() for value in directives})
                result["host_scan_complete"] = len(raw) <= 65536
            except (UnicodeError, OSError):
                result["host_scan_complete"] = False
    return result


def bootstrap(facts: dict, folders: list[Path], root: Path, layers: dict, target: Path, check: dict) -> dict:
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
        requested_stack = stack
        owner, project = web_owner(folders, root, layers)
        if stack in ("javascript", "typescript", "react", "nextjs") and project.get("framework") in ("react", "nextjs"):
            stack = project["framework"]
        tool = DEFAULTS.get(stack) if isinstance(stack, str) else None
        if not tool:
            return {"action": "inspect", "reason": "Confirm a compatible project tool"}
        for layer in scoped:
            hints = layer.get("inspect", {})
            candidates = set(layer.get("tool_scripts", {})) | set(layer.get("tool_dependencies", {}))
            if tool in ("ESLint", "Stylelint", "HTML-Validate"):
                if tool == "ESLint":
                    existing = ({"eslint", "biome", "next-lint"} & candidates or layer.get("eslintConfig")
                                or "biome" in hints or set(hints.get("eslint", [])) - {"package.json"}
                                or {"eslint", "biome"} & {Path(path).stem for path in layer.get("local", [])}
                                or any(name == "lint" or name.startswith("lint:")
                                       for name in layer.get("scripts", [])))
                else:
                    existing = (tool.lower() in candidates or tool.lower() in hints
                                or any(Path(path).stem == tool.lower() for path in layer.get("local", [])))
                if layer.get("warning") or layer.get("ambiguous_scripts") or existing:
                    return {"action": "inspect", "reason": "Resolve existing web project evidence"}
            if tool == "Ruff" and (set(hints.get("ruff", [])) - {"pyproject.toml"}
                                   or set(hints.get("pylint", [])) - {"pyproject.toml", "setup.cfg"}):
                return {"action": "inspect", "reason": "Resolve existing Python project evidence"}
            if stack in OPERATIONAL_STACKS:
                key = OPERATIONAL_STACKS[stack]
                config_key = "pwsh" if key == "psscriptanalyzer" else key
                if (key in candidates or config_key in hints or layer.get("ambiguous_scripts")
                        or key in {Path(path).stem for path in layer.get("local", [])}):
                    return {"action": "inspect", "reason": "Resolve existing operational lint evidence"}
        auth = facts.get("validation_infrastructure")
        if (intent in ("scaffold", "adopt") and isinstance(auth, dict)
                and auth.get("authorized") is True and has_ref(auth.get("source_ref"))
                and (auth.get("source") == "explicit_user"
                     or (intent == "scaffold" and auth.get("source") == "existing_contract"))):
            decision = {"action": "setup", "tool": tool, "install_ref_present": install}
        else:
            decision = {"action": "propose", "tool": tool}
        manager = next((layer["package_managers"][0] for layer in scoped if layer.get("package_managers")), None)
        if tool in ("Stylelint", "HTML-Validate"):
            decision["proposal"] = web_proposal(stack, manager)
        elif stack in ("react", "nextjs"):
            if owner is None:
                owner = folders[0].relative_to(root).as_posix()
            owner_index = [folder.relative_to(root).as_posix() for folder in folders].index(owner)
            typescript = (requested_stack == "typescript" or check.get("language") == "typescript" or any(
                "typescript" in layer.get("web_project", {}).get("languages", []) for layer in scoped[:owner_index + 1]))
            proposal = framework_proposal(stack, project, scoped, manager, owner, typescript)
            if proposal is None:
                return {"action": "inspect", "reason": "Confirm framework and compatible lint versions"}
            decision["proposal"] = proposal
        elif stack in OPERATIONAL_STACKS:
            proposal = operational_proposal(stack, facts, target, root, check)
            if proposal is None:
                return {"action": "inspect", "reason": "Confirm explicit operational lint scope and host"}
            decision["proposal"] = proposal
        return decision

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


def version_major(spec: str | None) -> int | None:
    if spec and (match := re.fullmatch(r"[~^]?v?(\d+)(?:\.(?:\d+|[xX*])){0,2}", spec)):
        return int(match[1])
    return None


def framework_proposal(stack: str, project: dict, scoped: list[dict], manager: str | None,
                       owner: str, typescript: bool) -> dict | None:
    proposal = {"package_manager": manager, "package_root": owner, "config_file": "eslint.config.mjs",
                "script": {"lint": "eslint ."},
                "prerequisite": "Review scoped guidance, CI, owning package, Node and peer dependencies. Use compatible versions and verify selected files and exclusions."}
    if stack == "nextjs":
        declared = project.get("declared_versions", {}).get("next")
        installed = next((layer["web_project"]["installed_versions"]["next"] for layer in scoped
                          if "next" in layer.get("web_project", {}).get("installed_versions", {})), None)
        version = installed or declared
        major = version_major(version)
        exact = r"\d+\.\d+\.\d+"
        if (major not in (15, 16) or (installed and version_major(declared) not in (None, major))
                or (installed and declared and re.fullmatch(exact, declared) and installed != declared)):
            return None
        # Match the framework version, and preserve legacy projects' own lint
        # scripts/configurations through the inspection path above.
        if major == 15:
            proposal.update(config_file=".eslintrc.json",
                            dev_dependencies=["eslint@^8.57.1", f"eslint-config-next@{version}"],
                            settings={"extends": ["next/core-web-vitals", *(["next/typescript"] if typescript else [])]},
                            script={"lint": "eslint . --ext .js,.jsx,.mjs,.cjs,.ts,.tsx,.mts,.cts"})
        else:
            contents = 'import nextVitals from "eslint-config-next/core-web-vitals";\n'
            if typescript:
                contents += 'import nextTs from "eslint-config-next/typescript";\n'
            contents += f'export default [...nextVitals{", ...nextTs" if typescript else ""}];\n'
            proposal.update(dev_dependencies=["eslint@^9.39.5", f"eslint-config-next@{version}"],
                            config_contents=contents)
    else:
        # Use the local ESLint flat config with explicit JSX parsing and rules.
        # TypeScript inputs get the language parser without making tsc lint.
        dependencies = ["eslint@^9.39.5", "eslint-plugin-react@^7.37.5",
                        "eslint-plugin-react-hooks@^7.1.1", "eslint-plugin-jsx-a11y@^6.10.2"]
        contents = ('import react from "eslint-plugin-react";\n'
                    'import hooks from "eslint-plugin-react-hooks";\n'
                    'import a11y from "eslint-plugin-jsx-a11y";\n')
        if typescript:
            dependencies.append("typescript-eslint@^8.77.0")
            contents += 'import ts from "typescript-eslint";\n'
        extensions = "js,jsx,mjs,cjs,ts,tsx,mts,cts" if typescript else "js,jsx,mjs,cjs"
        contents += f'''export default [{{
  files: ["**/*.{{{extensions}}}"],
  languageOptions: {{ parserOptions: {{ ecmaFeatures: {{ jsx: true }} }} }},
  plugins: {{ react, "react-hooks": hooks, "jsx-a11y": a11y }},
  settings: {{ react: {{ version: "detect" }} }},
  rules: {{
    "react/jsx-key": "error",
    "react-hooks/rules-of-hooks": "error",
    "react-hooks/exhaustive-deps": "warn",
    "jsx-a11y/alt-text": "error"
  }}
}}'''
        if typescript:
            contents += ''', {
  files: ["**/*.{ts,tsx,mts,cts}"],
  languageOptions: { parser: ts.parser }
}'''
        contents += '];\n'
        proposal.update(dev_dependencies=dependencies, config_contents=contents)
    if typescript:
        proposal["typecheck"] = "tsc --noEmit"
        proposal["prerequisite"] += " Confirm the owning package declares a TypeScript compiler compatible with the parser."
    return proposal


def operational_proposal(stack: str, facts: dict, target: Path, root: Path, check: dict) -> dict | None:
    if check.get("stack") != stack or not target.is_file():
        return None
    relative = target.relative_to(root).as_posix()
    proposal = {"working_directory": ".", "path": relative,
                "prerequisite": "Review applicable existing guidance, CI, wrappers, configuration, local tool identity and complete input scope"}
    if stack == "powershell":
        host = facts.get("powershell_host")
        requirements = check.get("host_requirements", [])
        desktop = any(value == "desktop" or value.startswith("5.") for value in requirements)
        core = any(value == "core" or value.startswith("7.") for value in requirements)
        if isinstance(host, dict):
            edition, version = host.get("edition"), host.get("version")
            if edition == "Desktop" and not core and isinstance(version, str) and re.fullmatch(r"5\.1(?:\.\d+)*", version):
                command = "powershell"
            elif edition == "Core" and "desktop" not in requirements and isinstance(version, str) and re.fullmatch(r"7(?:\.\d+)+", version):
                command = "pwsh"
            else:
                return None
        elif host is not None or not check.get("host_scan_complete"):
            return None
        elif desktop:
            # A 5.1 requirement is a reason to confirm the actual edition and
            # version rather than silently choose the default host.
            return None
        else:
            command = "pwsh"
        proposal.update(host=command, module="PSScriptAnalyzer", cmdlet="Invoke-ScriptAnalyzer")
    else:
        proposal["command"] = [OPERATIONAL_STACKS[stack], "--", relative]
    return proposal


def web_proposal(stack: str, manager: str | None) -> dict:
    """Describe a minimal check-only setup for the requested style or markup scope."""
    if stack in ("css", "scss", "vue-style"):
        dependencies = ["stylelint"]
        settings = {"rules": {"color-no-invalid-hex": True}}
        script = {"lint:css": 'stylelint "**/*.css"'}
        config_file = "stylelint.config.mjs"
        if stack == "scss":
            dependencies.append("postcss-scss")
            settings["customSyntax"] = "postcss-scss"
            script = {"lint:scss": 'stylelint "**/*.scss"'}
        elif stack == "vue-style":
            dependencies.append("postcss-html")
            settings["overrides"] = [{"files": ["**/*.vue"], "customSyntax": "postcss-html"}]
            script = {"lint:vue-style": 'stylelint "**/*.vue"'}
    else:
        dependencies = ["html-validate"]
        settings = {"extends": ["html-validate:recommended"]}
        script = {"lint:html": 'html-validate "**/*.html"'}
        config_file = ".htmlvalidate.json"
        if stack == "vue-template":
            dependencies.append("html-validate-vue")
            settings["plugins"] = ["html-validate-vue"]
            settings["extends"].append("html-validate-vue:recommended")
            settings["elements"] = ["html5"]
            settings["transform"] = {r"^.*\.vue$": "html-validate-vue"}
            config_file = ".htmlvalidate.vue.json"
            script = {"lint:vue-template": 'html-validate --config .htmlvalidate.vue.json "**/*.vue"'}
    proposal = {"package_manager": manager, "dev_dependencies": dependencies,
                "config_file": config_file, "settings": settings, "script": script}
    if stack == "vue-style":
        proposal["prerequisite"] = "Review compatible syntax and rules for any non-CSS style lang"
    return proposal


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
    checks = {}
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
        check = scoped_check(target, folders, root, layers)
        if check:
            checks[path.as_posix()] = check
        if hasattr(args, "bootstrap_json"):
            result["bootstrap"] = bootstrap(args.bootstrap_json, folders, root, layers, target, check)
    if checks:
        result["target_checks"] = checks
    result["layers"] = {name: data for name, data in layers.items() if data}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
