from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from watchface_ai.errors import WatchfaceError
from watchface_ai.layout import prepare_face
from watchface_ai.micreate import export_project
from watchface_ai.render import render_preview
from watchface_ai.spec import WatchfaceSpec


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def write_arc_spec(tmp_path: Path) -> Path:
    with EXAMPLE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    data["id"] = "arc-probe"
    data["name"] = "Arc Probe"
    data["arcs"] = [
        {
            "id": "steps-ring",
            "source": "steps",
            "center_x": 216,
            "center_y": 190,
            "radius": 118,
            "thickness": 7,
            "start_angle": -120,
            "end_angle": 120,
            "color": "accent",
            "track_color": "muted",
        },
        {
            "id": "battery-ring",
            "source": "battery",
            "center_x": 216,
            "center_y": 190,
            "radius": 100,
            "thickness": 5,
            "start_angle": -120,
            "end_angle": 120,
            "color": "foreground",
        },
    ]
    path = tmp_path / "watchface.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def test_arcs_render_and_use_default_ranges(tmp_path: Path) -> None:
    scene = prepare_face(write_arc_spec(tmp_path))
    assert [arc.id for arc in scene.arcs] == ["steps-ring", "battery-ring"]
    assert scene.arcs[0].max_value == 10000
    assert scene.arcs[1].max_value == 100
    assert scene.arcs[0].x + scene.arcs[0].width <= 432
    assert render_preview(scene).size == (432, 514)


def test_arc_widget_export(tmp_path: Path) -> None:
    scene = prepare_face(write_arc_spec(tmp_path))
    result = export_project(scene, tmp_path / "project")
    assert (
        result.images_dir / "arcs" / "steps-ring" / "frames" / "00000.png"
    ).is_file()
    assert (
        result.images_dir / "arcs" / "steps-ring" / "frames" / "00500.png"
    ).is_file()
    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    arcs = [
        widget
        for widget in widgets
        if widget.attrib.get("Name", "").startswith("arc_")
    ]
    assert [widget.attrib["Name"] for widget in arcs] == [
        "arc_steps-ring",
        "arc_battery-ring",
    ]
    steps = arcs[0]
    assert steps.attrib["Shape"] == "31"
    assert steps.attrib["Index_Src"] == "0821"
    assert steps.attrib["Value_Src"] == "0"
    assert steps.attrib["BitmapList"].startswith(
        "(0):arcs/steps-ring/frames/00000.png|(500):"
    )
    assert len(steps.attrib["BitmapList"].split("|")) == 21


def test_native_arc_mode_remains_available(tmp_path: Path) -> None:
    path = write_arc_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["arcs"][0]["render_mode"] = "native"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    result = export_project(scene, tmp_path / "project")
    assert (result.images_dir / "arcs" / "steps-ring" / "brush.png").is_file()
    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    native = next(
        widget
        for widget in widgets
        if widget.attrib.get("Name") == "arc_steps-ring"
    )
    assert native.attrib["Shape"] == "42"
    assert native.attrib["Range_Val_Src"] == "0821"


def test_arc_outside_canvas_is_rejected(tmp_path: Path) -> None:
    path = write_arc_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["arcs"][0]["center_x"] = 400
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    with pytest.raises(WatchfaceError, match="leaves the device canvas"):
        prepare_face(path)


def test_arc_angles_must_sweep_forward(tmp_path: Path) -> None:
    path = write_arc_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["arcs"][0]["start_angle"] = 120
    data["arcs"][0]["end_angle"] = -120
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    with pytest.raises(WatchfaceError, match="end_angle must be greater"):
        prepare_face(path)


def test_duplicate_arc_id_is_rejected(tmp_path: Path) -> None:
    path = write_arc_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["arcs"].append(dict(data["arcs"][0]))
    with pytest.raises(ValidationError, match="arc ids must be unique"):
        WatchfaceSpec.model_validate(data)
