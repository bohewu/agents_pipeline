# Pipeline Protocol (v1.0)

This document defines the canonical inputs, outputs, and rules for the multi-agent pipeline.
All JSON outputs MUST conform to the schemas in `./protocols/schemas/` (relative to the config directory).

## Global Rules

- Handoff content is a formal contract. Do not infer missing requirements.
- Scope must not expand beyond the ProblemSpec and Acceptance Criteria.
- ProblemSpec/DevSpec 1.1 acceptance criteria preserve `explicit_user`, `existing_contract`, or evidenced `necessary_compatibility` authority. Assumptions remain advisory.
- Plans, TaskLists, Definitions of Done, generated test plans, and review findings are derivative; restating an item cannot increase its authority.
- Validation infrastructure is forbidden by default. TaskList/FlowTaskList may authorize it only from a prior explicit user source or an independently established repository contract that predates the workflow; same-run artifacts, execution, and review cannot add that authority without separate user approval. Legacy 1.0 payloads remain valid: omitted authorization normalizes to false and the orchestrator reconciles missing provenance against the original request or pre-workflow repository evidence.
- Evidence is required for implementation tasks unless explicitly skipped by flags.
- TaskList is the single source of truth for execution scope.
- Executors must not perform work outside their assigned task.

## Optional Input: Todo Ledger

If `todo-ledger.json` exists in the project root, the orchestrator should surface it
before planning so the user can decide to include, defer, or archive obsolete carryover items.
The ledger must conform to `./protocols/schemas/todo-ledger.schema.json`.

Canonical ownership:

- `todo-ledger.json` is the root-tracked canonical board data for carryover / kanban state.
- `kanban.md` is an optional human-readable render derived from `todo-ledger.json`.

## Optional Input: Session Guide

If `session-guide.md` exists in the project root, orchestrators MAY read it as stable repo guidance.

Usage rules:

- Treat it as advisory repo context, not as a scope override.
- Keep it stable and repo-owned; it should not contain transient run progress, temporary blockers, or kanban/task state.
- Its contract is limited to durable section structure and non-ephemeral repo guidance such as architecture landmarks, conventions, recurring commands, and canonical artifact locations.

## Optional Input: Approved Spec Artifacts

When `orchestrator-pipeline` follows `orchestrator-spec`, the caller MAY provide or reference these artifacts from the selected prior run directory:

- `<run_output_dir>/spec/problem-spec.json`
- `<run_output_dir>/spec/dev-spec.json`
- `<run_output_dir>/spec/dev-spec.md`
- `<run_output_dir>/spec/plan-outline.json`

Usage rules:

- `problem-spec.json` is the scope boundary.
- `dev-spec.json` is the richer behavior and traceability contract.
- `plan-outline.json` is optional planning context only.
- `dev-spec.md` is human-readable context; when JSON artifacts are available, JSON remains the source of truth.

## Optional Input: Modernize Execution Handoff

When the current/main agent adopts the `orchestrator-pipeline` workflow in place after Modernize planning, the phase-scoped transition payload SHOULD be represented as structured JSON and SHOULD conform to:

- `./protocols/schemas/modernize-exec-handoff.schema.json`

The installed workflow definitions remain the execution source of truth, but the schema provides a stable contract for in-place transition, validation, and cross-session interoperability. This contract does not authorize spawning another primary orchestrator.

Persisted handoff files may also be used for later manual `$run-pipeline` invocation after a prior `$run-modernize` session. Recommended canonical locations:

- `<run_output_dir>/modernize/latest-handoff.json`
- `<run_output_dir>/modernize/phase-<phase_id>.handoff.json`

Reference examples:
- `./protocols/examples/modernize-exec-handoff.valid.json`
- `./protocols/examples/modernize-exec-handoff.invalid.json`

Validation helper (repo script):
- `scripts/validate-modernize-handoff.py <payload.json>`

## Stage Contracts

Stage numbering in this document is a reference model. Orchestrator-specific stage maps may vary; each orchestrator prompt is the execution source of truth.

**Stage 0: Specifier**
Agent: `specifier`
Input: User task prompt
Output: `ProblemSpec` JSON
Schema: `./protocols/schemas/problem-spec.schema.json`

**Optional Stage 0.5: DevSpec Enrichment**
Agent: `specifier` or a future spec-focused stage, optionally paired with `doc-writer` for Markdown rendering
Input: `ProblemSpec`, original user task prompt, and any approved clarifications
Output: `DevSpec` JSON and optional human-readable Markdown artifact
Schema: `./protocols/schemas/dev-spec.schema.json`

Use this optional contract when the workflow needs a human-readable development spec that still remains structured enough for planning, atomic task generation, and test traceability. New output uses schema 1.1: the `DevSpec` preserves acceptance-criterion sources, labels each planned check as `user_required`, `repository_required`, or `workflow_suggested`, and distinguishes product verification from validation-infrastructure changes. Legacy 1.0 payloads remain valid.

Canonical pipeline paths when this stage is used:

- `<run_output_dir>/pipeline/dev-spec.json`
- `<run_output_dir>/pipeline/dev-spec.md`

When `doc-writer` is used to render the Markdown artifact, the emitted artifact block may still include a task-specific filename. The orchestrator should persist that artifact content to the canonical path `<run_output_dir>/pipeline/dev-spec.md`.

**Stage 1: Planner**
Agent: `planner`
Input: ProblemSpec, optional DevSpec
Output: `PlanOutline` JSON
Schema: `./protocols/schemas/plan-outline.schema.json`

**Stage 2: Repo Scout**
Agent: `repo-scout`
Input: Repo context
Output: `RepoFindings` JSON
Schema: `./protocols/schemas/repo-findings.schema.json`

