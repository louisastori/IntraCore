"""Verify OpenSpec governance rules beyond syntax validation."""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

DELTA_HEADER_RE = re.compile(
    r"^##\s+(ADDED|MODIFIED|REMOVED|RENAMED)\s+Requirements\s*$"
)
TASK_CHECKBOX_RE = re.compile(r"^\s*-\s*\[(?P<mark>[^\]]*)\]\s+")
FENCE_RE = re.compile(r"^\s*`{3,}")


@dataclass(frozen=True)
class ActiveChangeSummary:
    name: str
    completed_tasks: int
    total_tasks: int
    capabilities: tuple[str, ...]

    @property
    def status(self) -> str:
        if self.total_tasks > 0 and self.completed_tasks == self.total_tasks:
            return "complete"
        if self.completed_tasks > 0:
            return "in-progress"
        return "proposed"


@dataclass(frozen=True)
class HygieneReport:
    baseline_spec_count: int
    active_changes: tuple[ActiveChangeSummary, ...]
    errors: list[str]


def count_tasks(tasks_path: Path) -> tuple[int, int]:
    if not tasks_path.is_file():
        return (0, 0)
    completed = 0
    total = 0
    in_fence = False
    for line in tasks_path.read_text(encoding="utf-8").splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = TASK_CHECKBOX_RE.match(line)
        if match is None:
            continue
        total += 1
        if match.group("mark") in ("x", "X"):
            completed += 1
    return (completed, total)


def find_stray_delta_headers(spec_path: Path) -> list[str]:
    headers: list[str] = []
    in_fence = False
    for line in spec_path.read_text(encoding="utf-8").splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if DELTA_HEADER_RE.match(line):
            headers.append(line.strip())
    return headers


def list_capabilities(specs_root: Path) -> tuple[str, ...]:
    if not specs_root.is_dir():
        return ()
    capabilities = [
        spec_path.relative_to(specs_root).parent.as_posix()
        for spec_path in sorted(specs_root.rglob("spec.md"))
    ]
    return tuple(sorted(set(capabilities)))


def check_openspec_hygiene(
    openspec_root: Path = Path("openspec"),
    *,
    max_in_progress: int = 1,
    allow_complete: bool = False,
) -> HygieneReport:
    errors: list[str] = []
    specs_root = openspec_root / "specs"
    changes_root = openspec_root / "changes"

    baseline_specs = sorted(specs_root.rglob("spec.md")) if specs_root.is_dir() else []
    for spec_path in baseline_specs:
        capability = spec_path.relative_to(specs_root).parent.as_posix()
        for header in find_stray_delta_headers(spec_path):
            errors.append(
                f"Baseline spec '{capability}' contains stray delta header '{header}'"
            )

    active_changes: list[ActiveChangeSummary] = []
    capability_owners: dict[str, list[str]] = defaultdict(list)

    if changes_root.is_dir():
        change_dirs = sorted(
            entry
            for entry in changes_root.iterdir()
            if entry.is_dir()
            and entry.name != "archive"
            and not entry.name.startswith(".")
        )
        for change_dir in change_dirs:
            completed, total = count_tasks(change_dir / "tasks.md")
            capabilities = list_capabilities(change_dir / "specs")
            summary = ActiveChangeSummary(
                name=change_dir.name,
                completed_tasks=completed,
                total_tasks=total,
                capabilities=capabilities,
            )
            active_changes.append(summary)
            for capability in capabilities:
                capability_owners[capability].append(change_dir.name)

    for capability, owners in sorted(capability_owners.items()):
        if len(owners) > 1:
            joined = ", ".join(owners)
            errors.append(
                f"Overlapping delta specs for capability '{capability}': {joined}"
                " (archive prerequisite changes before opening another delta)"
            )

    if not allow_complete:
        for change in active_changes:
            if change.status == "complete":
                errors.append(
                    f"Completed change '{change.name}' ({change.completed_tasks}/{change.total_tasks})"
                    " is still unarchived (archive with $openspec-archive-change)"
                )

    in_progress = [
        change.name for change in active_changes if change.status == "in-progress"
    ]
    if len(in_progress) > max_in_progress:
        joined = ", ".join(in_progress)
        errors.append(
            f"Too many active changes in progress ({len(in_progress)} > {max_in_progress}):"
            f" {joined}"
        )

    return HygieneReport(
        baseline_spec_count=len(baseline_specs),
        active_changes=tuple(active_changes),
        errors=errors,
    )


def format_report(report: HygieneReport) -> str:
    header = (
        f"OpenSpec hygiene: {report.baseline_spec_count} baseline specs,"
        f" {len(report.active_changes)} active change(s)."
    )
    lines = [header]
    for change in report.active_changes:
        caps = ", ".join(change.capabilities) if change.capabilities else "none"
        lines.append(
            f"  - {change.name}: {change.completed_tasks}/{change.total_tasks}"
            f" [{change.status}] specs=[{caps}]"
        )
    if report.errors:
        lines.append("Violations:")
        for error in report.errors:
            lines.append(f"  * {error}")
    else:
        lines.append("All OpenSpec hygiene checks passed.")
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("openspec"),
        help="Path to the OpenSpec root directory (default: openspec)",
    )
    parser.add_argument(
        "--max-in-progress",
        type=int,
        default=1,
        help="Maximum allowed active changes simultaneously in progress (default: 1)",
    )
    parser.add_argument(
        "--allow-complete",
        action="store_true",
        help="Allow 100%%-complete unarchived changes (for pre-archive local checks)",
    )
    args = parser.parse_args(argv)
    report = check_openspec_hygiene(
        args.root,
        max_in_progress=args.max_in_progress,
        allow_complete=args.allow_complete,
    )
    print(format_report(report))
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main())
