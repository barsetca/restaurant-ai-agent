# Restaurant AI Agent — M5.2 Design Handoff

## Final closure status — 2026-11-26

M5.2-A5 is **ACCEPTED / OWNER LIVE VERIFIED WITH APPROVED MVP LIMITATIONS** and M5 is **ACCEPTED / COMPLETED** by D61. R5.3 is the final functional baseline. This design handoff is retained for history; it does not authorize more M5 functional changes. The next milestone is M6, **NOT STARTED / READY FOR DESIGN**.

The only accepted final semantic limitation is UX-A5-04 at Low severity: an incomplete request to view a named dish can return the authoritative single-item list rather than open the card. There is no claim of absolute semantic-classification stability. UX-A5-16 is closed after R5.3 targeted LIVE suspended-checkout controls PASS 26/26. Other deferred work remains FEATURE-01, FEATURE-02, UX-A5-01, UX-A5-15, UX-A5-18, checkpoint retention/pruning, multi-instance coordination, free-text PII ambiguity, Telegram delivery/keyboard ambiguity and unrun Qdrant integration.

The M5 no-placement boundary remains mandatory for M6 design: confirmed checkpoint snapshots are not `orders`, and no M5 confirmation has created `orders`, `order_items`, or `calendar_jobs`. M6 planning must explicitly resolve only the open architecture/product questions already documented; do not infer a new decision from this closure.

**Дата подготовки:** 2026-11-19  
**Назначение:** передача согласованного UX и архитектурного замысла M5.2 в новый чат ChatGPT / Codex.  

## R5 owner-approved override D35–D52 (2026-11-25)

IMPLEMENTED / AUTOMATED VERIFIED / OWNER LIVE PENDING. Natural dish requests use the existing semantic extractor rather than Telegram regex classification. The typed result distinguishes opening the existing catalog card from direct questions about price, ingredients, allergens, availability or one ingredient; backend menu resolution and `DishDetail` remain authoritative. Ambiguity, absence, unavailability, MCP failure and invalid structured output fail safely without cart/checkout mutation.

Persistent reply navigation contains `🍽 Меню` and `🛒 Корзина`; exact emoji/non-emoji commands are deterministic, case-insensitive and trim-normalized. Inline catalog/checkout keyboards remain. Confirmed state exposes a revision-bound «Новый заказ» only below the five-snapshot limit. D17, D32, D34 and no-placement M5 boundaries remain unchanged.

ADR-024 and ADR-030 are superseded only where they conflict with D46–D51: while checkout is suspended, ordinary text is never captured as a contact value, but safe semantic/FAQ requests may be processed without resume. Potential contact/PII input is blocked before LLM/embeddings. Explicit resume is the sole resume path; cart changes remain allowed through existing deterministic runtime and invalidate stale summary. ACTIVE → SUSPENDED produces one logical notification; repeated suspended navigation does not. Legacy checkpoints remain readable and no new persistence format is required.
**Статус документа:** исторический design handoff; M5.2-A4 принят владельцем 2026-11-24. Остальные future increments не разрешены автоматически.

## R5.2 OWNER APPROVED D53–D60 (2026-11-25)

Detected contact-like data is blocked locally before semantic extractor/FAQ embeddings; persisted contacts, checkpoint payloads and confirmed snapshots remain outside `OrderContext`. Text without detectable PII signal is allowed to the shared semantic classifier, including numeric dish requests. This intentionally accepts the MVP residual risk of unstructured ambiguous PII and does not introduce a new classifier/service. `checkout_suspend_mode` is compatibility/context metadata only: FAQ, card/property and cart semantics all use the normal extractor. The one suspension notice tells the user to resume before contact entry. R5.2 is ready only for final OWNER LIVE; M6/M7 remain out of scope.

## R5.3 targeted correction handoff (2026-11-26)

Owner R5.2 LIVE found two target defects only. A named-dish viewing verb must produce typed card intent, not a generic list; the prompt now states that generic semantic rule. A cart mutation while checkout is suspended must preserve the saved stage for explicit resume/cancel authority; the runtime now does so for single and batch plans while keeping revision/token guards. Next work is restricted to the two OWNER LIVE scenarios in report 086. UX-A5-15/01/18 and FEATURE-01/02 remain deferred.
**Основа:** актуальные проектные документы и `024_M5_2_A1_confirmation_fix_snapshot(1).zip`, плюс решения владельца, согласованные в диалоге.  
**Приоритет:** явные решения владельца → `docs/DECISIONS.md` → `docs/ORIGINAL_REQUIREMENTS.md` → архитектурные документы → этот design handoff. При расхождении с фактическим кодом выявить и зафиксировать расхождение, не подменять молча.

