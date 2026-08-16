# dive_utils

Mainly designed to transfer json and fit logs from Suunto Ocean to Subsurface dive logging app

A collection of Python utilities for processing scuba diving data from Garmin/Suunto dive computers.

The tools parse dive logs in two formats:

- **Garmin FIT files** (`.fit`) produced by devices such as the Suunto Ocean
- **JSON exports** (`DeviceLog*.json`, `ScubaDiving*.json`) from the Suunto app

They generate logbooks, statistics, and Subsurface-compatible SSRF files.

## Requirements

- Python 3.10+
- [fitparse](https://pypi.org/project/fitparse/) (`pip install -r requirements.txt`)

## Usage

### dive_log.py

Builds a dive logbook from `.fit` files and exports it in several formats.

```bash
python dive_log.py [directory] [--format console|csv|json|kml] [--output FILE]
```

- Default format is a console table plus a `dive_log.md` markdown logbook with statistics.
- `--format csv|json|kml` exports to the given format (defaults: `dive_log.csv`, `dive_log.json`, `dive_log.kml`).

Example:

```bash
python dive_log.py ./dives --format csv --output my_dives.csv
```

### fit_to_subsurface.py

Converts `.fit` files into a Subsurface SSRF XML file, with incremental updates (only dives newer than the last one in the existing file).

```bash
python fit_to_subsurface.py [directory] [-f] [--timezone Asia/Bangkok]
```

- Without `-f`, only new dives (after the last recorded one) are written.
- `--timezone` overrides the system local timezone used for dive timestamps.

### json_to_subsurface.py

Converts Suunto JSON dive exports into a Subsurface SSRF XML file, including sample depth/temperature/pressure/HR profiles, cylinder pressures, and dive master/buddy info parsed from notes.

```bash
python json_to_subsurface.py [file.json] [--dir DIR] [--force]
```

- With a file argument, processes that single file.
- Without one, scans `--dir` (default `.`) for `DeviceLog*` / `ScubaDiving*` JSON files and only processes those newer than the last dive in the existing `subsurface_import.ssrf`.
- `--force` processes all files regardless.

## Inspection / Debug Tools

These are utility scripts for exploring the structure and contents of FIT files:

| Script | Purpose |
| ------ | ------- |
| `dump_strings.py` | Dumps all string fields found in a FIT file |
| `grep_fit.py` | Scans FIT files for keywords (e.g. "DM", "Buddy") |
| `inspect_all_messages.py` | Lists all message types and contents in a FIT file |
| `inspect_records.py` | Checks for tank/gas data in record messages |
| `inspect_session.py` | Prints session and device_settings fields |
| `inspect_tank_data.py` | Prints tank_update, tank_summary, and dive_gas messages |
| `scan_descriptions.py` | Lists string fields and descriptions across all FIT files |