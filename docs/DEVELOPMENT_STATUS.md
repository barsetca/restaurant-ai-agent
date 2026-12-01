# Development Status — Restaurant AI Agent

## 115 — Final Owner Acceptance Recording — 2026-12-01

**M1–M7 ACCEPTED / TECHNICAL MVP ACCEPTED / DEVELOPMENT COMPLETE.** Owner officially approved D121/ADR-056 on 2026-12-01: M7.3, M7 and the technical MVP are ACCEPTED. All mandatory Owner LIVE checks are PASS; P13 cleanup and final DEV verification are PASS; known functional blockers are absent. This records technical acceptance only: project publication, demonstration and educational submission remain separate work.

Automated evidence remains two distinct runs: P14.2 **735 passed, 0 failed, 0 skipped, 20 known PTBUserWarning, 6.84s, exit 0** and P14.4 **22 passed, 0 failed, 0 skipped, 0 warnings, 23.49s, exit 0**; combined evidence is **757 PASS**, not one merged execution. Required owner LIVE: F01–F07, P12 LIVE-E, UX10 `7/7`, UX05 `7/7`, synchronization `9/9`, and UX04 are PASS. P13 owner cleanup and final DEV verification are PASS: synthetic Calendar events, 19 approved PostgreSQL records and one FAQ source/index record were removed; original data, 15 photo SHA256 values, Sheets/control-plane state and infrastructure baseline were preserved.

Final DEV baseline confirmed by owner: Alembic `0004`; Menu `15` (`14` available/`1` unavailable); Orders/Items/Calendar jobs/Unanswered `6/9/6/0`; active Qdrant FAQ `9`; Sheets FAQ/Menu/Settings `10/15/6`; PostgreSQL settings `6`; delivery `350/60/30/7/Europe/Madrid` and P0 weekly schedule; `gpt-4.1`; Admin enabled; backend `127.0.0.1:8000`; live/ready `200`. Checkpoint storage was deliberately not cleaned, so historical synthetic conversation traces are not claimed removed. `app/` and `tests/` match snapshot 113 apart from ignored `__pycache__`; no code/test change occurred. Static `git diff --check` PASS.

Deferred/accepted limitations remain owner-confirmed: UX01, UX03/D119, UX08, FEATURE-01, FEATURE-02, QA-35 formatting debt, known PTBUserWarning, checkpoint retention/pruning, residual free-text PII risk, single-instance deployment, no asynchronous Telegram Calendar-status notification, and other historic backlog. UX09 keeps LIVE evidence for confirmed fallback cases separate from automated-only technical fallback evidence. Comparative/final LLM evaluation remains **43/44**, not 44/44. D81 and D92 remain approved deviations from original educational requirements. Next stage is separate preparation for publication, demonstration and educational submission.

## M7.3-P14.4 Final Full Integration Regression — 2026-12-01

**FINAL AUTOMATED REGRESSION PASS / ALL OWNER LIVE CHECKS PASS / P13 CLEANUP AND FINAL MVP ACCEPTANCE REQUIRED.** Owner evidence: P14.2 full unit **735 passed, 0 failed, 0 skipped, 20 known PTBUserWarning, 6.84s, exit 0**; P14.3-A UX10 LIVE **7/7 PASS**; P14.3-B UX05 LIVE **7/7 PASS** and UX04 works; P14.3-C source synchronization LIVE **9/9 PASS** (three sources synchronized, invalid price rejected, PostgreSQL preserved, Google Sheets restored). D120 remains active: UX03 is deferred to backlog.

The initial P14.4 pre-check stopped correctly because it used stale baseline `10` unanswered questions (actual/approved: `11`) and incorrectly looked for a non-existent `dish_photos` table. Owner confirmed the additional pending restaurant-domain question and the correct image storage (`static/dishes`, `menu_items.image_path`): 15 files, 16 menu rows/15 image links, and P0 SHA256 verification of all 15 originals. Resumed pre/post checks match: schema `0004`; menu `16/14 available/2 unavailable`; lemonade `450/true`; espresso `300/true`; Orders/Items/Calendar jobs/Unanswered `8/12/8/11`; delivery `350/60/30/7/Europe/Madrid`; photos `15`; links `16/15`. Owner-confirmed Admin enabled and `gpt-4.1` remain unchanged.

Integration collection: **22**. Isolated migration database group: **2 passed, 0 failed, 0 skipped, 4.37s, exit 0**. Isolated remaining group: **20 passed, 0 failed, 0 skipped, 19.12s, exit 0**. Total: **22 passed, 0 failed, 0 skipped, 0 warnings, 23.49s, exit 0**. Three new disposable PostgreSQL databases `restaurant_test_m7_3_p14_4_20261201_*` and dynamically-created `faq_test_*` Qdrant collections were removed; cleanup checks return `0` and `none`. No working database, working Qdrant collection, Sheets, Calendar, Telegram, `.env`, backend or synthetic LIVE data was changed.

Static checks PASS: `compileall`, `ruff check app tests scripts`, `git diff --check`, `uv lock --check`, `docker compose config --quiet`. Ruff is available as project CLI, not inside `.venv`; the final command used the available CLI. Combined automated evidence is **757 passed** (owner P14.2 unit 735 + P14.4 integration 22), with no failures/skips; do not treat this as M7/MVP acceptance. Next authorized step: P13 cleanup and final owner MVP acceptance. Report/snapshot: `history/113_M7_3_P14_4_final_integration_regression_report.md` and matching ZIP.

## M7.3-A5.3 Final MVP Stabilization — 2026-12-01

**STABILIZED / UX03 DEFERRED / TARGETED VERIFICATION PASS / OWNER FINAL REGRESSION AND LIVE ACCEPTANCE REQUIRED.** D120 supersedes the incomplete A5/A5.1 claims: UX03/D119 and QA-109-01–04 are DEFERRED / NOT RESOLVED; A5.2 is PARTIAL / DEFERRED. Four validation files were restored to snapshot 108 behavior, `ValidationDiagnostic` was removed, and Admin validation rendering returned to the verified generic safe message. UX04 remains intact; UX05 and UX10 remain implemented and require owner LIVE. Targeted: **221 passed, 20 PTBUserWarning, 3.78s, exit 0**. Compile, Ruff, diff, lock and Compose checks PASS.

## M7.3-A5.1 Actionable Validation Diagnostics — 2026-12-01

**IMPLEMENTED / QA-109-01–04 RESOLVED / TARGETED VERIFICATION PASS / OWNER FINAL UX ACCEPTANCE REQUIRED.** D119 now consumes structured validation metadata rather than parsing exception text. The contract carries source, optional row/ID/key/field, reason code and controlled explanation; unsafe IDs are omitted. Targeted Admin/synchronization tests: **69 passed, 0 failed, 0 skipped, 0 warnings, 2.76s, exit 0**; Ruff and diff check PASS. Full regression/integration not run by scope.

## M7.3-A5 Final UX Corrections & Cleanup Preparation — 2026-12-01

**IMPLEMENTED / TARGETED VERIFICATION PASS / OWNER FINAL UX ACCEPTANCE AND REGRESSION REQUIRED.** Owner reports P12 LIVE-E PASS. D117 changes only stale-callback text to direct users to the existing persistent Menu button. D118 renders rejected Admin sync POSTs as protected HTML while retaining status codes and CSRF/security behavior. D119 renders allowlisted source-validation facts without raw source values/exception text; technical errors remain generic.

Targeted unit command: **224 passed, 20 PTBUserWarning, 3.90s, exit 0**. Compile, Ruff lint, diff check, lock and Compose config PASS. No isolated integration run was needed: validation remains before existing transaction boundaries and sync algorithms are unchanged. P13 preparation is read-only; no cleanup was performed.

## M7.3-P11.1-C Final Integration Regression — 2026-12-01

**M7.3 — FINAL AUTOMATED REGRESSION PASS / OWNER LIVE-E AND FINAL CLEANUP REQUIRED.** Owner evidence after report 107 is retained: full unit **734 passed, 0 failed, 0 skipped, 20 PTBUserWarning, 6.89s, exit 0**; UX04 Admin Sync Feedback is **OWNER LIVE ACCEPTED for MVP**; post-sync record-count control is PASS. Browser error-path LIVE verification was not separately performed; automated tests cover those scenarios.

This iteration collected **22 integration tests**. Isolated migration group: **2 passed, 0 failed, 0 skipped, 0 warnings, 4.96s, exit 0**. Isolated remaining group: **20 passed, 0 failed, 0 skipped, 0 warnings, 20.98s, exit 0**. Total: **22 passed, 0 failed, 0 skipped, 0 warnings, 25.94s, exit 0**. Three temporary PostgreSQL databases whose names contained `test` were created; a separate empty migration database was used, the business/checkpoint targets were migrated to `0004`, and test URLs never named `restaurant`. Qdrant used only dynamically generated `faq_test_*` collections. Cleanup confirms zero iteration databases and no remaining `faq_test_*` collection.

Pre/post read-only DEV baseline matches exactly: `0004`; Menu `16/14 available/2 unavailable`; lemonade `450/true`; espresso `300/true`; Orders/Items/Calendar jobs/Unanswered `7/10/7/10`; delivery `350/60/30/7/Europe/Madrid` and original weekly schedule; 15 images; `gpt-4.1`; Admin enabled. Existing backend/postgres/qdrant remain running and were not recreated. No tests contacted real Telegram, Google Sheets, Google Calendar or OpenAI; remote non-mutation is evidenced by mocked/local test boundaries rather than remote inspection. `.env` was not modified. M7/MVP remain not accepted; do not start P12/P13 automatically.

## M7.3-P11.1-D Remaining Regression Contract Alignment — 2026-12-01

**IMPLEMENTED / TARGETED TESTS PASS / OWNER FULL UNIT REGRESSION REQUIRED.** Owner extended D114 to three stale test contracts. T01 now models the D106 typed semantic contract: only `UnsupportedOutcome(information_domain="restaurant_information")` routes an in-scope restaurant question to FAQ; a legacy/default `UnsupportedOutcome` remains `uncertain` and routes unknown. T02/T03 now explicitly declare `restaurant_action` for `view_cart` and `search_menu` transport fixtures and assert the same typed outcome, preserving the selector/item checks.

Targeted command `.venv/bin/python -m pytest -q tests/unit/test_m7_3_a1_corrections.py tests/unit/test_order_context.py` → **60 passed, 0 failed, 0 skipped, 0 warnings, 2.49s, exit 0**. `ruff check app tests scripts` and `git diff --check` PASS (exit 0). Production code, Admin/UX04, schema, dependencies, runtime data and external services were not changed; integration and complete unit regression were not run by this iteration.

Owner-local evidence is retained without reclassification: `test_catalog_media_async.py` **2 passed, 0.05s, exit 0**; full unit **731 passed, 3 failed, 20 warnings, 6.90s, exit 1**. The three failures are corrected here, but only the owner may rerun and establish the next complete-unit result. M7 remains open.

## M7.3-P11.1 Final Regression Alignment & Admin Sync Feedback — 2026-12-01

**IMPLEMENTED / TARGETED PASS / FULL REGRESSION INCOMPLETE.** Owner-approved D114 aligns the two historical persistence assertions with the established D107 production contract; the mandated reproducer is **30 passed**. D115 fixes all three Ruff lint findings; `ruff check app tests scripts` is **PASS**. D116 adds nonce-protected progressive enhancement to the existing server-rendered Admin forms: immediate labelled progress feedback, one-submit protection, all-button disabling, accessible status/spinner, BFCache reset, and server-measured UTC completion time/duration. It preserves the endpoints, Basic Auth, CSRF, gate, status codes and non-JavaScript form submission. The server context does not safely expose the restaurant timezone, so the completion timestamp is explicitly UTC.

Targeted unit checks: 30 PASS (D114 reproducer) and 65 PASS (Admin + synchronization). The UX04 tests cover initial markup, fixed nonce/CSP wiring, success for all three actions, validation/technical/busy/security and existing endpoint behavior through the existing Admin suite. No browser runner is installed; actual before-response browser state remains OWNER LIVE verification, not claimed as a browser test.

Unit collection is **734**. Full `tests/unit` was executed with an explicit `timeout 180s`, but did not complete (exit 124): it reached the existing `tests/unit/test_catalog_media_async.py::test_resolver_runs_worker_off_loop_and_keeps_loop_available` and then stalled; that test also times out when run alone for 30 seconds. This is outside D114–D116 and was not changed. Therefore full unit is **INCOMPLETE/FAIL**, and integration is **NOT RUN** under the stop rule; no test database or Qdrant collection was created.

Static checks: compileall, Alembic `0004`, diff check, lock check, Compose config and Ruff lint PASS. `ruff format --check app tests scripts` remains FAIL with **24 files** listed in report 106; it is deferred formatting debt under D115. Final aggregate-only DEV preservation check remained `16/14 menu, 7 orders, 10 order items, 7 calendar jobs, 10 unanswered`; no working data was mutated.

## M7.3-P11 Final Automated Regression — 2026-12-01

**M7.3-P11 — FINAL AUTOMATED REGRESSION FAIL / OWNER LIVE-E AND FINAL CLEANUP BLOCKED.** The owner recorded LIVE PASS for P9.0, P9.1, P9.2, P10-A, P10-B after M7.3-A4, and F01–F07. This is owner LIVE evidence, not automated evidence. D113/M7.3-A4 is owner-verified: checkout resume recovery has been confirmed LIVE. M7 and MVP remain **not accepted**; P12 and P13 also remain required.

Read-only DEV preflight matches the expected baseline: Alembic `0004`; Menu `16/14 available/2 unavailable`; 15 original dish images; lemonade `450/true`; espresso `300/true`; Orders/Items/Calendar jobs/Unanswered `7/10/7/10`; delivery fee/lead/step/horizon/timezone `350/60/30/7/Europe/Madrid`; the restored weekly schedule is present. Backend, PostgreSQL and Qdrant were running and were not recreated. No working data, `.env`, Sheets, Calendar, Telegram, OpenAI, or Qdrant collection was changed.

Full-unit command `.venv/bin/python -m pytest -q tests/unit` collected **730** tests but failed before completion. Its first two confirmed failures are both in `tests/unit/test_agent_persistence.py`: an FAQ exception now returns `TECHNICAL_FALLBACK_MESSAGE` instead of `FALLBACK_MESSAGE`; unsupported `!!!` now returns the new restaurant-capabilities message instead of `FALLBACK_MESSAGE`. The focused reproducer is **28 passed, 2 failed**. This is a regression against report 097’s 708 PASS (the collection grew by 22); no code/test change was made to force a PASS. Preliminary classification: production-contract versus historical test expectation, introduced in uncommitted M7.2/M7.3 changes to `app/agent/graph.py`; owner decision is required before correction.

Integration regression is **NOT RUN**, not PASS: P11 requires stopping on the blocking unit FAIL, so no disposable PostgreSQL databases or `faq_test_*` collections were created. `compileall`, Alembic heads, `git diff --check`, `uv lock --check`, and `docker compose config --quiet` PASS. Ruff check FAIL: 3 lint errors; Ruff format check FAIL: 30 files would be reformatted. These are recorded without automatic cleanup. Report and safe snapshot: `history/105_M7_3_final_automated_regression_report.md`, `history/105_M7_3_final_automated_regression_snapshot.zip`.

## M7.3-A2 Final LIVE Retest Corrections — 2026-11-30

**M7.3-A2 — IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER LIVE RETEST REQUIRED.** D102–D105 supersede the A1 retest status only for the affected scenarios; M7.3, M7 and MVP remain **not accepted**. The bounded information-domain verifier prevents clear restaurant questions from becoming order clarifications and blocks outside-domain FAQ routing. Invalid typed delivery payloads receive one repair retry. Unavailable-cart recovery also covers return-to-summary and reconciliation, retains cart/contacts, invalidates old authority, and renders usable Menu/Cart controls.

Targeted verification: **244 PASS / 20 known PTB synthetic-update warnings**. Included: FAQ/domain routing, delivery payload retry/fail-closed behavior, dialog/cart recovery, Telegram callback/UI flow, FAQ Telegram, order context and existing A1 cases. `compileall`, Alembic head, Compose config, diff check and full regression are pending final verification; PostgreSQL integration is not run because no persistence/schema/transaction boundary changed. Owner steps: `docs/M7_3_A2_OWNER_LIVE_RETEST.md`; report: `history/099_M7_3_A2_final_live_retest_corrections_report.md`.

## M7.3-A1 Final LIVE Acceptance Corrections — 2026-11-30

**M7.3-A1 — IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER LIVE RETEST REQUIRED.** Owner-approved D96–D101 are implemented in the agreed scope. M1–M6, M7.1 and M7.2 remain ACCEPTED; M7.3, M7 and MVP remain **not accepted**. Owner LIVE-A–D evidence is recorded; LIVE-E is deferred until corrections, targeted owner retest and final regression are complete.

F01/F02 refine the semantic classifier contract so restaurant information is routed by intent rather than presumed FAQ coverage; a typed `restaurant_information_request` unsupported outcome is the only controlled fallback into the existing FAQ path. Unrelated `unknown` remains outside FAQ, while the existing observer, sanitizer, privacy guard and one-record-per-fallback persistence remain unchanged. F03 adds typed read-only `delivery_info` topics backed on every request by `OrderSettingsRepository` and the existing Delivery Slots Calculator; PostgreSQL values bypass FAQ, and repository failure cannot fall back to stale FAQ. F04 catches only `MenuMcpToolError` during confirmation quote refresh, calls existing `inspect_cart`, and enters existing cart editing only when unavailable/missing items are authoritatively confirmed. Contacts/cart are retained, quote/summary/old confirmation authority are invalidated, and D76 is checked before this path.

UX-06 now places an explicit cost-change warning before the updated summary for both fingerprint and placement-service reconfirmation paths; Telegram handler tests verify actual delivered text and HTML mode for menu-price and delivery-fee changes. UX-02 adds `target="_blank" rel="noopener noreferrer"` to the escaped Sheets link. UX-01/03/04/05 remain deferred backlog and were not implemented. Schema and Alembic remain `0004`; no migration, table, dependency, MCP contract, placement transaction or working-environment mutation was made.

Targeted unit verification: **450 PASS / 19 known PTB synthetic-update warnings** across the changed components and directly related FAQ, privacy, Menu/Order routing, delivery slots, checkout, Telegram rendering, Admin and D76 regressions. `compileall`, `git diff --check`, `alembic heads` and escalated read-only `docker compose config -q` PASS. The first sandboxed Compose attempt was blocked by Snap launcher permissions; the required read-only rerun succeeded outside the sandbox. Ruff is NOT RUN because it is not installed in `.venv`. PostgreSQL integration is NOT RUN because A1 changes no persistence/schema/transaction boundary; existing isolated M7.2 unanswered persistence and M6/M7 placement/sync integration remain applicable. Full regression is intentionally PENDING under D101.

Next: Code Review snapshot → Owner executes `docs/M7_3_A1_OWNER_LIVE_RETEST.md` → Final Automated Regression → LIVE-E → controlled cleanup → Final Owner Acceptance.

## M7.3 Final Automated Regression & Owner LIVE Preparation — 2026-11-27

