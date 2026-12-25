# Shared foundations and patterns

Use the sections relevant to the surface. Reuse project standards where they exist. When starting from scratch, define just the roles and behaviors the surface needs and verify them with representative content.

## Foundations

- **Tokens and color.** Map reference values such as palette steps to semantic roles for surfaces, text, borders, focus, and status. Start with existing semantic roles before adding component-level tokens. Pair foreground and background roles across interaction states and themes. Reinforce status with text or a meaningful icon.
- **Type.** Assign text styles by role, such as a page title, field label, body text, or table value. Check legibility, line height, line length, wrapping, and scaling. Align comparable numeric values and consider tabular figures where scanning columns matters.
- **Spacing and size.** Use a small spacing and size scale for insets, gaps, controls, and targets. Give related items smaller gaps than the space between groups. Keep readable text and usable hit areas in compact variants.
- **Shape and depth.** Use consistent radii for related surfaces. Use borders, tone, or shadows to express meaningful separation or elevation. Reserve noticeable hierarchy for the active surface or primary task.
- **Motion.** Use transitions to show continuity, state changes, or the source of an action. Respect reduced-motion preferences and keep essential feedback available without animation.

## Layout

Align to shared edges or baselines. Make groups evident through proximity, and repeat gap patterns to establish visual rhythm. Use **Stack** for vertical grouping, **Inline** for actions or metadata that can wrap, **Grid** for aligned columns, **Container** for readable width and page insets, and **Split View** for persistent adjacent regions such as list and detail. Choose breakpoints where actual content no longer fits or stays usable. Check before and after each layout change. Preserve task access, useful reading order, and focus when a region stacks, collapses, or moves.

## Components and states

Define content slots, inner padding, alignment, visible size, and actual hit area together. Choose compact, regular, or touch-friendly variants based on task and input. Check default, hover where supported, keyboard focus, pressed, selected, disabled, busy, and error states where relevant. Include empty and loading states at the pattern level. Keep focus distinguishable from selection, provide accessible names for icon controls, and make unavailable or invalid actions understandable.

## Patterns

| Pattern | Decision to check |
| --- | --- |
| Navigation | Distinguish current location and keep destinations reachable when navigation condenses. |
| Form | Group fields, keep labels visible, and place validation and recovery next to the affected input. |
| Dialog | Give it a clear purpose and action labels. For modal dialogs, manage focus on open and restore it when closing. |
| Data table | Match headers and actions to scanning and comparison tasks. Check sorting, selection, overflow, and batch action scope. |
| Settings | Group by what users want to change and show whether a change applies immediately or needs saving. |
| Dashboard | Prioritize the signals that drive action. Show units and time range for metrics that need them. |
| Editor | Keep the workspace primary, organize persistent tools by purpose, and keep panel focus and common shortcuts predictable. |

## Accessibility, keyboard, locale, and themes

- **Keyboard and access.** Exercise the main task without a pointer. Check visible, unobscured focus, logical navigation order, and escape or recovery from overlays. Use the platform's semantics and follow established composite widget key behavior. Check accessible name, role, status announcements, contrast, zoom or text scaling, and reduced motion as relevant. On the web, check custom widget behavior against the applicable pattern. [WAI-ARIA Authoring Practices patterns](https://www.w3.org/WAI/ARIA/apg/patterns/)
- **Localization.** Try long translated labels, realistic values, and CJK text with the intended fonts and fallbacks. Check line breaking, line height, glyph clipping, truncation, and mixed-script content. Keep critical instructions and actions readable. Test bidirectional layout if supported.
- **Themes.** Check text, state and focus contrast in each supported theme with actual token pairings. Include forced colors or increased contrast where supported. Inspect images, borders, disabled states, overlays, charts, and status indicators that carry meaning.

## Device and evidence checks

- **Web.** Resize through supported widths and zoom levels with real content. Exercise keyboard and touch where supported. Check reflow, horizontal overflow, focus visibility, and browser semantics.
- **Desktop.** Resize and, where applicable, use split windows and OS display scaling. Exercise common shortcuts, menu and panel focus, and the window's minimum usable size.
- **Mobile.** Check safe areas, readable targets and their spacing, text scaling, relevant orientations, and whether the software keyboard obscures a field or action. Exercise one-handed or assistive interaction when it matters to the task.
- **Evidence.** Source can show how tokens, variants, breakpoints, and accessibility attributes are wired. A static render can show visible hierarchy or clipping at one state. Use a live render to verify interaction, resizing, focus, and recovery. Use the relevant accessibility inspection or assistive technology for claims about assistive behavior.
