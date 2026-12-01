# Restaurant AI Agent

**M1–M7 ACCEPTED / TECHNICAL MVP ACCEPTED / DEVELOPMENT COMPLETE.** Владелец утвердил D121/ADR-056 2026-12-01. Это не означает, что учебный проект уже сдан или опубликован. D120 сохраняется: UX03 — deferred backlog, не реализован и не принят.

## Overview

This repository contains the infrastructure, FAQ RAG, hybrid LangGraph order dialog, PostgreSQL-backed conversation checkpoints, and read-only MCP menu tools for a single synthetic restaurant. FAQ data is read from Google Sheets, embedded through OpenAI, indexed in Qdrant, and converted into a grounded Russian answer. Order language is extracted into a strict proposal while deterministic code owns cart mutations, pricing, validation, and confirmation.

Cart/contact checkout state persists in the official checkpoint. M6 creates durable orders and immutable item snapshots, then delivers them idempotently to Google Calendar through a PostgreSQL-backed lifespan worker. P14 evidence is 735 unit PASS plus 22 isolated integration PASS; all required owner LIVE checks, P13 cleanup and final DEV verification are PASS. M1–M7 and technical MVP are owner-accepted; publication, demonstration and educational submission remain separate next-stage work.

## Architecture

- FastAPI owns the application lifespan, async PostgreSQL engine, and optional Telegram polling.
- `app/rag/sheets_source.py` reads and validates the `FAQ` worksheet with read-only Google Sheets scope.
- `app/rag/sync_service.py` compares content hashes, embeds only added/changed entries, and safely upserts/deletes Qdrant points.
- `app/rag/retrieval.py` applies configurable `top_k` and score threshold.
- `app/rag/answer_service.py` asks OpenAI for a structured support/conflict decision and only returns a grounded answer.
- `app/bot` reuses one `python-telegram-bot` polling application and derives versioned HMAC thread IDs without storing raw chat IDs in graph state.
- `app/agent` compiles one state-aware LangGraph with an official async PostgreSQL checkpointer; same-thread messages are serialized and Telegram update replay is bounded.
- `app/orders` limits LLM authority to structured intent extraction and implements deterministic cart, contact, quote, and explicit confirmation rules.
- `app/calendar` delivers persisted orders with a stable event ID, bounded retries, restart recovery, and no event-loop-blocking Google HTTP.
- `app/menu` performs bounded menu search and deterministic integer-minor-unit cart calculation in transaction-level read-only PostgreSQL sessions.
- `app/catalog_ui` defines the pure five-screen catalog state, renderer, navigation and bounded callback protocol used by the Telegram runtime.
- `mcp_server` exposes six read-only tools over stdio: `search_menu`, `get_dish`, `calculate_cart`, `list_categories`, `browse_menu`, and `inspect_cart`; `app/mcp` contains the typed adapter and an application-scoped manager that reuses one initialized local child across Telegram operations.
- `app/admin` provides the optional server-rendered administration, protected manual synchronization and bounded unanswered-question review.
- PostgreSQL remains the application database; M2 does not use it as a second FAQ index-state store.

See [architecture](docs/ARCHITECTURE.md), [database architecture](docs/DATABASE_ARCHITECTURE.md), [decisions](docs/DECISIONS.md), [development status](docs/DEVELOPMENT_STATUS.md), [project handoff](docs/PROJECT_HANDOFF.md), and the [M5.2 design handoff](docs/M5_2_DESIGN_HANDOFF.md). Later decisions supersede older design-handoff text where they differ.

## Stack

- Python 3.12 and `uv`
- FastAPI, SQLAlchemy async, asyncpg, Alembic, PostgreSQL
- LangChain Core/OpenAI, OpenAI embeddings/chat
- LangGraph and `langgraph-checkpoint-postgres`
- Qdrant and `qdrant-client`
- `gspread` with a Google service account
- `python-telegram-bot` long polling
- Python MCP SDK v2 with local stdio transport
- pytest, HTTPX, Docker Compose

All direct Python dependencies are pinned in `pyproject.toml` and resolved in `uv.lock`.

## Prerequisites

- Python 3.12
- `uv` 0.9.11 or compatible
- Docker with Docker Compose for the complete local stack
- For live FAQ use only: an OpenAI API key and a Google service-account JSON file

## Environment

```bash
cp .env.example .env
```

