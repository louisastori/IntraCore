import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts.windows_bundle import available_digest, check_bundle, write_checksum


class WindowsBundleTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.archive = self.root / "IntraCore-Windows-x64.zip"

    def test_checksum_rejects_modified_archive(self) -> None:
        self.archive.write_bytes(b"first build")
        manifest = write_checksum(self.archive)
        self.assertEqual(len(available_digest(self.archive, manifest)), 64)
        self.archive.write_bytes(b"different build")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            available_digest(self.archive, manifest)

    def test_missing_demo_is_rejected(self) -> None:
        with ZipFile(self.archive, "w") as archive:
            archive.writestr("IntraCore.exe", b"desktop")
            archive.writestr("backend/IntraCoreBackend.exe", b"backend")
        with self.assertRaisesRegex(RuntimeError, "warehouse-snapshot-v1.json"):
            check_bundle(self.archive)

    def test_broken_backend_is_rejected(self) -> None:
        with ZipFile(self.archive, "w") as archive:
            archive.writestr("IntraCore.exe", b"desktop")
            archive.writestr("backend/IntraCoreBackend.exe", b"backend")
            archive.writestr("backend/warehouse-snapshot-v1.json", '{"sites": []}')
        with self.assertRaisesRegex(RuntimeError, "IntraCoreBackend.exe"):
            check_bundle(self.archive)

    @unittest.skipUnless(
        os.environ.get("INTRACORE_TEST_ZIP"), "Windows package unavailable"
    )
    def test_bundled_backend_starts_with_demo(self) -> None:
        check_bundle(Path(os.environ["INTRACORE_TEST_ZIP"]))
