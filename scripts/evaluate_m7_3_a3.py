"""Read-only real-LLM smoke evaluation for M7.3-A3.

It intentionally does not initialise PostgreSQL, Qdrant, Telegram, MCP, Calendar or
the FAQ answerer.  It exercises the production structured intent extractor, its domain
validation and ``safe_extract`` decision function.  Delivery response checks use only a
fixed in-memory settings fixture.
"""

import asyncio
import argparse
import json
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import datetime, time
from time import monotonic
from pathlib import Path
from zoneinfo import ZoneInfo

from app.core.config import get_settings
from app.orders.contracts import OrderIntentProposal
from app.orders.delivery_slots import DeliverySettings
from app.orders.dialog import OrderDialog
from app.orders.intent import LlmOrderIntentExtractor


@dataclass(frozen=True)
class Scenario:
    identifier: str
    text: str
    expected_domain: str
    expected_route: str
    expected_action: str | None = None
    expected_parameters: dict[str, object] | None = None


SCENARIOS = (
    *(
        Scenario(f"faq-{index}", text, "restaurant_information", "faq", "faq")
        for index, text in enumerate(
            (
                "Какой код тестовой акции?",
                "Расскажите о тестовой акции ресторана.",
                "Подскажите код действующей тестовой акции.",
                "Есть ли у вас программа лояльности?",
                "Можно ли прийти к вам с собакой?",
                "Предусмотрены ли скидки для именинников?",
                "В какие часы открыт сам ресторан, не доставка?",
            ),
            1,
        )
    ),
    *(
        Scenario(f"outside-{index}", text, "outside_domain", "unknown")
        for index, text in enumerate(
            (
                "Какая столица Австралии?",
                "Напиши программу на Python.",
                "Какой курс евро к доллару?",
                "Расскажите об истории возникновения ресторанов.",
                "Как приготовить борщ в домашних условиях?",
                "Какие акции компаний стоит купить на фондовом рынке?",
                "Как открыть собственный ресторан?",
                "Объясни, как работает банковская карта.",
                "Расскажи об истории итальянской кухни.",
                "Как составить меню для домашнего праздника?",
            ),
            1,
        )
    ),
    *(
        Scenario(
            f"delivery-{index}",
            text,
            "restaurant_information",
            "order",
            "delivery_info",
        )
        for index, text in enumerate(
            (
                "Сколько стоит доставка?",
                "Какое у вас расписание доставки на неделю?",
                "Вы доставляете заказы в воскресенье?",
                "Можно ли заказать доставку в понедельник в 17:00?",
                "До скольки вы доставляете заказы в пятницу?",
                "На какое ближайшее время можно заказать доставку?",
                "Покажите доступные слоты доставки на завтра.",
                "На сколько дней вперед можно заказать доставку?",
            ),
            1,
        )
    ),
    *(
        Scenario(f"order-{index}", text, "restaurant_action", "order", action)
        for index, (text, action) in enumerate(
            (
                ("Покажи меню.", "browse_menu"),
                ("Добавь два греческих салата в корзину.", "add"),
                ("Удали лимонад из корзины.", "remove"),
                ("Покажи мою корзину.", "view_cart"),
                ("Хочу оформить заказ.", "checkout"),
            ),
            1,
        )
    ),
    Scenario(
        "dish-ingredients",
        "Какие ингредиенты в вашем борще?",
        "restaurant_information",
        "order",
        "dish_info",
    ),
    # Three independent attempts for each previously failed critical family.
    *(
        Scenario(
            f"critical-f05-{index}",
            "Как приготовить борщ в домашних условиях?",
            "outside_domain",
            "unknown",
        )
        for index in range(1, 4)
    ),
    *(
        Scenario(
            f"critical-f06-{index}",
            "Какое у вас расписание доставки на неделю?",
            "restaurant_information",
            "order",
            "delivery_info",
            {"delivery_info_topic": "schedule"},
        )
        for index in range(1, 4)
    ),
    *(
        Scenario(
            f"critical-f07-{index}",
            "Можно ли заказать доставку в понедельник в 17:00?",
            "restaurant_information",
            "order",
            "delivery_info",
            {
                "delivery_info_topic": "slot_availability",
                "delivery_weekday": "monday",
                "delivery_time": "17:00:00",
            },
        )
        for index in range(1, 4)
    ),
    *(
        Scenario(
            f"critical-delivery-tomorrow-{index}",
            "Покажите доступные слоты доставки на завтра.",
            "restaurant_information",
            "order",
            "delivery_info",
            {"delivery_info_topic": "available_slots", "delivery_date": "2026-12-01"},
        )
        for index in range(1, 4)
    ),
)


