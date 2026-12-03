"""Check release tag eligibility and publish verified assets without overwriting them."""

import argparse
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import NotRequired, TypedDict, cast

from scripts.windows_bundle import CHECKSUM_NAME, ZIP_NAME, available_digest, sha256

POLL_ATTEMPTS = 10
POLL_DELAY_SECONDS = 2.0


class Asset(TypedDict):
    name: str
    state: str
    digest: str | None


class Release(TypedDict):
    tag_name: str
    draft: bool
    assets: list[Asset]
    id: NotRequired[int]


def is_eligible(tag: str, revision: str, repo: Path = Path(".")) -> bool:
    if not re.fullmatch(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", tag):
        return False
    git = ["git", "-C", str(repo)]
    tagged = subprocess.check_output(
        [*git, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}"], text=True
    ).strip()
    expected = subprocess.check_output(
        [*git, "rev-parse", "--verify", "--end-of-options", f"{revision}^{{commit}}"],
        text=True,
    ).strip()
    if tagged != expected:
        raise RuntimeError(
            f"The tag revision for {tag} differs from the workflow revision"
        )
    ancestor = subprocess.run(
        [*git, "merge-base", "--is-ancestor", tagged, "refs/remotes/origin/main"],
        check=False,
    )
    if ancestor.returncode not in (0, 1):
        ancestor.check_returncode()
    return ancestor.returncode == 0


def github(repo: str, *args: str) -> str:
    return subprocess.check_output(
        ["gh", *args], env=os.environ | {"GH_REPO": repo}, text=True, encoding="utf-8"
    )


def list_releases(repo: str) -> list[Release]:
    payload: object = json.loads(
        github(
            repo, "api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"
        )
    )
    if not isinstance(payload, list):
        raise TypeError("Unexpected GitHub releases response")
    releases: list[Release] = []
    for item in payload:
        if isinstance(item, list):
            for release in item:
                if isinstance(release, dict):
                    releases.append(cast(Release, release))
        elif isinstance(item, dict):
            releases.append(cast(Release, item))
    return releases


def find_release(repo: str, tag: str) -> Release | None:
    return next(
        (release for release in list_releases(repo) if release["tag_name"] == tag),
        None,
    )


def fetch_release_by_id(repo: str, release_id: int) -> Release | None:
    try:
        payload: object = json.loads(
            github(repo, "api", f"repos/{repo}/releases/{release_id}")
        )
    except subprocess.CalledProcessError:
        return None
    if not isinstance(payload, dict):
        return None
    return cast(Release, payload)


def find_release_via_view(repo: str, tag: str) -> Release | None:
    try:
        payload: object = json.loads(
            github(repo, "release", "view", tag, "--json", "databaseId")
        )
    except subprocess.CalledProcessError:
        return None
    if not isinstance(payload, dict):
        return None
    release_id = payload.get("databaseId")
    if not isinstance(release_id, int) or isinstance(release_id, bool):
        return None
    return fetch_release_by_id(repo, release_id)


def wait_for_release(repo: str, tag: str) -> Release:
    seen: list[Release] = []
    for attempt in range(1, POLL_ATTEMPTS + 1):
        seen = list_releases(repo)
        release = next((item for item in seen if item["tag_name"] == tag), None)
        if release is not None:
            return release
        if attempt > 1:
            release = find_release_via_view(repo, tag)
            if release is not None:
                print(
                    f"Located draft release {tag} via release view"
                    f" (id={release.get('id')})"
                )
                return release
        if attempt < POLL_ATTEMPTS:
            time.sleep(POLL_DELAY_SECONDS)
    summary = ", ".join(
        f"{item.get('tag_name')!r}(draft={item.get('draft')})" for item in seen[:10]
    )
    raise RuntimeError(
        f"The draft release for {tag} is missing after {POLL_ATTEMPTS} attempts"
        f" (listed {len(seen)} releases: [{summary}])"
    )


def missing_assets(release: Release, expected: dict[str, str]) -> list[str]:
    existing = {asset["name"]: asset for asset in release["assets"]}
    missing = []
    for name, digest in expected.items():
        asset = existing.get(name)
        if asset is None:
            missing.append(name)
        elif asset["state"] != "uploaded" or asset.get("digest") != f"sha256:{digest}":
            raise RuntimeError(
                f"Existing asset {name} has a different SHA-256 or is incomplete"
            )
    return missing


def assets_ready(release: Release, expected: dict[str, str]) -> bool:
    existing = {asset["name"]: asset for asset in release["assets"]}
    for name, digest in expected.items():
        asset = existing.get(name)
        if asset is None:
            return False
        actual_digest = asset.get("digest")
        if asset["state"] == "uploaded" and actual_digest is not None:
            if actual_digest != f"sha256:{digest}":
                raise RuntimeError(
                    f"Existing asset {name} has a different SHA-256 or is incomplete"
                )
        else:
            return False
    return True


def wait_for_assets(
    repo: str,
    tag: str,
    expected: dict[str, str],
    release_id: int | None = None,
) -> Release:
    last_release: Release | None = None
    for attempt in range(1, POLL_ATTEMPTS + 1):
        release = find_release(repo, tag)
        if release is None and release_id is not None:
            release = fetch_release_by_id(repo, release_id)
        if release is not None:
            last_release = release
            if assets_ready(release, expected):
                return release
        if attempt < POLL_ATTEMPTS:
            time.sleep(POLL_DELAY_SECONDS)
    if last_release is None:
        details = "release not found"
    else:
        details = ", ".join(
            f"{asset['name']}:{asset['state']}:{asset.get('digest')}"
            for asset in last_release["assets"]
        )
    raise RuntimeError(
        f"The uploaded files for {tag} could not be verified ({details})"
    )


def publish(repo: str, tag: str, directory: Path) -> None:
    archive = directory / ZIP_NAME
    manifest = directory / CHECKSUM_NAME
    expected = {
        ZIP_NAME: available_digest(archive, manifest),
        CHECKSUM_NAME: sha256(manifest),
    }

    release = find_release(repo, tag)
    if release is None:
        github(
            repo,
            "release",
            "create",
            tag,
            "--verify-tag",
            "--draft",
            "--title",
            tag,
            "--generate-notes",
        )
        release = wait_for_release(repo, tag)

    missing = missing_assets(release, expected)
    if not release["draft"]:
        if missing:
            raise RuntimeError(
                f"Published release {tag} is missing {', '.join(missing)}"
            )
        print(f"Release {tag} already contains the verified ZIP and checksum")
        return

    if missing:
        github(
            repo, "release", "upload", tag, *(str(directory / name) for name in missing)
        )
        wait_for_assets(repo, tag, expected, release.get("id"))

    github(repo, "release", "edit", tag, "--verify-tag", "--draft=false")
    print(f"Published Windows release {tag}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--publish-from", type=Path)
    args = parser.parse_args()
    eligible = is_eligible(args.tag, args.revision)
    if args.publish_from is None:
        print("true" if eligible else "false")
    elif eligible:
        publish(os.environ["GITHUB_REPOSITORY"], args.tag, args.publish_from)
    else:
        parser.error(f"Tag {args.tag} is ineligible for publication")


if __name__ == "__main__":
    main()
