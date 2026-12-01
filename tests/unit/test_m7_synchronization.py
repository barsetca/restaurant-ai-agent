import csv
from pathlib import Path
from unittest.mock import Mock

import pytest

from app.synchronization.menu import MenuSourceValidationError, parse_menu_rows
from app.synchronization.settings import (
    SettingsSourceValidationError,
    parse_settings_rows,
)
from app.synchronization.sources import (
    CsvRowsSource,
    GoogleSheetsRowsSource,
    RowsSourceError,
    TimeoutHTTPClient,
)
from scripts.seed_dish_images import DEV_DISH_IMAGES
from scripts.seed_menu import DEV_MENU_ITEMS


MENU_HEADERS = [
    "id",
    "name",
    "description",
    "category",
    "ingredients",
    "allergens",
    "dietary_tags",
    "price_minor",
    "available",
    "image_path",
]


def menu_row(**changes):
    row = {
        "id": "source-1",
        "name": "Dish",
        "description": "",
        "category": "Category",
        "ingredients": "one; two",
        "allergens": "",
        "dietary_tags": "vegan; alcohol_free",
        "price_minor": "0",
        "available": "false",
        "image_path": "dishes/dish.png",
    }
    row.update(changes)
    return row


def settings_rows():
    return [
        {"key": "restaurant_timezone", "value": "Europe/Madrid"},
        {
            "key": "delivery_schedule",
            "value": (
                '{"monday":[],"tuesday":[],"wednesday":[],"thursday":[],'
                '"friday":[],"saturday":[],"sunday":[]}'
            ),
        },
        {"key": "delivery_slot_step_minutes", "value": "30"},
        {"key": "delivery_min_lead_minutes", "value": "60"},
        {"key": "delivery_booking_horizon_days", "value": "7"},
        {"key": "delivery_fee_minor", "value": "350"},
    ]


@pytest.mark.parametrize(
    "value, expected",
    [
        ("true", True),
        ("1", True),
        ("yes", True),
        ("false", False),
        ("0", False),
        ("no", False),
        (True, True),
    ],
)
def test_menu_parser_contract_and_boolean_representations(value, expected):
    item = parse_menu_rows([menu_row(available=value)])[0]
    assert item.available is expected
    assert item.description is None
    assert item.ingredients == ("one", "two")
    assert item.dietary_tags == ("vegan", "alcohol_free")


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [menu_row(), menu_row()],
        [menu_row(price_minor="1.5")],
        [menu_row(price_minor="01")],
        [menu_row(available="да")],
        [menu_row(ingredients="one;;two")],
        [menu_row(image_path="../dish.png")],
        [menu_row(image_path="https://example.test/dish.png")],
        [{key: value for key, value in menu_row().items() if key != "category"}],
    ],
)
def test_menu_parser_rejects_malformed_snapshots(rows):
    with pytest.raises(MenuSourceValidationError):
        parse_menu_rows(rows)


def test_menu_parser_all_unavailable_is_valid():
    assert not parse_menu_rows([menu_row(available="false")])[0].available


@pytest.mark.parametrize("value", ["2147483648", "999999999999999999999"])
def test_menu_parser_rejects_postgresql_integer_overflow(value):
    with pytest.raises(MenuSourceValidationError):
        parse_menu_rows([menu_row(price_minor=value)])


def test_menu_parser_accepts_postgresql_integer_maximum():
    parsed = parse_menu_rows([menu_row(price_minor="2147483647")])
    assert parsed[0].price_minor == 2147483647


def test_settings_parser_reuses_runtime_validation_and_canonicalizes_schedule():
    values = parse_settings_rows(settings_rows())
    assert values["delivery_fee_minor"] == "350"
    assert " " not in values["delivery_schedule"]


def test_settings_parser_rejects_delivery_fee_postgresql_integer_overflow():
    rows = [
        {**row, "value": "2147483648"} if row["key"] == "delivery_fee_minor" else row
        for row in settings_rows()
    ]
    with pytest.raises(SettingsSourceValidationError):
        parse_settings_rows(rows)


def test_settings_parser_accepts_delivery_fee_postgresql_integer_maximum():
    rows = [
        {**row, "value": "2147483647"} if row["key"] == "delivery_fee_minor" else row
        for row in settings_rows()
    ]
    assert parse_settings_rows(rows)["delivery_fee_minor"] == "2147483647"


