# M7.3-A4 — P10-B checkout resume retest

Prerequisite: use the existing DEV restaurant with `Домашний лимонад` and `Эспрессо`, delivery fee 3,50 EUR. Before testing record counts: `docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS orders FROM orders;"`.

1. In Telegram add one lemonade and one espresso, complete checkout and obtain the 11,00 EUR summary; do not confirm.
2. Navigate to Cart so checkout is suspended. Through the normal Menu Sync make only `Домашний лимонад` unavailable.
3. Press **Вернуться к оформлению**. Expected: named unavailable warning, no generic «Не удалось обработать заказ», cart/contacts retained, and no new order.
4. Press Cart, remove lemonade, then resume checkout. Expected: fresh 6,50 EUR summary and new confirmation controls; the old confirmation button is stale.
5. Restore lemonade availability through normal Menu Sync. Verify count with: `docker compose exec -T postgres psql -U restaurant -d restaurant -c "SELECT COUNT(*) AS orders FROM orders;"`.

PASS: no order is created before a new explicit confirmation; technical fallback appears only if inspection itself cannot confirm unavailability.
