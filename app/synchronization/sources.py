import asyncio
import csv
from pathlib import Path
from typing import Any, Protocol

import gspread
from gspread.http_client import HTTPClient

GOOGLE_SHEETS_HTTP_TIMEOUT_SECONDS = (5.0, 15.0)


class RowsSourceError(RuntimeError):
    pass


class RowsSource(Protocol):
    async def load_rows(self) -> list[dict[str, Any]]: ...


class TimeoutHTTPClient(HTTPClient):
    """gspread 6.x transport with finite connect and read timeouts."""

    def __init__(self, auth: Any, session: Any = None) -> None:
        super().__init__(auth, session)
        self.timeout = GOOGLE_SHEETS_HTTP_TIMEOUT_SECONDS


class GoogleSheetsRowsSource:
    def __init__(
        self, spreadsheet_id: str, credentials_path: str, worksheet_name: str
    ) -> None:
        self._spreadsheet_id = spreadsheet_id
        self._credentials_path = credentials_path
        self._worksheet_name = worksheet_name

    def _load_sync(self) -> list[dict[str, Any]]:
        try:
            client = gspread.service_account(
                filename=self._credentials_path,
                scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"],
                http_client=TimeoutHTTPClient,
            )
            worksheet = client.open_by_key(self._spreadsheet_id).worksheet(
                self._worksheet_name
            )
            return worksheet.get_all_records(numericise_ignore=["all"])
        except Exception as exc:
            raise RowsSourceError(
                f"Unable to read the {self._worksheet_name} worksheet"
            ) from exc

    async def load_rows(self) -> list[dict[str, Any]]:
        return await asyncio.to_thread(self._load_sync)


class CsvRowsSource:
    def __init__(self, path: Path) -> None:
        self._path = path

    async def load_rows(self) -> list[dict[str, Any]]:
        try:
            # Fixture files are bounded local development/test inputs.
            return self._load_sync()
        except RowsSourceError:
            raise
        except Exception as exc:
            raise RowsSourceError("Unable to read the local CSV fixture") from exc

    def _load_sync(self) -> list[dict[str, Any]]:
        try:
            with self._path.open(encoding="utf-8-sig", newline="") as source:
                reader = csv.DictReader(source)
                if reader.fieldnames is None:
                    raise RowsSourceError("CSV fixture has no header")
                headers = tuple(reader.fieldnames)
                if len(headers) != len(set(headers)) or any(
                    not header for header in headers
                ):
                    raise RowsSourceError("CSV fixture has invalid headers")
                rows = list(reader)
                if any(
                    set(row) != set(headers)
                    or any(value is None for value in row.values())
                    for row in rows
                ):
                    raise RowsSourceError("CSV fixture contains malformed rows")
                return rows
        except RowsSourceError:
            raise
        except Exception as exc:
            raise RowsSourceError("Unable to read the local CSV fixture") from exc
