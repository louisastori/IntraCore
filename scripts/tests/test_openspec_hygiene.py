import tempfile
import unittest
from pathlib import Path

from scripts.openspec_hygiene import check_openspec_hygiene, main


class OpenSpecHygieneTests(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.openspec = Path(scratch.name) / "openspec"
        (self.openspec / "specs").mkdir(parents=True)
        (self.openspec / "changes" / "archive").mkdir(parents=True)

    def write_baseline_spec(self, capability: str, content: str) -> None:
        path = self.openspec / "specs" / capability / "spec.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    def write_change(
        self,
        name: str,
        *,
        tasks: str,
        capabilities: list[str],
        archived: bool = False,
    ) -> None:
        base = self.openspec / "changes"
        if archived:
            base = base / "archive"
        change_dir = base / name
        change_dir.mkdir(parents=True, exist_ok=True)
        (change_dir / ".openspec.yaml").write_text(
            "schema: spec-driven\ncreated: 2026-12-03\n",
            encoding="utf-8",
        )
        (change_dir / "tasks.md").write_text(tasks, encoding="utf-8")
        for capability in capabilities:
            delta_path = change_dir / "specs" / capability / "spec.md"
            delta_path.parent.mkdir(parents=True, exist_ok=True)
            delta_path.write_text(
                "## ADDED Requirements\n\n### Requirement: Demo\nThe system SHALL work.\n",
                encoding="utf-8",
            )

    def test_clean_tree_with_one_in_progress_and_one_proposed_change_passes(
        self,
    ) -> None:
        self.write_baseline_spec(
            "warehouse-layout",
            "# warehouse-layout Specification\n\n## Purpose\nLayout.\n\n## Requirements\n",
        )
        self.write_change(
            "2026-12-03-old-layout",
            tasks="- [x] 1.1 Done\n",
            capabilities=["warehouse-layout"],
            archived=True,
        )
        self.write_change(
            "active-layout",
            tasks="- [x] 1.1 Tests\n- [ ] 1.2 Impl\n",
            capabilities=["warehouse-layout"],
        )
        self.write_change(
            "next-fleet",
            tasks="- [ ] 1.1 Tests\n- [ ] 1.2 Impl\n",
            capabilities=["fleet-supervision"],
        )

        report = check_openspec_hygiene(self.openspec)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.baseline_spec_count, 1)
        self.assertEqual(len(report.active_changes), 2)

    def test_detects_stray_delta_header_in_baseline_spec(self) -> None:
        self.write_baseline_spec(
            "fleet-supervision",
            "# fleet-supervision Specification\n\n## Purpose\nFleet.\n\n## ADDED Requirements\n",
        )

        report = check_openspec_hygiene(self.openspec)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("fleet-supervision", report.errors[0])
        self.assertIn("ADDED Requirements", report.errors[0])

    def test_detects_overlapping_capabilities_across_active_changes(self) -> None:
        self.write_change(
            "change-a",
            tasks="- [ ] 1.1 Task\n",
            capabilities=["fleet-supervision", "nested/capability"],
        )
        self.write_change(
            "change-b",
            tasks="- [ ] 1.1 Task\n",
            capabilities=["nested/capability"],
        )

        report = check_openspec_hygiene(self.openspec)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("nested/capability", report.errors[0])
        self.assertIn("change-a", report.errors[0])
        self.assertIn("change-b", report.errors[0])

    def test_detects_unarchived_completed_change_unless_allowed(self) -> None:
        self.write_change(
            "finished-change",
            tasks="- [x] 1.1 First\n- [X] 1.2 Second\n",
            capabilities=["site-management"],
        )

        strict_report = check_openspec_hygiene(self.openspec)
        self.assertEqual(len(strict_report.errors), 1)
        self.assertIn("finished-change", strict_report.errors[0])
        self.assertIn("2/2", strict_report.errors[0])

        relaxed_report = check_openspec_hygiene(self.openspec, allow_complete=True)
        self.assertEqual(relaxed_report.errors, [])

    def test_detects_exceeding_in_progress_wip_limit(self) -> None:
        self.write_change(
            "wip-one",
            tasks="- [x] 1.1 Done\n- [ ] 1.2 Todo\n",
            capabilities=["site-management"],
        )
        self.write_change(
            "wip-two",
            tasks="- [x] 1.1 Done\n- [ ] 1.2 Todo\n",
            capabilities=["fleet-supervision"],
        )

        report = check_openspec_hygiene(self.openspec, max_in_progress=1)
        self.assertEqual(len(report.errors), 1)
        self.assertIn("wip-one", report.errors[0])
        self.assertIn("wip-two", report.errors[0])

    def test_cli_exit_codes(self) -> None:
        self.write_baseline_spec(
            "site-management",
            "# site-management Specification\n\n## Purpose\nSites.\n\n## Requirements\n",
        )
        self.assertEqual(main(["--root", str(self.openspec)]), 0)

        self.write_change(
            "ready-to-archive",
            tasks="- [x] 1.1 Done\n",
            capabilities=["site-management"],
        )
        self.assertEqual(main(["--root", str(self.openspec)]), 1)
        self.assertEqual(main(["--root", str(self.openspec), "--allow-complete"]), 0)
