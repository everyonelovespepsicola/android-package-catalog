"""
F-Droid & IzzyOnDroid Store Mirror Sync
Fetches official mirror URLs from upstream F-Droid and IzzyOnDroid sources
and writes store_urls.json and store_urls.min.json.
"""

import json
import os
import re
import urllib.request
from datetime import datetime, timezone

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_JSON = os.path.join(ROOT_DIR, "store_urls.json")
OUTPUT_MIN_JSON = os.path.join(ROOT_DIR, "store_urls.min.json")

FDROID_MIRRORS_YML = "https://gitlab.com/fdroid/fdroid-website/-/raw/master/_data/mirrors.yml"
FDROID_DEFAULT_REPOS_XML = "https://raw.githubusercontent.com/f-droid/fdroidclient/master/app/src/main/res/values/default_repos.xml"
IZZY_INDEX_V2_URL = "https://apt.izzysoft.de/fdroid/repo/index-v2.json"

DEFAULT_FDROID_PRIMARY = "https://f-droid.org/repo"
DEFAULT_FDROID_MIRRORS = [
    "https://f-droid.org/repo",
    "https://plug-mirror.rcac.purdue.edu/fdroid/repo",
    "https://ftp.fau.de/fdroid/repo",
    "https://mirror.cyberbits.eu/fdroid/repo",
    "https://mirrors.tuna.tsinghua.edu.cn/fdroid/repo",
]

DEFAULT_IZZY_PRIMARY = "https://apt.izzysoft.de/fdroid/repo"
DEFAULT_IZZY_MIRRORS = [
    "https://apt.izzysoft.de/fdroid/repo",
]


def fetch_text(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Android-Package-Catalog-Mirror-Sync/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_fdroid_mirrors() -> list[str]:
    mirrors = []
    # 1. Try official F-Droid website mirrors.yml
    try:
        yml = fetch_text(FDROID_MIRRORS_YML)
        for match in re.finditer(r"url:\s*(https?://[^\s'\"]+)", yml):
            url = match.group(1).rstrip("/")
            if not url.endswith("/repo"):
                url = f"{url}/repo"
            if url not in mirrors:
                mirrors.append(url)
    except Exception as e:
        print(f"[!] Could not fetch F-Droid mirrors.yml: {e}")

    # 2. Try fdroidclient default_repos.xml on GitHub
    try:
        xml = fetch_text(FDROID_DEFAULT_REPOS_XML)
        for match in re.finditer(r"(https?://[^\s<\"']+/fdroid/repo)", xml):
            url = match.group(1).rstrip("/")
            if url not in mirrors:
                mirrors.append(url)
    except Exception as e:
        print(f"[!] Could not fetch F-Droid default_repos.xml: {e}")

    if not mirrors:
        return list(DEFAULT_FDROID_MIRRORS)
    if DEFAULT_FDROID_PRIMARY not in mirrors:
        mirrors.insert(0, DEFAULT_FDROID_PRIMARY)
    return mirrors


def fetch_izzy_mirrors() -> list[str]:
    mirrors = [DEFAULT_IZZY_PRIMARY]
    try:
        raw = fetch_text(IZZY_INDEX_V2_URL, timeout=30)
        data = json.loads(raw)
        repo_mirrors = data.get("repo", {}).get("mirrors", [])
        for m in repo_mirrors:
            url = (m.get("url") if isinstance(m, dict) else str(m)).rstrip("/")
            if url and url not in mirrors:
                mirrors.append(url)
    except Exception as e:
        print(f"[!] Could not fetch IzzyOnDroid index-v2.json: {e}")
    return mirrors


def sync_mirrors():
    fdroid_mirrors = fetch_fdroid_mirrors()
    izzy_mirrors = fetch_izzy_mirrors()

    payload = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fdroid": {
            "primary": DEFAULT_FDROID_PRIMARY,
            "mirrors": fdroid_mirrors,
        },
        "izzyondroid": {
            "primary": DEFAULT_IZZY_PRIMARY,
            "mirrors": izzy_mirrors,
        },
    }

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    with open(OUTPUT_MIN_JSON, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)

    print(f"[+] Wrote F-Droid ({len(fdroid_mirrors)} mirrors) & IzzyOnDroid ({len(izzy_mirrors)} mirrors) to:")
    print(f"    - {OUTPUT_JSON}")
    print(f"    - {OUTPUT_MIN_JSON}")


if __name__ == "__main__":
    sync_mirrors()