## 1. Цель и границы

M5.2 делает Telegram-заказ контекстно понятным и безопасным, объединяет просмотр меню и выбор блюд в один интерфейс, позволяет свободно переходить между каталогом, корзиной, FAQ и оформлением, не теряя draft. LLM интерпретирует свободный текст, но **не** владеет корзиной, ценами, навигационными callback или необратимыми переходами. A3.4 (catalog cart mutations, checkout entry/UX и persistent local MCP session) принят владельцем 2026-11-23; следующие design increments требуют отдельных задач.

**Важное разграничение:** M5.2-A1 уже реализована; M5.2-A2 (контекст и семантика) и последующие UI-инкременты здесь **спроектированы**, но в приложенном snapshot не реализованы. M5 остается IN PROGRESS до необходимой приемки. M6 (business orders и Calendar), M7 (Sheets Menu/Settings sync), production outbox, distributed locking — вне M5.2. Нельзя сообщать пользователю, что заказ передан ресторану, пока не реализована соответствующая M6 persistence.

**Superseding implementation note (ADR-024, 2026-11-19):** A2.3 deterministic checkout boundary реализована. Во всех `collecting_*` contact stages ordinary text является только значением ожидаемого поля; FAQ, embeddings, contextual LLM, semantic continuation и text navigation там запрещены. Старые строки ниже про FAQ/каталог во время contact collection являются историческим дизайном будущего checkout suspension и не описывают текущую реализацию. Для выхода используется callback «Отменить оформление», который сохраняет cart и очищает unconfirmed contacts/quote/session.

**A4 implementation note (ADR-030–032, accepted 2026-11-24):** явные session-bound «Меню», «Корзина» и «Задать вопрос» безопасно приостанавливают checkout; только после «Задать вопрос» ordinary text попадает в FAQ. Resume возвращает к missing field/exact edit stage. Summary Variant B реализован independent session ID; старые кнопки S1 не действуют после S2 даже при неизменном `draft_revision`. Полный кнопочный date/time picker, `/start`/restart recovery, три отдельные отмены и direct catalog/cart Resume реализованы; owner LIVE acceptance завершена.

**Final UX note (ADR-033, accepted 2026-11-24):** owner LIVE подтвердил все 11 финальных UX-требований. Реализация включает root cart/count, последовательные cart item blocks, FAQ-only typing lifecycle, единый русский date/time copy, stale-summary recovery с fresh quote/session, cancel checkout на текущих catalog/cart screens, post-cancel navigation и клиентские no-slot messages. Summary actions не показываются под recovery warning без актуального состава. A4 ACCEPTED; A5/M6/M7 не разрешены без отдельного задания.

**Final LIVE regression note (ADR-033 correction, accepted 2026-11-24):** snapshot 070 зафиксировал UX-17/UX-22 FAIL и UX-26; после correction и controlled recreate owner подтвердил UX-17/22/26 PASS. Root cart имеет разрешённый `CATEGORIES → CART` transition. Stale summary Confirm/Edit/Cancel до graph dispatch сверяются с current checkpoint под existing lock: exact current summary сохраняет business action, mismatch преобразуется только во внутренний `recover_stale_summary`; Telegram не принимает этот internal action извне. Recovery повторно валидирует cart, contacts, slot и quote и создаёт новую session. Initial time screen использует единый текст «Выберите дату и время доставки:» и кнопки «Как можно скорее»/«Дата и время».

## 2. Подтвержденный baseline реализации

