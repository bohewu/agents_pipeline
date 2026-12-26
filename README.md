# Multi-Agent Pipeline

Codex-first multi-agent workflows with a runtime-neutral source core, best-effort exports for Claude Code and GitHub Copilot, Antigravity CLI skills, and experimental OpenCode V2 workspace profiles.

## Quick links

- [Install globally once](#install-globally-once-from-a-release)
- [Globally installed skills](#globally-installed-skills)
- [Interactive profile manager](#interactive-runtime-and-model-profile-setup)
- [Codex workspace profile](#codex-workspace-profile)
- [OpenCode V2 workspace profiles](#opencode-v2-workspace-profiles)
- [Workspace trust and eligibility](#workspace-trust-and-eligibility)
- [Modes and Pipeline entry points](#modes)
- [Runtime profile details](docs/runtime-agent-model-profiles.md#codex-workspace-profile)
- [GPT-6 routing guidance](docs/codex-gpt6-routing-guidance.md)
- [Compatibility matrix](COMPATIBILITY.md#runtime-profile-manager-compatibility)
- [Explicit full workspace materialization](docs/developer-install.md#explicit-workspace-materialization-compatibility)

## Support policy

| Runtime | Level | Contract |
|---|---|---|
| Codex | Tier 1 | Primary installer, documentation, workflow development, and CI validation |
| Claude Code | Tier 2 | Generated subagent files and export/install smoke validation |
| GitHub Copilot | Tier 2 | Generated custom agents and export/install smoke validation |
| Antigravity CLI | Tier 2 | [Native capability skills](#antigravity-cli-skills) |
| OpenCode V2 | Experimental | [Leaf subagents and workspace model profiles](#opencode-v2-workspace-profiles) |

Tier 2 is intentionally bounded: the adapters preserve useful prompt behavior and mode aliases, but do not promise Codex feature parity.

## Current architecture

- Canonical sources moved from the runtime-named tree to `agents/`, `protocols/`, `skills/`, and `tools/`.
- `modes.json` replaced runtime command files as the mode-routing source of truth.
- Eleven formal `run-*` skills provide the primary Codex workflow entry points. Capability skills cover bounded API decisions, asset briefing, design-system advice, browser UX evidence, frontend polish, OpenCode delegation, UI communication, and conceptual UI/UX handoff. `$run-adaptive` is a skill-only Simple/Flow/Pipeline router; natural-language `use <mode>` forms remain compatibility aliases for manifest-backed modes.
- Codex installs mirror the marker-owned neutral support tree under `.codex/agents-pipeline`, including the scripts and runtime catalogs needed to run the installed profile manager.
- Status/checkpoint writing is a portable Node CLI instead of a runtime plugin.
- A runtime-neutral profile manager provides interactive or scripted `set`/`status`/`clear`/`list` flows. Runtime assets and model-free Codex roles are installed globally once; Codex workspace profiles materialize only profile-specific role TOML plus a managed config block and manifest, without copying skills, scripts, protocols, or the support tree.
- Codex named workspace profiles use the sole built-in `openai@7` catalog and `openai-gpt6-v1@4` projection. The mini, standard, and strong tiers use GPT-6 Luna, GPT-6.2 Sol, and GPT-6.3 Astra respectively. Workspace manifests pin that identity for status and resume checks. Refresh retired profiles explicitly.
- OpenCode V2 uses one global leaf-agent export and project-local model overlays.
- Claude Code and Copilot remain inexpensive Tier 2 adapters; Codex remains the only first-class runtime.

There is no `$run-goal` skill, and `run-goal` is not part of the mode manifest. Use the host runtime's native task/session/goal facilities for long-running work.

## Repository layout

```text
agents/                         canonical agent Markdown
modes.json                      mode names, aliases, orchestrator targets
protocols/                      contracts, schemas, and fixtures
skills/                         portable repo-managed skills
skills/run-*/                   formal Codex workflow entry skills
skills/<capability>/            reusable decision, design and audit skills
tools/status-event.js           runtime-neutral status/checkpoint CLI
tools/codex-child-trace.js      local Codex child model/role/effort verifier
tools/status-runtime/           reusable status projection core
tools/agent-profile.py          interactive/runtime-neutral profile manager
tools/agent-profiles/           neutral mini/standard/strong profiles
runtimes/<runtime>/model-sets/  runtime-specific model mappings
scripts/agent-profile.*         Bash/PowerShell profile-manager entrypoints
scripts/codex-project-profile.py Codex workspace role/profile helper
scripts/export-*.py             Codex/Claude/Copilot adapters
scripts/install-*               local and release-bundle installers
```

Canonical agent frontmatter contains only `name`, `description`, and `kind`. Model, provider, reasoning, sandbox, tool, visibility, and temperature controls belong to runtime projections—not the neutral source.

## Install globally once from a release

Bootstrap installers download the pinned neutral release bundle, verify its checksum, and use GitHub Artifact Attestation when `gh` is available. Run the bootstrap once per runtime on a machine. A new project does not need another runtime installation.

The managed version pins below follow this checkout's `VERSION`. Preparing a source version does not create its tag, publish its release bundle or update installed tools. Use an actually published release when running the bootstrap commands.

<!-- BEGIN current-release -->

### Codex (recommended)

Requires Codex CLI 0.145.0 or newer for managed multi-agent V2 dispatch and per-child reasoning-effort selection. When signing in with ChatGPT, [GPT-6.3 Astra requires Codex CLI 0.177.1 or newer](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex).

Windows (PowerShell):

```powershell
$tag = "v0.64.0"; Invoke-WebRequest "https://raw.githubusercontent.com/bohewu/agents_pipeline/$tag/scripts/bootstrap-install-codex.ps1" -OutFile .\bootstrap-install-codex.ps1; pwsh -NoProfile -File .\bootstrap-install-codex.ps1 -Version $tag -Target "$HOME\.codex"
```

macOS/Linux (Bash):

```bash
tag="v0.64.0" && curl -fsSL -o ./bootstrap-install-codex.sh "https://raw.githubusercontent.com/bohewu/agents_pipeline/${tag}/scripts/bootstrap-install-codex.sh" && bash ./bootstrap-install-codex.sh --version "${tag}" --target "$HOME/.codex"
```

### Claude Code (best effort)

Windows (PowerShell):

```powershell
$tag = "v0.64.0"; Invoke-WebRequest "https://raw.githubusercontent.com/bohewu/agents_pipeline/$tag/scripts/bootstrap-install-claude.ps1" -OutFile .\bootstrap-install-claude.ps1; pwsh -NoProfile -File .\bootstrap-install-claude.ps1 -Version $tag -Target "$HOME\.claude\agents"
```

macOS/Linux (Bash):

```bash
tag="v0.64.0" && curl -fsSL -o ./bootstrap-install-claude.sh "https://raw.githubusercontent.com/bohewu/agents_pipeline/${tag}/scripts/bootstrap-install-claude.sh" && bash ./bootstrap-install-claude.sh --version "${tag}" --target "$HOME/.claude/agents"
```

### GitHub Copilot (best effort)

Windows (PowerShell):

```powershell
$tag = "v0.64.0"; Invoke-WebRequest "https://raw.githubusercontent.com/bohewu/agents_pipeline/$tag/scripts/bootstrap-install-copilot.ps1" -OutFile .\bootstrap-install-copilot.ps1; pwsh -NoProfile -File .\bootstrap-install-copilot.ps1 -Version $tag -Target "$HOME\.copilot\agents"
```

macOS/Linux (Bash):

```bash
tag="v0.64.0" && curl -fsSL -o ./bootstrap-install-copilot.sh "https://raw.githubusercontent.com/bohewu/agents_pipeline/${tag}/scripts/bootstrap-install-copilot.sh" && bash ./bootstrap-install-copilot.sh --version "${tag}" --target "$HOME/.copilot/agents"
```

Release invariant: `VERSION=0.64.0` must release as `v0.64.0`.

<!-- END current-release -->

Use each bootstrap's dry-run option before changing a non-default global target. See [external dependency notes](docs/external-dependencies.md) for download, checksum, and attestation behavior.

The normal global layout is:

| Runtime | Generated definitions | Global support assets |
|---|---|---|
| Codex | Model-free `~/.codex/agents/`, `~/.codex/config.toml`, and the active `~/.codex/AGENTS.md` or `AGENTS.override.md`; roles inherit the parent session | `~/.codex/agents-pipeline/` |
| Claude Code | `~/.claude/agents/` and `~/.claude/CLAUDE.md` | `~/.claude/agents-pipeline/` |
| GitHub Copilot | `~/.copilot/agents/` | `~/.copilot/agents-pipeline/` |

For the default `~/.codex` target, this checkout's global installer publishes all 20 managed skills to the official Codex user-skill root at `~/.agents/skills`. The catalog includes eleven workflow skills and nine capability skills. A custom Codex home requires an explicit `--user-skills-root` / `-UserSkillsRoot`. Each installed skill has a versioned ownership marker and content digest, but every existing real directory at a managed name—including `run-*`—is treated as opaque stale state, transactionally backed up, and replaced without requiring a marker or migration flag. Links, junctions/reparse points, and non-directory targets remain rejected. Modified managed copies are likewise preserved in the sibling backup area before restoration.

`--migrate-legacy-skills` on Bash and `-MigrateLegacySkills` on PowerShell remain accepted compatibility options, but are no longer required. An existing real `~/.codex/agents-pipeline` support root is also transactionally replaced when its marker is absent or unreadable. Installation validates that its resulting files are immediately readable, including the Windows ACL reset and validation path.

### Antigravity CLI skills

With Python 3.11 or newer, run this command from a source checkout or an extracted release bundle that includes the Antigravity installer. Verify downloaded bundles using the release checksums and retain the checkout or bundle for installed references to shared scripts, tools, and protocols.

```sh
python3 scripts/sync-codex-skills.py --runtime antigravity
```

On Windows, use `py -3` or `python`. Rerun the same command from a newer bundle to update. Add `--dry-run` to preview the destination or use `--user-skills-root /path/to/project/.agents/skills` for a project install.

Start a fresh `agy` session and enter `/design-system-advisor <task>`. The installer publishes the nine capability skills to `~/.gemini/config/skills/`. Formal workflow skills such as `run-adaptive` and `run-ux` remain Codex workflows. If Codex is already installed, Antigravity may also discover its copies in the shared `~/.agents/skills/` directory. [Antigravity skill discovery](https://antigravity.google/docs/skills/)

### Globally installed skills

Workflow entry skills are documented under [Modes](#modes). The additional global capability skills are:

| Skill | Use |
|---|---|
| [`$agy-exec`](skills/agy-exec/SKILL.md) | Delegate one bounded task to the Antigravity CLI from another session or harness |
| [`$decide`](skills/decide/SKILL.md) | Explicit, advisory Decisions API predicates, choices and rubric scores |
| [`$artgen-scaffold`](skills/artgen-scaffold/SKILL.md) | Versioned 2D asset briefs and copy-ready generation prompts |
| [`$design-system-advisor`](skills/design-system-advisor/SKILL.md) | Adopt, adapt, or audit design-system principles for web, desktop, and mobile interfaces |
| [`$devtools-ux-audit`](skills/devtools-ux-audit/SKILL.md) | Viewport-specific browser UX evidence |
| [`$frontend-aesthetic-director`](skills/frontend-aesthetic-director/SKILL.md) | Visible frontend implementation, polish, accessibility states, and rendered QA |
| [`$opencode-exec`](skills/opencode-exec/SKILL.md) | Delegate one task to the OpenCode V2 CLI from another session or harness |
| [`$ui-communication-designer`](skills/ui-communication-designer/SKILL.md) | Task-flow, screen, and microcopy clarification |
| [`$ui-ux-workflow`](skills/ui-ux-workflow/SKILL.md) | Bounded conceptual UI/UX handoffs |

The managed catalog is installed globally. Workspace profile setup materializes
project-local role TOML and registrations for the selected resource profile.

Use `$design-system-advisor` when a concept, frontend change, or review needs advice on interface conventions such as layout, density, components, or tokens. It follows the project's established system and is optional within the current deliverable. `$ui-communication-designer` covers task clarity and copy, and `$devtools-ux-audit` gathers evidence from rendered product journeys. `$run-ux` owns formal analysis-only scoring and gate outcomes, preserves blind-evaluator isolation, and returns `not_evaluable` when required browser-journey evidence is missing.

#### Use Antigravity Exec and OpenCode Exec across harnesses

The caller needs shell access in the target workspace and the corresponding
authenticated CLI on `PATH` (`agy` or OpenCode V2's `opencode`). For standalone
use, copy the full [`skills/agy-exec/`](skills/agy-exec/) or
[`skills/opencode-exec/`](skills/opencode-exec/) directory to the caller's
skill root. In another shell-capable harness, open that directory's `SKILL.md`
and explicitly ask the caller to follow it for the task.

| Caller | User skill root | Antigravity invocation | OpenCode invocation |
|---|---|---|---|
| Codex | `~/.agents/skills/` | `$agy-exec <task>` | `$opencode-exec <task>` |
| OpenCode V2 | `~/.agents/skills/` | `@agy-exec <task>` | `@opencode-exec <task>` |
| Claude Code | `~/.claude/skills/` | `/agy-exec <task>` | `/opencode-exec <task>` |

For example, pass `Fix the broken link in README.md. Only edit that file and
verify the new target exists.` as the task. The caller checks the resulting
changes and reports the outcome.

Both skills use the target CLI's settings by default. Include a model or effort
in the request to select it explicitly. Antigravity accepts `--model` with a
model slug and `--effort` for a separate effort. OpenCode uses `provider/model` with an optional
`#variant` supported by that model. To opt in to model auto, add
`Use model auto for this task.` The caller checks the target CLI's catalog,
chooses a selector for the task, and reports it before launching.
[Antigravity examples](skills/agy-exec/references/auto-models.md)
· [OpenCode examples](skills/opencode-exec/references/auto-models.md)

### Optional Decide setup

Set this up once on each machine that will execute `$decide`. Have a dedicated
OpenAI project API key ready. After the global Codex installation, open your own
terminal and run the entrypoint for your platform:

```bash
bash "$HOME/.codex/agents-pipeline/scripts/decide.sh"
```

```powershell
pwsh -NoProfile -File "$env:USERPROFILE\.codex\agents-pipeline\scripts\decide.ps1"
```

For a custom Codex home, substitute that installation's support path. From a
source clone, use `bash scripts/decide.sh` or
`pwsh -NoProfile -File scripts/decide.ps1` at the repo root instead.

Both scripts open the same menu:

```text
Decide (optional)
Choose an action
  1) set
  2) status
  3) clear
```

1. Enter `1` (or press Enter) to choose `set`.
2. At `Credential file [...]`, press Enter to use the suggested location. On
   first use this is `~/.agents-pipeline-decide.env`, or
   `$env:USERPROFILE\.agents-pipeline-decide.env` on Windows. To reuse another
   private credential file, enter its absolute path instead.
3. For a new key, check the displayed destination, type `yes`, then paste the
   key twice at the hidden prompts. No characters are displayed while you type.
   If that file already contains a key, choose `1) Use existing key` or
   `2) Replace key` as appropriate.
4. Wait for `Configured.`. The script creates the private file if needed and
   remembers its location automatically. Setup makes no API request.

Run the same script again and choose `2) status` to check local configuration.
Choose `3) clear` to forget the saved location; the credential file is retained.
Later `$decide` requests use the saved location, so you do not repeat setup or
pass `--env-file` each time. Updates preserve the external credential file and
path-only setting in `~/.agents-pipeline/decide.json`.

An explicit `$decide` request reuses that valid saved binding for one bounded
call without another reuse/new-key question. Initial setup, new keys and
credential changes still require confirmation. A configured credential alone
does not enable automatic workflow calls.

To validate a prepared request yourself without network access or credentials:

```bash
bash "$HOME/.codex/agents-pipeline/scripts/decide.sh" run --input request.json --dry-run
```

```powershell
pwsh -NoProfile -File "$env:USERPROFILE\.codex\agents-pipeline\scripts\decide.ps1" run --input request.json --dry-run
```

`request.json` is your request file; see the [skill examples](skills/decide/SKILL.md).
Omitting `--dry-run` sends a live API request and may spend API credits.
The main installer and workspace profile never launch this optional setup or
create API keys. Enter keys only in the hidden terminal prompts. Existing
secret-manager injection through process-local `OPENAI_API_KEY` remains supported.
See the
[setup and rotation guide](skills/decide/references/setup.md) for replacement and
the [skill](skills/decide/SKILL.md) for request examples and limits.

Capability skills are selected for the requested deliverable and scope; referencing one does not authorize another workflow or downstream implementation. Bounded frontend work can proceed from an approved design and verifies the affected surfaces, while an explicit full-responsive request retains its complete device and state coverage. Art-generation scaffolding remains docs-only: an explicit prompt-only request returns one usable prompt, while the default full handoff keeps its seven-section versioned contract. Compact UI/copy guidance, durable UI/UX bundles, and formal browser-backed UX audits are distinct delivery depths; durable schema and formal evidence/gate requirements remain unchanged.

Repository source edits do not update installed discovery skills, the installed support tree, or generated role projections automatically. Use the existing installer or managed skill/support sync flow to refresh installed copies, and use the exporter/install flow after paired role sources change. Workspace profiles may require `status` followed by `set` to refresh local role materialization, but this does not select a new model set or change reasoning policy. Start a new Codex session when checking refreshed skill discovery because an existing session may retain previously loaded instructions. See [the manual smoke cases](docs/non-orchestrator-skill-smoke-tests.md). These contract changes do not promise a fixed token or latency reduction.

Direct workspace targets remain available only as explicit materialization compatibility. They copy complete generated agents and support assets into a project; they are not the normal profile workflow. See [developer install](docs/developer-install.md#explicit-workspace-materialization-compatibility).

## Developer install from a clone

```bash
bash scripts/install-codex.sh --dry-run
bash scripts/install-codex.sh
```

Optional Tier 2 outputs:

```bash
bash scripts/install-claude.sh --dry-run
bash scripts/install-copilot.sh --dry-run
```

PowerShell equivalents use `scripts/install-*.ps1` with `-DryRun`.

## OpenCode V2 workspace profiles

With OpenCode V2 on `PATH` and Python 3.11+, run these commands from a source checkout or an extracted release bundle. Keep that directory available: the installed roles reference the protocols inside it.

```bash
python3 scripts/install-opencode-agents.py
python3 tools/agent-profile.py set balanced --runtime opencode --workspace /path/to/project --model-set openai-fixed
python3 tools/agent-profile.py status --runtime opencode --workspace /path/to/project --json
```

The installer registers the subagent definitions globally once. The profile writes a local workspace config and selects models for roles such as `agents-pipeline/repo-scout` and `agents-pipeline/reviewer`. The main session keeps its own model.

| Profile | Luna `#high` | Sol `#medium` | Sol `#high` | Astra `#high` |
|---|---:|---:|---:|---:|
| `frugal` | 15 | 17 | 0 | 5 |
| `balanced` | 9 | 14 | 4 | 10 |
| `premium` | 9 | 10 | 3 | 15 |
| `premium-strong` | 9 | 7 | 2 | 19 |

Both built-in OpenCode catalogs use GPT-6.3 Astra for strong roles. To update an existing workspace after upgrading, rerun `set` with its current profile and model set.

All counts are for `openai-fixed`. Use `openai` to let each model use its default variant, or [configure a custom model set](docs/developer-install.md#opencode-v2-workspace-profiles) for another provider. To remove the generated workspace settings, run `python3 tools/agent-profile.py clear --runtime opencode --workspace /path/to/project`.

OpenCode V2 support covers leaf-role routing. The formal `$run-*` workflows, adaptive effort, Codex child traces, and capability recovery remain on Codex.

## Interactive runtime and model-profile setup

After the one-time global Codex install, use the installed profile manager from any directory:

```bash
bash "$HOME/.codex/agents-pipeline/scripts/agent-profile.sh"
```

For Codex, applicable actions and blank interactive scope selection default to the current workspace. Use explicit `--scope global` for global installation diagnostics or legacy cleanup. Claude Code and Copilot keep their global-only profile behavior.

```powershell
pwsh -File "$HOME\.codex\agents-pipeline\scripts\agent-profile.ps1"
```

The menu selects the action, runtime, scope when applicable, profile, and runtime-specific model set. The public actions are `set`, `status`, `clear`, and `list`; `install` remains only as a deprecated compatibility alias for `set`. Workflows also have a non-interactive, read-only `resolve-recovery` action for one bounded child recovery lookup. Codex is the recommended runtime, and Codex model-profile `set` is workspace-only. Global Codex `status` and `clear` remain available for installation diagnostics and legacy profile cleanup. Claude Code and Copilot profiles remain global-only.

If a Codex project does not need explicit per-role model tiers, do nothing: it uses the model-free global roles and support installation, and those roles inherit the parent Codex session's model selection.

### Codex workspace profile

[Opt in to `premium-strong`](docs/runtime-agent-model-profiles.md#opt-in-to-premium-strong) to start `executor`, `generalist`, `art-director`, and `ui-ux-designer` on GPT-6.3 Astra. All other roles keep their `premium` tiers. The interactive default remains `balanced`.

When a project needs a different resource tier, `set --scope workspace` materializes only the profile-specific role layer:

```text
<project>/.codex/config.toml
<project>/.codex/agents/*.toml
<project>/.codex/.agents-pipeline-project-profile.json
```

The managed block in `config.toml` points to those workspace-local role files. The globally installed exporter renders them from the installed neutral agent sources, selected profile, and Codex model catalog. It does not read or copy the active global roles, so selecting a workspace profile cannot add model settings to the global role definitions. Existing unrelated project configuration is preserved.

#### Workspace trust and eligibility

Codex loads project `.codex/config.toml` only after the repository is trusted. Workspace `set` deliberately does not grant trust or edit global trust settings. If the project is not yet trusted, open it in Codex and approve the normal trust prompt, then run workspace `status` again. JSON status keeps file integrity and trust eligibility separate through `health`, `project_trust`, and `profile_eligibility`; `eligible` means the trust gate is open, not that every unrelated preserved Codex setting is semantically valid. Actual routing remains owned by Codex's effective configuration. See the official [Codex project-config trust behavior](https://learn.chatgpt.com/docs/config-file/config-advanced#project-config-files-codexconfigtoml).

The profile manager and reusable runtime assets remain global. A workspace profile never copies `agents-pipeline/`, `skills/`, `scripts/`, `protocols/`, `tools/`, or the full support tree into the project. Top-level source directories in this repository are release inputs, not per-project installation instructions.

Automation and redirected input are deliberately non-interactive. Supply every required choice explicitly:

```bash
profile_tool="$HOME/.codex/agents-pipeline/scripts/agent-profile.sh"

# Optional per-project profile override; this is not an install.
bash "$profile_tool" set balanced --runtime codex --scope workspace --workspace /path/to/project --model-set openai
bash "$profile_tool" status --runtime codex --scope workspace --workspace /path/to/project --json
bash "$profile_tool" resolve-recovery --runtime codex --scope workspace --workspace /path/to/project --agent executor --model-tier strong --json
bash "$profile_tool" clear --runtime codex --scope workspace --workspace /path/to/project

# Global installation diagnostics and legacy profile cleanup.
bash "$profile_tool" status --runtime codex --scope global --json
bash "$profile_tool" clear --runtime codex --scope global
bash "$profile_tool" list --runtime codex
```

`status` reports profile/install file health and trust eligibility, not workflow run progress or a full native Codex config evaluation. A Codex workspace with no overlay reports that it inherits the model-free global role definitions and parent-session model selection. Workspace `clear` removes the installer-owned workspace role files, managed config block, and project-profile manifest, preserving unrelated `.codex/config.toml` content and every global asset. Codex global status validates its native manifest, role registrations, active managed `AGENTS.md` block, generated model-free roles, critical global support assets, and the marker/content integrity of all recorded discovery skills. Global `clear` regenerates those model-free roles to remove a legacy global profile; it is not a Codex profile-selection workflow. Claude Code and Copilot continue to validate and manage their global profile manifests, generated agents, and sibling support trees. None of these commands reads OpenCode settings.

Codex exports leave machine-level limits unset. Normal full/global installs ensure `agents.max_concurrent_threads_per_session = 8` and `agents.max_depth = 1`, preserve explicit new values, and migrate a numeric legacy `agents.max_threads` value into the supported concurrency key. Codex 0.145.0 uses the new key for V2 concurrency and ignores `agents.max_depth` on V2. Workspace profiles and direct workspace materializations inherit the global values, while exported subagent roles are leaf workers and cannot create nested dispatches. Modernize execution still transitions into Pipeline in place instead of spawning another primary orchestrator. The local role files reference the machine's installed global support root, so the generated workspace profile should normally not be committed. Run `set` once on another machine after its one-time global bootstrap.

The installed marker-owned support tree includes `AGENTS.md`, `agents/`, `modes.json`, `protocols/`, `runtimes/`, `scripts/`, `skills/`, and `tools/`. Its installed profile-manager wrapper supports `set`, `status`, `clear`, and `list` without requiring a source clone. All managed discovery-skill copies remain global at `~/.agents/skills/`; neither a workspace profile nor explicit full workspace materialization installs user skills.

Profiles map roles to `mini`, `standard`, and `strong`; runtime catalogs map those tiers to valid runtime model settings. For Codex, these mappings are emitted only into workspace-local roles; the global roles always omit model settings and inherit the parent session. Claude Code and Copilot retain global profile output. A profile/runtime selects the normal role model and proven tier; the reasoning resolver uses that tier to validate capability and select effort. A separate child-only recovery policy can request one higher profile-approved tier for `executor` or `generalist`, within the profile ceiling and existing retry budget. It never changes the current/main agent, an orchestrator, a reviewer model, or performs a downgrade. See [runtime agent model profiles](docs/runtime-agent-model-profiles.md).

### ChatGPT Web / WebCodex

For explicit `$run-*` entry from ChatGPT Web, use the [copy-ready ChatGPT Web / WebCodex custom-instructions template](docs/chatgpt-webcodex-custom-instructions.md). It keeps the current Web session as orchestrator, preserves the role-directed Job evidence boundary, and permits only controlled current-session role emulation after dispatch failure is known and no active or uncertain execution remains. An optional companion in the same document covers visible external effects and Computer Use: one bounded attempt, interruption handling, and stopping once fresh evidence proves success.

## Modes

The primary Codex entry points are formal skills installed globally under `~/.agents/skills/`. Manifest-backed mode skills adopt the globally installed orchestrator workflow in the current/main agent and never manually load a raw repository role. `$run-adaptive` is a thin skill-only router that selects and adopts the installed Simple, Flow, or Pipeline definition; it does not create an Adaptive role. Every invocation checks current-workspace profile status: a normal unconfigured workspace uses model-free global roles that inherit the parent session, while unverifiable status, orphaned managed config, or non-`ok` file health stops before dispatch. Rerun workspace `set` to repair it or `clear` to return to model-free global roles. A healthy but ineligible profile warns and uses global routing. For a healthy eligible current profile, every run entry retains each role's exact saved `resolved_configuration` from `openai@7` and `openai-gpt6-v1@4`, including configuration identity, version, and digest, and passes that same envelope to the formal shared resolver and trace expectations. The resolver selects effort only, so normal dispatch does not route a raw model. Invoking a skill does not spawn the same-named orchestrator merely to enter the workflow.

| Primary skill | Compatibility alias | Typical use |
|---|---|---|
| `$run-adaptive` | — | Flow-biased engineering router with route-independent presets, prompt-only preparation, and an optional terminal blind UX gate |
| `$run-simple` | `use simple` | One small, clear delivery with minimal ceremony |
| `$run-flow` | `use flow` | Daily engineering, at most five bounded tasks |
| `$run-pipeline` | `use pipeline` | High-risk or multi-module work with reviewer/retry gates |
| `$run-general` | `use general` | Mixed coding, planning, writing, analysis, maintenance, or monetization work |
| `$run-spec` | `use spec` | Review-ready development specification |
| `$run-ci` | `use ci` | CI/CD planning and optional generation |
| `$run-modernize` | `use modernize` | Modernization planning and bounded in-place Pipeline execution |
| `$run-analysis` | `use analysis` | Post-hoc correctness/complexity/robustness analysis |
| `$run-ux` | `use ux` | Profile-aware UX audit with optional blind score gate |
| `$run-committee` | `use committee` | Multi-perspective decision support |

Examples:

```text
$run-adaptive Fix the parser bug and add focused tests
$run-adaptive Fix and locally finalize this task --preset=delivery
$run-adaptive Implement checkout and run one final blind UX gate --ux-gate=90
$run-adaptive Plan the next workflow without executing it --preset=autonomous --prompt=on
$run-flow Fix the parser bug and add focused tests
$run-pipeline 實作跨模組權限變更
$run-ux Blind-test checkout --blind --gate=90 --journey=complete-purchase
$run-committee Compare the two migration designs
```

The managed AGENTS note retains `use <mode>` and the documented Chinese leading forms as compatibility aliases for the matching manifest-backed formal skill. They follow the same workspace-profile preflight, definition-first, and current-agent adoption behavior, but the explicit `$run-*` skills are the recommended interface. `$run-adaptive` is intentionally skill-only and has no `use adaptive` alias or `orchestrator-adaptive` role. `use monetize` remains a compatibility alias for the general workflow; use `$run-general` as the formal skill entry. Compatibility alias routing lives in `modes.json`; skill behavior lives in `skills/run-*/SKILL.md`. There is no `$run-goal` skill or goal mode.

## Workflow controls

### Automatic lint selection

Workflows discover existing lint checks at initialization and resume. For each affected module, agents consult scoped instructions, CI, project scripts and configured local tools in that order. A web package can use its pnpm script while a Python service in the same repository uses Ruff. No setup flag is needed.

For React and Next.js, discovery identifies the owning package, JS/TS language, JSX or TSX inputs, framework versions and candidate checks. Verify ESLint parser and plugin coverage, including React Hooks. Preserve supported legacy `next lint` scripts. Next.js 16 uses the ESLint CLI. Keep `tsc --noEmit` and other required type checks separate.

Shell scripts and supported shebangs suggest ShellCheck, PowerShell scripts and modules suggest PSScriptAnalyzer, and workflow YAML under `.github/workflows/` suggests actionlint. Inspect wrappers, configuration, effective file selection and the actual host and tools before running a check. Discovery hints alone cannot establish coverage.

Web modules can run Stylelint for CSS and SCSS and HTML-Validate for HTML alongside ESLint. For Vue single-file components, Stylelint needs compatible style syntax such as `postcss-html` and support for each style language. HTML-Validate needs an explicit template transform such as `html-validate-vue`. Keep Vue ESLint script and template checks and the separate `vue-tsc` type check.

Implementation workflows run applicable check-only commands before review, reuse current evidence and explain skips. Missing optional tools do not block delivery. Unverified required checks stay visible. Planning stays read-only. Pipeline respects `--no-test` and `--test-only`. Verification never installs tools or auto-fixes files.

See [Lint auto](protocols/LINT_AUTO.md) for selection, scope and failure rules. To inspect candidate sources without executing project scripts, run the bundled locator from the target root with task paths. For a default Codex installation on Linux or macOS, use

```bash
python3 "$HOME/.codex/agents-pipeline/tools/lint-auto.py" -- web/src/app.ts api/main.py
```

### Lint policies and baseline comparison

Select a policy for each affected module without changing the workflow flag or profile. Existing required lint checks and CI enforcement still apply.

| Policy | Use |
| --- | --- |
| Strict | Authorized strict lint enforcement, including on new projects. The ordinary check must pass. |
| Observe | Initial lint adoption on old code or unavailable comparison evidence. Report ordinary lint and observed findings with limitations. |
| Ratchet | Explicitly accept historical lint debt for a named module and require no introduced or unknown diagnostics against its pre-change baseline. Supports ESLint, Ruff, Stylelint, HTML-Validate, ShellCheck, actionlint and PSScriptAnalyzer structured reports, .NET Roslyn SARIF 2.1 and Cargo Clippy JSON Lines. |

For example, a user can request Ratchet for `api/` and explicitly accept its existing Ruff findings. Capture the actual in-scope working state before the first edit or lint setup, including dirty user files. Preserve the returned baseline path and SHA-256 through repairs, retries and same-run resume. Each later accepted run captures its own pre-change state. Unavailable or unsupported comparison evidence gives an Observe report and leaves an accepted Ratchet requirement unverified. An explicitly scoped PR comparison may use a reliable merge-base in an isolated state with equivalent lint evidence.

Prepare an independently reviewed input manifest with the actual command, tool and version, scope, complete source inventory including clean files, effective configuration/dependency/environment files and nonsecret values, and planned additions or deletions. Review the planned path states and full inventory before edits and again afterward. The helper hashes reviewed inputs. Coverage and command selection require independent review. See [Capture structured evidence](protocols/LINT_AUTO.md#capture-structured-evidence) for the manifest and tool-specific proof requirements.

For the reviewed Ruff example, from the repository root with `$evidence` pointing to an existing directory outside lint scope, capture the baseline before edits. Keep the returned prepared SHA-256 as `$prepared_sha256` and freshly review inputs after the authorized check, preserving its actual exit status and unmodified report.

```bash
python3 "$HOME/.codex/agents-pipeline/tools/lint-ratchet.py" prepare \
  --root . --inputs "$evidence/before.reviewed.json" --output "$evidence/before.prepared.json"
# After successful preparation, run the actual reviewed command.
lint_status=0
ruff check --output-format json --no-cache api > "$evidence/before.report.json" 2> "$evidence/before.stderr" || lint_status=$?
# After fresh input review, capture the original report.
python3 "$HOME/.codex/agents-pipeline/tools/lint-ratchet.py" capture \
  --root . --prepared "$evidence/before.prepared.json" --prepared-sha256 "$prepared_sha256" \
  --inputs "$evidence/after-check.reviewed.json" --exit-status "$lint_status" \
  --report "$evidence/before.report.json" --output "$evidence/baseline.json"
```

Repeat preparation and capture after edits using fresh evidence paths and `current.json` as the output. Keep the exact command argv, including any report destination specified in an argument. Use the returned baseline and current hashes below. Before repeating a check, verify a same-run current snapshot against freshly reviewed inputs. Reuse exit 0 establishes equivalence even if ordinary lint failed, and exit 2 means stale or unavailable. Refresh within existing authority or report the limitation. Compare against the same immutable baseline.

```bash
python3 "$HOME/.codex/agents-pipeline/tools/lint-ratchet.py" reuse \
  --root . --inputs "$evidence/fresh.reviewed.json" \
  --snapshot "$evidence/current.json" --snapshot-sha256 "$current_sha256" &&
python3 "$HOME/.codex/agents-pipeline/tools/lint-ratchet.py" compare \
  --baseline "$evidence/baseline.json" --baseline-sha256 "$baseline_sha256" \
  --current "$evidence/current.json" --current-sha256 "$current_sha256"
```

Legacy `--facts` capture remains supported as an alternative to prepared capture.

```bash
python3 "$HOME/.codex/agents-pipeline/tools/lint-ratchet.py" capture \
  --root . --facts "$evidence/before.facts.json" --report "$evidence/before.report.json" \
  --output "$evidence/baseline.json"
```

Comparison exit 0 indicates a comparable result with zero introduced and unknown occurrences, 1 indicates introduced debt, and 2 indicates unavailable comparison evidence. Report the selected policy, ordinary lint exit verdict, comparison outcome, existing/introduced/resolved/unknown counts and evidence limitations separately. Required CI checks keep their own verdicts even when Ratchet passes. Simple uses temporary evidence through review or repair; other execution workflows reuse run-local evidence.

To format a compact summary for each module and tool without rerunning lint, use `summary`. It reports the selected policy, actual ordinary lint status and exit status, comparison outcome, occurrence counts and evidence state. Introduced and unknown findings come first, with up to ten points per classification and omitted counts. Existing and resolved findings are reported by count. Unavailable counts are `null`, and nonzero observed counts from incomplete comparison evidence are partial.

Use `fresh` for new current results and `reused` for independently verified same-run current evidence. For example, after successful reuse and with the existing full `compare` JSON in `current.compare.json`, run

```bash
python3 "$HOME/.codex/agents-pipeline/tools/lint-ratchet.py" summary \
  --module frontend --tool eslint --policy ratchet --state reused \
  --comparison "$evidence/current.compare.json"
```

For ordinary-only Strict or Observe checks, supply the actual `--exit-status` and optional reviewed `--findings-count`. Give a `--reason` for `stale` and `skipped` states and omit old current results. An `unavailable` state requires a reason or actual comparison limitations and can retain known current ordinary results. Summary exit 0 means successful rendering and 2 means invalid input. Preserve the actual ordinary and comparison exits, including required lint and CI failures, while missing or incomparable evidence leaves an accepted Ratchet requirement unverified. Add the concise summary to the existing `TestReport` evidence string array or notes alongside the full comparison, immutable baseline/current references and original acceptance. See [Lint auto reporting](protocols/LINT_AUTO.md#concise-lint-summaries) for the shared protocol.

Use the reviewed local `eslint --format json --no-cache` for [React and Next.js reports](protocols/LINT_AUTO.md#react-and-nextjs-reports), preserving JSX and TSX results and warning limits. A new warning can fail Ratchet even when ESLint exits 0.

For [ShellCheck and actionlint reports](protocols/LINT_AUTO.md#shellcheck-and-actionlint-reports), collect `shellcheck --format=json1` or `actionlint -format '{{json .}}'` on explicit inputs. ShellCheck uses Unicode code-point ranges. Direct actionlint rules use UTF-8 byte positions. Nested ShellCheck or Pyflakes findings at YAML `run` keys lack a reliable script location and make comparison unavailable. Preserve the ordinary check even when collecting direct rules separately.

For [PSScriptAnalyzer reports](protocols/LINT_AUTO.md#psscriptanalyzer-reports), run `tools/lint-psscriptanalyzer.ps1` with `-ReportPath` and explicit files under the reviewed Windows PowerShell 5.1 or PowerShell 7.x host. Keep the same module version and exact `powershell_host` edition and version. The collector verifies source hashes and reports UTF-16 extents. For all three tools expect exit 0 for clean input and 1 for any findings, including informational diagnostics. Failed collection or incomplete analysis cannot establish a comparison.

For [Stylelint and HTML-Validate reports](protocols/LINT_AUTO.md#stylelint-and-html-validate-reports), include every covered file in the manifest, including clean files. Stylelint 18.2 normally emits JSON on stderr. Use `stylelint --formatter json --output-file "$report" src/main.css` and expect exit 0 or 2. HTML-Validate 11.30 omits clean files and can append warning-limit text to stdout. Use `html-validate --formatter "json=$report" src/index.html` and expect exit 0 or 1. Collect a fresh report for each check and independently verify coverage. Errors or excess warnings must explain the nonzero status. Parser failures and incomplete evidence make comparison unavailable.

For .NET and Clippy, prepare the reviewed single compilation unit and complete evaluated source coverage (including clean files). Capture requires proof of actual successful compilation with fresh structured report evidence. Unsupported or incomplete evidence uses Observe reporting. See [Compiler reports](protocols/LINT_AUTO.md#compiler-reports) for the exact unit fields, safe build command examples and format limitations.

### Lint Bootstrap

No new workflow flag or profile is needed. Discovery stays read-only. The existing implementation worker handles approved setup before verification.

| Project state | What happens |
| --- | --- |
| New project with a complete development environment requested | Recheck the scaffold, preserve any built-in lint and include a compatible minimal setup by default. For example, a Vue project can use ESLint and a local `lint` script. |
| Existing project without lint | Propose a tool and the smallest compatible changes. Wait for explicit approval before adopting it. |
| Existing check missing a tool or plugin | With installation permission, restore declared dependencies from the matching lock in a safe local environment. Preserve the manifest, lock and existing configuration. |
| Working or uncertain setup | Reuse a working check. Investigate ambiguous evidence without changing the environment. |

For authorized web setup, the read-only locator can propose local dependencies, scoped configuration and a check-only script for `react`, `nextjs`, `css`, `scss`, `vue-style`, `html` and `vue-template`. Use the owning workspace's package manager and compatible framework versions. For `shell`, `powershell` and `actions` review the proposed check for one explicit file, including the required PowerShell host and module.

Setup requires documented original authority. Downloads and dependency installation require separate permission recorded as `install_ref`. No global installs or automatic upgrades. If a required check cannot run, report it as unverified. Planning, review, test-only runs and skipped verification never trigger bootstrap. See [decision rules and read-only examples](protocols/LINT_AUTO.md#lint-bootstrap-during-implementation).

### Workflow settings

Workflow rigor remains risk-derived. Policy v2 classifies each child as `task_intent -> reasoning class -> selected model capability -> effort`; child-model selection remains profile-owned, while the Codex runtime keeps the provider inherited from the parent session.
An explicit direct request for a registered managed role outside `$run-*` uses the same policy through a lightweight ad-hoc preflight: current-workspace profile health and eligibility select workspace or global role routing, while only a profile/runtime-proven logical tier is passed to the resolver. Uniform raw-model profiles and other unprovable mappings retain their eligible workspace role routing but pass tier `unknown`; the model slug is never used to guess a tier. The resolver runs in adaptive mode; the main agent passes its `dispatch_effort` without a raw model or history fork and verifies the child trace. This direct path does not adopt a workflow or create specs, task lists, manifests, status records, or retry behavior. A role-ceiling or selector conflict stops rather than silently weakening or reassigning the requested role.
TaskList, FlowTaskList, DispatchPlan, and TaskStatus intent fields plus checkpoint reasoning-policy flags are backward-compatible extensions, not a protocol-version bump; the status runtime remains `PROTOCOL_VERSION = 1.0`. Policy/schema 2 / 2.0 applies to ReasoningPolicy, ReasoningDecision, and ReasoningObservation. Intent-less legacy records keep the v1 `cross_module -> deliberative` floor; current intent-bearing records use the v2 `cross_module -> deep` floor.
Policy-v2 role/context objects are canonical managed snapshots. The resolver may use the default adaptive policy for an unlisted role in memory, but AgentStatus reasoning accepts only registered managed roles and binds `agent` to `reasoning.role`. Legacy TaskStatus provenance requires the class/signals pair it describes.
Only `formal_accept_reject` may carry an assurance signal floor, and policy-v2 dispatch contexts are limited to `ad-hoc-review`, `pipeline-review`, and `formal-assurance`; ordinary signals and custom context labels cannot create certification semantics.

Common controls include:

- `--route=auto|simple|flow|pipeline`: Adaptive route selection; `auto` is Flow-biased.
- `--preset=balanced|autonomous|careful|delivery|interactive`: Adaptive run policy; presets do not select the route.
- `--prompt=off|on`: Adaptive prompt-only preparation. `on` performs read-only classification and emits a pinned `$run-adaptive --route=<selected>` prompt without execution or artifacts.
- `--ux-gate=off|<1..100>`: optional `$run-adaptive` terminal blind UX audit after implementation, required product verification/review, cleanup, and terminal helpers complete. It runs once, treats incomplete primary browser evidence as `not_evaluable`, and reports failure reasons without automatically repairing or replaying the engineering workflow.
- `$run-ux --audit-mode=blind|informed`, `--blind`, and `--gate=off|<1..100>`: isolate UX evaluators from source/implementation intent and optionally compare the final 0-100 score against a requested threshold. A gate needs complete primary browser-journey evidence; pass/fail is a UX review result, not release certification.
- `--resume`: resume from a compatible checkpoint.
- `--reasoning=inherit|shadow|adaptive`: child-spawn effort policy for Adaptive, Simple, Flow, and Pipeline. Fresh `$run-adaptive` execution defaults to `adaptive`; direct Simple/Flow/Pipeline entry points and the underlying policy default remain `inherit`. Explicit flags and persisted resume state win. `inherit` retains classification metadata but never applies a selector, so exact overrides and strict assurance conflict. `shadow` computes requested effort without applying it; strict assurance conflicts, while an ordinary shadowed review-max request remains unenforced until runtime evidence exists and conflicts if that evidence mismatches. `adaptive` requests the selector and verifies local Codex child traces before claiming the effective-effort contract was enforced. A matching child effort may still be observationally indistinguishable from parent inheritance when both values are equal; the helper reports that as `selector_evidence=matches_parent`, not selector causality. A non-strict, non-exact unavailable selector may be `degraded`; strict/exact requests conflict. Observed effort above the workspace ceiling conflicts in every mode; adaptive effort below dispatch also conflicts, while within-ceiling overprovisioning is explicitly degraded. See the central policy for capability rows and the deliberate deep compatibility exception.
- `--capability-recovery=off|shadow|auto`: one task-scoped model-tier recovery for `executor` or `generalist` after the same material reasoning failure repeats without progress. Direct Simple/Flow/Pipeline default to `off`; fresh Adaptive `autonomous` and `delivery` default to `auto`, while the other presets default to `off`. The uplift is one tier step within the active profile ceiling, consumes an existing recovery opportunity, and requires native model/effort trace verification in `auto`. Operational failures never trigger it or consume repair budget.
- `--review=off|on|max`: reviewer policy for Adaptive and the supported engineering workflows. `on` uses the run reasoning policy, while `max` is an exact reviewer-only effort override for every bounded review and re-review. Any runtime or observed fallback away from the resulting exact request conflicts. It keeps ordinary review deep; it does not certify the work, change the profile-selected reviewer model, or affect executors, test runners, or the main orchestrator. Simple uses a bounded ad-hoc gate, Flow uses its optional gate, and Pipeline is mandatory and rejects `off`.
- `--max-retry=<n>`: cap workflow repair rounds; it is not model reasoning effort.
- `--confirm` / `--verbose`: add stage/task pauses.
- `--autopilot` / `--full-auto`: non-interactive bounded execution with hard-blocker safeguards.
- `--commit=off|before|after`: optional bounded Git helper lane.
- `--compress`: write a reusable context pack.
- `--force-scout` / `--skip-scout`: override evidence-driven repo scouting.

The canonical semantics live in each orchestrator definition and `protocols/PIPELINE_PROTOCOL.md`.

Adaptive first normalizes preset plus explicit policy overrides, then selects Simple, Flow, or Pipeline from task complexity alone, and finally maps the same policy to that workflow. Review, scout, kanban, commit, handoff, interaction, and full-auto policy do not force Flow. `--resume` follows the persisted Flow/Pipeline orchestrator, and Pipeline still rejects `--review=off`. Materially underestimated work may promote Simple -> Flow -> Pipeline while preserving and reapplying the policy; operational errors and localized bugs are not promotion reasons.

For resumable Flow/Pipeline runs, Adaptive persists the selected preset plus its expanded effective flags. Resume keeps that preset locked: omit it or repeat the same value, then use individual flags for deliberate overrides. A different preset requires a fresh run so stale preset-owned values cannot leak across policies.

| Adaptive preset | Policy |
|---|---|
| `balanced` | Selected workflow defaults and risk-derived rigor |
| `autonomous` | Full-auto behavior plus bounded child capability recovery within existing safety and repair bounds |
| `careful` | Focused scouting plus review |
| `delivery` | Full-auto, bounded child capability recovery, review, kanban auto-sync, and one safe local commit after success |
| `interactive` | Confirm and verbose interaction |

All presets remain Simple-eligible. Under Simple, Adaptive applies requested policy as a bounded wrapper: optional focused scout/commit-before, one Simple core execution, at most one ad-hoc reviewer repair and re-review, then requested handoff, kanban, and commit-after helpers. The Simple core still creates no ProblemSpec, task list, checkpoint, status, or retry loop. Under Flow and Pipeline, Adaptive expands the same policy into their native flags. On a fresh run, standalone Adaptive `--full-auto` remains a compatibility form of `--preset=autonomous` when no explicit preset is present and normalizes to that preset without duplicating the flag; with an explicit preset it remains an individual override. On resume, `--full-auto` is always a current override of the locked preset rather than a preset change. Explicit individual flags override preset values, subject to workflow hard safety gates.

For example, `--preset=delivery` retains the familiar `--full-auto --review=on --kanban=auto --commit=after` policy without forcing a route. A parser bug plus focused tests selects Flow first, then receives those Flow controls; a typo may remain Simple and receive the bounded equivalent wrapper.

The agents_pipeline `reviewer` custom role is separate from Codex's native `/review` command. `$run-* --review=*` dispatches the registered cross-runtime role and follows the workflow ReviewReport contract; `/review` uses Codex's native Git diff/branch/commit review experience. For a standalone cross-runtime review without Flow or Pipeline, ask the current agent to dispatch `reviewer` in `mode = ad_hoc` with explicit targets.

Flow keeps three separate bounded controls: up to two operational retries that make no implementation/content change, task-local `repair_budget` of `0..2` additional modify-and-verify cycles after the first attempt, and one total Flow-level recovery re-dispatch per run. Tool calls, CLI mistakes, permission/network/service failures, and other operational problems never consume repair budget. Local repair stops when its budget is exhausted, scope would expand, or two repair attempts make no meaningful progress; a repeated failure signature is conclusive only after three consecutive attempts. Reviewer repair remains a separate single targeted repair plus one re-review.

Before repair, reviewer followup, capability recovery, or a new Goal continuation round, the workflow applies `protocols/MATERIALITY_GATE.md`: an original goal condition must remain unmet, concrete evidence must prove it, and leaving it unchanged must have practical impact. Material reasoning retries carry the prior attempt's effective class and recover effort before model capability: a deep child can automatically move from `xhigh` to `max` on the same model through `recovery_boost`, without pretending that the user supplied an explicit override. Goal continuation first resumes a compatible run and skips completed stages; if resume is impossible, it starts only a narrow remaining-work run with a concrete strategy delta. A full fresh run requires changed requirements, a globally invalid plan, or justified workflow promotion. Budget exhaustion alone does not replay the full workflow. P3 suggestions, wording preferences, speculative hardening, and optional improvements stay optional and do not trigger work or consume a budget. Pipeline task-local repair budgets are one cycle for low-risk/S work and two cycles for medium-risk/M or high-risk/L work. Budgets are upper bounds, not quotas; once the original requirements and material verification pass, the workflow freezes scope and finishes. Final summaries translate internal workflow terms into concise language that matches the user.

ProblemSpec/DevSpec 1.1 records whether blocking acceptance criteria come from the explicit user request, an existing repository contract, or evidenced necessary compatibility. Specs, plans, TaskLists, Definitions of Done, test plans, and review findings remain derivative: repeating an assumption or workflow suggestion does not turn it into original scope. Generated validation defaults to `workflow_suggested`; it may expose a real product defect but cannot block merely because the suggested check is absent.

Product tests and fixtures are ordinary verification. Validation infrastructure such as harness frameworks, validator generators, certification wrappers, test orchestrators, and proof machinery is forbidden by default. A TaskList or FlowTaskList must record prior explicit-user authorization or an independently established repository contract that predates the workflow; same-run artifacts, executors, failed harnesses, retries, recovery, and reviewers cannot add that authority without separate user approval. Legacy 1.0 payloads remain usable: omitted authorization means false, and the orchestrator reconciles missing provenance against the original request or pre-workflow repository evidence.

## Runtime-neutral status writer

Orchestrators emit semantic events through one CLI:

```bash
node tools/status-event.js \
  --event run.started \
  --payload-json '{"output_root":".pipeline-output","run_id":"run-1","orchestrator":"orchestrator-flow","user_prompt":"Implement the requested change"}'
```

Batch task/agent deltas with `--event batch`. The CLI also accepts `--payload-file <path|->` and `--stdin`. Successful output is JSON; exit code `2` is an input error and `3` is a runtime/projection/filesystem error.

IDs are safe filesystem basenames, fresh starts cannot reuse an existing `run_id`, and resume validates the persisted run identity plus expected orchestrator.
Use `checkpoint.updated` with a non-empty `flags` delta when derived state must be persisted during a stage; unlike `stage.completed`, it does not advance `current_stage` or append a completed stage.

Canonical files remain:

```text
<output_root>/<run_id>/checkpoint.json
<output_root>/<run_id>/status/run-status.json
<output_root>/<run_id>/status/tasks/<task_id>.json
<output_root>/<run_id>/status/agents/<agent_id>.json
```

See [status writer spec](docs/status-writer-spec.md).

## Validation

The full commands below are for a source checkout. Published installer bundles intentionally omit the repository test suite and test-only root fixtures; the release workflow runs this full cross-platform CI before it builds and publishes a bundle.

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/validate-orchestrator-contracts.py
python3 scripts/validate-helper-contracts.py
python3 scripts/validate-reviewer-retry-guidance.py
python3 scripts/validate-status-emission-guidance.py
python3 scripts/validate-skill-frontmatter.py
python3 scripts/update-agent-model-sets.py --check
node --test tests/status-runtime.test.js tests/reasoning-policy.test.js tests/capability-recovery.test.js tests/codex-child-trace.test.js
node scripts/validate-status-runtime-smoke.cjs
```

Exporter smoke checks:

```bash
python3 scripts/export-codex-agents.py --source-agents agents --target-dir .tmp-codex --strict --dry-run
python3 scripts/export-claude-agents.py --source-agents agents --target-dir .tmp-claude --strict --dry-run
python3 scripts/export-copilot-agents.py --source-agents agents --target-dir .tmp-copilot --strict --dry-run
```

Schema example:

```bash
python3 tools/validate-schema.py \
  --schema protocols/schemas/run-status.schema.json \
  --input protocols/examples/status-layout.run-only.valid/run-status.json \
  --require-jsonschema
```

## Documentation

- [Contributing](CONTRIBUTING.md)
- [Codex mapping](docs/codex-mapping.md)
- [Reasoning policy protocol](protocols/REASONING_POLICY.md)
- [Adaptive reasoning and model-capability roadmap](docs/adaptive-reasoning-and-model-routing-roadmap.md)
- [Claude Code mapping](docs/claude-mapping.md)
- [Copilot mapping](docs/copilot-mapping.md)
- [Developer install](docs/developer-install.md)
- [Compatibility](COMPATIBILITY.md)
- [Protocol summary](protocols/PROTOCOL_SUMMARY.md)
- [Security policy](SECURITY.md)

## Legacy OpenCode V1 support

<!-- BEGIN legacy-opencode-v0.26.1 -->

The OpenCode V1 workflow distribution is frozen at [`v0.26.1`](https://github.com/bohewu/agents_pipeline/tree/v0.26.1).

<!-- END legacy-opencode-v0.26.1 -->

## Release

The release workflow builds `agents-pipeline-bundle-v<version>.tar.gz` and `.zip`, plus checksums and attestations. The bundle includes the neutral source, runtime adapters, model catalogs, interactive profile manager, and status writer, including the OpenCode V2 installer and workspace profiles.

See [CHANGELOG.md](CHANGELOG.md) for version history.
