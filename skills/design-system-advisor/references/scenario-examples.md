# Design-system guidance by scenario

These examples show decisions that fit particular users, tasks, and constraints. Read the closest case when it helps resolve an open decision. Reuse its reasoning where the conditions match. Start from the project's own system and explicit requirements, then use the [system chooser](chooser.md) or [shared foundations and patterns](foundations-and-patterns.md) for specific gaps.

## Consumer apps and responsive web

| Situation | One possible direction | What to carry into the design |
| --- | --- | --- |
| Native iPhone photo app for selecting and sharing several images | [Apple HIG](apple-hig.md) for the native selection and sharing behavior. | Keep photos prominent, reveal batch controls after selection, and retain the selected photos if sharing is canceled. Check text scaling and VoiceOver. |
| Android recipe app for browsing on phones and in resizable tablet windows | [Material 3](material-3.md) as a reference for adaptive layouts. | Use a single pane where reading space is limited. Show list and detail side by side when both are usable. Keep the query, selected recipe, and reading position as the window changes. |
| iOS and Android travel app with an established brand and ticketing system | Retain the product's semantic roles and use each platform's conventions for system navigation and interaction. | Keep ticket state and information hierarchy recognizable on both platforms. Adapt back behavior, native pickers, and system prompts to the platform. |
| Mobile store loses first-time shoppers before payment | Use conceptual or communication-first guidance to identify what the shopper needs at the point of commitment. | Place total price, delivery limits, and payment consequences where the shopper decides. Preserve form values and provide a recovery action after failure. |
| Existing ecommerce cart supports phones, tablets, and desktop | Recompose the existing cart components and tokens around the available space. | Place items and summary side by side with enough room, and stack the same content when narrow. Keep totals, quantity editing, and checkout reachable. Try realistic long item names and zoom. |
| Courier records delivery one-handed in areas with unreliable connectivity | Adapt the existing system or define the smallest local baseline for touch and status feedback. | Keep the current stop and frequent actions easy to reach. Give pending sync, confirmed delivery, and failure distinct text and recovery paths. |
| Touch kiosk for first-time check-in | Set a small baseline for legible instructions, touch targets, and simple recovery. | Group scanning, identity confirmation, and completion into clear steps. Keep back and recovery controls reachable, and provide a clear cue before a session expires. |

## Enterprise tools and professional workspaces

| Situation | One possible direction | What to carry into the design |
| --- | --- | --- |
| High-volume order triage with filtering and batch assignment | [IBM Carbon](carbon.md) can inform a data-heavy operating surface. | Choose table density for frequent comparison. Expose applied filters, selected counts, the scope of batch actions, and outcomes for partial failures. |
| Back-office approval with structured forms and exception handling | [Ant Design](ant-design.md) is a useful reference for dense enterprise forms. | Group fields by decision, place feedback near the relevant field, and give the final review enough space to show changes and consequences. |
| Collaborative board with ownership, status, and comments | [Atlassian Design System](atlassian.md) can inform task-focused collaboration. | Keep item identity recognizable across board, list, and details. Preserve the current filters and selection when the detail region collapses. |
| Windows support workspace with chat, tickets, and customer context | [Fluent 2](fluent-2.md) can guide desktop productivity layout and focus. | Give each pane a clear purpose and keyboard order. Collapse the lowest-priority context as space shrinks and preserve focus through the change. |
| Vector or photo editor with a canvas, layer panel, and inspector | [Adobe Spectrum 2](spectrum-2.md) can inform a canvas-first working environment. | Organize persistent tools by purpose. Keep frequent controls reachable and preserve selection and editing context as inspectors resize or collapse. |
| Monitoring dashboard for desktop shift work and mobile alerts | Keep one visual language and prioritize the most important job on each device. | Keep trends and comparisons available on desktop. On mobile, surface the alert, its scope, and the acknowledgement action before detailed charts. |
| Internal scheduling product supports touch tablets and keyboard-driven workstations | Extend the project's existing density and input variants. | Keep comparable time slots compact on workstations with an appropriate keyboard path. Preserve usable touch targets, the current day, and the selected resource on tablets. |

## Existing systems, local refinement, and audits

| Situation | One possible direction | What to carry into the design |
| --- | --- | --- |
| Mature product needs clearer settings hierarchy | Refine with existing type roles, gaps, and components. | Group settings by user goal and show their scope. Make immediate application and required save behavior clear. |
| CJK and translated labels crowd one toolbar | Use the existing frontend workflow and consult localization or layout guidance as needed. | Check actual glyph fallbacks, line height, and wrapping. Preserve essential actions and their keyboard access when secondary items move into overflow. |
| Focus and selection are hard to distinguish in dark mode | Audit against the project's theme and interaction rules. | Tie the finding to the affected state and token, then check that rendered focus stays visible and distinguishable while using the keyboard. |
| One new module must follow an explicitly requested system | Adopt it within that module's authorized scope. | Identify the relevant conventions and map them to the product's shared navigation, branding, and tokens. Raise conflicts that would change shared behavior. |
| Team requests a scored usability review of a signup journey | Use the existing formal UX audit workflow and its declared evidence scope. | Evaluate the journey through observed actions and outcomes. Keep project standards and design rationale out of blind evaluator handoffs. |
| API date parsing changes with no user-facing surface change | Follow the API task's engineering scope. | Focus on timestamp rules, error cases, and related tests. |

## Worked example: one order, three tasks

- **Customer checking delivery.** Put the current status, expected next step, and help entry first. A narrow window can move from list to detail. A wider one can show both when that helps the customer compare orders.
- **Operator assigning orders.** Keep comparison columns, filters, selected count, and batch actions together. If narrow-window assignment is supported, verify that switching views preserves the selection and the scope of the action.
- **Warehouse worker scanning a shipment.** Prioritize the scan result, next action, and recovery from a duplicate or failed scan. Use control density appropriate for the handheld device and the working environment.

For each surface, decide when to rearrange content using representative data, translations, zoom, and supported inputs. Check what remains reachable and what focus, selection, or draft state needs to survive the transition.
