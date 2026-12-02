"""Point d’entrée du backend Windows embarqué."""

import socket
import sys
from pathlib import Path

import uvicorn

from intracore.main import create_app
from intracore.site_management import SnapshotFile


def bind_local_socket() -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
    except OSError:
        listener.close()
        raise
    return listener


def main() -> None:
    repository = SnapshotFile.local()
    vehicle_catalog = None
    if getattr(sys, "frozen", False):
        demo = Path(sys.executable).with_name("warehouse-snapshot-v1.json")
        repository = SnapshotFile(repository.path, demo)
        vehicle_catalog = demo.with_name("vehicle-models-reference-v1.json")
    app = create_app(repository=repository, vehicle_catalog=vehicle_catalog)
    config = uvicorn.Config(
        app,
        loop="asyncio",
        http="h11",
        ws="websockets-sansio",
        access_log=False,
        log_config=None,
    )
    with bind_local_socket() as listener:
        print(listener.getsockname()[1], flush=True)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == "__main__":
    main()
