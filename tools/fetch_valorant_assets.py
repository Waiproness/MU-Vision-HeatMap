"""Download validated minimap, portrait and killfeed PNGs from VALORANT-API."""
import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

import cv2
import numpy as np
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ASSETS = Path(__file__).resolve().parents[1] / "assets"
SOURCES = (
    ("agents", "agents?isPlayableCharacter=true", "displayIcon"),
    ("minimaps", "maps", "displayIcon"),
    ("weapons", "weapons", "killStreamIcon"),
)


def fetch(url: str) -> requests.Response:
    """Retry transient network and rate-limit failures."""
    with requests.Session() as session:
        retries = Retry(total=3, backoff_factor=.6, status_forcelist=(429, 500, 502, 503, 504))
        session.mount("https://", HTTPAdapter(max_retries=retries))
        response = session.get(url, timeout=(8, 30))
        response.raise_for_status()
        return response


def download(job: tuple[Path, str]) -> bool:
    """Replace a file only after decoding the complete PNG."""
    path, url = job
    try:
        data = fetch(url).content
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Expected PNG")
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
        if image is None:
            raise ValueError("Unreadable PNG")
        if path.parent.name == "agents" and (
            image.ndim != 3 or image.shape[2] != 4 or not image[:, :, 3].any()
        ):
            raise ValueError("Missing agent alpha channel or empty icon")
        with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            draft = Path(temp.name)
        try:
            draft.write_bytes(data)
            draft.replace(path)
        finally:
            draft.unlink(missing_ok=True)
        return True
    except (requests.RequestException, ValueError, OSError, cv2.error) as exc:
        print(f"Failed {path.name}: {exc}")
        return False


def main() -> None:
    """Skip existing assets by default and report incomplete downloads."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true")
    args = parser.parse_args()
    failures = 0
    for folder, endpoint, field in SOURCES:
        target = ASSETS / folder
        target.mkdir(parents=True, exist_ok=True)
        try:
            rows = fetch("https://valorant-api.com/v1/" + endpoint).json()["data"]
            if not isinstance(rows, list) or not rows:
                raise ValueError("Missing asset list")
        except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
            print(f"Failed {folder}: {exc}")
            failures += 1
            continue
        jobs = []
        skipped = 0
        for row in rows:
            url = row.get(field)
            if not url:
                continue
            name = re.sub("[^a-z0-9]", "", row["displayName"].lower())
            if not name or not url.startswith("https://media.valorant-api.com/"):
                print(f"Invalid asset for {row['displayName']}")
                failures += 1
                continue
            path = target / f"{name}.png"
            if path.is_file() and not args.overwrite:
                skipped += 1
            else:
                jobs.append((path, url))
        with ThreadPoolExecutor(max_workers=5) as pool:
            saved = sum(pool.map(download, jobs))
        failures += len(jobs) - saved
        print(f"{folder}: {saved} saved, {skipped} existing, {len(jobs)-saved} failed")
    if failures:
        raise SystemExit(f"{failures} failures. Rerun to retry missing files.")


if __name__ == "__main__":
    main()