`DATABASE_URL` is required and has no Python default. The values in `.env.example` are demonstration-only. Keep `POSTGRES_PASSWORD` and the password in `DATABASE_URL` consistent. Never commit `.env` or credentials.

When Telegram is enabled, generate one independent thread-identity secret and keep it stable in the ignored `.env`:

```bash
openssl rand -hex 32
```

Store the output as `THREAD_ID_HMAC_SECRET`; do not reuse the Telegram token. `THREAD_ID_HMAC_KEY_ID=v1` identifies the derivation namespace. Changing either value starts new conversation threads; existing checkpoints are not migrated automatically.

FAQ and Telegram are disabled by default, so ordinary local startup requires neither OpenAI/Google credentials nor a Telegram token. Relevant FAQ settings are:

Admin is also disabled by default. To enable it, set all four values; there are no
default credentials:

```text
ADMIN_ENABLED=true
ADMIN_USERNAME=admin
ADMIN_PASSWORD=<independent printable-ASCII password of at least 12 characters>
ADMIN_CSRF_SECRET=<independent random secret of at least 32 characters>
```

`ADMIN_PASSWORD` must use printable ASCII (`U+0020`–`U+007E`): spaces and safe
ASCII special characters are supported, while Unicode and control characters are
rejected because FastAPI's HTTP Basic decoder accepts ASCII credentials only.
Generate values without copying them into shell history, for example with
`openssl rand -base64 24` for the password and `openssl rand -hex 32` for the
CSRF secret, then place them only in the ignored environment/secret store. Never
reuse `THREAD_ID_HMAC_SECRET`, Telegram or OpenAI credentials. Configuration
errors and Settings repr hide these secret inputs.

Optional dish photos use `MENU_MEDIA_ROOT`. Compose sets it to `/app/static` and
mounts host `./static` read-only. Put lowercase JPEG/PNG files under
`static/dishes/`; missing, unsafe, corrupt, oversized, or caption-incompatible
media safely falls back to the unchanged text dish card. Media files are ignored
by Git and the Docker build context.

For an acknowledged `DISH_DETAIL` photo with the same logical `image_path`, a
quantity change edits only the existing Telegram caption and keyboard. It does
not reopen, reread, decode, or upload the local file. Removing or corrupting the
local file therefore does not affect that already-delivered photo; every new
upload still performs complete current resolver validation. Telegram text
fallback is limited to an explicit set of confirmed media-specific rejections.

```text
FAQ_ENABLED
OPENAI_API_KEY
OPENAI_CHAT_MODEL
LLM_DEBUG_RESPONSE_JSON
OPENAI_EMBEDDING_MODEL
OPENAI_EMBEDDING_DIMENSIONS
GOOGLE_SHEETS_SPREADSHEET_ID
GOOGLE_CREDENTIALS_PATH
GOOGLE_CALENDAR_ENABLED
GOOGLE_CALENDAR_ID
GOOGLE_CALENDAR_HTTP_TIMEOUT_SECONDS
GOOGLE_CALENDAR_POLL_INTERVAL_SECONDS
QDRANT_URL
QDRANT_COLLECTION
FAQ_RETRIEVAL_TOP_K
FAQ_RETRIEVAL_SCORE_THRESHOLD
FAQ_REQUEST_TIMEOUT_SECONDS
FAQ_MAX_CONTEXT_CHARACTERS
MCP_STARTUP_TIMEOUT_SECONDS
MCP_TOOL_TIMEOUT_SECONDS
MCP_SHUTDOWN_TIMEOUT_SECONDS
```

`LLM_DEBUG_RESPONSE_JSON` по умолчанию выключен. Значение `true` действует только при
`APP_ENV=development`, `dev` или `local`; в production оно принудительно игнорируется.
Debug record содержит только распарсенную API DTO после структурной валидации: произвольные
строки блюда, selectors и clarification заменяются на `[REDACTED]`, структура и quantities
сохраняются, а запись ограничена 4000 символами. Prompts, user message, raw HTTP response,
headers, credentials и непроверенный model text не логируются.

To use Google Sheets, create a service account, enable Google Sheets API access, share the spreadsheet with the service-account email as Viewer, and set `GOOGLE_CREDENTIALS_PATH` to the local JSON file. The adapter requests the read-only Sheets scope. The spreadsheet must contain a worksheet named `FAQ` with these headers:

```text
id | category | question | answer | updated_at | active
```

