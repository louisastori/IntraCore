import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from scripts.windows_bundle import ZIP_NAME, sha256, write_checksum
from scripts.windows_release import is_eligible, publish


class ReleaseTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.zip = self.root / ZIP_NAME
        self.zip.write_bytes(b"checked Windows build")
        self.manifest = write_checksum(self.zip)
        self.repo = "example/intracore"
        self.tag = "v0.2.0"

    def git(self, *args: str) -> str:
        return subprocess.check_output(
            ["git", "-C", str(self.root), *args], text=True
        ).strip()

    def test_only_a_stable_tag_on_main_is_eligible(self) -> None:
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "IntraCore test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("commit", "-q", "--allow-empty", "-m", "Release candidate")
        candidate = self.git("rev-parse", "HEAD")
        self.git("tag", "-am", "Stable version", self.tag)
        self.git("commit", "-q", "--allow-empty", "-m", "New work")
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("commit", "-q", "--allow-empty", "-m", "Unmerged work")
        unmerged = self.git("rev-parse", "HEAD")
        self.git("tag", "v0.3.0")
        self.assertTrue(is_eligible(self.tag, candidate, self.root))
        self.assertFalse(is_eligible("v0.3.0", unmerged, self.root))
        self.assertFalse(is_eligible("v0.2.0-rc.1", candidate, self.root))
        with self.assertRaisesRegex(RuntimeError, "tag revision"):
            is_eligible(self.tag, unmerged, self.root)

    def asset(self, path: Path) -> dict[str, str]:
        return {
            "name": path.name,
            "state": "uploaded",
            "digest": f"sha256:{sha256(path)}",
        }

    def listing(self, draft: bool, assets: list[dict[str, str]]) -> str:
        return json.dumps([[{"tag_name": self.tag, "draft": draft, "assets": assets}]])

    @patch("scripts.windows_release.github")
    def test_create_draft_upload_and_publish_checked_files(
        self, github: MagicMock
    ) -> None:
        github.side_effect = [
            "[[]]",
            "",
            self.listing(True, []),
            "",
            self.listing(True, [self.asset(self.zip), self.asset(self.manifest)]),
            "",
        ]
        publish(self.repo, self.tag, self.root)
        self.assertEqual(
            github.call_args_list[1].args[1:4], ("release", "create", self.tag)
        )
        self.assertIn("--verify-tag", github.call_args_list[1].args)
        self.assertEqual(
            github.call_args_list[3].args[1:4], ("release", "upload", self.tag)
        )
        self.assertIn("--draft=false", github.call_args_list[-1].args)

    @patch("scripts.windows_release.github")
    def test_resume_draft_uploads_only_missing_file(self, github: MagicMock) -> None:
        github.side_effect = [
            self.listing(True, [self.asset(self.zip)]),
            "",
            self.listing(True, [self.asset(self.zip), self.asset(self.manifest)]),
            "",
        ]
        publish(self.repo, self.tag, self.root)
        self.assertEqual(
            github.call_args_list[1].args,
            (self.repo, "release", "upload", self.tag, str(self.manifest)),
        )

    @patch("scripts.windows_release.github")
    def test_completed_release_reports_success_without_mutations(
        self, github: MagicMock
    ) -> None:
        github.return_value = self.listing(
            False, [self.asset(self.zip), self.asset(self.manifest)]
        )
        publish(self.repo, self.tag, self.root)
        self.assertEqual(github.call_count, 1)

    @patch("scripts.windows_release.github")
    def test_conflicting_release_assets_are_preserved(self, github: MagicMock) -> None:
        asset = self.asset(self.zip) | {"digest": "sha256:different"}
        github.return_value = self.listing(False, [asset])
        with self.assertRaisesRegex(RuntimeError, "different SHA-256"):
            publish(self.repo, self.tag, self.root)
        self.assertEqual(github.call_count, 1)

    @patch("scripts.windows_release.time.sleep")
    @patch("scripts.windows_release.github")
    def test_waits_for_draft_and_uploaded_assets_after_api_lag(
        self, github: MagicMock, sleep: MagicMock
    ) -> None:
        github.side_effect = [
            "[[]]",
            "",
            "[[]]",
            self.listing(True, []),
            "",
            self.listing(True, [self.asset(self.zip)]),
            self.listing(True, [self.asset(self.zip), self.asset(self.manifest)]),
            "",
        ]
        publish(self.repo, self.tag, self.root)
        self.assertEqual(sleep.call_count, 2)
        self.assertIn("--draft=false", github.call_args_list[-1].args)

    @patch("scripts.windows_release.time.sleep")
    @patch("scripts.windows_release.github")
    def test_falls_back_to_release_view_when_listing_omits_draft(
        self, github: MagicMock, sleep: MagicMock
    ) -> None:
        draft_without_assets = json.dumps(
            {"id": 42, "tag_name": self.tag, "draft": True, "assets": []}
        )
        draft_with_assets = json.dumps(
            {
                "id": 42,
                "tag_name": self.tag,
                "draft": True,
                "assets": [self.asset(self.zip), self.asset(self.manifest)],
            }
        )
        github.side_effect = [
            "[[]]",
            "",
            "[[]]",
            "[[]]",
            json.dumps({"databaseId": 42}),
            draft_without_assets,
            "",
            "[[]]",
            draft_with_assets,
            "",
        ]
        publish(self.repo, self.tag, self.root)
        self.assertEqual(sleep.call_count, 1)
        self.assertEqual(
            github.call_args_list[4].args,
            (self.repo, "release", "view", self.tag, "--json", "databaseId"),
        )
        self.assertEqual(
            github.call_args_list[5].args,
            (self.repo, "api", f"repos/{self.repo}/releases/42"),
        )
        self.assertIn("--draft=false", github.call_args_list[-1].args)

    @patch("scripts.windows_release.time.sleep")
    @patch("scripts.windows_release.github")
    def test_fails_fast_when_uploaded_asset_digest_conflicts(
        self, github: MagicMock, sleep: MagicMock
    ) -> None:
        wrong_asset = self.asset(self.zip) | {"digest": "sha256:different"}
        github.side_effect = [
            "[[]]",
            "",
            self.listing(True, []),
            "",
            self.listing(True, [wrong_asset, self.asset(self.manifest)]),
        ]
        with self.assertRaisesRegex(RuntimeError, "different SHA-256"):
            publish(self.repo, self.tag, self.root)
        self.assertEqual(sleep.call_count, 0)

    @patch("scripts.windows_release.POLL_ATTEMPTS", 2)
    @patch("scripts.windows_release.time.sleep")
    @patch("scripts.windows_release.github")
    def test_reports_diagnostics_when_draft_never_appears(
        self, github: MagicMock, sleep: MagicMock
    ) -> None:
        github.side_effect = [
            "[[]]",
            "",
            "[[]]",
            "[[]]",
            subprocess.CalledProcessError(1, ["gh", "release", "view"]),
        ]
        with self.assertRaisesRegex(
            RuntimeError, "draft release for v0.2.0 is missing"
        ):
            publish(self.repo, self.tag, self.root)
        self.assertEqual(sleep.call_count, 1)
