# M7 Design Handoff — Administration, Synchronization and MVP Completion

**Design status:** OWNER APPROVED (D79–D121). **Implementation status:** M1–M7 and technical MVP are ACCEPTED by owner on 2026-12-01 under D121/ADR-056.

M7.3 final evidence is P14.2 (735 unit PASS) and P14.4 (22 isolated integration PASS), plus owner LIVE F01–F07, P12 LIVE-E, UX10, UX05, UX04 and synchronization acceptance. P13 cleanup and final DEV verification are owner PASS. D120 remains binding: UX03/D119 is deferred/not resolved; UX01, UX08, FEATURE-01/02 and the established limitations remain owner-confirmed backlog. This document does not claim educational-project presentation, publication or submission.

## Boundary and data flow

M7 is the final functional MVP milestone: M7.1 Menu & Settings Synchronization, M7.2 Administration & FAQ Completion, and M7.3 Final Regression & MVP Acceptance. Google Sheets worksheets `FAQ`, `Menu`, and `Settings` are the editable managed-data source. Synchronization is explicit, manual, read-only toward Sheets, and one-way. PostgreSQL remains the runtime source for Menu/Settings/orders; Qdrant remains the FAQ runtime index. Valid synchronized changes are visible without a backend restart, while a Sheets outage leaves the last synchronized runtime data usable. No new infrastructure is introduced.

FAQ synchronization reuses M2. Qdrant is not promised PostgreSQL-style transactional atomicity. M7.1 does not change FAQ semantics. M7.2 adds one server-rendered FastAPI panel with a Sheets link, three independent sync actions and a protected read-only unanswered-questions view. Routes are `GET /admin`, `POST /admin/sync/faq`, `POST /admin/sync/menu`, `POST /admin/sync/settings`, and `GET /admin/unanswered`.

Admin is disabled by default and uses Basic Auth, CSRF, constant-time credential comparison, local/HTTPS access policy, protected POST-only mutations and bounded concurrent sync control. Blocking Sheets I/O stays off the event loop. Safe results expose counters, not credentials, connection strings, raw external bodies or PII.

Unanswered questions use the existing table and a safe representation: detected PII is replaced with a marker. FAQ technical logs contain metadata only, never the raw question. This does not claim complete anonymization of arbitrary free text. Automatic operator replies, live chat, automatic Qdrant ingestion, a separate FAQ editor and an LLM anonymization service are excluded.

## Owner-approved decisions

| ID | Decision | Status |
|---|---|---|
| D79 | M7 completes the MVP functional scope: Administration, Data Synchronization, Final Acceptance. | OWNER APPROVED |
| D80 | M7 has three increments: M7.1, M7.2, M7.3. | OWNER APPROVED |
| D81 | FAQ is edited directly in Sheets and synced from Admin; no separate editor; service account is read-only. This explicitly supersedes the original separate FAQ form requirement. | OWNER APPROVED |
| D82 | One server-rendered HTML admin panel is hosted by the existing FastAPI app. | OWNER APPROVED |
| D83 | Basic Auth, CSRF, safe credential comparison, disabled by default, local/HTTPS access. | OWNER APPROVED |
| D84 | FAQ, Menu and Settings are three independent manual operations. | OWNER APPROVED |
| D85 | Menu has a fixed contract, stable source ID and full pre-mutation validation. | OWNER APPROVED / M7.1 IMPLEMENTED |
| D86 | Menu upserts preserve UUID; missing authoritative rows are deactivated, never deleted. | OWNER APPROVED / M7.1 IMPLEMENTED |
| D87 | Empty Menu is rejected; a nonempty all-unavailable Menu is valid. | OWNER APPROVED / M7.1 IMPLEMENTED |
| D88 | Settings sync covers the six approved runtime keys and reuses runtime validators. | OWNER APPROVED / M7.1 IMPLEMENTED |
| D89 | Initial Sheets fixtures preserve existing DEV data and identifiers. | OWNER APPROVED / M7.1 IMPLEMENTED |
| D90 | Alembic head remains `0004`; no new tables/migrations. | OWNER APPROVED / M7.1 IMPLEMENTED |
| D91 | Unanswered questions use the existing table; live operator chat is outside MVP. | OWNER APPROVED / M7.2 IMPLEMENTED |
| D92 | FAQ logging is metadata-only with no raw question/PII; ambiguous free-text PII limitation remains. This explicitly fixes the approved logging policy. | OWNER APPROVED / M7.2 IMPLEMENTED |
| D93 | M1–M6 runtime invariants, stale-summary protection, D76 and D77 remain. | OWNER APPROVED / M7.1–M7.2 PRESERVED |
| D94 | Targeted verification in M7.1/M7.2; full regression and structured owner LIVE in M7.3. | OWNER APPROVED |
| D95 | M7 completes MVP; accepted backlog is not reopened without evidence and owner approval. | OWNER APPROVED |