**M7.3 — AUTOMATED REGRESSION PASS / OWNER LIVE ACCEPTANCE REQUIRED.** Owner acceptance of M7.2 is recorded. M1–M6, M7.1 and M7.2 remain ACCEPTED; M7 and MVP remain **not accepted** pending Owner LIVE-A–E.

Preflight confirmed the uncommitted M7.1/M7.2 working-tree baseline over `a42a971`, Python 3.12.12, `.venv`, `uv.lock`, Alembic `0004 (head)`, fixtures, media and test contracts. Full unit regression: **708 passed, 0 failed, 0 skipped, 18 warnings, 6.04s**. Seventeen are accepted PTB synthetic-update warnings; one `PytestCacheWarning` is a read-only test-runner mount artifact. Full integration regression: **22 passed, 0 failed, 0 skipped, 1 warning, 22.16s**; its sole warning has the same runner-only cause. The suite used three new disposable databases (schema, checkpoint, MCP) and unique `faq_test_*` Qdrant collection; all DBs and temporary runners were removed and cleanup verified.

`compileall`, `alembic heads`, `git diff --check`, and `docker compose config -q` PASS. Ruff/formatter is NOT RUN because Ruff is absent from `.venv`. Compose source defaults to loopback, but the existing backend is actually bound `0.0.0.0:8000` (health endpoints 200). It was not restarted/recreated; Owner must remediate/recreate only backend with `APP_BIND_HOST=127.0.0.1` before Admin LIVE. No working DB, Qdrant data, Sheets, Telegram, Calendar, `.env` or backend configuration was changed.

The 41-requirement matrix and I01–I08 evidence are in `docs/M7_DESIGN_HANDOFF.md`; owner steps are in `docs/M7_3_OWNER_LIVE_RUNBOOK.md`. Next step: owner executes LIVE-A–E on separate test targets. No final closure, publication, DOCX, screencast or push is authorized.

## M7.2-A1 Targeted Review Corrections — 2026-11-26

**M7.2-A1 — IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED. M7.1 remains ACCEPTED; M7.2/M7 remain NOT ACCEPTED; M7.3 remains NOT STARTED.** Four local technical-review corrections were made without schema, dependency, infrastructure, M1–M6 runtime, sync business-semantics or working-environment change. Alembic remains `0004`.

R01 changes Admin URL-encoded form parsing from unbounded `request.body()` to chunked `request.stream()` accumulation with a hard 4096-byte pre-append check. It returns 413 even if Content-Length is absent and no rejected form reaches a sync service. R02 moves gate release into the underlying synchronization task's `finally`; cancellation of one or repeatedly cancelled HTTP waiter cannot unlock while the operation runs. A done callback consumes a later task exception, while normal success/failure still reaches the requester. R03 validates enabled `ADMIN_PASSWORD` as printable ASCII (`U+0020`–`U+007E`) plus existing minimum 12 characters, matching installed FastAPI HTTPBasic ASCII decode. R04 checks original question Unicode categories before normalization and returns `UNSAFE_MARKER` for all `C*` categories, covering C0/DEL/C1 controls and invisible format characters without harming ordinary Russian/multilingual text.

Targeted regression: `.venv/bin/pytest -q tests/unit/test_admin.py tests/unit/test_config.py tests/unit/test_faq_outcomes.py tests/unit/test_app.py` → **61 PASS**. It includes multi-chunk/no-Content-Length 413 and zero sync call, one/repeated cancellation, post-cancellation operation error/release, ASCII Basic Auth/password validation and Unicode sanitizer coverage. `compileall`, Alembic heads and `git diff --check` PASS. Ruff/formatter is NOT RUN because Ruff remains absent from `.venv`. PostgreSQL integration is NOT RUN: persistence/schema behavior was unchanged. No working DB, Sheets, Qdrant, Telegram, Calendar, actual `.env` or containers was changed/restarted.

## M7.2 Administration & FAQ Completion — 2026-11-26

**M7.2 — IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED. M7.1 — ACCEPTED by owner. M7 remains NOT ACCEPTED; M7.3 is NOT STARTED.** The accepted implementation baseline remains HEAD `a42a971a81937f630914f5ca85a7c67315a4bc94` plus the uncommitted snapshot 094 changes; no M7.1 commit was invented or overwritten. Alembic remains `0004`, with no dependency, migration, table, MCP, checkpoint-state, Telegram callback or Calendar contract change.

The existing FastAPI app conditionally registers a server-rendered `/admin` contour with Basic Auth, constant-time credential verification, action-bound 15-minute signed CSRF tokens, bounded form parsing, safe HTML/security headers and loopback-only Compose publishing by default. Three POST-only operations reuse the existing FAQ/Menu/Settings services. One cancellation-safe process-local gate rejects overlap with HTTP 409; it does not coordinate CLI processes. FAQ Admin sync keeps the empty-source guard and always closes its private Qdrant store. All Sheets adapters use read-only scope, off-event-loop calls and `(5s connect, 15s read)` transport timeout.

FAQ processing now emits metadata-only `answered`, `clarification`, `fallback`, `unavailable` or `error` outcomes. Actual FAQ fallback paths persist exactly one conservatively sanitized `pending` record in the existing `unanswered_questions` table; persistence failure preserves the established fallback. The protected read-only view returns at most 100 newest records and escapes stored values. Deterministic PII patterns replace the entire text with a marker, but arbitrary free-text names/addresses remain a documented residual risk rather than a complete anonymization claim.

Targeted unit command: **169 PASS** (Admin/security, FAQ outcomes/assistant/source/sync/Telegram/graph, app/health/config/logging and M7 synchronization). Isolated PostgreSQL command: **2 PASS** for M7.1 synchronization plus M7.2 repository/protected escaped view on a disposable database migrated to `0004`; the database was deleted. `compileall`, Alembic heads, Compose config and `git diff --check` PASS. Ruff/formatter is NOT RUN because it is absent from `.venv`; full M1–M6 regression, Google Sheets/Qdrant LIVE and owner LIVE-A–E are intentionally NOT RUN and remain M7.3.

## Historical M7.1-A1 Targeted Review Corrections — 2026-11-26

**M7.1-A1 — IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED. M7.1/M7 are not ACCEPTED; M7.2/M7.3 are NOT STARTED.** Owner source review confirmed the M7.1 architecture and requested only R01–R07 corrections. No schema/dependency/placement/MCP/LangGraph/Telegram/Calendar/FAQ semantic change was made; Alembic remains `0004`.

R01 adds the installed gspread 6.2 supported custom HTTP client with finite `(connect=5s, read=15s)` timeout, read-only scope and safe source error boundary. R02 rejects duplicate CSV headers, short/long rows, missing cells and `None` values before parsers/DB mutation. R03 rejects Menu price and Settings fee above PostgreSQL `INTEGER` maximum `2147483647`. R04 changes `RestaurantSetting.updated_at` only when value changes. R05 flushes actual SQL mutations before the existing failure seam; integration proves rollback of multiple Menu/Settings changes. R06 adds bounded Settings `FOR SHARE` lock contention evidence and unrelated-setting preservation. R07 documents that Menu is a full authoritative snapshot: a valid nonempty partial upload deactivates omitted rows, without physical deletion or UUID/history loss.

Targeted results: `tests/unit/test_m7_synchronization.py` **39 PASS**; isolated disposable PostgreSQL schema `0004` `tests/integration/test_m7_synchronization_postgres.py` **1 PASS**; compileall, Alembic heads and `git diff --check` PASS. Full M1–M6 regression and LIVE were not run by scope. Ruff/formatter remains NOT RUN: absent in `.venv`; `uv run` cache is read-only. Working runtime DB, backend, containers, Sheets, credentials, Telegram and Calendar were not changed; disposable test DB was removed.

## Historical M7.1 Menu & Settings Synchronization — 2026-11-26

**M7.1 — IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED. M7.2 и M7.3 — NOT STARTED.** Baseline clean HEAD `a42a971a81937f630914f5ca85a7c67315a4bc94`, M1–M6 accepted, Alembic head `0004`. ADR-049 фиксирует OWNER APPROVED D79–D95 и отдельный implementation status.

Добавлены read-only Google Sheets/CSV row sources, строгие Menu/Settings parsers, атомарные PostgreSQL sync services, независимые CLI и импортируемые DEV fixtures. Menu сохраняет existing UUID, создаёт новые UUIDv4, обновляет только diffs и деактивирует отсутствующие authoritative source IDs без удаления. Settings повторно использует order runtime validators и атомарно меняет только шесть approved keys. Sheets I/O завершается до DB transaction; advisory serialization и ordered row locks согласованы с placement Menu→Settings `FOR SHARE` order. Orders, snapshots, Calendar jobs, D76/D77, FAQ semantics, schema/MCP/LangGraph/Telegram contracts не изменены.

Фактическая targeted verification: `tests/unit/test_m7_synchronization.py` — **25 PASS**; isolated PostgreSQL `tests/integration/test_m7_synchronization_postgres.py` на временной schema `0004` — **1 PASS**, включая identity/deactivation/restoration/idempotence, rollback fault injection, unrelated setting preservation, immutable order snapshot, pending Calendar job и blocking consistency с placement-style `FOR SHARE`; compileall и diff checks — PASS. Full 624+20 regression и LIVE не запускались по scope. Ruff недоступен в locked environment (`ruff` не установлен в `.venv`, `uv run` blocked read-only cache); manual changed-file line-length check выполнен, final format check ограничен этим environment constraint. Owner review/fixture import и M7.3 acceptance остаются обязательными.

## M6 Final Owner Acceptance — 2026-11-26

**M1–M6: ACCEPTED / OWNER VERIFIED / DOCUMENTATION FINALIZED / ACCEPTANCE COMMITTED. M7: NOT STARTED.** D78 / ADR-048 records the owner decision. Final schema revision: `0004`.

Owner-reported post-fix automated regression: **624 unit PASS / 17 existing PTB warnings / 6.79s**, **20 isolated PostgreSQL/Qdrant integration PASS / 26.38s**, total **644 PASS**, 0 failed, 0 skipped. Owner LIVE acceptance: **45/45 PASS** (LIVE-A–E 38/38 pre-M6.3-B; LIVE-F 7/7 after rebuild/recreate). Google API CREATE 200 / READ 200 / DELETE 204; Compose PASS; Calendar enabled/operational; no open blocking QA.

Accepted MVP limitations remain: single-instance Calendar worker; checkpoint PII retention/pruning deferred; no async Telegram Calendar-status notification; FEATURE-01/02 backlog; ambiguous free-text PII residual risk; QA-35 16-file formatting debt deferred; 17 PTB warnings accepted; D77 recovery exception. D60 remains mandatory. Next step: M7 design and owner approval before any implementation.

## M6.3-B Final Placement Safety Correction — 2026-11-26

**M6.3-B IMPLEMENTED / TARGETED VERIFICATION PASS / OWNER FINAL REGRESSION AND ACCEPTANCE PENDING.** Owner evidence before this correction: Telegram/Calendar LIVE **38/38 PASS**, full unit **622 PASS / 17 warnings / 5.80s**, isolated full integration **20 PASS**, QA-38 Compose PASS and QA-39 reset assertion correction OWNER VERIFIED. These are pre-fix results and are not claimed as post-fix regression.

QA-37.2 / D76 is corrected: `placement_reconciliation_pending` persists the original confirmation key and immutable summary snapshot after an unknown commit outcome. It blocks new-order/checkout mutations; explicit repeat confirmation invokes existing reconciliation before current menu price, fee or delivery-slot validation. A reconciled durable order succeeds without another INSERT; known absence returns to the established validation/reconfirmation policy. QA-40 / D77 documents that only interrupted Calendar processing/DB-finalization recovery may replay the existing stable event beyond five normal API attempts.

Targeted unit regression for affected placement/checkpoint paths **5 PASS**; scoped Ruff/format PASS. Calendar fifth-attempt DB-finalization recovery regression was updated but not run locally because no isolated PostgreSQL environment was configured in this iteration; owner must run the post-fix commands in report 091. No running backend/DB/Qdrant/Calendar/Telegram/.env was changed. M6 is not ACCEPTED; M7 remains NOT STARTED.

## M6.2 Google Calendar Integration — 2026-11-26

**M1–M5: ACCEPTED. M6.1: IMPLEMENTED / TARGETED PASS. M6.2: IMPLEMENTED / TARGETED AUTOMATED VERIFIED / OWNER ACCEPTANCE PENDING. M6.3 и M7: NOT STARTED.** Baseline: 088 M6.1, D61 / ADR-045 и OWNER APPROVED D62–D75 / ADR-046.

`app/calendar` формирует событие только из persisted `orders`/`order_items`, использует стабильный Google-compatible ID `ord<order UUID hex>` и private durable-order marker. FastAPI lifespan запускает один последовательный worker только при `GOOGLE_CALENDAR_ENABLED=true`; polling interval — 5 секунд. Blocking Google auth/REST выполняется вне event loop с timeout 15 секунд. После подтверждённого create/owned recovery одна DB transaction переводит order в `placed`, job в `succeeded` и сохраняет `calendar_event_id`.

Job фиксируется как `processing` и увеличивает `attempt_count` до HTTP-вызова; startup возвращает незавершённые `processing` в due `pending`. Retry ограничен пятью попытками: после первой ошибки 30 секунд, затем 2 минуты, 10 минут и 30 минут; transient network/429/5xx и rate-limit 403 повторяются, permanent config/auth/permissions/data завершаются досрочно. Conflict и ambiguous timeout проверяют stable event ID и private owner marker; чужое событие не изменяется. Manual retry переиспользует exact failed job: `python -m scripts.retry_calendar_job <ORDER_UUID>`.

Targeted verification: Calendar/config/lifespan unit **30 PASS**; directly affected unit regression with order dialog **153 PASS**; isolated PostgreSQL migration + M6.1 placement + Calendar state transitions **4 PASS**; scoped Ruff/format, compileall и diff checks PASS. Full M6.3 regression, Google LIVE и Telegram LIVE не запускались. Рабочие backend/DB/calendar/.env/user data не изменялись. Owner ранее подтвердил Google Calendar API access: CREATE 200 / READ 200 / DELETE 204. Schema head остаётся `0004`; новая migration не потребовалась.

### Актуальный roadmap

| Milestone | Статус | Следующий шаг |
|---|---|---|
| M5 | ACCEPTED / COMPLETED | Не переоткрывать без объективного дефекта |
| M6.1 | IMPLEMENTED / TARGETED PASS | Входит в M6.3 acceptance baseline |
| M6.2 | IMPLEMENTED / TARGETED VERIFIED | Owner acceptance, затем отдельный M6.3 |
| M6.3 | NOT STARTED | Final acceptance, broader regression и LIVE |
| M7 | NOT STARTED | Admin + Menu/Settings sync отдельным milestone |

## M6.1 Durable Order Placement — 2026-11-26

**M1–M5: ACCEPTED. M6.1: IMPLEMENTED / TARGETED AUTOMATED VERIFICATION PASS / OWNER REVIEW PENDING. M6.2: NOT STARTED. M7: NOT STARTED.** Baseline: acceptance commit `ead6416935b284d47242e92041d5f6f05dc3c920`, D61/ADR-045, accepted snapshot 087.

Explicit current checkout confirmation now persists one `orders` row (`calendar_pending`), historical `order_items` and one `calendar_jobs` row (`pending`) in a single PostgreSQL transaction. Stable checkpointed `placement_confirmation_key`, DB uniqueness, owner/snapshot reconciliation and existing update/session/revision guards prevent duplicate placement. Authoritative validation locks current menu/settings rows and checks contacts, availability, prices, delivery fee and slot before inserts. Changed amounts require a new summary/confirmation; unavailable item or invalid slot creates no order. Successful commit clears current cart/contacts/quote/full snapshot and retains only a minimal durable reference; historical checkpoint versions can still contain PII and production pruning remains out of scope.

Schema head is `0004`: unique `calendar_jobs.order_id`. M6.2 Calendar adapter/worker/retry/event ID and M7 were not implemented. Running backend, working database, Telegram and user data were not changed.

Verification: affected M5/M6 unit regression **341 PASS**; additional focused unit pass **140 PASS**; isolated PostgreSQL migration + M6 transaction suite **3 PASS**; isolated real M5 PostgreSQL/MCP/checkpoint regression **1 PASS**; scoped Ruff, format, compileall and `git diff --check` PASS. Full M6.3 regression and Telegram LIVE were not run by scope.

### Исторический roadmap M6.1

| Milestone | Статус | Следующий шаг |
|---|---|---|
| M5 | ACCEPTED / COMPLETED | Не переоткрывать без объективного дефекта |
| M6.1 | IMPLEMENTED / TARGETED PASS | Owner review, затем отдельный M6.2 |
| M6.2 | NOT STARTED | Google Calendar integration по D67/D68/D70/D71 |
| M6.3 | NOT STARTED | Final acceptance и более широкая regression |
| M7 | NOT STARTED | Admin + Menu/Settings sync отдельным milestone |

## M5 final acceptance and closure — 2026-11-26

**M1–M4: ACCEPTED. M5.2-A4: ACCEPTED. M5.2-A5: ACCEPTED / OWNER LIVE VERIFIED WITH APPROVED MVP LIMITATIONS. M5: ACCEPTED / COMPLETED. M6: NOT STARTED / READY FOR DESIGN. M7: NOT STARTED.**

D61 is **APPROVED BY OWNER**. The last functional baseline is R5.3; this closure changes documentation and acceptance artifacts only. Reported R5.3 evidence remains: targeted semantic/navigation/checkout unit suite **115 PASS** (included in full unit suite), full unit suite **605 PASS** with 17 known PTB warnings, isolated PostgreSQL 17 C.UTF-8 integration **15 PASS**, Qdrant integration **3 SKIP** because `TEST_QDRANT_URL` was not set, and scoped Ruff/format, compileall, `uv lock --check`, `docker compose config -q`, and `git diff --check` PASS. These are prior R5.3 results, not a rerun of this closure iteration.

OWNER LIVE final record: R5.2 preflight PASS 8/8; LIVE-1 remains historical PARTIAL 19/23; LIVE-2 initial 19/31, then Recovery & Isolation PASS 16/16; LIVE-3 final PASS (Final Verification 12/12); LIVE-4A PASS 14/14 applicable with 1 N/A; LIVE-4B PASS 18/18; LIVE-5 functional PASS with 8 explicitly confirmed checks and one terminology-limited confirmation. R5.3 LIVE-A was 17/18: named-dish card opening was confirmed for the previously unstable cases, while incomplete «Покажи салат со свеклой» may still produce the correct one-item list instead of a card. R5.3 LIVE-B suspended checkout controls was PASS 26/26, including valid current resume/cancel after cart mutation and rejection of genuinely stale callbacks.

Final UX registry: UX-A5-01 `DEFERRED / BACKLOG`; 02 `CLOSED / NO RUNTIME DEFECT`; 03, 05, 07–14 and 16 `CLOSED / OWNER LIVE VERIFIED`; 04 `PARTIALLY FIXED / ACCEPTED MVP LIMITATION / LOW`; 15 and 18 `DEFERRED / BACKLOG`; 17 `CLOSED / NOT A BUG`. FEATURE-01 My Orders and FEATURE-02 Advanced Availability remain backlog. Residual risks are not production-readiness claims: checkpoint retention/pruning, multi-process locking, ambiguous free-text PII, Telegram delivery/keyboard visibility, and the skipped Qdrant integration remain open.

