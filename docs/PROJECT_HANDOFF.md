# Project Handoff — контекст для нового чата

## 115 final owner acceptance handoff

Status: **M1–M7 ACCEPTED / TECHNICAL MVP ACCEPTED / DEVELOPMENT COMPLETE**. On 2026-12-01 the owner approved D121/ADR-056: M7.3, M7 and technical MVP are ACCEPTED. M1–M6 and M7.1/M7.2 remain ACCEPTED. There are no known functional blockers.

Evidence: P14.2 unit **735 PASS, 0 failed/skipped, 20 PTBUserWarning, 6.84s** and P14.4 isolated integration **22 PASS, 0 failed/skipped/warnings, 23.49s** — two separate runs, aggregate **757 PASS**. F01–F07, P12 LIVE-E, UX10 `7/7`, UX05 `7/7`, synchronization `9/9` and UX04 are owner PASS. P13 cleanup and final DEV verification are owner PASS. Final baseline: schema `0004`; menu `15/14 available/1 unavailable`; Orders/Items/Calendar/Unanswered `6/9/6/0`; 15 original photos; 9 active Qdrant FAQ; Sheets FAQ/Menu/Settings `10/15/6`; six PostgreSQL settings; delivery `350/60/30/7/Europe/Madrid`; `gpt-4.1`; Admin enabled; backend `127.0.0.1:8000`; health endpoints `200`.

Do not reopen deferred UX: UX03/D119 is deferred under D120, not implemented/accepted. Preserve UX01, UX08, FEATURE-01/02, QA-35, PTB warnings, checkpoint retention/pruning, free-text PII residual risk, single-instance and absent asynchronous Calendar status notifications as owner-confirmed backlog/limitations. Do not claim checkpoint history is cleaned, do not change working data or source code. Next stage is separately authorized project demonstration, publication and educational submission. Report 114 remains the primary technical evidence; this owner decision is recorded in `history/115_FINAL_OWNER_ACCEPTANCE_REPORT.md` and matching ZIP.

## M7.3-P14.4 handoff

Status: **FINAL AUTOMATED REGRESSION PASS / ALL OWNER LIVE CHECKS PASS / P13 CLEANUP AND FINAL MVP ACCEPTANCE REQUIRED** (2026-12-01). Owner P14.2: **735 unit PASS, 0 failed/skipped, 20 known PTBUserWarning, 6.84s, exit 0**. Owner LIVE: P14.3-A UX10 **7/7 PASS**; P14.3-B UX05 **7/7 PASS**, UX04 works; P14.3-C sync **9/9 PASS**, including invalid-price rejection, PostgreSQL preservation and Google Sheets restoration. D120 remains active; UX03 is deferred.

P14.4 collected 22 integration tests and passed all of them in isolated resources: migration group **2 PASS/4.37s**, remaining group **20 PASS/19.12s**, total **22 PASS, 0 failed/skipped/warnings, 23.49s, exit 0**. Three new disposable `restaurant_test_m7_3_p14_4_20261201_*` PostgreSQL databases and `faq_test_*` Qdrant collections were removed; cleanup verifies database count `0` and collection scan `none`. Corrected baseline pre/post matches: `0004`; menu `16/14`; lemonade `450/true`; espresso `300/true`; Orders/Items/Calendar/Unanswered `8/12/8/11`; delivery `350/60/30/7/Europe/Madrid`; 15 image files and 16/15 menu image links. Initial pre-check stop is recorded: stale expected unanswered count 10 and an invalid `dish_photos` table assumption; owner confirmed 11 and the `static/dishes`/`menu_items.image_path` architecture. Compile, Ruff, diff, lock and Compose checks PASS. No working data/services/backend was changed. M7/MVP are still not ACCEPTED; next authorized action is P13 cleanup followed by final owner acceptance. Evidence: `history/113_M7_3_P14_4_final_integration_regression_report.md` and matching ZIP.

## M7.3-A5.3 handoff

D120 is active. The incomplete UX03 implementation has been removed and the verified snapshot-108 validation behavior restored. UX03/D119/QA-109-01–04 are deferred/not resolved; A5.2 is partial/deferred. Only UX05 safe CSRF HTML and UX10 Menu-directed stale copy remain as functional differences from snapshot 108. P13 preparation is unchanged. Targeted verification: 221 PASS / 20 PTB warnings; all requested static checks PASS. Owner final regression/LIVE remain required; M7/MVP are not accepted.

## M7.3-A5.1 handoff

Structured D119 diagnostics replace regex parsing in Admin failure rendering. `ValidationDiagnostic` contains only safe fields; generic fallback remains for unknown/technical errors. Targeted `test_admin.py` + `test_m7_synchronization.py`: 69 PASS. Owner must LIVE verify the three reversible FAQ/Menu/Settings source cases; no cleanup/data change occurred. Report/snapshot 110.

## M7.3-A5 handoff

Status: **IMPLEMENTED / TARGETED VERIFICATION PASS / OWNER FINAL UX ACCEPTANCE AND REGRESSION REQUIRED**. D117–D119 are implemented. Targeted tests: 224 PASS / 20 existing PTB warnings / 3.90s; compile, Ruff, diff, lock and Compose PASS. No production data was changed. P13 remains owner-authorized only: read-only identification found synthetic orders `311baf6a-e48f-465e-8c77-7d2aaed50636` and `31b9d7cc-f2b4-4b03-b0cc-e5a02af3a77d`; do not delete anything without explicit owner approval. Runbook/report/snapshot are report 109 artifacts.

## M7.3-P11.1-C handoff

Status: **M7.3 — FINAL AUTOMATED REGRESSION PASS / OWNER LIVE-E AND FINAL CLEANUP REQUIRED** (2026-12-01). Owner full-unit evidence after report 107: **734 PASS, 0 failed/skipped, 20 warnings, 6.89s, exit 0**. UX04 is OWNER LIVE ACCEPTED for MVP and post-sync count control is PASS. Full isolated integration evidence: **22 collected/passed, 0 failed/skipped/warnings, 25.94s, exit 0** (`test_migrations.py`: 2 PASS/4.96s; remaining suite: 20 PASS/20.98s).

Three disposable `restaurant_test_m7_3_p11_1_c_20261201_*` PostgreSQL databases were used only for migration/business/checkpoint targets and were removed; cleanup count is zero. Dynamic `faq_test_*` Qdrant collections were removed by tests; post-cleanup scan is `none`. Pre/post DEV aggregate baseline matches, media count remains 15, model is `gpt-4.1`, Admin is enabled and existing backend/postgres/qdrant stayed running. No real external API/service was called; remote state was not independently queried. M7/MVP are not accepted. Owner must execute LIVE-E and final controlled cleanup; do not run P12/P13 automatically. Report/snapshot: `history/108_M7_3_P11_1_C_final_integration_regression_report.md` and matching ZIP.

## M7.3-P11.1-D handoff

Status: **IMPLEMENTED / TARGETED TESTS PASS / OWNER FULL UNIT REGRESSION REQUIRED** (2026-12-01). D114 was extended only to three stale unit contracts: the A1 correction test now explicitly supplies `restaurant_information` for its in-scope unsupported outcome and proves legacy/default `uncertain` remains unknown; order-context transport fixtures for `view_cart` and `search_menu` explicitly supply/assert `restaurant_action`. No production code, Admin UI/UX04, semantic routing, schema, dependency, data or service changed.

Targeted command: **60 passed, 0 failed, 0 skipped, 0 warnings, 2.49s, exit 0**. Ruff lint and diff check PASS. Do not rerun integration in this scope. Preserve the owner-local evidence: catalog-media async **2 PASS**; prior full unit **731 passed, 3 failed, 20 warnings, 6.90s, exit 1**. Those three historical failures are now addressed, but owner must run the complete suite anew; do not claim it PASS or close M7. Report/snapshot: `history/107_M7_3_P11_1_D_regression_contract_alignment_report.md` and matching ZIP.

## M7.3-P11.1 handoff

Status: **IMPLEMENTED / TARGETED PASS / FULL REGRESSION INCOMPLETE** (2026-12-01). D114 updates only two stale expectations in `tests/unit/test_agent_persistence.py`; the required reproducer is 30 PASS. D115 resolves the three Ruff findings; lint is PASS. D116 adds CSP-nonce protected progressive enhancement to the existing Admin forms, with accessible submit progress, duplicate-submit prevention, BFCache recovery and safe UTC/duration success metadata. No endpoint, auth, CSRF, gate, schema or external integration changed.

`tests/unit` now collects 734. The controlled 180-second full run is incomplete (exit 124): it stalls at `test_catalog_media_async.py::test_resolver_runs_worker_off_loop_and_keeps_loop_available`; its standalone 30-second run also times out. This is unrelated to D114–D116 and was not edited. Integration is NOT RUN by the stop rule; no temporary PostgreSQL/Qdrant resources exist. Static PASS: compileall, Alembic 0004, diff, lock, Compose and Ruff lint. Format check remains 24-file deferred debt. Report/snapshot: `history/106_M7_3_P11_1_final_regression_alignment_admin_sync_feedback_report.md` and matching ZIP.

## M7.3-A2 handoff — 2026-11-30

Status: **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER LIVE RETEST REQUIRED**. Do not mark M7.3, M7 or MVP accepted. Preserve the existing dirty M7 worktree; no working DEV service, data, `.env`, migration, seed or sync was changed by A2. Alembic remains `0004`.

A2 corrects the owner retest gaps: a bounded domain verifier routes clear restaurant information to FAQ but blocks external questions; malformed `delivery_info` receives one schema repair retry then fails closed; unavailable recovery works from return-to-summary and D76 reconciliation and presents inline plus persistent Menu/Cart UI. Evidence is `history/099_M7_3_A2_final_live_retest_corrections_report.md`; execute `docs/M7_3_A2_OWNER_LIVE_RETEST.md`. Next: Code Review snapshot → A2 owner LIVE retest → final automated regression → LIVE-E → controlled cleanup → final owner acceptance.

## M7.3-A1 handoff — 2026-11-30

Status: **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER LIVE RETEST REQUIRED**. Do not mark M7.3, M7 or MVP accepted. Baseline is HEAD `a42a971a81937f630914f5ca85a7c67315a4bc94` plus the preserved uncommitted M7.1–M7.3 working tree and M7.3-A1 corrections. Alembic remains `0004`.

Owner LIVE-A–D found four defects: informational restaurant prompts could become `unknown`; current delivery conditions could be contradicted by FAQ; unavailable items failed at quote refresh before placement recovery; reconfirmation warnings were not prominent in Telegram. A1 implements D96–D101 with typed `delivery_info`, current PostgreSQL/slot-calculator authority, narrow FAQ semantic fallback, `inspect_cart` recovery, warning-first rendered summaries, and the new-tab Sheets link. Deferred Admin UX remains documentation-only.

Targeted evidence is in `history/098_M7_3_A1_final_live_acceptance_corrections_report.md`; executable owner steps are in `docs/M7_3_A1_OWNER_LIVE_RETEST.md`. Full regression and Owner LIVE retest were not run. The working DEV PostgreSQL/Qdrant/Sheets/Telegram/Calendar/backend and `.env` were not changed or restarted. Next sequence is strictly: Code Review snapshot → Owner LIVE Retest A–E → Final Automated Regression → LIVE-E → Cleanup → Final Owner Acceptance.

## M7.3 handoff — 2026-11-27

Current baseline is accepted M1–M6 / M7.1 / M7.2 plus uncommitted M7 implementation changes; do not invent an accepted commit. M7.3 automated gate is PASS: 708 unit + 22 integration, zero failures/skips. Integration was isolated in three disposable `*test*` databases and temporary `faq_test_*` Qdrant collection; all disposable resources were removed. Source schema head is `0004`; compileall, diff check and Compose config pass. Ruff is unavailable.

Important prerequisite: `compose.yaml` defaults backend host publication to loopback, but the already running backend actually publishes `0.0.0.0:8000`; do not use Admin LIVE until the owner performs the runbook's controlled backend-only recreate with `APP_BIND_HOST=127.0.0.1`. Do not touch working PostgreSQL/Qdrant volumes, `.env`, Sheets, Telegram or Calendar.

Use `docs/M7_3_OWNER_LIVE_RUNBOOK.md` for owner-only LIVE-A–E. The evidence matrix is at end of `docs/M7_DESIGN_HANDOFF.md`. M7/MVP remain pending LIVE and must not be marked ACCEPTED.

## M7.2-A1 current handoff — 2026-11-26

M7.2-A1 is **IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED**. M7.1 remains owner-accepted; M7.2/M7 remain unaccepted and M7.3 is **NOT STARTED**. The M7.1/M7.2 uncommitted tree must be preserved. Schema remains `0004`; no dependency, migration or infrastructure was added.

R01 enforces the 4096-byte Admin form limit during `request.stream()` reading, including chunked requests without Content-Length. R02 makes the underlying task own `AdminSyncGate` release, so repeated cancellation cannot expose concurrent mutation; background task exceptions are consumed and later sync is available after completion. R03 accepts only 12+-character printable-ASCII Admin passwords, exactly compatible with installed FastAPI HTTP Basic decoder. R04 rejects original Unicode `C*` control/format/private/unassigned characters before sanitizer normalization; regular Russian and multilingual questions remain storable. Existing deterministic PII detection remains intentionally incomplete and does not claim full anonymization.