- Python 3.12, FastAPI, `python-telegram-bot`, LangGraph, official PostgreSQL `AsyncPostgresSaver`, OpenAI, Qdrant FAQ, локальный stdio MCP, PostgreSQL, SQLAlchemy/Alembic.
- `AgentState` — `TypedDict(total=False)` с JSON-safe cart, `order_stage`, contacts, quote, revision, pending batch, pending destructive action, confirmed snapshots, replay metadata. Отдельной таблицы корзины нет.
- `OrderDialog` — deterministic business state machine; существующий `OrderIntentProposal` содержит action/items/query/category/dietary tags/confidence/clarification; это **старый контракт**, не новый outcome union.
- MCP `search_menu`, `get_dish`, `calculate_cart` — read-only источник меню и суммы позиций; доставка — read-only `restaurant_settings.delivery_fee_minor`. EUR integer minor units. Лимиты: 20 distinct cart lines, 20 единиц на блюдо, 100 единиц суммарно; поиск до 20 позиций.
- `draft_revision` относится к изменению бизнес-данных. Telegram callbacks сейчас в основном `order:<action>:<revision>`.
- M5.2-A1: при непустом активном неподтвержденном draft `new_order`, `clear`, `cancel` требуют отдельной кнопки. Каждый запрос получает новый `confirmation_id` (12 URL-safe chars); destructive callback `order:<action>:<revision>:<confirmation_id>` проверяется по action/stage/revision/session. Отказ не меняет cart/contacts/quote; старые sessions fail safe. Текст не заменяет destructive callback.
- `/start` не очищает draft. Подтвержденные snapshots immutable; current + archive — максимум 5 на thread. После M5 confirm только checkpoint snapshot, не `orders` row.
- Последний зафиксированный отчет: 160 host tests PASS, 8 external integration skips; A1 manual acceptance в документах еще отмечена как pending. Владелец позднее сообщил «будем считать, что проверки прошли»; перед формальным READY нужно согласованно обновить статус документации, не выдавая неисполненные external tests за PASS.
- Snapshot показывает, что полноценного `CatalogController`, `ui_view`, `conversation_context`, `ContextBuilder`, outcome `action/clarify/unsupported` и image handling пока нет.

## 3. Неизменяемые архитектурные инварианты

1. **PostgreSQL/MCP — источник истины для меню, доступности и цен.** LLM не придумывает dish ID, allergens, цены или итог.
2. **Checkpoint — источник истины для текущего draft и диалога.** Telegram markup — отображение, а не хранилище корзины.
3. **Навигация не меняет бизнес-данные.** Просмотр категории, карточки, FAQ и переходы назад не повышают `draft_revision`.
4. **Бизнес-изменение** (cart/contacts/time) повышает `draft_revision`, инвалидирует quote и требует новой summary перед confirm.
5. **Выход из summary инвалидирует ее кнопки независимо от изменения draft** — выбранный владельцем вариант B. Для этого нужен отдельный от `draft_revision` механизм актуальности UI/summary.
6. **Деструктивные действия** над непустым active draft проходят A1 barrier с session ID. Новая UI-логика не должна обходить этот barrier.
7. **Старые Telegram кнопки не могут мутировать state.** Replay `update_id`, per-thread lock и серверные проверки callback сохраняются.
8. **Confirmed snapshots immutable.** Новый выбор после confirmed начинает новый draft, не меняет старый snapshot и не переписывает confirmation key.
9. **FAQ/вопрос посреди заказа не интерпретируется как поле контакта.** Отвечать на вопрос и продолжать прежний сценарий.
10. **PII не передавать LLM как часть ContextBuilder и не логировать.** Хранение валидированных contacts в checkpoint уже согласовано, но retention остается открытым.

## 4. Единый пользовательский каталог — согласованное UX-решение

**Одна кнопка «Меню»** вместо отдельных «Меню» и «Выбор блюд». Не существует отдельного режима «только посмотреть» или кнопки «Начать заказ». Пользователь может изучать меню и добавлять позиции в любой момент. Первое добавление автоматически создает/активирует неподтвержденный draft. `/start` — безопасный вход, без очистки.

### 4.1 Экраны

| Экран | Содержимое | Действия |
|---|---|---|
| Home | Краткое приветствие, «Меню»; пользователь может задавать вопросы текстом | Открыть категории; корзина при наличии |
| Categories | Закуски, салаты, основные блюда, десерты, напитки | Открыть категорию; назад |
| Category list | Название, цена, текущее количество каждой позиции | Открыть карточку; `+` / `−`; пагинация; назад |
| Dish detail | Фото при наличии, описание, ингредиенты, аллергены, цена, доступность | `+` / `−`; назад в прежнюю категорию/страницу; корзина |
| Cart | Состав, количества, рассчитанные цены/суммы | Изменить количество, удалить, продолжить выбор, оформление, очистить/отменить с A1 guard |
| Checkout | Недостающие имя, телефон, адрес, время | Продолжить, открыть меню/корзину, задать вопрос |
| Summary | Полный состав, доставка, итог, contacts/time | Подтвердить, изменить, отменить; любой выход инвалидирует текущую summary |

«Корзина» доступна на экранах каталога **только если cart непустая**. «Продолжить выбор» из корзины возвращает на последнюю страницу каталога (category/page/dish). Для большого меню — небольшие страницы, ориентир ~5 блюд, без жесткого требования менять MCP `search_menu` limit на 5. Не показывать unavailable блюдо как доступное к добавлению; его информационное отображение и поведение фильтра уточнить на UI design pass.

