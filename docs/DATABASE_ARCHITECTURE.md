# Архитектура базы данных

**Статус:** проектная модель для M1. Реальную миграционную схему проверять по `alembic/versions/`. PostgreSQL — runtime source of truth.

## M7.2 unanswered-question invariants

M7.2 переиспользует существующую `unanswered_questions` без migration; schema head
остаётся `0004`. Только фактические FAQ fallback/unavailable/error outcomes создают
UUIDv4 row со status `pending`. Сохраняется только нормализованный safe text либо
fixed marker; исходный текст, Telegram/chat/thread identifiers, контакты, order
context и transcript не сохраняются. Ошибка INSERT не меняет пользовательский
fallback. Admin query read-only, newest-first и ограничен 100 rows. Это не workflow
назначения/ответа оператором и не обещание полной anonymization произвольного free text.

## M7.1 synchronization invariants

Schema head остаётся `0004`; M7.1 не добавляет tables/columns/migrations. `Menu` authoritative ownership определяется существующим unique `menu_items.source_row_id` для всех текущих строк, включая `dev-menu-*`: присутствующая строка upsert-ится с сохранением `id`, отсутствующая получает `available=false`, physical delete запрещён. Поэтому `order_items.menu_item_id` и immutable price/name snapshots остаются валидными. `Settings` атомарно меняет только шесть delivery keys; остальные `restaurant_settings` сохраняются.

Google/CSV snapshot загружается и валидируется до transaction. Menu и Settings используют отдельные transaction advisory locks и ordered `FOR UPDATE`; placement использует `SERIALIZABLE`, сначала Menu, затем Settings `FOR SHARE`. Sync не вводит обратного lock order и не меняет `orders`, `order_items` или `calendar_jobs`.

## Таблицы
| Таблица | Основные поля | Ограничения / назначение |
|---|---|---|
| `menu_items` | `id`, `source_row_id`, `name`, `description`, `ingredients`, `allergens`, `dietary_tags`, `category`, `price_minor`, `currency`, `available`, `image_path` | Уникальный `source_row_id`, `price_minor >= 0`; optional relative media reference без binary/URL/absolute path |
| `restaurant_settings` | `key`, `value`, `updated_at` | `key` PK; проверка типов на уровне sync service |
| `orders` | `id`, `telegram_user_id`, `customer_name`, `phone`, `address`, `requested_at`, `subtotal_minor`, `delivery_fee_minor`, `total_minor`, `currency`, `status`, `confirmation_key`, `calendar_event_id` | Уникальный `confirmation_key`; снимок суммы |
| `order_items` | `id`, `order_id`, `menu_item_id`, `quantity`, `unit_price_minor`, `line_total_minor`, `name_snapshot` | FK на заказ/блюдо, `quantity > 0`; снимок цены и названия |
| `conversation_state` | `thread_id`, `user_id`, `updated_at` | Только application metadata M1; не используется как LangGraph checkpoint |
| `faq_sync` | `source_row_id`, `content_hash`, `indexed_at` | Контроль версии FAQ в Qdrant |
| `unanswered_questions` | `id`, `sanitized_question`, `created_at`, `escalation_status` | Только обезличенный текст |
| `calendar_jobs` | `id`, `order_id`, `attempt_count`, `status`, `next_attempt_at`, `last_error` | FK на заказ; unique `order_id`, ровно одна job на durable order; retry M6.2 обновляет эту строку |

## Связи
`orders 1:N order_items`; `menu_items 1:N order_items`; `orders 1:1 calendar_jobs` через unique FK `calendar_jobs.order_id`. Внешние ключи и индексы обязательны.

## Деньги и подтверждение
EUR; integer minor units. Сумма позиций, доставка и общий итог вычисляются сервером. При изменении цен/доставки до подтверждения нужен новый показ итоговой суммы и новое подтверждение. После подтверждения snapshots не переписываются. `confirmation_key` обеспечивает идемпотентность заказа; для Calendar нужна отдельная защита от дублей.

## Источники и синхронизация
- Google Sheets `Menu`: id, название, описание, ингредиенты, аллергены, dietary tags, категория, цена, доступность. Реализация sync dietary tags остается M7; валидировать вход, не допускать частичного применения ошибочного набора.
- В M5.2-A4 runtime settings существуют только в PostgreSQL. Google Sheets `Settings` — будущий M7 editing/sync surface и сейчас не читается.
- Google Sheets `FAQ`: id, category, question, answer, updated_at, active; Qdrant хранит embeddings, `content_hash` и metadata. Таблица `faq_sync` зарезервирована для будущего audit/job metadata и в M2 не используется как второй источник текущего sync state (ADR-009).
- Не удалять блюда, уже упомянутые в заказах, при удалении строки Sheets; использовать безопасную деактивацию.