Use stable unique `id` values. Empty rows are skipped, inactive rows are removed from the searchable index, and invalid/duplicate/PII-like active rows abort synchronization so the previous usable index remains recoverable.

Google Calendar is disabled by default. Before M6.3 LIVE acceptance, set `GOOGLE_CREDENTIALS_PATH`, `GOOGLE_CALENDAR_ID`, and `GOOGLE_CALENDAR_ENABLED=true`; do not commit real values. The worker polls every 5 seconds and uses a 15-second HTTP timeout. Failed jobs are automatically attempted at most five times with 30-second, 2-minute, 10-minute, and 30-minute waits. To start a fresh bounded cycle for one exact failed durable order, run `python -m scripts.retry_calendar_job <ORDER_UUID>`. The command changes only the existing job; the normal worker performs the Google operation.

## Local run

Run PostgreSQL separately, set `DATABASE_URL` for the host, then:

```bash
uv sync --frozen
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The example `DATABASE_URL` and `QDRANT_URL` use Compose service names (`postgres`, `qdrant`); use host-reachable addresses outside Compose. Apply the migrations below before relying on application tables. If Telegram is enabled, initialize the separate checkpoint schema before starting polling.

`GET /health/live` reports process liveness. `GET /health/ready` returns `200` only when PostgreSQL accepts a query and, when Telegram is enabled, the checkpoint schema is usable. Failures return `503` without exposing the DSN.

## Docker

```bash
cp .env.example .env
docker compose up --build
```

This starts `backend`, `postgres`, and `qdrant` with persistent volumes. By default
the backend port is published only on `127.0.0.1` through
`${APP_BIND_HOST:-127.0.0.1}:${APP_PORT:-8000}:8000`; remote clients therefore
cannot use either Admin or host-published health endpoints. The Compose bind mount uses host path `GOOGLE_CREDENTIALS_PATH` (or `/dev/null` when unset), read-only at the configured container path; credentials are not copied into the image. The MCP server is not a separate Compose service: backend lifespan starts one local stdio child before Telegram polling, reuses it for catalog and order operations, and closes it during shutdown.

```bash
docker compose config
docker compose ps
curl --fail http://localhost:8000/health/live
curl --fail http://localhost:8000/health/ready
curl --fail http://localhost:6333/healthz
docker compose logs backend
```

## FAQ synchronization

Synchronization is an explicit, repeatable operator action and does not require an application restart:

```bash
uv run python -m scripts.sync_faq
docker compose exec backend /app/.venv/bin/python -m scripts.sync_faq
```

For offline development, a synthetic JSON source can replace Google Sheets, but OpenAI embeddings and Qdrant are still required by the production CLI:

```bash
uv run python -m scripts.sync_faq --fixture fixtures/faq_sample.json
```

The command prints JSON counters for added, updated, removed, unchanged, inactive, empty, and error records. Stable Qdrant point IDs prevent duplicates. A collection metadata point records the embedding model and vector size; a mismatch fails explicitly. If the embedding model changes intentionally, use a new collection name or perform an explicitly planned reindex—do not silently reuse incompatible vectors.

If a source unexpectedly contains zero active FAQ rows while the collection still contains FAQ points, synchronization fails without deleting the index. An intentional full cleanup requires an explicit destructive opt-in:

```bash
python -m scripts.sync_faq --allow-empty-source
```

Use this flag only after independently confirming that an empty source is intended. The collection metadata point is preserved. The default retrieval threshold is `0.30`, calibrated on the synthetic live FAQ set; re-evaluate it when the dataset or embedding model changes.

## Menu and Settings synchronization (M7.1)

The same Viewer service account and `GOOGLE_SHEETS_SPREADSHEET_ID` are used for worksheets named exactly `Menu` and `Settings`. Google access is read-only and uses finite 5-second connect / 15-second read HTTP timeouts. The runtime never queries Sheets: each explicit command first loads and validates the complete snapshot, then opens one PostgreSQL transaction. Confirm the target `DATABASE_URL` independently; do not point these commands at a working restaurant database without owner approval.

`Menu` exact headers are:

```text
id,name,description,category,ingredients,allergens,dietary_tags,price_minor,available,image_path
```

`id`, `name`, `category`, `ingredients`, `price_minor`, and `available` are required. Lists use semicolons with no empty elements. `description`, `allergens`, `dietary_tags`, and `image_path` may be empty. CSV duplicate headers, short/long rows and missing cells are rejected. `price_minor` is canonical non-negative EUR cents such as `350`, never a decimal or localized money display, and cannot exceed PostgreSQL `INTEGER` maximum `2147483647`. Boolean accepts only actual booleans or case-insensitive `true/false`, `1/0`, `yes/no`. An image reference, when present, must match the existing `dishes/safe_name.jpg|jpeg|png` contract; no image is downloaded or externally checked.

`Settings` exact headers are `key,value` and the source must contain exactly these six unique keys: `restaurant_timezone`, `delivery_schedule`, `delivery_slot_step_minutes`, `delivery_min_lead_minutes`, `delivery_booking_horizon_days`, and `delivery_fee_minor`. Timezone, weekly JSON schedule and numeric values use the existing runtime validators; `delivery_fee_minor` also cannot exceed PostgreSQL `INTEGER` maximum `2147483647`. Unknown, duplicate, missing, localized, or ambiguous values reject the whole snapshot. A changed value receives a new timezone-aware `updated_at`; an unchanged value preserves its timestamp.

Import [fixtures/menu.csv](fixtures/menu.csv) into `Menu` and [fixtures/settings.csv](fixtures/settings.csv) into `Settings` as UTF-8 comma-separated files. Format identifier, integer, boolean and Settings value columns as plain text to prevent locale conversion. Verify the exact headers and that `delivery_schedule` remains one JSON cell. These are demonstrational DEV values, including delivery fee `350`; they are not production restaurant configuration. The owner creates/populates the real Sheet manually.

Run independent live-source synchronization:

```bash
python -m scripts.sync_menu
python -m scripts.sync_settings
```

Run Google-free fixture mode against a confirmed disposable/development database:

```bash
python -m scripts.sync_menu --fixture fixtures/menu.csv
python -m scripts.sync_settings --fixture fixtures/settings.csv
```

Success prints safe JSON counts (`read`, `created`, `updated`, `deactivated`, `unchanged`, as applicable) and exits zero. Validation/DB failure exits nonzero without partial commit, credentials, DSN, raw Google response, or stack trace. `Menu` is a complete authoritative snapshot, never a partial patch: empty source is rejected, and every existing row omitted from a valid nonempty source becomes unavailable. This can deactivate dishes during a partial upload. Physical deletion is prohibited; returning the same ID restores the existing UUID, preserving historical references. Repeating an unchanged sync creates no duplicates or needless updates. Sheets outage leaves previously synchronized PostgreSQL data usable and does not require backend restart.

Targeted checks are one-line commands:

```bash
.venv/bin/pytest -q tests/unit/test_m7_synchronization.py
TEST_DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/restaurant_test_m7 .venv/bin/pytest -q tests/integration/test_m7_synchronization_postgres.py
.venv/bin/python -m compileall -q app/synchronization scripts/sync_menu.py scripts/sync_settings.py
```

The integration database must be isolated, migrated to `0004`, and have `test` in its name.

## Administration and FAQ completion (M7.2)

When explicitly enabled, open `http://127.0.0.1:8000/admin`. The same Basic Auth
credentials protect the panel, every sync POST and `/admin/unanswered`. The panel
links to the configured Sheet and provides independent POST forms for FAQ, Menu
and Settings. Each form carries an action-bound signed CSRF token valid for 15
minutes. GET and unsupported methods never synchronize. HTML is server-rendered,
escaped, JavaScript-free and returned with no-store, content-type, frame, CSP and
referrer protections.

