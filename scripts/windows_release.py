"""Check release tag eligibility and publish verified assets without overwriting them."""

import argparse
import json
import os
import re
import subprocess
from pathlib import Path
from typing import TypedDict

from scripts.windows_bundle import CHECKSUM_NAME, ZIP_NAME, available_digest, sha256


class Asset(TypedDict):
    name: str
    state: str
    digest: str | None


class Release(TypedDict):
    tag_name: str
    draft: bool
    assets: list[Asset]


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


def find_release(repo: str, tag: str) -> Release | None:
    pages: list[list[Release]] = json.loads(
        github(
            repo, "api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"
        )
    )
    return next(
        (release for page in pages for release in page if release["tag_name"] == tag),
        None,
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
        release = find_release(repo, tag)
        if release is None:
            raise RuntimeError(f"The draft release for {tag} is missing")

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
        release = find_release(repo, tag)
        if release is None or missing_assets(release, expected):
            raise RuntimeError(f"The uploaded files for {tag} could not be verified")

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