**Stage 3: Atomizer**
Agent: `atomizer`
Input: PlanOutline, optional RepoFindings, optional DevSpec
Output: `TaskList` JSON
Schema: `./protocols/schemas/task-list.schema.json`

Every new task SHOULD include `trace_ids[]` pointing to sourced ProblemSpec `ac-*` ids, plus relevant `story-*`, `sc-*`, or `tc-*` ids when DevSpec is present, so execution and review can preserve authority and traceability. Every new task also carries `validation_infrastructure`, defaulting to `{ "authorized": false }`; true requires a prior `explicit_user` source or pre-workflow `existing_contract` plus `source_ref`.

**Stage 4: Router**
Agent: `router`
Input: TaskList
Output: `DispatchPlan` JSON
Schema: `./protocols/schemas/dispatch-plan.schema.json`

**Stage 5: Executors**
Agent: `executor`
Input: Atomic task
Output: Task result JSON plus required artifact blocks when applicable

**Stage 5 verification before review**
Agent: `test-runner`
Input: Task scope and available verification evidence
Output: `TestReport` JSON
Schema: `./protocols/schemas/test-report.schema.json`

Apply `protocols/LINT_AUTO.md` during read-only preflight and existing verification. Assign authorized Lint Bootstrap to the owning implementation task before verification. Respect test flags and reuse valid evidence after repairs or resume.

**Stage 6: Reviewer**
Agent: `reviewer`
Input: TaskList, DispatchPlan, executor outputs, ProblemSpec, optional DevSpec, optional test evidence
Output: `ReviewReport` JSON
Schema: `./protocols/schemas/review-report.schema.json`

### Risk-Derived Execution Rigor

- Pipeline TaskList entries explicitly provide `risk`, `complexity`, `task_intent`, intent-baseline metadata, legacy-compatible `reasoning_class`, and `reasoning_signals`; the orchestrator derives `verification` and `repair_budget` for executor handoffs, while the DispatchPlan provides resource and batch reasoning metadata. Pipeline Stage 6 reviews the complete run and prioritizes high-risk/L-complexity tasks.
- FlowTaskList entries explicitly provide `risk`, `task_intent`, intent-baseline metadata, legacy-compatible `reasoning_class`, `reasoning_signals`, `verification`, `review_required`, `repair_budget`, and `resource_class`; omitted `--review` behavior is derived from those task contracts. Flow `repair_budget` counts only additional implementation/content modify-and-verify cycles after the first attempt, while operational retries and the single Flow-level recovery are separate bounds. Tool calls, CLI mistakes, permission failures, network failures, unavailable services/dependencies, browser startup failures, and tool failures never consume repair budget.
- Child-model selection is profile-owned, while the Codex provider remains inherited from the parent session. The profile selects the normal role model/tier; `./protocols/REASONING_POLICY.md` validates that selected capability and selects only per-spawn child effort. It never routes a raw/dynamic model or changes current/main-agent effort, and remains independent from workflow risk, verification, retry, and resource controls. The only model-uplift path is the bounded `./protocols/CAPABILITY_RECOVERY.md` policy for one eligible child retry.
- Pipeline low-risk/S tasks use basic verification and one bounded repair pass; medium-risk/M and high-risk/L tasks use two bounded repair passes, with strong verification for high-risk/L work.
- Development verification classifies failures as product, harness, or operational before repair. Harness/operational failures never consume repair, workflow retry/re-dispatch, or capability-recovery budget; the same harness/infrastructure signature twice stops as a blocker. Validation tooling remains single-purpose and proportional, and fresh immutable certification is reserved for an explicit final contract after focused and required integration checks pass.
- Flow low-risk tasks may use `verification = none` for bounded non-executable outputs, while localized implementation tasks normally receive two bounded in-task correction cycles.
- Flow medium-risk tasks use at least basic verification and one or two bounded in-task correction cycles; Flow review becomes required when they cross an integration or user-critical boundary.
- Flow high-risk tasks use strong verification, one or two bounded in-task correction cycles, and required review; Pipeline review remains global.
- Resource class reflects actual process/browser/server lifecycle needs and must not be inferred from risk alone.
- Retry-round precedence is deterministic: explicit `--max-retry` wins; `--full-auto` defaults to 5; otherwise derive 1/2/3 rounds from the highest TaskList risk (`low`/`medium`/`high`), using 2 provisionally before TaskList risk is available.

### Review and User-Facing Output

- Reviewer failures require an evidence-backed, practically relevant P0-P2 defect or a direct violation of an explicit requirement. P3 suggestions, wording preferences, optional hardening, and optional refactors do not create repair work or retries.
- A failed review is evidence for orchestrator admission, not automatic edit authorization. Each repair must identify the unmet original requirement, concrete evidence, practical impact, and smallest necessary fix.
- Alternative designs that already satisfy the contract and requests for broader verification without a concrete uncovered path do not create repair work. Adequate targeted evidence is sufficient unless an explicit requirement or changed shared boundary requires more.
- Review stops after the scoped requirements and required verification are satisfied; it does not continue searching for optional polish.
- Review also judges validation scope, cost, and necessity; an internally consistent but unnecessary validation framework is not a reason to expand delivery work.
- Final summaries match the user's language, lead with the practical result, and translate internal agent/protocol fields into ordinary engineering language unless protocol details were requested.

### Adaptive Reasoning