## Миграции и тесты
Alembic; миграции запускаются отдельной командой; проверять clean database и повторный upgrade. Тесты — на отдельной БД, без реальных контактов. Не выполнять destructive операции на рабочей БД.

## Development menu seed

`python -m scripts.seed_menu` — явная DEV-only operator command, не migration и не startup hook. Набор владеет только 15 парами stable UUID5 / `source_row_id` с namespace `dev-menu-*`. Перед upsert команда под transaction advisory lock проверяет отсутствие конфликтующих UUID/source pairs; конфликт откатывает всю transaction. Повторный запуск обновляет только эти пары до declarative seed state, не создаёт дубликаты, не удаляет другие menu rows и не выводит DSN/credentials. Working development DB `restaurant` содержит этот набор; production data mechanism и Google Sheets Menu sync остаются M7.

## LangGraph checkpoint schema — M3.2

Official `langgraph-checkpoint-postgres==3.2.1` управляет четырьмя служебными таблицами в той же PostgreSQL database:

- `checkpoint_migrations` — версии official saver migrations;
- `checkpoints` — checkpoint metadata/state по составному PK (`thread_id`, `checkpoint_ns`, `checkpoint_id`);
- `checkpoint_blobs` — сериализованные channel values;
- `checkpoint_writes` — промежуточные writes/tasks.

Эти таблицы не дублируют и не заменяют `conversation_state`. Их DDL принадлежит версии official saver и намеренно не отражается в SQLAlchemy ORM/Alembic metadata приложения. Одноразовая/повторная инициализация выполняется явно командой `python -m scripts.setup_checkpoints`, которая вызывает official async `setup()` под PostgreSQL advisory lock. Backend startup DDL не выполняет: при `TELEGRAM_ENABLED=true` отсутствие таблиц или недоступность saver приводит к startup failure/readiness 503, а не к in-memory fallback.

Psycopg соединения saver используют `autocommit=True`, `prepare_threshold=0`, `row_factory=dict_row`; бизнес engine продолжает использовать SQLAlchemy/asyncpg. Integration tests требуют отдельный `TEST_CHECKPOINT_DATABASE_URL` с `test` в имени БД и удаляют только созданные ими synthetic thread rows.

## Реализация M1
Начальная миграция `alembic/versions/0001_initial_schema.py` создает все восемь таблиц, PK/FK, уникальный `confirmation_key`, индексы и базовые CHECK-ограничения. `orders.delivery_fee_minor` имеет `NOT NULL` и CHECK `>= 0`. Миграция выполняется только отдельной командой, не при startup приложения.

`ingredients` и `allergens` реализованы как PostgreSQL `TEXT[] NOT NULL`. Для M1 это нормализует список строк без неограниченной JSON-структуры, сохраняет порядок исходных значений и допускает штатные PostgreSQL array-операторы/индексы позднее. Отдельные справочники и связи many-to-many для текущего одноресторанного MVP избыточны; формат элементов и нормализация входа остаются ответственностью будущего sync service.

## Реализация M4

Миграция `0002_add_menu_item_dietary_tags.py` отдельно от M1 добавляет `menu_items.dietary_tags TEXT[] NOT NULL DEFAULT '{}'`. Существующие блюда получают пустой массив, который означает только отсутствие подтвержденных тегов, а не доказательство dietary suitability. Теги не выводятся автоматически из ingredients/allergens; будущий M7 sync должен принимать явные нормализованные значения источника.

MCP repository использует существующий SQLAlchemy model и для каждого tool call открывает транзакцию с `SET TRANSACTION READ ONLY`. `calculate_cart` читает актуальные rows одним запросом и вычисляет line totals/subtotal в Python integer minor units; таблицы cart/order не изменяются.

## Реализация M5

- Migration `0003` добавляет только nullable `menu_items.image_path VARCHAR(255)`; existing rows получают NULL, downgrade удаляет только колонку. Runtime считает значение недоверенным и проверяет его в media resolver, поэтому DB CHECK формата не добавлен.
- `scripts.seed_dish_images.py` — отдельная ручная команда для 15 stable DEV UUID. Она требует exact явно заданный `APP_ENV=development`, до updates проверяет весь набор и в одной transaction меняет только `image_path`. Скрипт не запускается автоматически. Guard не подтверждает назначение `DATABASE_URL`; проверка target DB остаётся ответственностью разработчика.

