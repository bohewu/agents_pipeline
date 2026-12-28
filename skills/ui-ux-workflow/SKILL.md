---
name: ui-ux-workflow
description: Create a compact concept or durable handoff for one UI surface or journey, with static wireframes, a clickable HTML concept preview, or both.
license: See repository license
---

# UI/UX Workflow

Produce a human-reviewable concept for one bounded experience. Approval-oriented describes the artifact's purpose; it does not require renewed approval when the direction is already approved. Stay conceptual rather than producing engineering specifications or implementation.

## Boundary and Pairing

This skill may produce a scoped assessment, low-fi structure, mid-fi direction, conceptual user/data/operation flows, state transitions, a provider-neutral prompt, and a thin external or read-only preview handoff.

For an open question about design-system direction, use `../design-system-advisor/SKILL.md` as optional guidance within the concept.

Do not produce implementation-ready layouts, component/API/data contracts, acceptance criteria, production code, full prototype editors, live integrations, or final branded design. Other skills or workflows are descriptive next steps only and require separate authorization:

- use `../ui-communication-designer/SKILL.md` for communication-first flow and copy review
- use `../frontend-aesthetic-director/SKILL.md` for authorized implementation after approval
- use `$run-ux` with suitable browser tooling for browser evidence and scoring

## UI Copy in Concepts

Omit unsolicited UI copy by default across pages, sections, controls, and states. Add it only for an explicit user or project requirement or a concrete product constraint, state, error, recovery step, or action consequence. Keep necessary titles, data, and actions, and show required instructions, errors, recovery steps, and warnings once at the point of use. For communication-first copy work, see the [UI copy rule](../ui-communication-designer/SKILL.md#ui-copy-rule).

## Choose the Delivery Form

Honor an explicit request, including natural-language choices such as “交付形式 interactive”. Otherwise use a default specified in the project's AGENTS.md. When neither is present, choose by review intent:

- **`static`** delivers static concept images or wireframes for reviewing layout, visual direction, or relationships. Inline sketches remain valid.
- **`interactive`** delivers a clickable concept prototype and a usable preview link. Prefer it when reviewers need to try navigation, state changes, or action outcomes.
- **`both`** delivers the interactive prototype plus static views of key states when reviewers need both forms. Use the same information architecture, copy, and sample data in both.

A bounded text or copy-only request can stay inline when the user did not ask for a visual or interactive deliverable. Delivery form and handoff depth are independent.

For an interactive preview, default to a self-contained HTML file with lightweight local CSS and JavaScript as needed. Use only synthetic data and simulate the main action, back navigation, cancellation, and the exceptions that matter to the journey. Keep state in memory and keep the preview isolated from product code, real data, services, and persistent writes. Give reviewers a direct link to the HTML file or a session preview. Open it and exercise the demonstrated paths when a preview environment is available. Use session artifacts unless the user requests a repo-owned preview location.

## Choose the Output Depth

### Compact concept

Use a compact concept when the user asks one bounded question, such as choosing a layout, clarifying a state, or sketching a short flow. Include only the sections needed to decide that question. Do not require a durable artifact, full flow set, schema, another workflow, or suggested next stage.

Identify the surface or journey, primary task, primary user, device priority, important non-happy-path state, and material content or trust constraints. Ask only when an answer would materially change the concept; otherwise label a conservative assumption.

Keep one dominant focus and primary task per screen. Use the smallest conceptual layout that supports the task, keep critical information inline, and cover relevant empty, loading, error/recovery, confirmation, and success states. Describe hierarchy, density, theme posture, progressive disclosure, and adaptation conceptually without inventing final tokens or implementation details.

Make direction specific enough to visualize: name the dominant region, reading order, relative panel emphasis, useful information density, and what should remain visually quiet. "Modern" or a style label alone is insufficient. A data-entry or comparison tool should prioritize records and controls; an editor should prioritize its canvas; an editorial page may prioritize a headline and media. These are conceptual choices, not pixel layouts or new required sections.

Use supplied references at their actual fidelity: preserve approved structure and content priority, identify transferable choices, and mark inaccessible references as uninspected. Include affected locale/long-content considerations. Do not require a moodboard, generated image, paid kit, new framework, or renewed approval for an already bounded direction.

Cover only devices explicitly requested or already required by the product's established support scope. A desktop-only concept does not acquire tablet or mobile deliverables; responsive or mobile work must describe requested adaptations clearly enough for review.

Finish when the bounded question is answered, the main action and relevant states are clear, device scope is respected, assumptions are visible, and optional follow-on work has not been treated as authorized.

### Durable v1 bundle

Use a durable bundle when the user asks for a complete conceptual handoff, a versioned artifact, all flows/states, or repo-owned bundle files. Before drafting or exporting it, read `../../protocols/UI_UX_WORKFLOW.md` and follow its nine-heading Markdown, five-artifact JSON, schema pairing, versioning, communication fields, template, output-path, and completion contracts. Do not produce the durable bundle from this summary alone.

The JSON is canonical when paired Markdown exists. Write repo-owned bundle files only when the user requests files; otherwise return the handoff inline. For file output, validate against `../../protocols/schemas/ui-ux-bundle.schema.json` and consult `../../protocols/examples/ui-ux-bundle.valid.json` when structural guidance is needed. Deliver an interactive HTML preview or static review views alongside the handoff when selected, using its conceptual decisions as the source.
