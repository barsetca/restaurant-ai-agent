# M7.3-A1 — Owner LIVE Retest

Статус: **OWNER EXECUTION REQUIRED / NOT RUN**. Этот документ повторяет только затронутые сценарии; LIVE-A–D целиком не повторять. Все действия выполняет владелец после Code Review snapshot. Не выполнять LIVE-E в рамках этого документа.

Общие правила для каждого блока: использовать существующий DEV target; не менять `.env`, не выполнять migration/seed, не перезапускать PostgreSQL/Qdrant, не удалять historical/synthetic D05 order и не выполнять `DELETE`, `TRUNCATE`, `docker compose down` или очистку volumes. Перед каждым Admin sync заново открыть `http://127.0.0.1:8000/admin`, чтобы получить актуальный CSRF token. Если baseline отличается от `orders=7`, `order_items=10`, `calendar_jobs=7`, остановить блок, ничего не удалять и запросить уточнение. Сохранять screenshots Telegram/Admin, UTC/Madrid timestamp и только metadata-only log excerpts без контактов.

## RETEST-A — FAQ routing и unanswered questions

**Цель.** Подтвердить F01/F02: естественные ресторанные вопросы идут в FAQ, safe fallback регистрируется ровно один раз, посторонние и privacy-blocked запросы не регистрируются.

**Исходное состояние и fixture.** В worksheet `FAQ` временно добавить строку `m7-live-faq-aurora | test | Какой код тестовой акции? | Код тестовой акции — AURORA-73. | 2026-11-30 | true`. Рабочие FAQ не удалять и не заменять. До изменения сохранить CSV export worksheet.

**Проверки до действий.** Выполнить полностью:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS orders FROM orders; SELECT COUNT(*) AS order_items FROM order_items; SELECT COUNT(*) AS calendar_jobs FROM calendar_jobs;"`

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS prior_neptune FROM unanswered_questions WHERE sanitized_question LIKE '%M7A1-NEPTUNE-73%';"`

Ожидается `7 / 10 / 7` и `prior_neptune=0`. При ином результате остановиться. Затем открыть `/admin` заново и нажать только `Synchronize FAQ`; ожидается success.

**Действия в Telegram.** Отправить по одному сообщению и сохранить каждый ответ: `Какой код тестовой акции?`; `Расскажите о тестовой акции ресторана.`; `Подскажите, пожалуйста, какой код тестовой акции действует в вашем ресторане?`; `Есть ли в вашем ресторане тестовая акция и какой у неё промокод?`; `Есть ли программа лояльности?`. Первые четыре должны дать grounded AURORA-73; вопрос о лояльности должен получить grounded answer либо safe FAQ fallback, но не generic unsupported fallback.

Отправить один раз неизвестный ресторанный вопрос: `Есть ли у вас услуга M7A1-NEPTUNE-73?`. Ожидается safe FAQ fallback. Затем выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT sanitized_question,escalation_status FROM unanswered_questions WHERE sanitized_question LIKE '%M7A1-NEPTUNE-73%' ORDER BY created_at DESC;"`

Ожидается ровно одна строка и `escalation_status=pending`. Затем отправить `Какая столица Австралии?` и `Напиши программу на Python`, после чего повторить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS neptune_count FROM unanswered_questions WHERE sanitized_question LIKE '%M7A1-NEPTUNE-73%';"`

Ожидается `1`. Затем отправить свободный запрос `M7A1-PII-73 nobody@example.invalid +34600000000`; ожидается privacy warning до FAQ. Проверить отсутствие raw PII:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS raw_pii_rows FROM unanswered_questions WHERE sanitized_question LIKE '%nobody@example.invalid%' OR sanitized_question LIKE '%+34600000000%';"`

Ожидается `0`. Контактные stages отдельно не переигрывать: их regression покрыт automated; при желании использовать контакты только внутри RETEST-C/D.

**PASS/FAIL.** PASS только если все пять ресторанных формулировок маршрутизируются в FAQ, неизвестный ресторанный вопрос создаёт ровно одну pending запись, посторонние/PII запросы не создают записи и raw PII отсутствует. Любой generic fallback для первых четырёх — FAIL.

**Восстановление.** Удалить только строку `m7-live-faq-aurora` из worksheet, заново открыть `/admin`, нажать `Synchronize FAQ`, затем проверить отсутствие active sync row:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS aurora_sync_rows FROM faq_sync WHERE source_row_id='m7-live-faq-aurora';"`

Ожидается `0`. Временную unanswered запись не удалять в этом retest; включить её в контролируемую финальную cleanup после LIVE-E. Evidence: пять Telegram answers, fallback, три SQL outputs, Admin sync results.

## RETEST-B — Operational data authority

**Цель.** Подтвердить F03: текущие fee/schedule/lead/horizon/slots читаются из PostgreSQL после Settings sync и stale FAQ не переопределяет ответ.

