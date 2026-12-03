"""Exercise the unpacked Windows backend and record the verified ZIP digest."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener
from zipfile import ZipFile

ZIP_NAME = "IntraCore-Windows-x64.zip"
CHECKSUM_NAME = f"{ZIP_NAME}.sha256"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_checksum(archive: Path) -> Path:
    manifest = archive.with_suffix(".zip.sha256")
    manifest.write_text(
        f"{sha256(archive)}  {archive.name}\n", encoding="ascii", newline="\n"
    )
    return manifest


def available_digest(archive: Path, manifest: Path) -> str:
    digest = sha256(archive)
    if manifest.read_text(encoding="ascii").split() != [digest, archive.name]:
        raise ValueError(f"SHA-256 mismatch for {archive.name}")
    return digest


def wait_for_demo(
    process: subprocess.Popen[bytes], output: Path, timeout: float
) -> None:
    opener = build_opener(ProxyHandler({}))
    deadline = time.monotonic() + timeout
    while process.poll() is None and time.monotonic() < deadline:
        port, newline, _ = output.read_bytes().partition(b"\n")
        if newline and port.strip().isdigit() and 0 < int(port) <= 65535:
            base_url = f"http://127.0.0.1:{int(port)}"
            try:
                with opener.open(f"{base_url}/health", timeout=1) as response:
                    health = json.load(response)
                with opener.open(f"{base_url}/api/v1/snapshot", timeout=1) as response:
                    snapshot = json.load(response)
            except (URLError, TimeoutError):
                time.sleep(0.1)
                continue
            if health != {"status": "ok"}:
                raise RuntimeError("The packaged backend reported an unhealthy status")
            if not any(site["id"] == "site-demo" for site in snapshot["sites"]):
                raise RuntimeError("The packaged backend did not load the demo site")
            return
        time.sleep(0.1)
    raise RuntimeError("IntraCoreBackend.exe did not answer on loopback")


def check_bundle(archive: Path, timeout: float = 30) -> None:
    with tempfile.TemporaryDirectory(prefix="intracore-smoke-") as temp:
        workspace = Path(temp)
        extracted = workspace / "bundle"
        with ZipFile(archive) as package:
            package.extractall(extracted)

        executable = extracted / "backend/IntraCoreBackend.exe"
        for path in (
            extracted / "IntraCore.exe",
            executable,
            extracted / "backend/warehouse-snapshot-v1.json",
        ):
            if not path.is_file():
                raise RuntimeError(f"Missing {path.name} in the release ZIP")

        system_root = Path(os.environ.get("SystemRoot", r"C:\Windows"))
        env = os.environ | {
            "PATH": os.pathsep.join(map(str, (system_root / "System32", system_root))),
            "INTRACORE_STATE_FILE": str(workspace / "sites-v1.json"),
        }
        stdout, stderr = workspace / "backend.out", workspace / "backend.err"
        try:
            with stdout.open("wb") as output, stderr.open("wb") as errors:
                process = subprocess.Popen(
                    [str(executable)],
                    cwd=executable.parent,
                    env=env,
                    stdout=output,
                    stderr=errors,
                    stdin=subprocess.DEVNULL,
                )
        except OSError as error:
            raise RuntimeError(
                f"Could not start IntraCoreBackend.exe: {error}"
            ) from error

        try:
            wait_for_demo(process, stdout, timeout)
        except RuntimeError as error:
            logs = stderr.read_text(encoding="utf-8", errors="replace").strip()
            raise RuntimeError(f"{error}\n{logs[-2000:]}") from error
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    check_bundle(args.archive)
    print(f"Windows bundle verified. SHA-256 written to {write_checksum(args.archive)}")


if __name__ == "__main__":
    main()
