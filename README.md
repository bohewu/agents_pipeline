# Multi-Agent Pipeline

Codex-first multi-agent workflows with workspace model profiles, reusable Antigravity CLI skills, best-effort agents for Claude Code and GitHub Copilot, and experimental OpenCode V2 profiles.

## Quick links

- [Install globally once](#install-globally-once-from-a-release)
- [Install and update Antigravity CLI skills](#antigravity-cli-skills)
- [Codex workspace profile](#codex-workspace-profile)
- [Start a workflow in Codex](#modes)
- [Globally installed skills](#globally-installed-skills)
- [Interactive profile manager](#interactive-runtime-and-model-profile-setup)
- [Workspace trust and eligibility](#workspace-trust-and-eligibility)
- [OpenCode V2 workspace profiles](#opencode-v2-workspace-profiles)
- [Runtime profile details](docs/runtime-agent-model-profiles.md#codex-workspace-profile)
- [GPT-6 routing guidance](docs/codex-gpt6-routing-guidance.md)
- [Compatibility matrix](COMPATIBILITY.md#runtime-profile-manager-compatibility)
- [Explicit full workspace materialization](docs/developer-install.md#explicit-workspace-materialization-compatibility)

## Install globally once from a release

Use the bootstrap for your runtime and operating system. Rerun it with the new published tag to update the same installation. The bootstrap checks the bundle checksum and uses GitHub Artifact Attestation when supported by your GitHub CLI. Use the dry run to preview a custom target. [Download and verification details](docs/external-dependencies.md)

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

### Antigravity CLI skills

From a source checkout or a verified release bundle extracted to a location you can keep, run this command with Python 3.11 or later. On Windows, substitute `py -3` or `python`.

```sh
python3 scripts/sync-codex-skills.py --runtime antigravity
```

To update, run the command again from the newer checkout or bundle. It installs nine capability skills to `~/.gemini/config/skills/`. Start a new `agy` session and enter `/design-system-advisor <task>` to invoke the advisor.

Formal `run-*` workflows are supported on Codex. Antigravity may also discover their Markdown through the shared `~/.agents/skills/` directory on a machine with Codex. [Antigravity Skill discovery](https://antigravity.google/docs/skills/)

See the [Antigravity developer install](docs/developer-install.md#antigravity-cli-skills) for a dry run, project-local installation, and update behavior.

### Developer install from a clone

Use the [developer install guide](docs/developer-install.md) to preview and install from a checkout. Rerun the installer to refresh managed copies after source changes, then start a new session to check discovery. The [manual smoke cases](docs/non-orchestrator-skill-smoke-tests.md) cover skill and workflow behavior.

## Interactive runtime and model-profile setup

From the project directory, open the installed profile manager:

```bash
bash "$HOME/.codex/agents-pipeline/scripts/agent-profile.sh"
```

```powershell
pwsh -File "$HOME\.codex\agents-pipeline\scripts\agent-profile.ps1"
```

The menu offers `set`, `status`, `clear`, and `list`. Applicable Codex actions default to the current workspace. See the [runtime profile guide](docs/runtime-agent-model-profiles.md#interactive-quick-start) for automation and global diagnostics.

### Codex workspace profile

Workspace profiles are optional. Without one, roles inherit the parent Codex session's model. To set a profile in the menu, choose **set → Codex → workspace → your project → balanced → openai**. You can also run:

```bash
profile_tool="$HOME/.codex/agents-pipeline/scripts/agent-profile.sh"
bash "$profile_tool" set balanced --runtime codex --scope workspace --workspace /path/to/project --model-set openai
bash "$profile_tool" status --runtime codex --scope workspace --workspace /path/to/project --json
```

After a global update, rerun `set` for the workspaces you want to refresh, using each workspace's existing profile and model set. See the [PowerShell and automation examples](docs/runtime-agent-model-profiles.md#codex-workspace-profile) and [premium-strong profile](docs/runtime-agent-model-profiles.md#opt-in-to-premium-strong).

#### Workspace trust and eligibility

Open the repository in Codex and approve its normal trust prompt to activate the project configuration layer. Verify a configured profile with workspace `status`. The expected values are `health: ok`, `profile_eligibility: eligible`, and `catalog_state: current`. [Trust and refresh rules](docs/runtime-agent-model-profiles.md#workspace-trust-and-eligibility)

## Modes

Open Codex in your project and invoke a workflow skill in the current session. Use `$run-adaptive` to choose Simple, Flow, or Pipeline from the task, or select a workflow directly.

```text
$run-adaptive Fix the parser bug and add focused tests
$run-adaptive Prepare a workflow prompt for the parser fix --prompt=on
$run-flow Add a new export option
$run-ux Blind-test checkout --blind --gate=90 --journey=complete-purchase
```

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

The compatibility aliases use the same installed definitions and workspace checks. See the [Codex mode mapping](docs/codex-mapping.md#global-custom-instructions-snippet) for Chinese forms and alias details, and the [profile-aware workflow guide](docs/runtime-agent-model-profiles.md#profile-aware-workflow-skills) for preflight, routing, and trust behavior.

### ChatGPT Web / WebCodex

For explicit `$run-*` entry from ChatGPT Web, use the [copy-ready ChatGPT Web / WebCodex custom-instructions template](docs/chatgpt-webcodex-custom-instructions.md). The optional companion covers visible external effects and Computer Use.

## Support policy

| Runtime | Level | Contract |
|---|---|---|
| Codex | Tier 1 | Primary installer, documentation, workflow development, and CI validation |
| Claude Code | Tier 2 | Generated subagent files and export/install smoke validation |
| GitHub Copilot | Tier 2 | Generated custom agents and export/install smoke validation |
| Antigravity CLI | Tier 2 | [Native capability skills](#antigravity-cli-skills) |
| OpenCode V2 | Experimental | [Leaf subagents and workspace model profiles](#opencode-v2-workspace-profiles) |

See [runtime support and compatibility](COMPATIBILITY.md#runtime-support) for each adapter's scope.

### Globally installed skills

The default Codex bootstrap publishes 20 skills under `~/.agents/skills/`. The eleven workflow skills are listed under [Modes](#modes). The nine capability skills are:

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

See the [developer install guide](docs/developer-install.md#codex-install) for the installed layout, ownership, update, and backup behavior.

#### Use Antigravity Exec and OpenCode Exec across harnesses

Use `$agy-exec <task>` or `$opencode-exec <task>` in Codex to hand off one bounded task to an authenticated CLI. See the [caller commands and model-selection rules](docs/developer-install.md#cli-handoff-skills).

### Optional Decide setup

Set up a dedicated project API key through the local terminal menu before your first live `$decide` request. The [setup and rotation guide](skills/decide/references/setup.md) covers the installed and source entry points, stored binding, and offline dry run. The [skill](skills/decide/SKILL.md) contains request examples and limits.

## OpenCode V2 workspace profiles

The experimental adapter installs leaf subagents globally and selects their models through a project-local profile. See the [OpenCode V2 install and profile guide](docs/developer-install.md#opencode-v2-workspace-profiles) for setup, updates, model variants, and clear commands.

## Workflow controls

### Workflow settings

Use the [Codex workflow controls reference](docs/codex-mapping.md#workflow-controls) for presets, prompt mode, review, retry, and UX gates. The [Adaptive skill](skills/run-adaptive/SKILL.md) defines routing and `--resume` behavior.

Adaptive saves the preset for a resumable Flow or Pipeline run. Resume keeps that preset locked. A different preset requires a fresh run. On resume, `--full-auto` is always a current override.

Direct ad-hoc managed-role dispatch uses adaptive effort, passes tier `unknown` when the runtime cannot prove it, and creates no workflow artifacts. [Ad-hoc dispatch contract](protocols/REASONING_POLICY.md#ad-hoc-managed-role-dispatch)

### Automatic lint selection

Workflows inspect the checks already configured for each affected module and keep required CI checks in scope. See the [lint discovery and verification protocol](protocols/LINT_AUTO.md).

### Lint policies and baseline comparison

For Strict, Observe, and Ratchet, see [module policies](protocols/LINT_AUTO.md#lint-policy-per-module), the [capture and compare example](protocols/LINT_AUTO.md#capture-and-compare-example), [evidence reuse](protocols/LINT_AUTO.md#verify-current-evidence-reuse), and [concise lint summaries](protocols/LINT_AUTO.md#concise-lint-summaries).

### Lint Bootstrap

When an existing lint setup is missing or incomplete, use the [bootstrap decision rules](protocols/LINT_AUTO.md#lint-bootstrap-during-implementation) for discovery, setup authority, and permission to install dependencies.

## Current architecture

Reusable roles, skills, and protocols live in a single source tree. Codex installs a global support copy with model-free roles. A workspace profile adds the project-specific role layer, and the current Codex session owns workflow execution. [Runtime-neutral source contract](COMPATIBILITY.md#runtime-neutral-source-contract)

## Repository layout

See the [source layout in the developer guide](docs/developer-install.md#source-layout) for the main directories and generated runtime files.

## Runtime-neutral status writer

The shared Node CLI writes workflow checkpoints and run, task, and agent status under the selected output root. See the [CLI and status contract](docs/status-writer-spec.md) for commands, output paths, errors, and resume behavior.

## Validation

Run repository checks from a source checkout. See [local validation](CONTRIBUTING.md#local-validation) and [focused developer checks](docs/developer-install.md#focused-developer-checks) for the test suite, exports, and schema checks. To verify README release examples against `VERSION`, run:

```bash
python3 scripts/sync-readme-version.py --check
```

## Documentation

- [Contributing](CONTRIBUTING.md)
- [Compatibility](COMPATIBILITY.md)
- [Developer install](docs/developer-install.md)
- [Codex mapping](docs/codex-mapping.md)
- [Claude Code mapping](docs/claude-mapping.md)
- [Copilot mapping](docs/copilot-mapping.md)
- [Protocol summary](protocols/PROTOCOL_SUMMARY.md)
- [Reasoning policy protocol](protocols/REASONING_POLICY.md)
- [Adaptive reasoning and model-capability roadmap](docs/adaptive-reasoning-and-model-routing-roadmap.md)
- [Security policy](SECURITY.md)

## Legacy OpenCode V1 support

<!-- BEGIN legacy-opencode-v0.26.1 -->

The OpenCode V1 workflow distribution is frozen at [`v0.26.1`](https://github.com/bohewu/agents_pipeline/tree/v0.26.1).

<!-- END legacy-opencode-v0.26.1 -->

## Release

The release workflow publishes `agents-pipeline-bundle-v<version>.tar.gz` and `.zip` with checksums and attestations. See [release changes](CONTRIBUTING.md#release-changes) for version and publication requirements.