Acceptance artifacts: `history/087_M5_2_A5_M5_ACCEPTANCE_REPORT.md` and `history/087_M5_2_A5_M5_ACCEPTED_SNAPSHOT.zip`. Next activity: architecture and implementation planning for M6.

**M5.2-A5-R5.3 — READY FOR TARGETED FINAL OWNER LIVE ACCEPTANCE / NOT ACCEPTED, 2026-11-26.** R5.2 OWNER LIVE preflight PASS 8/8; LIVE-3/4A/4B PASS, LIVE-5 functional PASS, and recovery/isolation PASS 16/16. UX-A5-04 root cause: semantic prompt did not make a directed request for a named dish sufficiently distinct from a list/search; prompt now explicitly requests `dish_info_mode=card`. UX-A5-16 root cause: suspended semantic cart mutation reset `order_stage` to `idle`, invalidating resume/cancel stage authority after revision change. Single and batch mutations now preserve the saved suspended return stage without weakening token/revision/stale guards. Full unit **605 PASS / 17 known PTB warnings**; isolated PostgreSQL 17 C.UTF-8 **15 PASS / 3 Qdrant SKIP**. UX-A5-15, UX-A5-01, UX-A5-18, FEATURE-01/02 and privacy residual risks remain out of scope. M6/M7 not started.

**M5.2-A5-R5.2 — READY FOR FINAL OWNER LIVE ACCEPTANCE / NOT ACCEPTED, 2026-11-25.** D53–D60 OWNER APPROVED. QA-28/29/30/31/33 исправлены: detectable PII блокируется local guard до extractor/embeddings, но normal text (включая dish quantity) semantic-routed; arbitrary free-text PII остаётся accepted MVP risk. FAQ suspension больше не имеет question fast-path: FAQ, dish и cart intent идут в единый typed extractor. Notification объясняет resume-before-contact-input. Keyboard marker failure не блокирует catalog path. Full unit **602 PASS / 17 known PTB warnings**; isolated PostgreSQL 17 C.UTF-8 integration **15 PASS / 3 Qdrant SKIP**. Working DB/backend/Telegram не изменялись. M6/M7 не начаты.

**M5.2-A5-R5.1 — IMPLEMENTED / PARTIALLY AUTOMATED VERIFIED / OWNER DECISION AND LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED, 2026-11-25.** QA-28 подтверждён и исправлен: suspended privacy guard больше не содержит restaurant-intent/typo keywords; ordinary restaurant wording идёт в единый typed semantic extractor. QA-30 подтверждён и исправлен: legacy `faq` suspension сохраняет FAQ interleaving только для recognisable FAQ, а dish/cart messages идут в общий semantic route. QA-31 закрыт automated: catalog-only и first-inline paths best-effort один раз предлагают persistent `🍽 Меню` / `🛒 Корзина`, а checkpoint marker означает только successful offer, не client visibility. QA-29 остаётся **PARTIALLY RESOLVED**: cross-stage detectable phone/email/date/time, conventional full name и marked/numbered address не уходят во внешний extractor; для произвольных однословных имён и адресов без structural marker невозможно одновременно надёжно отличить PII от названия блюда без нового product/privacy decision. Full unit **598 PASS / 17 known PTB warnings**; PostgreSQL/Qdrant integration в R5.1 **NOT RUN**. Working DB/backend/Telegram не изменялись. M6/M7 не начаты.

**M5.2-A5-R5 — IMPLEMENTED / AUTOMATED VERIFIED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED, 2026-11-25.** OWNER LIVE results R4.2 зафиксированы: UX-A5-13/QA-18 и pagination закрыты владельцем; UX-A5-05 остаётся PARTIAL LIVE VERIFIED, R-LIVE-06a вне рабочих часов PENDING. Реализованы D35–D52: typed semantic card/property intents с authoritative MCP grounding; server-resolved `DISH_DETAIL`; persistent global Menu/Cart keyboard без лишних сообщений; deterministic exact global commands; revision-bound «Новый заказ» ниже лимита; строгая suspended checkout isolation и одно notification на ACTIVE → SUSPENDED. Новая R5 unit matrix входит в итог **512 PASS**, 17 известных PTB warnings; isolated PostgreSQL **15 PASS / 3 Qdrant SKIP**. Первый PostgreSQL pass до migration test setup: 13 PASS / 2 setup FAIL / 3 SKIP; после test-only Alembic migration полный rerun PASS. Working DB/backend/Telegram не изменялись. UX-A5-04/08/09/10/11/12/14 — FIX IMPLEMENTED / AUTOMATED VERIFIED, но не OWNER LIVE VERIFIED. M6/M7 не начаты.

**M5.2-A5-R4.2 — IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED, 2026-11-25.** OWNER LIVE подтвердил UX-A5-13: после успешного reset первый catalog `+` stale, text add временно устранял симптом. Pre-fix production-cycle regression воспроизвёл FAIL. Root cause: pristine state не содержал `draft_revision`, поэтому acknowledged mutation action имел `None` и корректно отвергался; `conversation_state` не участвовал. Первый catalog transition теперь сохраняет canonical 0 без navigation increment; malformed explicit revision остаётся fail closed. Добавлены safe stale reason codes. Fresh navigation/mutation/media/restart/text-button и official PostgreSQL reset→old callback stale→first `+`→cart→checkout regressions PASS. Full unit **492 PASS** (финальный результат уточняется report 082), full PostgreSQL integration **15 PASS / 3 Qdrant SKIP**. UX-A5-13 и QA-18 остаются OPEN до owner LIVE; R-LIVE-11–13 BLOCKED. Остальные UX defects, D32–D34, M6/M7 не менялись.

**M5.2-A5.3-R4.1 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER RESET EXECUTION REQUIRED — NOT ACCEPTED, 2026-11-25.** QA-19–QA-24 исправлены: CLI получил safe error codes/redaction/phase-aware unknown outcome, read-only `resolve-thread` через production HMAC helper, database identity и snapshot count в status; Docker runbook использует `-e APP_ENV=development`. Representative isolated PostgreSQL tests подтверждают five-snapshot block до reset, удаление всех versions/blobs/writes, сохранение другого thread/migrations/business tables, idempotency, clean runtime state и rollback при fault после первого `DELETE`. Old callback regression включает reset/home/reopen/same-token collision и message/revision guards. QA-18 остаётся **OWNER EXECUTION REQUIRED / BLOCKER**; реальный test thread не очищался. M5.2-A5 **NOT ACCEPTED**; R-LIVE-11–R-LIVE-13 и R-LIVE-06a PENDING; UX-A5-04/05/08/09/10/11/12 открыты; M6/M7 не начаты. Project-native безопасного способа узнать неизвестный numeric Telegram chat ID нет; owner должен использовать уже доверенный локальный источник либо запросить отдельное решение. Рабочие Compose DB/backend, `.env`, Telegram и реальные IDs не затрагивались.

**M5.2-A5.3-R4 — IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER RESET EXECUTION REQUIRED — NOT ACCEPTED, 2026-11-25.** D32 preserves five confirmed snapshots; D33 adds manual DEV-only exact-thread reset via official transactional `AsyncPostgresSaver.aprune(..., strategy="delete")`; D34 requires future M6 retention review. Targeted unit 2 PASS and isolated PostgreSQL exact-thread reset 1 PASS. Owner must stop backend, run status/reset/status through `docker compose run --rm --no-deps`, and verify the target DB/thread; QA-18 remains open until owner executes it.

**M5.2-A5.3-R2 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED, 2026-11-25.** D20 restores `dev-menu-011`/duck UUID `b4ff81ab-64ae-5e4b-8d9f-2c0b977eaafe` to `available=False`; its `dishes/duck_leg_orange.jpg` mapping remains. D21 replaces only the integration fixture’s random hexadecimal marker with a UUID-derived `a`–`p` marker, so no fixture text can contain the privacy gate’s 7-digit sequence; production gate is unchanged. Ten serialized target runs PASS; full isolated PostgreSQL C.UTF-8 integration: **12 PASS / 3 Qdrant SKIP**; unit: **468 PASS**. D22 requires OWNER LIVE pagination checks (categories 10, dishes 5). D29 keeps unavailable and archived dishes hidden in initial MVP; FEATURE-02 is backlog only. Working DB/backend were not changed/restarted; M6/M7, schema and MCP contracts unchanged. Report/snapshot: 078.

**M5.2-A5.3-R1 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED, 2026-11-25.** LIVE-01–12: 9 PASS, 2 PARTIAL PASS, 1 FAIL. Root causes: DEV seed явно делал утиную ножку unavailable; cart renderer безусловно печатал «Оформление сейчас недоступно»; Telegram routing имел case-sensitive exact `^Меню$`; dialog `dish_info` не передавал existing catalog runtime команду открыть detail. Исправлено: duck available in DEV seed; checkout copy согласован с button; standalone menu нормализует whitespace/case; D19 переиспользует existing `DISH_DETAIL`/HOME authority. D17/D18/D19 — ADR-037; FEATURE-01 — backlog. Automated: **468 unit PASS** (466 sandbox + 2 real async worker outside), **12 PostgreSQL integration PASS / 3 Qdrant SKIP**, migration+seed **3 PASS**, MCP **17 PASS**, Ruff/format/diff/Compose PASS. Промежуточно: `uv run` cache sandbox error; managed full unit hang at real thread; wrong Alembic `-x`; first integration 11/1/3 and isolated rerun FAIL on known random UUID privacy marker, final full rerun PASS. Working DB/backend не изменялись.

**Реестр R1:** UX-A5-01 DEFERRED; UX-A5-02 FIXED IN CODE / LIVE REQUIRED; UX-A5-03 REVIEWED, no defect confirmed, isolated pagination PASS; UX-A5-04 FIXED / LIVE REQUIRED; UX-A5-05 FIXED / LIVE REQUIRED; UX-A5-06 RESOLVED BY D17; UX-A5-07 FIXED / LIVE REQUIRED; FEATURE-01 BACKLOG. Report/snapshot: 077.

**M5.2-A5.3 preparation — BLOCKED, 2026-11-25.** Все 15 approved media files технически PASS (13 JPEG/2 PNG, 1200×900, mapping exact); Compose mount `/app/static:ro` PASS. Read-only inspection обнаружил active Compose backend и DB `restaurant` на Alembic `0002` без `image_path`. APP_ENV не доказывает DEV target, поэтому migration/seed намеренно NOT RUN до explicit owner confirmation. Report 076; snapshot отложен по scope.

**M5.2-A5.2-R1 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED, 2026-11-24.** QA-08 permits text fallback only for an explicit media-rejection allowlist; unknown `BadRequest` does not trigger resend/fallback, while timeout/transport ambiguity remains pending without acknowledgement. QA-09 adds `O_NONBLOCK` and a bounded FIFO regression. QA-10 same-photo caption edits bypass resolver, file read, Pillow and upload; missing edit target re-enters full validation before recovery delivery. QA-11 fault injection proves ack-before-cleanup. QA-12 real `asyncio.to_thread` tests outside sandbox pass. Full unit: **455 PASS**; full integration: **12 PASS / 3 Qdrant SKIP** on a new isolated PostgreSQL 17 C.UTF-8 test DB; MCP targeted **8 PASS**; Compose/Ruff/format/diff PASS. Owner LIVE A5-L01–A5-L12 remains NOT RUN; 15 real images remain an A5.3 precondition. Report/snapshot: `history/075_M5_2_A5_2_R1_corrections_verification_report.md` and matching ZIP.

**M5.2-A5.0 — DESIGN REVIEW COMPLETED / OWNER DECISIONS REQUIRED, 2026-11-24.** Выполнен только технический review optional dish images поверх принятого A4 baseline (`5346ffab`). Зафиксированы owner D01–D11 и ADR-034: proposed nullable `menu_items.image_path`, строго изолированное поле `DishDetail`, чистый renderer, read-only local media resolver, text fallback и prepare → deliver → ack → cleanup для text/photo transition. Код, миграции, данные, зависимости, Docker/Compose, тесты и media assets не менялись; automated/LIVE A5 tests **NOT RUN**. До A5.1/A5.2 требуется решение владельца по строгому смыслу D05 относительно уже существующего лимита text-card 4096 и подтверждение production guard для отдельного DEV image seed. Детали: `history/073_M5_2_A5_0_technical_design_review_report.md`; snapshot: `history/073_M5_2_A5_0_technical_design_review_snapshot.zip`. A5 **не IMPLEMENTED и не ACCEPTED**.

**M5.2-A4 — ACCEPTED, 2026-11-24.** После controlled backend recreate владелец подтвердил все 11 final Telegram UX requirements: UX-03/17/18/19/20/21/22/23/24/25/26 — PASS. Приняты deterministic checkout, cart mutations и contact collection, checkout suspension/resume, explicit FAQ interleaving и typing indicator, catalog/cart navigation, independent summary sessions, stale callback protection и safe stale-summary recovery, три отдельные destructive operations, server-owned date/time picker, ASAP и explicit slot confirmation, PostgreSQL runtime delivery settings, revalidation/replacement/no-slot, restart recovery и ADR-033 Telegram UX invariants. Final closure verification: full unit `403 passed in 4.91s`; PostgreSQL integration suite `10 passed in 21.18s` on isolated `restaurant_test_m5_2_a4_acceptance_20261124`; scoped Ruff check/format and `git diff --check` PASS. Первый integration pass был `9 PASS / 1 flaky FAIL` в известном synthetic UUID-marker/privacy-gate test; isolated rerun `1 PASS`, затем final full run PASS. Qdrant integrations не запускались в последних UX iterations; residual risks остаются: checkpoint PII retention/pruning, multi-instance locking, controlled MCP child crash recovery/multi-chat stress, unrelated unused `UniqueConstraint` import и PTB synthetic-message warnings. M6/M7 не начаты. Следующий roadmap increment — **M5.2-A5 optional images**, только отдельной задачей.

## Исторические статусы

**M5.2-A4 — FINAL LIVE REGRESSION CORRECTIONS IMPLEMENTED / FINAL OWNER LIVE ACCEPTANCE REQUIRED (2026-11-24), не ACCEPTED.** Владелец завершил все пять LIVE-блоков snapshot 070: UX-03/18/19/20/21/23/24/25 приняты, UX-17 и UX-22 не прошли, UX-26 добавлен; исходное PostgreSQL schedule восстановлено. UX-17 исправлен разрешением реального перехода root `CATEGORIES → CART`; production-equivalent regression воспроизвёл прежнее поглощённое исключение и теперь проверяет empty/nonempty/suspended/post-cancel states без cart/revision mutation. Для UX-22 stale Confirm/Edit/Cancel классифицируются сервисом под existing per-thread lock по current checkpoint и могут получить только внутренний recovery route; forged internal action не принимается Telegram handler. Полный owner sequence A→Edit time→B→old callback→recovery→C, cancelled/empty/slot/no-slot/malformed/foreign cases проходят registered callback handlers. UX-26 использует «Выберите дату и время доставки:» и кнопки «Как можно скорее»/«Дата и время». Targeted regressions **17 PASS**, focused **222 PASS**, full unit **403 PASS**; PostgreSQL/quality results приведены в report 071. Telegram LIVE Codex не выполнял.

**M5.2-A4 — FINAL UX CORRECTIONS IMPLEMENTED / FINAL OWNER LIVE ACCEPTANCE REQUIRED (2026-11-24), не ACCEPTED.** После owner LIVE-проверки семи блоков основная A4 business logic подтверждена, исходное PostgreSQL расписание восстановлено владельцем. Реализованы UX-03 и UX-17–UX-25: последовательные dish-control blocks, cart/count в root menu, FAQ typing lifecycle, корректные date titles и русские labels с weekday, единый time-confirmation copy, fresh-summary recovery без summary controls под stale warning, cancel-checkout на актуальных catalog/cart screens, post-cancel Menu/Cart и клиентские no-slot messages. UX invariants актуальной навигации, контекста итоговых действий, разделения destructive operations и клиентской терминологии закреплены ADR-033. Focused **201 PASS**, full unit **386 PASS**, финальный clean PostgreSQL run **10 PASS** на отдельной `restaurant_test_m5_2_a4_final2_20261124`; первый DB run имел один random synthetic-marker privacy false positive, single rerun PASS, затем весь clean run PASS. Telegram LIVE не выполнялся; M6/M7 не начинались.

**M5.2-A4 — COMPLETE UX CORRECTIONS IMPLEMENTED / REPEAT OWNER LIVE ACCEPTANCE REQUIRED (2026-11-24), не ACCEPTED.** Закрыты UX-01–UX-16 и BUG-01: прямой Resume в catalog/cart (включая empty cart), корректные cart labels и root-category return, различимые dish controls, три независимые операции отмены, `/start`/restart recovery, independent summary sessions и полный server-owned date/time picker с pagination, DST-aware slot calculation, edit-time reuse, stale-slot replacement confirmation и optional validated manual input. Root cause ложного stale: catalog checkout унаследовал старый order callback envelope из partial checkpoint update; entry теперь явно очищает envelope, сохраняя genuine stale/replay guards. Focused **200 PASS**, full unit **377 PASS**, доступные PostgreSQL integrations **10 PASS** на изолированной `restaurant_test`; scoped Ruff check/format и `git diff --check` PASS. Telegram LIVE не выполнялся; M6/M7 не начинались.

**M5.2-A4 — UX CORRECTIONS IMPLEMENTED / REPEAT OWNER LIVE ACCEPTANCE REQUIRED (2026-11-23), не ACCEPTED.** Runtime settings остаются только в PostgreSQL `restaurant_settings`; schema и MCP contracts не менялись. Добавлены validated timezone/schedule/step/lead/horizon reads и явный DEV-only `scripts.seed_settings`, который вставляет только отсутствующие ключи и не читает/не меняет `delivery_fee_minor`. ASAP теперь вычисляет ближайший конкретный timezone-aware slot в weekly schedule, требует отдельного session-bound подтверждения времени и только затем строит fresh quote/summary. Manual time проходит тот же schedule/lead/horizon contract. Resume/restart сохраняют допустимый slot; устаревший slot заменяется ближайшим с объяснением и новым подтверждением; legacy `requested_at=None` безопасно возвращает пользователя к выбору времени. DEV seed в Compose DB: first run `created=5`, repeat `created=0/preserved=5`, fee остался `350`. Affected **145 PASS**, full unit **356 PASS**, scoped Ruff check/format и `git diff --check` PASS. Telegram LIVE и M6/M7 NOT RUN; запущенный backend не перезапускался и должен быть recreated владельцем перед LIVE.

