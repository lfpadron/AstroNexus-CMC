"""Per-instance Linux storage; verified retained Windows snapshots, no volume deletion."""

import io
import json
import shutil
import tarfile
from pathlib import Path
from typing import Any

from scripts import preview_runtime as runtime
from scripts.preview_state import PreviewError, identifier, inventory, private_directory, write_json


def volume_name(value: dict[str, Any]) -> str:
    return "astronexus-preview-" + str(value["instance_id"]) + "-private"


def helper(
    value: dict[str, Any], program: str, *, data: bytes | None = None, owner: bool = False
) -> bytes:
    args = [
        "podman",
        "run",
        "--rm",
        "--network",
        "none",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges:true",
        "--user",
        "0" if owner else "10001",
        "--memory",
        "128m",
        "--pids-limit",
        "30",
        "-i",
    ]
    if owner:
        for capability in ("CHOWN", "FOWNER", "DAC_OVERRIDE"):
            args.extend(["--cap-add", capability])
    args.extend(
        [
            "-v",
            volume_name(value) + ":/data" + ("" if owner else ":ro"),
            runtime.BACKEND_IMAGE,
            "python",
            "-c",
            program,
        ]
    )
    return runtime.run(args, data=data, timeout=120)


def present(value: dict[str, Any]) -> bool:
    try:
        runtime.run(["podman", "volume", "exists", volume_name(value)], timeout=10)
    except PreviewError:
        return False
    return True


def verify(value: dict[str, Any]) -> None:
    label = (
        runtime.run(
            [
                "podman",
                "volume",
                "inspect",
                "--format",
                '{{index .Labels "org.astrogato.preview.instance"}}',
                volume_name(value),
            ]
        )
        .decode()
        .strip()
    )
    if label != value["instance_id"]:
        raise PreviewError("El volumen privado no pertenece a esta instancia.")
    marker = (
        helper(
            value,
            "from pathlib import Path; print(Path('/data/.preview-storage-ready').read_text())",
        )
        .decode()
        .strip()
    )
    if marker != value["instance_id"]:
        raise PreviewError(
            "La preparación del volumen privado está incompleta; se conserva para revisión."
        )


def ensure(value: dict[str, Any]) -> None:
    if present(value):
        verify(value)
        return
    directory = Path(value["directory"]) / "private"
    expected = inventory(directory)
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                archive.add(path, arcname=path.relative_to(directory).as_posix(), recursive=False)
    runtime.run(
        [
            "podman",
            "volume",
            "create",
            "--label",
            "org.astrogato.preview.instance=" + value["instance_id"],
            volume_name(value),
        ]
    )
    program = (
        "import sys,tarfile,os,json,hashlib\nfrom pathlib import Path\n"
        "root=Path('/data')\n"
        "with tarfile.open(fileobj=sys.stdin.buffer,mode='r|') as archive:\n"
        " archive.extractall(root,filter='data')\n"
        "for p in [root,*root.rglob('*')]:\n"
        " os.chown(p,10001,10001); p.chmod(448 if p.is_dir() else 384)\n"
        "print(json.dumps({p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()"
        " for p in root.rglob('*') if p.is_file()}))\n"
    )
    actual = json.loads(helper(value, program, data=stream.getvalue(), owner=True))
    if actual != expected or inventory(directory) != expected:
        raise PreviewError("La copia al volumen privado no coincide; se conserva sin activarla.")
    marker_program = (
        "import os\nfrom pathlib import Path\n"
        "p=Path('/data/.preview-storage-ready')\n"
        "p.write_text(" + repr(value["instance_id"]) + ")\n"
        "os.chown(p,10001,10001); p.chmod(384)"
    )
    helper(value, marker_program, owner=True)
    verify(value)


def snapshot(value: dict[str, Any]) -> dict[str, str] | None:
    if not present(value):
        return None
    verify(value)
    data = helper(
        value,
        "import sys,tarfile\nfrom pathlib import Path\n"
        "with tarfile.open(fileobj=sys.stdout.buffer,mode='w|') as archive:\n"
        " for p in sorted(Path('/data').rglob('*')):\n"
        "  if p.is_file() and p.name!='.preview-storage-ready':\n"
        "   archive.add(p,arcname=p.relative_to('/data').as_posix(),recursive=False)\n",
    )
    directory = Path(value["directory"])
    retained = directory / "storage-snapshots" / identifier()
    private_directory(retained)
    current = retained / "current"
    current.mkdir()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        if any(
            not item.isfile() or item.name.startswith("/") or ".." in Path(item.name).parts
            for item in archive.getmembers()
        ):
            raise PreviewError(
                "El volumen contiene una ruta no permitida; no se actualizó la copia local."
            )
        archive.extractall(current, filter="data")
    before = inventory(directory / "private")
    after = inventory(current)
    if set(before) - set(after):
        raise PreviewError(
            "Faltan archivos previamente conservados; revise el snapshot sin borrar el origen."
        )
    shutil.copytree(directory / "private", retained / "previous")
    shutil.copytree(current, directory / "private", dirs_exist_ok=True)
    if inventory(directory / "private") != after:
        raise PreviewError("La copia local del volumen no coincide; snapshots conservados.")
    write_json(
        retained / "manifest.json",
        {
            "instance_id": value["instance_id"],
            "previous": before,
            "current": after,
            "status": "PASS",
        },
    )
    return after