## M7.1 implemented contracts

`Menu` exact headers: `id,name,description,category,ingredients,allergens,dietary_tags,price_minor,available,image_path`. `id` maps to unique `menu_items.source_row_id`; existing UUIDs are retained and new rows receive UUIDv4. Lists are semicolon-separated, trimmed, preserve order, and reject empty elements. `description`, `allergens`, `dietary_tags`, and `image_path` may be blank. CSV rejects duplicate headers, short/long rows and missing cells. `ingredients` is required and nonempty. `price_minor` is a canonical non-negative EUR-cents integer string not greater than PostgreSQL `INTEGER` maximum `2147483647`; decimal/localized money is rejected. Boolean accepts only actual boolean or case-insensitive `true/false`, `1/0`, `yes/no`. `image_path` is blank or the existing safe `dishes/<lowercase-safe-name>.jpg|jpeg|png` logical reference; no image/network lookup occurs.

The complete source is loaded and validated before a DB transaction. `Menu` is a full authoritative restaurant-menu snapshot, not a partial patch: one transaction locks current rows in source-ID order, creates/updates only diffs, and sets `available=false` for every existing DB source ID absent from the authoritative nonempty snapshot. Thus all `menu_items`, including transitioned `dev-menu-*`, are within the authoritative ownership scope. A partial source upload can deactivate omitted dishes. Empty source is rejected; no row is physically deleted; returning a source ID restores the same UUID and historical references. Existing runtime media fallback and D29 catalog hiding remain unchanged.

`Settings` exact headers are `key,value`. The source must contain exactly once each: `restaurant_timezone`, `delivery_schedule`, `delivery_slot_step_minutes`, `delivery_min_lead_minutes`, `delivery_booking_horizon_days`, `delivery_fee_minor`; missing, duplicate, or unknown keys fail. The existing order validators enforce IANA timezone, canonical integers and the seven-weekday, ordered, non-overlapping half-open JSON schedule; fee additionally must not exceed PostgreSQL `INTEGER` maximum `2147483647`. Schedule JSON is stored in canonical compact form. Only these six rows are inserted/updated atomically; unrelated settings are preserved. Changed rows receive timezone-aware `updated_at`; unchanged rows preserve it.

Both operations use transaction-scoped PostgreSQL advisory serialization and row locks. Menu and Settings are independent, so neither opens a transaction during Sheets I/O. Placement already locks Menu before Settings with `FOR SHARE`; sync takes only the corresponding write-lock set, producing no reverse lock dependency. Placement therefore sees either the old or committed snapshot, never partial Settings; its authoritative price/availability/slot validation is not duplicated. Orders, immutable `order_items`, Calendar jobs, D76 and D77 are untouched.

Google sources use the existing `gspread` dependency, read-only scope and finite 5-second connect / 15-second read transport timeouts. CSV fixture mode makes Google-free verification reproducible. Commands: `python -m scripts.sync_menu [--fixture fixtures/menu.csv]` and `python -m scripts.sync_settings [--fixture fixtures/settings.csv]`. Output is safe JSON counters with nonzero exit status on source/DB failure.

## Initial fixture import

Create worksheets named exactly `Menu` and `Settings`. Import [menu.csv](../fixtures/menu.csv) and [settings.csv](../fixtures/settings.csv) as UTF-8 comma-separated files, replacing each empty sheet. Disable locale conversions or format `id`, `price_minor`, boolean and Settings `value` columns as plain text before import. Verify the exact headers and that the schedule remains one JSON cell. The Menu fixture is the existing 15-dish DEV dataset with `dev-menu-*`, prices, availability and image paths; Settings is demonstrational DEV configuration with fee `350`, not production restaurant configuration. The owner performs this import; code never creates or edits a real spreadsheet.

## Acceptance matrices

M7 has 41 requirements: 12 Menu, 8 Settings, 13 Administration & FAQ, 8 Runtime Integrity. Owner accepted M7.1 from snapshot 094. M7.2 targeted automated evidence is recorded in report 095; it does not imply M7.2 or final M7 acceptance.