- Policy/schema v2 resolves `task_intent -> reasoning class -> selected model capability -> child effort`. New task producers emit intent, baseline/source metadata, legacy `reasoning_class`, and signals; legacy class-only artifacts remain valid.
- Those task/status fields are backward-compatible optional extensions, not a workflow protocol bump. TaskList, FlowTaskList, DispatchPlan, TaskStatus, and checkpoint records retain their existing `protocol_version`; the status runtime remains `PROTOCOL_VERSION = 1.0`.
- Simple, Flow, Pipeline, and Adaptive accept `--reasoning=inherit|shadow|adaptive`; policy v2 defaults to `inherit`. `inherit` preserves classification metadata but never applies a selector, so exact overrides and strict assurance conflict. `shadow` computes without applying; strict assurance conflicts. Explicit `adaptive` requests the returned child selector and verifies local Codex trace evidence before claiming the effective-effort contract was enforced. Matching parent and child effort remains selector-causality indeterminate.
- The shared `./tools/reasoning-policy.js` resolver applies signal floors, role/context bounds, selected-tier capability, workspace ceiling, runtime capability, and exact overrides. It is the only class-to-effort resolver.
- `--review=max` is an exact reviewer-only effort override. It keeps ordinary ad-hoc/Pipeline review deep, does not certify the work, and never changes the profile-selected reviewer model.
- Deep `mini`/`unknown` work conflicts by default. Only an explicit `allow_degraded_deep` compatibility input can request degraded deep `max`; it never permits assurance or model routing.
- Observed effort below dispatch or above the workspace ceiling conflicts. Non-strict overprovisioning within the ceiling stays explicitly degraded; strict/exact work requires an exact trace match.

**Stage 8: Compressor**
Agent: `compressor`
Input: Repo findings and outcomes
Output: `ContextPack` JSON
Schema: `./protocols/schemas/context-pack.schema.json`

**Optional Terminal Helper: Handoff Writer**
Agent: `handoff-writer`
Input: Final outcomes, key artifacts, next-step guidance, optional kanban updates
Output: `HandoffPack` JSON plus human-readable handoff prompt
Schema: `./protocols/schemas/handoff-pack.schema.json`

**Stage 9: Summarizer**
Agent: `summarizer`
Input: Final outcomes and reviewer status
Output: User-facing summary text

## Artifact Output Convention

All pipeline artifacts MUST live under a single configurable base output root so the target project stays clean and accidental git commits are avoided.

- **Default base output root:** `.pipeline-output/`
- **Override flag:** `--output-dir=<path>` (available on all orchestrators)
- **Fresh run layout:** runtime allocates a run-specific directory at `<output_root>/<run_id>/`
- **Canonical run-local sub-directories by orchestrator:**
  - `<run_output_dir>/pipeline/` — orchestrator-pipeline intermediates
  - `<run_output_dir>/spec/` — orchestrator-spec outputs
  - `<run_output_dir>/ci/` — orchestrator-ci docs
  - `<run_output_dir>/modernize/` — orchestrator-modernize docs
  - `<run_output_dir>/flow/` — orchestrator-flow outputs
  - `<run_output_dir>/committee/` — orchestrator-committee outputs
- **Canonical checkpoint file:** `<run_output_dir>/checkpoint.json` (see Checkpoint Protocol below)
- **Gitignore requirement:** The target project's `.gitignore` MUST include the base output root (default `.pipeline-output/`). Orchestrators verify this in pre-flight and warn the user if it is missing.

### Root-Tracked Repo-Owned Artifacts

These files are intentionally stable enough to live in the project root and follow normal git workflows:

- `<project-root>/session-guide.md` — stable repo guidance for fresh sessions
- `<project-root>/todo-ledger.json` — canonical kanban / carryover board data
- `<project-root>/kanban.md` — human-readable render derived from `todo-ledger.json`

Rules:

- Do NOT store run-local status, checkpoint state, or transient task counts in these files.
- Do NOT treat `kanban.md` as canonical state; update `todo-ledger.json` instead.
- Prefer `.pipeline-output/` for run-specific or high-churn artifacts.

### Canonical Filenames For `orchestrator-pipeline`

- `<run_output_dir>/pipeline/problem-spec.json`
- `<run_output_dir>/pipeline/dev-spec.json` (optional)
- `<run_output_dir>/pipeline/dev-spec.md` (optional human-readable spec)
- `<run_output_dir>/pipeline/plan-outline.json`
- `<run_output_dir>/pipeline/repo-findings.json`
- `<run_output_dir>/pipeline/task-list.json`
- `<run_output_dir>/pipeline/dispatch-plan.json`
- `<run_output_dir>/pipeline/test-report.json`
- `<run_output_dir>/pipeline/review-report.json`
- `<run_output_dir>/pipeline/context-pack.json`
- `<run_output_dir>/pipeline/handoff-pack.json` (optional)
- `<run_output_dir>/pipeline/handoff-prompt.md` (optional)

### Canonical Filenames For `orchestrator-spec`

- `<run_output_dir>/spec/problem-spec.json`
- `<run_output_dir>/spec/dev-spec.json`
- `<run_output_dir>/spec/dev-spec.md`
- `<run_output_dir>/spec/plan-outline.json`

### Canonical Filenames For `orchestrator-flow`

- `<run_output_dir>/flow/repo-findings.json` (optional)
- `<run_output_dir>/flow/problem-spec.json`
- `<run_output_dir>/flow/task-list.json`
- `<run_output_dir>/flow/handoff-pack.json` (optional)
- `<run_output_dir>/flow/handoff-prompt.md` (optional)

## Artifact Rules

- If a task primary_output is `design`, `plan`, `spec`, `checklist`, `notes`, or `analysis`, the executor MUST emit an artifact block.
- If a workflow emits `DevSpec`, prefer paired artifacts such as `dev-spec.json` and `dev-spec.md` under the pipeline output root so both machines and humans can consume the same contract.
- Artifact format is fixed:

```text
=== ARTIFACT: <filename> ===
<content>
=== END ARTIFACT ===
```

- Filename policy:
  - If the orchestrator defines canonical filenames (for example init/ci/modernize docs), use those fixed names.
  - If an executor artifact block uses a task-specific filename but the orchestrator defines a canonical output path, the orchestrator SHOULD persist the artifact content to that canonical path.
  - Otherwise, include `task_id` in the filename.

