
import csv
import logging
import os
import signal
import threading
from pathlib import Path
from tabnanny import verbose

from svepriser_pkg.url_handler import URLHandler, ElpriserRegion
from svepriser_pkg.consumption_calculator import ConsumptionCalculator

EXIT_NO_LOGGER = -11
EXIT_NO_CONFIG = -12
EXIT_NO_STORAGE_FILE = -13
EXIT_SUCCESS = 0

DEFAULT_UPDATE_INTERVAL_H = 24

class MainApplication:
    def __init__(self, config, logger):
        self.__config = config
        self.__logger = logger
        self.__init_done = False
        self.__url_handler = URLHandler(
            self.__config.get_config_param("url_elpriser_idag"),
            self.__config.get_config_param("url_elpriser_idag_bolag")
        )

    def __log_config(self):
        if self.__logger:
            # logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            # self.__logger.debug("Configuration loaded: %s", self.__config.get_config_param("config_path"))

            # if self.__config.get_cli_arg("verbose"):
            #     self.__logger.setLevel(logging.DEBUG)
            verbose = self.__config.get_cli_arg("verbose")
            log_level = logging.DEBUG if verbose else logging.INFO

            logging.basicConfig(
               level=log_level,
               format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            )
            self.__logger.setLevel(log_level)

        else: 
            print("Failed to initialize logger - exiting")
            exit(EXIT_NO_LOGGER)

    def init(self):
        if not self.__init_done:
            self.__log_config()
            self.__logger.debug("Logging initialized")

            if self.__config is None:
                self.__logger.error("Configuration not loaded")
                exit(EXIT_NO_CONFIG)

            self.__logger.debug("Configuration loaded from: %s", self.__config.get_config_param("config_path"))
            self.__init_done = True

    def run(self):
        if self.__init_done is False:
            self.init()

        self.__logger.info("Application is running")
        if self.__config.get_cli_arg("reference_customer"):
            self.__reference_customer()
            exit(EXIT_SUCCESS)

        elif self.__config.get_cli_arg("daemon"):
            self.__logger.info("Running in daemon mode")
            # Implement daemon mode logic here
            self.__start_daemon_loop()
            exit(EXIT_SUCCESS)

        parser = self.__url_handler.get_cost_idag()
        self.__store_to_file(parser)
        region = ElpriserRegion.SE4
        summary = parser.get_summary(region)

        device_power = self.__config.get_cli_arg("device_power")
        device_time = self.__config.get_cli_arg("device_time")

        if device_power and device_time is not None:
            consumption_calculator = ConsumptionCalculator(device_power)
            device_energy_cost_h = consumption_calculator.device_energy_cost_h(
                device_time, parser.get_average_price_ore_kwh(region)
            )
            print(
                f"Estimated device energy cost for {device_time} hours: "
                f"{device_energy_cost_h:.2f} öre [{device_energy_cost_h/100:.2f} kr]"
            )
            exit(EXIT_SUCCESS)


        print(
            f"Minimum: {parser.get_minimum(region).start} "
            f"{parser.get_minimum(region).price_ore_kwh:.2f} {summary.unit}"
        )
        print(
            f"Maximum: {parser.get_maximum(region).start} "
            f"{parser.get_maximum(region).price_ore_kwh:.2f} {summary.unit}"
        )
        print(
            f"Average: {parser.get_average_price_ore_kwh(region):.2f} {summary.unit}"
        )
        print("Five cheapest intervals:")
        for interval in parser.get_cheapest_intervals(region):
            print(f"  {interval.start} {interval.price_ore_kwh:.2f} {summary.unit}")

        exit(EXIT_SUCCESS)

    def __reference_customer(self):
        self.__logger.debug("Reference customer data requested")
        table = self.__url_handler.get_cost_idag_bolag(
            self.__config.get_config_param("el-distributor_slug")
        ).get_table()
        print(f"\n{table.company_name} - {table.area} ({table.latest_year})")
        print(f"\n{table.company_name} - {table.area} ({table.latest_year})")
        print(f"{'Customer':<32} {'Fuse':>5} {'Usage/year':>12} {'Total/year':>14}")
        print("-" * 68)

        for row in table.rows:
            if row.year != table.latest_year:
                continue

            total = row.total_kr_per_year_incl_vat
            print(
                f"{row.customer_label:<32} "
                f"{str(row.fuse_amperage_a) + 'A':>5} "
                f"{row.annual_consumption_kwh:>10,} kWh "
                f"{total:>11,.2f} {table.currency}"
            )

    def __store_to_file(self, parser):
        storage_file = self.__get_file_storage()

        if storage_file is None:
            self.__logger.error("No storage file available to store data")
            exit(EXIT_NO_STORAGE_FILE)

        try:
            records = []
            for region in ElpriserRegion:
                summary = parser.get_summary(region)
                record = {
                    "date": summary.date,
                    "area": summary.area,
                    "city": summary.city,
                    "currency": summary.currency,
                    "unit": summary.unit,
                    "minimum_start": summary.minimum.start,
                    "minimum_end": summary.minimum.end,
                    "minimum_price_ore_kwh": summary.minimum.price_ore_kwh,
                    "maximum_start": summary.maximum.start,
                    "maximum_end": summary.maximum.end,
                    "maximum_price_ore_kwh": summary.maximum.price_ore_kwh,
                    "average_price_ore_kwh": summary.average_price_ore_kwh,
                }
                for index, interval in enumerate(summary.cheapest_intervals, start=1):
                    record[f"cheapest_{index}_start"] = interval.start
                    record[f"cheapest_{index}_end"] = interval.end
                    record[f"cheapest_{index}_price_ore_kwh"] = (
                        interval.price_ore_kwh
                    )
                records.append(record)

            fieldnames = [
                name for name in records[0] if not name.startswith("cheapest_")
            ]
            for index in range(1, 6):
                fieldnames.extend(
                    (
                        f"cheapest_{index}_start",
                        f"cheapest_{index}_end",
                        f"cheapest_{index}_price_ore_kwh",
                    )
                )

            storage_path = Path(storage_file)
            storage_path.parent.mkdir(parents=True, exist_ok=True)
            write_header = not storage_path.exists() or storage_path.stat().st_size == 0
            with storage_path.open("a", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                if write_header:
                    writer.writeheader()
                writer.writerows(records)
        except Exception as e:
            self.__logger.error(f"Failed to store data to file: {e}")

    def __get_file_storage(self):
        storage_file = self.__config.get_cli_arg("storage_file")
        if storage_file is None:
            self.__logger.debug("No storage file specified, using from configuration")
            storage_path = self.__config.get_config_param("file-storage-path")
            if storage_path is None:
                self.__logger.error("No storage file specified and no default found in configuration")
                return None
            storage_file_name = self.__config.get_config_param("file-name")
            if storage_file_name is None:
                self.__logger.error("No storage file specified and no default file name found in configuration")
                return None
            storage_file = str(Path(storage_path) / storage_file_name)

        return os.path.expanduser(os.path.expandvars(storage_file))

    def __start_daemon_loop(self):
        stop_event = threading.Event()

        def request_shutdown(_signal_number, _frame):
            stop_event.set()

        handled_signals = (signal.SIGINT, signal.SIGTERM)
        previous_handlers = {
            handled_signal: signal.signal(handled_signal, request_shutdown)
            for handled_signal in handled_signals
        }

        try:
            while not stop_event.is_set():
                try:
                    parser = self.__url_handler.get_cost_idag()
                    self.__store_to_file(parser)
                except Exception as e:
                    self.__logger.error(f"Failed during daemon loop: {e}")

                interval_hours = self.__config.get_config_param(
                    "update-interval_h", DEFAULT_UPDATE_INTERVAL_H
                )
                if stop_event.wait(float(interval_hours) * 3600):
                    break
        finally:
            for handled_signal, previous_handler in previous_handlers.items():
                signal.signal(handled_signal, previous_handler)

        self.__logger.info("Daemon stopped")