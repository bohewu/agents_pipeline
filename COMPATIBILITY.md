# Compatibility

## Runtime support

This repository is Codex-first and uses one runtime-neutral source tree.

| Runtime | Support level | Maintained contract |
|---|---|---|
| Codex | Tier 1 / first-class | Primary installer, generated role configuration, neutral support-tree installation, workflow behavior, and CI validation |
| Claude Code | Tier 2 / best-effort | Generated agent Markdown, installer/export validation, and bounded runner guidance |
| GitHub Copilot | Tier 2 / best-effort | Generated custom-agent files plus installer/export validation |
| Antigravity CLI | Tier 2 / best-effort | Native discovery and slash invocation for managed capability skills |
| OpenCode V2 | Experimental | Generated leaf subagents and workspace model overlays, checked on OpenCode 2.4.3 |

Tier 2 means format and basic workflow adaptation, not feature parity. A successful export does not guarantee identical delegation depth, tools, permissions, sandbox behavior, runtime-native commands, model availability, or status/checkpoint integration.

The OpenCode V1 workflow distribution is frozen at [`v0.26.1`](https://github.com/bohewu/agents_pipeline/releases/tag/v0.26.1). See the [V2 workspace profile contract](docs/developer-install.md#opencode-v2-workspace-profiles).

Antigravity CLI uses the existing skill synchronizer with a capability-only catalog and a native discovery root. See [installation and update instructions](docs/developer-install.md#antigravity-cli-skills).

## Runtime-neutral source contract

Current canonical sources are:

- `agents/` for role prompts
- `modes.json` for supported modes and aliases
- `protocols/` for schemas, examples, and workflow contracts
- `skills/` for reusable skills
- `tools/` for shared local tooling
- `runtimes/<runtime>/model-sets/` for optional runtime model catalogs

Generated Codex TOML, Claude agent Markdown, and Copilot `*.agent.md` files are outputs and must not become competing sources of truth.

## Contributor requirements

- Python 3.11+
  - exporters, installer helpers, model-profile handling, schema validation, and Python tests
- Node.js 18+
  - neutral status/checkpoint CLI, atomic writer/projector tests, and smoke harnesses
- Bash on macOS/Linux or PowerShell 7+ on Windows
  - supported installer and release-bootstrap paths

Full cross-platform changes should exercise both shell families. Linux-only validation does not prove PowerShell argument or filesystem parity.

## Codex requirements

- Codex CLI 0.145.0 or newer for the managed multi-agent V2 feature flag and per-spawn reasoning selector
- A valid local login
- A writable global Codex home, normally `~/.codex`
- Support for the generated role configuration used by this repository
- Node.js 18+ when status/checkpoint-capable modes invoke the installed neutral writer

Codex CLI 0.145.0 remains the minimum feature baseline for the repository's managed multi-agent V2 contract. For [ChatGPT sign-in](https://help.openai.com/en/articles/20001275-chatgpt-work-and-codex), GPT-6.3 Astra requires Codex CLI 0.177.1 or newer and GPT-6.2 Sol requires 0.166.0 or newer.

The Codex installer synchronizes the marker-owned neutral support tree under `<codex-home>/agents-pipeline/` and rewrites generated references to it. The tree contains `AGENTS.md`, `agents/`, `modes.json`, `protocols/`, `runtimes/`, `scripts/`, `skills/`, and `tools/`; its installed profile-manager wrapper supports `set`, `status`, `clear`, and `list` without a source clone. The installer preserves unrelated Codex configuration while replacing only repository-managed definitions and marker-owned support files; an unmarked same-named support directory causes a safe refusal.

For the default global Codex target (`~/.codex`), the installer publishes 20 managed skills under `~/.agents/skills/`: eleven formal workflow skills and nine reusable capability skills. Each carries `.agents-pipeline-skill.json` with a content digest; updates are rollback-capable and replace each directory atomically. Unowned, corrupt-marker, linked, or junction-backed targets cause a safe refusal, while modified marker-owned copies are preserved outside the discovery root before repair. `$run-adaptive` is skill-only and selects an existing Simple, Flow, or Pipeline workflow without creating a role. A custom/test Codex home publishes skills only when `--user-skills-root` / `-UserSkillsRoot` is supplied. Direct workspace materialization never installs user skills, and there is no `run-goal` skill.

The support-tree update is rollback-capable and uses atomic renames for its individual moves; every installer-managed file is written with an atomic same-directory replacement. The two-move tree update and complete multi-file install are not single filesystem transactions, so an interruption can temporarily leave a backup or mixed generated versions; rerunning the same installer is the supported idempotent recovery path.

Global Codex roles never contain generated model or provider overrides; they inherit model and reasoning selection from the parent Codex session. Workspace profiles may select the child model, but Codex 0.149+ keeps the provider and endpoints parent-owned. Codex model profiles are workspace-only, and workflow flags do not emulate Codex reasoning controls.

## Runtime profile-manager compatibility

The runtime-neutral profile manager is installed with the global support tree. The primary entrypoints are `~/.codex/agents-pipeline/scripts/agent-profile.sh` on macOS/Linux and `~/.codex/agents-pipeline/scripts/agent-profile.ps1` on Windows. In a TTY it presents numbered action, runtime, scope when applicable, a workspace path when needed, profile, and model-set choices. Codex `set` is workspace-only; Codex global `status` and `clear` are retained for installation diagnostics and legacy profile cleanup. Claude Code and Copilot profiles remain global-only. In a non-TTY it never prompts: automation must provide the action and all required runtime/scope/profile/model choices explicitly.

The supported profile behavior is:

| Runtime | Project profile behavior | Global definitions/support |
|---|---|---|
| Codex | Profile-specific `.codex/agents/*.toml`, managed `.codex/config.toml`, and `.agents-pipeline-project-profile.json`; no local support tree | Model-free `~/.codex/agents/` plus `~/.codex/agents-pipeline/`; roles inherit the parent session |
| Claude Code | Not supported by the profile manager | `~/.claude/agents/`, `~/.claude/CLAUDE.md`, and `~/.claude/agents-pipeline/` |
| GitHub Copilot | Not supported by the profile manager | `~/.copilot/agents/` and `~/.copilot/agents-pipeline/` |
| OpenCode V2 | Managed native JSONC model overlay | Model-free Markdown in `~/.config/opencode/agents/agents-pipeline/` |

Codex project `set` renders the selected roles directly into the project's `.codex/agents/` from the globally installed exporter, neutral sources, profile, and Codex model catalog, then writes a managed per-role `config_file` block that references those local files. It does not read/copy active global roles or create project-local `agents-pipeline/`, skills, scripts, protocols, tools, or another support tree. Project `clear` removes only installer-owned local roles, that managed block, and the manifest, preserving unrelated project configuration and all global assets. Workspace operations never mutate the model-free global roles. A project with no profile uses those global definitions and inherits the parent session's model selection without setup.

Codex activates the workspace layer only when its effective project trust permits it. Profile setup never grants trust; workspace status reports file `health`, `project_trust`, and `profile_eligibility` independently. For a linked Git worktree without its own trust entry, the profile manager asks Codex `config/read` whether that worktree's `.codex` layer is enabled. Codex 0.156.1 may use the verified main Git checkout as the trust identity; an unavailable or inconclusive read remains `unknown` and ineligible. Eligibility describes the trust gate, while Codex remains authoritative for full effective-config parsing and routing.

Treat every Codex worktree as its own effective workspace for profile verification. Do not assume that a source checkout's trust state, managed `.codex/config.toml`, role bindings, or profile eligibility applies to a newly created worktree. Codex resolves a linked worktree's effective trust through its own Git metadata checks; this does not copy the source checkout's profile. Before managed dispatch there, run the installed workspace `status --json` flow and verify the same health, effective trust, catalog, and worktree-local binding conditions used for an ordinary checkout.

For a new disposable detached worktree used by a Web session agent Job, `health = ok`, `catalog_state = inherit`, `profile_eligibility = not_configured`, `project_trust = unknown`, and absent local role TOML are a normal initial state. When source profile reuse is required, obtain its profile/model-set from a verified source snapshot, set only the disposable worktree, and recheck for `health = ok`, `catalog_state = current`, `profile_eligibility = eligible`, `project_trust = trusted`, and `configuration_compatibility = current` before inspecting local bindings. Guard optional file probes against expected absence. The source Project Session does not become the new worktree Project's recording Session; use the bootstrap-returned Session, and re-observe an uncertain bootstrap before creating anything else. Project/session mismatch remains fail-closed. WebCodex `run_process` accepts a native executable and literal argv; shell syntax belongs in `run_shell` or a script surface, including `bash -lc` and `sh -c` command modes. A pre-start interface rejection is not a Job dispatch.

Manifest-backed `$run-*` skills adopt the globally installed workflow definition and never manually load raw repository roles; `$run-adaptive` selects among the three installed engineering definitions in place, then maps its route-independent preset/policy to that workflow. Every preset remains Simple-eligible through a bounded Adaptive wrapper, while Flow and Pipeline use native controls. Before dispatch, their workspace-profile preflight fails closed when status cannot be verified or file `health` is not `ok`; Adaptive prompt-only generation warns without dispatching. A healthy but ineligible profile warns and safely uses global routing. After that gate, effective Codex configuration can apply an eligible workspace profile to dispatched role names, preserving project-specific resource routing without a project-local skill copy. Managed `use <mode>` forms remain compatibility aliases for manifest-backed modes and follow the same preflight.

Global Codex status uses `~/.codex/.agents-pipeline-codex-manifest.json`; global `clear` is available to regenerate model-free roles and remove legacy global profile state. Neither command selects a Codex model profile. Claude Code and Copilot use the runtime-tagged common manifest in their global agent target and retain global profile selection. Status rejects unsafe managed paths and reports missing generated output. `install` remains only a deprecated compatibility alias for `set` where `set` is supported.

Codex exporters omit machine-wide limits. The full/global installer ensures `agents.max_concurrent_threads_per_session = 8` and `agents.max_depth = 1`, preserves explicit new values, and migrates numeric legacy `agents.max_threads` values. Codex 0.145.0 uses the new concurrency key but ignores `agents.max_depth` on V2. Workspace configs inherit the global values. Formal skills keep primary workflow control in the current/main agent, and exported subagent roles are leaf workers so they cannot create nested dispatches.

Direct workspace installers remain available as explicit materialization compatibility. They copy complete generated definitions and support trees into a project and are not profile-only. This is the only workspace path for Claude Code and Copilot; the Codex path still does not publish user skills.

Profile-manager `status` and `--json` describe installed role/profile state. For global Codex they report the model-free installation and any legacy state; for a Codex workspace or the Tier 2 runtimes they also describe installed model routing. They do not describe a running workflow. Workflow status remains the independent Node.js status/checkpoint contract below.

Codex named workspace profiles use the sole built-in `openai@7` / `openai-gpt6-v1@4` catalog/projection pair, mapping GPT-6 Luna / GPT-6.2 Sol / GPT-6.3 Astra to mini/standard/strong. A workspace manifest records its profile, mapping, projection, and resolved bindings. Previously saved `openai@6` / `openai-gpt6-v1@3`, `openai@5` / `openai-gpt6-v1@2`, `openai@4` / `openai-gpt6-v1@1`, `openai@3`, LSA v1/v2, and `openai-legacy@2` overlays are diagnosed as pinned or retired and require an explicit workspace `set --model-set openai` before new dispatch; they cannot hot-reload a running workflow or resume under a different identity. `clear` restores parent-session inheritance. See [runtime profile details](docs/runtime-agent-model-profiles.md#versioned-codex-model-sets) for commands and the `low` limits.

`status` is configuration evidence, not a live child trace. Only adaptive dispatch requests an effort selector; a projection can be reported applied only after matching trace evidence. `inherit` and `shadow` do not prove that the selected projection or effort ran. Uniform, no-profile, ineligible, and unknown configurations never infer a tier or a policy-v3 projection from a model name.

After upgrading Codex, verify the active runtime path before relying on routing claims. A successful spawn is not proof that the expected role, model, or reasoning effort ran; confirm a representative managed child with the existing trace helper. When the Codex installation uses a daemon-backed execution path, also verify that the runtime serving the session reflects the intended upgrade rather than assuming the front-end CLI version alone proves it.

## Claude Code compatibility

- Claude Code must support project/global custom agent Markdown for the selected install target.
- Supported model-profile values use runtime aliases such as `inherit`, `haiku`, `sonnet`, and `opus`; actual model resolution belongs to Claude Code.
- Nested orchestration, tool names, permissions, and background behavior may differ from Codex.
- Validate workflows that depend on status/checkpoint writes, browser/process resources, or multi-level delegation.

## GitHub Copilot compatibility

- The selected Copilot surface must support the generated custom-agent format.
- Model names in optional profiles must match names offered by that surface.
- Copilot CLI, VS Code, and hosted agent surfaces do not necessarily expose identical tools or orchestration behavior.
- Validate workflows that depend on status/checkpoint writes, runtime-specific commands, or parallel delegation.

## Neutral status/checkpoint compatibility

`tools/status-event.js` and `tools/status-runtime/` require only Node.js and local filesystem access. The event vocabulary, JSON projection, batch format, resume selection, and exit codes are runtime-independent.

Compatibility limits:

- the current writer is single-writer per run; concurrent processes can race even though each file replacement is atomic
- output locations must be writable
- callers must serialize events or flush parallel results as one ordered batch
- consumers must use the canonical schemas in `protocols/schemas/`

See `docs/status-writer-spec.md` for the complete contract.

## Optional dependencies

- GitHub CLI (`gh`) enables release artifact attestation verification.
- The `jsonschema` Python package provides full local schema-validation parity where the lightweight validator is insufficient.
- Optional runtime model profiles require the named models to exist and be available to the authenticated account.

## Host assumptions

- macOS/Linux release bootstraps expect `curl`, `tar`, and `sha256sum` or `shasum`.
- Windows release bootstraps expect PowerShell 7+ and standard .NET archive/hash support.
- Anonymous GitHub Releases API limits apply to the supported bootstraps.
- Filesystem semantics must support creating directories and replacing files; the writer includes bounded retry handling for common Windows rename behavior.

## Common incompatibilities

- Python missing or older than 3.11
- Node.js missing or older than 18
- PowerShell 5.x instead of PowerShell 7+
- missing or expired target-runtime authentication
- unavailable model named by an optional profile
- expecting a Tier 2 export to reproduce every Codex feature
- running a generated role without its referenced support assets
- parallel status writers targeting the same run
- installing a mutable `latest` release when reproducibility requires a pinned tag

## Practical guidance

- Use the Codex installer for the fully supported path.
- Treat Claude Code and Copilot as bounded compatibility exports and test the exact workflow you rely on.
- Use `docs/developer-install.md` for clone-based development installs.
- Use `docs/external-dependencies.md` for release download, checksum, attestation, and runtime trust boundaries.
- Use the runtime-specific mapping document when adapting permissions, models, or generated file conventions.