### 4.2 Навигация

- `dish detail → category list (тот же page) → categories → home`.
- `catalog → cart → продолжить выбор` восстанавливает прежний каталог.
- Каталог, корзина и checkout не являются взаимоисключающими бизнес-режимами.
- `ui_view`/`navigation_context` независимы от `order_stage`. Не использовать `order_stage` как единственный идентификатор экрана.
- `CatalogController` — **предлагаемая** отдельная orchestration-компонента для view/category/page/back; не должна дублировать cart/quote/domain logic `OrderDialog`.
- Кнопки навигации не вызывают LLM; свободный текст проходит state-aware intent path.

## 5. Независимые измерения состояния

Предлагаемая модель (имена уточнить после анализа кода):

```text
order_stage          — бизнес-этап draft (idle/contacts/edit/confirmation/confirmed/...)
ui_view              — текущий экран (home/categories/list/detail/cart/checkout/summary/...)
dialog_context       — last_action, expected_input, last_referenced_dish_id, recent_interactions
navigation_context   — category, page, dish_id, return_view
checkout_suspended   — признак временного выхода из checkout, без потери заполненных полей
pending_clarification — ограниченное уточнение, ожидающее явного ответа
summary_session      — текущая уникальная сессия summary (отдельно от destructive confirmation_id)
```

Все значения должны быть bounded, JSON-safe и совместимыми со старыми checkpoints через optional state keys/default handling. Имена и точные typed contracts — предмет первого implementation design review, а не утверждение о существующем коде.

**Приоритет state transitions:** replay/stale validation → pending destructive barrier → deterministic callback/expected-input guards → context-aware classification свободного текста → deterministic domain mutation → state/UI response. Переходы не должны случайно сохранять вопрос «Покажи салаты» как имя клиента.

## 6. M5.2-A2 — ContextBuilder и интерпретация свободного текста

### 6.1 Bounded sanitized context

Строить контекст **из существующего checkpoint**, а не из полного Telegram history и не из произвольных сообщений пользователя. Передавать в LLM только необходимое:

- `order_stage`, `ui_view`, ожидаемый тип ввода (`expected_input`);
- есть ли активная корзина, количество позиций/единиц, при необходимости названия **публичных** блюд и их количества;
- `last_action`, `last_referenced_dish_id`/публичное название, активная категория;
- последние ~3–5 содержательных exchanges (ориентир до 10 turns), включая смысл нажатых кнопок;
- allowlist допустимых действий в текущем контексте.

**Исключить из LLM prompt:** телефон, адрес, имя клиента, raw Telegram/chat IDs, HMAC secrets, full checkpoint, полные confirmed snapshots, технические credentials, произвольные длинные логи. Историю ограничить по числу событий и длине строк; PII redaction до передачи. Публичные названия блюд допустимы. Не хранить необработанные свободные сообщения бесконечно. При новом заказе очистить устаревшие ссылки на блюда и навигационный контекст, не удаляя immutable confirmed archive.

### 6.2 Structured outcome

Заменить/обернуть старый single-proposal контракт типизированным outcome (точная Pydantic-схема после design review):

- `action` — допустимое действие и строго типизированные аргументы;
- `clarify` — безопасный короткий вопрос с allowlisted вариантами ответа;
- `unsupported` — запрос не поддержан или смысл нельзя надежно определить.

Python проверяет outcome, текущую stage, action allowlist, bounds и необходимые параметры. LLM **не** задает произвольные callback actions; кнопки строит backend. `pending_clarification` хранится в checkpoint; callback ответа на уточнение разрешается deterministic без LLM, свободный текст интерпретируется с учетом pending state. Сбрасывать pending при разрешении, cancel и явной смене контекста. Не полагаться только на confidence score.

### 6.3 Обязательная семантика

