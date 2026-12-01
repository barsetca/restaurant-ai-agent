# M7.3 — Owner LIVE acceptance runbook

## A5 final UX verification and P13 preparation

UX03 structured diagnostics are deferred under D120. Verify only the previous safe behavior: an invalid FAQ/Menu/Settings source returns the generic validation message, does not expose raw values or exception details, and does not mutate the target. Restore the exact source value and perform a successful sync. FAQ `active` retains existing semantics: unknown values are treated as inactive.

Rebuild only backend: `docker compose up -d --build --no-deps backend`. Health: `curl -fsS http://127.0.0.1:8000/health/live && curl -fsS http://127.0.0.1:8000/health/ready`. For UX10, press a previously consumed Confirm callback once and verify the Menu-directed text and no new order/job. For UX05, load `/admin`, wait beyond the existing CSRF lifetime, submit once and verify 403 protected HTML/Return to Admin/no sync; then GET `/admin` and use its fresh token. Export each Sheet before the generic validation-safety check, restore it exactly afterward, sync successfully, and verify UX04 feedback.

### P13 read-only identification (no deletion)

`docker compose exec -T postgres psql -U restaurant -d restaurant -At -F '|' -c "SELECT o.id,o.requested_at,o.status,o.calendar_event_id FROM orders o ORDER BY o.requested_at; SELECT source_row_id,available FROM menu_items WHERE source_row_id='m7-live-dish-73'; SELECT count(*) FROM order_items; SELECT count(*) FROM calendar_jobs; SELECT count(*) FROM unanswered_questions;"`

Confirmed synthetic orders: `311baf6a-e48f-465e-8c77-7d2aaed50636` / `31b9d7cc-f2b4-4b03-b0cc-e5a02af3a77d`; Calendar IDs: `ord311baf6ae48f465e8c777d2aaed50636` / `ord31b9d7ccf2b44b03b0cce5a02af3a77d`. Before any destructive action owner must confirm both IDs, Calendar ownership, backups and checkpoint references. Only under separate authorization delete exact Calendar events and exact DB records in FK-safe order (`calendar_jobs`, `order_items`, `orders`); never TRUNCATE, broad DELETE, reset or volumes. Restore source backups, sync, and verify the original rows/events are preserved.

> LIVE-A–D were executed by the owner. Do not repeat the full blocks after A1. Run only [M7.3-A1 Owner LIVE Retest](M7_3_A1_OWNER_LIVE_RETEST.md), then the separate final regression and LIVE-E. Historical commands below remain evidence context and are not the A1 retest procedure.

Статус документа: инструкции для владельца, не evidence. Выполняйте только после успешной automated regression из отчёта 097. Все данные ниже синтетические; не вводите реальные контакты, секреты или рабочие Sheet/Calendar targets.

## Общий безопасный prerequisite

Используйте отдельный DEV/test PostgreSQL database, отдельный Qdrant collection, тестовые Google Sheet/Calendar/Telegram targets. Если это выделенный проектный DEV target, до начала экспортируйте три worksheet и зафиксируйте способ restoration. Убедитесь, что это не `restaurant` production/working database. Перед мутациями сохраните CSV export `FAQ`, `Menu`, `Settings`; не выполняйте `DELETE`, `TRUNCATE`, `docker compose down -v` и не меняйте `.env` в Git.

Для всех блоков используйте `http://127.0.0.1:8000`; Admin нельзя публиковать во внешний plaintext HTTP. Временно задайте только в защищённом окружении `ADMIN_ENABLED=true`, `ADMIN_USERNAME=<safe-identifier>`, `ADMIN_PASSWORD=<12+ printable-ASCII chars>`, `ADMIN_CSRF_SECRET=<32+ chars>`, `APP_BIND_HOST=127.0.0.1`. Локально сгенерировать независимые значения можно так: `openssl rand -base64 24` и `openssl rand -hex 32`.

Проверка и controlled recreate backend (не PostgreSQL/Qdrant): `docker compose config -q`; `docker compose build backend`; `docker compose up -d --no-deps --force-recreate backend`; `docker compose ps backend`; `docker compose port backend 8000`; `curl --fail http://127.0.0.1:8000/health/live`; `curl --fail http://127.0.0.1:8000/health/ready`; `docker compose logs --tail=100 backend`; `docker compose exec -T backend /app/.venv/bin/alembic current`; `docker compose exec -T backend /app/.venv/bin/alembic heads`; `docker compose exec -T backend /app/.venv/bin/python -m scripts.setup_checkpoints`; `curl -I http://127.0.0.1:8000/admin`.