## Protocol Versioning

Each JSON output MAY include `protocol_version`. When present, it MUST follow `major.minor` format, for example `1.0`.

## Checkpoint Protocol

Pipeline runs support interrupt/resume via checkpoint files.

- **Session boundary:** Chat/session state is not the resume mechanism. A new session does not automatically recover in-memory progress from an earlier session.
- **Persistence boundary:** Cross-session continuation relies on files under the selected run directory, especially `<run_output_dir>/checkpoint.json`.

- **Location:** `<run_output_dir>/checkpoint.json` (default fresh-run layout: `.pipeline-output/<run_id>/checkpoint.json`)
- **Schema:** `./protocols/schemas/checkpoint.schema.json`
- **Ownership:** the runtime-neutral status writer owns checkpoint file creation and canonical writes; orchestrators emit semantic stage-completion and run-finish events that it persists.
- **Write timing:** After each stage completes successfully, the status writer MUST update the checkpoint file with the stage output.
- **Resume flow:**
    1. User passes `--resume` flag
       - `--resume` may be used with a new prompt or as resume-only invocation without a new prompt.
    2. Runtime resolves the intended run directory, then loads `<run_output_dir>/checkpoint.json`
    3. Validates that the checkpoint's `orchestrator` field matches the current orchestrator
       - If resume-only invocation is used and checkpoint is valid, orchestrator reuses `checkpoint.user_prompt` as the run prompt.
   4. Displays a summary of completed stages and the next stage to run
   5. Asks user to confirm before resuming
   6. Skips completed stages and continues from the next incomplete stage
- **Missing/invalid checkpoint:** If `--resume` is set but checkpoint is missing or invalid, warn and start fresh; if no new prompt was provided (resume-only invocation), require a new prompt for the fresh run.
- **No implicit resume:** If `--resume` is not provided, the orchestrator starts a fresh run even when prior artifacts remain on disk.
- **Artifacts vs resume:** Persisted specs, handoff files, init docs, or other protocol-defined artifacts may still be read as explicit inputs or optional context, but that does not count as checkpoint resume.
- **Completion:** On successful pipeline completion, the checkpoint file MAY be retained for audit or deleted. Default: retain.

## Handoff Boundary

- `handoff-pack.json` and `handoff-prompt.md` exist to start a fresh session with lower token cost.
- They complement checkpoint/resume; they do NOT replace checkpoint as the canonical same-run resume mechanism.
- Handoff artifacts SHOULD tell the next session whether a `kanban-manager` sync is recommended before continuing.

## Status Layer Contract (MVP)

### MVP-First Scope Boundary

This status layer is an adjacent, repo-bound filesystem contract for pipeline visibility and resume hygiene. It is intentionally narrow:

- Reuse existing checkpoint and `DispatchPlan` concepts instead of redefining them.
- Keep status as JSON files under `<run_output_dir>/status/`; do not introduce UI, websocket, event-bus, daemon, or external service requirements.
- Treat the status layer as operational metadata for the current repo and local run lifecycle.
- Do not broaden checkpoint semantics beyond stage resume, task ownership, and basic crash/stale cleanup guidance.

Future runtime repos MAY project the same entities into a database, API, or richer orchestration system, but this repo's contract remains the source of truth for the entity names, core fields, and state meanings.

### Runtime-Neutral Status Writer Contract

Use the repository CLI directly:

```bash
node tools/status-event.js --event <event> --payload-json '<json>'
```

- Fixed args:
  - `--event`: string (`batch` is reserved for ordered multi-event flushes)
  - `--payload-json`: JSON string that decodes to exactly one object
- Base path rule: every call MUST include `payload_json.output_root`. Every event except compatible-run discovery via `run.resumed` MUST also include `payload_json.run_id`; discovery may omit it and MUST include the expected `orchestrator`.
- `output_root` is the base artifact root (for example `.pipeline-output`), not `<run_output_dir>`.
- Optional cross-repo anchor: when a run is executing against another repo, include `payload_json.working_project_dir`. The status writer resolves relative `output_root` against that target project directory instead of the current session worktree and always derives the checkpoint location.
- The status writer derives `<run_output_dir>` as `<output_root>/<run_id>/` and owns resolved paths, timestamps, refs, counts, active ids, and reconciliation.
- `run_id`, `task_id`, and `agent_id` MUST be safe 1–128 character basenames using letters, digits, dots, underscores, and hyphens, starting and ending with an alphanumeric character. Caller-supplied `checkpoint_path` is rejected because the writer owns that path.

Batch mode (`event = "batch"`):

- `payload_json` MUST decode to an object with a non-empty `events[]` array.
- Optional `shared_payload` may hold common envelope fields such as `output_root`, `run_id`, and `working_project_dir`.
- Each batch item MUST include `event` plus either:
  - `payload`: object with the event-specific delta, or
  - inline delta fields on the batch item itself.
- After merging `shared_payload`, every child event MUST target the same run (`output_root` + `run_id`).
- The neutral status writer applies child events in order and flushes canonical files once at the end.

Required event vocabulary for Flow and Pipeline status/checkpoint writes:

- `run.started`
- `run.resumed`
- `checkpoint.updated`
- `stage.completed`
- `tasks.registered`
- `task.updated`
- `agent.started`
- `agent.heartbeat`
- `agent.finished`
- `run.finished`

Minimal payload skeleton guidance:

- Common envelope for every event: `{ "output_root": "...", "run_id": "..." }`
- Cross-repo envelope extension: add `"working_project_dir": "..."` when status/checkpoint files must be anchored to a target project rather than the session's source repo.
- `run.started`: add `orchestrator` and a non-empty `user_prompt`; include the initial effective `flags` when available. Adaptive-originated Flow/Pipeline runs include `preset_mode` beside the expanded effective policy flags. A fresh start MUST use a new `run_id`.
- Every non-`run.started` event MUST target a run that already has its canonical checkpoint and run-status files; failed pre-start updates MUST NOT reserve or create the run directory.
- `run.resumed`: add the expected `orchestrator`; `run_id` may be omitted only for compatible-run discovery. Include `user_prompt` when known and current-invocation flag overrides in `flags`. The runtime MUST verify persisted run identity/orchestrator agreement. The runtime MUST merge these overrides over persisted `checkpoint.flags`, preserving unrelated persisted and derived values.
- Resume flag precedence: hydrate persisted effective `checkpoint.flags` first, then apply only flags explicitly supplied by the current invocation. Parser defaults for omitted invocation flags MUST NOT overwrite persisted effective values.
- `checkpoint.updated`: add a non-empty object `flags` delta when a derived flag must be persisted before the current stage can honestly be marked completed. The runtime merges the delta into `checkpoint.flags` and MUST NOT change `current_stage` or `completed_stages`.
- `stage.completed`: add `stage`, `name`, `status`, `artifact_key`; include `stage_artifact`, `next_stage`, and any relevant canonical artifact path fields only when they changed. Include object `flags` whenever the stage derives or changes effective flags; the runtime merges them into `checkpoint.flags`.
- Required derived-flag persistence points: Pipeline Stage 3 persists risk-derived `max_retry_rounds`; Flow Stage 2 persists risk-derived `review_mode` plus `review_reasoning_effort`. Fresh Flow/Pipeline runs persist `reasoning_mode`, `reasoning_policy_version`, and `reasoning_ceiling`; resume must preserve an omitted mode, reject a policy-version mismatch, and use `inherit` for a legacy checkpoint unless the resume invocation explicitly selects a mode. An explicit `--review=max` persists `review_reasoning_effort = max` so resume and every re-review keep the same reviewer-only override.
- `tasks.registered`: add canonical task summaries, including `task_intent`, `intent_baseline_class`, `classification_source`, legacy `reasoning_class`, and `reasoning_signals` when present; include `task_list_path` when available.
- `task.updated`: add `task_id` plus only the changed semantic task fields, such as `status`, routing metadata, result/evidence fields, or `error`. Pipeline retry dispatches increment `retry_opportunities_used` by exactly one. A promoted model retry must set `capability_recovery_used = true` in that same task update before spawning; the runtime rejects duplicate claims, resets, gaps, and values above persisted `max_retry_rounds`.
- `agent.started` / `agent.heartbeat` / `agent.finished`: add `agent_id`; include `agent` on start and `task_id` only when attached to a canonical task. Instrumented Flow/Pipeline attempts include the complete ReasoningDecision as `reasoning` and update it when effective-effort `trace_evidence` becomes available.
- A Web session agent Job may use `evidence_refs` to identify bounded run-local Job and result evidence. Its AgentStatus retains the resolver's pre-dispatch `requested`, `inherited`, or `shadow` reasoning state because the current `enforced` schema requires native managed trace evidence; Job telemetry is reported separately under `REASONING_POLICY.md`. This does not waive task validation, review, cleanup, or dependency checks.
- Emitter guidance for `agent.heartbeat`: use standalone heartbeats only for still-active work that genuinely needs liveness visibility. Prefer a coarse cadence (roughly no more than once per 15 seconds per active agent) unless semantic state, resource state, or cleanup state changed. If completion is imminent, skip the heartbeat and flush the final batch instead.
- `run.finished`: add terminal run `status`; include `waiting_on`, `notes`, or `last_error` only when relevant.
- When many semantic deltas land together for the same run, prefer one `event = "batch"` call with `shared_payload` over many single-event tool calls. Coalesce heartbeats so only the latest still-useful heartbeat per active agent is flushed.
- The status writer MAY debounce redundant `agent.heartbeat` events within a short window when the heartbeat does not change semantic agent/task state beyond liveness timestamp.

These event payloads are semantic deltas, not full file rewrites.

### Canonical Status Files

- Status root: `<run_output_dir>/status/`
- Required base file: `<run_output_dir>/status/run-status.json`
- Optional expanded files:
  - `<run_output_dir>/status/tasks/<task_id>.json`
  - `<run_output_dir>/status/agents/<agent_id>.json`
- Optional content-free local observations:
  - `<run_output_dir>/observations/reasoning/<agent_id>.json`

Reasoning observations contain only run/attempt identity, outcome, timing, and
the bounded decision summary. Complete decision diagnostics remain in
AgentStatus; observations omit free-text `agent`, `reasons`, and `conflict`.

`run-status.json` is always the top-level index for the run. When expanded files are used, `run-status.json` SHOULD keep a lightweight summary plus references to task and agent status files rather than duplicating every live detail.

### Entity Model and Relationships

#### RunStatus

One `RunStatus` exists per orchestrator invocation.

Required fields:

- `run_id`: stable id for the run and the canonical basename of `<run_output_dir>` under the configured base output root
- `orchestrator`: orchestrator name
- `status`: current run state
- `created_at`: first write timestamp
- `updated_at`: last successful write timestamp
- `output_dir`: resolved artifact root for the run, typically `<base_output_dir>/<run_id>/`
- `checkpoint_path`: path to the checkpoint file used by the run, typically `<base_output_dir>/<run_id>/checkpoint.json`

Optional fields:

- `protocol_version`
- `user_prompt`
- `current_stage`
- `completed_stages[]`
- `next_stage`
- `task_list_path`
- `dispatch_plan_path`
- `layout`: `run-only` | `expanded`
- `task_counts`: counts by task state
- `active_task_ids[]`
- `active_agent_ids[]`
- `waiting_on`: `user` | `dependency` | `cleanup` | `resume` | `none`
- `resume_from_checkpoint`: boolean
- `last_heartbeat_at`
- `last_error`
- `notes`
- `task_refs[]`: references to `tasks/<task_id>.json` when expanded layout is used
- `agent_refs[]`: references to `agents/<agent_id>.json` when expanded layout is used

Relationship rules:

- A `RunStatus` MAY summarize many `TaskStatus` records.
- A `RunStatus` MAY reference many `AgentStatus` records.
- `RunStatus` is the authoritative parent record for lifecycle, layout choice, and checkpoint linkage.
- Multiple historical runs may coexist under a shared base output root; resume logic should pick the intended run directory explicitly or, for resume-only flows, the newest compatible run directory by modification time.

Run status vocabulary:

- `queued`: run created but execution has not started
- `running`: orchestrator is actively progressing stages or reconciling executor results
- `waiting_for_user`: paused by `--confirm`, `--verbose`, or an explicit approval gate
- `completed`: all in-scope work finished successfully
- `partial`: run finished with incomplete but non-blocking leftovers already surfaced to the user
- `failed`: run cannot continue without a fresh user decision or code/config change
- `aborted`: user or orchestrator intentionally stopped the run before normal completion
- `stale`: persisted status indicates likely abandoned execution and needs resume-or-replace handling

#### TaskStatus

One `TaskStatus` exists per `TaskList.tasks[].id` once the orchestrator has materialized executable task tracking.

Required fields:

- `run_id`
- `task_id`
- `summary`
- `status`
- `created_at`
- `updated_at`

Optional fields:

- `trace_ids[]`
- `task_intent`
- `intent_baseline_class`
- `classification_source`
- `prior_failure_type`
- `allow_degraded_deep`
- `retry_opportunities_used`
- `capability_recovery_used`
- `reasoning_class`
- `reasoning_signals[]`
- `batch_id`
- `depends_on[]`
- `assigned_agent_id`
- `assigned_executor`
- `resource_class`
- `max_parallelism`
- `teardown_required`
- `resource_status`
- `started_at`
- `completed_at`
- `last_heartbeat_at`
- `result_summary`
- `evidence_refs[]`
- `error`
- `resume_note`
- `agent_ref`

Relationship rules:

- Each `TaskStatus` belongs to exactly one `RunStatus`.
- Each `TaskStatus` maps to exactly one canonical `task_id` from `TaskList`.
- A `TaskStatus` MAY reference the currently responsible `AgentStatus`; MVP does not require full attempt history in this repo.
- Pipeline capability recovery atomically changes `capability_recovery_used` from false/omitted to true while incrementing `retry_opportunities_used`. Resume preserves both fields, and all later task redispatches use the same monotonically increasing counter.

Task status vocabulary:

- `pending`: task exists but is not yet eligible to run
- `ready`: dependencies are satisfied and the task may be dispatched
- `in_progress`: an executor is actively working the task
- `waiting_for_user`: task is paused for feedback, approval, or missing user input
- `done`: task completed successfully, including required cleanup
- `blocked`: task cannot continue because of an external blocker or missing prerequisite
- `failed`: executor attempted the task and the run cannot treat it as complete
- `skipped`: task was intentionally not executed for this run
- `stale`: previous in-progress ownership is no longer trusted and must be reconciled before resume

#### AgentStatus

`AgentStatus` is optional in the smallest MVP layout and becomes recommended when executor-level liveness or heavy-resource detail matters.

Required fields:

- `run_id`
- `agent_id`
- `agent`
- `status`
- `created_at`
- `updated_at`

Optional fields:

- `task_id`
- `batch_id`
- `attempt`
- `started_at`
- `completed_at`
- `last_heartbeat_at`
- `resource_class`
- `resource_status`
- `teardown_required`
- `resource_handles`
- `cleanup_status`
- `reasoning`
- `result_summary`
- `evidence_refs[]`
- `error`

Relationship rules:

- Each `AgentStatus` belongs to one `RunStatus`.
- An `AgentStatus` SHOULD reference at most one active `task_id` at a time in MVP.
- `task_id` remains optional so stage-scoped or run-scoped subagents (for example repo scouting, planning, or synthesis helpers) can still be tracked even when no canonical task record exists yet.
- Multiple `AgentStatus` records for retries or re-dispatch are allowed over time, but only one should be marked active for a task at once.
- A terminal AgentStatus with `reasoning` produces a local ReasoningObservation from a strict field allowlist. It never copies prompts, result summaries, source, paths, commands, logs, evidence contents, or artifacts and makes no model call.

Agent status vocabulary:

- `assigned`: handoff accepted but live execution has not started
- `starting`: executor is initializing tools, repo context, or required resources
- `running`: executor is actively working
- `waiting_for_user`: executor is paused on requested feedback or approval
- `done`: executor finished and reported successful cleanup where required
- `blocked`: executor cannot continue without outside intervention
- `failed`: executor attempt ended unsuccessfully
- `stale`: liveness cannot be confirmed; ownership must be reconciled

### Heavy-Resource Fields and Vocabulary

Heavy-resource tracking MUST align with `DispatchPlan` metadata and stay low-complexity.

- `resource_class` reuses router vocabulary: `light` | `process` | `server` | `browser`
- `max_parallelism` and `teardown_required` SHOULD be copied from the assigned dispatch batch onto `TaskStatus` when known
- `resource_status` vocabulary for `process`, `server`, and `browser` work:
  - `not_required`: task does not hold a heavy resource
  - `reserved`: slot assigned but resource not started yet
  - `starting`: process, server, or browser launch in progress
  - `running`: resource is live and expected to exist
  - `teardown_pending`: task logic finished but cleanup is still required
  - `cleaned`: cleanup succeeded and no live resource should remain
  - `cleanup_failed`: task finished but cleanup could not be verified
  - `unknown`: persisted status cannot prove whether the resource still exists