**Исходное состояние.** Полные исходные значения: `restaurant_timezone=Europe/Madrid`, `delivery_fee_minor=350`, `delivery_slot_step_minutes=30`, `delivery_min_lead_minutes=60`, `delivery_booking_horizon_days=7`, `delivery_schedule={"monday":[["12:00","16:00"],["18:00","22:00"]],"tuesday":[["12:00","16:00"],["18:00","22:00"]],"wednesday":[["12:00","16:00"],["18:00","22:00"]],"thursday":[["12:00","16:00"],["18:00","22:00"]],"friday":[["12:00","16:00"],["18:00","23:00"]],"saturday":[["13:00","23:00"]],"sunday":[]}`. До изменения сохранить полный Settings CSV export.

**Проверка baseline.** Выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT key,value FROM restaurant_settings WHERE key IN ('restaurant_timezone','delivery_schedule','delivery_slot_step_minutes','delivery_min_lead_minutes','delivery_booking_horizon_days','delivery_fee_minor') ORDER BY key;"`

Остановиться при расхождении. В Telegram спросить: `Сколько сейчас стоит доставка?`; `Какое актуальное расписание доставки?`; `Когда доставка в понедельник?`; `Доставляете ли вы в воскресенье?`; `Какое минимальное время до доставки?`; `На сколько дней вперёд можно заказать доставку?`; `Какие интервалы доставки сейчас доступны?`; `До скольких работает зал ресторана?`. Ожидаются соответственно 3,50 EUR; два Monday интервала с перерывом; Sunday closed; 60 минут; 7 дней; calculator-derived future slots; вопрос о зале не должен подменяться delivery schedule.

**Временное изменение.** В worksheet `Settings` установить `delivery_fee_minor=375` и полный временный schedule `{"monday":[["12:00","16:00"],["19:00","22:00"]],"tuesday":[["12:00","16:00"],["18:00","22:00"]],"wednesday":[["12:00","16:00"],["18:00","22:00"]],"thursday":[["12:00","16:00"],["18:00","22:00"]],"friday":[["12:00","16:00"],["18:00","23:00"]],"saturday":[["13:00","23:00"]],"sunday":[]}`; остальные четыре keys оставить исходными. Заново открыть `/admin`, нажать `Synchronize Settings`, ожидать success. Без restart снова спросить fee и Monday schedule; ожидать 3,75 EUR и `12:00–16:00, 19:00–22:00`, даже если FAQ содержит старые 3,50 EUR/старое расписание.

Проверить PostgreSQL:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT key,value FROM restaurant_settings WHERE key IN ('delivery_fee_minor','delivery_schedule') ORDER BY key;"`

**PASS/FAIL.** PASS только если каждый следующий ответ отражает PostgreSQL, Sunday не обещает доставку, Monday сохраняет оба интервала/перерыв, slots соответствуют lead/step/horizon, hall hours не подменены и backend не перезапускался. FAQ operational answer после sync — FAIL.

**Восстановление.** В worksheet вернуть fee `350` и полный исходный schedule из начала этого блока; остальные четыре исходных значения также сверить. Заново открыть `/admin`, выполнить `Synchronize Settings`, затем выполнить полностью:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT key,value FROM restaurant_settings WHERE key IN ('restaurant_timezone','delivery_schedule','delivery_slot_step_minutes','delivery_min_lead_minutes','delivery_booking_horizon_days','delivery_fee_minor') ORDER BY key;"`

Evidence: initial/final SQL, two Admin results, before/after Telegram answers, отсутствие restart.

## RETEST-C — Unavailable item checkout recovery

**Цель.** Подтвердить F04: unavailable item между summary и confirm объясняется, cart/contacts сохраняются, старое подтверждение становится stale и order/job не создаются.

**Исходное состояние и fixture.** `dev-menu-014 | Домашний лимонад | 450 | true | dishes/homemade_lemonade.jpg`; второй доступный item `dev-menu-015 | Эспрессо | 300 | true`. Контакты: `Иван Тестов`, `+34600000000`, `Calle Sintética 73`. Сохранить полный Menu CSV export.

**Проверка baseline.** Выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs; SELECT source_row_id,name,price_minor,available,image_path FROM menu_items WHERE source_row_id IN ('dev-menu-014','dev-menu-015') ORDER BY source_row_id;"`

Ожидается `7 / 10 / 7`, lemonade `450/true` и espresso `300/true`; иначе остановиться.

В Telegram создать cart из лимонада и эспрессо, начать checkout, ввести точные контакты, выбрать валидный future slot и получить summary. Не подтверждать. В worksheet Menu изменить только `dev-menu-014.available` на `false`, сохранив строку и остальные значения. Заново открыть `/admin`, выполнить `Synchronize Menu`, ожидать success. Нажать старую кнопку `Подтвердить`.

Ожидается сообщение о недоступности с названием `Домашний лимонад`, режим исправления cart, сохранённые два cart items и contacts, отсутствие order. Повторно нажать ту же старую кнопку: ожидается stale rejection, не placement. Удалить лимонад штатной кнопкой/командой, оставить эспрессо, выбрать `Вернуться к итогу`; ожидается новый summary с эспрессо и теми же контактами, требующий нового подтверждения. Новый summary не подтверждать.