| Menu | Scenario |
|---|---|
| M7-M01–M05 | Initial identity-preserving import; add; UUID-preserving update; price; availability |
| M7-M06–M08 | Missing-row deactivation; restoration; idempotence |
| M7-M09–M12 | Invalid/duplicate atomic rejection; empty/all-unavailable; lists/media; DB rollback |

| Settings | Scenario |
|---|---|
| M7-S01–S04 | Six-key import and fee/timezone/schedule/step/lead/horizon updates |
| M7-S05–S08 | Invalid/missing/duplicate/unknown rejection, unrelated preservation, idempotence, rollback |

| Administration & FAQ (M7.2 only) | Scenario |
|---|---|
| M7-A01–A05 | Disabled admin; unauthorized rejection; authorized HTML; POST-only; CSRF |
| M7-A06–A10 | FAQ/Menu/Settings integration; safe errors; concurrent sync control |
| M7-A11–A13 | Safe unanswered persistence; PII-safe logging/escaping; protected read-only view |

| Runtime Integrity | Scenario |
|---|---|
| M7-I01–I04 | Stale menu price/availability/fee/schedule revalidation |
| M7-I05–I08 | Historical snapshots; Calendar jobs; concurrent sync/placement; D76 priority |

Targeted automated status: M7-M01–M12 **PASS** and M7-S01–S08 **PASS** from accepted M7.1 evidence and the M7.2 rerun; M7-A01–A13 **PASS** in M7.2; M7-I05–I07 **PASS** in the real PostgreSQL synchronization integration. M7-I01–I04 and M7-I08 are **NOT RUN in M7.2**: their accepted runtime contracts were not changed, but their final cross-flow regression remains M7.3. Owner LIVE-A–E and final full regression are all **NOT RUN**. There are no targeted **FAIL** results. These statuses are automated increment evidence, not LIVE acceptance.

M7.3 owner LIVE blocks are LIVE-A Admin/FAQ/unanswered, LIVE-B Menu/prices/availability, LIVE-C Settings/fee/schedule, LIVE-D placement/history integrity, and LIVE-E final end-to-end MVP. Each future block must specify prerequisites, fixtures, exact commands/actions, expected results and cleanup/restoration. Full automated regression and owner LIVE acceptance belong only to M7.3.

## Historical owner LIVE templates (M7.3 handoff)

These preserved templates predate the completed P14.3/P13 evidence and are not current required work. They remain as historical execution guidance only; the current acceptance matrix above is authoritative. They are not evidence by themselves and must not be rerun against working data without new owner authorization.

### LIVE-A — Admin security, FAQ sync and unanswered questions

Prerequisites: M7.2 implemented; isolated/dev DB and Qdrant; synthetic FAQ; Admin explicitly enabled on localhost or HTTPS; synthetic credentials in environment; no real contacts in questions. Start the reviewed backend with `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000`. Verify disabled mode first with `curl -i http://127.0.0.1:8000/admin`, expecting no usable panel. Enable only the test configuration, then verify no credentials and wrong credentials return `401`, correct credentials render escaped HTML, every mutation is POST-only, missing/wrong CSRF is rejected, and a valid FAQ POST returns safe counters. Submit synthetic unanswered text containing a test email/phone marker through the approved user flow; verify the protected view contains only the safe representation and logs contain neither raw question nor PII. Repeat one concurrent sync and expect bounded conflict/busy behavior. Cleanup: restore FAQ fixture/index, remove synthetic unanswered rows through the approved test cleanup, disable Admin, stop only the test backend, and verify no credential entered a file/log.

### LIVE-B — Menu sync, prices and availability

Prerequisites: isolated/dev DB at head `0004`, Menu worksheet backed up/exported, fixture imported as plain text, backend pointing only to that DB. Run `python -m scripts.sync_menu --fixture fixtures/menu.csv`; expect `read=15`, stable `dev-menu-*`, no duplicate UUIDs and duck unavailable. Repeat the same command and expect no creates/updates. In a copied test fixture/worksheet add one stable ID, change one price, set one item unavailable, and omit one existing ID; run `python -m scripts.sync_menu` and verify create/update/deactivation counters, hidden unavailable items, no physical delete, and unchanged historical UUIDs. Restore the omitted row with the same ID and verify its old UUID returns. Cleanup: restore the backed-up worksheet, run one final sync, compare all 15 DEV rows with the fixture, and delete only synthetic orders/test rows through the approved isolated-test cleanup.