- `resource_handles` is optional and executor-owned. It MAY include lightweight fields such as `pid`, `port`, `profile_dir`, `process_label`, or `url`, but should avoid large logs or machine-specific dumps.
- For MVP, `resource_status` lives primarily on `AgentStatus`; `TaskStatus.resource_status` SHOULD be a summarized mirror when task-level visibility is needed.

### File Layout Decision Rules

#### Recommended default: `run-status.json` only

Use a single `<run_output_dir>/status/run-status.json` when all of the following are true:

- the run is primarily stage-oriented or has only a small number of tasks
- expected task execution is mostly sequential or otherwise low-churn
- there is no need to inspect separate executor attempts in real time
- heavy-resource work is absent or limited enough that one summarized view is readable

Rationale: the single-file layout is the lowest-complexity MVP, easiest to reason about, and sufficient for manual resume/debug workflows.

#### Add `tasks/<task_id>.json`

Split out per-task files when any of the following become true:

- multiple tasks may be active or updated in close succession
- the run needs task-by-task resume triage instead of only a run summary
- dispatch batches carry heavy-resource metadata that would make a single file noisy
- reviewers or operators need stable per-task evidence and error references

In expanded layout, `run-status.json` remains the index and summary; it does not stop being required.

#### Add `agents/<agent_id>.json`

Add per-agent files when any of the following become true:

- executor attempts need separate liveness tracking from task summaries
- `browser`, `server`, or long-lived `process` work needs live `resource_status` and cleanup detail
- a task may be retried, re-assigned, or resumed by a different executor attempt

Rationale: separate agent files keep volatile execution detail out of the run summary while preserving a stable record for crash recovery and cleanup verification.

### Write and Update Responsibilities

#### Neutral status writer responsibilities

The neutral status writer CLI is the only component that may create or replace canonical checkpoint/status files.

- Create `<run_output_dir>/checkpoint.json` and `<run_output_dir>/status/run-status.json` for the run.
- Persist canonical `RunStatus`, `TaskStatus`, and `AgentStatus` records from semantic events only.
- Own file creation, timestamps, refs, counts, active id lists, and reconciliation.
- Decide concrete file paths and maintain `RunStatus.layout` consistently with emitted task/agent files.
- On resume, mark previously abandoned in-flight work as `stale` before redispatch unless liveness is positively confirmed.

#### Orchestrator responsibilities

- Serialize semantic stage/run events through `node tools/status-event.js` or the installed absolute equivalent.
- Decide layout intent (`run-only` or `expanded`) and provide the semantic task/agent data needed for that layout.
- Provide initial task content once `TaskList` exists and dispatch metadata once routing is complete.
- Signal stage-scoped subagent visibility when no canonical `task_id` exists yet.
- Decide semantic task transitions such as `ready`, `waiting_for_user`, `skipped`, `blocked`, `done`, `failed`, or `stale` when that decision comes from orchestration logic, dependency resolution, or resume reconciliation.
- Reconcile executor-reported outcomes into terminal task and run states.

#### Executor responsibilities

Executors may only return semantic status deltas for the task they were assigned and their own agent attempt. The orchestrator serializes those deltas through the neutral status writer CLI; executors do not write canonical files directly.

- When work starts, report the assigned `TaskStatus` as `in_progress` and the corresponding `AgentStatus` as `assigned`, `starting`, or `running`.
- If the delegated work is stage-scoped and has no canonical `task_id`, report only the corresponding `AgentStatus` while the orchestrator keeps `RunStatus` aligned.
- Include heartbeat deltas while the task is active when they remain useful; the writer owns canonical `updated_at` and `last_heartbeat_at` timestamps.
- Copy or confirm heavy-resource fields (`resource_class`, `resource_status`, `teardown_required`, `resource_handles`) for browser/server/process work.
- Before reporting success, move heavy-resource work through `teardown_pending` to `cleaned` when cleanup succeeds.
- If task execution fails, report `failed` or `blocked` with a concise `error` and any evidence references.
- If cleanup fails, do not report `done`; set `resource_status = cleanup_failed` and return `partial`, `blocked`, or `failed` according to task impact.

#### Shared write rule

MVP prefers one active writer per entity at a time:

- the runtime-neutral status writer owns canonical file writes for all status entities
- orchestrator owns semantic run/task transitions
- executor owns only the live semantic attempt/task deltas it returns to the orchestrator; it never owns canonical file writes

If a conflict is detected during resume or reconciliation, the orchestrator's latest confirmed checkpoint-aligned write wins.

### Failure, Stale, Cleanup, and Resume Rules

These rules are intentionally simple and repo-bound.

- **Stale detection (MVP rule):** if a `TaskStatus` or `AgentStatus` is `in_progress`/`running` and no `updated_at` or `last_heartbeat_at` change is observed by the orchestrator across a resume or recovery check, the orchestrator SHOULD mark it `stale` rather than assuming success.
- **Crash recovery (MVP rule):** after an orchestrator or executor crash, the next `--resume` flow MUST trust `checkpoint.json` for completed stages and trust status files only as hints for incomplete work. Any in-flight task without confirmed completion is treated as `stale` until explicitly re-dispatched or manually cleared.
- **Cleanup failure (MVP rule):** if `teardown_required = true` and cleanup cannot be verified, the related `TaskStatus` must not be `done`, and the `RunStatus` should end as `partial` or `failed` unless the user explicitly accepts the residual risk.
- **Resume behavior (MVP rule):** on resume, the orchestrator SHOULD summarize `stale`, `blocked`, and `cleanup_failed` entries before continuing, then either (a) redispatch stale work as a new executor attempt or (b) leave it blocked for user confirmation. It MUST not silently flip stale work to `done`.
- **Manual cleanup note:** when `resource_status` is `cleanup_failed` or `unknown`, the status record SHOULD include a short `notes`, `error`, or `resume_note` entry describing what may still need manual shutdown.

