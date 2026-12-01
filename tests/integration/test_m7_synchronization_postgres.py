import asyncio
from datetime import UTC, datetime, timedelta
import os
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.models import CalendarJob, MenuItem, Order, OrderItem, RestaurantSetting
from app.synchronization.menu import MenuSourceItem, MenuSyncService
from app.synchronization.settings import SettingsSyncService


def _database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL", "")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    name = urlparse(url.replace("postgresql+asyncpg", "postgresql")).path.lower()
    if "test" not in name:
        pytest.fail("TEST_DATABASE_URL must use a database containing 'test'")
    return url


class MemorySource:
    def __init__(self, rows):
        self.rows = rows

    async def load_rows(self):
        return self.rows


class FailingMenuSync(MenuSyncService):
    async def _after_mutations(self):
        raise RuntimeError("synthetic DB failure")


class FailingSettingsSync(SettingsSyncService):
    async def _after_mutations(self):
        raise RuntimeError("synthetic DB failure")


def _menu_row(item: MenuSourceItem) -> dict[str, str]:
    return {
        "id": item.source_row_id,
        "name": item.name,
        "description": item.description or "",
        "category": item.category,
        "ingredients": ";".join(item.ingredients),
        "allergens": ";".join(item.allergens),
        "dietary_tags": ";".join(item.dietary_tags),
        "price_minor": str(item.price_minor),
        "available": str(item.available).lower(),
        "image_path": item.image_path or "",
    }


def _setting_rows(values: dict[str, str]) -> list[dict[str, str]]:
    return [{"key": key, "value": value} for key, value in values.items()]


