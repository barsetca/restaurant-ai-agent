# M7.3-A2 — Owner LIVE Retest

Статус: **OWNER EXECUTION REQUIRED / NOT RUN**. Выполнять после review snapshot. Не менять `.env`, не делать migration/seed, не перезапускать PostgreSQL/Qdrant и не удалять historical data. Не выполнять full regression или LIVE-E в рамках этого документа. Сохранять screenshots Telegram и metadata-only log excerpts.

До каждого блока подтвердить неизменный baseline; при отличии остановиться:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs;"`

Ожидаются `7 / 10 / 7`.

## A2-A — FAQ domain routing

В существующем Telegram диалоге отправить: `Какие у вас правила программы лояльности?`, `Расскажите о тестовой акции ресторана.`, затем `Какая столица Австралии?` и `Напиши программу на Python`. Первые два сообщения должны войти в FAQ (grounded answer либо его safe FAQ fallback, но не checkout clarification); последние два не должны получать FAQ answer/fallback.

Для каждого неизвестного restaurant-information вопроса использовать уникальный marker и проверить ровно одну pending запись, а после двух внешних вопросов — отсутствие новых записей:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT sanitized_question,escalation_status FROM unanswered_questions WHERE sanitized_question LIKE '%A2-UNANSWERED-MARKER%' ORDER BY created_at DESC;"`

PASS: restaurant question не становится `Уточните...` для заказа; external text не routed to FAQ и не создаёт unanswered record. FAIL: любой external FAQ route либо restaurant order clarification.

## A2-B — delivery_info repair boundary

В Telegram по одному разу спросить: `Сколько сейчас стоит доставка?`, `Когда доставка в понедельник?`, `Какие интервалы доставки сейчас доступны?`. Каждый ответ должен быть current typed operational answer, без FAQ/stale value и без generic clarification. Это live proof schema-repair path only when provider emits the malformed variant; отсутствие retry в logs не является fail при корректном first response.

Если доступен metadata-only application log, проверить только отсутствие raw user text/contacts и наличие не более одного `payload_retry=true` для одного update. Не включать payload, token или PII в evidence.

PASS: current answer or safe non-FAQ failure; FAIL: FAQ route, cart mutation или два последовательных retries/technical details to user.

## A2-C — unavailable item via «Вернуться к итогу» and Menu/Cart UI

Создать незавершённый checkout с доступным `Домашний лимонад`, ввести test contacts, получить summary, выбрать `Изменить` → `Корзина`. Временно сделать только `dev-menu-014` unavailable через обычный Admin Menu sync, как в A1 RETEST-C. Не подтверждать заказ. Нажать **«Вернуться к итогу»**.

Ожидается named unavailable message and `editing_cart`, а не generic technical error. В том же message должны быть inline **«Меню»**, **«Корзина»**, **«Отменить оформление»**; отдельно должен появиться persistent reply keyboard `🍽 Меню` / `🛒 Корзина`. Нажать inline `Корзина`, затем открыть `Меню`; catalog должен открыться, а возврат к checkout должен оставаться именно к редактированию корзины. Удалить unavailable line штатно, вернуться к итогу и получить fresh summary. Старые summary/confirm callbacks должны быть stale/rejected. Новый summary не подтверждать.

Проверить counts той же командой baseline: ожидаются `7 / 10 / 7`. Затем отменить только текущий checkout и восстановить точную исходную строку `dev-menu-014` (`available=true`, price `450`, original fields) через Admin sync. Повторить baseline count.

PASS: cart/contacts сохранены, old authority invalidated, оба UI entry points work, no order/item/job write. FAIL: safe generic error, no Cart/Menu control, checkout reset, auto-delete или изменённые counts.

## Итог

Зафиксировать отдельно A2-A/B/C PASS или FAIL. Даже при PASS статус остаётся **OWNER LIVE RETEST PASS / FINAL REGRESSION AND LIVE-E REQUIRED**; M7.3/M7/MVP не принимать до отдельного final sequence.