Evidence: targeted Admin/config/outcome/app unit **61 PASS**; compileall, Alembic heads and diff check PASS. PostgreSQL integration NOT RUN because persistence/schema did not change. Ruff unavailable. No working services, data, actual credentials or `.env` changed; no container restart/recreate. Next action is owner review of report/snapshot 096; do not begin M7.3 without separate authorization.

## M7.2 current handoff — 2026-11-26

M7.1 is **ACCEPTED by owner** from snapshot 094. M7.2 is **IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED**; M7 as a whole is not accepted and M7.3 is **NOT STARTED**. Baseline HEAD remains `a42a971a81937f630914f5ca85a7c67315a4bc94`; preserve the uncommitted M7.1/A1 work. Schema head is still `0004` and no dependency or infrastructure was added.

`app/admin` conditionally exposes authenticated server-rendered routes for the panel, three CSRF-protected manual sync operations and a bounded read-only unanswered view. Compose binds backend to `127.0.0.1` by default. FAQ, Menu and Settings reuse accepted services in-process; FAQ keeps `allow_empty_source=False` and closes the per-request Qdrant store. One process-local cancellation-safe gate returns HTTP 409 for overlap, but does not coordinate CLI invocations; never run CLI and Admin sync concurrently.

FAQ outcomes are observed without changing `FaqAssistant.answer(question) -> str`, user text, graph state or callback contracts. Only real FAQ fallback/unavailable/error paths persist one safe `pending` row; non-FAQ fallback, success, clarification and replay do not. Logs contain fixed metadata plus random correlation ID and persistence result, never question/answer/context or Telegram identity. Common contact/token patterns replace the complete stored value, while arbitrary free-text PII remains a residual limitation. Admin view shows at most 100 newest escaped records.

Evidence: targeted unit **169 PASS**; isolated PostgreSQL M7 sync + Admin persistence/view **2 PASS** on a disposable `0004` database; compileall, Alembic heads, Compose config and diff check PASS. Ruff is unavailable. Full regression and all Google/Telegram/Calendar owner LIVE blocks are NOT RUN by scope. Next action is owner review of report/snapshot 095; do not begin M7.3 without separate authorization.

## Historical M7.1-A1 handoff — 2026-11-26

M7.1-A1 is **IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED**. It retains M7.1/M7 unaccepted and M7.2/M7.3 NOT STARTED. Review corrections add bounded gspread `(5s connect, 15s read)` transport timeout, strict malformed CSV/`None` rejection, PostgreSQL INTEGER upper-bound validation, changed-only timezone-aware Settings `updated_at`, post-flush rollback proof, Settings locking proof, and explicit full-snapshot ownership documentation.

Evidence: 39 M7 sync unit PASS; one isolated PostgreSQL integration PASS after migration to `0004`, covering actual-SQL rollback of multiple fields, Menu/Settings placement-style `FOR SHARE` blocking, timestamps and unrelated setting preservation. Full regression/LIVE is still M7.3. Ruff/formatter not run because unavailable in the locked environment. Working `restaurant`, backend, Sheets and credentials remain untouched; disposable test DB was deleted. Next allowed work is owner review, then separately authorized M7.2 only.

## Historical M7.1 handoff — 2026-11-26

M1–M6 remain ACCEPTED. D79–D95 / ADR-049 are OWNER APPROVED. M7.1 is **IMPLEMENTED / TARGETED TESTED / OWNER REVIEW REQUIRED**; M7.2 and M7.3 are NOT STARTED. Schema remains `0004`; no dependency, table, migration, MCP, LangGraph, Telegram, FAQ-semantic or Calendar change was made.

`app/synchronization` implements strict Menu/Settings snapshot validation, read-only Google Sheets or CSV sources, atomic UUID-preserving Menu diff/deactivation and six-key Settings synchronization using existing runtime validators. CLI: `python -m scripts.sync_menu` and `python -m scripts.sync_settings`, with `--fixture fixtures/menu.csv` / `fixtures/settings.csv`. Never run against a working restaurant DB or live Sheet without owner target confirmation. Menu ownership is all current `menu_items.source_row_id`, including transitioned `dev-menu-*`; omission deactivates, never deletes.

Evidence: 25 targeted unit PASS; 1 isolated PostgreSQL integration PASS on temporary database migrated to `0004`, including rollback, identity lifecycle, historical snapshot/Calendar preservation and placement-style lock blocking. Working `restaurant`, backend, Qdrant, Sheets and credentials were untouched. Full regression/LIVE belongs to M7.3. Next permitted step after owner review is separately authorized M7.2 only; do not start it automatically.

## M6 accepted handoff — 2026-11-26

M1–M6 are **ACCEPTED / OWNER VERIFIED** under D78 / ADR-048; M7 is **NOT STARTED**. Final schema is Alembic `0004`. Owner reports post-fix 624 unit PASS + 20 isolated PostgreSQL/Qdrant integration PASS (644 total, no failed/skipped, 17 accepted existing PTB warnings) and LIVE 45/45 PASS. Compose, migration, backend rebuild/recreate and Calendar runtime were owner verified; Codex did not run those environment checks.

Accepted M6 functionality: durable SERIALIZABLE order placement with immutable order/items snapshots, stable confirmation-key reconciliation including D76 unknown-outcome checkpoint protection, and one-job-per-order Google Calendar delivery with stable event ID, recovery/manual retry and D77 exception for interrupted recovery beyond the normal five API attempts.

Accepted limitations remain: single instance only; historical checkpoint PII retention/pruning deferred; no async Telegram status notification; FEATURE-01/02 backlog; ambiguous free-text PII residual risk; QA-35 formatting debt and accepted 17 PTB warnings. The only permitted next scope is M7 design followed by explicit owner approval; do not implement M7 automatically.

## Historical M6.3-B handoff — 2026-11-26

M6 is **not accepted**. D76/D77 are implemented; owner final regression and acceptance remain required. Pre-fix owner evidence is strong but must not be relabelled post-fix: LIVE 38/38 PASS, unit 622 PASS/17 warnings/5.80s, integration 20 PASS, QA-38/39 closed.

D76 adds checkpoint boolean `placement_reconciliation_pending`. Unknown placement retains original confirmation key, persisted quote/contact snapshot and owner/session binding. Except explicit confirm, checkout/new-order actions are rejected without state mutation. Confirm uses the original snapshot/key directly with `OrderPlacementService` before current price/fee/slot checks; `placed` clears checkout normally, while known absence resumes current authoritative reconfirmation. Targeted unit proof covers changed price/fee/invalid slot, new-order block and checkpoint restart reconciliation.

D77 clarifies the existing worker: normal API errors retain max five attempts, while interrupted processing or DB finalization recovery can process the same job after attempt five, with unchanged stable event ID/ownership guard. `tests/integration/test_m6_calendar_postgres.py` now explicitly covers DB-finalization recovery from attempt five to success at attempt six, but was not run in this iteration because no isolated PostgreSQL was configured.

Owner next: execute the exact post-fix targeted commands in report 091, then full unit/integration regression and final acceptance review. No real environment action was taken by Codex.

## M6.2 current handoff — 2026-11-26

M1–M5 remain **ACCEPTED**. M6.1 is implemented/targeted-pass. M6.2 is **IMPLEMENTED / TARGETED AUTOMATED VERIFIED / OWNER ACCEPTANCE PENDING**; M6.3 and M7 are not started. Baseline is local 088 M6.1 implementation.

When `GOOGLE_CALENDAR_ENABLED=true`, FastAPI lifespan owns one `CalendarWorker`. It polls every 5 seconds, atomically claims one due job as `processing`, commits before Google HTTP, and uses `asyncio.to_thread` around the bounded 15-second `AuthorizedSession` REST call. Startup recovers all unfinished `processing` rows. There is no distributed lease: the approved single-instance deployment and one worker task serialize processing.

Event data comes only from immutable order/order-item rows. ID is deterministic `ord<order UUID hex>`; private `durableOrderId` proves ownership. Create conflict or ambiguous timeout performs GET by that ID. Matching event is success, missing event may be recreated with the same ID, and ownership mismatch fails without overwrite. Successful DB finalization atomically writes event ID, `orders.placed`, and `calendar_jobs.succeeded`; a DB finalization failure requeues the same job, whose next pass reconciles the stable event.

Automatic attempts are capped at five, with retry waits 30s/2m/10m/30m. Permanent config/auth/permission/data failures stop early; safe `last_error` never stores payloads. Operator retry is exactly `python -m scripts.retry_calendar_job <ORDER_UUID>` and only resets the existing failed job. Disabled Calendar starts no worker and leaves jobs pending.

Required owner setup before M6.3: keep credentials outside Git, set `GOOGLE_CREDENTIALS_PATH`, `GOOGLE_CALENDAR_ID`, and `GOOGLE_CALENDAR_ENABLED=true`, then recreate/restart only when the owner chooses to run LIVE acceptance. Owner already confirmed CREATE 200 / READ 200 / DELETE 204 from the existing backend. No additional credential diagnosis is needed. Full regression and Calendar/Telegram LIVE remain M6.3 work.

Targeted evidence: Calendar/config/lifespan unit 30 PASS; directly affected unit regression 153 PASS; isolated PostgreSQL migration/M6.1/M6.2 4 PASS; scoped quality PASS. Working backend, DB, Calendar, `.env`, Telegram, and user data were untouched. Residual risks: single-instance only; historical checkpoint PII retention; no async Telegram status notification/history; permanent failed jobs require explicit CLI retry.

## Historical M6.1 handoff — 2026-11-26

M1–M5 remain **ACCEPTED**. M6.1 is **IMPLEMENTED / TARGETED AUTOMATED VERIFICATION PASS / OWNER REVIEW PENDING**. M6.2 and M7 are **NOT STARTED**. Baseline was clean `ead6416935b284d47242e92041d5f6f05dc3c920` / snapshot 087.

`OrderDialog` receives `OrderPlacementService` only in the real application wiring. A stable `placement_confirmation_key` and `checkout_owner_user_id` are checkpointed with the current summary before any business write. Explicit valid confirmation runs one `SERIALIZABLE` PostgreSQL transaction: lock menu/settings rows, validate owner/contacts/availability/current amounts/current delivery slot, insert `orders(calendar_pending)`, immutable `order_items`, and one `calendar_jobs(pending)`, then commit. Migration `0004` makes `calendar_jobs.order_id` unique. MCP contracts remain read-only.

Duplicate update/confirmation and checkpoint-after-commit failure reconcile by confirmation key. Existing order recognition checks Telegram owner and the immutable snapshot and deliberately does not require current price/availability/slot. Unknown commit outcome is reported as unknown and reuses the same key; no false success is emitted. Successful placement clears cart/current contacts/quote/full confirmation state, stores only `{order_id, confirmation_key}`, invalidates old actions, and allows another order without the legacy five-snapshot block. Legacy confirmed snapshots are never auto-placed.

Automated evidence: affected unit 341 PASS; focused unit 140 PASS; isolated PostgreSQL migration/placement 3 PASS; real isolated M5 MCP/checkpoint regression 1 PASS; scoped quality checks PASS. The disposable PostgreSQL cluster was under `/tmp`; working DB/backend/Telegram were untouched. Full regression and Telegram LIVE remain M6.3/owner work. M6.2 must implement only D67/D68/D70/D71 Calendar scope; do not add M7, FEATURE-01/02, pruning, distributed locks or new PII services.

Historical checkpoint PII remains a documented residual risk. Current checkpoint minimization is implemented, but no claim of complete PII deletion is allowed.

## Historical accepted M5 baseline

## M5 final accepted baseline — 2026-11-26

M5 is **ACCEPTED / COMPLETED** under owner decision D61. M5.2-A5 is **ACCEPTED / OWNER LIVE VERIFIED WITH APPROVED MVP LIMITATIONS**. The accepted functional baseline is R5.3; its source is committed with the closure documentation, and the external accepted artifacts are report/snapshot 087 in `history/`. M6 and M7 are **NOT STARTED**. The next permitted activity is M6 architecture and implementation planning, not automatic implementation.

Current accepted functionality: one FastAPI/Telegram/LangGraph backend uses an isolated stdio MCP menu process; PostgreSQL is runtime authority for menu/settings; Qdrant serves FAQ retrieval. Catalog categories/pagination, authoritative dish cards with JPEG/PNG photo and safe text fallback, persistent Menu/Cart navigation, semantic dish/property requests, cart controls, deterministic contact collection, delivery-time selection, explicit confirmation, suspension/resume/cancel, stale-callback and replay guards, restart recovery and first mutation in a fresh conversation are in scope. LLM output is a bounded intent proposal only; authoritative dish IDs, facts, prices, cart mutations, checkout stages and confirmations remain backend-owned.

Historical M5 boundary was strict: confirmation stored a checkpoint `confirmed_order` snapshot and retained the cart; it did not place an order. M6.1 now supersedes that runtime boundary only for a new current explicit confirmation. Existing legacy snapshots retain no automatic placement authority. Existing ADRs, especially D53–D61, remain mandatory.

Final evidence is inherited from R5.3, not rerun for closure: 115 targeted unit PASS inside 605 full unit PASS (17 known PTB warnings); isolated PostgreSQL 17 C.UTF-8 integration 15 PASS; Qdrant 3 SKIP because `TEST_QDRANT_URL` was unset; scoped quality/configuration checks PASS. OWNER LIVE R5.3: semantic opening 17/18 and suspended checkout controls 26/26 PASS. Historical R5.2 PARTIAL results are retained as historical, with later fixes/retests providing closure.