| Сообщение | Ожидаемое поведение |
|---|---|
| «Заказ» при непустой корзине | Уточнить: показать корзину или перейти к оформлению; не очищать |
| «Хочу оформить заказ» | Продолжить checkout текущего draft |
| «Покажи мой заказ» | Показать cart/current draft, не создать новый |
| «Новый заказ» при active draft | A1 destructive confirmation, не немедленный reset |
| «Я добавлял брускетту и лимонад» | Распознать как сообщение о прошлом/состоянии; не добавлять повторно без явного намерения |
| «Что с предыдущим заказом?» | Отличить вопрос о ранее подтвержденном заказе от команды добавить; отвечать только в пределах реально сохраненного checkpoint и возможностей M5; не выдумывать статус доставки/размещения |
| «Покажи салаты» при сборе имени | **SUPERSEDED ADR-024:** валидировать только как имя; не вызывать каталог/LLM |
| «Какие аллергены у этого блюда?» после карточки | Использовать `last_referenced_dish_id` и MCP details; при неоднозначности уточнить |
| FAQ-вопрос в checkout | **SUPERSEDED ADR-024:** валидировать только как ожидаемое поле; FAQ доступен после callback-отмены checkout |
| «Отмена» при active draft | A1 destructive confirmation, если действие уничтожает непустой draft |

Детерминированные правила для однозначных команд и валидаторов телефона/времени остаются первыми. Не отправлять очевидные button actions в LLM. При сомнении уточнять; не мутировать cart по прошедшему времени или предположению.

## 7. Checkout, вопросы и возврат

**Текущая A2.3 boundary:** initial/edit contact collection полностью детерминирован. Один раз перед первым полем показывается уведомление о сборе контактов и возможности редактирования. На каждой contact stage доступна session-bound кнопка «Отменить оформление»; она сохраняет cart, очищает contacts/quote/checkout session и возвращает `idle`. Следующие пункты про уход в FAQ/каталог относятся к будущим A3/A4 `checkout_suspended`, не к текущей реализации.

- Сбор `name → phone → address → requested_at` остается последовательным. По ADR-031 ASAP и точный ввод `ДД.ММ.ГГГГ ЧЧ:ММ` приводят к concrete timezone-aware slot из PostgreSQL schedule и отдельной стадии подтверждения времени. `None` допускается только при чтении legacy checkpoint/snapshot и не может перейти в новую summary без выбора concrete slot.
- При уходе в каталог/корзину/FAQ сохранить уже введенные поля и ожидаемый шаг. Возврат продолжает с первого недостающего поля, а не запускает checkout заново.
- Изменение одного поля не стирает другие. Изменение cart/contact/time инвалидирует quote и требует нового итога.
- Информационный вопрос сам по себе не меняет `order_stage` и `draft_revision`.
- Если пользователь просматривает каталог, `checkout_suspended`/аналог помогает отличить временный уход от отказа; это навигационная семантика, не новый заказ.
- После confirmation confirmed snapshot immutable. Добавление блюда из меню должно начинать новый draft с соблюдением существующего лимита confirmed snapshots и правил архива; не мутировать старый snapshot.

## 8. Итоговая сводка: выбран **вариант B**

**Твердое решение владельца:** *любой выход из итоговой сводки инвалидирует старые кнопки, при возврате формируем новую сводку.*

### 8.1 Правила

1. При входе в `summary` создать новый opaque `summary_session_id` (или монотонный `summary_view_revision` при корректной атомарной реализации). Он независим от `draft_revision` и A1 `confirmation_id`.
2. Кнопки `confirm/edit/cancel` данной сводки привязаны к конкретной summary session и текущему draft revision. Размер callback ≤64 bytes; никакого PII.
3. **Любой фактический выход из summary** (каталог, корзина, карточка, FAQ, edit, back и т.п.) закрывает ее session, даже если корзина, contacts, время и цены не изменились. Старые кнопки возвращают `stale_callback` и не меняют state.
4. Возврат на итог всегда строит **новую** summary и **новую** session. Это не требует искусственно повышать `draft_revision`.
5. Даже для текущей session `confirm` повторно проверяет актуальность меню, availability, delivery fee и quote. Если изменились цена/доступность/итог, подтверждение блокируется, пользователь получает актуальный итог и должен подтвердить его заново.
6. Если пользователь нажал старую кнопку `confirm` после ухода из summary, **никакого подтверждения**. Аналогично устаревшие `edit/cancel` не должны применяться как действия старой summary.
7. При повторном Telegram update действует существующий replay guard; при новых updates с тем же старым callback — server-side session validation. Нельзя опираться только на удаление inline keyboard из Telegram сообщения.
8. Переход из summary в A1 destructive confirmation должен инвалидировать summary session; возвращение после отказа создает новую summary, не оживляет прежнюю.

**Критически важно:** `draft_revision` отражает бизнес-данные, `summary_session_id` — актуальность конкретного экрана. Не смешивать их и не менять draft revision ради навигации.

### 8.2 Пограничные сценарии

