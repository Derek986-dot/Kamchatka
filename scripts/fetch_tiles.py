#!/usr/bin/env python3
"""Cache OSM raster tiles for a bbox (local pilot).

Скачивает тайлы один раз в data/tiles/<z>/<x>/<y>.png; backend отдаёт их через
`/api/tiles/{z}/{x}/{y}.png` из кэша. Для публичного сервиса нужен собственный
tile-сервер или провайдер: соблюдайте
https://operations.osmfoundation.org/policies/tiles/ (атрибуция, без bulk).
"""

import argparse
import math
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_BBOX = "158.45,52.88,158.83,53.18"
DEFAULT_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
USER_AGENT = "Snegoplan/0.1 tile cache (local pilot; Derek986-dot/Kamchatka)"


def deg2tile(lon, lat, z):
    n = 1 << z
    x = int((lon + 180.0) / 360.0 * n)
    lat = max(-85.05112878, min(85.05112878, lat))
    y = int((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return max(0, min(n - 1, x)), max(0, min(n - 1, y))


def tile_range(bbox, z):
    minlon, minlat, maxlon, maxlat = bbox
    x0, y0 = deg2tile(minlon, maxlat, z)
    x1, y1 = deg2tile(maxlon, minlat, z)
    return range(min(x0, x1), max(x0, x1) + 1), range(min(y0, y1), max(y0, y1) + 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bbox", default=DEFAULT_BBOX, help="minlon,minlat,maxlon,maxlat")
    parser.add_argument("--zoom-min", type=int, default=11)
    parser.add_argument("--zoom-max", type=int, default=15)
    parser.add_argument(
        "--dest",
        default=os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "tiles"
        ),
    )
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--delay", type=float, default=0.1)
    parser.add_argument("--max-tiles", type=int, default=5000)
    parser.add_argument("--yes", action="store_true", help="не спрашивать")
    args = parser.parse_args()

    bbox = [float(x) for x in args.bbox.split(",")]
    if len(bbox) != 4:
        sys.exit("bbox должен быть: minlon,minlat,maxlon,maxlat")
    if not 0 <= args.zoom_min <= args.zoom_max <= 19:
        sys.exit("zoom: 0 <= min <= max <= 19")

    jobs = []
    for z in range(args.zoom_min, args.zoom_max + 1):
        xs, ys = tile_range(bbox, z)
        for x in xs:
            for y in ys:
                path = os.path.join(args.dest, str(z), str(x), "%d.png" % y)
                if not os.path.isfile(path):
                    jobs.append((z, x, y, path))
    if not jobs:
        print("всё уже в кэше:", args.dest)
        return
    if len(jobs) > args.max_tiles:
        sys.exit("слишком много тайлов: %d > --max-tiles %d" % (len(jobs), args.max_tiles))
    print("к скачиванию: %d тайлов, zoom %d..%d" % (len(jobs), args.zoom_min, args.zoom_max))
    if not args.yes:
        answer = input("продолжить? [y/N] ").strip().lower()
        if answer not in ("y", "yes", "д", "да"):
            sys.exit("отменено")

    done = failed = 0
    for index, (z, x, y, path) in enumerate(jobs, 1):
        url = args.url.format(z=z, x=x, y=y)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read()
            os.makedirs(os.path.dirname(path), exist_ok=True)
            temp = path + ".tmp"
            with open(temp, "wb") as f:
                f.write(data)
            os.replace(temp, path)
            done += 1
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            failed += 1
            print("skip %d/%d/%d: %s" % (z, x, y, error))
        if index % 100 == 0:
            print("  %d/%d (ok=%d, fail=%d)" % (index, len(jobs), done, failed))
        time.sleep(max(0.0, args.delay))
    print("готово: ok=%d, fail=%d -> %s" % (done, failed, args.dest))


if __name__ == "__main__":
    main()