Known limits/backlog: UX-A5-04 is Low accepted MVP limitation (an incomplete named-dish viewing request can return a correct one-item list rather than a card); UX-A5-01, UX-A5-15 and UX-A5-18 are deferred; FEATURE-01 My Orders and FEATURE-02 Advanced Availability are not implemented. Retention/pruning of checkpoint PII, multi-instance locking, ambiguous free-text PII, Telegram delivery/keyboard visibility, and Qdrant integration not run in R5.3 remain residual risks. M5 acceptance is not a production-readiness or full security-hardening claim.

**Актуально 2026-11-26: M5.2-A5-R5.3 — READY FOR TARGETED FINAL OWNER LIVE ACCEPTANCE / NOT ACCEPTED.** Owner completed R5.2 LIVE; only UX-A5-04/16 remain for retest. Prompt now explicitly maps directed named-dish viewing to `dish_info/card`; real model accuracy is still LIVE evidence. Suspended semantic single/batch cart mutation preserves `checkout_return_stage` as `order_stage`, so current navigation-token-authorised resume/cancel remains valid after `draft_revision` changes. Stale token/stage callbacks remain rejected. Automated evidence: 605 unit PASS/17 PTB warnings, PostgreSQL C.UTF-8 15 PASS, Qdrant 3 SKIP. Backend/work DB were not touched. Run only LIVE-A/ LIVE-B in report 086; M6/M7 remain prohibited.

Verification: full unit **512 PASS / 17 known PTB warnings**; isolated PostgreSQL **15 PASS / 3 Qdrant SKIP**; affected Ruff/format, compile, lock, diff и Compose checks PASS (точные команды — report 083). Первый integration attempt на unmigrated fresh test DB имел 2 setup FAIL; после test-only migration полный rerun PASS. Test container удалён. Working `restaurant` DB, running backend, Telegram, schedule, permanent fixtures и real thread не затронуты. UX-A5-04/08/09/10/11/12/14 требуют OWNER LIVE; UX-A5-05 R-LIVE-06a остаётся pending. Следующий шаг — OWNER LIVE plan 083, не M6.

**Актуально 2026-11-25: M5.2-A5-R4.2 — IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED.** UX-A5-13 pre-fix воспроизведён на pristine production catalog lifecycle: missing `draft_revision` создавал action revision `None`, stale guard корректно reject; text mutation создавала integer и маскировала defect. First catalog checkpoint теперь сохраняет canonical 0 без increment, unknown/malformed revision не принимается. Safe stale reason codes не содержат identifiers/state. Official PostgreSQL reset + retained `conversation_state` + old callback rejection + first fresh button + cart checkout PASS. Owner должен rebuild/recreate backend и выполнить только R4.2 LIVE verification; QA-18/UX-A5-13 OPEN, R-LIVE-11–13 BLOCKED, A5 NOT ACCEPTED. Working DB/backend/Telegram Codex не менял.

**Актуально 2026-11-25: M5.2-A5.3-R4.1 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER RESET EXECUTION REQUIRED — NOT ACCEPTED.** DEV-only exact-thread reset закрывает QA-19–QA-24: official atomic `aprune`, fault-injection rollback, representative five-snapshot isolation, safe HMAC resolver, database/snapshot status, redacted phased errors и исправленные Compose commands. QA-18 остаётся OWNER BLOCKER до ручного owner reset и проверки нового checkout. Неизвестный numeric chat ID нельзя безопасно получить существующим project-native tool; не добавлять handler/API access без отдельного решения. Рабочую DB/backend/Telegram не менять; UX defects, R-LIVE-11–13/R-LIVE-06a, M6/M7 не начинать.

**Актуально 2026-11-25: M5.2-A5.3-R2 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED.** `dev-menu-011` again is the permanent unavailable DEV fixture, with retained duck photo mapping. QA-13 root cause was a random hex test marker sometimes containing 7+ digits; it is now an alphabet-only UUID-derived marker, without changing the production privacy gate. Ten serial target passes, 468 unit PASS, 12 PostgreSQL integration PASS / 3 expected Qdrant SKIP. D22 pagination LIVE is mandatory; D29 defers advanced availability as FEATURE-02 backlog. Owner next reviews report 078/snapshot, agrees temporary pagination fixtures, then performs repeat LIVE. Do not change working DB/backend, start M6/M7, commit, or push.

**Актуально 2026-11-25: M5.2-A5.3-R1 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED — NOT ACCEPTED.** После owner LIVE 9 PASS / 2 PARTIAL / 1 FAIL исправлены DEV availability утиной ножки, contradictory checkout copy, case-insensitive standalone «Меню» и D19 natural-language opening через existing catalog runtime/authority. Information dish questions остаются text и получают existing HOME navigation. D17 сохраняет cart до successful M6 placement; D18 заносит FEATURE-01 My Orders в backlog; ADR-037. Unit 468 PASS, PostgreSQL 12 PASS / 3 Qdrant SKIP, seed/migration 3 PASS, MCP 17 PASS, quality/Compose PASS. Working DB/backend не менялись. Следующий шаг — owner repeat LIVE по report 077; owner сам применяет migration/seed/backend recreate к подтверждённой DEV DB. M6/M7 не начинать.

**A5.3 preparation — BLOCKED (2026-11-25).** Assets 15/15 технически валидны и Compose media mount корректен, но active DB `restaurant` используется running backend, имеет revision 0002 и не содержит `image_path`. Нужна явная owner confirmation, что этот DEV Compose DB разрешён для migration 0003 и D13 image seed; до неё ничего в DB/backend не менять. Report 076.

**Текущий статус: M5.2-A5.2-R1 — CORRECTIONS IMPLEMENTED / AUTOMATED VERIFICATION PASSED / OWNER LIVE ACCEPTANCE REQUIRED, 2026-11-24; не ACCEPTED.** Baseline — accepted A4 commit `5346ffab`; поверх A5.1/A5.2 закрыты QA-07–QA-12. Same-photo `DISH_DETAIL` caption edit больше не вызывает resolver и не зависит от текущего локального файла; любой новый upload по-прежнему требует полной validation. Telegram fallback ограничен media allowlist, FIFO open неблокирующий, cleanup fault matrix и настоящий `asyncio.to_thread` проверены. Evidence: unit 455 PASS; isolated PostgreSQL/integration 12 PASS и 3 ожидаемых Qdrant SKIP; MCP 8 PASS; Compose/Ruff/format/diff PASS. Реальные фото, рабочая БД/backend и Telegram LIVE не затрагивались. Следующий шаг — подготовить 13 JPEG/2 PNG и отдельным заданием выполнить A5.3; M6/M7 не начинать.

**Текущий статус: M5.2-A5.0 — DESIGN REVIEW COMPLETED / OWNER DECISIONS REQUIRED, 2026-11-24.** На accepted A4 baseline выполнен только design review optional images; implementation не начиналась. ADR-034 и report 073 предлагают nullable `menu_items.image_path`, field только в `DishDetail/get_dish`, pure renderer с logical media reference, bounded resolver под `MENU_MEDIA_ROOT`, JPEG/PNG validation, text fallback и acknowledged replacement transition. Не менялись source/schema/data/tests/dependencies/Docker/Compose/media; A5 automated и owner LIVE **NOT RUN**. Нужны owner decisions: как строго выполнить D05 при legacy `RenderedScreen.text` limit 4096 и какой deployment-level signal считать production guard для отдельного DEV image seed. После этого следующий разрешаемый шаг — отдельное задание A5.1/A5.2; A5 не IMPLEMENTED/ACCEPTED. Подробности: `history/073_M5_2_A5_0_technical_design_review_report.md` и matching snapshot. M6/M7 не начаты.

**Предыдущий accepted milestone: M5.2-A4 — ACCEPTED, 2026-11-24.** Owner после controlled backend recreate подтвердил UX-03/17/18/19/20/21/22/23/24/25/26 — 11/11 PASS; PostgreSQL schedule восстановлено и проверено. Приняты: deterministic checkout/cart/contact flow, suspension/resume и FAQ interleaving, typing, root/cart navigation, independent summary sessions, stale callback/recovery, три destructive operations, date/time picker, ASAP/slot confirmation, PostgreSQL delivery settings, revalidation/replacement/no-slot, restart recovery и ADR-033. Closure checks: unit 403 PASS; final isolated PostgreSQL suite 10 PASS; scoped Ruff/format/diff PASS. Первый DB pass имел известный flaky synthetic UUID-marker privacy-gate result (9/1), isolated rerun и final full rerun PASS. Следующий roadmap increment — M5.2-A5 optional images, но он **не начат** и требует отдельного задания. M6 placement/Calendar и M7 Admin/Menu/Settings sync также не начаты. Residual risks: checkpoint PII retention/pruning, multi-instance locking, MCP child-crash/multi-chat stress, Qdrant integrations in recent UX iterations, unrelated `UniqueConstraint` import, PTB synthetic test warnings и невоспроизведённый historical UX-22 generic-stale cause; final owner LIVE подтвердил corrected path.

## Исторические handoff-записи

**Текущий инкремент: M5.2-A4 — FINAL LIVE REGRESSION CORRECTIONS IMPLEMENTED / FINAL OWNER LIVE ACCEPTANCE REQUIRED (2026-11-24), не ACCEPTED.** Owner выполнил все пять LIVE-блоков snapshot 070: восемь исправлений UX-03/18/19/20/21/23/24/25 приняты, UX-17 root cart и UX-22 stale-summary recovery не прошли; UX-26 добавлен; временное PostgreSQL schedule восстановлено. Root cart payload и authority были корректны, но catalog navigation не разрешала `CATEGORIES → CART`, а handler поглощал исключение. Переход добавлен и доказан реальным keyboard payload через зарегистрированный handler, включая возврат после обеих отмен. Точный источник наблюдавшегося UX-22 generic stale на snapshot 070 в synthetic harness не воспроизведён; вместо предположения добавлена явная service-level stale-summary preflight под существующим thread lock, которая допускает только безопасный internal recovery route, плюс внешний allowlist. Owner sequence до fresh Summary C, Cancel/Edit/Confirm, cancelled/empty/slot/no-slot/malformed/foreign cases проверены full Telegram dispatch. Initial time copy теперь «Выберите дату и время доставки:», кнопки «Как можно скорее»/«Дата и время». Automated: targeted 17 PASS, focused 222 PASS, unit 403 PASS; owner должен controlled recreate backend и повторить только UX-17/22/26. M5.2-A4 не ACCEPTED; A5/M6/M7 не начинать.

**Текущий инкремент: M5.2-A4 — FINAL UX CORRECTIONS IMPLEMENTED / FINAL OWNER LIVE ACCEPTANCE REQUIRED (2026-11-24), не ACCEPTED.** Owner повторно проверил семь A4 LIVE-блоков и подтвердил business logic; временно изменённое PostgreSQL расписание восстановлено. UX-03 и UX-17–UX-25 реализованы поверх baseline без нового milestone: cart keyboard имеет отдельные title/quantity/remove blocks и stable dish IDs; root categories всегда показывает cart с суммой quantities; FAQ node управляет cancellable 4-second typing task; date/time copy исправлен; stale summary имеет отдельную recovery authority и fresh quote/session; suspended catalog/cart содержит cancel checkout; после cancel доступны fresh Menu/Cart; no-slot copy не содержит внутренней терминологии. Automated: focused 201 PASS, unit 386 PASS, clean isolated PostgreSQL 10 PASS; первый DB run выявил случайный synthetic-marker privacy false positive, isolated rerun и последующий clean full run PASS. Running backend не пересоздавался, Telegram LIVE Codex не выполнял. Следующий шаг — controlled backend recreate владельцем и final ten-item LIVE acceptance; не присваивать ACCEPTED и не начинать M5.2-A5/M6/M7.

**Текущий инкремент: M5.2-A4 — COMPLETE UX CORRECTIONS IMPLEMENTED / REPEAT OWNER LIVE ACCEPTANCE REQUIRED (2026-11-24), не ACCEPTED.** Все UX-01–UX-16 и BUG-01 реализованы. `OrderDialog` владеет bounded date/time picker state; Telegram отображает доступные PostgreSQL-derived даты/слоты, ASAP и manual используют один availability contract, а fresh quote/summary появляются только после подтверждения concrete slot. Resume доступен на текущем catalog/cart screen даже при empty cart; contacts/time/suspended context переживают cart mutation и restart. `/start` показывает recovery screen без summary authority. Три отмены имеют разные confirmation sessions и области очистки. Ложный stale после `+ → cart → checkout` устранён явным сбросом унаследованного callback envelope при fresh catalog checkout; genuine stale/replay checks сохранены. Focused 200 PASS, full unit 377 PASS, PostgreSQL integrations 10 PASS на `restaurant_test`; scoped Ruff/diff PASS. Owner должен controlled recreate backend и выполнить Telegram LIVE checklist; Codex LIVE не выполнял. M6/M7 не начинались.

