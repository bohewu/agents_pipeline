---
name: agy-exec
description: Hand one bounded coding or analysis task to the Antigravity CLI from any shell-capable harness. Use only when the user explicitly requests agy-exec or asks to delegate the task to Antigravity.
license: See repository license
---

# Antigravity Exec

Use the caller's shell or process tool to start one fresh Antigravity CLI
conversation. The caller owns the handoff and verifies the result.

## Prepare the handoff

1. Establish the target workspace, task, allowed changes, and acceptance
   checks. Use the current workspace when the user clearly means it. In a Git
   workspace, inspect the initial status to distinguish existing changes.
2. Check `agy --version` and, if flags are in doubt, `agy --help` in the caller's
   environment. Use the account and authentication already configured in the
   installed CLI. Keep its permission settings. For a local Linux keyring
   sign-in, check the launch environment below before reporting an auth blocker.
3. Write a short handoff starting with `Task:`. Include relevant paths, work
   limits, checks, and the requested output. Omit unrelated conversation and
   credentials. Tell Antigravity to preserve existing changes, work directly
   without delegating further, and report changed paths, checks, and blockers.
   The handoff does not authorize a commit or push.

### Local Linux keyring sign-in

`agy` can mistake inherited `SSH_CONNECTION` or `SSH_CLIENT` variables for a
remote session and miss the login in the desktop keyring. If either is present,
check whether the caller is actually running locally. Check presence only;
do not print the values.

Only when the caller is on the same Linux desktop host and user account as a
working local `agy` login, and the variables are stale, remove both from the
environment of each `agy` subprocess for this invocation. Apply the same
environment to `agy models` and the task launch. Keep the caller's environment,
`HOME`, `DBUS_SESSION_BUS_ADDRESS`, and `XDG_RUNTIME_DIR` unchanged. A bounded
authentication check without submitting a task is:

```sh
env -u SSH_CONNECTION -u SSH_CLIENT agy --output-format json \
  --print-timeout 20s --print /model < /dev/null
```

Keep the SSH environment intact for real SSH, remote runners, and unknown
environments. If the appropriate auth path still fails, report the blocker and
point to [Antigravity authentication](https://antigravity.google/docs/install/).
After a failed task launch, change the subprocess environment and try again
only if you can confirm that no task started.

## Select a model

- An explicit model or effort takes precedence over model auto. Check
  available selectors with `agy models` in the target workspace. Pass the
  model with `--model` and a separately requested effort with `--effort`.
  Use `--effort` alone to apply it to the CLI's current model. If an explicit
  effort differs from the effort pinned in the model slug, report the conflict
  and stop. A matching pinned slug already carries the requested effort.
- When the user opts into model auto without an explicit model or effort,
  assess task complexity at the caller and choose a selector using
  [the Antigravity routing examples](references/auto-models.md) and the available
  `agy models` entries. Antigravity uses the configured connection and has no
  `--provider` flag.
- With neither an explicit selection nor model auto, omit both flags to use
  Antigravity's settings. Tell the user which selector will be used or that
  the CLI settings apply. Explain the choice for model auto. If a choice is
  unavailable or rejected, report the blocker and stop.

## Launch

Set the shell tool's working directory to the target. Pass the handoff as one
literal argument and close stdin. Use a finite `--print-timeout` appropriate
for the task and give the caller's process timeout extra time to collect output.

```sh
agy --output-format json --print-timeout 5m --disable-slash-commands \
  --print 'Task: replace this example with the bounded handoff' < /dev/null
```

Model auto is a caller-side selection. Antigravity's `--mode=auto` selects an
agent execution mode, alongside `--mode=plan` and `--mode=accept-edits`. Keep the
configured execution mode unless the user chooses another one. A standalone
`--auto` approval flag is absent from `agy`. Keep normal tool approvals and
leave `--dangerously-skip-permissions` unset. For a read-only task, check that
the existing permissions enforce read-only access.

## Verify and report

- Check the process exit code, JSON `status` and `response`, and stderr for
  denial or approval notices. Headless mode can soft-deny a tool and still
  return exit `0` and `SUCCESS`. Treat a denied required action as a blocker
  unless the caller can independently verify the requirement was met.
- Inspect the actual changes against the allowed scope and run the acceptance
  checks at the caller. Report changed paths, verified checks, blockers, and
  `conversation_id` when available. Label model or effort as requested unless
  runtime evidence confirms it.
- If observation ends before a terminal result, check the original conversation
  if possible. Report an unknown or partial outcome without launching a
  replacement conversation automatically.