@pytest.mark.parametrize(
    "mutation",
    [
        lambda rows: rows[:-1],
        lambda rows: rows + [rows[0]],
        lambda rows: rows + [{"key": "unknown", "value": "x"}],
        lambda rows: [
            {**row, "value": "-1"} if row["key"] == "delivery_fee_minor" else row
            for row in rows
        ],
        lambda rows: [
            {**row, "value": "Mars/Base"}
            if row["key"] == "restaurant_timezone"
            else row
            for row in rows
        ],
    ],
)
def test_settings_parser_rejects_missing_duplicate_unknown_and_invalid(mutation):
    with pytest.raises(SettingsSourceValidationError):
        parse_settings_rows(mutation(settings_rows()))


async def test_csv_sources_and_initial_fixtures_match_dev_data():
    menu_rows = await CsvRowsSource(Path("fixtures/menu.csv")).load_rows()
    settings = parse_settings_rows(
        await CsvRowsSource(Path("fixtures/settings.csv")).load_rows()
    )
    menu = parse_menu_rows(menu_rows)
    assert len(menu) == len(DEV_MENU_ITEMS) == 15
    for fixture, seed in zip(menu, DEV_MENU_ITEMS, strict=True):
        assert fixture.source_row_id == seed.source_row_id
        assert fixture.name == seed.name
        assert fixture.price_minor == seed.price_minor
        assert fixture.available == seed.available
        assert fixture.image_path == DEV_DISH_IMAGES[seed.id]
    assert settings["delivery_fee_minor"] == "350"


@pytest.mark.parametrize(
    "content",
    [
        "id,id\na,b\n",
        "id,name\na\n",
        "id,name\na,b,c\n",
    ],
)
async def test_csv_source_rejects_duplicate_headers_and_malformed_rows(
    tmp_path: Path, content: str
):
    path = tmp_path / "malformed.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(RowsSourceError):
        await CsvRowsSource(path).load_rows()


@pytest.mark.parametrize(
    "row",
    [
        {**menu_row(), "name": None},
        {**menu_row(), "ingredients": None},
        {**menu_row(), "image_path": None},
    ],
)
def test_menu_parser_rejects_missing_values_instead_of_stringifying_none(row):
    with pytest.raises(MenuSourceValidationError):
        parse_menu_rows([row])


def test_settings_parser_rejects_missing_value_instead_of_stringifying_none():
    rows = settings_rows()
    rows[-1] = {"key": "delivery_fee_minor", "value": None}
    with pytest.raises(SettingsSourceValidationError):
        parse_settings_rows(rows)


def test_google_sheets_source_configures_read_only_scopes_and_timeout(monkeypatch):
    captured = {}
    worksheet = Mock()
    worksheet.get_all_records.return_value = [menu_row()]
    client = Mock()
    client.open_by_key.return_value.worksheet.return_value = worksheet

    def service_account(**kwargs):
        captured.update(kwargs)
        return client

    monkeypatch.setattr(
        "app.synchronization.sources.gspread.service_account", service_account
    )
    source = GoogleSheetsRowsSource("sheet", "credentials.json", "Menu")
    assert source._load_sync() == [menu_row()]
    assert captured["scopes"] == [
        "https://www.googleapis.com/auth/spreadsheets.readonly"
    ]
    assert captured["http_client"] is TimeoutHTTPClient

    def fake_http_client_init(self, auth, session=None):
        self.timeout = None

    monkeypatch.setattr(
        "app.synchronization.sources.HTTPClient.__init__", fake_http_client_init
    )
    transport = TimeoutHTTPClient(object())
    assert transport.timeout == (5.0, 15.0)


def test_google_sheets_source_returns_safe_error(monkeypatch):
    def service_account(**kwargs):
        raise RuntimeError("credentials/path/raw API detail")

    monkeypatch.setattr(
        "app.synchronization.sources.gspread.service_account", service_account
    )
    with pytest.raises(RowsSourceError, match="Unable to read the Menu worksheet"):
        GoogleSheetsRowsSource("sheet", "credentials.json", "Menu")._load_sync()


def test_fixture_csv_headers_are_exact():
    with Path("fixtures/menu.csv").open(encoding="utf-8") as source:
        assert next(csv.reader(source)) == MENU_HEADERS