**Текущий инкремент: M5.2-A4 — UX CORRECTIONS IMPLEMENTED / REPEAT OWNER LIVE ACCEPTANCE REQUIRED, не ACCEPTED.** PostgreSQL `restaurant_settings` является единственным runtime source для timezone, weekly delivery schedule, slot step, minimum lead, booking horizon и существующего delivery fee. Новый checkout хранит конкретный timezone-aware `requested_at` и подтверждает выбранный ASAP/manual slot отдельной session-bound кнопкой до fresh quote. Resume/restart переиспользует валидный slot; schedule/time staleness предлагает ближайшую замену; legacy `None` требует нового выбора. DEV schedule явно демонстрационный и загружается только operator-командой `python -m scripts.seed_settings` через insert-if-missing; `delivery_fee_minor` не затрагивается. Compose DB seed создал 5 keys, повтор сохранил 5, fee подтверждён `350`. Affected 145 PASS, full unit 356 PASS, scoped Ruff/diff PASS. Google Sheets Settings, M6 placement и M7 sync не реализованы. Запущенный backend остался на прежнем container instance: перед owner Telegram LIVE нужен controlled recreate; LIVE самим Codex не выполнялся.

**Текущий инкремент: M5.2-A4 — IMPLEMENTED / READY FOR OWNER LIVE ACCEPTANCE, не ACCEPTED.** Optional checkpoint fields разделяют business stage и suspended UI context: `checkout_suspended`, bounded return stage/mode/navigation ID и independent `summary_session_id`. Session-bound callbacks явно открывают FAQ/catalog/cart и resume; FAQ ordinary text разрешен только после explicit switch, может повторяться и не получает contacts/full state. Resume продолжает с первого отсутствующего поля либо exact edit stage; при заполненных contacts строит fresh quote/summary. Empty-cart resume сохраняет suspended navigation authority и contacts, позволяя добавить блюдо и повторить resume; после успешного resume прежний callback stale. Suspended catalog mutation сохраняет contacts/stage, меняет revision только при cart mutation и инвалидирует quote. Каждая summary S1/S2 имеет отдельную authority; legacy/old Confirm/Edit/Cancel fail closed. Full unit 346 PASS; PostgreSQL integration NOT RUN без test-only URLs. Owner Telegram LIVE обязателен перед ACCEPTED. A5/M6 не начинались.

**Последний закрытый инкремент: M5.2-A3.4 — ACCEPTED владельцем 2026-11-23.** A3.4 подключает deterministic catalog cart mutations и вход в existing checkout: mutation + pending UI + replay metadata фиксируются одной graph transition до delivery; successful delivery активирует новый revision/token, timeout оставляет pending без resend. DISH_LIST больше не содержит `+/-`; DISH_DETAIL и CART имеют revision-bound controls. CART subtotal приходит из `calculate_cart`; valid persisted quote дополнительно показывает delivery/total. Checkout выполняется existing `OrderDialog` action под общим per-thread lock, сохраняет draft/contacts/revision и атомарно инвалидирует старый catalog token. Owner LIVE PASS: `+,+,−`, cart, checkout entry/cancel and cart preservation; persistent MCP startup before polling/reuse observed. Concrete mutation comparison: 1974.80 → 190.87 ms, not a latency guarantee. Real confirmation intentionally not tested. Automated final evidence: full unit 339 PASS, focused 21 PASS, affected 134 PASS; reports 061–065.

Актуальные контракты: UI state — optional JSON-safe поле existing LangGraph PostgreSQL checkpoint; callback `cat:1` использует short token и bounded registry. Pending callbacks не разрешаются; mutations требуют active message ID и exact `draft_revision`. Catalog mutation применяет existing `add_items`/`decrement`/`remove_item`, инвалидирует quote и повышает revision только в той же graph transition, которая записывает pending screen/replay. Ошибка MCP/validation до transition не меняет state. Checkout не копирует business logic: graph передаёт fixed `checkout` proposal существующему `OrderDialog`; catalog authority инвалидируется в том же terminal update.

**Следующий шаг:** применить DEV settings seed в нужной development DB и передать весь A4 владельцу на повторную LIVE acceptance; не начинать A5/M6/M7 автоматически. Ниже сохранены исторические записи.

**A3.2 corrective closure:** category pagination по 10 с независимым checkpoint offset и pending mutation guard реализованы; full unit 301 PASS, isolated PostgreSQL checkpoint 1 PASS. Telegram adapter отсутствует. Owner acceptance ожидается; A3.3 требует отдельного задания. См. отчет 053 и ADR-026.

**A3.2 verification closure:** real isolated PostgreSQL checkpoint test PASS; full unit 290 PASS; full-repo Ruff failures confirmed on HEAD. More than 38 categories are inaccessible without warning; previous active mutation callback remains resolvable while a new render is pending when its guards match. Runtime adapter is absent. Owner review and explicit decision on corrective scope required; see report 052.

**M5.2-A3.2 implemented / owner review pending:** новый `app/catalog_ui` реализует pure state/navigation/rendering/callback/two-phase contracts и не подключен к Telegram. Unit 290 PASS; scoped quality checks PASS. Full-repo Ruff обнаруживает baseline вне scope; DB checkpoint integration и LIVE не запускались. Отчет/snapshot 051. Не начинать A3.3 без отдельного задания и owner acceptance A3.2.

**README actualization:** README обновлен по текущему коду и документам, включая шесть MCP tools и детерминированный checkout; targeted Menu/MCP tests 20 PASS, help FAQ sync и DEV seed PASS. Отчет 050; A3.1 ACCEPTED, A3.2 NOT STARTED. Следующий increment требует отдельного согласования.

**Snapshot closure 049:** архив форматирования создан; `docs/DEVELOPMENT_STATUS.md` исключен из него из-за идентификатора реального Telegram-бота. Полный рабочий документ остается в проекте; см. отчеты 048 и 049.

**Formatting cleanup:** 16 test-файлов отформатированы Ruff 0.15.12, AST эквивалентен HEAD для каждого. Общие Ruff format/lint PASS; unit 270 PASS, OrderDialog 98 PASS, изолированный MCP PostgreSQL integration 1 PASS. Подробности — отчет 048. A3.1 остается ACCEPTED, A3.2 NOT STARTED.

**M5.2-A3.1 ACCEPTED:** решение владельца от 2026-11-20, документальное закрытие — отчет 047. Owner LIVE acceptance отдельно не подтвержден. Реализация остается в текущем рабочем дереве; commit/push не выполнялись. A3.2 — NOT STARTED; перед следующим этапом отдельно согласовать scope и Codex prompt. ADR-025 и A3 design handoff сохраняются; отчеты 043–047 фиксируют реализацию и проверки.

**Актуализация D04/D05:** `browse_menu.category` обязателен и непустой; protocol и real PostgreSQL integration PASS, full unit 270 PASS. Общий Ruff format check выявил 16 ранее неформатированных файлов вне scope. Статус PARTIALLY VERIFIED, owner acceptance не проводился; см. отчет 045.

## Что это

Учебный Restaurant AI Agent. M1–M4 приняты. M5 остается IN PROGRESS: M5.2-A2.3 прошел owner LIVE acceptance, M5.2-A3.1–A3.4 приняты владельцем. A4/A5 и M6 не начинались. Исходные DOCX остаются в ChatGPT Sources.

## Прежде чем продолжать

1. Прочитать все `docs/*.md` и `history/010_M3_2_acceptance_report.md`, если local history доступна.
2. Проверить `git status`/`git diff`: commit/push после M2/M2.1 не выполнялись.
3. Не начинать следующий этап без отдельного задания.
4. Считать M3.1 и M3.2 READY; общий M3 остаётся IN PROGRESS.

## Текущий статус

**M3.2 READY**. M1/M2/M3.1 также READY; общий M3 остаётся IN PROGRESS. В M3.2 реализовано:

- official `AsyncPostgresSaver` + Psycopg async pool на lifespan;
- explicit `scripts.setup_checkpoints`, no startup DDL, advisory lock;
- official tables `checkpoint_migrations`, `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` вне Alembic/ORM;
- versioned HMAC-SHA256 Telegram thread identity с отдельным secret;
- partial state updates и `turn_count` для доказуемого восстановления;
- per-thread serialization без блокировки других threads;
- fail-closed startup/readiness и отсутствие in-memory fallback;
- strict primitive-only checkpoint deserialization policy.

Automated/live PASS: 82 offline tests + 6 integrations; setup twice; isolation; restart recovery; concurrent same-thread updates; Docker health; real FAQ 12:30; order/unknown; secret log scan. Владелец затем настроил постоянный HMAC secret, запустил backend и подтвердил `/start`, FAQ, order placeholder и unknown fallback — PASS. Codex эти ручные сценарии повторно не выполнял.

Постоянный `THREAD_ID_HMAC_SECRET` хранится только в ignored `.env` по подтверждению владельца. Не менять secret после появления persistent dialogs без отдельного плана ротации.

Открыто PERF-001: первый FAQ-запрос по наблюдению владельца занимает примерно 5–10 секунд, последующие быстрее; это повторялось на M3.1/M3.2. Причина не установлена. На будущем техническом этапе нужны безопасные duration metrics для LangGraph, embeddings, Qdrant retrieval, answer generation, checkpoint и Telegram send; не считать cold start/external connections доказанной причиной.

До M3.1 также прошло:

- read-only Google Sheets source и repeated live sync;
- OpenAI embeddings и grounded ChatOpenAI answers;
- Qdrant update `faq-001` без duplicate/re-embedding остальных;
- deactivate `faq-008` с удалением только одного FAQ point;
- active FAQ=9, metadata point=1;
- known/paraphrased/unknown threshold calibration;
- prompt injection/conflict/fallback;
- empty-source protection и failure recovery;
- unit/Qdrant/PostgreSQL/Docker regressions.

Владелец подтвердил Telegram E2E: bot отвечает на `/start` и FAQ. M2.3 сохранил включённый polling и сторонние HTTP logs, но централизованно удаляет token/API keys/Authorization/URL passwords из `msg`, `args`, object args и traceback. Live audit текущего container подтвердил `/getMe`, `/deleteWebhook`, `/getUpdates` status 200, timing fields и ноль secret hits.

## M2.1 решения

- `FaqSyncService.sync(allow_empty_source=False)` блокирует пустой source при непустом index.
- `python -m scripts.sync_faq --allow-empty-source` — единственный explicit opt-in полной очистки; metadata сохраняется.
- Stable UUID5/content hashes и upsert-before-delete остаются; tests доказывают recovery после embeddings/upsert/delete failures.
- Threshold `0.30` принят для текущего synthetic dataset (ADR-013), не универсален.
- `secrets/` игнорируется Git и Docker build context; credential mount read-only.

## Фактическое live состояние данных

- Google Sheets: `faq-001` answer = `12:30–23:00`; `faq-008 active=FALSE`.
- Qdrant collection `faq`: 9 FAQ points + 1 metadata point.
- `faq-008` отсутствует по source ID и в retrieval.
- Opening answer: «Ресторан открывается ежедневно в 12:30.»
- Deactivated reservation question: fixed fallback.
- Delivery FAQ продолжает отвечать по context.

Google Sheets изменял только пользователь. Codex использовал read-only adapter и самостоятельно строки не редактировал.

## Основные файлы

- `app/rag/sync_service.py` — guard/recovery algorithm.
- `scripts/sync_faq.py` — `--allow-empty-source`.
- `tests/unit/test_faq_sync.py` — fault injection.
- `tests/integration/test_faq_qdrant.py` — metadata/empty-source integration.
- `app/core/config.py` / `.env.example` — threshold `0.30`.
- `README.md` и ADR-012/013 — operator runbook/решения.

## Проверки

- Full offline: 45 PASS, 5 external skips.
- Qdrant integration: 3 PASS.
- PostgreSQL/Alembic: 2 PASS on dedicated test DB.
- Compose/health/CLI/mount/secret scans: PASS.
- Live Sheets/OpenAI/Qdrant: PASS.
- Telegram Bot API `getMe`: PASS на host и Docker.
- Telegram polling/chat E2E: PASS, подтверждено владельцем.
- Secure logging unit/live/error path: PASS; Qdrant integration 3 PASS.

Точные результаты реализации — `history/009_M3_2_report.md`; acceptance — `docs/DEVELOPMENT_STATUS.md` и `history/010_M3_2_acceptance_report.md`.

## Следующий безопасный шаг

1. M4 закрыт как READY; `search_menu`, `get_dish`, `calculate_cart`, backend adapter, migration `0002` и real stdio acceptance PASS.
2. Основная development-БД `restaurant` уже обновлена штатной командой `alembic upgrade head`: revision `0002 (head)`, точная схема `dietary_tags` и сохранность таблиц/counts проверены. Не повторять миграцию без отдельной причины.
3. Не подключать MCP к LangGraph автоматически. Следующий этап — M5 cart/confirmation, только по отдельному заданию владельца.
4. M7 должен добавить explicit `dietary_tags` в Sheets Menu sync; не выводить теги из ingredients/allergens.
5. PERF-001 перед оптимизацией требует измерений; orders/Calendar/admin sync остаются будущими этапами.
6. Основная development-БД уже содержит 15 synthetic DEV menu rows; повторное применение выполняется только явной командой `python -m scripts.seed_menu`.

## M4 handoff

