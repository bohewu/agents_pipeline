# Choose a design-system reference

Go directly to the requested or established system where it applies. For an open choice, use these example contexts to shortlist plausible references. Include project-specific or other mature systems when they fit the tasks. Check guidance for the relevant version and platform in official or project-owned docs.

| Reference | Strong starting context |
| --- | --- |
| [Apple Human Interface Guidelines](apple-hig.md) | Native Apple experiences where platform idioms and system behaviors matter. |
| [Google Material Design 3](material-3.md) | Android and adaptive experiences that benefit from role-based color, type and window-driven layouts. |
| [Microsoft Fluent 2](fluent-2.md) | Microsoft ecosystem and desktop productivity surfaces with complex panes and keyboard use. |
| [IBM Carbon](carbon.md) | Enterprise administration and data-heavy operational tools. |
| [Atlassian Design System](atlassian.md) | Collaborative work management and task-focused product interfaces. |
| [Ant Design](ant-design.md) | Enterprise web applications with structured workflows, dense forms and management views. |
| [Adobe Spectrum 2](spectrum-2.md) | Creative and professional tools where a primary workspace coexists with persistent controls. |

## Compare by task

Take the same representative tasks through each candidate. Where does the user start, what must stay visible together, and how does density change with the available space and input? How do users act, recover from errors, and keep their place with touch, keyboard, or enlarged text where relevant? Identify what each system helps decide and what the product still owns, such as approval rules or editor behavior. Explain which tradeoff matters most and choose one primary system. Stop once the choice is clear.

## Borrow for a specific gap

For example, if a support agent cannot read a ticket beside the queue with enlarged text on a touch device, borrow Material 3's adaptive list-detail pattern. Show one pane when both no longer fit. Reuse the project's text and selection tokens and shared queue row and detail view. Keep Back behavior consistent by restoring the filter, scroll position, and focus on the originating ticket.
