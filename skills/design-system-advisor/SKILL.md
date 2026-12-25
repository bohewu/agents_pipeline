---
name: design-system-advisor
description: Advise on design systems for UI/UX planning, interface implementation, visual refinement, or design consistency audits across web, desktop, and mobile. Use when choosing or applying layout, density, typography, tokens, components, or interaction principles for a user-facing interface. Skip backend-only changes, infrastructure, CLI tooling, and other tasks without a visual or interactive product surface.
license: See repository license
---

# Design System Advisor

Use this advisor directly to select a system or decide how one component should work. For wireframes, flows, and states, start with [ui-ux-workflow](../ui-ux-workflow/SKILL.md) and use this advice for open decisions. For task walkthroughs, evidence, and scoring on an interactive prototype or existing UI, use [`$run-ux`](../run-ux/SKILL.md) when requested.

## Establish the baseline

For product or cross-screen decisions, first identify the primary tasks, who performs each, target devices, input methods, and necessary density. Use those tasks to judge system fit. Then inventory representative current screens against the task baseline to find redesign gaps.

Preserve applicable project standards, including design guidelines, semantic tokens, and shared components. Honor explicit user overrides within scope, explain compatibility tradeoffs, and clarify only material ambiguities. Where standards are missing, define only what the surface needs. Keep design principles distinct from brand, tokens, and implementation choices. Library adoption or migration requires an explicit request.

## Choose a mode

- **Adopt** when the user names the main system. Skip selection. Translate its conventions for the requested platform and version directly into screen layout and interaction decisions. Note project deviations.
- **Adapt** when the direction is open. Use the [system chooser](references/chooser.md) to compare plausible candidates on the same representative tasks. Consider layout, interaction, accessibility, and what the product must still design. Limit comparison to what could change the decision. Choose one primary system by task fit. Borrow only for a named gap. Specify the pattern, task and context, device and input, and how it maps to the project or primary system's semantic tokens, shared components, and interaction contracts.
- **Audit** when the user asks about consistency or conformance. Judge against the project's own standards first. Record the applicable rule, concrete observation and evidence, effect on the user task, and smallest actionable recommendation. Where standards or evidence are missing, label any external benchmark as advisory and any unverified behavior as such.

For a known system, go straight to its reference in the chooser. Consult [shared foundations and patterns](references/foundations-and-patterns.md) or [scenario examples](references/scenario-examples.md) only as needed. Examples are advisory.

## Return the decision

Use the caller's existing format and scope. For one component or screen, a short direct recommendation and reason can suffice. For cross-screen recommendations, give enough conceptual detail to guide the wireframes.

- Name the main direction and the tasks that justify it.
- Describe concrete desktop and mobile layouts and interactions for in-scope platforms only.
- Identify which current screens should change, the gap against the new baseline, and supporting evidence.
- Specify tasks and states to validate in a prototype, including what should happen.

Separate supplied facts, observations, and assumptions. Source and tokens can show intent or wiring. Mark appearance, responsive behavior, and interactions unverified without corresponding renders or exercised behavior.

## Authority

Advice fits the caller's existing workflow and scope. Implementation and repair need separate authorization. Follow the analysis-only, browser journey, scoring, and `not_evaluable` contracts when `$run-ux` is in scope. Keep source, design intent, and derived recommendations out of blind evaluator handoffs.
