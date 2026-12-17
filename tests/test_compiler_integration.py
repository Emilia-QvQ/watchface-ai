from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml
from PIL import Image, ImageDraw

from watchface_ai.compiler import compile_project
from watchface_ai.layout import prepare_face
from watchface_ai.micreate import export_project, numeric_project_id


COMPILER = os.environ.get("MICREATE_COMPILER")


@pytest.mark.skipif(COMPILER is None, reason="MICREATE_COMPILER is not set")
def test_micreate_compiler_accepts_export(tmp_path: Path) -> None:
    scene = prepare_face("examples/midnight-pulse/watchface.yaml")
    result = export_project(scene, tmp_path / "project")
    artifact = compile_project(scene, result.project_path, COMPILER)
    assert artifact.is_file()
    assert artifact.stat().st_size > 0
    assert artifact.suffix == ".face"
    assert artifact.read_bytes()[40:49] == numeric_project_id(scene).encode("ascii")


@pytest.mark.skipif(COMPILER is None, reason="MICREATE_COMPILER is not set")
def test_micreate_compiler_accepts_animation_export(tmp_path: Path) -> None:
    source_dir = Path("examples/midnight-pulse")
    assets = tmp_path / "assets"
    assets.mkdir()
    frames = []
    for offset in (0, 20):
        frame = Image.new("RGBA", (48, 48), (0, 0, 0, 0))
        ImageDraw.Draw(frame).ellipse(
            (offset - 10, 10, offset + 10, 30),
            fill=(255, 100, 56, 255),
        )
        frames.append(frame)
    frames[0].save(
        assets / "pulse.png",
        format="PNG",
        save_all=True,
        append_images=frames[1:],
        duration=80,
        loop=0,
        disposal=2,
    )
    Image.new("RGBA", (40, 40), (255, 100, 56, 180)).save(
        assets / "badge.png"
    )
    with (source_dir / "watchface.yaml").open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    data["id"] = "animation-integration"
    data["name"] = "Animation Integration"
    data["animations"] = [
        {
            "id": "pulse",
            "source": "assets/pulse.png",
            "layer": "behind",
            "frame_ms": 80,
            "repeat": 0,
            "box": {"x": 192, "y": 232, "width": 48, "height": 48},
        },
        {
            "id": "spark",
            "source": "assets/pulse.png",
            "layer": "front",
            "frame_ms": 80,
            "repeat": 0,
            "box": {"x": 36, "y": 36, "width": 32, "height": 32},
        },
    ]
    data["images"] = [
        {
            "id": "badge",
            "source": "assets/badge.png",
            "layer": "behind",
            "opacity": 0.7,
            "box": {"x": 36, "y": 400, "width": 40, "height": 40},
        }
    ]
    data["aod"] = {
        "background": "#000000",
        "foreground": "#DDDDDD",
        "muted": "#777777",
        "show_date": True,
    }
    data["analog"] = {
        "center_x": 216,
        "center_y": 184,
        "radius": 100,
        "show_seconds": True,
        "smooth": True,
    }
    data["arcs"] = [
        {
            "id": "battery-ring",
            "source": "battery",
            "center_x": 216,
            "center_y": 190,
            "radius": 118,
            "thickness": 6,
            "start_angle": -120,
            "end_angle": 120,
            "color": "accent",
        }
    ]
    spec = tmp_path / "watchface.yaml"
    spec.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    scene = prepare_face(spec)
    result = export_project(scene, tmp_path / "project")
    artifact = compile_project(scene, result.project_path, COMPILER)
    assert artifact.is_file()
    assert artifact.stat().st_size > 0
    assert artifact.read_bytes()[40:49] == numeric_project_id(scene).encode("ascii")
