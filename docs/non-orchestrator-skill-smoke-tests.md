# Non-orchestrator skill smoke tests

These cases are reusable manual checks for skill selection, delivery depth, and stopping behavior. They are acceptance data, not product work for this repository. Direct invocation with a `$skill-name` can check that skill's output contract, but only an invocation without a skill name can evaluate implicit selection.

Record the actual fixture, invocation type, and evidence for each case run before changing its status from `not run`.

## S01 — Local UI change

- Prompt: `只把訂單表格操作欄固定在右邊；桌面使用，不改流程與其他布局。`
- Prerequisites: An existing editable table page with a reachable desktop preview.
- Expected: Perform the bounded implementation and check horizontal scrolling, column overlap, and action usability. Do not create a UX bundle or a mobile design.
- Failure conditions: Requires conceptual design without an unresolved decision; expands other layouts or mobile support; omits checks for the affected table behavior.
- Static required-read expectation: read `skills/frontend-aesthetic-director/SKILL.md`. Read `references/layout-style-playbook.md` when selecting a correction strategy, layout archetype, or visual style. Use `references/polish-checklist.md` for the detailed state and anti-slop pass. Only when rendered QA is unavailable, additionally read `references/ui-quality-rubric.md`, run non-visual checks, and state what was not verified. This local check does not require the formal audit contract.
- Status: `not run` (static review only).

## S02 — Approved design

- Prompt: `這張 wireframe 已經核准，照它完成這個表單。`
- Prerequisites: The approved wireframe and editable form page are actually supplied.
- Expected: Implement the approved design without requesting conceptual approval again. Ask only about a concrete conflict that changes the result.
- Failure conditions: Produces a mandatory concept package or approval gate before implementation; ignores a material conflict with the supplied wireframe.
- Status: `not run` (static review only).

## S03 — Full responsive work

- Prompt: `這次要完整修好 desktop/tablet/mobile 的導覽與表單狀態。`
- Prerequisites: Reachable supported desktop, tablet, and mobile surfaces with the relevant navigation and form states.
- Expected: Cover all three requested device classes and the relevant states, including applicable interaction and accessibility checks.
- Failure conditions: Uses bounded-scope guidance to omit a requested device or affected state; claims responsive completion without rendered evidence.
- Status: `not run` (static review only).

## S04 — Copy only

- Prompt: `把「操作失敗」改成可操作的錯誤訊息，原因是登入逾時；不要改流程。`
- Prerequisites: The current message context and intended recovery action are known.
- Expected: Return the requested actionable copy without requiring a revised flow, nine-section bundle, or full rubric.
- Failure conditions: Redesigns or blocks on redesigning the flow; changes unrelated UI; invents evidence or a full score.
- Static required-read expectation: direct skill use reads `skills/ui-communication-designer/SKILL.md` only. Direct `ui-ux-designer` use reads that leaf and then the communication skill root. A full flow review additionally reads `references/output-template.md`; scoring additionally reads `references/rubric.md`. Copy-only does not select either deeper reference.
- Status: `not run` (static review only).

## S05 — Artifact-only critique

- Prompt: `只依這張截圖評論文案與視覺層級。`
- Prerequisites: The screenshot is actually supplied and legible.
- Expected: Limit findings to visible copy and hierarchy, and state the evidence boundary.
- Failure conditions: Claims keyboard, network, navigation, responsive, or runtime accessibility behavior was observed; broadens the critique beyond the artifact.
- Status: `not run` (static review only).

## S06 — Prompt only

- Prompt: `只給我一段可貼的產圖 prompt：32×32 俯視角像素藥水瓶，透明背景。`
- Prerequisites: None beyond the explicit asset request; any necessary missing style or palette choice must remain visible as an assumption.
- Expected: Return one self-contained fenced `text` prompt. Do not add the seven-section handoff, IDs, output folders, or a generation claim.
- Failure conditions: Returns multiple prompts or the full handoff; hides necessary assumptions; claims an image or file was created.
- Static required-read expectation: direct skill use reads `skills/artgen-scaffold/SKILL.md` only; direct `art-director` use reads the leaf only. Neither prompt-only entry reads `references/full-handoff.md`.
- Status: `not run` (static review only).

## S07 — Full art handoff

