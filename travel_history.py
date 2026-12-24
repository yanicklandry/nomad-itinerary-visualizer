#!/usr/bin/env python3
"""Turn a Nomads trip export into a simple year-by-year Markdown travel history.

  ./travel_history.py                              live nomads.com profile
  ./travel_history.py nomads-yanicklandry.json     saved export
  ./travel_history.py --until 2031-05-31           drop everything after a date

If travel-corrections.json exists next to this script (or --corrections FILE is
given), "trips" replace the export from the "from" date on, and "insert" adds
short trips inside longer stays, which continue afterwards. Both are optional:

  {"insert": [{"start": "2030-07-04", "end": "2030-07-07",
               "place": "Cairo", "country": "Egypt"}],
   "from": "2031-03-01",
   "trips": [{"start": "2031-03-02", "end": "2031-04-10",
              "place": "Oslo", "country": "Norway"}]}
"""
import argparse
import json
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

DEFAULT_SOURCE = "https://nomads.com/@yanicklandry.json"
HERE = Path(__file__).resolve().parent
DEFAULT_CORRECTIONS = HERE / "travel-corrections.json"
DEFAULT_OUTPUT = HERE / "travel-history.md"


def load_json(source):
    if source.startswith(("https://", "http://")):
        request = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    return json.loads(Path(source).read_text(encoding="utf-8"))


def make_trip(start, end, place, country):
    start, end = date.fromisoformat(start), date.fromisoformat(end)
    if end < start:
        raise ValueError(f"{place}: end {end} is before start {start}")
    if place.islower():
        place = place.title()
    label = place if place == country else f"{place}, {country}"
    return start, end, label


def export_trips(data):
    return [make_trip(t["date_start"], t["date_end"], t["place"], t["country"])
            for t in data["trips"]]


def clip(trips, last_day):
    """Drop trips that start after last_day and shorten one that runs past it."""
    return [(s, min(e, last_day), label) for s, e, label in trips if s <= last_day]


def replace_from(trips, cutoff, replacements):
    for start, _, label in replacements:
        if start < cutoff:
            raise ValueError(f'correction {label} starts {start}, before "from" {cutoff}')
    return clip([t for t in trips if t[0] < cutoff], cutoff) + replacements


def insert_trip(trips, new):
    """Give new its days; the stay around it keeps the days before and after."""
    result = [new]
    for start, end, label in trips:
        if start == end and start in new[:2]:  # one-day stay on a travel day
            result.append((start, end, label))
            continue
        if start < new[0]:
            result.append((start, min(end, new[0]), label))
        if end > new[1]:
            result.append((max(start, new[1]), end, label))
    return result


def apply_corrections(trips, corrections):
    unknown = set(corrections) - {"insert", "from", "trips"}
    if unknown or ("from" in corrections) != ("trips" in corrections):
        raise ValueError('corrections take "insert" and/or "from" with "trips"')

    def read(key):
        return [make_trip(t["start"], t["end"], t["place"], t["country"])
                for t in corrections.get(key, [])]

    if "from" in corrections:
        trips = replace_from(trips, date.fromisoformat(corrections["from"]), read("trips"))
    for new in read("insert"):
        trips = insert_trip(trips, new)
    return trips


def merge_adjacent(trips):
    """Join back-to-back stays in the same place."""
    merged = []
    for start, end, label in sorted(trips):
        if merged and merged[-1][2] == label and start <= merged[-1][1] + timedelta(days=1):
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]), label)
        else:
            merged.append((start, end, label))
    return merged


def day(d):
    return f"{d:%B} {d.day}"


def render(trips):
    years = {}
    for start, end, label in merge_adjacent(trips):
        for year in range(start.year, end.year + 1):
            first, last = max(start, date(year, 1, 1)), min(end, date(year, 12, 31))
            years.setdefault(year, []).append((first, last, label))

    # Consecutive full years in one place share a heading: "2001 - 2004".
    blocks = []
    for year, stays in sorted(years.items()):
        full = stays == [(date(year, 1, 1), date(year, 12, 31), stays[0][2])]
        place = stays[0][2] if full else None
        if full and blocks and blocks[-1]["full"] == place and blocks[-1]["last"] == year - 1:
            blocks[-1]["last"] = year
        else:
            blocks.append({"first": year, "last": year, "full": place, "stays": stays})

    lines = ["# Travel history"]
    for b in blocks:
        heading = str(b["first"]) if b["first"] == b["last"] else f"{b['first']} - {b['last']}"
        lines += ["", f"## {heading}", ""]
        for first, last, label in b["stays"]:
            period = day(first) if first == last else f"{day(first)} - {day(last)}"
            lines.append(f"- {period} : {label}")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source", nargs="?", default=DEFAULT_SOURCE,
                        help="export URL or JSON file (default: %(default)s)")
    parser.add_argument("-o", "--output", type=Path, default=DEFAULT_OUTPUT,
                        help='Markdown file to write, "-" for stdout (default: %(default)s)')
    parser.add_argument("--until", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="last day to include")
    parser.add_argument("--corrections", type=Path, metavar="FILE",
                        help=f"corrections file (default: {DEFAULT_CORRECTIONS} if it exists)")
    parser.add_argument("--no-corrections", action="store_true", help="use the export as is")
    args = parser.parse_args()

    trips = export_trips(load_json(args.source))
    corrections = args.corrections
    if corrections is None and DEFAULT_CORRECTIONS.exists():
        corrections = DEFAULT_CORRECTIONS
    if args.no_corrections:
        corrections = None
    if corrections:
        trips = apply_corrections(trips, load_json(str(corrections)))
    if args.until:
        trips = clip(trips, args.until)

    text = render(trips)
    if str(args.output) == "-":
        sys.stdout.write(text)
    else:
        args.output.write_text(text, encoding="utf-8")
        print(f"Wrote {args.output} ({len(trips)} stays, corrections: {corrections or 'none'})", file=sys.stderr)


if __name__ == "__main__":
    main()