- Dependency: `mcp==2.0.0`, lock 103 packages. Для этой версии adapter намеренно передаёт в `Client` explicit `stdio_client(StdioServerParameters(...))`.
- Runtime boundary: `app/menu` contracts/repository/service → `mcp_server` stdio tools → `app/mcp/MenuMcpClient`.
- PostgreSQL tool transactions выполняют `SET TRANSACTION READ ONLY`; price calculations — только integers/EUR.
- Limits: search 20 results; 10 tags; cart 20 lines; per-dish quantity 20 after duplicate aggregation; total 100 units.
- Real acceptance: isolated PostgreSQL, tools/list + all calls, safe failure, subprocess exit and no row-count side effect PASS. Позднее согласованный upgrade working development DB `0001 → 0002` также PASS; 13 таблиц и все row counts сохранены, `menu_items` оставалась пустой.
- M3.2 regression: 100 offline tests final, checkpoint/Qdrant/migrations integrations, Docker health/live FAQ/log scan PASS. Manual Telegram messages в M4 не отправлялись.

## DEV menu seed handoff

- `scripts.seed_menu` содержит 15 позиций европейского меню со стабильными UUID5 и owned source IDs `dev-menu-001`…`dev-menu-015`. Upsert atomic, сериализован PostgreSQL advisory lock и fail-closed при конфликте UUID/source ownership; произвольные строки не удаляются.
- Working DB `restaurant`: 15 seed rows, 15 distinct UUID, 15 distinct source IDs; categories `3/3/5/2/2`, одна unavailable позиция. Alembic остаётся `0002 (head)`.
- Идемпотентность фактически проверена повторным запуском: после первоначальных 15 inserts последующие runs возвращают `created=0`, `updated=15`, `total=15`.
- Existing `MenuMcpClient` smoke по working DB PASS для всех трёх tools, включая filters, deterministic subtotals, duplicate aggregation и safe unavailable rejection.
- M5 не начат: seed не подключает MCP к LangGraph, не создаёт cart/order/Calendar и не реализует Sheets Menu sync.

## Состояние Git после handoff

Владелец выполнил commit и push M4 и DEV Menu Seed. До M5 analysis ветка `main` была чистой; local HEAD, tracking `origin/main` и фактический remote SHA совпадали: `c638a91`. После analysis изменены только обязательные status/handoff docs и history artifacts; application code, schema и working data не менялись.

## M5 analysis handoff

- M5 implementation не начата. Предлагается stateful deterministic order dialog поверх existing LangGraph + official PostgreSQL checkpointer; отдельный persistent cart/table в M5 не нужен.
- State должен содержать только JSON-safe values: `{dish_id: str, quantity: int}` cart rows, dialog step, bounded candidates, contacts, quote/confirmed snapshots, revision, confirmation key, `last_processed_update_id` и cached response. UUID/datetime сохранять строками, деньги — integer minor units.
- Menu lookup/details/quote идут через `MenuMcpClient`; `calculate_cart` обязателен для view/summary/confirm. Cart/contact mutation не выполняется при MCP failure. Перед confirm повторно читать quote + delivery fee и требовать reconfirm при изменении.
- M5 не пишет `orders`, `order_items`, `calendar_jobs`; confirmed draft живёт в checkpoint и пригоден для M6. Повторный confirm возвращает тот же result/key; edit после summary/confirm инвалидирует quote/confirmation и создаёт новую draft revision.
- Переключение в FAQ сохраняет cart/dialog state; после FAQ следующий order action продолжает workflow. Confirmation/cancel/contact capture должны быть deterministic, без LLM. Свободный ambiguous input приводит к clarification, не к mutation.
- Blocking owner decisions перед реализацией: разрешить optional/empty query для existing `search_menu` ради full-menu browse; определить `delivery_fee_minor` и его DEV configuration; подтвердить delivery/contact/requested-time semantics; подтвердить хранение PII в checkpoint и lifecycle очистки; подтвердить deterministic-only M5 parser.
- Полный analysis: `history/016_M5_analysis_report.md`. Tests в analysis task NOT RUN; Git/remote и DB diagnostics read-only PASS.

## M5 implementation handoff

- `app/orders` теперь содержит typed contracts, limited structured OpenAI intent extractor, pure cart operations, delivery/time/contact validation, read-only settings repository и orchestration через existing MCP client.
- `app/agent` хранит M5 draft в official checkpoint. Telegram `update_id` проходит в graph; cache/high-watermark защищают exact duplicate и older/out-of-order update, entries ограничены 32. HMAC derivation и same-thread lock не изменены.
- `search_menu.query` optional; empty browse возвращает до 20 available dishes deterministic order. Три tool names и M4 bounds/filters сохранены.
- Main development DB: Alembic `0002`, 15 DEV menu rows, `restaurant_settings.delivery_fee_minor=350`; `orders=0`, `order_items=0`, `calendar_jobs=0`. Setting — runtime data, не migration/default.
- M5 confirmation создаёт только immutable checkpoint snapshot с stable key. Exact user phrase обязательна; fresh MCP quote + fee сравниваются перед confirmation. M6 должен снова проверить и durable-save order.
- Automated: unit 113 PASS; full host 113 PASS/8 external skips; isolated Docker PostgreSQL integration 5 PASS; live structured OpenAI intent PASS; Docker frozen build, lock, health and startup log checks PASS. Итоговые команды и snapshot описаны в `history/017_M5_report.md`.
- M5 не READY до manual Telegram E2E владельца. Рекомендуемые сценарии: menu/search/detail; natural multi-item add; ambiguous selection; increment/set/decrement/remove/clear; FAQ во время cart и contact flow; invalid phone/address; vague/past and exact time; backend restart recovery; changed quote reconfirm; exact/repeated confirmation; cancel clears unconfirmed PII.
- До production остаются открыты checkpoint PII retention/pruning и distributed coordination; deployment должен оставаться single backend/poller. PERF-001 также открыт.
- Не начинать M6, не создавать business order/Calendar side effects и не выполнять commit/push без отдельного разрешения.

## M5 manual defects diagnostic handoff

- Manual Telegram E2E открыл DEF-M5-001…005; M5 переведён в **IN PROGRESS**. Fixes не реализовывались.
- Blocker DEF-M5-001 вызван unconditional immutable guard после `confirmed`, отсутствием `new_order` action и тем, что `/start` не проходит через AgentService. Для нескольких confirmed заказов без business order table требуется bounded checkpoint queue/archive; размер и `/start` semantics должен подтвердить владелец.
- DEF-M5-002 воспроизведён live read-only: extractor → `брускетты`, MCP search → zero; `рататуй` найден. Рекомендуется typed canonical `lookup_query` + existing substring search + PostgreSQL Russian FTS fallback, а approximate/ambiguous candidates всегда подтверждать. PostgreSQL diagnostic показал canonical query + Russian FTS для тестовых `брускетта`, `греческий салат`, `рататуй`, `креветка` — 4/4 match. Не добавлять dish-specific aliases.
- Batch add уже откладывает mutation до resolution всех items, но pending clarification теряет другие элементы multi-item proposal; fix должен хранить bounded pending batch и применять его атомарно только после всех уточнений.
- Time parser принимает документированные exact forms и корректно отклоняет vague/past; конкретный неудачный manual input не известен. Рекомендуется structured parse result, optional «в», ясные error reasons и DST-aware validation; решение по time-only input требует владельца.
- Vague FAQ «Как работает ресторан?» корректно route в FAQ и retrieve `faq-001`, но grounded answerer safe-fallback из-за семантической неоднозначности. Рекомендуется clarification, а не reinterpretation; изменение ADR-011 fallback semantics требует явного разрешения.
- Repeat confirm сохраняет existing snapshot/key по коду; новые tests должны доказать deep equality для duplicate update, same text/new update и restart.
- Диагностика: targeted 24 tests PASS; application code/schema/data unchanged. Полный отчет: `history/018_M5_defects_analysis_report.md`. M6 не начинать.

## M5 defect fixes handoff

- `new_order` поддерживает «Новый заказ», «Оформить еще один заказ», «Хочу заказать еще». Current confirmed snapshot валидируется и переносится в FIFO `confirmed_order_archive`; active draft очищается. Максимум пять archive/current snapshots на thread. `/start` не меняет checkpoint; cancel не удаляет confirmed snapshots.
- Для M6 FIFO handoff — `confirmed_order_archive` oldest-first, затем текущий `confirmed_order`. Confirmation keys и snapshot contents не переписываются. Durable `orders`/`order_items` по-прежнему отсутствуют.
- Resolver сохраняет original Russian form и canonical lookup query, использует substring/exact search и PostgreSQL Russian FTS. Full pending batch переживает несколько numbered clarifications; mutation происходит только после resolution всех items.
- Delivery UI: inline «Как можно скорее» и «Выбрать дату и время»; ручной ввод только `ДД.ММ.ГГГГ ЧЧ:ММ`, future `Europe/Madrid`. Calendar/time-slot picker и сложный NLP отложены.
- FAQ clarification разрешён ADR-011 только при relevant context + ambiguous meaning. Threshold и grounded fallback не ослаблены.
- Automated final: unit 128 PASS; host full 128 PASS/8 skips; isolated Docker full 136 PASS, включая real MCP stdio/PostgreSQL/checkpoint/Qdrant; live OpenAI morphology 4/4 и live FAQ clarification PASS; build/health/lock/diff PASS. Main DB invariants: `0/0/0/15/350` для orders/order_items/calendar_jobs/menu_items/delivery fee.
- M5 остаётся **IN PROGRESS** до owner manual Telegram E2E. Не начинать M6, не commit/push без разрешения.

## M5 manual E2E round 2 diagnostic handoff

- DEF-M5-006: `awaiting_confirmation` сейчас не перехватывает confirm/edit/cancel до LLM; «нет» отсутствует среди deterministic aliases и может route в FAQ. Рекомендуется stage-local mapping: «нет»/«изменить заказ» → edit, «отмена» → cancel, плюс inline buttons. Confirm должен продолжать использовать existing fresh quote/fingerprint logic.
- DEF-M5-007: для «Убери одну брускету» LLM предложил decrement с canonical `брускета`, но MCP/FTS не нашли dish. Dialog создал `dish_not_found` clarification без изменения cart; именно его Telegram send упал с `ConnectError`. Minimal typo support следует ограничить блюдами active cart и всегда требовать numbered confirmation — никогда не применять uncertain fuzzy match молча.
- DEF-M5-008: первый confirm durable-сохранился до сбоя `sendMessage`; повтор вернул тот же confirmed result. Replay/checkpoint logic менять без причины не следует. Нужны centralized safe send, bounded retry только для однозначно pre-delivery connect failures, PTB error handler и safe delivery telemetry; durable outbox/order side effects остаются вне M5.
- Recommended edit UX: после «Изменить» выбрать `Корзина / Имя / Телефон / Адрес / Время / Вернуться к итогу`; менять только выбранное поле, инвалидировать quote и после любой mutation формировать новую summary с explicit confirmation. Confirmed archive не затрагивается.
- Targeted existing regression: 29 PASS. Application code/schema/data не менялись в diagnostic task. Полный evidence и acceptance plan: `history/020_M5_round2_diagnostics_report.md`.
- M5 **IN PROGRESS**. Ждать owner approval на fixes; M6, commit и push запрещены.

## M5 round 2 fixes handoff

- Summary callbacks encode only `order:<action>:<draft_revision>`. Handler forwards them through `AgentService.handle_message_result`; same per-thread lock/checkpoint/replay path applies. `OrderDialog` rejects mismatched stage/revision before mutation and returns controls for current state.
- Edit stages: choice → cart or one validated contact/time field → fresh summary. Cart edits retain contacts and expose «Вернуться к итогу»; real mutation bumps revision. Cancel requires `cancel_yes`; `cancel_back` restores unchanged summary. Confirm retains fresh MCP quote/fee/fingerprint logic and price change now bumps revision before reconfirm.
- Stage-local text aliases: `Подтверждаю`/`подтвердить`, `нет`/`изменить заказ`, `отмена`/`отменить`; no LLM/FAQ at `awaiting_confirmation`. «нет» outside that stage remains ordinary classified text.
- Typo fallback is cart-only, strict and bounded. It never auto-selects: a close unique item becomes numbered `PendingBatch` clarification; weak/tied strings return no match. Menu-wide fuzzy/pg_trgm/aliases were not added.
- `safe_send_reply` is used by text, `/start`, callbacks. It retries only chained `httpx.ConnectError` once (two attempts total), never retries ambiguous timeout, never rolls back checkpoint, and logs no message/chat/PII/token. PTB error handler is registered. No durable outbox.
- Automated final: targeted 43 PASS; host 142 PASS/8 skips; isolated Docker 150 PASS; build/health/lock/diff/log/secret checks PASS. Development invariants remain `15/350/0/0/0`. Full report: `history/021_M5_round2_fixes_report.md`.
- M5 remains **IN PROGRESS** pending owner manual Telegram round 3. Do not start M6 or commit/push without separate approval.

## M5.2-A1 handoff

- `new_order`, `clear` и `cancel` при непустом unconfirmed cart теперь только создают optional typed `pending_destructive_action` с return stage и переходят в соответствующую confirmation stage. Cart, contacts, quote, revision и confirmed archive в этот момент не меняются.
- Telegram показывает revision-bound confirm/decline callbacks. Для нового заказа это `confirm_new_order` / `keep_current_order`; clear и cancel используют свои deterministic confirmations. Confirm вызывает существующую mutation ровно после актуального callback, decline восстанавливает return stage. Старые callbacks отклоняются, duplicate Telegram update обслуживается existing bounded replay cache.
- Confirmed state не считается active draft: штатный `new_order` после confirmation по-прежнему архивирует immutable current snapshot и открывает пустой draft. Legacy checkpoints без нового optional key читаются через `state.get()` и получают защиту при первом таком действии.
- Safe exact rules: «Заказ» → clarification без mutation; «Хочу оформить заказ» → checkout; «Покажи мой заказ» → view cart; «Новый заказ» при active draft → confirmation barrier.
- M5.2-A1 verification: targeted 52 PASS; all unit 151 PASS; host 151 PASS/8 external skips; compile/diff PASS. Host `uv lock --check` NOT RUN (`uv` отсутствует); lockfile не менялся. Integration/external services NOT RUN. ContextBuilder/history/new LLM contract/order status/catalog/M6 остаются вне A1 и относятся к отдельному M5.2-A2 либо будущим задачам.
- M5 всё ещё IN PROGRESS. Следующий шаг — owner manual Telegram acceptance A1; не commit/push и не начинать M6 без отдельного разрешения.

