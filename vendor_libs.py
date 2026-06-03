#!/usr/bin/env python3
"""
Download and verify vendored JavaScript libraries for Strix.Monitor.

Run from the project root:
    python3 vendor_libs.py

Downloads three JS files into static/vendor/ and verifies their SHA-256
hashes against the values recorded at the time of vendoring (May 2026).
"""

import hashlib
import sys
import urllib.request
from pathlib import Path

VENDOR_DIR = Path(__file__).parent / "static" / "vendor"

LIBRARIES = [
    {
        "filename": "chart.umd.min.js",
        "url": "https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js",
        "version": "4.4.0",
        "library": "Chart.js",
    },
    {
        "filename": "chartjs-adapter-date-fns.bundle.min.js",
        "url": "https://cdn.jsdelivr.net/npm/chartjs-adapter-date-fns@3.0.0/dist/chartjs-adapter-date-fns.bundle.min.js",
        "version": "3.0.0",
        "library": "chartjs-adapter-date-fns",
    },
    {
        "filename": "socket.io.min.js",
        "url": "https://cdn.socket.io/4.5.4/socket.io.min.js",
        "version": "4.5.4",
        "library": "Socket.IO Client",
    },
]

# SHA-256 hashes recorded at time of first vendoring (2026-05-21).
# Update this dict whenever you upgrade a library version, then re-commit.
# To re-record after an upgrade: python3 vendor_libs.py --record
KNOWN_HASHES: dict[str, str] = {
    "chart.umd.min.js": "0e2326c6868072bec1592760c6729043caeea2960a2b46cee6a2192aac6abff0",
    "chartjs-adapter-date-fns.bundle.min.js": "ea7ab30d26c38dcf1f2d26bb43e73a94537b58f1906f55e1a546dd09321b5615",
    "socket.io.min.js": "18a36a927dac54650b18b903f8f8778219e02e13946e581d9b3e1e4995f7435b",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def download(lib: dict, record: bool) -> bool:
    dest = VENDOR_DIR / lib["filename"]
    print(f"\n[{lib['library']} {lib['version']}]")
    print(f"  URL : {lib['url']}")
    print(f"  Dest: {dest}")

    print("  Downloading...", end=" ", flush=True)
    try:
        urllib.request.urlretrieve(lib["url"], dest)
    except Exception as e:
        print(f"FAILED\n  Error: {e}")
        return False
    print("OK")

    digest = sha256_file(dest)
    print(f"  SHA-256: {digest}")

    if record:
        KNOWN_HASHES[lib["filename"]] = digest
        print("  (hash recorded)")
        return True

    expected = KNOWN_HASHES.get(lib["filename"])
    if not expected:
        print("  WARNING: No expected hash on record. Run with --record on first use.")
        return True
    if digest != expected:
        print(f"  HASH MISMATCH!")
        print(f"  Expected : {expected}")
        print(f"  Got      : {digest}")
        dest.unlink(missing_ok=True)
        return False

    print("  Hash verified OK")
    return True


def main():
    record = "--record" in sys.argv
    if record:
        print("Running in --record mode: hashes will be printed but NOT enforced.")
        print("After this run, copy the printed hashes into KNOWN_HASHES in this script.")

    VENDOR_DIR.mkdir(parents=True, exist_ok=True)

    results = []
    recorded: list[str] = []
    for lib in LIBRARIES:
        ok = download(lib, record)
        results.append((lib["filename"], ok))
        if record and ok:
            recorded.append(f'    "{lib["filename"]}": "{KNOWN_HASHES.get(lib["filename"], "?")}",')

    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    all_ok = True
    for filename, ok in results:
        status = "OK" if ok else "FAILED"
        print(f"  {status:6}  {filename}")
        if not ok:
            all_ok = False

    if record and recorded:
        print("\nCopy the following into the KNOWN_HASHES dict in this script:")
        print("{")
        for line in recorded:
            print(line)
        print("}")

    if all_ok:
        print("\nAll libraries downloaded successfully.")
        print("static/vendor/ is ready — no CDN dependency at runtime.")
    else:
        print("\nOne or more downloads FAILED. Do not deploy.")
        sys.exit(1)


if __name__ == "__main__":
    main()