Google Sheets is the editing interface. Synchronization is manual and successful
changes are used without a backend restart. FAQ retains the empty-active-source
guard and Admin never exposes the CLI `--allow-empty-source` override. Menu is a
complete authoritative snapshot: an empty source is rejected and omitted rows
become unavailable. Settings requires all six approved keys. The panel reports
only safe status categories and service counters; it never renders raw external
bodies, source values, credentials or tracebacks. Existing CLI commands remain
available:

```bash
python -m scripts.sync_faq
python -m scripts.sync_menu
python -m scripts.sync_settings
```

Menu and Settings retain their PostgreSQL transaction guarantees. FAQ uses Qdrant
ordering safeguards but is not a PostgreSQL transaction, so a failed FAQ sync is
not presented as a guaranteed full rollback; inspect safe metadata before retrying.

One process-local gate permits only one Admin synchronization at a time; a second
request receives HTTP 409. The gate is retained until an underlying operation
finishes even if its request is cancelled. It is not a distributed or cross-process
lock and does not cover CLI commands. For MVP operation, never run an Admin sync
and any sync CLI concurrently. Existing PostgreSQL advisory locks remain in force,
but cross-process FAQ synchronization safety is not claimed.

Actual FAQ fallback/unavailable/error outcomes add one `pending` row to the
existing `unanswered_questions` table without changing the user response.
Successful answers, clarification, catalog/order paths and graph replay do not.
`/admin/unanswered` shows only the latest 100 records, newest first, and is
read-only. Common email, phone, contact-introduction, Telegram-handle and token
patterns replace the whole stored text with a fixed marker; malformed, empty or
over-500-character input receives a separate unsafe marker. Original controls,
DEL/C1 controls and invisible Unicode formatting characters also receive that
marker before whitespace normalization. This deterministic
detection is conservative but cannot guarantee recognition or anonymization of
arbitrary names, addresses or other PII in free text.

