"""Download the official Geofabrik North-Eastern Zone OSM extract.

This stores the real regional road/feature source locally. OSRM can consume the
PBF to build a routable graph; do not replace the demo asset register blindly.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import tempfile
import urllib.request
from pathlib import Path

URL = "https://download.geofabrik.de/asia/india/north-eastern-zone-latest.osm.pbf"
CHECKSUM_URL = URL + ".md5"
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "osrm-data" / "region.osm.pbf"


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "TrailSense-NER/1.0 (student research project)"})
    with urllib.request.urlopen(request, timeout=60) as response, tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)
        while chunk := response.read(1024 * 1024):
            tmp.write(chunk)
    temp_path.replace(destination)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--skip-checksum", action="store_true", help="Skip Geofabrik MD5 check if checksum endpoint is unavailable")
    args = parser.parse_args()
    print(f"Downloading regional OSM extract: {URL}")
    download(URL, args.output)
    print(f"Saved {args.output} ({args.output.stat().st_size:,} bytes)")
    if not args.skip_checksum:
        try:
            with urllib.request.urlopen(CHECKSUM_URL, timeout=20) as response:
                expected = response.read().decode("utf-8").strip().split()[0]
            actual = hashlib.md5(args.output.read_bytes()).hexdigest()
            if actual.lower() != expected.lower():
                args.output.unlink(missing_ok=True)
                raise RuntimeError("Checksum mismatch; removed the incomplete/invalid extract")
            print("Geofabrik checksum verified.")
        except Exception as exc:
            if args.output.exists():
                print(f"Checksum could not be verified ({exc}). The PBF is retained; verify it before production use.")
    print("Next: run the OSRM preparation commands in DATA_SOURCES.md and configure OSRM_URL.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