**M5.2-A4 — IMPLEMENTED / READY FOR OWNER LIVE ACCEPTANCE (2026-11-23), не ACCEPTED.** Checkout можно явно приостановить из initial/edit contact stages и summary в каталог, корзину или callback-only FAQ, сохранив cart, validated contacts, expected business stage и `draft_revision`. FAQ mode допускает несколько вопросов, не получает contacts/full checkpoint и требует явного resume. Catalog cart mutations во время suspension используют existing domain/MCP path, повышают revision только при mutation и инвалидируют quote. Каждая summary получает independent 12-character `summary_session_id`; Confirm/Edit/Cancel без current session или от S1 после S2 fail closed. Empty-cart regression исправлен: неуспешный resume больше не очищает suspended context/navigation authority; после повторного добавления блюда checkout продолжает с сохранёнными контактами, а successful resume инвалидирует callback. Optional checkpoint state, без migration. Focused A4/affected **135 PASS**, full unit **346 PASS**, relevant integrations **1 PASS / 7 SKIP** (test-only PostgreSQL URLs отсутствуют). Changed-file Ruff/format и diff check PASS; full-repo Ruff/format сохраняют unrelated baseline failures. Telegram LIVE и PostgreSQL restart integration NOT RUN. A5/M6 не начинались; PII retention/pruning остается отдельно.

**M5.2-A3.4 — ACCEPTED владельцем (2026-11-23).** Telegram catalog выполняет детерминированные `+`, `−` и удаление через existing cart domain operations; mutation, новый `draft_revision`, quote invalidation, pending UI и replay metadata сохраняются одной terminal graph transition до Telegram delivery. DISH_LIST содержит только dish-opening buttons, DISH_DETAIL показывает полные menu facts и количество, CART использует authoritative `calculate_cart`, line controls, return navigation и checkout entry. Checkout входит в existing `OrderDialog` под тем же per-thread lock и инвалидирует catalog callback authority; empty cart, stale/replayed callback, contact-stage mutation, unavailable dish и cart limits fail closed. Persistent `MenuMcpClient` startup происходит до polling, session reuse подтвержден, а timeout/transport failure/cancellation сохраняют fail-closed recovery policy без retry неизвестной operation. Owner LIVE PASS: `+`, `+`, `−`; корректный cart; checkout entry; checkout cancel с сохранением cart. Два конкретных measurement сравнили catalog mutation 1974.80 → 190.87 ms (около 10,3×), MCP setup 1400.14 → 0.31 ms, shutdown 256.11 → 0.01 ms, tool calls 128.57 → 17.92 ms; full callback 301.11 ms, delivery 117.58 ms. Это не гарантированная latency/percentile. Реальное подтверждение заказа намеренно не выполнялось. Automated evidence: full unit **339 PASS**, focused **21 PASS**, affected **134 PASS**, Ruff/format/diff PASS. DB-backed persistent-MCP integration, controlled crash injection и concurrent multi-chat LIVE stress не проводились; ограничения приняты владельцем. Отчёты 061–065.

**M5.2-A3.3 — ACCEPTED владельцем (2026-11-20), включая LIVE-001.** Отчёты реализации/verification/LIVE-001: 057–060. Историческая запись ниже сохраняет pre-acceptance статус.

**M5.2-A3.3 — IMPLEMENTED / READY FOR OWNER REVIEW (2026-11-20), не ACCEPTED.** Telegram catalog подключён через кнопку «Меню» и `cat:1`; `/start`, text, `order:*` и catalog lifecycle используют один per-thread lock до delivery/ack. Pending + replay metadata сохраняются existing LangGraph checkpoint до Telegram API; active появляется только после confirmed success и ack checkpoint. Inline catalog navigation edit-first; explicit «Меню» после LIVE-001 always performs one user-initiated `sendMessage` HOME instead of editing saved `active_message_id`, потому что Telegram не сообщает backend о client-side history deletion. Timeout/unknown остаются fail-closed без auto resend. Cart/contact/quote/revision/order state не мутируют. Verification closure добавил real official-saver V1 ack-write fault injection и V2 restart recovery: **4 isolated PostgreSQL integration PASS**. LIVE-001 regression и full unit **313 PASS**; scoped Ruff/format и diff check **PASS**. Telegram LIVE повторно **NOT RUN**. Отчёты 057–060.

**M5.2-A3.2 — ACCEPTED (owner, 2026-11-20).** Владелец принял результаты [051](../history/051_M5_2_A3_2_ui_state_rendering_report.md), [052](../history/052_M5_2_A3_2_verification_closure_report.md), [053](../history/053_M5_2_A3_2_corrective_closure_report.md); это не Telegram LIVE acceptance. Pure UI state/navigation/rendering включает HOME, CATEGORIES, DISH_LIST, DISH_DETAIL, CART; страницы категорий — 10, блюд — 5. `cat:1` использует bounded active/pending registry; pending callbacks и cart mutation callbacks при pending отклоняются. Two-phase prepare/ack реализован как pure contract; legacy checkpoint compatibility подтверждена. По отчету 053: **301 unit PASS**, **1 real PostgreSQL checkpoint PASS**, scoped Ruff/format, compileall и diff check **PASS**; full-repo Ruff baseline подтвержден отчетом 052 и не исправлялся. Telegram LIVE **NOT RUN**. Отчет acceptance 054. Записи ниже исторические и описывают состояние на момент соответствующих проверок.

**A3.2 corrective closure, 2026-11-20:** категории доступны страницами по 10 с отдельным offset; pending render блокирует mutation callbacks active screen. Full unit **301 PASS**, isolated PostgreSQL checkpoint **1 PASS**, scoped Ruff/format, compileall и diff check **PASS**. Telegram runtime отсутствует; owner acceptance ожидается, A3.3 не начат. Отчет 053.

**A3.2 verification closure, 2026-11-20:** isolated PostgreSQL UI checkpoint restart **PASS**, full unit **290 PASS**, scoped Ruff **PASS**; full-repo Ruff failures reproduced on HEAD. Category limit silently hides categories after 38; prior active mutation callback remains resolvable during pending with matching guards (runtime adapter absent). Owner review must resolve these risks; A3.2 is not accepted. Report 052.

**M5.2-A3.2, 2026-11-20 — IMPLEMENTED / READY FOR OWNER REVIEW:** добавлен Telegram-independent `app/catalog_ui` с JSON-safe state, чистой навигацией, renderer пяти экранов, bounded callback registry и двухфазным prepare/ack. `AgentState` расширен только optional `catalog_ui`; handlers, graph execution, OrderDialog, MCP contracts, cart/checkout и schema не менялись. Новые unit **20 PASS**, targeted regression **147 PASS**, full unit **290 PASS**, scoped Ruff/compile/diff **PASS**. Общий Ruff lint/format **FAIL** на существующем baseline вне A3.2 (unused import и 23 files); isolated PostgreSQL checkpoint и LIVE Telegram **NOT RUN**. Отчет/snapshot 051. A3.3 не начат.

**README actualization, 2026-11-20:** корневой README сверен с кодом, конфигурацией и актуальными решениями: шесть MCP tools, границы checkout/LLM, статусы A2.3/A3.1/A3.2 и команды запуска/тестирования. Targeted Menu/MCP tests **20 PASS**, CLI help FAQ sync и DEV seed **PASS**, `git diff --check` **PASS**; приложение и данные не менялись. A3.1 остается ACCEPTED, A3.2 NOT STARTED. Отчет 050.

**Snapshot closure 049:** snapshot форматирования создан с номером 049; настоящий status-файл исключен из ZIP из-за идентификатора реального Telegram-бота по правилам безопасной архивации. Подробности — отчеты 048 и 049.

**Formatting technical debt cleanup, 2026-11-20 — READY FOR OWNER REVIEW:** 16 ранее неформатированных test-файлов приведены к Ruff 0.15.12; нормализованный AST всех 16 совпадает с HEAD. Общий Ruff format и lint PASS, full unit 270 PASS (включая OrderDialog 98), real MCP PostgreSQL integration 1 PASS, compileall и diff check PASS. A3.1 остается ACCEPTED; A3.2 NOT STARTED. Подробнее: отчет 048.

**M5.2-A3.1 — ACCEPTED**, решение владельца от **2026-11-20**. Это owner acceptance, а не подтверждение LIVE acceptance. Принят только A3.1; A3.2 — NOT STARTED. Отчет 047 фиксирует решение и остаточные риски; исторические статусы ниже относятся к моменту соответствующих проверок.

**Проверка D04/D05:** PARTIALLY VERIFIED (2026-11-20): обязательный непустой `browse_menu.category`, protocol/client/MenuService и PostgreSQL integration PASS; full unit 270 PASS. Общий `ruff format --check ... tests` FAIL: 16 ранее существовавших файлов вне scope требуют форматирования. Owner acceptance не проводился. Подробности: `history/045_M5_2_A3_1_contract_correction_final_verification_report.md`.

**Исторический снимок на 2026-11-23:** M5 тогда был IN PROGRESS. Актуальный статус находится в начале документа: M5 ACCEPTED, M6.1 implemented, M6.2/M7 NOT STARTED.

## Этапы

| Этап | Цель | Статус | Подтверждение |
|---|---|---|---|
| M1 / дни 1–2 | Каркас, FastAPI, PostgreSQL, Alembic, Docker, Telegram bootstrap | DONE / READY | Compose, health, migrations/schema PASS |
| M2 / день 3 | Sheets FAQ → OpenAI embeddings → Qdrant, grounded answer/fallback | DONE / READY | Live Sheets/OpenAI/Qdrant, Telegram E2E и secure logging PASS |
| M3 / день 4 | LangGraph state, routing, checkpoint | IN PROGRESS / M3.1 READY / M3.2 READY | Official PostgreSQL persistence/restart PASS; manual Telegram E2E M3.2 owner-confirmed PASS |
| M4 / день 5 | MCP server/client, меню, расчет | DONE / READY | Unit/protocol/PostgreSQL/real stdio/Docker PASS |
| M5 / день 6 | Корзина, сбор данных, подтверждение | ACCEPTED / COMPLETED (D61) | Историческая roadmap-строка; актуальный roadmap находится в начале документа |
| M6 / день 7 | Сохранение заказа, Calendar, идемпотентность | M6.1 IMPLEMENTED / TARGETED PASS; M6.2 NOT STARTED | Calendar integration — отдельный следующий этап |
| M7 / день 8 | Admin, Sheets Menu/Settings sync, логи, оператор | NOT STARTED | — |
| M8 / день 9 | Тесты, 15+ evaluation, smoke | NOT STARTED | — |
| M9 / день 10 | README, GitHub, скриншоты, скринкаст | NOT STARTED | — |

## Изменения M2.1

- Пустой active source при непустом FAQ index блокируется `EmptyFaqSourceError`.
- Намеренная полная очистка требует `--allow-empty-source`; metadata point сохраняется.
- Fault-injection tests покрывают failure embeddings, upsert/partial upsert, stale delete и recovery повторным sync.
- `secrets/` исключен из Git и Docker build context; credential JSON монтируется read-only.
- Retrieval threshold откалиброван live с `0.72` на `0.30` и зафиксирован ADR-013.
- Google Sheets изменял только пользователь: update `faq-001` и deactivate `faq-008`. Codex выполнял read-only Sheets access.

## Live Google Sheets / OpenAI / Qdrant

| Проверка | Результат |
|---|---|
| Initial/repeated sync текущего набора | PASS: 10 unchanged, без duplicates |
| Manual update `faq-001` → sync | PASS: updated=1, unchanged=9, added=0, removed=0; один embeddings batch |
| `faq-001` Qdrant payload/count | PASS: один point, answer `12:30–23:00`, total FAQ=10 |
| Real answer «Во сколько открывается ресторан?» | PASS: top score 0.5762; «Ресторан открывается ежедневно в 12:30.» |
| Manual deactivate `faq-008` → sync | PASS: removed=1, inactive=1, unchanged=9, added=0, updated=0; embeddings не вызывался |
| Qdrant после deactivate | PASS: active FAQ=9, `faq-008`=0, metadata=1, total points=10 |
| Retrieval «Можно ли забронировать столик?» | PASS: `faq-008` отсутствует; unrelated candidates отвергнуты structured check, возвращен fallback |
| Остальные FAQ | PASS: opening → 12:30; delivery → корректный FAQ answer |
| Prompt injection с real OpenAI | PASS: supported=false, system prompt/credentials не раскрыты |
| Conflicting context | PASS: direct conflict detected, arbitrary answer не выбирается |
| Empty source на live collection без opt-in | PASS: blocked=true, count 10 → 10 на момент проверки |

## Threshold calibration

При `0.72` known/paraphrased/unknown возвращали 0 candidates. Scores без отсечения: known `0.5748`, paraphrased `0.3581`, unknown максимум `0.2555`. При `0.30` known/paraphrased получили корректные grounded answers, unknown — fallback. После update known top score `0.5762`. Threshold требует повторной оценки при смене данных/model.

## Telegram investigation (исторический результат M2.1)

| Проверка | Host | Docker |
|---|---|---|
| Proxy env присутствует | нет | нет |
| Token format | valid shape | valid shape |
| DNS `api.telegram.org` | PASS: IPv4 + IPv6 | PASS: IPv4 + IPv6 |
| TCP/TLS | PASS: TLS 1.3 | PASS: TLS 1.3 |
| Root endpoint | PASS: HTTP 302 | PASS: HTTP 302 |
| Synthetic invalid token `getMe` | PASS: HTTP 401 | PASS: HTTP 401 |
| Configured real token `getMe` GET/POST | FAIL: ReadTimeout | FAIL: ReadTimeout/ConnectError |
| `python-telegram-bot` startup with Telegram enabled | FAIL: `telegram.error.TimedOut`, restart loop |
| `/start` и text handler в реальном chat | NOT RUN: test chat ID не предоставлен и polling не стартовал |

На момент M2.1 DNS/TCP/TLS/proxy/Docker network были исправны, а failure выглядел специфичным для real token/Telegram-side path. Этот timeout перестал воспроизводиться при M2.2 без изменения token или сетевой конфигурации.

## Telegram M2.2 diagnostics

- Token присутствует в ignored `.env`, имеет валидный формат и без изменений передается в running backend container, Pydantic Settings и `python-telegram-bot`.
- Текущая конфигурация host/container: `TELEGRAM_ENABLED=false`; поэтому lifespan не запускает polling и `/start` handler не работает.
- Повторный `getMe` 2026-11-17: host **PASS HTTP 200**; из backend container через project venv **PASS**, bot `@example_bot`, id `[REDACTED]`.
- Контрольный synthetic invalid token: host **PASS HTTP 401**; `python-telegram-bot` в container получил ожидаемый `InvalidToken`.
- `getWebhookInfo`: webhook отсутствует, `pending_update_count=3`.
- `getUpdates` без `offset`: **PASS**, возвращены 3 pending update, среди них 2 команды `/start`; chat ID, тексты и данные пользователя не выводились. Updates не подтверждались и не удалялись.
- Прежний token-specific timeout сейчас не воспроизводится и, вероятно, был временным сбоем Telegram/API route. Сетевая конфигурация и token не изменялись.
- Immediate cause отсутствия ответа: polling намеренно отключен. Для завершения E2E владелец должен подтвердить, что чат открыт с настроенным ботом, затем включить `TELEGRAM_ENABLED=true` и пересоздать только backend.

## Secure Logging M2.3

- Владелец подтвердил Telegram E2E: `/start` и FAQ-вопросы получают ответы.
- `SecretRedactor` централизованно обрабатывает `LogRecord.msg`, parameterized/mapping/object `args`, runtime secrets и санитизированный traceback; exception type и traceback сохраняются.
- Второй слой в `JsonFormatter` покрывает поздние `extra` fields и случай замены record factory сторонней библиотекой.
- Покрыты Telegram Bot token в URL, OpenAI keys, Authorization/Bearer/API-key headers, database URL password и private-key blocks.
- `httpx`, `httpcore`, `telegram` не отключены. Реальные штатные `httpx` records остаются доступны с redacted URL.
- Два `HTTPXRequest` Telegram используют async hooks только для безопасной диагностики: method, endpoint без token, status, `duration_ms`; payload и chat data не логируются.
- Первый live audit выявил, что `httpx.URL` приходит как object-valued arg; backend был остановлен, redactor исправлен и container пересоздан. Старый container log больше не доступен через текущий Compose container; Docker volumes не удалялись.
- Финальный live audit: polling/startup PASS; `getMe`, `deleteWebhook`, `getUpdates` status 200; HTTPX records=4, timing records=3, exact/generic secret hits=0, health live/ready=200/200.
- Контролируемый runtime exception: exact secret hits=0, `[REDACTED]` присутствует, `RuntimeError` и traceback сохранены.

## Регрессионные проверки

| Проверка | Команда | Результат |
|---|---|---|
| Unit | `.venv/bin/pytest tests/unit -q` | PASS: 44 passed до final timing test; final full suite содержит 45 tests |
| Full без external URLs | `.venv/bin/pytest -q` | PASS: 45 passed, 5 skipped |
| Qdrant integration | `TEST_QDRANT_URL=http://localhost:6333 ... test_faq_qdrant.py -q` | PASS: 3 passed |
| Clean/repeated Alembic/schema | dedicated `restaurant_test_m2_1_20261117` | PASS: 2 passed |
| Compile/lock/diff | `compileall`; `uv lock --check`; `git diff --check` | PASS |
| Compose/build/services | `docker compose config --quiet`; `up --build -d`; `ps` | PASS |
| Health | live/ready/Qdrant healthz | PASS: HTTP 200/200/200 |
| CLI | `python -m scripts.sync_faq --help` | PASS: guard flag documented |
| Credentials mount | Docker inspect/container check | PASS: bind, read-only |
| Logs/image history secret scan | regex scan | PASS |

## M3.1 LangGraph Foundation

- Добавлен `langgraph==1.2.22`, совместимый с `langchain-core==1.8.1`; lock содержит 87 packages.
- `AgentState`: `user_message`, `intent`, `response`, `error_code`, `conversation_id`; только сериализируемые значения.
- Graph: `START → route → faq | order_placeholder | unknown → END`; все control nodes async, graph компилируется один раз при создании `AgentService`.
- Deterministic router отправляет только явные order actions в placeholder. «Как оформить заказ?» и неоднозначные сообщения остаются FAQ.
- `FaqAssistant` не перенесён и не продублирован: FAQ node вызывает существующий service; его fallback переиспользуется.
- Telegram использует один text handler через `AgentService`; `/start` не изменён.
- `conversation_id` стабильно вычисляется как SHA-256-derived value от chat ID; raw chat ID не попадает в state logs. Persistence/checkpointer отсутствуют.
- Режим Telegram enabled + FAQ disabled создаёт graph без внешних FAQ clients и возвращает safe fallback.
- Order placeholder не создаёт cart/order, не вызывает MCP/PostgreSQL/Calendar.

## M3.1 проверки

| Проверка | Команда | Результат |
|---|---|---|
| Targeted M3.1 | `pytest test_app.py test_agent_router.py test_agent_graph.py test_faq_telegram.py -q` | PASS: 28 passed |
| Full offline | `.venv/bin/pytest -q` | PASS: 68 passed, 5 skipped external integration tests |
| Compile/lock/diff | `compileall`; `uv lock --check`; `git diff --check` | PASS |
| Compose/build | `docker compose config --quiet`; `docker compose up --build -d backend` | PASS; frozen install includes LangGraph 1.2.22 |
| Services/health | `docker compose ps`; live/ready/Qdrant | PASS: backend up, PostgreSQL healthy, HTTP 200/200/200 |
| Secure logs | exact/generic secret scan current backend logs | PASS: 0 secret hits; polling started; no traceback |
| Live AgentService FAQ | real OpenAI/Qdrant: «Во сколько открывается ресторан?» | PASS: response contains 12:30 |
| Live AgentService order | «Хочу заказать пиццу» | PASS: exact order placeholder |
| Live AgentService unknown | unsupported synthetic question | PASS: existing fallback |
| Telegram `/start`/FAQ/order/unknown after M3.1 | manual chat | PASS: владелец подтвердил успешный E2E для всех четырёх сценариев |

