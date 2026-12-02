"""Fixtures SQLite aislados del archivo facturacion.db de la aplicacion."""
from pathlib import Path
from time import sleep
from uuid import uuid4


WORKSPACE = Path(__file__).resolve().parent.parent


class WorkspaceTemporaryDatabase:
    """Archivo unico directamente en el workspace; no usa %TEMP%."""

    def __init__(self):
        self.name = str(WORKSPACE / f".test_{uuid4().hex}.sqlite")

    def cleanup(self):
        path = Path(self.name)
        failures = []
        for suffix in ("", "-wal", "-shm"):
            candidate = Path(f"{path}{suffix}")
            if candidate.exists():
                for attempt in range(5):
                    try:
                        candidate.unlink()
                        break
                    except PermissionError:
                        if attempt == 4:
                            failures.append(str(candidate))
                        else:
                            sleep(0.05)
        if failures:
            raise RuntimeError(
                "No se pudieron eliminar las bases temporales SQLite: "
                + ", ".join(failures)
            )
