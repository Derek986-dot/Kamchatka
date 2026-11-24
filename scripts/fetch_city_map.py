#!/usr/bin/env python3
"""Download the pinned city graph without requiring the git-lfs executable.

Private-repository access comes from GH_TOKEN/GITHUB_TOKEN or `gh auth token`.
The downloader uses GitHub's raw endpoint and resolves an LFS pointer through
the Git LFS batch API when needed. The destination is replaced only after the
download matches the committed SHA-256 and byte length.
"""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


REPOSITORY = "Derek986-dot/Kamchatka"
REF = "fix/track-map-issues"
SOURCE_PATH = "data/maps/graph_city_data.js"
EXPECTED_SHA256 = "c188006ab4af8f89b2bd44e07210aeb5062362564cd8d9db3250d3ab31618318"
EXPECTED_SIZE = 52893254


def _token():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        return token.strip()
    try:
        result = subprocess.run(["gh", "auth", "token"], check=True,
                                capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


def _headers(token):
    headers = {"User-Agent": "Kamchatka-city-map-fetcher/1",
               "Accept": "application/vnd.github.raw"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _download(url, path, headers=None):
    request = Request(url, headers=headers or {})
    digest = hashlib.sha256()
    size = 0
    with urlopen(request, timeout=60) as response, open(path, "wb") as out:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            out.write(chunk)
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _download_lfs(path, token):
    if not token:
        raise RuntimeError("нужна авторизация: задайте GH_TOKEN/GITHUB_TOKEN "
                           "или выполните gh auth login")
    batch_url = f"https://github.com/{REPOSITORY}.git/info/lfs/objects/batch"
    body = json.dumps({
        "operation": "download", "transfers": ["basic"],
        "ref": {"name": f"refs/heads/{REF}"},
        "objects": [{"oid": EXPECTED_SHA256, "size": EXPECTED_SIZE}],
    }).encode("utf-8")
    auth = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    request = Request(batch_url, data=body, method="POST", headers={
        "Authorization": f"Basic {auth}",
        "Accept": "application/vnd.git-lfs+json",
        "Content-Type": "application/vnd.git-lfs+json",
        "User-Agent": "Kamchatka-city-map-fetcher/1",
    })
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    objects = result.get("objects") or []
    if not objects or objects[0].get("error"):
        raise RuntimeError(f"Git LFS не выдал объект: {objects[:1]}")
    action = (objects[0].get("actions") or {}).get("download")
    if not action or not action.get("href"):
        raise RuntimeError("Git LFS batch не вернул ссылку загрузки")
    size, digest = _download(action["href"], path,
                             action.get("header") or {})
    return size, digest


def fetch(destination):
    destination = Path(destination).expanduser().resolve()
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".city-graph-",
                                     suffix=".download",
                                     dir=str(destination.parent))
    os.close(fd)
    temp = Path(temp_name)
    token = _token()
    raw_url = (f"https://raw.githubusercontent.com/{REPOSITORY}/"
               f"{REF}/{SOURCE_PATH}")
    try:
        try:
            size, digest = _download(raw_url, temp, _headers(token))
        except (HTTPError, URLError):
            size, digest = -1, ""
        if size != EXPECTED_SIZE or digest != EXPECTED_SHA256:
            # The raw endpoint can return the small LFS pointer instead of its
            # object; both cases resolve to the same pinned content via batch.
            size, digest = _download_lfs(temp, token)
        if size != EXPECTED_SIZE or digest != EXPECTED_SHA256:
            raise RuntimeError(f"проверка не прошла: size={size}, sha256={digest}")
        os.replace(temp, destination)
        return destination
    finally:
        if temp.exists():
            temp.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", default=SOURCE_PATH, metavar="PATH",
                        help=f"куда сохранить граф (по умолчанию {SOURCE_PATH})")
    args = parser.parse_args(argv)
    try:
        path = fetch(args.dest)
    except (OSError, RuntimeError, HTTPError, URLError) as error:
        print(f"fetch_city_map: ошибка: {error}", file=sys.stderr)
        return 2
    print(f"Граф загружен и проверен: {path} ({EXPECTED_SIZE} bytes, sha256={EXPECTED_SHA256})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