- Summary → меню → назад без изменения cart: новая summary, старый `confirm` stale.
- Summary → FAQ → возврат: новая summary, даже если ответ FAQ ничего не изменил.
- Summary → edit → отказ от изменения → возврат: новая summary.
- Summary → cart quantity change → возврат: новая summary и повышенная `draft_revision`.
- Два последовательных summary с одинаковой `draft_revision`: только кнопки **последней** session действительны.
- После restart backend текущая session восстанавливается из official checkpoint; старые session IDs не становятся актуальными.

## 9. Telegram callbacks и консистентность UI

- Все callbacks проходят `AgentService`, тот же per-thread lock, checkpoint/replay и domain validation. Никаких прямых mutations в Telegram handler.
- Для UI предложить компактный allowlisted callback protocol с `view/session revision` и `draft_revision` там, где действие меняет корзину. Для summary использовать отдельный session token. Сохранить совместимость/безопасное отклонение legacy callbacks.
- `+`/`−` доступны в списке и карточке; количество на кнопках и отображении берется из server-side cart. При повторном/устаревшем callback нельзя выполнить двойное изменение.
- Разделить `draft_revision` (изменения заказа) и `view_revision`/session (актуальность отображения). Переходы по каталогу не инвалидируют quote сами по себе, но могут инвалидировать старую markup-сессию.
- При быстрых последовательных нажатиях предпочесть безопасное stale/refresh вместо двойного применения; UI должен ясно предложить обновленное состояние.
- По возможности редактировать одно активное сообщение каталога; переход текст ↔ фото может потребовать новое сообщение. Старые кнопки должны стать логически неактуальными даже если Telegram edit/delete не удался.
- Telegram API send/edit failure **не откатывает** уже persisted checkpoint mutation. Сохранять safe sender policy: retry только для однозначного pre-delivery connect error, не повторять ambiguous timeout.

## 10. Фотографии блюд

**Реализация A5.1/A5.2, 2026-11-24:** D01–D14 реализованы в application code; migration `0003`, secure local resolver, actual-result checkpoint ack и Telegram photo transitions добавлены. Automated unit suite PASS, но PostgreSQL verification без isolated URLs и Owner LIVE A5.3 ещё NOT RUN. Поэтому A5 — IMPLEMENTED / VERIFICATION INCOMPLETE / OWNER REVIEW REQUIRED, не ACCEPTED. D12 сохраняет existing 4096 text policy; D13 заменяет прежнюю многоуровневую seed proposal exact `APP_ENV=development` guard без дополнительных flags/lock; D14 — 13 JPEG и 2 PNG.

**Superseded for A5 by owner D01–D11 / ADR-034 (2026-11-24):** только JPEG/PNG; WebP не входит в scope. A5.0 review completed, implementation/acceptance not started. See `history/073_M5_2_A5_0_technical_design_review_report.md`.

**Согласованный минимальный дизайн (historical draft):** optional `menu_items.image_path`, относительный путь вроде `dishes/bruschetta.webp`, локальная директория `static/dishes/` (путь/volume проверить с реальным Docker setup). Фотографии могут отсутствовать; карточка тогда текстовая.

- Путь должен быть относительным, без `..`, absolute paths, traversal и выхода за разрешенный media root; разрешенные расширения/типы валидировать.
- Изображения хранятся вне Git; Docker volume/read-only mount и наличие файлов требуют отдельной проверки. Не переносить binary image в checkpoint или LLM prompt.
- MCP `get_dish` должен отдавать только безопасную ссылку/relative path, а Telegram adapter отправлять фото и caption/keyboard, fallback на текст при отсутствии/ошибке.
- **Не считать поддержку WebP как Telegram `send_photo` доказанной** до маленького live integration test; при несовместимости выбрать JPEG/PNG или конверсию. Не вводить отдельную таблицу изображений для MVP.
- Изменение DB schema — отдельная Alembic migration; будущий M7 Sheets Menu sync должен явно согласовать `image_path` как источник/правило обработки, не менять его молча.

## 11. Рекомендуемая декомпозиция (не автоматическое разрешение реализации)

| Инкремент | Scope | Что должно быть доказано |
|---|---|---|
| **A2** | ContextBuilder, bounded sanitized history, expected_input, structured outcome, semantic clarification, retrospective/previous-order handling | Контакты не попадают в LLM; no unintended mutation; regression M5/A1 |
| **A3** | `ui_view`/navigation context, unified catalog, categories/list/detail, cart `+`/`−`, back/return | Callback-only navigation без LLM; state/cart сохранены; stale/replay guarded |
| **A4** | Checkout suspension, FAQ interleaving, независимый summary session по варианту B | Возврат без потери полей; старые summary buttons stale даже при неизменном draft |
| **A5** | Optional images, Alembic `image_path`, media adapter/volume, fallback | Safe path; фото/текст fallback; isolated tests; live media format probe |
| **Acceptance** | End-to-end Telegram, restart, MCP/PostgreSQL integration, regression, документация | Владелец подтверждает UX; только после этого обсуждать M5 READY и M6 |