@pytest.mark.integration
async def test_m7_menu_and_settings_atomic_identity_lifecycle_and_preservation():
    engine = create_async_engine(_database_url())
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    marker = uuid4().hex
    source_id = f"m7-test-{marker}"
    unrelated_key = f"m7-unrelated-{marker}"
    item = MenuSourceItem(
        source_row_id=source_id,
        name="Synthetic M7 dish",
        description=None,
        category="Synthetic",
        ingredients=("one",),
        allergens=(),
        dietary_tags=("vegan",),
        price_minor=1000,
        available=True,
        image_path=None,
    )
    sentinel = MenuSourceItem(
        source_row_id=f"m7-sentinel-{marker}",
        name="Synthetic sentinel",
        description="Keeps the authoritative source nonempty",
        category="Synthetic",
        ingredients=("one",),
        allergens=(),
        dietary_tags=(),
        price_minor=500,
        available=True,
        image_path=None,
    )
    original_settings: dict[str, str | None] = {}
    order_id = uuid4()
    order_item_id = uuid4()
    calendar_job_id = uuid4()
    try:
        existing_items = await _all_menu_items(sessions)
        initial_rows = [_menu_row(value) for value in existing_items.values()] + [
            _menu_row(item),
            _menu_row(sentinel),
        ]
        first = await MenuSyncService(engine, MemorySource(initial_rows)).sync()
        assert first.created == 2
        item_id = await _item_id(sessions, source_id)
        async with sessions() as session, session.begin():
            session.add(
                Order(
                    id=order_id,
                    telegram_user_id=101,
                    customer_name="Synthetic",
                    phone="+34600000001",
                    address="Synthetic address",
                    requested_at=datetime.now(UTC),
                    subtotal_minor=1000,
                    delivery_fee_minor=350,
                    total_minor=1350,
                    currency="EUR",
                    status="calendar_pending",
                    confirmation_key=f"m7-confirmation-{marker}",
                )
            )
            await session.flush()
            session.add(
                OrderItem(
                    id=order_item_id,
                    order_id=order_id,
                    menu_item_id=item_id,
                    quantity=1,
                    unit_price_minor=1000,
                    line_total_minor=1000,
                    name_snapshot=item.name,
                )
            )
            session.add(
                CalendarJob(
                    id=calendar_job_id,
                    order_id=order_id,
                    attempt_count=0,
                    status="pending",
                )
            )

        changed_rows = [
            row
            if row["id"] != source_id
            else {**row, "price_minor": "1200", "available": "true"}
            for row in initial_rows
        ]
        changed = await MenuSyncService(engine, MemorySource(changed_rows)).sync()
        assert changed.updated == 1
        assert await _item_id(sessions, source_id) == item_id

        unavailable_rows = [
            row if row["id"] != source_id else {**row, "available": "false"}
            for row in changed_rows
        ]
        assert (
            await MenuSyncService(engine, MemorySource(unavailable_rows)).sync()
        ).updated == 1
        async with sessions() as session:
            assert await session.scalar(
                select(MenuItem.available).where(MenuItem.id == item_id)
            ) is False
        assert (
            await MenuSyncService(engine, MemorySource(changed_rows)).sync()
        ).updated == 1

        missing_rows = [row for row in changed_rows if row["id"] != source_id]
        missing = await MenuSyncService(engine, MemorySource(missing_rows)).sync()
        assert missing.deactivated == 1
        restored = await MenuSyncService(engine, MemorySource(initial_rows)).sync()
        assert restored.updated == 1
        assert await _item_id(sessions, source_id) == item_id
        repeated = await MenuSyncService(engine, MemorySource(initial_rows)).sync()
        assert repeated.unchanged == len(initial_rows)

        lock_rows = [
            row if row["id"] != source_id else {**row, "price_minor": "1100"}
            for row in initial_rows
        ]
        async with sessions() as placement_session, placement_session.begin():
            await placement_session.execute(
                select(MenuItem)
                .where(MenuItem.id == item_id)
                .with_for_update(read=True)
            )
            sync_task = asyncio.create_task(
                MenuSyncService(engine, MemorySource(lock_rows)).sync()
            )
            await asyncio.sleep(0.1)
            assert not sync_task.done()
        assert (await sync_task).updated == 1
        await MenuSyncService(engine, MemorySource(initial_rows)).sync()

        async with sessions() as session:
            historical = await session.get(OrderItem, order_item_id)
            pending_job = await session.get(CalendarJob, calendar_job_id)
            assert historical is not None
            assert historical.unit_price_minor == 1000
            assert historical.name_snapshot == item.name
            assert pending_job is not None and pending_job.status == "pending"

        failing_rows = [
            (
                {**row, "price_minor": "9999"}
                if row["id"] == source_id
                else {**row, "name": "Changed before rollback"}
                if row["id"] == sentinel.source_row_id
                else row
            )
            for row in initial_rows
        ]
        with pytest.raises(RuntimeError):
            await FailingMenuSync(engine, MemorySource(failing_rows)).sync()
        assert await _item_price(sessions, source_id) == 1000
        async with sessions() as session:
            assert await session.scalar(
                select(MenuItem.name).where(
                    MenuItem.source_row_id == sentinel.source_row_id
                )
            ) == sentinel.name

        fixture_values = {
            "restaurant_timezone": "Europe/Madrid",
            "delivery_schedule": (
                '{"monday":[],"tuesday":[],"wednesday":[],"thursday":[],'
                '"friday":[],"saturday":[],"sunday":[]}'
            ),
            "delivery_slot_step_minutes": "30",
            "delivery_min_lead_minutes": "60",
            "delivery_booking_horizon_days": "7",
            "delivery_fee_minor": "350",
        }
        async with sessions() as session, session.begin():
            session.add(RestaurantSetting(key=unrelated_key, value="preserve"))
            for key in fixture_values:
                original_settings[key] = await session.scalar(
                    select(RestaurantSetting.value).where(RestaurantSetting.key == key)
                )
        first_settings = await SettingsSyncService(
            engine, MemorySource(_setting_rows(fixture_values))
        ).sync()
        assert first_settings.read == 6
        async with sessions() as session, session.begin():
            fee_setting = await session.get(RestaurantSetting, "delivery_fee_minor")
            assert fee_setting is not None
            fee_setting.updated_at = datetime.now(UTC) - timedelta(days=1)
        updated_values = {**fixture_values, "delivery_fee_minor": "400"}
        changed_settings = await SettingsSyncService(
            engine, MemorySource(_setting_rows(updated_values))
        ).sync()
        assert changed_settings.updated == 1
        async with sessions() as session:
            fee_setting = await session.get(RestaurantSetting, "delivery_fee_minor")
            assert fee_setting is not None
            changed_at = fee_setting.updated_at
            assert changed_at > datetime.now(UTC) - timedelta(minutes=1)
        repeated_settings = await SettingsSyncService(
            engine, MemorySource(_setting_rows(updated_values))
        ).sync()
        assert repeated_settings.unchanged == 6
        async with sessions() as session:
            unchanged_fee = await session.get(RestaurantSetting, "delivery_fee_minor")
            assert unchanged_fee is not None
            assert unchanged_fee.updated_at == changed_at

        concurrent_values = {
            **updated_values,
            "delivery_fee_minor": "450",
            "delivery_min_lead_minutes": "90",
        }
        async with sessions() as placement_session, placement_session.begin():
            await placement_session.execute(
                select(RestaurantSetting)
                .where(RestaurantSetting.key.in_(fixture_values))
                .with_for_update(read=True)
            )
            settings_task = asyncio.create_task(
                SettingsSyncService(
                    engine, MemorySource(_setting_rows(concurrent_values))
                ).sync()
            )
            await asyncio.sleep(0.1)
            assert not settings_task.done()
        assert (await asyncio.wait_for(settings_task, timeout=2)).updated == 2
        async with sessions() as session:
            assert await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == "delivery_fee_minor"
                )
            ) == "450"
            assert await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == "delivery_min_lead_minutes"
                )
            ) == "90"
            assert await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == unrelated_key
                )
            ) == "preserve"

        with pytest.raises(RuntimeError):
            await FailingSettingsSync(
                engine,
                MemorySource(
                    _setting_rows(
                        {
                            **concurrent_values,
                            "delivery_fee_minor": "500",
                            "delivery_min_lead_minutes": "120",
                        }
                    )
                ),
            ).sync()
        async with sessions() as session:
            assert await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == "delivery_fee_minor"
                )
            ) == "450"
            assert await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == "delivery_min_lead_minutes"
                )
            ) == "90"
            assert await session.scalar(
                select(RestaurantSetting.value).where(
                    RestaurantSetting.key == unrelated_key
                )
            ) == "preserve"
    finally:
        async with sessions() as session, session.begin():
            await session.execute(
                delete(CalendarJob).where(CalendarJob.id == calendar_job_id)
            )
            await session.execute(
                delete(OrderItem).where(OrderItem.id == order_item_id)
            )
            await session.execute(delete(Order).where(Order.id == order_id))
            await session.execute(
                delete(MenuItem).where(
                    MenuItem.source_row_id.in_((source_id, sentinel.source_row_id))
                )
            )
            await session.execute(
                delete(RestaurantSetting).where(RestaurantSetting.key == unrelated_key)
            )
            for key, value in original_settings.items():
                if value is None:
                    await session.execute(
                        delete(RestaurantSetting).where(RestaurantSetting.key == key)
                    )
                else:
                    await session.merge(RestaurantSetting(key=key, value=value))
        await engine.dispose()


async def _all_menu_items(sessions) -> dict[str, MenuSourceItem]:
    async with sessions() as session:
        rows = (await session.scalars(select(MenuItem))).all()
    return {
        row.source_row_id: MenuSourceItem(
            source_row_id=row.source_row_id,
            name=row.name,
            description=row.description,
            category=row.category,
            ingredients=tuple(row.ingredients),
            allergens=tuple(row.allergens),
            dietary_tags=tuple(row.dietary_tags),
            price_minor=row.price_minor,
            available=row.available,
            image_path=row.image_path,
        )
        for row in rows
    }


async def _item_id(sessions, source_id):
    async with sessions() as session:
        return await session.scalar(
            select(MenuItem.id).where(MenuItem.source_row_id == source_id)
        )


async def _item_price(sessions, source_id):
    async with sessions() as session:
        return await session.scalar(
            select(MenuItem.price_minor).where(MenuItem.source_row_id == source_id)
        )
