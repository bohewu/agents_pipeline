---
name: opencode-exec
description: Hand one bounded coding or analysis task to the OpenCode V2 CLI from any shell-capable harness. Use only when the user explicitly requests opencode-exec or asks to delegate the task to OpenCode.
license: See repository license
---

# OpenCode Exec

Use the caller's shell or process tool to start a fresh OpenCode session for one
task. The caller owns the handoff and verifies the result. This skill is an
explicit standalone action; managed `$run-*` dispatch and recovery use their
own runtime contracts.

## Prepare the handoff

1. Confirm the target workspace or worktree, task, allowed edits (or read-only
   scope), and acceptance checks. Use the current workspace when the user
   clearly means the current project. If it is a Git workspace, inspect its
   initial status so you can distinguish existing changes from the result.
2. Check `opencode --version` in the caller's execution environment. Use the
   installed OpenCode V2 CLI, its existing provider connection, and its normal
   permissions. The caller's shell sandbox does not necessarily constrain the
   OpenCode service. If a required boundary cannot be preserved, report that
   blocker before launching.
3. Compose a short handoff starting with `Task:`. Include only relevant context,
   paths, edit limits, and verification. Exclude credentials and unrelated
   conversation. Tell OpenCode to do the work directly in that workspace,
   preserve existing changes, and return the changed paths, checks and their
   results, and any blockers. The handoff does not authorize another agent
   launch, commit, or push.

## Select a model

- An explicit model or effort takes precedence over model auto. Pass an
  explicit `provider/model` with `--model`, preserving any requested `#variant`.
  Apply a separately requested effort through the matching variant for the
  selected model. For an effort-only request, identify the model the target
  workspace and selected agent would use, then apply that model's variant. If
  the model or matching variant cannot be identified, or an explicit variant
  conflicts with the requested effort, report the blocker and stop.
- When the user opts into model auto without an explicit model or effort,
  assess task complexity at the caller and follow [the OpenCode routing
  examples](references/auto-models.md). Use the target workspace's existing
  provider and check the exact model ID with `opencode models` there. Check
  any proposed variant against the target's model metadata when available.
  Report an unavailable selector and stop. If the variant is unlisted
  because metadata is unavailable, report that it is unverified and let
  OpenCode validate the exact selector at launch. Stop if it rejects the
  selector. Keep the chosen provider, tier, and variant throughout.
- With neither an explicit selection nor model auto, omit `--model` to use
  OpenCode's settings. Tell the user which selector will be used or that the
  CLI settings apply. Explain the choice for model auto.

## Launch

Set the shell tool's working directory to the target workspace. Pass the
handoff as one literal positional argument; use separate argv values when
possible, or quote it for the current shell without evaluating its contents.
Close stdin for this non-interactive call (for example, append `< /dev/null`
in a POSIX shell).

```sh
opencode run --agent build --format json 'Task: replace this example with the bounded handoff' < /dev/null
```

Use `build` for implementation and `plan` for analysis. `plan` is an agent
selection, so a required read-only boundary still needs read-only permissions.
Use an alternate primary-capable agent only if the user requests it. Model
auto is a caller-side selection. Keep the normal permission flow and leave
the CLI's `--auto` approval override unset.

## Verify and report

- Observe the process to completion. Check its exit status, JSON status or
  error events, final response, and stderr. Report the OpenCode session ID when
  it is available. Distinguish a requested selector from the model or variant
  observed in runtime metadata.
- At the caller, inspect the changes against the allowed scope (use Git status
  and diff in a Git workspace) and verify the acceptance checks. A successful
  CLI exit or a completion claim alone does not prove the task passed.
- Report what changed, the checks you verified, and any blocker. If the CLI,
  provider, or approval flow fails, report the observed failure. If observation
  times out, check the original session when possible and report an unknown or
  partial outcome if still unresolved. Do not silently launch a second session.