M5.2-A5.2-R1 проверил `0002 → 0003`, clean/repeated head upgrade, downgrade/re-upgrade, nullable `image_path`, ORM/schema match, official checkpoint compatibility и DEV image seed на новой isolated PostgreSQL 17 C.UTF-8 БД. Seed доказан idempotent, path-only, row-count preserving и atomic при отсутствии одного required UUID. Рабочая/development БД не использовалась.

M5.2-A5.3-R2 не меняет schema/MCP contracts и не запускает M6 persistence. DEV seed содержит 15 dishes, из которых только duck UUID `b4ff81ab-64ae-5e4b-8d9f-2c0b977eaafe` (`dev-menu-011`) имеет `available=false`; image mapping остаётся `dishes/duck_leg_orange.jpg`. Working DB не изменялась; suite прошёл на isolated PostgreSQL 17 C.UTF-8 test DB.

- Persistent cart table не добавляется. Official checkpoint хранит JSON-safe bounded state: stage, current callback action/revision/optional destructive confirmation ID, canonical `{dish_id, quantity}`, candidates/full pending batch, optional pending destructive action/return stage/session ID, validated contacts, quote/revision, immutable current/archive confirmed snapshots и до 32 processed Telegram updates. Destructive callback data содержит bounded action name, integer draft revision и short opaque session ID без PII; остальные callbacks сохраняют action/revision.
- M5.2-A2.1 добавляет только optional checkpoint values без DB migration: до 10 FIFO typed semantic events, `last_action` и trusted public `last_referenced_dish_name` до 80 символов. Raw user/assistant messages, contacts, IDs, callback/session payload, quote/confirmed bodies и replay responses не копируются в semantic history или LLM context. Старые checkpoints без этих keys читаются с empty defaults.
- M5.2-A2.2 не меняет PostgreSQL/Alembic schema: составной cart plan и вложенные resolved dish IDs сохраняются в существующем JSON-safe `action_proposal`/`pending_batch`. После полной resolution/validation весь итоговый cart возвращается одним terminal graph update; отдельных writes на каждую операцию нет. Official saver может восстановить terminal pending write целиком при сбое финального checkpoint, поэтому наблюдаемое cart state остается old-or-complete, но не частичным.
- M5.2-A4 также не требует migration: official checkpoint получил optional JSON-safe `checkout_suspended`, bounded return stage/mode, opaque 12-character navigation ID и independent 12-character summary session ID. Navigation context не копирует name/phone/address. Старые checkpoints используют отсутствующие keys как safe defaults; invalidated summary IDs не восстанавливаются из Telegram markup.
- Complete A4 UX corrections также используют только optional checkpoint values: bounded `delivery_picker`, одноразовый `post_cancel_navigation_id` и transient `catalog_recovery_screen`. Picker содержит только даты/aware slot timestamps и opaque session, без contact PII; callback передаёт index, а не timestamp. Schema/Alembic и official saver tables не меняются.
- Final A4 UX corrections, accepted 2026-11-24, добавляют только optional `stale_summary_navigation_id`; FAQ typing task и chat action в checkpoint не сохраняются. Root cart count и dish keyboard blocks вычисляются из существующего cart state. Cancel-checkout завершает старую session и использует отдельный `post_cancel_navigation_id`. DB schema, migrations, delivery settings и confirmed snapshots не меняются.
- Validated name/phone/address находятся в checkpoint и поэтому являются PII. Unconfirmed draft очищается при cancel; до пяти confirmed snapshots суммарно сохраняются FIFO для M6. Production retention/pruning и удаление archive пока не определены.
- `OrderSettingsRepository` читает `restaurant_settings['delivery_fee_minor']` внутри `SET TRANSACTION READ ONLY`; допускается только canonical non-negative integer string. Missing/invalid/negative value блокирует summary/confirmation.
- Тот же repository fail closed читает `restaurant_timezone`, `delivery_schedule`, `delivery_slot_step_minutes`, `delivery_min_lead_minutes`, `delivery_booking_horizon_days`. `delivery_schedule` — JSON object с семью английскими weekday keys и массивами непересекающихся `["HH:MM", "HH:MM"]`; несколько интервалов в день разрешены, end исключён.
- `python -m scripts.seed_settings` — явная DEV-only команда. Она вставляет только отсутствующие пять delivery-slot keys через `ON CONFLICT DO NOTHING`, не содержит и не меняет `delivery_fee_minor`, не выполняется на startup и не является M7 sync. Встроенное расписание синтетическое и демонстрирует формат, а не реальные часы ресторана.

