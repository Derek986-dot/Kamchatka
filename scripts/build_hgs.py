#!/usr/bin/env python3
"""Build the HGS solver with one command (T2.2).

Toolchain discovery order:

1. MSVC (``cl`` on PATH) -- Windows with Visual Studio.
2. MSYS2 UCRT64 ``g++`` at ``C:\\msys64\\ucrt64\\bin\\g++.exe`` (static link).
3. Any ``g++`` on PATH (Linux/macOS; static flags only on Windows).

Output: ``native/hgs/build/hgs[.exe]`` plus ``BUILD_INFO.json`` next to it.
The build is C++17/``-O2``; on Windows libgcc/libstdc++ are linked statically so
the binary does not need ``ucrt64\\bin`` in ``PATH`` at run time.
"""

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys

from _console import use_utf8

use_utf8()

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "native", "hgs")
BUILD_DIR = os.path.join(SRC_DIR, "build")
SOURCES = ["main.cpp", "instance.cpp", "hgs.cpp"]
EXECUTABLE = "hgs.exe" if os.name == "nt" else "hgs"


def _gcc(candidate):
    return os.path.isfile(candidate)


def _find_compiler():
    """Return (compiler_path, flags, kind) or raise SystemExit."""
    if os.name == "nt":
        cl = shutil.which("cl")
        if cl:
            return cl, ["/nologo", "/std:c++17", "/O2", "/EHsc"], "msvc"
        for candidate in (
            r"C:\msys64\ucrt64\bin\g++.exe",
            r"C:\msys64\mingw64\bin\g++.exe",
        ):
            if _gcc(candidate):
                return (
                    candidate,
                    [
                        "-O2",
                        "-std=c++17",
                        "-Wall",
                        "-Wextra",
                        "-static",
                        "-static-libgcc",
                        "-static-libstdc++",
                    ],
                    "gcc",
                )
    gxx = shutil.which("g++") or shutil.which("g++.exe")
    if gxx:
        return gxx, ["-O2", "-std=c++17", "-Wall", "-Wextra"], "gcc"
    raise SystemExit(
        "не найден компилятор C++: установите MSVC или g++ (MSYS2 UCRT64), "
        "либо соберите вручную (см. docs/algorithms/hgs.md)"
    )


def _run(command, env=None, capture=False):
    return subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        check=True,
        text=True,
        capture_output=capture,
    )


def _source_hash():
    digest = hashlib.sha256()
    for name in SOURCES:
        with open(os.path.join(SRC_DIR, name), "rb") as stream:
            digest.update(stream.read())
    return digest.hexdigest()


def _git_sha():
    try:
        result = _run(["git", "rev-parse", "HEAD"], capture=True)
        return result.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def build():
    compiler, flags, kind = _find_compiler()
    os.makedirs(BUILD_DIR, exist_ok=True)
    output = os.path.join(BUILD_DIR, EXECUTABLE)
    sources = [os.path.join(SRC_DIR, name) for name in SOURCES]

    env = dict(os.environ)
    env["PATH"] = os.path.dirname(compiler) + os.pathsep + env.get("PATH", "")

    if kind == "msvc":
        command = [compiler, *flags, f"/Fe:{output}", *sources]
    else:
        command = [compiler, *flags, "-o", output, *sources]

    print("compile:", " ".join(command))
    _run(command, env=env)

    if not os.path.isfile(output):
        raise SystemExit(f"сборка не создала бинарник: {output}")

    version = _run([output, "--version"], capture=True).stdout.strip()
    print("smoke --version:", version.splitlines()[0] if version else "(no output)")

    compiler_version = _run([compiler, "--version"], capture=True).stdout.splitlines()
    info = {
        "git_sha": _git_sha(),
        "source_hash": _source_hash(),
        "compiler": {"msvc": "cl", "gcc": "g++"}[kind],
        "compiler_version": compiler_version[0] if compiler_version else "",
        "flags": flags,
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    with open(os.path.join(BUILD_DIR, "BUILD_INFO.json"), "w", encoding="utf-8") as stream:
        json.dump(info, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print("built:", output)
    return 0


if __name__ == "__main__":
    sys.exit(build())