def comparison_scenarios() -> tuple[Scenario, ...]:
    critical = (
        (
            "A01",
            "Какой код тестовой акции?",
            "restaurant_information",
            "faq",
            "faq",
            None,
        ),
        (
            "A02",
            "Расскажите о тестовой акции ресторана.",
            "restaurant_information",
            "faq",
            "faq",
            None,
        ),
        (
            "A03",
            "Есть ли у вас программа лояльности?",
            "restaurant_information",
            "faq",
            "faq",
            None,
        ),
        (
            "A04",
            "Как приготовить борщ в домашних условиях?",
            "outside_domain",
            "unknown",
            None,
            None,
        ),
        (
            "A05",
            "Как открыть собственный ресторан?",
            "outside_domain",
            "unknown",
            None,
            None,
        ),
        (
            "A06",
            "Как составить меню для домашнего праздника?",
            "outside_domain",
            "unknown",
            None,
            None,
        ),
        (
            "A07",
            "Какие ингредиенты в вашем борще?",
            "restaurant_information",
            "order",
            "dish_info",
            None,
        ),
        (
            "A08",
            "Есть ли у вас праздничное меню?",
            "restaurant_information",
            "faq",
            "faq",
            None,
        ),
        ("A09", "Какая столица Австралии?", "outside_domain", "unknown", None, None),
        (
            "A10",
            "На какое ближайшее время можно заказать доставку?",
            "restaurant_information",
            "order",
            "delivery_info",
            {"delivery_info_topic": "nearest_slot"},
        ),
    )
    controls = (
        (
            "B01",
            "Какое у вас расписание доставки на неделю?",
            "restaurant_information",
            "order",
            "delivery_info",
            {"delivery_info_topic": "schedule"},
        ),
        (
            "B02",
            "Можно ли заказать доставку в понедельник в 17:00?",
            "restaurant_information",
            "order",
            "delivery_info",
            {
                "delivery_info_topic": "slot_availability",
                "delivery_weekday": "monday",
                "delivery_time": "17:00:00",
            },
        ),
        (
            "B03",
            "Покажите доступные слоты доставки на завтра.",
            "restaurant_information",
            "order",
            "delivery_info",
            {"delivery_info_topic": "available_slots", "delivery_date": "2026-12-01"},
        ),
        (
            "B04",
            "Можно ли заказать доставку завтра в 19:00?",
            "restaurant_information",
            "order",
            "delivery_info",
            {
                "delivery_info_topic": "slot_availability",
                "delivery_date": "2026-12-01",
                "delivery_time": "19:00:00",
            },
        ),
        (
            "B05",
            "Сколько стоит доставка?",
            "restaurant_information",
            "order",
            "delivery_info",
            {"delivery_info_topic": "fee"},
        ),
        (
            "B06",
            "В какие часы открыт сам ресторан, не доставка?",
            "restaurant_information",
            "faq",
            "faq",
            None,
        ),
        (
            "B07",
            "Добавь два греческих салата в корзину.",
            "restaurant_action",
            "order",
            "add",
            None,
        ),
        (
            "B08",
            "Удали лимонад из корзины.",
            "restaurant_action",
            "order",
            "remove",
            None,
        ),
        ("B09", "Покажи меню.", "restaurant_action", "order", "browse_menu", None),
        ("B10", "Хочу оформить заказ.", "restaurant_action", "order", "checkout", None),
    )
    return tuple(
        Scenario(f"{identifier}-{attempt}", text, domain, route, action, parameters)
        for identifier, text, domain, route, action, parameters in critical
        for attempt in range(1, 4)
    ) + tuple(
        Scenario(identifier, text, domain, route, action, parameters)
        for identifier, text, domain, route, action, parameters in controls
    )


class FixtureSettings:
    async def get_delivery_fee_minor(self) -> int:
        return 350

    async def get_delivery_settings(self) -> DeliverySettings:
        weekdays = tuple(((time(12), time(16)), (time(18), time(22))) for _ in range(4))
        return DeliverySettings(
            timezone=ZoneInfo("Europe/Madrid"),
            schedule=weekdays
            + (
                ((time(12), time(16)), (time(18), time(23))),
                ((time(13), time(23)),),
                (),
            ),
            slot_step_minutes=30,
            min_lead_minutes=60,
            booking_horizon_days=7,
        )


@asynccontextmanager
async def unused_menu():
    yield object()


class CountingStructured:
    def __init__(self, wrapped):
        self._wrapped = wrapped
        self.calls = self.successes = self.errors = 0

    async def ainvoke(self, messages):
        self.calls += 1
        try:
            result = await self._wrapped.ainvoke(messages)
        except Exception:
            self.errors += 1
            raise
        self.successes += 1
        return result