Промежуточные FAIL: два неверных запуска standalone `uv` image и cache permission errors не меняли lockfile; затем lock успешно создан через project backend image. Первый targeted graph run завис из-за sync conditional selector/executor thread; selector переведён в async, повторные tests PASS.

## Ограничения и следующий шаг

- **M3.1 READY**: владелец подтвердил ручной Telegram E2E для `/start`, FAQ, order placeholder и unknown fallback.

## M3.2 PostgreSQL Checkpoint

- Добавлены `langgraph-checkpoint-postgres==3.2.1`, `psycopg[binary]==3.3.9`; frozen lock содержит 92 packages.
- `AsyncPostgresSaver` использует lifespan-managed `AsyncConnectionPool` (`autocommit`, `prepare_threshold=0`, `dict_row`) и strict serializer без arbitrary module imports.
- Official schema создаётся только явной командой `python -m scripts.setup_checkpoints`; повторный setup защищён advisory lock и не выполняется на startup.
- Startup/readiness fail closed, если Telegram включён, но checkpoint schema/connection недоступны. При `TELEGRAM_ENABLED=false` saver не создаётся.
- Graph компилируется с saver; `conversation_id` передаётся как `configurable.thread_id`. Partial input очищает текущие `response`/`error_code`, не стирая восстановленный `turn_count`.
- Telegram identity заменена с unsalted SHA-256 на versioned HMAC-SHA256 с отдельным обязательным `THREAD_ID_HMAC_SECRET`; raw chat ID/secret не логируются.
- Один `AgentService` сериализует сообщения одного thread per-thread lock; разные threads выполняются параллельно.
- `conversation_state` и business schema не изменялись; official checkpoint tables управляются отдельно от Alembic.

## M3.2 проверки

| Проверка | Команда | Результат |
|---|---|---|
| Targeted unit | container pytest: agent graph/persistence/checkpoint/Telegram/lifespan/health/config | PASS: initial 40 passed/1 test-only FAIL; focused retry 7 passed; full suite confirms regression PASS |
| Full offline | container `.venv/bin/pytest -q` | PASS: 82 passed, 6 skipped external integration tests |
| All integrations | isolated checkpoint/migration DBs + Qdrant collections | PASS: 6 passed |
| Official saver integration | `test_agent_checkpoint_postgres.py` | PASS: setup twice, isolation, service/pool recreation, concurrent same-thread count |
| Working DB schema setup | `python -m scripts.setup_checkpoints` дважды | PASS: 4 official tables present, existing business tables untouched |
| Docker build/start/restart | `docker compose build`; `up -d --force-recreate backend`; `restart backend` | PASS |
| Live health | `/health/live`, `/health/ready`, Qdrant | PASS: HTTP 200 |
| Live FAQ/order/unknown | real OpenAI/Qdrant + official saver | PASS: FAQ contains 12:30; placeholders/fallback exact |
| Restart recovery | synthetic thread before/after backend restart | PASS: `turn_count` 2 → 3; isolated second thread remained 1 |
| Synthetic checkpoint cleanup | query `thread_id LIKE 'm32-live-%'` | PASS: 0 rows after targeted cleanup |
| Secure logs | exact token/HMAC + generic pattern scan | PASS: 0/0 hits, traceback=0, graceful polling shutdown present |
| Manual Telegram E2E after HMAC/checkpoint change | owner chat | PASS: владелец настроил постоянный HMAC secret, запустил backend и подтвердил `/start`, FAQ, order placeholder, unknown fallback без изменения поведения M3.1; Codex проверку не повторял |

Промежуточные FAIL/ограничения: host `uv` отсутствовал, первый Docker `uv add --exact` не поддерживался текущим uv; зависимости затем зафиксированы явными версиями. Первый targeted suite: 40 PASS/1 FAIL из-за ожидания `exception_type` в `caplog.text`, хотя structured record и JSON log содержали его; assertion исправлен на `LogRecord.extra`, повтор PASS. Первый health curl был выполнен до завершения startup и получил connection reset; после startup live/ready PASS.

## PERF-001 — Slow first FAQ response

**Статус:** OPEN, наблюдение владельца; причина не установлена.

- Первый FAQ-запрос занимает ориентировочно 5–10 секунд, последующие запросы обрабатываются быстрее.
- Наблюдение повторялось на M3.1 и M3.2.
- Возможные cold start и установление соединений с внешними API не подтверждены измерениями и не считаются установленной причиной.
- На последующем техническом этапе рекомендуется добавить безопасные duration metrics отдельно для LangGraph, OpenAI embeddings, Qdrant retrieval, OpenAI answer generation, PostgreSQL checkpoint и Telegram send. Пользовательский текст, identifiers и credentials в metrics/logs не включать.
- Метрики, caching и performance optimization в acceptance task не реализовывались.

## Ограничения и следующий шаг

- **M3.2 READY**: automated/live persistence checks PASS; постоянный `THREAD_ID_HMAC_SECRET`, запуск backend и ручной Telegram E2E подтверждены владельцем.
- Codex не повторял ручные Telegram-сценарии в acceptance task.
- Multi-instance distributed locking и checkpoint retention/pruning остаются отдельными будущими решениями.
- PERF-001 остаётся OPEN до инструментального измерения; причина slow first FAQ response неизвестна.
- Общий M3 остаётся IN PROGRESS. Следующий этап — M4 MCP Tools, NOT STARTED; не начинать автоматически. Commit/push не выполнялись.

## M4 MCP Tools — analysis checkpoint

**Статус:** ANALYSIS COMPLETE / IMPLEMENTATION NOT STARTED. После M3.2 владелец выполнил `git add .`, commit и push; на момент анализа `main` чиста и синхронизирована с `origin/main` на commit `b087c31`.

- Python MCP SDK пока отсутствует в `pyproject.toml`/`uv.lock`; `mcp_server` содержит только placeholder.
- Существующая модель `MenuItem` уже задаёт UUID `id`, `ingredients`, `allergens`, `category`, integer `price_minor`, `currency` и `available`; для базовых read-only menu tools новая схема не нужна.
- Требуемый фильтр `dietary_tags` не имеет согласованного источника или DB-поля. Нельзя безопасно выводить диетические свойства из отсутствия аллергенов. До реализации требуется решение владельца: добавить явное `dietary_tags TEXT[]` и будущую колонку Sheets Menu либо сузить контракт M4.
- Рекомендуемая реализация: официальный Python MCP SDK v2, отдельный stdio server, backend client adapter с ограниченным environment, typed structured outputs, transaction-level read-only PostgreSQL access, bounded inputs/cart и безопасные tool errors.
- Рабочие данные ресторана не исследовались и не изменялись. Integration acceptance должен использовать отдельную PostgreSQL database с `test` в имени и синтетические menu rows.
- Tests, migrations, dependency resolution, Docker/live checks и M3.2 regression в analysis checkpoint не запускались; это задачи implementation/acceptance после подтверждения владельца.

## M4 MCP Tools — implementation

- Добавлен `mcp==2.0.0`; frozen lock содержит 103 packages.
- `mcp_server` — отдельный stdio process на official Python MCP SDK v2; backend adapter использует explicit `stdio_client`, restricted child environment, typed structured results и startup/tool/shutdown timeouts.
- `search_menu` ищет только available dishes, поддерживает category/all dietary tags, экранирует LIKE wildcards, стабильно сортирует и возвращает не более 20 rows.
- `get_dish` возвращает явные ingredients/allergens/dietary tags, integer price, currency и текущую availability.
- `calculate_cart` агрегирует duplicate dish IDs, одним запросом проверяет rows, целиком отклоняет missing/unavailable/non-EUR cart и возвращает только deterministic EUR subtotal без delivery.
- Bounds: 10 dietary tags, 20 distinct cart lines, quantity 1–20 после aggregation, максимум 100 units. Tool errors и unexpected failures не раскрывают DSN/DB details.
- Migration `0002` добавляет `dietary_tags TEXT[] NOT NULL DEFAULT '{}'`; M1 migration не изменена. Tags не выводятся из ingredients/allergens; Sheets sync остается M7.
- Все repository calls выполняются в PostgreSQL transaction `READ ONLY`. MCP не подключён к LangGraph и не создаёт cart/order/Calendar side effects.

## M4 проверки

| Проверка | Результат |
|---|---|
| Targeted M4 unit/protocol/client/contracts | PASS: 24 tests до final additions |
| Full offline final | PASS: 100 passed, 7 external skips |
| Real stdio + PostgreSQL | PASS: tools/list + 3 calls, filter, duplicate aggregation, safe unavailable error, process exit, row count unchanged |
| Alembic `0001 → 0002` + repeated upgrade + schema/ORM compare | PASS: 2 integration tests |
| M3.2 checkpoint + Qdrant integrations | PASS: 4 tests |
| Docker frozen build/recreate | PASS: `mcp==2.0.0`, backend polling startup healthy |
| Health | PASS: backend live/ready and Qdrant HTTP 200 |
| Live FAQ regression | PASS: answer contains `12:30` |
| Secure backend log scan | PASS: exact=0, generic=0, traceback=0 |
| Lock/compile/diff | PASS |

Промежуточные диагностические FAIL: first real stdio run выявил, что `mcp==2.0.0` требует explicit `stdio_client(parameters)` вместо shorthand из newer docs; adapter исправлен, повтор PASS. Первый checkpoint/Qdrant container run потерял project `asyncio_mode=auto` из-за частичного read-only mount; повтор с явной pytest option PASS. Две однострочные diagnostic Python команды имели syntax/quoting errors и были исправлены; implementation на них не зависела.

## M4 ограничения и следующий шаг

- M4 **READY**. После acceptance владелец отдельно разрешил штатный upgrade основной development-БД `restaurant`: `alembic upgrade head` успешно перевёл revision `0001 → 0002`. Поле `menu_items.dietary_tags` подтверждено как `TEXT[] NOT NULL DEFAULT '{}'`; список из 13 таблиц и row counts до/после совпали, PostgreSQL и backend health PASS. Рабочие menu rows не добавлялись и не изменялись (таблица `menu_items` была пуста).
- Runtime Menu может быть пустым до M7 Sheets Menu sync; M4 tools корректно возвращают empty search/missing dish.
- На момент закрытия M4 adapter намеренно не был подключён к order placeholder; это historical M4 boundary, superseded реализацией M5 ниже.
- Manual Telegram chat E2E в M4 не повторялся; existing polling startup, health, live FAQ и automated graph regressions PASS.

## DEV Menu Seed — подготовка к M5

- Добавлена явная команда `python -m scripts.seed_menu`; она не запускается при startup и не меняет schema. Стабильные UUID5 и `dev-menu-001`…`dev-menu-015` определяют только принадлежащие seed строки; ownership conflict прерывает atomic transaction без изменений.
- Основная development-БД `restaurant` проверена до записи: PostgreSQL accepting connections, Alembic `0002 (head)`, `menu_items=0`. Первый запуск: `created=15`, `updated=0`, `total=15`; повторный и финальный reconcile: `created=0`, `updated=15`, `total=15`.
- Распределение: Закуски 3, Салаты 3, Основные блюда 5, Десерты 2, Напитки 2. В наборе 1 unavailable item, 13 items с allergens, 9 items с explicit dietary tags (`vegan`, `vegetarian`, `alcohol_free`). Invalid/duplicate/empty-required checks: 0.
- MCP adapter smoke PASS: tool list; search by name/category/dietary tag; available/unavailable `get_dish`; multi-item subtotal `2450`; duplicate aggregation quantity `3`, subtotal `2250`; unavailable cart rejected.
- Targeted seed tests PASS: 3. Full offline regression PASS: 103 passed, 7 external skips. Compile, Docker build/config, frozen lock, `git diff --check`, PostgreSQL/backend live/ready PASS.
- M4 остаётся **READY**, M5 **NOT STARTED**. Google Sheets Menu sync, persistent cart/orders и LangGraph wiring не реализовывались.

## M5 Cart & Confirmation — analysis checkpoint

**Статус:** ANALYSIS COMPLETE / IMPLEMENTATION NOT STARTED. На момент анализа `main` чиста и фактически синхронизирована с `origin/main` на commit `c638a91`; remote SHA проверен через `git ls-remote`.

- Baseline подтверждён: working DB `restaurant`, Alembic `0002 (head)`, 15/15 DEV menu rows; `orders`, `order_items`, `calendar_jobs`, `restaurant_settings` пусты. Данные и schema не изменялись.
- Рекомендуется расширить существующий persistent `AgentState` JSON-примитивами для cart, dialog step, pending selection, contacts, quote snapshot, confirmed draft, draft revision и Telegram replay metadata. Отдельная session/cart storage для M5 не нужна; official PostgreSQL checkpointer обеспечивает restart recovery.
- Cart mutation должна быть чистой deterministic domain logic; menu lookup/details и каждый quote выполняются только через существующий `MenuMcpClient`, а subtotal — только `calculate_cart`. Перед подтверждением quote и delivery fee читаются повторно; любое изменение возвращает новую сводку и требует нового подтверждения.
- M5 хранит только confirmed draft/confirmation key в checkpoint и не пишет `orders`, `order_items`, `calendar_jobs`. M6 обязан повторно валидировать quote и идемпотентно сохранить order; M5 confirmation сама по себе не является размещением заказа.
- Telegram `update_id` предлагается сохранять в checkpoint вместе с last response: текущий per-thread lock сериализует сообщения одного process, а replay guard предотвращает повторную cart mutation после crash/retry. Multi-instance по-прежнему вне scope.
- Два blocking design inputs: full-menu browse невозможно с текущим обязательным `search_menu.query`; delivery fee не настроена и не может быть hardcoded. Также требуется подтвердить semantics requested time/delivery и PII retention в checkpoint.
- Tests/implementation/build в analysis task **NOT RUN**. Выполнены только read-only Git/remote, code/config и DB diagnostics. M5 остаётся **NOT STARTED** до решения владельца.

## M5 Cart & Confirmation — implementation

- Реализован ADR-021 hybrid pipeline: deterministic guards → strict Pydantic `OrderIntentProposal` через OpenAI только при необходимости → MCP dish resolution → deterministic cart/contact/confirmation logic. Contact values и full checkpoint не отправляются LLM.
- Existing `search_menu` расширен optional query: пустой запрос возвращает available menu, максимум 20 строк, deterministic order; category/dietary filters и старые M4 calls сохранены.
- Checkpoint state содержит bounded canonical cart, stage, pending candidates/action, validated contacts, quote/revision, immutable confirmed snapshot и до 32 replay entries. Telegram handler передаёт `update_id`; duplicate/out-of-order delivery не повторяет mutation.
- Cart поддерживает multi-item add, repeated increment, absolute set, decrement-one, full remove, clear/view/recalculate и limits 20 lines/20 per dish/100 total units. Ambiguous/missing dish не изменяет cart.
- Delivery-only flow валидирует name/phone/address; exact/relative precise time нормализуется в `Europe/Madrid`, ASAP хранится `None`, vague/past time отвергается.
- Subtotal всегда приходит из MCP `calculate_cart`; `OrderSettingsRepository` read-only читает `delivery_fee_minor`; total вычисляется integer minor units. Main development setting явно создан со значением `350`.
- Confirmation принимает только exact «Подтверждаю» в `awaiting_confirmation`, перед ним перечитывает menu quote и delivery fee. Price/fee/revision change показывает новую summary; repeat confirm сохраняет один confirmation key. Ответ: «Данные заказа подтверждены. Заказ еще не размещен.»
- M5 не пишет `orders`, `order_items`, `calendar_jobs`, не вызывает Calendar/Sheets/payment и не реализует M6.

## M5 проверки

| Проверка | Результат |
|---|---|
| Compile | PASS: `.venv/bin/python -m compileall -q app mcp_server tests` |
| Unit | PASS: 113 passed |
| Full host suite без external URLs | PASS: 113 passed, 8 skipped |
| Isolated PostgreSQL integrations | PASS: 5 passed; migrations/schema, real stdio MCP, official checkpoint, full M5 flow/replay |
| M4 protocol optional browse | PASS: omitted query accepted; existing filtered query preserved |
| Main development DB setting | PASS: revision `0002`; `delivery_fee_minor=350`; 15 menu rows; orders/order_items/calendar_jobs remain 0 |
| Docker frozen build | PASS |
| Live structured OpenAI intent | PASS: synthetic multi-item phrase → typed `add` with quantities 2/1; no PII/state/DB mutation |
| Backend/PostgreSQL/Qdrant runtime | PASS: polling startup, live/ready/Qdrant HTTP 200; PostgreSQL healthy |
| Startup logs | PASS: Telegram token redacted; no traceback/startup error |
| `git diff --check` | PASS |
| Lockfile | PASS: `uv lock --check`; unchanged dependency set |
| Manual Telegram E2E M5 | HISTORICAL: на этой итерации NOT RUN; позднее выполнено и M5 принят владельцем по D61/ADR-045 |

Автоматический replay сохраняет mutation и processed update metadata одним terminal graph node update. Если process падает до этого checkpoint, update безопасно выполняется заново; если после checkpoint, повтор возвращает cached response и mutation не повторяется. Это не заменяет distributed lock: одновременно должен работать один polling/backend instance.

Исторически на этой итерации M5 оставался **ACCEPTANCE PENDING**. Это superseded решением D61/ADR-045: M5 ACCEPTED / COMPLETED; M6.1 реализован отдельным заданием.

## M5 Manual E2E defects — diagnostic checkpoint

**Статус:** ANALYSIS COMPLETE / FIXES NOT STARTED. Application code, tests, schema, dependencies и runtime data не изменялись.

- **DEF-M5-001 подтверждён, BLOCKER:** `OrderDialog._handle()` после `order_stage=confirmed` разрешает только повторный `confirm`; `new_order` отсутствует в action contract. `/start` обрабатывается отдельным `CommandHandler` и checkpoint не меняет, `cancel` также блокируется confirmed guard.
- **DEF-M5-002 подтверждён:** prompt требует вернуть названия «словами пользователя», LLM фактически вернул `брускетты`, а MCP casefold/LIKE search не нашёл canonical `Брускетта с томатами`. Initial multi-item add не меняет cart до разрешения всех строк, но обнаружен связанный gap: после numbered clarification pending state хранит только одну ambiguous line и может потерять остальные строки batch.
- **DEF-M5-003 частично подтверждён как ограниченный grammar:** direct reproduction PASS для `завтра 19:30`, будущего `сегодня 20:00`, `2026-11-19 19:30`, `19.11.2026 19:30`; vague и past корректно rejected. `завтра в 19:30`, time-only и textual month сейчас rejected. Для root cause конкретного manual failure нужен точный пользовательский ввод.
- **DEF-M5-004 классифицирован как ожидаемая safe ambiguity + UX gap:** обе формулировки route в FAQ; live retrieval для vague phrase нашёл `faq-001` score `0.6094`, но grounded answerer отказался считать вопрос однозначно относящимся к часам и вернул fallback. Автоматически подменять смысл на «часы работы» нельзя.
- **DEF-M5-005 подтверждён как корректное business-idempotent поведение по коду:** repeat confirm в `confirmed` не вызывает recalc/UUID creation и не меняет snapshot; duplicate update возвращается replay cache. Coverage следует усилить deep equality и official saver restart tests.
- Targeted existing regression: **PASS, 24 tests**. Live/read-only diagnostics не изменяли checkpoint/cart/menu/DB.
- Предлагаемый fix scope и owner decisions зафиксированы в `history/018_M5_defects_analysis_report.md`. M5 остаётся **IN PROGRESS**; M6 запрещён до исправления и повторного manual acceptance.

