import argparse
import asyncio
from dataclasses import asdict
import json
import logging
from pathlib import Path

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import create_engine
from app.synchronization.settings import (
    SettingsSourceValidationError,
    SettingsSyncService,
)
from app.synchronization.sources import (
    CsvRowsSource,
    GoogleSheetsRowsSource,
    RowsSourceError,
)


def _error(message: str) -> str:
    return json.dumps(
        {
            "status": "error",
            "read": 0,
            "created": 0,
            "updated": 0,
            "unchanged": 0,
            "message": message,
        },
        ensure_ascii=False,
        sort_keys=True,
    )


async def _run(fixture: Path | None) -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    if fixture is None and (
        not settings.google_sheets_spreadsheet_id
        or not settings.google_credentials_path
    ):
        print(_error("Google Sheets configuration is incomplete"))
        return 1
    source = (
        CsvRowsSource(fixture)
        if fixture is not None
        else GoogleSheetsRowsSource(
            settings.google_sheets_spreadsheet_id or "",
            settings.google_credentials_path or "",
            "Settings",
        )
    )
    engine = create_engine(settings.database_url)
    try:
        result = await SettingsSyncService(engine, source).sync()
        print(
            json.dumps(
                {"status": "ok", **asdict(result)},
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        return 0
    except (SettingsSourceValidationError, RowsSourceError) as exc:
        logging.getLogger(__name__).error("Settings source validation failed")
        print(_error(str(exc)))
        return 1
    except Exception:
        logging.getLogger(__name__).error("Settings synchronization failed")
        print(
            _error("Settings synchronization failed; no partial result was committed")
        )
        return 1
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description="Synchronize Settings into PostgreSQL")
    parser.add_argument(
        "--fixture", type=Path, help="Use a local CSV fixture instead of Google Sheets"
    )
    return asyncio.run(_run(parser.parse_args().fixture))


if __name__ == "__main__":
    raise SystemExit(main())