Every FAQ outcome emits one structured metadata event with fixed category/route,
enumerated outcome and reason, random correlation ID and persistence result. It
does not include raw question, answer, retrieved context, Telegram/thread identity
or order data. A persistence failure is logged by exception type only and never
blocks the existing safe FAQ fallback.

Basic Auth must not be exposed over remote plaintext HTTP. Nonlocal deployment is
supported only behind correctly configured HTTPS termination and trusted proxy/network
policy. The application intentionally does not trust arbitrary client-supplied
`X-Forwarded-*` headers as proof of TLS. Do not set `APP_BIND_HOST=0.0.0.0` merely
to obtain remote access; provide reviewed TLS and proxy trust configuration first.

## Migrations

Migrations never run at application startup:

```bash
uv run alembic upgrade head
docker compose exec backend /app/.venv/bin/alembic upgrade head
```

Never point migration integration tests at a working database.

LangGraph's official saver owns its own additive schema. Initialize it explicitly after PostgreSQL is healthy and before enabling Telegram polling:

```bash
uv run python -m scripts.setup_checkpoints
docker compose run --rm --no-deps backend \
  /app/.venv/bin/python -m scripts.setup_checkpoints
```

The command is repeatable and protected by a PostgreSQL advisory lock. It creates/updates `checkpoint_migrations`, `checkpoints`, `checkpoint_blobs`, and `checkpoint_writes`. It is deliberately separate from application Alembic migrations and is never executed automatically at backend startup.

Migration `0002` adds explicit `menu_items.dietary_tags TEXT[] NOT NULL DEFAULT '{}'`. Apply it through the normal explicit Alembic command before using M4 tools against a database. Dietary tags are source data; they are never inferred from ingredients or allergens. M7.1 imports the explicit Google Sheets Menu column without a new migration.

Migration `0003` adds nullable `menu_items.image_path VARCHAR(255)`. It stores only
a relative logical reference such as `dishes/bruschetta_tomatoes.jpg`; files and
binary image data are not stored in PostgreSQL.

## Development menu seed

After applying migration `0002`, populate a development database with the 15-item synthetic European menu using an explicit command:

```bash
uv run python -m scripts.seed_menu
docker compose exec backend /app/.venv/bin/python -m scripts.seed_menu
```

The command is idempotent: stable UUIDs and `dev-menu-*` source IDs identify only its own rows. A repeated run restores those rows to the declared seed values without creating duplicates or changing other menu records. It performs no schema migration, does not run at backend startup, and never deletes arbitrary data. Review `DATABASE_URL` before running it; the command writes to the configured database and prints only safe JSON counters.

After those 15 rows exist, assign the agreed logical image references manually:

```bash
APP_ENV=development uv run python -m scripts.seed_dish_images
```

This separate idempotent command changes only `image_path`, validates all 15 UUIDs
before updating, and uses one transaction. It never runs at startup and does not
require physical photos. `APP_ENV=development` is only an explicit operator guard;
it does not prove that `DATABASE_URL` points to a development database, so verify
the target independently before running it.

## MCP menu tools

The server can be launched by an MCP host over stdio:

```bash
uv run python -m mcp_server
```

The backend-facing `MenuMcpClient` launches that fixed module command with a restricted child environment and validates structured results. All tools read PostgreSQL in read-only transactions:

- `search_menu(query?, category?, dietary_tags?)` returns at most 20 available dishes; omitted/blank query browses the menu in deterministic order;
- `get_dish(dish_id)` returns current details, price, dietary data, and availability;
- `calculate_cart(items)` requires a nonempty cart, aggregates duplicate IDs and returns the authoritative current EUR `subtotal_minor` without delivery;
- `list_categories()` returns categories containing available dishes, counts, and the category string as both ID and name;
- `browse_menu(category, offset=0, limit=5)` pages available dishes in one required, nonblank category (maximum 120 characters). Offset is non-negative and limit is 1–20. PostgreSQL orders by lowercased name and dish ID, returns `has_more`, and does not create a catalog snapshot. An unknown category returns an empty page;
- `inspect_cart(items)` accepts an empty list, preserves input order and reports current prices and availability. Missing items retain ID and quantity with null price fields; unavailable items retain their price but do not contribute to `available_subtotal_minor`. It does not create a quote, mutate cart state, or authorize checkout.

Cart inputs are bounded to 20 lines, quantity 1–20 per dish after aggregation, and 100 total units. Missing/unavailable dishes, unsupported currencies, or invalid items reject the complete `calculate_cart` calculation; `inspect_cart` reports missing/unavailable items instead and does not replace strict checkout calculation. Search permits a query up to 200 characters and at most 10 dietary tags.

## M5 cart and confirmation

The Telegram order flow supports menu search/details, Russian word forms through canonical lookup plus PostgreSQL full-text fallback, atomic multi-item add, ordered multi-action plans for add/set/decrement/remove, clear/view, delivery contacts, concrete schedule-valid ASAP or exact `DD.MM.YYYY HH:MM` delivery time, authoritative quote, and explicit confirmation. The read-only category tools do not yet imply a Telegram catalog UI. The LLM receives the current non-contact message plus a bounded allowlisted `OrderContext` and returns a typed proposal or cart plan; backend code resolves dish IDs and owns cart mutations, prices and validation. Stored contacts and full checkpoint are excluded from the LLM context; a user may nevertheless type personal data in an ordinary non-contact message. Multi-action dishes are resolved and validated before a candidate cart is committed in one state update.

Outside contact collection, bounded semantic clarification and server-side choices support safe continuation. During name, phone, address and time collection or editing, ordinary text is handled only by the deterministic validator for the expected field, without FAQ or LLM calls; the dedicated cancel-checkout callback preserves the cart. Session- and revision-bound callbacks reject stale actions, and the bounded update replay guard prevents duplicate mutations.

While checkout is explicitly suspended, the expected contact stage is preserved but ordinary text is never captured into it. Contact-like text is rejected before LLM/RAG; safe dish/restaurant questions can use the existing semantic/FAQ paths without resuming checkout. Only the current session-bound **Вернуться к оформлению** action resumes. Exact `Меню`, `🍽 Меню`, `Корзина`, and `🛒 Корзина` commands are handled before active contact input and create the same suspension transition. Each real ACTIVE → SUSPENDED transition emits one notice; subsequent suspended navigation does not repeat it.

Natural dish requests use one strict semantic result. An explicit request to see a dish opens the existing authoritative `DISH_DETAIL` catalog card (including photo/text fallback); questions about price, ingredients or allergens receive only the grounded requested property. The model never assigns a dish UUID or supplies factual dish data. Telegram provides a persistent two-button reply keyboard (`🍽 Меню`, `🛒 Корзина`) on replies that do not require inline markup; contextual inline catalog/checkout controls are retained.

`restaurant_settings` must contain a canonical non-negative integer `delivery_fee_minor`. There is no application default. For the approved development value:

```sql
INSERT INTO restaurant_settings (key, value)
VALUES ('delivery_fee_minor', '350')
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now();
```

Delivery-slot settings are also PostgreSQL runtime data. Add only missing synthetic DEV values with:

```bash
uv run python -m scripts.seed_settings
# or: docker compose exec backend /app/.venv/bin/python -m scripts.seed_settings
```

The command uses `ON CONFLICT DO NOTHING`: it preserves all existing values and never inserts or updates `delivery_fee_minor`. Its weekly schedule is demonstrational, not confirmed restaurant delivery hours. M7.1 Settings sync is a separate explicit production-shaped operation and does not change these DEV seed semantics. ASAP and manual selection both save a concrete timezone-aware timestamp and require **Подтвердить время / Выбрать другое время** before a fresh summary.