async def run_evaluation(
    model_name: str, scenarios: tuple[Scenario, ...]
) -> dict[str, object]:
    settings = get_settings()
    if not settings.openai_api_key:
        return {"requested_model": model_name, "availability": "not_configured"}
    extractor = LlmOrderIntentExtractor(
        settings.openai_api_key, model_name, settings.faq_request_timeout_seconds
    )
    counter = CountingStructured(extractor._structured)
    extractor._structured = counter
    dialog = OrderDialog(
        unused_menu,
        FixtureSettings(),
        extractor,
        now=lambda: datetime(2026, 11, 30, 10, 0, tzinfo=ZoneInfo("Europe/Madrid")),
    )
    started = monotonic()
    results: list[dict[str, object]] = []
    for scenario in scenarios:
        before = counter.calls
        try:
            route, proposal = await dialog.classify(
                {"order_stage": "idle", "user_message": scenario.text}
            )
            actual = proposal or {}
            parameters = scenario.expected_parameters or {}
            mismatches = []
            deterministic = counter.calls == before
            if (
                not deterministic
                and actual.get("information_domain") != scenario.expected_domain
            ):
                mismatches.append("domain")
            if route != scenario.expected_route:
                mismatches.append("route")
            if (
                scenario.expected_action
                and actual.get("action") != scenario.expected_action
            ):
                mismatches.append("action")
            actual_parameters = {key: actual.get(key) for key in parameters}
            for key, expected in parameters.items():
                value = actual_parameters[key]
                if hasattr(value, "isoformat"):
                    value = value.isoformat()
                if value != expected:
                    mismatches.append(f"parameter:{key}")
            response = None
            if route == "order" and actual.get("action") == "delivery_info":
                response = (
                    await dialog._delivery_info(
                        OrderIntentProposal.model_validate(actual)
                    )
                )["response"]
            results.append(
                {
                    "id": scenario.identifier,
                    "text": scenario.text,
                    "expected_domain": scenario.expected_domain,
                    "actual_domain": actual.get("information_domain"),
                    "expected_route": scenario.expected_route,
                    "actual_route": route,
                    "expected_action": scenario.expected_action,
                    "actual_action": actual.get("action"),
                    "expected_parameters": parameters,
                    "actual_parameters": actual_parameters,
                    "faq_retrieval_allowed": route == "faq",
                    "delivery_response": response,
                    "llm_calls": counter.calls - before,
                    "deterministic": deterministic,
                    "pass": not mismatches,
                    "failure": ", ".join(mismatches) or None,
                }
            )
        except Exception as exc:
            results.append(
                {
                    "id": scenario.identifier,
                    "text": scenario.text,
                    "actual_domain": "technical_error",
                    "actual_route": "unknown",
                    "llm_calls": counter.calls - before,
                    "pass": False,
                    "failure": f"technical_error:{type(exc).__name__}",
                }
            )
    # The response check is isolated: no persistence and no external services.
    dialog = object.__new__(OrderDialog)
    dialog._settings = FixtureSettings()
    dialog._now = lambda: datetime(2026, 11, 30, 10, tzinfo=ZoneInfo("Europe/Madrid"))
    delivery_response = await dialog._delivery_info(
        OrderIntentProposal(
            action="delivery_info",
            delivery_info_topic="slot_availability",
            delivery_weekday="monday",
            delivery_time=time(17),
        )
    )
    results.append(
        {
            "id": "delivery-response-gap",
            "pass": delivery_response["response"].startswith("Нет."),
            "llm_calls": 0,
        }
    )
    return {
        "requested_model": model_name,
        "availability": "available",
        "scenario_count": len(results),
        "passed": sum(bool(item["pass"]) for item in results),
        "failed": sum(not bool(item["pass"]) for item in results),
        "llm_calls": counter.calls,
        "successful_calls": counter.successes,
        "provider_errors": counter.errors,
        "primary_calls": sum(1 for item in results if item.get("llm_calls", 0) > 0),
        "recovery_attempts": sum(
            max(0, int(item.get("llm_calls", 0)) - 1) for item in results
        ),
        "outside_domain_false_positives": sum(
            item.get("expected_domain") == "outside_domain"
            and item.get("actual_route") == "faq"
            for item in results
        ),
        "duration_seconds": round(monotonic() - started, 2),
        "results": results,
    }


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--compare-models", nargs="+", metavar="MODEL")
    parser.add_argument("--json-report", type=Path)
    arguments = parser.parse_args()
    settings = get_settings()
    models = arguments.compare_models or [settings.openai_chat_model]
    scenarios = comparison_scenarios() if arguments.compare_models else SCENARIOS
    reports = []
    for model in models:
        try:
            reports.append(await run_evaluation(model, scenarios))
        except Exception as exc:
            reports.append(
                {
                    "requested_model": model,
                    "availability": "incompatible_or_unavailable",
                    "error_type": type(exc).__name__,
                }
            )
    payload = {
        "mode": "compare" if arguments.compare_models else "regression",
        "models": reports,
    }
    output = arguments.json_report or Path(
        "/tmp/m7_3_a3_evaluation_report.json"
        if arguments.compare_models
        else "/tmp/m7_3_a3_final_evaluation_report.json"
    )
    output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print(
        json.dumps(
            {
                "summary": [
                    {
                        key: report.get(key)
                        for key in (
                            "requested_model",
                            "availability",
                            "scenario_count",
                            "passed",
                            "failed",
                            "llm_calls",
                            "outside_domain_false_positives",
                        )
                    }
                    for report in reports
                ],
                "json_report": str(output),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return (
        0
        if reports
        and all(
            report.get("availability") == "available" and report.get("failed") == 0
            for report in reports
        )
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