## M5.2-A1 confirmation session fix handoff

- `PendingDestructiveAction` теперь обязательно содержит 12-character URL-safe `confirmation_id`. Новый pending request всегда генерирует новый ID без изменения `draft_revision`.
- Destructive callback data имеет формат `order:<action>:<revision>:<confirmation_id>`; остальные callbacks сохраняют старый трехчастный формат. `AgentService` передает callback ID в optional state key и возвращает current pending ID для построения Telegram markup.
- `OrderDialog._validate_callback()` для `confirm_new_order`, `confirm_clear`, `keep_current_order`, `cancel_yes`, `cancel_back` требует совпадения action/stage/revision/session. Pending без session (legacy in-flight confirmation) не выполняется и безопасно возвращает `stale_callback`; старые checkpoints вне такой transient stage совместимы без migration.
- Текст «Начать новый заказ» / «Очистить корзину» / «Да, отменить» в confirmation stage не подтверждает mutation: destructive confirm/decline выполняются только callback-кнопкой.
- Test evidence: request1→decline→request2 с одинаковыми stage/revision отклоняет старую session и принимает новую для all three actions; duplicate update выполняется once; rebuilt graph + same saver восстанавливает pending session; targeted 61 PASS, unit/full host 160 PASS, 8 external skips.
- Не менялись MCP, DB/schema/config/dependencies. M5 remains IN PROGRESS; M5.2-A2/M6 не начинать, commit/push запрещены без отдельного разрешения.

## M5.2-A2 analysis handoff

- Read-only analysis выполнен на `main` / `db0fbca3cd86e9e3a0a0c16c6e5279b9430271a4`; local `origin/main` совпадал с HEAD. `docs/M5_2_DESIGN_HANDOFF.md` найден как untracked owner-provided design input и не редактировался.
- Current checkpoint не содержит conversation history: только последнее `user_message`, transient proposal/callback, order data и до 32 replay responses. Replay responses нельзя давать LLM: они могут содержать summary PII и не содержат user/callback semantics.
- Existing extractor получает только current raw message. Validated contacts/full checkpoint ему не передаются, но это не гарантирует отсутствие PII, если пользователь сам вводит имя/адрес/телефон в arbitrary free text. Regex-only redaction недостаточен.
- Минимальная граница A2: pure allowlist `ContextBuilder` в orders boundary, typed `ExpectedInput`, trusted public last-dish label/server-side ID, максимум 10 semantic events / 5 exchanges без raw text, discriminated `action/clarify/unsupported` outcome и stage-specific LLM action allowlist. Dish IDs/callback actions/state mutations остаются backend-only.
- Generic `pending_clarification` должен иметь отдельный short session, allowed resolutions, return stage и draft revision. Он не заменяет `PendingBatch`, не сосуществует с actionable A1 destructive pending и не использует будущий A4 summary session.
- Required current gaps: «Покажи салаты» при сборе имени сейчас может сохраниться как имя; «этого блюда» не имеет referent; retrospective phrase может ошибочно стать add; previous-order query не имеет truthful typed action; FAQ interleaving распознается узким heuristic.
- Вариант B A4 сохранен как future constraint: `summary_session_id` независим от `draft_revision`, A1 `confirmation_id` и A2 clarification session. A2 не реализует `ui_view`, CatalogController, summary session или images.
- Рекомендуемые increments: A2.1 contracts/context/history/typed extractor, затем A2.2 clarification/required scenarios/Telegram choices. До реализации владелец должен подтвердить PII policy, history bounds, clarification buttons, previous-order wording и formal A1 manual status.
- Fresh checks: targeted unit 68 PASS; all unit 160 PASS. PostgreSQL/MCP/Qdrant/Docker/live OpenAI/Telegram NOT RUN. Полный отчет: `history/025_M5_2_A2_analysis_report.md`.
- Следующий безопасный шаг — review/owner decisions и отдельный implementation prompt только для A2 increment. M5 остается IN PROGRESS; M6/M7 не начинать.

## M5.2-A2.1 implementation handoff

- `app/orders/context.py` теперь строит `OrderContext` только из explicit `ContextSource`: stage/expected input, cart counts, LLM action allowlist, typed recent events, trusted public dish label и confirmed counts. Full checkpoint, contacts, UUID/IDs, callback/session values, quote/snapshot bodies и replay responses не передаются.
- `LlmOrderIntentExtractor.extract(message, context)` возвращает strict `ActionOutcome | ClarifyOutcome | UnsupportedOutcome`. Callback-only/confirm/edit actions исключены из LLM allowlist; adapter создает legacy `OrderIntentProposal` только после schema, PII-output и stage allowlist validation.
- Contact stages полностью обходят contextual extractor. Exact actions и safe category/FAQ guards выполняются до field capture; «Покажи салаты» сохраняет `collecting_name`, а реальное имя после этого принимается штатно. Obvious-sensitive question на contact stage не отправляется в FAQ/LLM.
- Semantic history — до 10 JSON-safe FIFO events `{source, semantic, outcome, optional trusted dish_name}`. Raw text/response/PII/IDs отсутствуют. Graph добавляет event в тот же terminal checkpoint update, replay не добавляет duplicate; callbacks представлены смыслом без payload. New order reset удаляет старую transient history/referent.
- Existing A1 destructive sessions, replay, pending batch atomicity, cart/MCP bounds/pricing, confirmation and immutable archive unchanged. No migration/dependency/callback protocol/business rows/Calendar changes.
- Automated: compile PASS; A2.1 unit 12 PASS; all unit/full host 172 PASS, external integrations 8 SKIP because `TEST_*` URLs absent; changed-file Ruff and diff check PASS. Live OpenAI/Telegram NOT RUN by task. Real structured schema compatibility therefore remains owner acceptance risk.
- A2.2 retains persistent clarification, previous-order and stable referent resolution. A3/A4/A5/M6 remain forbidden without separate prompt. Full report: `history/026_M5_2_A2_1_report.md`.

## M5.2-A2.1 Live E2E preparation handoff

- Safe live startup не выполнялся. Configured `.env` указывает на non-test Compose PostgreSQL/Qdrant, а все `TEST_*` URLs отсутствуют. Использовать working database для acceptance запрещено; runtime business data не читались и не менялись.
- Docker CLI сейчас непригоден: `docker --version`, `docker compose version/config/ps` завершаются `snap-confine` capability error о недоступном `cap_dac_override`. До исправления этой host-проблемы Compose smoke невозможен.
- Config-only readiness: `.env` валидируется `Settings`; Telegram/OpenAI/HMAC/PostgreSQL/Qdrant values присутствуют без раскрытия значений; required Python packages установлены. `.env` permissions обнаружены как `0664` и должны быть ужесточены владельцем до live использования.
- Offline structured-output precheck PASS: `ContextualIntentResult` генерирует strict schema с discriminator и тремя variants; `ChatOpenAI.with_structured_output(..., method="json_schema", strict=True)` binding создается с synthetic key без network. Реальная OpenAI API compatibility остается NOT VERIFIED.
- Fresh diagnostic tests: `tests/unit/test_order_context.py` — 12 PASS; `test_order_dialog.py + test_agent_replay.py` — 46 PASS; `git diff --check` PASS. `pip check` NOT RUN (нет module `pip`), `uv lock --check` NOT RUN (`uv` отсутствует).
- Correct runtime entrypoint: `docker compose up --build -d backend` (dependencies start automatically) либо host `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000`. MCP не запускается отдельным daemon: backend создает `python -m mcp_server` через stdio при menu operations.
- Перед E2E создать test-only environment, isolated Compose project/volumes, применить Alembic/checkpoint setup/menu seed/delivery setting только к test DB, исключить одновременный Telegram poller, затем проверить health/logs и manual scenarios. Не использовать `down -v` без отдельного решения об удалении test volumes.
- Матрица READY/BLOCKED/NOT VERIFIED, точные команды запуска/остановки, log runbook и Telegram checklist находятся в `history/027_M5_2_A2_1_live_e2e_preparation_report.md`. M5 остается IN PROGRESS; M6 не начинать.

## M5.2-A2.1 routing diagnostic handoff

- Pre-extractor FAQ для исследуемой фразы возможен в `collecting_*` из-за `_looks_like_faq()` (`?` + буква). В `idle`/`awaiting_confirmation` вызывается contextual extractor.
- Valid fake `ActionOutcome(view_cart)` проходит adapter/dialog; action есть во всех relevant allowlists. Offline: idle/order, awaiting_confirmation/order, collecting_name/FAQ with zero extractor calls.
- Предыдущий exact ответ на «Заказ» кодом не воспроизводится в contact stage, поэтому live route не доказан. Тот же fallback также возвращают FAQ, unknown и graph/agent failures.
- Proposed fix не реализован: cart-aware deterministic retrospective `view_cart` guard до contact FAQ heuristic; добавить graph sequence и route/error regressions.
- Application code/tests/schema/dependencies не менялись; 56 tests PASS через system Python. Отчет: `history/028_M5_2_A2_1_message_routing_diagnostics_report.md`. Не начинать fix/M6 и не commit/push без approval.

## M5.2-A2.1 targeted live diagnostic handoff

- Existing logs cannot establish the old event: no local logs, Docker CLI blocked by `snap-confine`, and prior records lacked outcome/route correlation.
- Temporary enum-only logs are installed: `llm_called`, `llm_result`, `llm_error`, `final_route`, `fallback_reason`. No message, prompt, free-form output, PII, IDs or secrets are recorded.
- Business behavior unchanged. Compile/diff PASS; 65 targeted tests PASS. Python 3.10 cannot collect existing logging tests (`datetime.UTC`); project 3.12 interpreter symlink is broken.
- Restart backend and repeat the target Telegram message once. Inspect only five diagnostic message names documented in `history/029_M5_2_A2_1_targeted_live_diagnostics_report.md`.
- Do not implement a fix or commit/push until the fresh diagnostic tuple is reviewed. Remove temporary instrumentation after diagnosis.

## M5.2-A2.1 OpenAI invalid-request handoff

- Live result proves failure inside `self._structured.ainvoke()` before outcome: `OpenAIInvalidRequestError` → fail-closed unknown → unsupported fallback.
- Runtime config: `gpt-4.1-mini`, default Chat Completions endpoint, `json_schema`, `strict=True`, discriminated `ContextualIntentResult`; locked SDK versions `langchain-openai 1.8.0`, `openai 3.52.0`, `langchain-core 1.8.1`.
- Static schema inspection found no conclusive strict-schema violation. Prior logs discarded API status/code/type/param, so concrete rejection is not yet known.
- Temporary safe fields now expose only `llm_http_status`, allowlisted `llm_api_code/type/param`; never message/body/request/response/IDs.
- Rebuild and repeat once; inspect only `Order intent extraction failed`. 65 targeted tests and diff PASS. Full report: `history/030_M5_2_A2_1_openai_invalid_request_diagnostics_report.md`.
- Do not change prompt/routing/business logic or commit/push before reviewing the API fields.

## M5.2-A2.1 Structured Outputs compatibility handoff

- Root cause confirmed at OpenAI response schema: actual bound+SDK schema for domain discriminated union contained rejected `oneOf/discriminator/default` and length/item/range keywords; live API returned HTTP 400 at `response_format`.
- Extractor now binds a flat constraint-free `ApiContextualIntentResult` under the same `gpt-4.1-mini` / `json_schema` / `strict=True` configuration.
- DTO fields are all required and objects have `additionalProperties=false`; nullable fields use supported `anyOf`. API DTO is immediately mapped into existing strict domain outcomes, preserving all bounds/action rules and fail-closed behavior.
- New regression extracts on-wire schema from the real binding via SDK conversion and checks forbidden keywords plus strict required properties. Domain revalidation rejects out-of-range values.
- Targeted 67 PASS; context 14 PASS; Ruff/compile/diff PASS. Full host unit unavailable because project Python 3.12 interpreter is missing and system 3.10 lacks required packages/features.
- Rebuild backend and send the target Telegram phrase once; expect no invalid-request record and structured result. Full report: `history/031_M5_2_A2_1_structured_outputs_compatibility_fix_report.md`. No commit/push.

## M5.2-A2.1 ValidationError diagnostic handoff

- Live quantity-change request reached LLM but raised Pydantic `ValidationError` before outcome; previous record lacks field/rule.
- Current adapter accepts synthetic `set_quantity` quantity 2. Null quantity fails root `value_error` from domain model validator; quantity 21 fails `items.0.quantity/less_than_equal`.
- Temporary log field `llm_validation_errors` contains only bounded `{loc,type}`; Pydantic input/ctx/url/message and user/LLM data are excluded.
- Targeted 67 PASS; Ruff/compile/diff PASS. Rebuild, repeat once, and inspect only `Order intent extraction failed`.
- No functional fix until loc/type confirms the exact rule. Report: `history/032_M5_2_A2_1_validation_error_diagnostics_report.md`. No commit/push.