The final summary has revision- and independent-session-bound inline actions: **Подтвердить / Изменить / Отменить заказ**. Checkout can be explicitly suspended into the catalog, cart, or FAQ without losing validated fields. FAQ mode is entered only by its session-bound button and supports multiple questions until explicit **Вернуться к оформлению**. Cart changes during suspension invalidate the quote but preserve contacts. Every rendered summary has a fresh opaque session ID, so buttons from an older summary cannot confirm, edit, or cancel after navigation and return. Edit offers cart, name, phone, address, time, and fresh-summary choices; time editing reuses the bounded date/slot button picker. A real change invalidates the previous quote and requires explicit confirmation again. Cancel requires a second destructive confirmation.

Current explicit confirmation creates one durable `orders(calendar_pending)` row, immutable `order_items`, and one `calendar_jobs(pending)` row after authoritative revalidation. Telegram immediately truthfully reports that the order is saved and restaurant transfer is pending; it does not wait for Google. Calendar success later moves the durable order to `placed`. Legacy M5 confirmed snapshots are not auto-placed. Telegram responses continue to use the sanitized delivery helper and existing replay/session guards.

Для абсолютно нового Telegram thread первый catalog checkpoint сохраняет canonical business `draft_revision=0`. Навигация не увеличивает revision; первая cart mutation создаёт revision 1. Поэтому HOME → category → dish → `+` работает без предварительного text order action и так же работает после DEV reset. Mutation callbacks по-прежнему требуют exact active token, acknowledged message ID и revision. Safe stale diagnostics выводит только bounded reason code (`token_mismatch`, `active_message_mismatch`, `business_revision_mismatch` и фактические соседние варианты), без callback token, thread/chat ID, cart или user text.

## DEV-only reset одного Telegram test thread

`scripts/reset_test_thread.py` — ручной аварийный инструмент только для development acceptance. Он использует официальный `AsyncPostgresSaver.aprune([thread_id], strategy="delete")` и полностью удаляет из `checkpoints`, `checkpoint_blobs` и `checkpoint_writes` состояние одного exact thread: корзину, контакты, checkout, до пяти confirmed snapshots, semantic/replay/pending metadata и catalog navigation. Операция необратима средствами приложения. Она не меняет `conversation_state`, `checkpoint_migrations`, меню, settings, заказы или Calendar и не является production retention/pruning solution.

Все три команды требуют exact `APP_ENV=development`. Это только guard: значение не доказывает, что `DATABASE_URL` указывает на development database. Перед reset владелец обязан проверить имя БД в `status`, exact thread ID и остановить backend и любой другой writer этого thread. Межпроцессного lock у CLI нет.

Получение thread ID использует тот же production HMAC helper и текущий `THREAD_ID_HMAC_KEY_ID`. Наиболее безопасен интерактивный ввод: chat ID не печатается в результате и не попадает в shell history/process arguments.

```bash
docker compose run --rm --no-deps -e APP_ENV=development backend /app/.venv/bin/python -m scripts.reset_test_thread resolve-thread
```

Вариант `resolve-thread --chat-id CHAT_ID` допустим, но numeric chat ID сохранится в shell history и может быть виден в process list. Инструмент не выводит secret/chat ID, не перечисляет threads, не обращается к Telegram API и не пишет в PostgreSQL. В текущем проекте нет безопасного handler/log/tool для получения numeric chat ID: владелец должен взять ID из уже доверенного локального источника. Не используйте сторонних Telegram-ботов, не раскрывайте bot token/HMAC secret и не просматривайте checkpoint payloads. Если ID неизвестен, reset заблокирован; минимальный project-native способ его получения требует отдельного архитектурного согласования.

Полный owner runbook (все команды однострочные):