### Repo Boundary: Now vs Later

For this repo now:

- enforce the status contract with schemas, examples, and the runtime-neutral writer
- keep the design filesystem-based and local to `<output_dir>`
- validate fresh projections before filesystem mutation and reject unsafe conflicts
- align checkpoint files, task ids, dispatch metadata, and reasoning observations

For a future runtime repo:

- the same entities may be backed by stronger storage, locking, or APIs
- richer attempt history, archival, and automation MAY be added later
- detailed runtime handoff mechanics are explicitly out of scope for this task and this MVP section

### MVP to Hardened Roadmap

The current hardened baseline includes schemas, examples, atomic canonical writes, strict conflict handling, safe resume checks, resource cleanup state, and bounded reasoning observations. Future hardening MAY add richer append-only attempt history, archival, stronger cross-process locking, or external storage APIs without weakening the current filesystem contract.

## Confirm / Verbose Protocol

Pipeline runs support step-by-step user review via `--confirm` and `--verbose` flags.

- **Default mode** (no `--confirm` / `--verbose`): no step pauses; orchestrators may return a final concise summary only.

- **`--autopilot`** (default: `false`): Run non-interactively by default.
  - Disable stage/task pauses even if `--confirm` or `--verbose` are also provided.
  - For low-risk ambiguity, choose safe defaults and continue.
  - If a task hits a non-hard blocker, continue other runnable tasks first and attempt one bounded blocker-recovery pass before surfacing the blocker.
  - Stop only on hard blockers: destructive/irreversible actions, security or billing impact, or missing required credentials/access.

- **`--full-auto`** (default: `false`): Stronger hands-off execution preset.
  - Implies `--autopilot`.
  - Disables interactive pauses.
  - Defaults to `--max-retry=5` unless `--max-retry=*` is explicitly provided.
  - Prefer the strongest safe bounded in-scope blocker recovery path before surfacing a non-hard blocker.
  - Still stops on hard blockers and does not permit scope expansion or leaving resources running.

- **`--confirm`** (default: `false`): Pause after each **stage** for user review.
  - Prompt format: `[Stage N: <name>] Complete. Proceed? [yes / feedback / abort]`
  - `yes` -> continue to next stage
  - `feedback` -> user provides text; re-run the current stage with amended instructions
  - `abort` -> write checkpoint and stop; user can resume later with `--resume`

- **`--verbose`** (default: `false`): Implies `--confirm`. Additionally pauses after each **individual task** within execution stages.
  - Prompt format: `[Task <id>: <summary>] Complete. Continue? [yes / skip-remaining / abort]`
  - `skip-remaining` -> mark remaining tasks as SKIPPED, proceed to next stage
  - Intended for close supervision/debugging; this mode increases interaction length.

- **Flag interactions:**
  - `--verbose` automatically enables `--confirm`
  - `--full-auto` implies `--autopilot`
  - `--autopilot` wins over `--confirm` / `--verbose` and disables interactive pauses
  - Explicit flags override preset defaults from `--full-auto`
  - `--dry --confirm` -> `--dry` wins (stops after atomizer+router)
  - `--resume --confirm` -> resume from checkpoint, then apply confirm mode going forward

## Resource Control Protocol

Pipeline runs may launch local child processes, test harnesses, servers, or browsers. Resource cleanup is part of task completion, not an optional best effort.

- **Resource classes:**
  - `light`: analysis, docs, or edits with no long-lived child process
  - `process`: bounded build/test/script command that may spawn child processes but should exit on its own
  - `server`: local app/dev server or listener that must later be shut down
  - `browser`: Playwright or other browser automation, whether headless or headed
- **Routing defaults:**
  - Router MUST annotate each dispatch batch with `resource_class`, `max_parallelism`, `teardown_required`, and optional `timeout_hint_minutes`.
  - `browser` and `server` batches default to `max_parallelism = 1`.
  - `process` batches SHOULD stay conservative, usually `max_parallelism = 1` and at most `2` for clearly independent bounded commands.
  - `process` batches set `teardown_required = true` only when the task starts helper services, temp browsers, watchers, or other resources that need explicit shutdown; otherwise `false` is acceptable.
  - `light` batches may use normal parallelism.
- **Orchestrator responsibilities:**
  - Preserve batch resource metadata in executor handoffs.
  - Do not co-schedule more than one `browser` or `server` batch at a time unless the runtime explicitly proves isolated cleanup and budget enforcement.
  - After any batch with `teardown_required = true`, require executor evidence that cleanup completed before dispatching the next heavy batch.
- **Executor responsibilities:**
  - Track every spawned process tree, temp profile directory, local port, and browser/page/context created by the task.
  - Use bounded execution plus explicit teardown, preferably with `try/finally` or equivalent cleanup guards.
  - Do not leave background jobs, watch mode, dev servers, or browser instances running after the task completes.
  - `--autopilot` and `--full-auto` do not relax cleanup requirements.
  - If cleanup fails or cannot be verified, do not claim `done`; return `partial` or `blocked` with evidence and the remaining risk.
- **Validation responsibilities:**
  - Test runners should avoid watch mode by default and clean up temporary validation resources.
  - Reviewers should treat missing cleanup evidence for any batch with `teardown_required = true` as incomplete execution evidence.
  - Missing cleanup evidence for `server` or `browser` work is always a failure, even if metadata was omitted incorrectly.

## Validation Gates

All gates and failure conditions are defined in `./protocols/VALIDATION.md`.