## M5.2-A2.1 bounded validation recovery handoff

- Prior root ValidationError is most consistent with a model-level `ActionOutcome` rule, but the old run had no pre-domain marker, so API parse vs domain conversion and the payload/rule are not proven. Safe pre-domain diagnostics now emit typed kind/action, items count, aggregate quantity flags and a shared fixed rule code only.
- Shared rule classifier is also used by the existing domain validator, preserving behavior/messages and avoiding diagnostic drift.
- Extractor retries at most once only for four repairable parsed-DTO rules: missing items, wrong single-item count, missing set quantity, missing search selector. Retry sends the same safe context/message plus only `VALIDATION_RULE`; never the invalid payload.
- Result is revalidated through domain contracts, output PII guard and stage allowlist. API/network errors, quantity bounds and second failures do not retry and fail closed. No side effect occurs before success; replay remains exactly once.
- Tests: 22 context PASS, 77 affected PASS, 95 expanded PASS; Ruff/compile/diff PASS. One live Telegram test remains. Report: `history/033_M5_2_A2_1_validation_recovery_report.md`. No commit/push.

## M5.2-A2.1 DTO normalization/debug handoff

- Confirmed live failure was valid `add` plus irrelevant selectors. Adapter now normalizes by action before domain validation: item payload vs menu selectors vs parameterless payload. It never rewrites action/items/quantity or fills missing values.
- Irrelevant fields no longer trigger validation/retry. Required data, quantity bounds, unknown/contradictory DTO, stage allowlist and PII remain fail closed; bounded retry still handles only true missing/count rules.
- Raw DTO PII gate runs before normalization. API field descriptions and prompt document field ownership plus add increment vs set final quantity without changing model/strict schema.
- `LLM_DEBUG_RESPONSE_JSON` is off by default, effective only in development/dev/local, and logs max-4000 parsed redacted DTO per attempt. Production is forced off; prompts/raw responses/user text/PII/secrets are excluded.
- Tests: 31 context PASS; 113 expanded affected PASS; Ruff/compile/diff PASS. Live acceptance pending. Report: `history/034_M5_2_A2_1_dto_normalization_debug_report.md`. No commit/push.

## M5.2-A2.2 multi-action handoff

- OpenAI API contract теперь имеет backward-compatible single `kind=action` и отдельный flat `kind=actions` с ordered `operations`; bound schema остается strict-compatible, без API discriminated union/unsupported constraints. Multi-action domain scope: 2–8 операций `add`, `set_quantity`, `decrement`, `remove`; остальные actions остаются single.
- `safe_extract()` возвращает `OrderActionPlan` только после validation каждой operation, raw DTO/output PII guards и current-stage allowlist. Existing bounded repair retry не расширен: только прежние fixed missing/count rules, максимум два LLM calls.
- Dialog разрешает все items authoritative menu/MCP path до mutation. Pending ambiguity хранит весь plan и nested resolved IDs. Unknown/ambiguous/unavailable/limit/conflict result не идет в FAQ и не меняет cart. Cross-operation повтор одной dish отклоняется; unchanged/unmentioned dishes сохраняются.
- Valid plan применяется ordered к local candidate cart и публикуется одним terminal graph update; single actions, A1 destructive confirmation, replay, FAQ, MCP contracts, DB schema, Telegram callback/UI и OpenAI model не изменены. Semantic history записывает `cart_batch` без raw text.
- Persistence fault injection подтверждает old-or-complete terminal state, никогда промежуточную operation. Official LangGraph pending write может восстановить весь batch после final `aput` failure; strict rollback-to-old требует отдельной checkpointer transaction architecture и не входит в A2.2.
- Verification: targeted 89 PASS; available host unit subset 161 PASS; Ruff/format/compile/diff PASS. Full suite collection blocked system Python 3.10/missing locked packages; Docker CLI по-прежнему blocked `snap-confine`. Live OpenAI/Telegram NOT RUN. Report/snapshot: `history/035_M5_2_A2_2_report.md` / `history/035_M5_2_A2_2_snapshot.zip`.
- Manual next step after rebuild: prepare cart with salmon ×2, lemonade ×3, salad ×1; send «Лосося оставь одну порцию вместо двух, а лимонадов сделай четыре. Салат не трогай» once. Expect salmon ×1, lemonade ×4, salad ×1 and no FAQ fallback. Do not start M6 or commit/push automatically.

## M5.2-A2.2 quantity validation handoff

- Root cause: recognized `quantity_out_of_range` was diagnostic-only. Adapter still constructed bounded domain items, `ValidationError(less_than_equal)` escaped extractor, and `safe_extract()` returned unknown without clarification; graph selected unknown/FAQ fallback.
- `api_result_to_outcome()` now returns typed backend `ValidationOutcome(quantity_out_of_range)` only when a parsed single/multi item explicitly exceeds 20. Raw DTO PII guard runs first. No API schema/prompt/model change and no retry.
- `safe_extract()` maps that outcome to an order clarification with exact safe message. Because clarification is present, `OrderDialog.classify()` selects `order`; handle returns response/error only, so original cart/revision remain unchanged and MCP is not called.
- Domain `ProposedItem.quantity ge=1/le=20` remains unchanged. Quantity 20 PASS; 21/25 return specific response. Below-minimum and unrelated Pydantic errors keep generic fail-closed behavior.
- Verification: affected 94 PASS; available unit subset 166 PASS; Ruff/format/compile/diff PASS. Live retry pending. Report/snapshot: `history/036_M5_2_A2_2_quantity_validation_report.md` / `history/036_M5_2_A2_2_quantity_validation_snapshot.zip`. No commit/push.

## M5.2-A2.2 acceptance closure / next increment handoff

- Owner-confirmed live Telegram: Test 10 two `set_quantity` PASS, cart total 48,50 EUR; Test 11 `add+remove+add` with unknown Margherita PASS, cart unchanged; Test 12 `remove+add+set_quantity` with untouched lemonade PASS, cart total 96,00 EUR; Test 13 conflict on salmon PASS by bot response only, cart was not separately rechecked; Test 14 quantity >20 PASS after `ValidationOutcome`, cart unchanged and order-specific response.
- A2.2 status is now **LIVE ACCEPTED**, including quantity validation closure. Do not infer additional live verification beyond the five statements above.
- Overall M5 remains **IN PROGRESS**. M6 was not started. A3/A4/A5 were not started.
- A2 design review: generic `pending_clarification` **NOT IMPLEMENTED**; previous dish referent **PARTIAL** (trusted public label/history, no backend referent ID/resolver); previous-order questions **PARTIAL** (snapshot facts/count only, no typed action/handler); checkout context **PARTIAL** (stage/expected input/contact preservation, no suspension/navigation context); FAQ/order state preservation **IMPLEMENTED for current text flow**; `expected_input` **PARTIAL** (stage-derived only).
- Code/test evidence: `ClarifyOutcome` is immediately mapped to one-turn unknown clarification; `AgentState` has no pending clarification. `ContextBuilder` includes stage-derived expected input, bounded semantic history, last public dish label and confirmed snapshot facts. `test_retrospective_clarification_does_not_mutate_cart`, `test_contact_navigation_and_faq_never_reach_contextual_extractor`, `test_faq_during_checkout_preserves_order_state`, semantic-history/replay and new-order reset tests cover current boundaries. No regression exists for «этого блюда» or truthful previous-order response.
- Recommended next increment: **M5.2-A2.3 Semantic Continuation Closure** before A3. Scope only typed pending clarification/continuation/reset, backend-only dish referent with safe LLM label, truthful checkpoint-bounded previous-order query and required regressions. Do not mix A3 catalog/UI, A4 summary/checkout suspension, A5 images or M6 persistence.
- Dependency rationale: A3 will add `ui_view`/navigation context; A4 depends on it for checkout suspension and separately requires summary session variant B. Stable semantic continuation/referent state should be established first so clarification, catalog view and summary sessions remain independent from `draft_revision` and A1 `confirmation_id`.
- Known persistence limit unchanged: final saver failure may recover old state or the entire terminal pending write, never a per-operation partial batch; guaranteed rollback-to-old requires separate checkpointer transaction architecture.
- Documentation-only task: no application/tests/dependencies/schema changes; tests NOT RUN; `git diff --check` PASS. Report/snapshot: `history/037_M5_2_A2_2_acceptance_closure_report.md` / `history/037_M5_2_A2_2_acceptance_closure_snapshot.zip`. No commit/push.

## M5.2-A2.3 semantic continuation handoff

- Implemented typed optional `pending_clarification` in official checkpoint state. It contains only fixed reason, bounded allowlisted choices, return stage and 12-character session ID. `OrderContext.expected_input` becomes `clarification_choice`, and LLM actions are restricted to stored choices.
- Mandatory «Заказ» continuation now supports Telegram buttons and free text. Callback reuses existing revision/session envelope and is protected by replay/stale checks. Topic switch/FAQ/cancel/new order clear semantic pending; A1 destructive confirmation remains higher priority.
- Stable `last_referenced_dish_id` is backend-only and is set after catalog resolution. Details/allergens use fresh `get_dish`; missing referent asks for a dish name and then reuses existing dish ambiguity resolver.
- `previous_order` handles the three agreed phrases deterministically and is also in the contextual action allowlist. It reports only confirmed checkpoint facts without contacts and explicitly denies knowledge of placement/preparation/delivery before M6.
- No DB schema, dependencies, MCP contracts, OpenAI model, cart bounds, A1 confirmations or A2.2 atomic execution changes. A3/A4/A5/M6 not started; M5 remains IN PROGRESS.
- Verification: changed-file Ruff PASS; affected unit/regression 118 PASS; compile PASS. Full host suite cannot collect under available Python 3.10/missing dependencies; project Python 3.12 venv symlink is broken. Docker, PostgreSQL/MCP integration, live OpenAI and Telegram NOT RUN.
- Next: rebuild/fix Python 3.12 runtime, run full host suite, then one short live acceptance sequence for clarification callback/free text, referent, previous-order truthfulness and A1/A2.2 smoke. No commit/push.

## M5.2-A2.3 deterministic checkout analysis handoff

- Owner accepted a new boundary: every ordinary text update in `collecting_name/phone/address/time` and `collecting_edit_*` is only the expected field value. No contextual extractor, FAQ embeddings/answerer or other LLM call is permitted. Only allowlisted Telegram callbacks can control checkout.
- Current root cause is code-confirmed: name validator accepts the all-letter continuation phrase; question heuristic then routes the next phone-stage question into FAQ; a later phrase fails phone validation. Existing tests explicitly require FAQ/navigation during checkout and must be reversed under ADR-024.
- Current PII boundary is partly sound: `ContextBuilder` excludes contacts, raw state, responses/replay and snapshot bodies; semantic history stores only `contact_input`. But FAQ currently receives checkout questions, and checkpoint versions retain raw `user_message`, contacts and PII-bearing summary/replay responses. The latter is storage/retention, not an observed LLM path.
- Minimal implementation plan: contact-stage routing gate before all text classifiers; empty contact-stage LLM allowlist; callback-only `cancel_checkout`; checkpointed checkout session ID reused in the existing four-part callback envelope; validate action + stage + revision + session; cancellation preserves cart, clears all unconfirmed contacts/quote, returns idle, and is distinct from destructive A1 cancel.
- Existing phone/time validation, edit buttons/return-to-summary, explicit confirm, replay/per-thread locking, A1 barriers and A2.2 atomicity remain. Name/address validators need deterministic Unicode/control-character hardening only; no semantic name/address verification.
- Conflicts to update at implementation: architecture contact guards, `M5_2_DESIGN_HANDOFF` FAQ/navigation checkout rows and acceptance #7, ADR-021 wording, plus old FAQ/navigation checkout tests. Do not start A3/A4/A5/M6.
- Analysis evidence: 2 focused existing tests PASS; probe confirms the continuation phrase is currently accepted as name, free text rejected as phone, and newline currently collapsed into an address. No application/test/schema/dependency changes. Await owner approval of the plan before implementation; no commit/push.

## M5.2-A2.3 deterministic checkout acceptance handoff

**Статус:** **ACCEPTED (LIVE acceptance)**, 2026-11-19.

