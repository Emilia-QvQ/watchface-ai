from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from watchface_ai.layout import prepare_face
from watchface_ai.micreate import export_project
from watchface_ai.render import render_preview
from watchface_ai.spec import WatchfaceSpec


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def write_analog_spec(
    tmp_path: Path,
    show_seconds: bool = True,
    show_dial: bool = True,
) -> Path:
    with EXAMPLE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    del data["components"]["time"]
    data["id"] = "analog-probe"
    data["name"] = "Analog Probe"
    data["preview"]["second"] = 18
    data["analog"] = {
        "center_x": 216,
        "center_y": 184,
        "radius": 100,
        "hour_color": "foreground",
        "minute_color": "foreground",
        "second_color": "accent",
        "show_seconds": show_seconds,
        "smooth": True,
        "show_dial": show_dial,
    }
    path = tmp_path / "watchface.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def test_analog_only_face_builds_and_renders(tmp_path: Path) -> None:
    scene = prepare_face(write_analog_spec(tmp_path))
    assert scene.analog is not None
    assert scene.analog.radius == 100
    assert scene.analog.second_hand is not None
    assert not any(field.role in {"hour", "minute"} for field in scene.fields)
    assert render_preview(scene).size == (432, 514)


def test_analog_widget_export(tmp_path: Path) -> None:
    scene = prepare_face(write_analog_spec(tmp_path))
    result = export_project(scene, tmp_path / "project")
    analog_dir = result.images_dir / "analog"
    assert all(
        (analog_dir / name).is_file()
        for name in ("dial.png", "hour.png", "minute.png", "second.png")
    )
    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    analog = next(
        widget for widget in widgets if widget.attrib["Shape"] == "27"
    )
    assert analog.attrib["Name"] == "analog_clock"
    assert analog.attrib["HourImage_rotate_xc"] == "100"
    assert analog.attrib["MinuteHand_Image"] == "analog/minute.png"
    assert analog.attrib["SecondHand_Image"] == "analog/second.png"
    assert analog.attrib["HourHandCorrection_En"] == "1"


def test_analog_without_seconds_omits_second_bitmap(tmp_path: Path) -> None:
    scene = prepare_face(write_analog_spec(tmp_path, show_seconds=False))
    result = export_project(scene, tmp_path / "project")
    assert not (result.images_dir / "analog" / "second.png").exists()
    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    analog = next(
        widget for widget in widgets if widget.attrib["Shape"] == "27"
    )
    assert analog.attrib["SecondHand_Image"] == ""


def test_hands_only_analog_omits_generated_dial(tmp_path: Path) -> None:
    path = write_analog_spec(tmp_path, show_dial=False)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["background"]["decorations"] = False
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    result = export_project(scene, tmp_path / "project")
    assert not (result.images_dir / "analog" / "dial.png").exists()
    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    analog = next(
        widget for widget in widgets if widget.attrib["Shape"] == "27"
    )
    assert analog.attrib["Background_ImageName"] == ""


def test_face_needs_digital_or_analog_time(tmp_path: Path) -> None:
    with EXAMPLE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    del data["components"]["time"]
    with pytest.raises(
        ValidationError,
        match="needs digital time, analog time, or both",
    ):
        WatchfaceSpec.model_validate(data)
