# Svenska Elpriser

A Python command-line application that fetches current-day electricity spot prices in Sweden and writes summaries to CSV. It can also display annual network fees for a configured distribution company.

Spot prices and network-fee data are fetched from [Elprisernaidag.se](https://elprisernaidag.se/).

**NOTE**: All data is fetched from [Elprisernaidag.se](https://elprisernaidag.se/). Great page, check it out!

## Sources

* Elprisernaidag - see above

## Usage

The application can be executed in two different ways. See below

### One-shot

Default execution mode. It will fetch data according to the configuration file and post the parsed output direct in the terminal.

### Daemon-mode

When executed in daemon mode, providing the  `--daemon` flag the application will enter a continous loop and fetch data on configured interval and store to a file. The file can then later be used for data analysis.

## Storage

File storage will be done in **csv** format and to the location specified in the configuration file. Default is `$HOME/.local/svepriser/file-storage/`.

## Notification

If **configured**, a notis notification can be sent via email to inform if the price passing a certian limit.

**NOT-YET-IMPLEMENTED!** Notification to be added later...

## Running tests

Install pytest, then run the test suite from the repository root:

```bash
python -m pip install pytest
PYTHONPATH=src python -m pytest
```