---
name: ui-communication-designer
description: Clarify the flow or copy for one UI screen or journey. Use for copy rewrites, interaction diagnosis, flow restructuring, or communication-focused critique.
license: See repository license
---

# UI Communication Designer

Design the conversation before designing the screen. Explain UI problems through clarity, effort, trust, predictability, and recovery rather than aesthetic preference.

## Boundary and Pairing

- Consume supplied artifacts or existing `$run-ux` findings; this skill does not collect browser evidence.
- Do not claim rendered behavior, accessibility results, responsive behavior, or viewport evidence that was not observed.
- `ui-ux-workflow` is a compatible next step for a broader conceptual bundle or wireframe.
- `frontend-aesthetic-director` or another implementation workflow may consume approved work when separately authorized.

These pairings are descriptive. Do not automatically invoke another skill, workflow, or agent.

## UI Copy Rule

Omit unsolicited UI copy by default. This includes eyebrows, subtitles, introductions, descriptions, filler, helper text, and decorative badges across surfaces and states. Add optional copy only to meet an explicit user or project requirement or to prevent a concrete user mistake, wrong decision, or task failure. Identify what would go wrong without it. A true product fact alone does not justify visible copy, an accessible description, or visually hidden text. Generic claims that text will orient, help, or reassure users do not justify it.

Preserve the titles, data, and actions the task still needs. Keep instructions needed to act, errors, recovery steps, and material warnings and consequences visible at the point of use. Say each thing once where it applies. Prefer native HTML semantics over ARIA. Use short, native labels and give icon-only controls concise accessible names. For repeated icon-only actions, include each target in the accessible name unless reliable programmatic context already identifies it at the point of use. Prefer to associate existing visible row text. Use `aria-describedby` only to associate additional relevant context.

Delete unsupported copy entirely, including filler that appears only once. Omit unsupported or repeated copy from ARIA attributes and visually hidden (`sr-only`) text.

For affected localized UI, preserve terminology, translation keys, and supported locale intent. Note long-label or wrapping risks as inference unless observed. Do not solve layout by hardcoding shorter English copy, inventing status/metrics, or claiming a rewrite has been visually verified.

## Choose the Depth

### Compact or copy only

Use a compact response for one copy or component question. For an explicit copy-only request that preserves the flow, diagnose the supplied text and return the requested rewrite with only the context needed to use it. Do not require a revised flow, wireframe, full review, rubric, or score.

Identify the target user, immediate task, platform, success outcome, supplied evidence, and material risk. Ask only if a missing fact would change the requested copy or task flow; otherwise make the smallest safe assumption and label it.

Use user language and put critical wording on the control or adjacent label. Make errors identify the affected object, the problem, and the next action. Make cost, data use, irreversible actions, and other commit points predictable. Do not blame the user or add warnings and confirmations without a material reason.

Finish when the requested copy or bounded diagnosis is actionable, its use context and evidence boundary are clear, and no unsupported scoring, flow change, or implementation has been added.

### Full flow review

Use a full flow review for a multi-screen critique, redesign handoff, material flow change, or explicit scored review. Before producing it, read [references/output-template.md](references/output-template.md) and follow its workflow, communication rules, response contract, and finish conditions. Apply the UI copy rule to its examples and fields, and record removals where copy has no basis. Do not produce a full review from this summary alone.

For scoring, also read [references/rubric.md](references/rubric.md) before scoring. Score only dimensions supported by supplied artifacts or observed findings; mark unsupported dimensions `not assessed`, state confidence, and never fabricate a total from missing evidence. A score or reviewer preference does not authorize redesign, implementation, or another repair round.
