---
name: design-system-advisor
description: Advise on design systems for UI/UX planning, interface implementation, visual refinement, or design consistency audits across web, desktop, and mobile. Use when choosing or applying layout, density, typography, tokens, components, or interaction principles for a user-facing interface. Skip backend-only changes, infrastructure, CLI tooling, and other tasks without a visual or interactive product surface.
license: See repository license
---

# Design System Advisor

Use this skill when design-system guidance would help a specific interface decision. Advice can inform the existing concept, frontend work, or review. The caller retains its scope, deliverable, and authority.

## Establish the baseline

Identify the surface, product type, target platform and input methods, primary users and tasks, and necessary density. Use available project evidence such as design guidelines, semantic tokens, shared components, and representative screens. Use the established project system where it applies. Apply explicit user overrides within their stated scope and call out the affected conventions and compatibility tradeoffs. If the scope of a conflict is unclear, preserve project conventions outside the unambiguous change and clarify only if resolving the conflict materially changes the outcome.

Keep four decisions distinct. **Principles** describe hierarchy, layout, or behavior. **Brand** defines the visual identity. **Frameworks and libraries** supply implementation primitives. **Tokens** name and encode reusable design decisions. Using a system's principles can work with the existing brand, stack, and semantic tokens.

## Choose a mode

- **Adopt** when the user names a system. Apply its relevant conventions for the requested platform, version, and surface. Note any project deviations and keep library adoption or migration within the explicit request.
- **Adapt** when the user wants a direction. Choose one primary direction based on the product, platform, task, and density. If the project has no standard, define only the baseline decisions this surface needs. Consult other systems only for a named gap and explain how the borrowed principle fits the primary direction.
- **Audit** when the user asks about consistency or conformance. Judge against the project's own standards first. Record the applicable rule, concrete observation and evidence, effect on the user task, and smallest actionable recommendation. Where standards or evidence are missing, label any external benchmark as advisory and any unverified behavior as such.

## Read what the decision needs

Use the [system chooser](references/chooser.md) when selecting a direction, or go directly to the relevant system from its links when the system is known. Use [shared foundations and patterns](references/foundations-and-patterns.md) for a specific decision about tokens, layout, components, accessibility, localization, devices, or themes. Read only the needed reference or heading.

Consult [scenario examples](references/scenario-examples.md) when a similar task helps explain a tradeoff. Adapt the reasoning to the current product, inputs, and constraints.

Return the mode, baseline, and specific decision or finding with its rationale, evidence, and material limits in the caller's existing output. Use rendered evidence for appearance, responsive behavior, and interaction. Source and tokens can establish intended rules or wiring. Label claims that require a render or an exercised interaction as unverified when that evidence is missing.

## Existing workflows

Concept and frontend workflows can use this advice for an open decision while preserving approved scope and intent. Audit is advisory. When `$run-ux` is in scope, follow its analysis-only, scoring, browser journey, and `not_evaluable` contracts. Keep source, design intent, and recommendations derived from them out of blind evaluator handoffs. Implementation and repair require their own authorization.
