# Antigravity model selection

When the user opts into model auto, assess the work at the caller. Use the
smallest tier that fits the task, based on the decisions and dependencies the
task involves.

| Task | Example selector on an Antigravity account |
|---|---|
| Simple, well-specified change with a direct check | `gemini-4-hydrogen-medium` |
| Typical implementation or debugging with meaningful trade-offs | `gemini-4-neon-medium` |
| Deep or long-horizon work involving multiple components, difficult invariants, or significant design decisions | `gemini-4-carbon-high` |

Use any user-supplied mapping in preference to these examples. Check
`agy models` in the target workspace; availability depends on the account.
For manual selection, `--model gemini-4-carbon --effort high` is an alternative
to a pinned effort slug. If there is no applicable mapping or no available
model for the requested tier, report what is missing. Do not change the
connection or downgrade the tier without the user's direction.

[Google's Neon launch notes](https://antigravity.google/blog/gemini-4-neon-in-google-antigravity/)
position Hydrogen for routine work, Neon for demanding everyday work, and
Carbon for deep, long-horizon projects.
