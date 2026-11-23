import asyncio
import logging

import pytest

from app.mcp.client import MenuMcpProtocolError, MenuMcpTimeoutError
from app.mcp.manager import MenuMcpManagerClosedError, PersistentMenuMcpManager


class FakeManagedClient:
    instances: list["FakeManagedClient"] = []
    enter_delay = 0.0
    exit_delay = 0.0
    fail_enters = 0

    def __init__(self) -> None:
        self.entered = False
        self.closed = False
        type(self).instances.append(self)

    async def __aenter__(self):
        await asyncio.sleep(type(self).enter_delay)
        if type(self).fail_enters:
            type(self).fail_enters -= 1
            raise RuntimeError("synthetic startup failure")
        self.entered = True
        return self

    async def __aexit__(self, *_args):
        await asyncio.sleep(type(self).exit_delay)
        self.closed = True


@pytest.fixture(autouse=True)
def reset_fake() -> None:
    FakeManagedClient.instances = []
    FakeManagedClient.enter_delay = 0.0
    FakeManagedClient.exit_delay = 0.0
    FakeManagedClient.fail_enters = 0


async def test_sequential_leases_reuse_one_session_until_graceful_close() -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()

    async with manager() as first:
        assert first.entered is True
    async with manager() as second:
        assert second is first

    assert len(FakeManagedClient.instances) == 1
    assert first.closed is False
    await manager.close()
    assert first.closed is True
    with pytest.raises(MenuMcpManagerClosedError):
        async with manager():
            pass


async def test_concurrent_leases_are_serialized_without_deadlock() -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()
    active = 0
    maximum_active = 0

    async def use_session() -> None:
        nonlocal active, maximum_active
        async with manager():
            active += 1
            maximum_active = max(maximum_active, active)
            await asyncio.sleep(0.01)
            active -= 1

    await asyncio.wait_for(
        asyncio.gather(*(use_session() for _ in range(5))), timeout=1
    )
    assert maximum_active == 1
    assert len(FakeManagedClient.instances) == 1
    await manager.close()


@pytest.mark.parametrize(
    "failure",
    [MenuMcpProtocolError("broken pipe"), MenuMcpTimeoutError("unknown outcome")],
)
async def test_failure_invalidates_without_retry_and_next_lease_recovers(
    failure: Exception,
) -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()
    first = FakeManagedClient.instances[0]
    executions = 0

    with pytest.raises(type(failure)):
        async with manager():
            executions += 1
            raise failure

    assert executions == 1
    assert first.closed is True
    async with manager() as recovered:
        assert recovered is not first
    assert len(FakeManagedClient.instances) == 2
    await manager.close()


async def test_concurrent_recovery_starts_only_one_replacement() -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()
    with pytest.raises(MenuMcpProtocolError):
        async with manager():
            raise MenuMcpProtocolError("crashed")

    FakeManagedClient.enter_delay = 0.02

    async def acquire() -> FakeManagedClient:
        async with manager() as client:
            return client

    clients = await asyncio.wait_for(
        asyncio.gather(*(acquire() for _ in range(4))), timeout=1
    )
    assert len(FakeManagedClient.instances) == 2
    assert len({id(client) for client in clients}) == 1
    await manager.close()


async def test_failed_recovery_remains_fail_closed_until_a_future_lease() -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()
    with pytest.raises(MenuMcpProtocolError):
        async with manager():
            raise MenuMcpProtocolError("crashed")

    FakeManagedClient.fail_enters = 1
    with pytest.raises(RuntimeError, match="startup failure"):
        async with manager():
            pass
    assert len(FakeManagedClient.instances) == 2

    async with manager() as recovered:
        assert recovered.entered is True
    assert len(FakeManagedClient.instances) == 3
    await manager.close()


async def test_cancellation_invalidates_session_for_future_requests() -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()
    entered = asyncio.Event()

    async def operation() -> None:
        async with manager():
            entered.set()
            await asyncio.Event().wait()

    task = asyncio.create_task(operation())
    await entered.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert FakeManagedClient.instances[0].closed is True
    async with manager():
        pass
    assert len(FakeManagedClient.instances) == 2
    await manager.close()


async def test_shutdown_waits_for_active_lease_and_closes_once() -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    await manager.start()
    entered = asyncio.Event()
    release = asyncio.Event()

    async def operation() -> None:
        async with manager():
            entered.set()
            await release.wait()

    task = asyncio.create_task(operation())
    await entered.wait()
    closing = asyncio.create_task(manager.close())
    await asyncio.sleep(0)
    assert closing.done() is False
    release.set()
    await asyncio.gather(task, closing)
    assert FakeManagedClient.instances[0].closed is True


async def test_startup_failure_is_fail_closed_and_does_not_leak_session() -> None:
    FakeManagedClient.fail_enters = 1
    manager = PersistentMenuMcpManager(FakeManagedClient)
    with pytest.raises(RuntimeError, match="startup failure"):
        await manager.start()
    assert len(FakeManagedClient.instances) == 1
    assert FakeManagedClient.instances[0].entered is False


async def test_manager_logs_only_bounded_diagnostics(caplog) -> None:
    manager = PersistentMenuMcpManager(FakeManagedClient)
    sentinel = "synthetic-private-value"
    with caplog.at_level(logging.INFO, logger="app.mcp.manager"):
        await manager.start()
        async with manager():
            pass
        await manager.close()
    assert sentinel not in caplog.text
    assert all(
        not hasattr(record, field)
        for record in caplog.records
        for field in ("database_url", "payload", "callback_data", "cart")
    )
