from __future__ import annotations

import subprocess
from pathlib import Path

from .errors import WatchfaceError
from .micreate import numeric_project_id
from .scene import FaceScene


def compile_project(
    scene: FaceScene,
    project_path: str | Path,
    compiler_path: str | Path,
) -> Path:
    project = Path(project_path).resolve()
    compiler = Path(compiler_path).resolve()
    if not compiler.is_file():
        raise WatchfaceError(f"Mi-Create compiler not found: {compiler}")

    output_dir = project.parent / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{scene.spec.id}.face"
    if output_file.exists():
        output_file.unlink()

    command = [
        str(compiler),
        "-b",
        str(project).replace("/", "\\"),
        str(output_dir).replace("/", "\\"),
        output_file.name,
        scene.profile.compile_id,
    ]
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            check=False,
            creationflags=creation_flags,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise WatchfaceError(f"failed to run Mi-Create compiler: {error}") from error

    diagnostics = "\n".join(
        line for line in (result.stdout.strip(), result.stderr.strip()) if line
    )
    if result.returncode != 0:
        detail = diagnostics or "compiler returned no diagnostics"
        raise WatchfaceError(
            f"Mi-Create compiler failed with exit code {result.returncode}:\n{detail}"
        )
    if not output_file.is_file():
        detail = diagnostics or "compiler reported success without an output file"
        raise WatchfaceError(f"compiled watchface was not created:\n{detail}")
    _assign_project_id(output_file, numeric_project_id(scene))
    return output_file


def _assign_project_id(artifact: Path, project_id: str) -> None:
    if len(project_id) != 9 or not project_id.isdigit():
        raise WatchfaceError(f"invalid watchface project ID: {project_id}")
    try:
        with artifact.open("r+b") as binary:
            binary.seek(40)
            current = binary.read(9)
            if not current.isdigit():
                raise WatchfaceError(
                    "compiled artifact does not contain the expected ID field"
                )
            binary.seek(40)
            binary.write(project_id.encode("ascii"))
    except OSError as error:
        raise WatchfaceError(f"cannot assign watchface project ID: {error}") from error
