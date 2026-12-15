"""Refresh channels without cutting what is on the air.

FieldStation42's own "rebuild catalog" deletes a channel's whole schedule
first, so the TV goes black until the new one is built, and episodes "in
order" rewind. This keeps the program playing now:

  1. rewind "in order" sequences to the first episode after the current program
  2. delete only the blocks after the current program
  3. rescan the videos (new, renamed, deleted, converted)
  4. build the schedule again from the end of the current program

Run with FieldStation42's Python, from its folder, as the tv user:
    env/bin/python3 /opt/trexbites/bin/trexbites-refresh.py [--days 2] NAME [NAME ...]
    env/bin/python3 /opt/trexbites/bin/trexbites-refresh.py --all
Prints one JSON line per channel: {"name", "ok", "error"}.
"""

import argparse
import datetime
import json
import logging
import os
import sqlite3
import sys

sys.path.insert(0, os.getcwd())

from fs42.build_lock import station_build_lock  # noqa: E402
from fs42.catalog import ShowCatalog  # noqa: E402
from fs42.catalog_api import CatalogAPI  # noqa: E402
from fs42.liquid_api import LiquidAPI  # noqa: E402
from fs42.liquid_schedule import LiquidSchedule  # noqa: E402
from fs42.sequence_api import SequenceAPI  # noqa: E402
from fs42.station_manager import StationManager  # noqa: E402


def _db():
    path = StationManager().server_conf["db_path"]
    return sqlite3.connect(path, timeout=30)


def _stamp(when):
    return when.isoformat(sep=" ")


def cutoff_for(name, now):
    """End of the block on the air now (or now, when nothing is)."""
    with _db() as con:
        row = con.execute(
            "SELECT end_time FROM liquid_blocks WHERE station = ? AND start_time <= ? AND end_time > ? "
            "ORDER BY start_time DESC LIMIT 1", (name, _stamp(now), _stamp(now))).fetchone()
    if row:
        try:
            return datetime.datetime.fromisoformat(str(row[0]))
        except ValueError:
            pass
    return now


def rewind_sequences(station, cutoff):
    """Episodes planned after the cutoff go back to the queue (first one per sequence)."""
    blocks = LiquidAPI.get_blocks(station) or []
    seen = set()
    for block in sorted(blocks, key=lambda b: b.start_time):
        if block.start_time < cutoff or not block.sequence_key:
            continue
        key = (block.sequence_key.get("sequence_name"), block.sequence_key.get("tag_path"))
        if key in seen or block.content is None or isinstance(block.content, list):
            continue
        seen.add(key)
        try:
            SequenceAPI.reset_by_episode_path(station, key[0], key[1], block.content.path)
        except Exception as e:  # a missing sequence just starts where it is
            logging.getLogger("refresh").warning("could not rewind %s: %s", key, e)


def delete_after(name, cutoff):
    with _db() as con:
        con.execute("DELETE FROM liquid_blocks WHERE station = ? AND start_time >= ?", (name, _stamp(cutoff)))


def refresh(station, days):
    name = station["network_name"]
    now = datetime.datetime.now()
    with station_build_lock(name):
        cutoff = cutoff_for(name, now)
        if station.get("_has_schedule"):
            rewind_sequences(station, cutoff)
            delete_after(name, cutoff)
        if station.get("_has_catalog"):
            CatalogAPI.delete_catalog(station)
            ShowCatalog(station, rebuild_catalog=True)
    if station.get("_has_schedule"):
        LiquidSchedule(station).add_days(days)


def main():
    parser = argparse.ArgumentParser(description="Refresh T-Rex Bites channels without cutting the air")
    parser.add_argument("names", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--days", type=int, default=2)
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING)
    manager = StationManager()
    stations = manager.stations if args.all else [manager.station_by_name(n) for n in args.names]
    failed = False
    for name, station in zip(args.names if not args.all else [s["network_name"] for s in stations], stations):
        if station is None:
            print(json.dumps({"name": name, "ok": False, "error": "FieldStation42 no conoce este canal"}), flush=True)
            failed = True
            continue
        if not station.get("_has_schedule") and not station.get("_has_catalog"):
            continue
        try:
            refresh(station, args.days)
            print(json.dumps({"name": name, "ok": True}), flush=True)
        except Exception as e:
            failed = True
            print(json.dumps({"name": name, "ok": False, "error": f"{type(e).__name__}: {e}"[:400]}), flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