Порядок A3/A4 можно скорректировать после dependency analysis, но вариант B и безопасность старых callback обязательны. Не объединять все инкременты в один огромный Codex prompt.

## 12. Acceptance matrix — обязательные сценарии

1. `/start` с непустым draft → корзина сохранена.
2. Открыть меню → категории → список → карточка → назад; order state не меняется.
3. Добавить через `+` в списке и карточке; количество и стоимость совпадают с MCP/cart.
4. Уменьшить `−`, включая переход 1→0; повтор старой кнопки не уменьшает повторно.
5. Cart → продолжить выбор → та же категория/page/dish.
6. FAQ из каталога → ответ и возврат в каталог.
7. FAQ-подобный текст во время сбора телефона → **ADR-024:** FAQ не вызывается; выполняется phone validation, поле остается ожидаемым.
8. Введены имя/телефон → уход в меню → возврат → поля сохранены, продолжение с адреса.
9. «Заказ», «Хочу оформить заказ», «Покажи мой заказ» дают разные корректные результаты без очистки.
10. «Я добавлял…» не выполняет повторный add.
11. «Что с предыдущим заказом?» не создает новый order и не выдумывает статус.
12. «Какие аллергены у этого блюда?» после карточки — MCP details; без referent — clarification.
13. Новый заказ/очистка/отмена с active draft → только A1 session-bound confirmation; старый prompt не действует.
14. Summary → меню → назад без mutation → **новая** summary; старая кнопка confirm stale.
15. Summary → FAQ → возврат → **новая** summary; старая кнопка edit/cancel stale.
16. Summary → изменить quantity/contact/time → fresh quote и новая summary.
17. Price/availability/delivery fee изменены между summary и confirm → old quote не подтверждается; безопасный пересчет и reconfirm.
18. Два summary с одинаковым draft revision → действует только последняя session.
19. Restart между summary и callback → актуальная session восстанавливается, старые остаются stale.
20. Duplicate/out-of-order Telegram updates → cart/confirm mutation не повторяются.
21. Confirmed snapshot immutable; новое добавление начинает отдельный draft, лимит archive соблюдается.
22. Изображение отсутствует/повреждено/путь невалиден → текстовая карточка без утечки filesystem paths.
23. `orders`, `order_items`, `calendar_jobs` до M6 не изменяются.
24. В logs, LLM prompt и callback data нет имени/телефона/адреса/секретов; checkpoint PII policy соблюдена.

Тесты: unit + fake adapters, official saver/restart и PostgreSQL/MCP **только на isolated test DB**, Telegram manual owner E2E; фиксировать PASS/FAIL/SKIP/NOT RUN честно. Рабочую БД не использовать для destructive test.

## 13. Открытые вопросы, которые нельзя решать молча

1. Точный typed schema/длина `recent_interactions`, правила PII-redaction и источник last-action metadata.
2. `ui_view` enum, Telegram callback encoding и политика инвалидирования old catalog keyboards, в особенности быстрых повторных `+`.
3. Переход к следующему draft сразу после confirmed: как совместить автостарт при первом `+` с лимитом 5 snapshots и существующим `new_order` transition; требуется deterministic, не дублирующее архивирование решение.
4. Отображать ли unavailable dishes в каталоге как информационные карточки: текущий `search_menu` возвращает только available; возможно потребуется отдельный read-only контракт. Не расширять MCP без решения.
5. Фото: формат, volume, image_path schema, источник media в будущем M7.
6. Формальная фиксация ручной приемки A1 и M5.2; A3.4 зафиксирован как ACCEPTED 2026-11-23, дальнейшие статусы менять только по явному решению владельца.
7. `order_status` для предыдущих заказов: M5 может описать только наличие confirmed checkpoint snapshot, не business/Calendar/delivery status.
8. Retention/pruning checkpoint PII, multi-instance locking и durable outbox — отдельно, вне M5.2.

## 14. Инструкция новому Codex

Перед первым заданием:

1. Прочитать `docs/CODEX_RULES.md`, `docs/DEVELOPMENT_STATUS.md`, `docs/ORIGINAL_REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE_ARCHITECTURE.md`, `docs/DECISIONS.md`, `docs/PROJECT_HANDOFF.md` и **этот файл**.
2. Проверить `git status` и HEAD. Владелец сообщил, что Git commit уже выполнен; не полагаться на устаревшие строки handoff про незакоммиченные M4/M5 changes.
3. Сверить действующие state/intent/callback contracts с кодом и зафиксировать найденные расхождения. Не считать design-допущения реализованными.
4. Выполнять только отдельно порученный инкремент; не начинать M6/M7, не менять production/dev data без разрешения.
5. После задания обновить документацию и отчет по `CODEX_RULES.md`, безопасный snapshot при изменении проекта; commit/push только с явным разрешением.

## M5.2-A5.2-R1 фактический handoff

A5 media corrections и automated verification завершены, но A5 не ACCEPTED. Same-photo caption edit использует existing authoritative `active_message_kind`, `active_media_path` и message ID без resolver/file/Pillow/upload. При missing message выполняется fresh validation перед recovery upload; изменённый локальный файл не влияет на уже доставленное Telegram photo. PostgreSQL/migration/seed/checkpoint suites, cleanup fault injection и настоящий async worker path прошли. Owner LIVE A5-L01–A5-L12 не запускался.

**Следующий planned increment:** только A5.3 после подготовки и проверки 15 реальных фото, отдельным owner task. Этот handoff сам по себе не является implementation prompt; M6/M7 не начинать.

## M5.2-A5.3-R1 corrections handoff

Owner LIVE дал 9 PASS, 2 PARTIAL PASS, 1 FAIL. R1 реализует D19 без нового callback/MCP contract: после authoritative `dish_info` explicit «покажи/открой» создаёт existing catalog recovery `DISH_DETAIL`; informational question сохраняет text и добавляет existing HOME card. Pending/ack/media/stale/replay/lock семантика переиспользуется. DEV seed теперь ожидает все 15 dishes available; working DB не изменялась. Page size: categories 10, dishes 5; isolated coverage доказывает less/equal/more, partial last page, forward/back, no duplicates, unavailable exclusion, detail/back, cart/suspended context и stale authority; defect не подтверждён. D17/D18/D19 — ADR-037. Только owner repeat LIVE может закрыть A5.

## M5.2-A5.3-R2 pre-LIVE handoff

D20 supersedes the R1 seed sentence: only `dev-menu-011` is unavailable in the 15-item permanent DEV seed, while its image mapping remains. D21 fixes the test-only random marker; privacy gate, schema, contracts and production behavior are unchanged. D22 requires owner LIVE pagination using owner-approved temporary fixtures; page sizes remain categories 10/dishes 5. D29 keeps advanced availability outside initial MVP. FEATURE-02 records approved future product requirements (visible marked temporary-unavailable info cards, ordering/pagination, cart warning/checkout block and backend revalidation), but its `is_active + available` versus status design is deferred. See report 078 for exact one-line owner SQL and fixture/live plans.

## M5.2-A5.3-R4.1 DEV reset handoff

D32 сохраняет limit 5. D33 реализует только manual DEV exact-thread full checkpoint reset official saver API; selective payload editing, production retention и Telegram handler запрещены. D34 переносит lifecycle confirmed snapshots после successful placement в M6. Automated verification прошла на отдельном PostgreSQL cluster, но QA-18 остаётся owner blocker: реальный reset и LIVE checkout не выполнялись. Следовать owner runbook в README/report 081; при `RESET_OUTCOME_UNKNOWN`/`VERIFICATION_FAILED` не retry, только status. Existing UX defects и acceptance остаток не входят в R4.1.

## M5.2-A5-R4.2 fresh mutation handoff

Owner успешно выполнил R4.1 reset, но UX-A5-13 LIVE FAIL заблокировал QA-18: первая catalog mutation stale до text add. Причина общая для reset/pristine thread — missing `draft_revision`, не `conversation_state`. R4.2 сохраняет 0 в первом catalog checkpoint, не increment-ит navigation и не ослабляет callback guards; explicit invalid revision fail closed. Structured stale reason не содержит token/thread/chat/cart/message. Automated reset/fresh/restart/media/replay/checkout coverage PASS. Следующий шаг — owner rebuild/recreate и ограниченный LIVE `menu → dish → +,+,− → cart → checkout`; UX-A5-13/QA-18 не закрывать автоматически, R-LIVE-11–13 пока blocked.
