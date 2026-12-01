# M7.3-A3 — short Owner LIVE Retest

Статус: выполнять только после успешного `.venv/bin/python -m scripts.evaluate_m7_3_a3`. Команда read-only для PostgreSQL/Qdrant/Telegram: `.venv/bin/python -m scripts.evaluate_m7_3_a3`.

1. В Telegram спросить `Какой код тестовой акции?` и `Есть ли у вас программа лояльности?`. Ожидание: FAQ; второй неизвестный ресторанный вопрос создаёт ровно одну pending запись.
2. Спросить `Какая столица Австралии?` и `Как приготовить борщ дома?`. Ожидание: «Я виртуальный помощник ресторана…», без FAQ ответа и без новой записи `unanswered_questions`.
3. Спросить `Какое у вас расписание доставки на неделю?`. Ожидание: все дни недели из Settings.
4. Спросить `Можно ли заказать доставку в понедельник в 17:00?`. Ожидание: прямое «Нет» и интервалы понедельника, не список слотов.
5. Спросить `На какое ближайшее время можно заказать доставку?`. Ожидание: один ближайший слот с датой, не недельный список.

Перед/после блока 1–2 проверить persistence одной командой: `docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT escalation_status,COUNT(*) FROM unanswered_questions GROUP BY escalation_status ORDER BY escalation_status;"`.

PASS: off-domain requests не создают FAQ persistence; restaurant unknown создаёт одну pending запись; delivery responses соответствуют актуальным Settings. F04 checkout recovery в этот retest не входит.