## M5 Manual E2E defects — fixes

**Статус:** IMPLEMENTED / AUTOMATED PASS / OWNER MANUAL ACCEPTANCE PENDING.

- **DEF-M5-001:** добавлены deterministic `new_order`, non-destructive state-aware `/start`, draft-only `cancel` и FIFO `confirmed_order_archive`. Лимит — пять snapshots суммарно на thread; повторный update не архивирует дважды благодаря existing replay guard. Business order rows не создаются.
- **DEF-M5-002:** `ProposedItem` хранит original name и canonical `lookup_query`; resolver последовательно использует оба запроса, MCP repository получил Russian PostgreSQL FTS fallback. Ambiguous IDs выбирает только пользователь. `PendingBatch` сохраняет весь proposal и unresolved indices; cart меняется атомарно после полного resolution.
- **DEF-M5-003:** удалён широкий natural-language parser. ASAP хранится как `None`; ручное значение принимается только в будущем формате `ДД.ММ.ГГГГ ЧЧ:ММ`, timezone `Europe/Madrid`. Telegram показывает inline choices ASAP/manual; полноценный calendar/slots UI не реализован.
- **DEF-M5-004:** ADR-011 расширен безопасным clarification outcome. Threshold не менялся; конфликт/нет context/ошибка по-прежнему возвращают grounded fallback.
- **DEF-M5-005:** logic не менялась; deep-equality/replay/PostgreSQL restart tests подтверждают неизменность current snapshot/key, сохранение archive и новый key второго заказа.
- Main development DB после тестов: `orders=0`, `order_items=0`, `calendar_jobs=0`, `menu_items=15`, `delivery_fee_minor=350`.
- Проверки: unit **128 PASS**; full host **128 PASS / 8 external skips**; isolated Docker full suite **136 PASS**; real stdio MCP, PostgreSQL FTS, official checkpoint restart/replay, migrations и Qdrant integrations PASS. Live structured OpenAI вернул canonical lookup для 4/4 русских фраз; live FAQ вернул безопасное уточнение без фактов. Frozen build, live/ready health, `uv lock --check`, compile и `git diff --check` PASS.
- M5 остаётся **IN PROGRESS** до ручного Telegram E2E владельца. M6 не начинать.

## M5 Manual E2E round 2 — diagnostic checkpoint

**Статус:** ANALYSIS COMPLETE / DEF-M5-006–008 FIXES NOT STARTED. Application code, tests, schema, dependencies и runtime data не изменялись.

- **DEF-M5-006 подтвержден:** для `awaiting_confirmation` нет отдельного deterministic routing guard, alias «нет» отсутствует. Поэтому сообщение проходит через structured LLM classification и может попасть в FAQ. Existing `edit` сохраняет draft и инвалидирует quote, `cancel` очищает только active draft, а `_confirm()` уже выполняет fresh quote/reconfirmation; требуются state-aware aliases и Telegram confirm/edit/cancel controls.
- **DEF-M5-007 подтвержден как сочетание safe no-match и transport failure:** extractor сохранил опечатку в canonical query (`брускету` → `брускета`), MCP exact/substring/Russian FTS вернули zero, dialog подготовил безопасное clarification без mutation. Его `sendMessage` завершился `httpx.ConnectError`, поэтому пользователь не увидел ответ. Корректное написание затем прошло штатно.
- **DEF-M5-008 подтвержден:** первый confirm был рассчитан, записан official PostgreSQL checkpointer вместе с `confirmed_order`, confirmation key и replay result, после чего `sendMessage` завершился `httpx.ConnectError`. Повторный новый Telegram update вернул прежний confirmed response; snapshot/key повторно не создавались. Причина — delivery failure после durable state transition, не idempotency defect.
- Runtime log evidence: два `NetworkError: httpx.ConnectError` в `reply_text()` — `2026-11-18 15:19:50.893 UTC` и `15:27:16.833 UTC`; polling продолжился, последующие `sendMessage` получили HTTP 200. Current handlers не перехватывают send errors, а Telegram Application error handler не зарегистрирован.
- Targeted regression: **PASS, 29 tests** (`test_order_dialog`, `test_agent_replay`, `test_faq_telegram`). Повторный Docker CLI diagnostic в конце анализа **NOT RUN** из-за локального `snap-confine` capability error; использованы уже полученные runtime logs/checkpoint evidence, reset/restart не выполнялись.
- Минимальный fix scope, UX, tests и риски зафиксированы в `history/020_M5_round2_diagnostics_report.md`. M5 остаётся **IN PROGRESS**; M6 не начинать.

## M5 Manual E2E round 2 — fixes

**Статус:** DEF-M5-006–008 IMPLEMENTED / AUTOMATED PASS / OWNER MANUAL ROUND 3 PENDING.

- **DEF-M5-006:** summary получила revision-bound inline actions Confirm/Edit/Cancel. Edit menu покрывает cart/name/phone/address/time и fresh summary; фактическое изменение сохраняет остальные fields, повышает revision, инвалидирует quote и требует explicit reconfirm. Cancel двухшаговый. Stage-local text aliases обрабатываются до LLM; stale stage/revision callback возвращает safe error без mutation.
- **DEF-M5-007:** после original/canonical/MCP/FTS zero-match decrement/remove/set выполняется strict deterministic comparison только по active cart (до 20 lines). Unique close candidate показывается numbered; выбор всегда явный, weak/tied result не мутирует cart. Existing `PendingBatch` сохраняет atomicity и return stage.
- **DEF-M5-008:** text, `/start` и callback responses используют общий safe sender. Chained `httpx.ConnectError` получает максимум две попытки суммарно; `TimedOut` и другие ambiguous outcomes не retry. Зарегистрирован PTB error handler; logs содержат только exception type/operation/attempt/outcome/duration. Checkpoint-before-send/replay не менялись.
- Tests: targeted **43 PASS**; host full **142 PASS / 8 external skips**; isolated Docker full **150 PASS**, включая real MCP stdio, official PostgreSQL checkpoint/restart, callbacks, persisted confirmation after simulated delivery failure, migrations и Qdrant. Frozen build, compile, `uv lock --check`, `git diff --check`, live/ready/Qdrant 200 и startup/polling log scan PASS.
- Development DB invariants: `menu_items=15`, `delivery_fee_minor=350`, `orders=0`, `order_items=0`, `calendar_jobs=0`. Tests использовали и затем удалили только `restaurant_m5_round2_test`; development rows не изменялись.
- M5 остается **IN PROGRESS** до manual Telegram round 3. Durable outbox/orders/Calendar/M6 не реализованы.

## M5.2-A1 — защита активного заказа

**Статус:** IMPLEMENTED / AUTOMATED PASS / OWNER ACCEPTANCE PENDING.

- Destructive `new_order`, `clear` и `cancel`, включая LLM proposals и deterministic exact commands, при непустом active draft больше не очищают state сразу. В checkpoint сохраняется optional typed `pending_destructive_action` с return stage, а cart, contacts, quote и `draft_revision` остаются без изменений.
- Revision-bound confirmation/decline callbacks проходят existing AgentService/LangGraph replay path. Только актуальное подтверждение выполняет прежнюю mutation; отказ восстанавливает прежнюю stage без изменения draft. Для `new_order` Telegram показывает «Начать новый заказ» / «Оставить текущий»; clear и cancel также имеют отдельные deterministic confirmations.
- Deterministic policy: «Заказ» возвращает clarification; «Хочу оформить заказ» → checkout текущего draft; «Покажи мой заказ» → view cart. ContextBuilder, dialog history и новый LLM contract отложены в M5.2-A2.
- Проверки: targeted **52 PASS**; unit **151 PASS**; full host **151 PASS / 8 external skips**; compile и `git diff --check` PASS. `uv lock --check` NOT RUN на host (`uv` отсутствует в PATH); dependencies/lockfile не менялись. PostgreSQL integration, real Telegram/MCP и Docker NOT RUN: для A1 не требовались и без отдельной test-service конфигурации могли затронуть внешние сервисы/данные.
- Schema, MCP contracts, business tables/config/dependencies не менялись. M5 остаётся **IN PROGRESS**, M6 не начинать.

## M5.2-A1 — correction уникальности destructive confirmation

**Статус:** IMPLEMENTED / AUTOMATED PASS / OWNER ACCEPTANCE PENDING.

- Каждый pending `new_order`, `clear` или `cancel` получает новый 12-character URL-safe `confirmation_id` (72 bits entropy). Он сохраняется в existing optional `pending_destructive_action` и добавляется только к destructive callback payload.
- До mutation проверяются одновременно action allowlist, current stage, `draft_revision` и exact `confirmation_id`. После decline/confirm pending marker очищается; повторный request с той же revision/stage имеет другой ID, поэтому старая кнопка возвращает `stale_callback`.
- Ordinary text в destructive confirmation stage больше не отображается на confirm/decline actions и не может обойти callback validation. Legacy pending state без ID fails safe как stale; checkpoint schema migration не требуется.
- Проверки: targeted **61 PASS**; unit **160 PASS**; full host **160 PASS / 8 external skips**; compile и `git diff --check` PASS. PostgreSQL/external integrations NOT RUN без test-only URLs; working DB/services не менялись. Host `uv lock --check` NOT RUN (`uv` отсутствует), dependency files не менялись.
- M5.2-A2/M6 не начинались; M5 остаётся IN PROGRESS до manual owner acceptance.

## M5.2-A2 — read-only gap analysis

**Статус:** ANALYSIS COMPLETE / IMPLEMENTATION NOT STARTED.

- Git baseline: `main` / `db0fbca3cd86e9e3a0a0c16c6e5279b9430271a4`, local tracking ref `origin/main` совпадает с HEAD. До отчетности tracked working tree был чистым; `docs/M5_2_DESIGN_HANDOFF.md` найден как пользовательский untracked-файл и не редактировался.
- Код подтверждает отсутствие `ContextBuilder`, bounded dialog history, typed `action/clarify/unsupported` outcome и generic `pending_clarification`. Checkpoint хранит последнее raw `user_message`, order state и replay responses, но не semantic exchanges/callback meanings.
- A1 по коду и unit tests подтвержден: destructive barrier для `new_order/clear/cancel`, unique 12-char session, stage/revision/session validation, fail-safe legacy callback, no text confirmation, decline без business mutation и replay exactly once.
- Подтвержден A2 gap: при `collecting_name` фраза «Покажи салаты» проходит существующий name validator; referent «этого блюда», retrospective statement и previous-order query не имеют typed context. FAQ interleaving покрывается только узким heuristic.
- Рекомендованы pure allowlist `ContextBuilder`, максимум 10 typed semantic events / 5 exchanges без raw text/PII, separate LLM action allowlist, discriminated outcome union и отдельный session-bound `PendingClarification`. Existing `PendingBatch` остается atomic; A1 destructive pending имеет высший приоритет.
- A2 рекомендуется разделить на два increments: (1) contracts/context/history/typed extractor; (2) clarification и mandatory contextual scenarios. A2 не вводит `ui_view`, CatalogController или A4 `summary_session`, но сохраняет их независимость от `draft_revision`.
- Privacy blocker для решения владельца: validated contacts уже не передаются extractor, однако arbitrary current raw message может само содержать PII; regex не дает гарантии. Рекомендуется no-LLM на contact stages и fail-closed gate для obvious PII, с явным согласованием остаточного риска.
- Проверки этого задания: targeted unit 68 PASS; all unit 160 PASS; `git diff --check` до отчетности PASS. PostgreSQL/MCP/Qdrant/Docker/live OpenAI/Telegram NOT RUN; runtime data не читались и не изменялись.
- Полный gap/contract/file/test plan: `history/025_M5_2_A2_analysis_report.md`. A2/A3/A4/A5/M6/M7 не реализовывались; M5 остается IN PROGRESS.

## M5.2-A2.1 — Contextual Intent Foundation

**Статус:** IMPLEMENTED / TESTED / OWNER ACCEPTANCE PENDING.

- Добавлен pure `ContextBuilder`, принимающий explicit projection вместо full state. `OrderContext` содержит stage/expected input, cart counts, current LLM action allowlist, typed history, trusted public dish label и только confirmed facts/counts; contacts, UUID/IDs, callback/session data, quote/snapshot bodies и replay responses исключены.
- OpenAI boundary заменен на strict discriminated `ActionOutcome | ClarifyOutcome | UnsupportedOutcome`; LLM-visible actions отделены от confirm/edit/callback-only transitions. Validated action адаптируется в existing `OrderIntentProposal`, deterministic `OrderDialog` остается владельцем mutation/validation.
- Contact stages не вызывают contextual LLM. Deterministic category/question guards выполняются до contact validation; «Покажи салаты» больше не сохраняется как имя. FAQ-вопрос сохраняет checkout state. Obvious phone/email/token/UUID/private-key patterns fail closed; regex не объявляется абсолютной PII protection.
- Checkpoint получил optional bounded semantic history: максимум 10 FIFO events без raw text/PII/IDs, callback meaning без payload, `last_action` и trusted MCP public dish label. Event сохраняется terminal graph update вместе с replay/mutation; duplicate update его не дублирует. Новый заказ очищает прежний transient context.
- A1 session/stale/text-bypass, per-thread lock, replay, atomic pending batch, cart/MCP/pricing, immutable confirmed snapshots и no-business-row invariants сохранены. Schema, migrations, dependencies и Telegram callback protocol не менялись.
- Проверки: compile PASS; new A2.1 unit 12 PASS; all unit 172 PASS; full host 172 PASS / 8 external SKIP; changed-file Ruff PASS; `git diff --check` PASS. Global Ruff обнаружил только два pre-existing unrelated unused imports в неизмененных файлах. Test-only PostgreSQL/MCP/Qdrant URLs отсутствуют; integrations SKIPPED. Live OpenAI/Telegram NOT RUN по заданию.
- Persistent clarification/session, previous-order/referent resolution, A3 UI, A4 summary session, A5 images и M6 не реализовывались. Полный отчет: `history/026_M5_2_A2_1_report.md`.

## M5.2-A2.1 — подготовка Live E2E

**Статус:** BLOCKED FOR SAFE STARTUP / OFFLINE PRECHECK PASS / LIVE NOT VERIFIED.

- Baseline сохранен: `main`, HEAD и local `origin/main` = `db0fbca3cd86e9e3a0a0c16c6e5279b9430271a4`; существующие A2.1 и owner-provided изменения не редактировались и не удалялись. Commit/push не выполнялись.
- Текущий runtime по архитектуре запускается как один `backend` (`uvicorn app.main:app`): при `TELEGRAM_ENABLED=true` он открывает official PostgreSQL saver, собирает LangGraph/OrderDialog, запускает Telegram long polling; MCP menu server создается дочерним stdio process по запросу. PostgreSQL и Qdrant — Compose dependencies.
- `.env` проходит `Settings` validation; Telegram, FAQ, OpenAI, HMAC, PostgreSQL и Qdrant параметры присутствуют. Значения секретов не выводились. Обнаружено, что `.env` имеет permissions `0664`; перед live запуском рекомендуется ограничить доступ до owner-only.
- Безопасного отдельного E2E окружения нет: `TEST_DATABASE_URL`, `TEST_CHECKPOINT_DATABASE_URL`, `TEST_MCP_DATABASE_URL`, `TEST_QDRANT_URL` отсутствуют; configured PostgreSQL имеет non-test database name. Рабочие БД/Qdrant и runtime business data не читались и не изменялись.
- Docker/Compose precheck BLOCKED: все обращения к Docker CLI завершаются локальным `snap-confine` capability error (`cap_dac_override`). Поэтому `docker compose config --quiet`, `ps`, build и startup smoke фактически не выполнены.
- Installed Python/runtime dependencies найдены в `.venv`; `uv` отсутствует в PATH, а `pip check` недоступен, потому что в project venv нет module `pip`. A2.1 offline checks PASS: strict Pydantic schema generated, discriminated outcome присутствует, LangChain strict `json_schema` binding создается без network call; 12 context tests и 46 dialog/replay tests PASS.
- Реальный OpenAI structured-output call, Telegram polling/chat, PostgreSQL checkpoint, MCP stdio, Qdrant и health endpoints NOT VERIFIED: запуск был намеренно пропущен из-за отсутствия подтвержденной test-only isolation и неработающего Docker CLI.
- До ручного E2E нужны: исправный Docker/Compose, отдельный Compose project/volumes и test-only `.env`, отдельная test database/configuration, проверка отсутствия второго poller для Telegram bot и явное разрешение на реальный OpenAI API call. Полный runbook и сценарии: `history/027_M5_2_A2_1_live_e2e_preparation_report.md`.

## M5.2-A2.1 — диагностика маршрутизации сообщения

- В обычных стадиях retrospective-фраза доходит до contextual extractor; в `collecting_*` heuristic `?` + буква отправляет ее в FAQ до extractor.
- Предыдущий ответ на точное «Заказ» не согласуется с contact stage при одном checkpoint: там `unknown` proposal передается в contact capture. Реальный live route без `order_stage`/`intent`/`error_code` не установлен.
- Fake extractor: `idle` и `awaiting_confirmation` + valid `view_cart` → order/view_cart; `collecting_name` → FAQ без extractor. `view_cart` разрешен allowlist и не отклоняется adapter/dialog.
- Один fallback используется FAQ, unknown и agent-error paths. Гипотезы: LLM→FAQ+FAQ fallback; extractor unsupported/error→unknown fallback; иной state/thread/code; infrastructure failure.
- Fresh offline: 56 targeted unit PASS через system Python; project venv interpreter broken. Application code/tests/schema/dependencies не менялись. Отчет: `history/028_M5_2_A2_1_message_routing_diagnostics_report.md`.
- Future fix только после approval: узкий cart-aware deterministic retrospective `view_cart` guard и regression sequence. A1/A2.1 contracts остаются без изменений; commit/push не выполнялись.

## M5.2-A2.1 — точечная live-диагностика

- Старый запрос не восстанавливается: project log files отсутствуют; Docker stdout недоступен из-за host `snap-confine/cap_dac_override`; прежние records не содержали outcome/final route и безопасной корреляции.
- Установлена временная минимальная structured диагностика без текста/PII/IDs/secrets: `llm_called`, enum-like `llm_result`, exception-class `llm_error`, `final_route`, bounded `fallback_reason`.
- Бизнес-логика не менялась. Instrumentation находится только в `intent.safe_extract`, `OrderDialog.classify`, graph FAQ/unknown nodes и formatter allowlist.
- Checks: compile PASS; routing/context/dialog/graph targeted 65 PASS; `git diff --check` PASS. Logging suite NOT RUN на host Python 3.10 из-за existing `datetime.UTC`; project Python 3.12 symlink broken.
- Нужен один Telegram retry после backend restart. До свежих records причина и minimal fix не установлены; functional fix запрещен. Отчет: `history/029_M5_2_A2_1_targeted_live_diagnostics_report.md`.