Проверить отсутствие записей:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs;"`

Ожидается `7 / 10 / 7`.

**PASS/FAIL.** PASS только если нет generic `Не удалось обработать заказ`, item назван, cart редактируется без auto-delete, contacts сохранены, новый summary формируется, старая кнопка rejected и counts неизменны.

**Восстановление.** Отменить только текущий незавершённый checkout через UI. В worksheet вернуть полную исходную строку `dev-menu-014` из export (`price_minor=450`, `available=true`, `image_path=dishes/homemade_lemonade.jpg` и исходные description/list fields), заново открыть `/admin`, выполнить `Synchronize Menu`. Затем выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT source_row_id,name,price_minor,available,image_path FROM menu_items WHERE source_row_id='dev-menu-014'; SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs;"`

Evidence: old/new summaries, recovery/stale messages, before/after SQL, Admin results.

## RETEST-D — Reconfirmation feedback

**Цель.** Подтвердить UX-06 для menu price и delivery fee: warning видим перед обновлённым summary, а old confirm не размещает order.

**Исходное состояние.** Menu и Settings уже восстановлены после RETEST-C/B. Использовать `Домашний лимонад`, контакты `Иван Тестов`, `+34600000000`, `Calle Sintética 73`; каждый под-сценарий начинать новым незавершённым checkout и завершать его отменой, не подтверждать обновлённый summary.

**Проверка baseline перед price.** Выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs; SELECT source_row_id,price_minor,available FROM menu_items WHERE source_row_id='dev-menu-014';"`

Ожидается `7 / 10 / 7` и `450/true`; иначе остановиться. Получить summary для одного лимонада. В worksheet изменить price `450→475`, заново открыть `/admin`, выполнить `Synchronize Menu`, затем нажать старую кнопку confirm. Ожидается текст, начинающийся явным предупреждением `Данные изменились` / `Стоимость заказа изменилась`, затем updated summary с 4,75 EUR и новой кнопкой confirm. Не нажимать новую кнопку. Проверить counts:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs;"`

Ожидается `7 / 10 / 7`. Отменить checkout, вернуть price `450`, заново открыть `/admin`, выполнить `Synchronize Menu`.

**Проверка baseline перед fee.** Выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs; SELECT key,value FROM restaurant_settings WHERE key='delivery_fee_minor';"`

Ожидается `7 / 10 / 7` и `350`. Получить новый summary. В worksheet Settings изменить только fee `350→375`, заново открыть `/admin`, выполнить `Synchronize Settings`, затем нажать старую кнопку confirm. Ожидается warning перед summary, delivery 3,75 EUR и новый total. Не подтверждать обновлённый summary; отменить checkout.

**PASS/FAIL.** PASS только если оба warnings видимы в фактически доставленном Telegram message до summary, оба updated totals верны и counts остаются `7 / 10 / 7`.

**Восстановление.** Вернуть Settings fee `350`, сверить остальные пять исходных keys и полный исходный schedule из RETEST-B, заново открыть `/admin`, выполнить `Synchronize Settings`. Выполнить:

`docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT source_row_id,price_minor,available FROM menu_items WHERE source_row_id='dev-menu-014'; SELECT key,value FROM restaurant_settings WHERE key='delivery_fee_minor'; SELECT (SELECT COUNT(*) FROM orders) AS orders,(SELECT COUNT(*) FROM order_items) AS order_items,(SELECT COUNT(*) FROM calendar_jobs) AS calendar_jobs;"`

Ожидается lemonade `450/true`, fee `350`, counts `7 / 10 / 7`. Evidence: оба old summaries, оба warning-first updated messages, sync results, SQL.

## RETEST-E — Google Sheets link

**Цель.** Подтвердить UX-02 без sync/data mutation.

**Исходное состояние.** Admin enabled и доступен только по approved local/HTTPS path. Открыть `/admin` заново и пройти Basic Auth.

**Действия.** В browser DevTools Inspect убедиться, что ссылка `Open configured Google Sheets document` содержит одновременно `target="_blank"` и `rel="noopener noreferrer"`. Нажать ссылку один раз; Google Sheets должен открыться в новой вкладке, исходная Admin вкладка должна остаться открытой. Не нажимать sync buttons.

**PASS/FAIL.** PASS только если новая вкладка создана, URL остаётся текущим escaped configured Sheets URL и атрибуты присутствуют. Evidence: screenshot DOM attributes и двух вкладок.

**Восстановление.** Закрыть новую вкладку; изменений данных нет.

## Итог retest

Зафиксировать отдельно `RETEST-A PASS/FAIL`, `RETEST-B PASS/FAIL`, `RETEST-C PASS/FAIL`, `RETEST-D PASS/FAIL`, `RETEST-E PASS/FAIL`. Даже при всех PASS итоговый статус остаётся **OWNER LIVE RETEST PASS / FINAL REGRESSION AND LIVE-E REQUIRED**; не устанавливать M7/MVP ACCEPTED до отдельной финальной последовательности.