- ADR-024 реализован. В `collecting_name/phone/address/time` и `collecting_edit_*` ordinary text рассматривается только как ожидаемое поле. Contact gate расположен до deterministic intent, pending continuation, FAQ и contextual extractor; contact-stage LLM allowlist пуст.
- Новый checkout один раз показывает согласованное PII notice, затем existing sequence. Edit warning не повторяет. Unicode NFC validators поддерживают international names/addresses; phone ограничен ASCII 7–15 digits с optional leading `+`; semantic verification не выполняется.
- Telegram показывает session-bound «Отменить оформление» на всех восьми contact stages; time buttons используют тот же checkout session. Cancel сохраняет cart, очищает contacts/quote/pending/session, возвращает idle и не вызывает A1 destructive cancellation.
- `checkout_session_id` — optional 12-character JSON-safe checkpoint field. Callback validation требует current stage + revision + exact session; old/reentered/wrong-session callbacks stale, duplicate update replay-safe, current session переживает restart. Legacy checkpoint text flow совместим; legacy sessionless checkout callback fail safe.
- PII не проецируется в `OrderContext`, semantic history, FAQ/embedding или subsequent LLM prompt. Regression с synthetic sentinels проверяет extractor context и logs. Official checkpoint historical versions все еще могут содержать raw turns/contacts/summary; retention/pruning зарегистрирован как отдельная privacy-задача.
- Automated verification: changed-file Ruff PASS; affected unit/regression 166 PASS; compile PASS. Full test suite was not run in the Codex environment because the available Python 3.10 runtime and installed dependencies do not match the project runtime.
- Owner-confirmed LIVE PASS: name/phone/address validation; deterministic text handling; notice; summary and name edit; cancellation with preserved cart; checkout re-entry; stale callback; restart recovery; cancel after recovery. All 29 observed diagnostic records had `llm_called=false` and `final_route=order`.
- Acceptance limits: cancellation directly from contact edit mode was not separately verified; these diagnostic records do not prove absence of every possible external call; historical PostgreSQL checkpoint PII retention remains a separate production task.
- No schema/MCP/model/dependency/topology/cart/A1/A2.2 changes. M5 remains IN PROGRESS; A3/A4/A5/M6 have not started. A2.3 is closed and the project is ready for separate planning of the next increment. No commit/push.

## M5.2-A3.1 read-only MCP catalog handoff

**Актуальное решение:** A3.1 ACCEPTED 2026-11-20. Нижеследующие записи сохраняют исторический контекст до closure. D04 исправил protocol fake, D05 сделал category обязательной и непустой. Ранее: targeted 20 PASS, PostgreSQL stdio 1 PASS, full unit 270 PASS (включая OrderDialog 98), lint/scoped format/compile/lock/diff PASS. Приняты риски: 16 baseline format замечаний как technical debt; full regression NOT RUN как residual verification risk; внешние CI/branch protection неизвестны, проверить перед merge/deployment при необходимости. См. `history/047_M5_2_A3_1_owner_acceptance_closure_report.md`.

**Статус:** **IMPLEMENTED / TARGETED TESTED / OWNER ACCEPTANCE NOT RUN**, 2026-11-20.

- Existing read-only chain now exposes six tools: `search_menu`, `list_categories`, `browse_menu`, `get_dish`, `inspect_cart`, `calculate_cart`. New server/client structured DTOs are in `app/menu/contracts.py`; no migration or dependency change.
- Categories use the existing string as both ID/name, exclude categories without available dishes and include current available count. Browse is category-only, available-only, SQL paginated with default 5/max 20 and stable `lower(name), UUID` ordering; catalog snapshots are intentionally absent.
- Cart inspection accepts an external bounded array and does one batch lookup. It preserves each input line/order, reports known unavailable with current price, reports missing with null prices, excludes both from `available_subtotal_minor`, and has no `AgentState`, quote, checkout, or mutation semantics. Existing EUR and cart bounds remain authoritative.
- Compatibility boundary: existing `search_menu`, `get_dish`, `calculate_cart` code paths and response models remain intact. Order/graph/Telegram/checkout/confirmed snapshot code was not touched. A3.2+ and M6 were not started.
- Verification available on host: menu service 13 PASS; changed-scope Ruff/format, compile and diff checks PASS. MCP client/protocol and integration commands FAIL during collection because only Python 3.10 is executable (`typing.Self` unavailable), the project 3.12 venv target is missing, and MCP dependencies are unavailable to system Python. The test-only PostgreSQL body and Docker are NOT RUN; Docker CLI fails in `snap-confine`. Re-run in restored locked/test-only runtime before owner acceptance.
- Decision record: ADR-025. Mandatory report/snapshot: `history/043_M5_2_A3_1_readonly_mcp_catalog_report.md` and matching ZIP. Next work requires separate approval; no commit/push.

## M5.2-A3.1 environment recovery handoff

**Статус:** **PARTIALLY VERIFIED / OWNER ACCEPTANCE NOT RUN**, 2026-11-20.

- Изолированный CPython 3.12.12 и frozen environment из `uv.lock` восстановлены в `/tmp`; MCP SDK 2.0.0 доступен. Existing broken `.venv` оставлен без изменений. Docker по-прежнему блокируется host `snap-confine`.
- Отдельный PostgreSQL 17 `C.UTF-8` cluster и test-only database позволили выполнить real stdio MCP integration: **1 PASS**; migration 0001/0002, synthetic fixtures, cleanup и process exit прошли. Production DB не использовалась.
- MCP client **4 PASS**, MenuService **13 PASS**, OrderDialog **98 PASS**, full unit **269 PASS / 1 FAIL**. Единственный FAIL локализован в `test_mcp_protocol.py`: fake service получает raw whitespace и возвращает dish, тогда как production `MenuService` нормализует category и real integration возвращает empty page. Это reproducible **TEST DEFECT, LOW**, не application defect.
- Discovery публикует шесть tools. `list_categories` не требует аргументов; `inspect_cart.items` допускает empty array; browse bounds/default корректны. `browse_menu.category` остается optional в DTO/schema. Missing/empty/whitespace/unknown category fail closed пустой страницей и не раскрывает весь catalog; это **CONTRACT DEVIATION, LOW**, требующее owner decision о required schema.
- Ruff check/format, compileall, frozen lock check и diff check PASS. Код/контракты/тесты в recovery-задании не менялись. Следующий шаг до acceptance: отдельно разрешить исправление fake service/test и принять решение по required/optional category, затем повторить protocol suite. Отчет: `history/044_M5_2_A3_1_environment_recovery_verification_report.md`. A3.2 и M6 не начинать.

## M5.2-A3.4 persistent MCP session handoff

**Статус:** **ACCEPTED владельцем**, 2026-11-23.

- `app/main.py` создаёт `PersistentMenuMcpManager` после official checkpoint readiness и до `build_telegram_application`/polling. Manager callable передан одновременно в `OrderDialog` и catalog bot data, поэтому все Telegram runtime MCP consumers используют один initialized local stdio process. CLI/integration jobs сохраняют прямой `MenuMcpClient`.
- Manager lock сериализует полные existing MCP context blocks разных threads. Это conservative single-session model без pool; Telegram/LLM не входят в lock. Stop order: polling → active MCP lease drain/child close → FAQ/checkpointer/engine cleanup.
- Timeout/protocol failure/cancellation закрывают unhealthy child и возвращают исходную ошибку без retry. Первый следующий lease single-flight создаёт replacement; concurrent waiters reuse его. Initial startup failure не допускает polling.
- Child получает только existing `DATABASE_URL`/`LOG_LEVEL`. Logs содержат только bounded operation/outcome/timings/reuse/recovery counters; thread/user IDs, callback payload, cart/contact content и DSN не логируются.
- Automated evidence: focused real/fake lifecycle **21 PASS**, affected **134 PASS**, full unit **339 PASS**, Ruff/format/diff PASS. Real stdio no-DB integration увидел один child PID на двух leases и подтвердил exit. Metadata-only local probe отделил startup 780.96 ms и shutdown 237.96 ms от reused operations 2.18–2.90 ms.
- Owner LIVE acceptance: startup before polling 1447.85 ms, `mcp_session_reused=true`, recovery count/acquisition wait 0; `+,+,−`, correct cart, checkout entry and cancellation with preserved cart PASS. Catalog mutation comparison was 1974.80 → 190.87 ms, full callback 301.11 ms, delivery 117.58 ms. Those are two concrete measurements, not a percentile or latency guarantee. Real confirmation intentionally was not tested.
- Known accepted limits: DB-backed persistent-MCP integration, controlled subprocess crash injection and multi-chat concurrent LIVE stress were not run. Next planned increment is A4, only under a separate task; A5/M6 do not start automatically.

## M5.2-A5.1/A5.2 handoff

На accepted A4 HEAD `5346ffabec58cc36febc117f4816ffdf7d1e3c0e` optional media реализовано, но не owner-accepted. Schema head — `0003`; только `DishDetail/get_dish` имеет nullable `image_path`. `DISH_DETAIL` может доставляться как photo + existing caption + keyboard; resolver/caption failure использует text. Checkpoint подтверждает фактические kind/path, replacement cleanup выполняется только после durable ack. `/app/static` монтируется из `./static` read-only и может быть пустым.

Full unit **434 PASS**. PostgreSQL suites и DB-backed D13 seed proof не запускались без guarded test URLs; working DB не использовать как замену. Persistent MCP rerun PASS после sandbox-only timeout. Реальные 15 assets отсутствуют; A5-L01–A5-L12 NOT RUN. Подробности и asset briefs: `history/074_M5_2_A5_1_A5_2_media_integration_report.md`.

Следующий исполнитель сначала проверяет status/HEAD и snapshot 074, затем запускает PostgreSQL suites только с isolated `TEST_*` URLs и готовит 13 JPEG/2 PNG. Только отдельным owner task переходить к A5.3 LIVE; не называть A5 ACCEPTED и не начинать Closure/M6/M7.
# M7.3-A3 handoff

Status: **IMPLEMENTED / TARGETED AUTOMATED TESTS PASS / OWNER REAL LLM EVALUATION REQUIRED** (2026-11-30). A3 replaces A2's secondary domain verifier with a single strict structured `information_domain` in the primary extractor. FAQ is permitted only after `restaurant_information`; `unsupported`, `uncertain`, errors and off-domain text cannot retrieve or persist FAQ. This is the confirmed F05 fix. Delivery contract additionally separates list slots, nearest slot and direct availability; Settings/calculator remain authoritative. Focused regression: 188 PASS. Run `.venv/bin/python -m scripts.evaluate_m7_3_a3` with normal outbound OpenAI access before any Telegram retest; the Codex sandbox evaluation did not complete. Do not claim real-evaluation or LIVE acceptance. F04/QA-03 remain unverified.
# M7.3-A3.1 handoff

Owner A3 real evaluation was 36/40 PASS; failures were three out-of-domain food/business questions and dated delivery slots. A3.1 strengthens the semantic definition in the single primary classifier (no second classifier), adds restaurant-local time to its safe context, and allows `available_slots.delivery_date`; handler filters existing calculator results. The evaluator now uses `OrderDialog.classify`, not a duplicated route mapping, reports actual structured fields and counts provider calls. Targeted tests pass; rerun `.venv/bin/python -m scripts.evaluate_m7_3_a3` before LIVE retest. F04 remains not retested.
# M7.3-A3.2 handoff

D110 adds comparative evaluation only; no model was selected. Run the one command in `DEVELOPMENT_STATUS.md`; it evaluates 40 identical synthetic scenarios per requested model, reports unavailable/incompatible models distinctly and saves detailed JSON to `/tmp/m7_3_a3_evaluation_report.json`. Do not alter `.env` or production model from its results without owner decision.
# M7.3-A3.3 handoff

Production default is now one `gpt-4.1` setting for every generative component; `.env` was already correct. A07 now expects menu-backed `dish_info`, not FAQ. Before Owner LIVE Retest run `.venv/bin/python -m scripts.evaluate_m7_3_a3`; inspect `/tmp/m7_3_a3_final_evaluation_report.json` and require 100% pass, zero outside-domain false positives/provider errors. Do not select or compare another model without new owner direction.
# M7.3-A4 handoff

P10-B root cause and fix are local: resume quote refresh bypassed `_prepare_quote_or_recover_unavailable`; it now uses that existing helper. Test proves `MenuMcpToolError → inspect_cart confirmed unavailable → editing_cart` with named warning and no confirmation key. Owner subsequently verified the compact P10-B Telegram retest as PASS; D113/M7.3-A4 is LIVE verified.

# M7.3-P11 final automated regression handoff

Status: **FINAL AUTOMATED REGRESSION FAIL / OWNER LIVE-E AND FINAL CLEANUP BLOCKED** (2026-12-01). Owner has since verified M7.3-A4/D113 and reported P9.0–P9.2, P10-A, P10-B RETEST and F01–F07 as LIVE PASS. Treat those only as owner LIVE evidence; they do not repair or replace P11 automated evidence.

The expected DEV state was confirmed read-only before the stop: schema `0004`, menu `16/14/2`, 15 images, lemonade `450/true`, espresso `300/true`, Orders/Items/Calendar jobs/Unanswered `7/10/7/10`, and delivery settings `350/60/30/7/Europe/Madrid` plus the restored weekly schedule. No test DB, Qdrant test collection, external integration, backend recreate or working-data mutation occurred.

`.venv/bin/python -m pytest -q tests/unit` collected 730 but did not pass: first two confirmed failures are `tests/unit/test_agent_persistence.py::test_current_faq_error_never_returns_previous_response` and `::test_order_and_unknown_routes_remain_unchanged_with_checkpointer`. Reproducer: 28 passed, 2 failed. `app/agent/graph.py` now intentionally returns `TECHNICAL_FALLBACK_MESSAGE` for FAQ technical errors and a restaurant-capabilities message for unsupported input, while the unchanged historical test expects `FALLBACK_MESSAGE` in both cases. Do not change production code or tests without an owner decision on the asserted response contract; rerun complete P11 only after that decision.

Integration is NOT RUN by the P11 stop rule; no isolated resources require cleanup. Static results: compileall/Alembic `0004`/diff/uv lock/Compose PASS; Ruff check FAIL (3 errors), format FAIL (30 files). Full evidence, commands, baseline and safe snapshot metadata are in report 105. M7 remains NOT ACCEPTED pending the owner decision, a clean rerun, P12 and P13.
