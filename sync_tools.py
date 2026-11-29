"""
ADB & Scrcpy Tools Manifest Sync
Fetches the latest scrcpy-win64 release from GitHub API and records
the official Google Android platform-tools Windows ZIP URL, writing
tools.json and tools.min.json.
"""

import json
import os
import urllib.request
from datetime import datetime, timezone

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_JSON = os.path.join(ROOT_DIR, "tools.json")
OUTPUT_MIN_JSON = os.path.join(ROOT_DIR, "tools.min.json")

SCRCPY_LATEST_API = "https://api.github.com/repos/Genymobile/scrcpy/releases/latest"
DEFAULT_SCRCPY_VERSION = "v5.0.1"
DEFAULT_SCRCPY_URL = "https://github.com/Genymobile/scrcpy/releases/download/v5.0.1/scrcpy-win64-v5.0.1.zip"
ADB_WINDOWS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


def fetch_latest_scrcpy() -> dict:
    try:
        req = urllib.request.Request(
            SCRCPY_LATEST_API,
            headers={
                "User-Agent": "Android-Package-Catalog-Tools-Sync/1.0",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        version = data.get("tag_name", DEFAULT_SCRCPY_VERSION)
        for asset in data.get("assets", []):
            name = asset.get("name", "")
            if name.startswith("scrcpy-win64-") and name.endswith(".zip"):
                return {
                    "version": version,
                    "url": asset.get("browser_download_url", DEFAULT_SCRCPY_URL),
                }
    except Exception as e:
        print(f"[!] Could not fetch latest scrcpy release: {e}")

    return {"version": DEFAULT_SCRCPY_VERSION, "url": DEFAULT_SCRCPY_URL}


def sync_tools():
    scrcpy_info = fetch_latest_scrcpy()
    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scrcpy": scrcpy_info,
        "adb": {
            "version": "latest",
            "url": ADB_WINDOWS_URL,
        },
    }

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    with open(OUTPUT_MIN_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)

    print(f"[+] Wrote tools manifest (scrcpy {scrcpy_info['version']}) to:")
    print(f"    - {OUTPUT_JSON}")
    print(f"    - {OUTPUT_MIN_JSON}")


if __name__ == "__main__":
    sync_tools()
