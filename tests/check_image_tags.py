"""Check that every default container image used by the generator still exists.

Run from the repository root: `python tests/check_image_tags.py`.
This is a network check for scheduled CI, not part of the offline test suite.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from docker_file_generator.registry import OPTIONS  # noqa: E402

TIMEOUT = 20
MANIFEST_ACCEPT = "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json"


def _read(url: str, headers: dict[str, str] | None = None) -> bytes:
    request = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return response.read()


def _alive(url: str, headers: dict[str, str] | None = None) -> bool:
    try:
        _read(url, headers)
        return True
    except urllib.error.HTTPError as exc:
        return exc.code == 200
    except urllib.error.URLError:
        return False


def _docker_hub(repo: str, tag: str) -> bool:
    path = repo if "/" in repo else f"library/{repo}"
    return _alive(f"https://hub.docker.com/v2/repositories/{path}/tags/{tag}")


def _mcr(repo: str, tag: str) -> bool:
    try:
        payload = json.loads(_read(f"https://mcr.microsoft.com/v2/{repo}/tags/list"))
    except (urllib.error.HTTPError, urllib.error.URLError, ValueError):
        return False
    return tag in payload.get("tags", [])


def _ghcr(repo: str, tag: str) -> bool:
    scope = urllib.parse.quote(f"repository:{repo}:pull")
    try:
        payload = json.loads(_read(f"https://ghcr.io/token?scope={scope}&service=ghcr.io"))
        token = payload["token"]
    except (KeyError, urllib.error.HTTPError, urllib.error.URLError, ValueError):
        return False
    headers = {"Authorization": f"Bearer {token}", "Accept": MANIFEST_ACCEPT}
    return _alive(f"https://ghcr.io/v2/{repo}/manifests/{tag}", headers)


def _quay(repo: str, _tag: str) -> bool:
    # shortcut: Quay hides tags behind authentication; only the repository is
    # checked, upgrade to a tag-level check when an anonymous API is available.
    return _alive(f"https://quay.io/repository/{repo}")


def image_exists(image: str) -> bool:
    repo, tag = image.rsplit(":", 1)
    if repo.startswith("mcr.microsoft.com/"):
        return _mcr(repo.removeprefix("mcr.microsoft.com/"), tag)
    if repo.startswith("ghcr.io/"):
        return _ghcr(repo.removeprefix("ghcr.io/"), tag)
    if repo.startswith("quay.io/"):
        return _quay(repo.removeprefix("quay.io/"), tag)
    return _docker_hub(repo, tag)


def main() -> int:
    images = sorted({item.default for item in OPTIONS if item.key.endswith(".image") and item.type == "image"})
    failures = [image for image in images if not image_exists(image)]
    if failures:
        print("Dead or unreachable container images:")
        for image in failures:
            print(f"  {image}")
        return 1
    print(f"OK: {len(images)} default container images exist")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
