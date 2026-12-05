# OpenCode model selection

When the user opts into model auto, assess the work at the caller. Use the
smallest tier that fits the task, based on the decisions and dependencies the
task involves.

| Task | Example selector on an OpenAI connection |
|---|---|
| Simple, well-specified change with a direct check | `openai/gpt-6-luna#high` |
| Typical implementation or debugging with meaningful trade-offs | `openai/gpt-6.2-sol#medium` |
| Deep or long-horizon work involving multiple components, difficult invariants, or significant design decisions | `openai/gpt-6.2-astra#high` |

OpenAI positions Luna for small, repeatable tasks, Sol for everyday work, and
Astra for demanding engineering or analysis. [OpenAI model selection](https://developers.openai.com/api/docs/guides/model-selection)

Use any user-supplied mapping in preference to these examples. Check
`opencode models` in the target workspace for the exact `provider/model` ID.
These examples apply to a workspace already using the named provider. Variants
depend on each model's catalog metadata and can be absent from the CLI model
listing. Use the target's catalog metadata if exposed. OpenCode rejects an
unknown variant during model resolution. If the target provider has no
applicable mapping or no available model for the selected tier, report what
is missing and stop. [OpenCode models and variants](https://opencode.ai/docs/models/#variants)