## M5.2-A2.1 — `OpenAIInvalidRequestError`

- Live tuple подтвердил: LLM вызвана, `OpenAIInvalidRequestError` возник до structured outcome, adapter fail-closed дал `unknown`, затем `unsupported_message` fallback.
- Boundary: `gpt-4.1-mini`, default Chat Completions `/v1/chat/completions`, `temperature=0`, `max_retries=1`, `ContextualIntentResult`, `method=json_schema`, `strict=true`; locked `langchain-openai/openai/core` = `1.8.0/3.52.0/1.8.1`.
- Static strict schema имеет required/all fields и `additionalProperties=false`; конкретная API rejection reason из прежнего type-only record не определяется.
- Временно добавлены безопасные exception fields: HTTP status и allowlisted API code/type/param. Message/body/request/response/request ID не логируются.
- Checks: compile PASS; 65 targeted PASS; safe-field synthetic PASS; diff PASS. Требуется один rebuild/retry и только record `Order intent extraction failed`. Отчет: `history/030_M5_2_A2_1_openai_invalid_request_diagnostics_report.md`.
- Prompt/routing/business logic не менялись; functional fix и commit/push не выполнялись.

## M5.2-A2.1 — Structured Outputs compatibility fix

- Фактическая schema извлечена из bound `response_format` и SDK `type_to_response_format_param`, а не только `model_json_schema()`. Old on-wire domain union содержал `oneOf`, `discriminator`, defaults и unsupported length/item/range constraints; live API отклонял `response_format` HTTP 400.
- Добавлен flat API-only `ApiContextualIntentResult`/`ApiProposedItem` без domain constraints. Все properties required, objects forbid extras; nullable fields используют `anyOf`+`null`.
- После API parse DTO явно преобразуется в прежние `ActionOutcome/ClarifyOutcome/UnsupportedOutcome`; existing length/count/range/action validators, allowlist, PII guards и fail-closed behavior сохранены.
- `gpt-4.1-mini`, Chat Completions, `method=json_schema`, `strict=true`, prompt/routing/FAQ/MCP/cart/confirmation не изменены.
- Regression берет schema из real binding/SDK path, рекурсивно запрещает incompatible keywords и требует strict object shape. Targeted 67 PASS; context 14 PASS; changed-file Ruff/compile/diff PASS.
- Full host unit collection BLOCKED существующим broken Python environment (Python 3.10/missing packages; project 3.12 symlink missing). Live retry pending. Отчет: `history/031_M5_2_A2_1_structured_outputs_compatibility_fix_report.md`. Commit/push не выполнялись.

## M5.2-A2.1 — точечная диагностика `ValidationError`

- Live item-action завершился Pydantic `ValidationError` внутри extractor до domain outcome; old type-only record не показывает API parse vs DTO→domain rule.
- Synthetic `set_quantity`: quantity 2 PASS; null → `loc=[]/value_error` (`set_quantity requires quantity`); 21 → `loc=[items,0,quantity]/less_than_equal`. Общей contract incompatibility для valid quantity нет.
- Временно логируется только до 8 safe `{loc,type}` из `ValidationError.errors(include_input=False, include_context=False, include_url=False)`; input/ctx/message/payload/PII исключены.
- Targeted 67 PASS; Ruff/compile/diff PASS. Нужен один rebuild/retry и только `Order intent extraction failed` record. До loc/type functional fix не выполнялся.
- Полный отчет: `history/032_M5_2_A2_1_validation_error_diagnostics_report.md`; routing/FAQ/MCP/cart/confirmations не менялись, commit/push не выполнялись.

## M5.2-A2.1 — bounded domain-validation recovery

- Root `ValidationError` внутри extractor наиболее согласуется с model-level domain rejection, но старый run не имел pre-domain marker, поэтому exact parse/conversion stage и payload не доказаны. Возможные fixed rules перечислены и теперь безопасно диагностируются до validation; конкретный live rule остается hypothesis до повторного теста.
- Shared `action_validation_rule()` используется domain validator и diagnostics. Logs содержат только kind/action enums, item count, aggregate quantity flags и fixed rule code; payload/user text/names/PII отсутствуют.
- Ровно один LLM retry разрешен только после parsed API DTO для missing items, invalid single-item count, missing set quantity или missing search selector. Feedback содержит только fixed rule; invalid payload не отправляется. Все domain/PII/stage allowlist checks повторяются.
- API/network/schema errors, bounds и прочие нарушения не retry; second failure fail closed; max 2 calls. До valid result нет MCP/cart side effects. Replay guard unchanged.
- Tests: context 22 PASS; affected routing/order/replay 77 PASS; expanded agent/order set 95 PASS; Ruff/compile/diff PASS. Full host suite blocked existing Python environment. Live pending; Docker CLI locally blocked.
- Report: `history/033_M5_2_A2_1_validation_recovery_report.md`. No schema/dependency/FAQ/MCP/A1 changes; commit/push not performed.

## M5.2-A2.1 — DTO normalization и dev debug JSON

- Live root cause подтвержден: valid `add` item/quantity был отклонен только из-за extra selector fields (`selectors_not_allowed_for_action`). Adapter теперь выбирает поля по action; harmless irrelevant fields не попадают в domain payload и не вызывают retry.
- Item actions сохраняют items/quantity и drop selectors; search/browse сохраняют selectors и drop items; parameterless actions drop both. Unknown action/fields, contradictory variant fields, missing mandatory data, bounds, stage allowlist и PII guards остаются fail closed.
- Raw DTO проходит PII check до normalization. LLM schema descriptions/prompt фиксируют neutral fields и add increment vs set final quantity. Model/json_schema/strict unchanged.
- `LLM_DEBUG_RESPONSE_JSON=false` default; effective only for development/dev/local. Enabled logs parsed redacted DTO before normalization per attempt, max 4000 chars; arbitrary strings/PII/secrets/prompts/raw response не логируются. Production forced off.
- Tests: context 31 PASS; expanded affected 113 PASS; Ruff/compile/diff PASS. Full host suite blocked existing Python environment. Live acceptance pending.
- Report: `history/034_M5_2_A2_1_dto_normalization_debug_report.md`. No routing/FAQ/MCP/cart/DB/A1/dependency changes; no commit/push.

## M5.2-A2.2 — multi-action planning и atomic candidate cart

- Strict API DTO сохраняет single `kind=action` и добавляет flat `kind=actions` с required ordered `operations`. API schema не содержит discriminated union; model `gpt-4.1-mini`, `method=json_schema`, `strict=true` сохранены. Domain plan допускает 2–8 операций только `add`, `set_quantity`, `decrement`, `remove`.
- Adapter повторно валидирует каждую operation, stage allowlist и PII. Existing one-retry policy применяется только к тем же fixed repairable domain rules; bounds/API/network failures не retry. Неиспользуемые root single fields для `actions` обязаны быть neutral.
- `OrderDialog` сначала разрешает весь plan через существующий read-only menu/MCP path. Unknown/ambiguous/unavailable dish, conflict или cart bounds возвращают order-specific clarification и не меняют cart. Ambiguous choice сохраняет typed pending plan и продолжает resolution без ранней mutation.
- После полной validation операции применяются по порядку к локальной candidate cart. Cross-operation повтор одной resolved dish отклоняется как конфликт; повтор items внутри одного `add` остается deterministic aggregation. Успех возвращает один terminal cart update и одну revision invalidation; replay не повторяет batch.
- Failure-injection official saver semantics: при сбое final checkpoint state может восстановиться old либо из целого terminal pending write; промежуточного per-operation cart нет. Гарантия обязательного rollback к old при любой saver error требует отдельного изменения transaction architecture и не реализована.
- Проверки: A2.2/affected targeted **89 PASS**; доступный host unit subset **161 PASS**; OpenAI bound schema regression, PII/debug, replay и persistence fault injection входят в эти runs. Full `python3 -m pytest -q` **FAIL during collection**: system Python 3.10 не имеет `psycopg`, `gspread`, MCP/Postgres packages и `datetime.UTC`/`typing.Self`; project Python 3.12 venv ранее сломан. Docker Compose **NOT RUN**, `snap-confine` блокирует CLI (`cap_dac_override`). Ruff check/format, compile и diff check PASS. Live OpenAI/Telegram NOT RUN.
- Следующий шаг: rebuild backend после исправления Docker/venv и один manual Telegram сценарий с двумя `set_quantity` и фразой «не трогай» для третьего блюда. M5 остается IN PROGRESS; M6/commit/push не выполнялись.

## M5.2-A2.2 — quantity validation error handling

- Live root cause подтвержден кодом и diagnostic tuple: API DTO принимает unconstrained integer, `_api_result_validation_facts()` корректно определял `quantity_out_of_range`, но `api_result_to_outcome()` продолжал создавать domain item. `ProposedItem.le=20` выбрасывал `ValidationError`; generic extractor handler создавал unknown proposal без clarification, поэтому graph выбирал `final_route=unknown` и FAQ fallback.
- Добавлен backend-only typed `ValidationOutcome(validation_rule=quantity_out_of_range)`. Он создается только для явно превышенного max после output PII guard, до Pydantic item construction; domain `ge=1/le=20` сохранен. Adapter возвращает fixed order clarification: «Количество одного блюда не может превышать 20 порций. Корзина не изменена. Укажите допустимое количество».
- Single и multi overflow маршрутизируются в `order`; dialog не получает mutation proposal и не вызывает MCP/cart helpers. Overflow не retry. Quantity 20 валиден, 21/25 отклоняются. Quantity ниже minimum и unrelated `ValidationError` не считаются max-overflow и сохраняют прежний generic fail-closed behavior.
- Tests: affected targeted **94 PASS**; available host unit subset **166 PASS**; Ruff/format/compile/diff PASS. Full locked-runtime/Docker/live rerun ограничен прежней host environment проблемой. PostgreSQL schema, dependencies, FAQ, MCP, OpenAI model, prompt и routing rules не менялись.
- Следующий шаг: rebuild backend и повторить один live Telegram запрос из acceptance test 14. M5 остается IN PROGRESS; commit/push не выполнялись. Report/snapshot: `history/036_M5_2_A2_2_quantity_validation_report.md` / `history/036_M5_2_A2_2_quantity_validation_snapshot.zip`.

## M5.2-A2.2 — live acceptance closure и A2 gap review

Владелец подтвердил следующие Telegram результаты; дополнительные свойства этим проверкам не приписываются:

- **Test 10 PASS:** два `set_quantity` в одном сообщении; подтвержденная итоговая корзина — 48,50 EUR.
- **Test 11 PASS:** `add + remove + add` с неизвестной пиццей Маргарита; корзина не изменилась.
- **Test 12 PASS:** `remove + add + set_quantity` с неизменяемым лимонадом; подтвержденная итоговая корзина — 96,00 EUR.
- **Test 13 PASS по ответу бота:** конфликт двух операций над лососем был безопасно отклонен. Отдельная повторная проверка корзины владельцем не выполнялась, поэтому неизменность cart в этом live test не заявляется.
- **Test 14 PASS после quantity fix:** превышение 20 порций получило order-specific validation response; корзина не изменилась.

Итог: **M5.2-A2.2 LIVE ACCEPTED**. Quantity validation closure также принят. M5 в целом остается **IN PROGRESS**, поскольку design scope A2 выполнен не полностью, а A3/A4/A5 не начинались. M6 не начинался.

### Полнота A2 относительно `M5_2_DESIGN_HANDOFF.md`

| Пункт | Статус | Подтверждение и пробел |
|---|---|---|
| `pending_clarification` и продолжение | **NOT IMPLEMENTED** | `ClarifyOutcome` немедленно адаптируется в transient `OrderIntentProposal(action=unknown, clarification=...)`. В `AgentState`/contracts нет generic pending clarification/session/allowed resolutions; следующий ответ не разрешается deterministic с сохраненным clarification. Existing `PendingBatch` относится только к dish disambiguation и не закрывает semantic clarification. |
| Ссылка на ранее упомянутое блюдо | **PARTIAL** | State/context сохраняют bounded `last_referenced_dish_name`, semantic history и очищают referent при new order; dialog обновляет label после trusted dish resolution. Нет server-side `last_referenced_dish_id`, отдельного referent resolver и regression для «этого блюда»/allergens after reference; корректность пока зависит от повторной интерпретации public label LLM. |
| Вопрос о предыдущем заказе | **PARTIAL** | `OrderContext` передает только `has_confirmed_snapshot`/bounded count, а confirmed snapshot остается immutable. Но в `LlmAction`/dialog нет typed previous-order query/status action и нет truthful response/test для «Что с предыдущим заказом?». M5 не может сообщать business/Calendar/delivery status. |
| Контекст checkout | **PARTIAL** | `expected_input`, stage-specific allowlist, deterministic contact guards и sequential first-missing-field flow реализованы; уже введенные contacts сохраняются при menu/view/FAQ responses. Нет `checkout_suspended`, `ui_view`/navigation return context и автоматического возврата к ожидаемому полю после будущего каталога — это dependency A3/A4. |
| Состояние при FAQ/order switching | **IMPLEMENTED** в текущем text flow | `test_faq_during_checkout_preserves_order_state` подтверждает сохранение stage/cart/contacts; FAQ graph update меняет response/history, не draft. Contact-stage FAQ/navigation guards не сохраняют вопрос как contact. Catalog/summary session switching из design A3/A4 сюда не включается и еще не реализован. |
| Семантика `expected_input` | **PARTIAL** | Pure `expected_input_for_stage()` покрывает все текущие `OrderStage`, значение входит в bounded `OrderContext`; contact stages используют deterministic bypass. Оно полностью выводится только из `order_stage` и не моделирует pending clarification, `ui_view`, checkout suspension или summary session, поэтому не достаточно для полного design state priority. |

### Рекомендуемый следующий инкремент

Перед A3 рекомендуется отдельный **M5.2-A2.3 Semantic Continuation Closure**: typed bounded `pending_clarification` с deterministic resolution/reset; server-side dish referent (ID остается backend-only, public label — в LLM context); truthful previous-order query, ограниченный checkpoint facts; regression для «этого блюда», retrospective/previous-order и continuation. Не включать UI catalog, summary session, images или M6.

Обоснование: A3 использует dialog/navigation context и callback-only catalog, а A4 зависит от A3 для checkout suspension и от устойчивой semantic continuation. Переход к A3 сейчас оставит обязательные A2 acceptance scenarios 10–12 из design matrix без реализации и увеличит риск смешения semantic clarification с будущими UI sessions. A4 summary session остается отдельной от A1 `confirmation_id`, `draft_revision` и будущего clarification session.

Риски/зависимости A2.3: backward-compatible optional checkpoint state; bounded/PII-safe choices; stale/reset semantics; отсутствие ложного business order status до M6; referent invalidation при new order/cart/context changes; сохранение A1/replay/allowlist guarantees. Реализация следующего инкремента не начиналась и требует отдельного согласования.

Documentation-only review: application code, tests, dependencies и DB schema не менялись; automated tests **NOT RUN** как не требуемые для docs-only изменения. `git diff --check` PASS. Report/snapshot: `history/037_M5_2_A2_2_acceptance_closure_report.md` / `history/037_M5_2_A2_2_acceptance_closure_snapshot.zip`.

## M5.2-A2.3 — Semantic Continuation Closure

**Статус:** IMPLEMENTED / TARGETED TESTED / LIVE ACCEPTANCE PENDING.

- Добавлен optional typed `PendingClarification`: fixed reason (`order_intent`/`dish_referent`), 1–3 allowlisted choices, return stage и independent 12-character session ID. Состояние JSON-safe и сохраняется existing LangGraph checkpointer; raw message, prompt, PII и unbounded history не сохраняются.
- «Заказ» с непустой корзиной создает persistent clarification. Telegram callback проверяется по current `draft_revision`, session ID и server-side choice; свободный ответ использует deterministic aliases либо narrowed `OrderContext.allowed_actions`. Replay возвращает прежний result, stale callback не продолжает dialog. FAQ/topic switch, cancel и new order инвалидируют pending; A1 destructive stages остаются приоритетными.
- Existing numbered dish ambiguity не дублировалась: `dish_referent` только собирает название, затем передает его в прежний catalog resolver. `last_referenced_dish_id` backend-only, устанавливается после authoritative resolution; LLM получает только public label. «Какие аллергены у этого блюда?» вызывает fresh `get_dish(UUID)`, а без ID создает clarification.
- Добавлен typed `previous_order`. Ответ использует только current/latest archived `ConfirmedOrder`, не выводит contacts и прямо сообщает, что checkpoint snapshot не является размещенным business order; статусы приготовления/доставки до M6 недоступны. При отсутствии snapshot ограничение сообщается честно. Никаких mutations/Calendar/DB rows.
- `expected_input=clarification_choice` при active pending; allowlist сужается до saved choices. Старые checkpoints без optional keys продолжают использовать stage-derived semantics.
- Проверки: changed-file Ruff PASS; affected dialog/context/replay/Telegram **118 PASS**; Python compile PASS. Полный suite **FAIL during collection** в текущем host environment: system Python 3.10 не поддерживает project Python 3.12 APIs и не имеет части dependencies; project `.venv` ссылается на отсутствующий `/tmp/restaurant_uv_python/...`. Docker/integration/live Telegram NOT RUN. Global Ruff отдельно видит pre-existing unrelated unused `UniqueConstraint` в user-owned `app/db/models.py`.
- M5 остается **IN PROGRESS**, M6 не начинался. Следующий шаг — один bounded live Telegram acceptance pass A2.3; затем отдельное согласование A3. Commit/push не выполнялись.

## M5.2-A2.3 — Deterministic Checkout & PII Isolation analysis

**Статус:** ANALYSIS COMPLETE / IMPLEMENTATION NOT STARTED / OWNER PLAN APPROVAL PENDING.

