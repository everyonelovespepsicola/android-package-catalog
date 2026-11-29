"""
ADB & Scrcpy Tools Manifest Sync
Fetches the latest scrcpy and ADB platform-tools URLs from:
  - GitHub Releases API (Genymobile/scrcpy)
  - Google Android Repository (platform-tools-latest-windows.zip)
  - WinGet manifests (microsoft/winget-pkgs)
  - Chocolatey Community Repository (community.chocolatey.org)
and writes tools.json and tools.min.json.
"""

import json
import os
import re
import urllib.request
from datetime import datetime, timezone

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_JSON = os.path.join(ROOT_DIR, "tools.json")
OUTPUT_MIN_JSON = os.path.join(ROOT_DIR, "tools.min.json")

SCRCPY_LATEST_API = "https://api.github.com/repos/Genymobile/scrcpy/releases/latest"
DEFAULT_SCRCPY_VERSION = "v5.0.1"
DEFAULT_SCRCPY_URL = "https://github.com/Genymobile/scrcpy/releases/download/v5.0.1/scrcpy-win64-v5.0.1.zip"
ADB_WINDOWS_URL = "https://dl.google.com/android/repository/platform-tools-latest-windows.zip"


def _http_get_text(url: str, headers: dict | None = None, timeout: int = 20) -> str:
    req_headers = {"User-Agent": "Android-Package-Catalog-Tools-Sync/1.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_latest_scrcpy() -> dict:
    try:
        data = json.loads(
            _http_get_text(SCRCPY_LATEST_API, {"Accept": "application/vnd.github+json"})
        )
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


def fetch_winget_manifest(pkg_path: str) -> dict | None:
    """Fetches the latest version & x64 InstallerUrl from microsoft/winget-pkgs."""
    try:
        api_url = f"https://api.github.com/repos/microsoft/winget-pkgs/contents/{pkg_path}"
        entries = json.loads(
            _http_get_text(api_url, {"Accept": "application/vnd.github+json"})
        )
        versions = [e["name"] for e in entries if e.get("type") == "dir"]
        if not versions:
            return None
        latest_ver = sorted(
            versions,
            key=lambda v: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", v)],
        )[-1]

        ver_entries = json.loads(
            _http_get_text(
                f"{api_url}/{latest_ver}", {"Accept": "application/vnd.github+json"}
            )
        )
        installer_file = next(
            (e for e in ver_entries if e.get("name", "").endswith(".installer.yaml")),
            None,
        )
        if not installer_file or not installer_file.get("download_url"):
            return {"version": latest_ver}

        yaml_text = _http_get_text(installer_file["download_url"])
        url_match = re.search(r"InstallerUrl:\s*(https?://[^\s]+)", yaml_text)
        sha_match = re.search(r"InstallerSha256:\s*([A-Fa-f0-9]{64})", yaml_text)
        result = {"version": latest_ver}
        if url_match:
            result["url"] = url_match.group(1).strip()
        if sha_match:
            result["sha256"] = sha_match.group(1).strip().upper()
        return result
    except Exception as e:
        print(f"[!] WinGet manifest lookup failed for {pkg_path}: {e}")
        return None


def fetch_choco_package(pkg_id: str) -> dict | None:
    """Fetches the latest version & nupkg download URL from Chocolatey OData API."""
    try:
        url = (
            f"https://community.chocolatey.org/api/v2/Packages()"
            f"?$filter=Id%20eq%20'{pkg_id}'%20and%20IsLatestVersion&$format=json"
        )
        data = json.loads(_http_get_text(url))
        results = data.get("d", {}).get("results", [])
        if not results:
            return None
        entry = results[0]
        return {
            "version": entry.get("Version", ""),
            "nupkg_url": f"https://community.chocolatey.org/api/v2/package/{pkg_id}/{entry.get('Version', '')}",
        }
    except Exception as e:
        print(f"[!] Chocolatey lookup failed for {pkg_id}: {e}")
        return None


def sync_tools():
    scrcpy_info = fetch_latest_scrcpy()
    scrcpy_winget = fetch_winget_manifest("manifests/g/Genymobile/scrcpy")
    scrcpy_choco = fetch_choco_package("scrcpy")

    adb_winget = fetch_winget_manifest("manifests/g/Google/PlatformTools")
    adb_choco = fetch_choco_package("adb")

    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "scrcpy": {
            **scrcpy_info,
            **({"winget": scrcpy_winget} if scrcpy_winget else {}),
            **({"choco": scrcpy_choco} if scrcpy_choco else {}),
        },
        "adb": {
            "version": (adb_winget or {}).get("version") or "latest",
            "url": ADB_WINDOWS_URL,
            **({"winget": adb_winget} if adb_winget else {}),
            **({"choco": adb_choco} if adb_choco else {}),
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
