import argparse
import logging

from .cli_args import CliArgs
from .application import MainApplication
from .config import Config

def main() -> None:
    arg_parser = argparse.ArgumentParser()
    arg_parser = argparse.ArgumentParser(
        description='Svenska Elpriser - Fetch and store current electricity prices in Sweden.')

    arg_parser.add_argument('--timeout',  required=False, type=int, action='store', help='Timeout in seconds for waiting for a response')
    arg_parser.add_argument("--verbose", action="store_true", help="Enable verbose application output")
    arg_parser.add_argument('--reference-customer', required=False, action='store_true', help='Prints reference customer data to the terminal as a comparison reference. Electricity provider taken from configuration file [el-distributor_slug]')
    arg_parser.add_argument('--daemon',  required=False,  action='store_true', help='Continuously run in daemon mode. Will keep fetching and storing data at regular intervals.')
    arg_parser.add_argument('--conf',   required=False, type= str, action='store', help='Path to custom configuration file to be used')
    arg_parser.add_argument('--storage-file', required=False, type=str, action='store', help='Path to the storage file for fetched data')
    arg_parser.add_argument('--device-power', required=False, type=float, action='store', help='Device power consumption in W')
    arg_parser.add_argument('--device-time', required=False, type=float, action='store', help='Device usage time in hours')
    
    app_args = arg_parser.parse_args()

    cli_args = CliArgs(
        timeout=app_args.timeout,
        verbose=app_args.verbose,
        daemon=app_args.daemon,
        conf=app_args.conf,
        reference_customer=app_args.reference_customer,
        storage_file=app_args.storage_file,
        device_power=app_args.device_power,
        device_time=app_args.device_time
    )

    app_config = Config(cli_args=cli_args)

    app_logger = logging.getLogger(__name__)

    main_app = MainApplication(config=app_config, logger=app_logger)
    main_app.run()

