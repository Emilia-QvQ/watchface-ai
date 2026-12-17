from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .aod import render_aod_preview
from .compiler import compile_project
from .errors import WatchfaceError
from .layout import prepare_face
from .micreate import export_project
from .profile import load_profile
from .render import (
    render_animation_sequence,
    render_contact_sheet,
    save_animation_gif,
)


def _default_output(spec_id: str, relative: str) -> Path:
    return Path("build") / spec_id / relative


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="watchface-ai")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    doctor = commands.add_parser("doctor", help="check the local toolchain")
    doctor.add_argument(
        "--compiler",
        type=Path,
        default=os.environ.get("MICREATE_COMPILER"),
        help="optional Mi-Create compile.exe to verify",
    )

    validate = commands.add_parser("validate", help="validate a watchface document")
    validate.add_argument("spec", type=Path)

    preview = commands.add_parser("preview", help="render a PNG preview")
    preview.add_argument("spec", type=Path)
    preview.add_argument("-o", "--output", type=Path)

    export = commands.add_parser("export", help="export a Mi-Create project")
    export.add_argument("spec", type=Path)
    export.add_argument("-o", "--output", type=Path)

    build = commands.add_parser("build", help="export and compile with Mi-Create")
    build.add_argument("spec", type=Path)
    build.add_argument("-o", "--output", type=Path)
    build.add_argument(
        "--compiler",
        type=Path,
        default=os.environ.get("MICREATE_COMPILER"),
        help="path to Mi-Create compile.exe (or set MICREATE_COMPILER)",
    )
    return parser


def _run_doctor(args: argparse.Namespace) -> int:
    profile = load_profile("redmi-watch-5")
    python_version = ".".join(str(part) for part in sys.version_info[:3])
    print(f"watchface-ai: {__version__}")
    print(f"python: {python_version}")
    print(
        f"profile: {profile.id} | {profile.width}x{profile.height} | "
        f"{len(profile.slots)} slots"
    )
    if args.compiler is None:
        print("compiler: not configured (set MICREATE_COMPILER or pass --compiler)")
        return 0
    compiler = Path(args.compiler).expanduser().resolve()
    if not compiler.is_file():
        print(f"compiler: missing | {compiler}")
        return 1
    print(f"compiler: found | {compiler}")
    return 0


def _run(args: argparse.Namespace) -> int:
    if args.command == "doctor":
        return _run_doctor(args)
    scene = prepare_face(args.spec)
    if args.command == "validate":
        animation_summary = (
            f" | {len(scene.animations)} animation layers"
            if scene.animations
            else ""
        )
        feature_summary = ""
        if scene.images:
            feature_summary += f" | {len(scene.images)} image layers"
        if scene.analog is not None:
            feature_summary += " | analog clock"
        if scene.arcs:
            feature_summary += f" | {len(scene.arcs)} progress arcs"
        if scene.aod is not None:
            feature_summary += " | AOD"
        print(
            f"OK: {scene.spec.id} | {scene.profile.label} | "
            f"{len(scene.fields)} dynamic fields{animation_summary}{feature_summary}"
        )
        return 0

    if args.command == "preview":
        output = args.output or _default_output(scene.spec.id, "preview.png")
        output.parent.mkdir(parents=True, exist_ok=True)
        rendered = render_animation_sequence(scene)
        rendered.frames[0].save(output, format="PNG")
        print(output.resolve())
        if scene.animations:
            gif_path = output.with_suffix(".gif")
            save_animation_gif(rendered, gif_path)
            print(gif_path.resolve())
            for animation in scene.animations:
                sheet_path = output.with_name(
                    f"{output.stem}-{animation.id}-frames.png"
                )
                render_contact_sheet(scene, animation).save(
                    sheet_path, format="PNG"
                )
                print(sheet_path.resolve())
        if scene.aod is not None:
            aod_path = output.with_name(f"{output.stem}-aod.png")
            render_aod_preview(scene.aod).save(aod_path, format="PNG")
            print(aod_path.resolve())
        return 0

    if args.command == "export":
        output = args.output or _default_output(scene.spec.id, "project")
        result = export_project(scene, output)
        print(result.project_path)
        return 0

    if args.command == "build":
        if args.compiler is None:
            raise WatchfaceError(
                "--compiler is required unless MICREATE_COMPILER is set"
            )
        output = args.output or _default_output(scene.spec.id, "project")
        result = export_project(scene, output)
        artifact = compile_project(scene, result.project_path, args.compiler)
        print(artifact)
        return 0

    raise WatchfaceError(f"unknown command: {args.command}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return _run(args)
    except (WatchfaceError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
