import csv
import logging

import pytest

from svepriser_pkg.application import MainApplication
from svepriser_pkg.consumption_calculator import ConsumptionCalculator
from svepriser_pkg.data_parser import DailyPriceSummary, ElpriserRegion, PriceInterval


class StubConfig:
    def __init__(self, storage_file=None, **config_values):
        self.storage_file = storage_file
        self.config_values = config_values

    def get_cli_arg(self, key, default=None):
        if key == "storage_file":
            return self.storage_file
        return self.config_values.get(key, default)

    def get_config_param(self, key, default=None):
        return self.config_values.get(key, default)


class StubParser:
    def get_summary(self, region):
        price = float(list(ElpriserRegion).index(region) + 10)
        interval = PriceInterval("00:00", "01:00", price)
        return DailyPriceSummary(
            date="2026-11-11",
            area=region.value,
            city="Test city",
            currency="SEK",
            unit="ore/kWh",
            minimum=interval,
            maximum=interval,
            average_price_ore_kwh=price,
            cheapest_intervals=(interval,),
        )

    def get_average_price_ore_kwh(self, region):
        return self.get_summary(region).average_price_ore_kwh


class StubURLHandler:
    def __init__(self, parser):
        self.parser = parser

    def get_cost_idag(self):
        return self.parser


def make_application(config):
    return MainApplication(config, logging.getLogger("test.application"))


def test_store_to_file_writes_one_row_per_region_and_appends(tmp_path):
    storage_file = tmp_path / "nested" / "prices.csv"
    application = make_application(StubConfig(storage_file=str(storage_file)))
    parser = StubParser()

    application._MainApplication__store_to_file(parser)
    application._MainApplication__store_to_file(parser)

    with storage_file.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))

    assert len(rows) == 2 * len(ElpriserRegion)
    assert {row["area"] for row in rows} == {
        region.value for region in ElpriserRegion
    }
    assert all(row["area"] != "area" for row in rows)
    assert rows[0]["minimum_price_ore_kwh"] == "10.0"
    assert rows[0]["cheapest_1_price_ore_kwh"] == "10.0"


def test_storage_file_cli_option_overrides_configured_path(tmp_path):
    cli_storage_file = tmp_path / "cli-prices.csv"
    config = StubConfig(
        storage_file=str(cli_storage_file),
        **{
            "file-storage-path": str(tmp_path / "configured"),
            "file-name": "prices.csv",
        },
    )
    application = make_application(config)

    assert application._MainApplication__get_file_storage() == str(cli_storage_file)


def test_storage_file_uses_configured_path_and_expands_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config = StubConfig(
        **{
            "file-storage-path": "$HOME/.local/svepriser/",
            "file-name": "prices.csv",
        }
    )
    application = make_application(config)

    assert application._MainApplication__get_file_storage() == str(
        tmp_path / ".local" / "svepriser" / "prices.csv"
    )


def test_consumption_calculator_converts_power_and_calculates_energy_cost():
    calculator = ConsumptionCalculator(1500)

    assert calculator.device_power_W == 1500
    assert calculator.device_power_kW == 1.5
    assert calculator.device_energy_consumed_kWh(2) == 3
    assert calculator.device_energy_cost_h(2, 2.5) == 7.5


def test_run_estimates_device_energy_cost_in_ore(tmp_path, capsys):
    config = StubConfig(
        storage_file=str(tmp_path / "prices.csv"),
        device_power=1400.0,
        device_time=2.0,
    )
    application = make_application(config)
    parser = StubParser()
    application._MainApplication__url_handler = StubURLHandler(parser)

    with pytest.raises(SystemExit) as exit_info:
        application.run()

    expected_cost = (
        1.4 * 2 * parser.get_average_price_ore_kwh(ElpriserRegion.SE4)
    )
    assert exit_info.value.code == 0
    assert (
        f"Estimated device energy cost for 2.0 hours: {expected_cost:.2f} öre "
        f"[{expected_cost / 100:.2f} kr]"
        in capsys.readouterr().out
    )