### LIVE-C — Settings sync, delivery fee and schedule

Prerequisites: isolated/dev DB, Settings worksheet backed up, demonstrational fixture imported as plain text. Run `python -m scripts.sync_settings --fixture fixtures/settings.csv`; expect six valid keys and fee `350`. Repeat and expect six unchanged. In the test worksheet change fee and one valid schedule/slot setting, run `python -m scripts.sync_settings`, and verify the new fee/schedule is visible without restart. Try duplicate, unknown, missing and invalid schedule values one at a time; each command must exit nonzero and preserve all prior six DB values plus unrelated settings. Cleanup: restore the backed-up Settings worksheet, run one final sync, and verify the exact six expected values.

### LIVE-D — Checkout/placement integrity and historical orders

Prerequisites: synthetic Telegram/test user, isolated DB, known available dish, valid delivery slot, Calendar test target or worker disabled with job inspection, Menu/Settings backups. Create summary S1, then change Menu price and sync; old confirm must require reconfirmation. Create a fresh summary, make the dish unavailable and sync; placement must fail without an order. Restore it, create a new summary, change fee/schedule and sync; old total/slot must be rejected/revalidated. Complete one valid placement, record order/item/job IDs, then change/deactivate the source row; verify the historical item name/unit price and pending/succeeded Calendar job remain unchanged. Concurrently hold/execute one placement while starting sync and accept only a wholly old valid order or a reconfirmation against wholly new values—never mixed settings. Repeat an unknown-outcome reconciliation scenario and confirm D76 runs before current-value validation; preserve D77 recovery behavior. Cleanup: restore Menu/Settings and Calendar test event, remove only synthetic isolated-test orders/jobs/items in FK-safe order, and confirm zero test markers remain.

### LIVE-E — Final end-to-end MVP scenario

Prerequisites: successful LIVE-A–D cleanup, reviewed full automated regression PASS, test Admin/Telegram/Sheets/Qdrant/PostgreSQL/Calendar configuration and synthetic user/data. From Admin, sync FAQ/Menu/Settings; in Telegram browse a visible image/text-fallback dish, ask a grounded FAQ, add items, provide synthetic contacts and choose a valid delivery slot, confirm the fresh summary, and verify one durable order, immutable items, one Calendar job/event and correct amounts. Confirm unavailable/omitted dishes are not orderable and the protected unanswered view is PII-safe. Expected result is one coherent scenario with no duplicate order/event and no secret/PII logs. Cleanup: remove the synthetic Calendar event and isolated test records, restore all three source worksheets/index/settings/menu, disable Admin/test credentials, and archive only sanitized evidence.

## M7 final acceptance matrix — 2026-12-01

Automated evidence is two separate runs: P14.2 **735 unit PASS** (0 failed/skipped, 20 known PTBUserWarning) and P14.4 **22 integration PASS** (0 failed/skipped/warnings), aggregate **757 PASS**. `PASS` below distinguishes automated proof from owner LIVE proof. P13 cleanup and final DEV verification are owner PASS. D121/ADR-056 is OWNER APPROVED, therefore M7.3, M7 and technical MVP are ACCEPTED.

| Requirement IDs | Automated evidence | Automated | Owner evidence | Final status |
|---|---|---|---|---|
| M7-M01–M12 | M7 synchronization unit/integration coverage; P14.2/P14.4 | PASS | P14.3-C synchronization `9/9` | PASS |
| M7-S01–S08 | M7 synchronization unit/integration coverage; P14.2/P14.4 | PASS | P14.3-C synchronization `9/9` | PASS |
| M7-A01–A13 | Admin/FAQ unit + isolated persistence coverage; P14.2/P14.4 | PASS | F01–F07, P12 LIVE-E, UX04 | PASS |
| M7-I01–I06 | Existing placement/synchronization integration and unit contracts; P14.2/P14.4 | PASS | Required LIVE checks completed | PASS |
| M7-I07 | Synchronization lock/atomicity integration | PASS | Deterministic automated-only observation | PASS (automated) |
| M7-I08 | D76 reconciliation unit coverage | PASS | Deterministic automated-only fault injection | PASS (automated) |

Known UX09 distinction is preserved: confirmed fallback scenarios have owner LIVE evidence; technical fallback verification remains automated-only. Final comparative/final LLM evaluation is **43/44**, not 44/44. D81 (Sheets-managed FAQ instead of separate form) and D92 (metadata-only FAQ logging with residual free-text PII risk) remain accepted deviations from the original educational requirements.