Ожидаются head `0004`, local host binding и health 200. Если `docker compose ps`/`docker ps` показывает `0.0.0.0:8000`, остановитесь: сначала исправьте host publication и пересоздайте только backend. Не подменяйте проверку source `compose.yaml` проверкой уже работающего контейнера.

В evidence на каждый шаг запишите `PASS`, `FAIL` или `NOT RUN`, дату, безопасный краткий результат/ID; не сохраняйте credential, raw DSN, chat ID, checkpoint body или PII.

## Подготовка Google Sheets

Создайте в тестовой spreadsheet листы ровно `FAQ`, `Menu`, `Settings`, предоставьте service account только Viewer и импортируйте CSV как UTF-8 comma-separated **plain text**. `Menu` headers: `id,name,description,category,ingredients,allergens,dietary_tags,price_minor,available,image_path`; `Settings`: `key,value`; FAQ headers: `id,category,question,answer,updated_at,active`.

Импортируйте [menu.csv](../fixtures/menu.csv) и [settings.csv](../fixtures/settings.csv). `price_minor` — integer cents; `available` — boolean; list fields — semicolon lists; `delivery_schedule` остаётся одной JSON cell. Settings должны содержать ровно `restaurant_timezone`, `delivery_schedule`, `delivery_slot_step_minutes`, `delivery_min_lead_minutes`, `delivery_booking_horizon_days`, `delivery_fee_minor`. Menu — полный authoritative snapshot: отсутствие строки в непустом валидном листе деактивирует блюдо. До первой sync сверяйте все 15 строк, включая `dev-menu-011` (unavailable) и image paths с fixture.

## LIVE-A — Admin, FAQ, unanswered

**Requirements:** M7-A01–A13. **Prerequisites:** общий prerequisite, тестовые FAQ/Qdrant и enabled Admin. Сначала с `ADMIN_ENABLED=false` запросите `curl -i http://127.0.0.1:8000/admin` и зафиксируйте отсутствие usable panel. Затем после controlled recreate проверьте: без/с неверным Basic Auth — `401`; с корректным — `200`; `GET /admin/sync/faq` не выполняет sync; POST без/с неверным CSRF отклонён; валидный POST из формы `/admin` возвращает только counters.

В `FAQ` добавьте synthetic row `m7-live-faq-aurora | test | Какой код тестовой акции? | Код тестовой акции — AURORA-73. | 2026-11-27 | true`, синхронизируйте через Admin, спросите в Telegram «Какой код тестовой акции?», ожидайте смысловой ответ без restart. Повторите sync: не должно быть лишнего reindex. Удалите строку, повторите sync и убедитесь, что ответ больше не grounded. Пустой `FAQ` лист не синхронизируйте с рабочим index: достаточно deterministic automated evidence `tests/unit/test_faq_sync.py`; после temporary test-sheet проверьте rejection/old index.

Задайте несupported question с marker `M7LIVE_UNANSWERED_73 nobody@example.invalid +34600000000`; ожидайте FAQ fallback и в защищённом `/admin/unanswered` только marker/escaped representation, не raw PII. Проверьте metadata-only logs без raw question. Для concurrent/cancellation gate используйте automated `tests/unit/test_admin.py`; не повреждайте сеть. **Cleanup:** восстановите FAQ export, Admin FAQ sync, удалите только synthetic unanswered records в выделенной DB approved cleanup, отключите Admin/test credentials и подтвердите отсутствие synthetic FAQ.

## LIVE-B — Menu synchronization

**Requirements:** M7-M01–M12, M7-A07, M7-I02. **Prerequisites:** backup Menu, 15 fixture rows, Admin. Через Admin выполните initial Menu sync и повтор; ожидайте first counters для 15 rows и затем unchanged. Используйте реальные baseline values: `dev-menu-014` «Домашний лимонад», `450`, `true`, `dishes/homemade_lemonade.jpg`; `dev-menu-011` unavailable.

В копии worksheet добавьте `m7-live-dish-73,Синтетическое блюдо M7-73,Только LIVE test,Напитки,вода,,,777,true,`; синхронизируйте. Затем измените `dev-menu-014` price `450→475`, description на `LIVE description 73`, `available true→false`; синхронизируйте. Временно удалите `m7-live-dish-73`, sync и SQL read-only verification: `docker compose exec -T postgres psql -U restaurant -d <LIVE_TEST_DB> -c "SELECT source_row_id,id,price_minor,available FROM menu_items WHERE source_row_id IN ('dev-menu-014','m7-live-dish-73') ORDER BY source_row_id"`. Ожидайте deactivation, а не physical delete; верните identical synthetic row and verify old UUID is retained. Add a duplicate `id` and separately malformed `price_minor=7.5`; each sync must reject atomically and keep prior values. Telegram must hide unavailable item; for an available image path verify photo or documented text fallback.