1. Собрать backend из актуального working tree: `docker compose build backend`.
2. Остановить backend и другие writers exact test thread: `docker compose stop backend`.
3. Получить собственный numeric test chat ID из доверенного локального источника и интерактивно вычислить exact thread ID командой выше.
4. Проверить итоговую Compose-конфигурацию без вывода значений secrets: `docker compose config -q`.
5. Выполнить read-only status: `docker compose run --rm --no-deps -e APP_ENV=development backend /app/.venv/bin/python -m scripts.reset_test_thread status --thread-id THREAD_ID`.
6. Проверить `database`, `found`, counts всех трёх checkpoint-таблиц, `confirmed_snapshots` и `reset_allowed` (при limit-case ожидается `confirmed_snapshots=5`; `unknown`/`unavailable` не считать нулём). Имя БД само по себе не доказывает её безопасность.
7. Осознанно подтвердить потерю состояния и выполнить exact reset: `docker compose run --rm --no-deps -e APP_ENV=development backend /app/.venv/bin/python -m scripts.reset_test_thread reset --thread-id THREAD_ID --confirm-thread-id THREAD_ID`.
8. Повторить status из шага 5 и подтвердить `found=false`, нулевые counts и `confirmed_snapshots=unavailable`.
9. Восстановить backend: `docker compose up -d backend`.
10. Проверить запуск: `docker compose ps backend` и `docker compose logs --tail=100 backend`, затем `curl --fail http://localhost:8000/health/live` и `curl --fail http://localhost:8000/health/ready`.
11. Первым Telegram-действием открыть меню, затем карточку блюда и выполнить первую кнопочную mutation. Не выполнять предварительную natural-language cart mutation: она может скрыть fresh-conversation revision defect. После проверки начать checkout и отменить его до confirmation; не создавать confirmed snapshot только ради reset-проверки.

CLI возвращает JSON и ненулевой exit code при ошибке, не печатает traceback, DSN, credentials, PII или произвольный exception text. `RESET_OUTCOME_UNKNOWN` и `VERIFICATION_FAILED` означают: не повторять reset автоматически, запустить только read-only status. При `STATUS_FAILED` сначала проверить configuration/connectivity без destructive команды. При отказе до reset исправить конкретный guard/configuration. Если backend не запускается, оставить его остановленным, проверить safe startup logs/health и не продолжать Telegram acceptance. После успешной проверки возобновление backend выполняет только владелец.

## Tests

Unit tests use synthetic fixtures and mocks and need no real Google/OpenAI/Telegram credentials:

```bash
uv run pytest tests/unit
```

Qdrant integration tests create and remove only unique `faq_test_*` collections:

```bash
TEST_QDRANT_URL=http://localhost:6333 uv run pytest tests/integration/test_faq_qdrant.py
```

Migration integration tests require a separately provisioned empty PostgreSQL database whose name contains `test`:

```bash
TEST_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/restaurant_test \
  uv run pytest tests/integration/test_migrations.py
```

Official saver integration tests require a separate test PostgreSQL URL and remove only their unique synthetic thread rows:

```bash
TEST_CHECKPOINT_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/restaurant_checkpoint_test \
  uv run pytest tests/integration/test_agent_checkpoint_postgres.py
```

MCP stdio integration tests require a separately migrated PostgreSQL database whose name contains `test`. They insert and remove only unique synthetic menu rows:

```bash
TEST_MCP_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/restaurant_mcp_test \
  uv run pytest tests/integration/test_mcp_stdio_postgres.py
```

The M5 integration test uses the same guarded test-only URL, real stdio MCP, official checkpoint, and restores its synthetic setting/menu rows:

```bash
TEST_MCP_DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/restaurant_m5_test \
  uv run pytest tests/integration/test_m5_order_postgres.py
```

Manual Telegram checks should use synthetic contact data and cover `/start` in idle/draft/confirmed; multi-item and ordered multi-action requests; typo and ambiguity clarification without partial mutation; inline ASAP/manual time; FAQ outside contact collection; deterministic handling and cancellation during contact collection; summary editing; stale callbacks and replay; restart recovery; repeated confirmation; and preservation of earlier confirmed snapshots. Verify afterward that business order/calendar tables remain unchanged.

Live Google Sheets/OpenAI/Qdrant verification has passed on synthetic FAQ data, including update and deactivation without restart. Telegram `/start` and FAQ chat flows have also been verified. HTTP diagnostics remain enabled, with centralized redaction of tokens, API keys, authorization headers, URL passwords, and exception tracebacks.

## Current status

M1–M6 are accepted under D78 / ADR-048; M7.1 and M7.2 are incrementally accepted by the owner. M7.3 automated regression is PASS, but Owner LIVE acceptance remains required; M7 is not accepted and schema revision remains `0004`.

The accepted Low MVP limitation UX-A5-04 is that an incomplete named-dish viewing request may return a correct one-item list rather than a photo card. FEATURE-01/02, checkpoint retention/pruning, multi-instance locking, ambiguous free-text PII and Telegram delivery/keyboard visibility remain backlog or residual risks. Acceptance is for the agreed MVP scope, not a production-readiness claim.

## Next milestones

The next activity is owner review of M7.2. Do not start M7.3 automatically; its full regression and LIVE acceptance require separate authorization.