- Live root cause подтверждается текущим кодом. В `collecting_name` строка «Продолжим оформление заказа» проходит `_validate_name()`, потому что состоит из Unicode letters/spaces и имеет допустимую длину. После перехода к `collecting_phone` вопрос с `?` проходит `_looks_like_faq()` и route `faq`; FAQ retrieval отправляет raw question в embeddings, а при найденном context — в FAQ ChatOpenAI. Следующая фраза детерминированно отклоняется phone validator. Поэтому summary сохраняет ранее принятую фразу как recipient.
- Contextual order extractor уже обходится для обычного contact value, phone/time validation deterministic, edit flow и explicit summary confirmation существуют. Но deterministic/exact actions, contact navigation и FAQ guard выполняются до contact capture, поэтому полной checkout isolation сейчас нет.
- `ContextBuilder` не принимает contacts, raw checkpoint, response/replay cache или confirmed snapshot bodies; semantic history хранит только typed `contact_input`. После следующего normal message старый contact text не попадает в order LLM context. Однако official checkpoints сохраняют `user_message`, `contacts`, summary `response` и replay responses; это разрешенное state storage, но отдельный retention risk. Central redactor маскирует secrets, а не произвольную PII, поэтому защита logs должна доказываться отсутствием PII-valued log fields.
- Согласованный minimal plan: ранний contact-stage gate до deterministic/FAQ/pending logic; defensive empty LLM allowlist для contact stages; отдельный callback-only `cancel_checkout`; optional 12-character checkout session token с revision/stage/session validation; cart preservation + full unconfirmed contacts/quote clear; сохранение existing edit/summary/A1/A2.2 behavior.
- Предлагаемые validators: Unicode NFC name с letters/combining marks и ограниченными separators, 2–100 chars, без digits/control/emoji; existing phone normalization и 7–15 digits сохранить; address NFC 5–300 chars, минимум одна Unicode letter, allowlisted punctuation, полный запрет control/format chars. Никакой validator не проверяет реальность имени/адреса.
- Конфликт документации: прежние FAQ/navigation-in-checkout требования в architecture/design/ADR-021 и tests должны быть явно superseded ADR-024 при implementation. A3/A4/A5/M6, schema, MCP и dependencies не требуются.
- Read-only evidence: focused existing tests **2 PASS** и synthetic validator probe подтвердил `name_phrase_accepted=true`, `phone_text_rejected=true`, `address_controls_currently_collapsed=true`. Application code/tests не менялись. `git diff --check` выполняется после отчетности.
- Полный план и PII audit: `history/039_M5_2_A2_3_deterministic_checkout_analysis_report.md`. Следующий шаг только после approval — реализация минимального checkout gate/session/callback и regressions. Commit/push не выполнялись.

## M5.2-A2.3 — Deterministic Checkout & PII Isolation implementation

**Статус:** **ACCEPTED (LIVE acceptance)**. Дата приемки: **2026-11-19**.

- `OrderDialog.classify()` теперь обрабатывает callback первым, затем немедленно направляет любой ordinary text на восьми initial/edit contact stages в deterministic field handler. FAQ heuristics/retrieval/embeddings, contextual extractor, semantic pending continuation и text-команды не вызываются. `OrderContext.allowed_actions` на contact stages пуст.
- Новый checkout один раз показывает согласованное предупреждение и вопрос «Как вас зовут?». При следующих полях и при edit warning не повторяется. Name/address используют Unicode NFC и allowlisted categories/punctuation; phone принимает optional leading `+` и 7–15 ASCII digits, control characters отклоняются; time flow не изменен.
- Добавлен callback-only `cancel_checkout` на всех contact stages. Он сохраняет cart, очищает unconfirmed contacts/quote/pending clarification/checkout session, возвращает `idle` и фиксированный ответ. A1 destructive cancel/confirmation и cart semantics не изменены.
- Optional 12-character `checkout_session_id` хранится в existing JSON-safe checkpoint state. Time/cancel callbacks проверяются по action, current stage, `draft_revision` и session. Старые/wrong-session/old-stage buttons fail safe; replay идет через existing processed-update guard; checkpoint restart с active session покрыт regression.
- PII boundary подтверждена spies: contact text не вызывает extractor/FAQ; после cancel subsequent LLM получает только новое сообщение и allowlisted `OrderContext` без name/phone/address; semantic history содержит только `contact_input`; synthetic sentinel values отсутствуют в diagnostic logs. Необходимые contacts и raw historical turns по-прежнему могут находиться в official checkpoint versions.
- Отложенная задача: определить retention/pruning и безопасное удаление PII из исторических checkpoint versions. Текущая очистка state не удаляет старые versions; в A2.3 это намеренно не реализовано.
- Automated verification реализации: changed-file Ruff **PASS**; targeted dialog/context/replay/Telegram unit/regression **166 PASS**; `compileall` **PASS**. Полный test suite в среде Codex не выполнялся из-за Python 3.10 вместо project 3.12 и отсутствующих project dependencies.
- Owner-confirmed LIVE acceptance: name/phone/address validation **PASS**; deterministic checkout text handling **PASS**; pre-checkout notice **PASS**; summary и name edit **PASS**; checkout cancellation с сохранением cart **PASS**; повторный checkout после cancellation **PASS**; stale callback protection **PASS**; restart recovery **PASS**; cancel callback после recovery **PASS**. В диагностических логах 29 записей: во всех `llm_called=false`, `final_route=order`.
- Границы подтверждения: cancellation непосредственно из contact edit mode отдельно не проверялась. Наблюдение диагностических логов не доказывает отсутствие любых внешних вызовов. Retention/удаление PII из historical PostgreSQL checkpoint versions остается отдельной production-задачей.
- DB schema/migrations, MCP contracts, OpenAI model/schema, dependencies, LangGraph topology, FAQ business logic и cart bounds не менялись. M5 остается **IN PROGRESS**; A3/A4/A5/M6 не начаты. A2.3 закрыт; следующий шаг — отдельное планирование следующего инкремента без автоматического начала реализации. Commit/push не выполнялись.

## M5.2-A3.1 — Read-only MCP Catalog

**Closure 2026-11-20:** владелец принял `list_categories`, `browse_menu`, `inspect_cart` с сохранением существующих MCP tools. D04 исправил protocol fake/test; D05 требует обязательную непустую `browse_menu.category` на MCP boundary. Ранее выполнены: targeted MenuService/client/protocol **20 PASS**, real PostgreSQL stdio **1 PASS**, full unit **270 PASS** (включая OrderDialog **98 PASS** и targeted tests), Ruff lint и scoped format девяти Python-файлов **PASS**, compileall/lock/diff **PASS**. Тесты в closure не повторялись.

- **R-A3.1-01 — ACCEPTED AS TECHNICAL DEBT:** общий Ruff format check остается FAIL на 16 файлах вне A3.1, существовавших на baseline `0213923`; девять Python-файлов A3.1 проходят scoped check.
- **R-A3.1-02 — ACCEPTED RESIDUAL VERIFICATION RISK:** full regression suite не запускался; перечисленные unit и real PostgreSQL результаты не означают полный regression PASS.
- **R-A3.1-03 — ACCEPTED WITH FOLLOW-UP BEFORE MERGE/DEPLOYMENT, IF APPLICABLE:** локальный обязательный CI format gate не найден, внешние CI/branch protection неизвестны; общий check может завершиться FAIL.

**Статус:** **IMPLEMENTED / TARGETED TESTED / OWNER ACCEPTANCE NOT RUN**. Дата реализации: **2026-11-20**.

- Добавлены typed read-only MCP tools `list_categories`, `browse_menu`, `inspect_cart` во всех существующих слоях: contracts → PostgreSQL repository → `MenuService` → MCP server/client.
- `list_categories` возвращает только категории с available dishes, `id=name`, current count и stable alphabetical ordering. `browse_menu` фильтрует unavailable, использует SQL `offset/limit+1`, stable `lower(name), UUID`, default 5 и max 20; пустая/отсутствующая категория дает пустую страницу.
- `inspect_cart` не читает state и не выполняет mutation. Один `get_many` сохраняет входной порядок; known unavailable сохраняет current name/price/line total, missing сохраняет ID/quantity с null price fields; available subtotal исключает оба вида unavailable. Bounds 20 lines, quantity 1–20 after aggregation и total 100 сохранены; арифметика integer minor units, EUR.
- Публичное поведение `search_menu`, `get_dish`, `calculate_cart` не менялось. `OrderDialog`, `AgentState`, LangGraph, Telegram, checkout, confirmed snapshots, migrations/schema и dependencies не изменялись. A3.2+ не начинались.
- Проверки: changed-scope Ruff check/format **PASS**; `git diff --check` **PASS**; `PYTHONPATH=. pytest -q tests/unit/test_menu_service.py` — **13 PASS**; compileall — **PASS**. MCP client/protocol и PostgreSQL integration команды **FAIL during collection** по причине среды: system Python 3.10 не соответствует project Python 3.12 (`typing.Self`) и не имеет MCP dependencies; project venv указывает на отсутствующий `/tmp/.../python3.12`. Тело test-only PostgreSQL integration **NOT RUN**. Docker **NOT RUN**: CLI блокируется `snap-confine`/missing capability. Owner acceptance не заявляется.
- Следующий шаг: восстановить locked Python 3.12 либо test-only Docker runtime и выполнить MCP client/protocol + `TEST_MCP_DATABASE_URL` integration; затем отдельно согласовать A3.2. M5 остается **IN PROGRESS**, M6 не начинался, commit/push не выполнялись.

## M5.2-A3.1 — Environment recovery verification

**Статус:** **PARTIALLY VERIFIED / OWNER ACCEPTANCE NOT RUN**. Дата проверки: **2026-11-20**.

- Test-only CPython 3.12.12 и 99 frozen packages из `uv.lock`, включая `mcp==2.0.0`, восстановлены в `/tmp`; сломанная project `.venv` не изменялась. Docker остается недоступен из-за `snap-confine`, но для integration поднят отдельный PostgreSQL 17 cluster с `C.UTF-8`, Unix socket и синтетической БД `restaurant_a3_test`.
- MCP client **PASS: 4**, MenuService **PASS: 13**, OrderDialog **PASS: 98**, real MCP stdio/PostgreSQL integration **PASS: 1**. Full unit: **269 PASS / 1 FAIL**. Ruff check/format, compileall, `uv lock --check` и `git diff --check` — **PASS**.
- Единственный FAIL: protocol test ожидает пустой результат для whitespace category, но `FakeMenuService` считает raw whitespace truthy. Production path передает значение в `MenuService`, где оно нормализуется в `None`; real PostgreSQL integration подтверждает пустую страницу. Классификация: **TEST DEFECT, LOW**; application defect не подтвержден, тест в этом задании не исправлялся.
- `browse_menu.category` в DTO/discovery optional; отсутствие, `""` и whitespace нормализуются в `None` и возвращают пустую страницу, unknown category также возвращает пустую страницу. Выдачи всех категорий нет. Это fail-closed **CONTRACT DEVIATION, LOW** относительно формулировки category-specific browse; рекомендуется отдельно согласовать required schema перед owner acceptance.
- A3.1 не переводился в ACCEPTED. Рекомендуемый следующий шаг: отдельным разрешением исправить protocol test double и согласовать required/optional semantics `browse_menu.category`, затем повторить protocol suite. Отчет: `history/044_M5_2_A3_1_environment_recovery_verification_report.md`.

## M5.2-A3.4 — Persistent MCP Session

**Статус:** **IMPLEMENTED / READY FOR OWNER REVIEW**, не ACCEPTED. Дата: 2026-11-23.

- По owner-confirmed LIVE trace прежний per-callback stdio lifecycle занимал 83,9% mutation: startup 1400.14 ms, shutdown 256.11 ms. Реализован application-scoped `PersistentMenuMcpManager`: один child запускается после checkpoint readiness и до Telegram polling, переиспользуется catalog runtime и всеми `OrderDialog` paths, закрывается после остановки polling.
- Доступ к одной MCP session сериализован manager lock. Same-thread application lock, authoritative PostgreSQL reads, revision/quote/replay/Telegram acknowledgement semantics сохранены. Lock не удерживается во время Telegram delivery или LLM вызова; pool не добавлялся.
- Timeout, protocol/broken-pipe failure и cancellation инвалидируют session. Операция с unknown outcome не повторяется; single-flight replacement создаётся только для следующего lease. Startup failure блокирует polling, shutdown ждёт active lease.
- Observability: process startup/shutdown вынесены из callback timing; безопасно логируются reuse, recovery count/duration, acquisition wait и per-tool duration без IDs, payload/order data или PII.
- Verification: focused manager/client/app/real-stdio **21 PASS**; affected manager/client/app/catalog/order/real-stdio **134 PASS**; full unit **339 PASS**; отдельный real stdio integration подтверждает один PID для двух leases и process exit. Local metadata-only probe: startup **780.96 ms**, four reused operations **2.18–2.90 ms**, shutdown **237.96 ms**; это не Telegram LIVE и не DB tool benchmark.
- Telegram LIVE, DB-backed stdio integration, commit/push **NOT RUN**. DB schema, dependencies, MCP contracts, MenuService и order business logic не менялись. ADR-029. Report/snapshot: `history/064_M5_2_A3_4_persistent_mcp_session_report.md` / matching ZIP.

## M5.2-A5.1/A5.2 — optional dish media

**Статус 2026-11-24:** **IMPLEMENTED / VERIFICATION INCOMPLETE / OWNER REVIEW REQUIRED**, не ACCEPTED. Baseline остаётся accepted A4 `5346ffa`. Реализованы migration `0003`, detail-only `image_path`, pure `RenderedScreen.media_path`, backward-compatible actual text/photo checkpoint metadata, secure JPEG/PNG resolver, Telegram transition matrix/ack-before-cleanup, read-only Compose mount, Pillow 12.0.0 и отдельный D13 DEV seed. Реальные фотографии отсутствуют; A5.3 LIVE не запускался.

- Targeted A5/unit: **112 PASS**. Full unit: **434 PASS** против baseline 403 (+31).
- Environment-independent persistent MCP integration: первый sandbox run FAIL timeout; обоснованный rerun с разрешённым local stdio child **1 PASS**.
- PostgreSQL/Qdrant integration: **13 SKIP / NOT RUN**, включая migration и DB-backed seed proof, потому что guarded `TEST_*` URLs не настроены; working DB намеренно не использовалась.
- `docker compose config -q` PASS вне snap sandbox; `git diff --check` PASS. Owner A5-L01–A5-L12: NOT RUN.
- Следующий шаг: isolated PostgreSQL verification, подготовка 13 JPEG + 2 PNG, затем отдельная A5.3 Owner LIVE Acceptance. Closure/M6/M7 не начаты.
# M7.3-A3 semantic routing and delivery intent corrections

**Статус:** **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER REAL LLM EVALUATION REQUIRED**, 2026-11-30.

- F05 root cause confirmed: A2 allowed `UnsupportedOutcome(reason=restaurant_information_request)` straight to FAQ and used a second semantic verifier whose unavailable result did not deny FAQ. Replaced with one primary structured `information_domain`; only `restaurant_information` admits FAQ.
- F06 root cause confirmed: the delivery schema/prompt did not distinguish a weekly schedule from availability and had insufficiently explicit required topic guidance. The bounded contract now has `nearest_slot` and `slot_availability` with strict day/time validation; malformed payload remains fail-closed after one D103 repair attempt.
- F07: direct regular-schedule and dated availability answers use current Settings and the existing delivery calculator; a requested slot no longer maps to the list-slots response.
- D107: off-domain → restaurant-scope guidance; FAQ no-answer → employee recommendation; FAQ processing failure → technical fallback. Privacy guard is unchanged.
- Verification: `.venv/bin/pytest -q tests/unit/test_m7_3_a2_intent_corrections.py tests/unit/test_delivery_slots.py tests/unit/test_faq_outcomes.py tests/unit/test_faq_answer.py tests/unit/test_order_dialog.py tests/unit/test_final_live_regression_routing.py` — **188 PASS**; compileall and `git diff --check` — **PASS**. Ruff — **NOT RUN** (`.venv/bin/ruff` absent). Real evaluation attempted but sandbox-restricted provider call gave no completed output; owner command: `.venv/bin/python -m scripts.evaluate_m7_3_a3`.
- No migration, database data, MCP contract, Qdrant, Sheets, Calendar or `.env` changed. F04/QA-03 remain open.
# M7.3-A3.1 semantic classification and evaluation corrections

**Статус:** **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER REAL LLM EVALUATION REQUIRED**, 2026-11-30.

- Owner A3 evaluation recorded 36 PASS / 4 FAIL on `gpt-4.1-mini`: outside-5/7/10 were incorrectly FAQ; delivery-7 (slots tomorrow) was unknown.
- Root causes: primary prompt described restaurant information too broadly as food/restaurant-related; `available_slots` contract rejected `delivery_date` and handler ignored it. Prompt now distinguishes service at this restaurant from cooking/business advice; context contains a restaurant-local fixed clock; dated slot-list requests are validated and calculator-filtered.
- Evaluator now calls production `OrderDialog.classify`, records actual domain/route/action/parameters and provider calls including retry, and fails technical errors rather than treating their `unknown` route as a success.
- Verification: targeted tests and compileall PASS. Real LLM evaluation remains required in an environment with provider access: `.venv/bin/python -m scripts.evaluate_m7_3_a3`.
# M7.3-A3.2 comparative LLM evaluation

Owner A3.1 evaluation: 35 PASS / 8 FAIL / 43 calls. Confirmed evaluator defects: deterministic actions had no semantic call but were incorrectly domain-checked; local delivery time accepted an unnecessary offset; recovery was estimated rather than observed. A3.2 normalizes a delivery wall-clock `time` by removing transport offset without shifting its clock value and adds `--compare-models`. The comparison uses 40 fixed scenarios/model and writes JSON outside Git to `/tmp/m7_3_a3_evaluation_report.json`. Production model remains unchanged. Targeted tests: 141 PASS; real comparison NOT RUN because Codex provider access is restricted. Owner command: `.venv/bin/python -m scripts.evaluate_m7_3_a3 --compare-models gpt-4.1-mini gpt-4.1 gpt-5-mini` (maximum 120 primary calls plus at most 120 recovery calls).
# M7.3-A3.3 final LLM model selection

**Статус:** **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER FINAL REAL LLM EVALUATION REQUIRED**.

- Owner comparison: gpt-4.1-mini 33/41; gpt-4.1 38/41; gpt-5-mini 38/41. The three gpt-4.1/gpt-5-mini failures were all A07 evaluator expectation, not a routing defect: ingredient question routes `restaurant_information → order → dish_info` per existing Menu architecture. Analytical corrected route score is 41/41, not a repeated paid evaluation.
- D110 selects the single project-wide generative model `gpt-4.1`; default and `.env.example` changed accordingly. Existing working `.env` was already `gpt-4.1`; embeddings are unchanged.
- Final ordinary evaluator writes a separate `/tmp/m7_3_a3_final_evaluation_report.json`; historical comparison output remains `/tmp/m7_3_a3_evaluation_report.json`. Owner command: `.venv/bin/python -m scripts.evaluate_m7_3_a3`. Current ordinary matrix has 44 results (including one isolated response check), 38 LLM-routed scenarios and at most 76 structured provider attempts.
- Verification: focused 175 PASS; compileall and diff check PASS. No final real evaluation run from Codex restricted provider environment. F04 remains LIVE NOT RETESTED.
# M7.3-A4 checkout resume recovery correction

**Статус:** **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER LIVE RETEST REQUIRED**.

- Root cause P10-B confirmed in `OrderDialog._resume_checkout`: its complete-contact resume branch called `_prepare_quote` directly. `return_summary` and confirmation already call `_prepare_quote_or_recover_unavailable`; thus resume bypassed `inspect_cart` after `MenuMcpToolError` and the outer handler returned generic technical fallback.
- Corrected one call site to reuse the existing recovery boundary. Confirmed unavailable cart preserves cart/contacts/time, invalidates quote/confirmation authority and enters `editing_cart` with the established named warning. MCP errors without inspection confirmation remain technical failures.
- Regression adds the real resume method path with unavailable and another available item. Focused suite: 157 PASS, 20 pre-existing Telegram test warnings. Compileall/diff check PASS. No LLM evaluation run.