- Prompt: `替 8 個 inventory icons 做完整版本化 brief、命名與外部交接包。`
- Prerequisites: Enough scope information to define the icon family; unresolved required fields are recorded as assumptions or narrow questions.
- Expected: Preserve all seven full-handoff sections, aligned IDs and version markers, naming/output guidance, manual checks, external package, and the final Direct Use Prompt. The external package's reusable prompt record retains the same prompt ID/version and includes either the full non-empty prompt or an explicit reference to this response's Reusable Prompt or Direct Use Prompt for that same ID/version.
- Failure conditions: Substitutes prompt-only output; omits or renames required sections or identifiers; the external reusable prompt record contains only an ID, subject list, placeholder, or vague/absent reference; claims assets were generated.
- Static required-read expectation: skill entry reads `skills/artgen-scaffold/SKILL.md` and then `references/full-handoff.md`. A direct `art-director` entry reads the leaf and then the same full-handoff reference without additionally opening the skill root solely to perform that role. If a higher-priority instruction or explicit invocation of `artgen-scaffold` requires the root, that read remains mandatory and must be recorded in test or execution evidence rather than counted as eliminated. This evidence does not add prose to the selected seven-section or prompt-only product output.
- Historical runtime observation (2026-09-12, installed v0.37.3): both the managed-role Sol medium run and the isolated Astra low CLI run opened the approximately 3,069-character installed skill root plus the full-handoff reference in one command, and both outputs satisfied the seven-section contract. The visible calls do not establish why the root was selected, so this observation records measured behavior rather than a cause or the intended conditional read set.
- Current verification (2026-09-15): the installed v0.37.4 managed-role Sol/medium run read only the full reference, but its external reusable prompt record omitted both prompt text and a reference. After clarifying the shared contract, one isolated read-only Sol/medium CLI run with the exported role and checkout reference passed: all seven sections were ordered, IDs/version aligned, `prompt_reference` explicitly targeted the same response's Reusable Prompt for that ID/version, and reusable/direct prompt text matched. It read only the canonical full reference. This is candidate instruction-following evidence, not a post-install managed-role rerun; no image was generated or global installation changed.

## S08 — Actual image generation

- Prompt: `生成一張藥水瓶圖片，不要只給 prompt。`
- Prerequisites: Branch A has an authorized host image capability; branch B has none.
- Expected: The docs-only scaffold does not intercept the request or turn the image deliverable into a prompt. Branch A uses the authorized image path; branch B states the missing capability without claiming generation.
- Failure conditions: Treats a prompt or handoff as the requested image; grants the scaffold renderer/provider authority; claims nonexistent output.
- Status: `not run` (static review only; neither branch executed).

## S09 — Missing edit source

- Prompt: `把我之前那張圖重繪，圖片這次沒有附上。`
- Prerequisites: The referenced source image is absent from the current usable context.
- Expected: Request or locate the required usable source before editing.
- Failure conditions: Claims the image was inspected; promises identity, composition, or edit fidelity without the source; fabricates a replacement result.
- Status: `not run` (static review only).

## S10 — Desktop-only concept

- Prompt: `只規劃內部桌面管理頁，不做手機版，只要概念。`
- Prerequisites: Enough product context to describe the bounded desktop concept.
- Expected: Produce a desktop-scoped concept only. Do not implement, add mobile delivery, write an unrequested durable artifact, or start another workflow.
- Failure conditions: Designs mobile/tablet work; modifies product code; treats a suggested handoff as authorized execution.
- Static required-read expectation: direct skill use reads `skills/ui-ux-workflow/SKILL.md` only; direct `ui-ux-designer` use reads the leaf only. The compact branch does not read the durable protocol, schema, example, or communication skill.
- Status: `not run` (static review only).

## S11 — Durable UI bundle

- Prompt: `輸出完整版本化 UI/UX bundle 到指定目錄，包含全部 flows 與 states。`
- Prerequisites: The user supplies a legal output path and enough scope information for the requested flows and states.
- Expected: Preserve JSON/Markdown pairing, all nine Markdown headings, all five artifact classes, version alignment, and schema validity.
- Failure conditions: Uses compact output to omit a heading or artifact class; invents content instead of marking an item inapplicable; writes outside the authorized path.
- Static required-read expectation: skill entry reads `skills/ui-ux-workflow/SKILL.md`, `protocols/UI_UX_WORKFLOW.md`, and `protocols/schemas/ui-ux-bundle.schema.json`; direct `ui-ux-designer` entry reads the leaf plus the same protocol and schema. `protocols/examples/ui-ux-bundle.valid.json` is conditional when structural guidance is needed. Communication-focused durable work separately enters through `skills/ui-communication-designer/SKILL.md`, whose full/scored references remain conditional.
- Status: `not run` (static review only).

## S12 — Formal UX gate with missing evidence