Будущий совместимый Google Sheets `Settings` format (не используется в M5.2-A4):

| key | value | description | example |
|---|---|---|---|
| `restaurant_timezone` | IANA timezone | timezone ресторана | `Europe/Madrid` |
| `delivery_schedule` | weekly JSON | интервалы доставки по дням | `{"monday":[["12:00","16:00"],["18:00","22:00"]],...}` |
| `delivery_slot_step_minutes` | canonical integer | шаг slot grid | `30` |
| `delivery_min_lead_minutes` | canonical integer | minimum lead | `60` |
| `delivery_booking_horizon_days` | canonical integer | maximum local booking date offset | `7` |
| `delivery_fee_minor` | canonical integer | EUR delivery fee in minor units | `350` |
- В основной development-БД key установлен явной operator-операцией в `350` minor units. Это runtime data, не Alembic migration и не application default.
- M5 не выполняет INSERT/UPDATE в `orders`, `order_items`, `calendar_jobs` или menu rows. Quote и confirmation остаются checkpoint draft; durable order появляется только в M6 после повторной проверки.

## M6 durable placement и Calendar delivery (ACCEPTED, D78)

`orders.status` начинается с `calendar_pending`; `calendar_jobs.status` — с `pending`, `attempt_count=0`. Одна `SERIALIZABLE` transaction с row locks на фактически проверяемые menu/settings исключает изменение цен/availability/fee/slot между authoritative validation и INSERT. `orders.confirmation_key` обеспечивает placement idempotency, unique `calendar_jobs.order_id` — one-job-per-order. Snapshot order/items после commit не пересчитывается по текущему меню.

Business transaction и LangGraph checkpoint остаются разными transactions. Stable key сохраняется в summary checkpoint до business attempt; после business commit checkpoint хранит только `order_id` + key. D76 unknown outcome сохраняет original key/snapshot и `placement_reconciliation_pending`; до reconciliation checkpoint не разрешает destructive checkout transition. Recovery сверяет owner и immutable snapshot до current menu/settings validation. Historical checkpoint versions могут продолжать содержать PII; production pruning/retention не реализованы и полного удаления PII проект не заявляет.

M6.2 не меняет schema head `0004`. Worker отдельной короткой transaction выбирает due `pending` job, фиксирует `processing` и увеличивает `attempt_count`, затем освобождает locks до Google HTTP. Успех одной transaction сохраняет `orders.calendar_event_id`, `orders.status=placed` и `calendar_jobs.status=succeeded`. Transient normal API failure возвращает ту же строку в `pending` с `next_attempt_at`; после пятой попытки либо permanent error устанавливается `failed`. D77 допускает recovery interrupted processing/DB finalization за этим budget на той же строке и stable event ID. Startup recovery переводит оставшийся `processing` в due `pending`. Manual retry сбрасывает budget только существующей failed job, не создавая строк.

## Нерешенные вопросы
Schema head accepted M6 — `0004`. Production retention/pruning checkpoint history с PII остаётся отложенным риском. Calendar worker рассчитан на утверждённый single-instance deployment; production multi-instance lease/locking не реализован.

## DEV-only exact thread reset (D33)

Официальный `langgraph-checkpoint-postgres 3.2.1` при `aprune([thread_id], strategy="delete")` выполняет `DELETE` последовательно для `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` внутри одного `psycopg` transaction context. Успешный выход выполняет commit, исключение — rollback. Fault-injection integration test вызывает PostgreSQL exception после первого `DELETE` и подтверждает сохранение всех трёх наборов строк.

Reset не затрагивает `checkpoint_migrations`, `conversation_state`, `menu_items`, `restaurant_settings`, `orders`, `order_items` и `calendar_jobs`. `status` выполняет только `SELECT`, сообщает `current_database()` и counts; confirmed snapshots считаются только через штатно десериализованный latest checkpoint official saver. При невозможности безопасного чтения возвращается `unknown`, а не `0`. Production retention/pruning остаётся задачей M6/D34.

R4.2 schema не меняет. В JSON-safe LangGraph state pristine catalog thread теперь явно получает `draft_revision=0` в том же catalog checkpoint, что и первый pending UI/replay transition. Это canonical initial value, не business mutation и не migration; navigation сохраняет 0, первая mutation сохраняет 1. Existing explicit invalid revision не исправляется автоматически.