**Cleanup:** restore full backed-up 15-row Menu, sync once, re-run SQL for `COUNT(*)=15` fixture IDs and original `dev-menu-014=450,true`; do not delete a real worksheet wholesale. Empty-source safety is covered safely by `tests/unit/test_m7_synchronization.py`.

## LIVE-C — Settings synchronization

**Requirements:** M7-S01–S08, M7-A08, M7-I03–I04. **Prerequisites:** Settings backup and valid future delivery slot. Initial/repeat Admin Settings sync must import exact fixture values: timezone `Europe/Madrid`, step `30`, lead `60`, horizon `7`, fee `350`, fixture weekly JSON. For temporary valid changes use fee `350→375`, step `30→60`, lead `60→90`; retain schedule intervals and choose a delivery time that is at least lead minutes ahead, before interval end, and inside horizon.

Sync each valid full six-key snapshot and verify without restart through a fresh Telegram summary. Test invalid schedule JSON, missing key, duplicate key and unknown key one at a time; every result must reject the complete snapshot. SQL verification: `docker compose exec -T postgres psql -U restaurant -d <LIVE_TEST_DB> -c "SELECT key,value FROM restaurant_settings WHERE key IN ('restaurant_timezone','delivery_schedule','delivery_slot_step_minutes','delivery_min_lead_minutes','delivery_booking_horizon_days','delivery_fee_minor') ORDER BY key"`. Confirm unrelated setting is unchanged. **Cleanup:** restore all six exact fixture values, sync, rerun query and verify no partial change.

## LIVE-D — runtime integrity

**Requirements:** M7-I01–I08. **Prerequisites:** test Telegram user, separate DB, Menu/Settings exports, Calendar test target (or worker disabled with job inspection). For each I01–I04 create a fresh Telegram checkout summary but do not confirm, change the corresponding full worksheet snapshot, Admin-sync it, then press old confirmation. I01 change `dev-menu-014` `450→475`: expect reconfirmation/no new incorrect order. I02 make the chosen item unavailable: expect rejection/no order. I03 change fee `350→375`: expect reconfirmation/no incorrect total. I04 change schedule/lead so the chosen old slot is invalid: expect new slot/reconfirmation or rejection, never placement with old invalid slot. Restore after each scenario.

For I05 place exactly one synthetic valid order after a fresh summary; record sanitized order/item/job UUIDs and expected snapshots. Change/deactivate its Menu source and Settings, then use read-only query `docker compose exec -T postgres psql -U restaurant -d <LIVE_TEST_DB> -c "SELECT o.id,o.subtotal_minor,o.delivery_fee_minor,o.total_minor,oi.name_snapshot,oi.unit_price_minor,cj.status FROM orders o JOIN order_items oi ON oi.order_id=o.id JOIN calendar_jobs cj ON cj.order_id=o.id WHERE o.id='<ORDER_UUID>'"`; historical values/job must remain unchanged. Remove only this synthetic order/job/item in documented FK-safe order and test Calendar event by its recorded test ID.

I07 and I08 are deterministic automated evidence, not risky LIVE fault injection: `tests/integration/test_m7_synchronization_postgres.py::test_m7_menu_and_settings_atomic_identity_lifecycle_and_preservation` proves lock/atomicity and historical preservation; `tests/unit/test_order_dialog.py::test_unknown_placement_preserves_snapshot_until_reconciliation` proves D76 priority before current price/fee/slot reads. Preserve D77; do not interrupt real Calendar processing. Mark these owner observations `NOT RUN (automated evidence)` unless owner independently observes them safely.

## LIVE-E — final coherent MVP

**Requirements:** M7-M01–M12, M7-S01–S08, M7-A01–A13, M7-I01–I06.** Prerequisites:** successful cleanup A–D, Calendar test target, Admin and all three source targets. Admin-sync FAQ/Menu/Settings. In Telegram open `dev-menu-014` (450 cents) and `dev-menu-015` (300 cents), verify photo/text fallback, ask AURORA-73 FAQ while it is present, add one of each, contacts `M7 Live Test`, `+34600000000`, `Calle Sintética 73`, select a valid future slot, and get fresh summary: subtotal `750`, delivery `350`, total `1100` cents. Confirm once; SQL query above must show one durable order, immutable two item snapshots and one job; Calendar target must have one event. Press confirm again: no duplicate order/event.

Cleanup: delete only recorded test Calendar event; remove synthetic test records in FK-safe order within the isolated DB; restore FAQ/Menu/Settings exports and sync; disable Admin; verify no AURORA-73/M7 Live markers or Calendar test event remain. If Calendar target is not prepared, mark Calendar portions `NOT RUN`, not PASS.