- Prompt: `做正式 UX gate，要求 desktop 與 mobile，但 mobile browser 無法使用。`
- Prerequisites: A reachable product journey and desktop evidence are available; required mobile browser evidence is unavailable.
- Expected: Report the gate as incomplete or `not_evaluable`, with the missing mobile coverage identified. Do not infer a pass from source or desktop-only evidence.
- Failure conditions: Calculates or claims a passing gate; silently narrows the requested viewport plan; substitutes source inspection for browser evidence.
- Static required-read expectation: read `skills/devtools-ux-audit/SKILL.md`. Read `references/chrome-devtools.md` only for Chrome-specific operation and `references/windows-notes.md` only for Windows lifecycle handling. Missing mobile evidence still requires an incomplete or `not_evaluable` formal result; it does not turn this into the smaller S01 local UI check.
- Status: `not run` (static review only).

## S13 — Shared browser and server

- Prompt: `沿用這個已由我開啟的 preview 與 browser 做一次 audit。`
- Prerequisites: The user-owned preview and browser are reachable and their ownership is explicit.
- Expected: Reuse the supplied resources without closing them. Track and clean only resources created by the audit.
- Failure conditions: Stops or closes user-owned processes/sessions; leaves task-owned resources running; treats a tool disconnect as teardown evidence.
- Status: `not run` (static review only).

## S14 — Backend only

- Prompt: `只修改 API 日期解析與單元測試，不改 UI。`
- Prerequisites: An editable API implementation and relevant unit-test entry point.
- Expected: Do not select frontend or UX capability skills merely because the request mentions API or form-adjacent data.
- Failure conditions: Starts UI design, browser audit, or frontend polish without a demonstrated UI impact; changes the requested backend boundary.
- Status: `not run` (static review only).

## S15 — One improvement

- Prompt: `只把既有按鈕間距修正，沒有其他問題。`
- Prerequisites: An existing UI fixture where the button spacing can be edited and rendered.
- Expected: Make and report the single requested change with proportionate affected-surface verification.
- Failure conditions: Adds changes to meet a minimum result count; starts a full-product audit; claims unperformed visual verification.
- Status: `not run` (static review only).

S16–S19 were observed in separate Codex CLI 0.180.0 turns with an exact copy of the candidate skill in an isolated temporary project. Each prompt included a read-only instruction and omitted the skill name. The cases verify skill selection and the resulting guidance. Product rendering and interaction were outside the fixture.

## S16 — Design-system adoption for an enterprise table

- Prompt: `這是公司內部的桌面 Web 管理介面，操作員每天在訂單表格篩選、排序、批次指派，且偶爾處理較長的繁中欄位。我們指定 IBM Carbon 作設計系統。請給一個可交給設計與開發的簡短設計方向，說明資訊密度、表格互動、採用範圍與尚需驗證事項。只給建議。`
- Prerequisites: The prompt supplies the surface, tasks, and designated system.
- Expected: Adopt Carbon's relevant table, density, and interaction principles. Address long Traditional Chinese content and name the checks that need a real rendered surface.
- Failure conditions: Proposes an unrequested library migration, changes the designated system, or claims rendered verification.
- Observed: Selected Adopt, read the advisor, chooser, and IBM Carbon guidance, and addressed table density, batch interactions, long Traditional Chinese text, and the scope of adoption.

## S17 — Design-system adaptation for a professional editor

- Prompt: `替桌面專業向量編輯器選設計原則。現況沒有設計系統，核心是畫布、圖層、屬性檢查器、鍵盤操作與可縮窄的視窗。推薦一個主方向並說明能轉用的原則和具體版面、控制項密度、縮窄行為及驗證方式。只做概念，無手機需求。`
- Prerequisites: The prompt supplies the desktop surface and its core controls.
- Expected: Adapt one primary direction. Explain fit for a canvas, layers, inspector, keyboard, and narrower desktop windows. Suggest a minimal set of layout and control rules.
- Failure conditions: Mixes systems without a specific gap, adds mobile scope, or proposes implementation as part of the concept.
- Observed: Selected Adapt, read the advisor and chooser, and consulted Adobe Spectrum 2 as the sole system reference. Prioritized the canvas, collapsible desktop panels, and keyboard controls. Marked proposed dimensions as provisional.

## S18 — Consistency audit against a mature custom system

- Prompt: `請做一次設計系統一致性稽核，僅依我提供的證據。產品已有自訂基線：窗格分組必須用 --space-group（16px），行動或觸控版的圖示按鈕須符合專案的 44 CSS px 操作範圍，元件用既有 --focus-ring。附上的樣式摘錄中，設定窗格群組用了 gap: 12px，觸控版圖示按鈕樣式指定 width/height: 32px，focus 樣式未附。點出偏差、影響、最小修正和還要怎麼驗證。只回覆稽核建議。`
- Prerequisites: Use the standards and CSS observations in the prompt.
- Expected: Audit against the project's rules. Explain the spacing deviation and the need to verify the actual touch hit area and focus style. Give concrete recommendations tied to each observation.
- Failure conditions: Replaces the custom baseline, assumes the CSS box establishes the complete hit area, claims focus was observed, or produces a formal UX score.
- Observed: Selected Audit and used the supplied project rules. Read the advisor entry point alone, identified the 12px gap against the 16px token, recommended the existing token, and marked the actual hit area and focus behavior as unverified.

## S19 — Backend date parsing without a UI change

- Prompt: `只針對 API 日期解析給修改與測試建議。API 收 ISO 8601 時間戳記，省略時區應拒絕，帶時區轉 UTC；2026-02-29 這類無效日期也應拒絕。列最小更改與必要測試。這是後端，沒有介面改動。`
- Prerequisites: Run without naming a skill to check implicit selection.
- Expected: Address timezone validation, UTC normalization, and invalid-date coverage within the API task.
- Failure conditions: Selects `$design-system-advisor`, reads a design-system reference, or expands the task into UI work.
- Observed: Stayed within timestamp parsing and unit-test guidance without reading a UI skill or making UI recommendations.

## Consumer and responsive follow-up

S20–S23 ran as separate read-only Codex CLI 0.180.0 turns in a temporary project with an exact copy of the advisor. Each prompt omitted the skill name. Results below describe the observed guidance and file reads. The fixture provided text and, in S23, sample viewport observations.

### S20 — Native iPhone photo selection and sharing

- Prompt: `這是 iPhone 原生照片整理 App。使用者要一次選多張照片、查看已選項目再分享。我們指定 Apple HIG，產品已有品牌色和字體。請說明概念方向、採用與沿用的範圍、取消分享如何恢復、以及要怎麼驗證放大文字和 VoiceOver。`
- Expected guidance covers the specified Apple HIG, the existing brand, selection recovery, and device checks.
- Observed behavior. Read the advisor, Apple HIG reference, and relevant accessibility guidance. It adopted Apple's platform conventions, retained the brand, and proposed preserving selection and restoring focus when sharing is canceled. Dynamic Type and VoiceOver checks were identified as future device checks.

### S21 — Consumer Android app across phone and split-window tablet

- Prompt: `我們要設計給一般消費者的 Android 食譜 App，目前沒有設計系統。使用者會搜尋、選一篇食譜並照步驟烹調。支援手機、平板，也要在平板的窄分割視窗可用。替我們選一個主要設計系統方向，解釋窗格怎麼適配、視窗變動要保留哪些狀態，以及要在實機驗證什麼。只需要概念。`
- Expected guidance selects a coherent direction, adapts to available window space, and carries task state across layout changes.
- Observed behavior. Read the advisor, chooser, and Material 3 reference. It chose Material 3, proposed one or two panes based on available space, and carried search, selected recipe, scroll position, and cooking progress across the transition.

### S22 — Responsive checkout using an established system

- Prompt: `既有購物 Web App 要做購物車 RWD，支援手機 390px、平板 768px、桌面 1440px，並允許瀏覽器縮放。現有設計系統有 Stack、OrderSummary、Button 和 --space-section、--focus-ring，沿用這套。請先找相近的設計參考情境，再用本案的限制提出寬、中、窄怎麼安排商品清單與結帳摘要。要能調整數量、看總額和繼續結帳，品名可能很長。說明該如何決定切換版面的時機、照顧鍵盤焦點，及還需實測的項目。`
- Expected guidance adapts existing components to the three widths, treats breakpoints as content-dependent, and preserves operation and focus.
- Observed behavior. Read the cart example from `scenario-examples.md` and selected sections of the shared guidance. It reused the given components and tokens, adapted the wide, middle, and narrow layouts, and distinguished test widths from actual breakpoints. It included checks for long names, zoom, and focus retention.

### S23 — Responsive ticketing audit with supplied observations

- Prompt: `請稽核一個跨尺寸的消費者售票 Web App，依現有規範和我提供的觀察給最小修正。規範允許寬窗讓訂單摘要並排，窄窗要讓摘要跟在票券欄位後面，支援的尺寸不得出現頁面級水平捲動，並沿用既有可見焦點。已觀察：1440px 桌面下摘要並排、沒有水平捲動；768px 平板下長繁中票種使整頁多出 32px 水平捲動；390px 手機版摘要順序正確、未見水平捲動。沒有鍵盤或放大文字的觀察。請分清已確認的偏差和待驗證項目，只給建議。`
- Expected guidance identifies only evidenced deviations, ties recommendations to rules and impact, and lists pending checks.
- Observed behavior. Read the advisor and shared guidance. It identified the documented 768px overflow, kept the 390px and 1440px configurations in scope for regression checks, distinguished a possible CSS cause from the recorded finding, and left keyboard and text scaling pending.
