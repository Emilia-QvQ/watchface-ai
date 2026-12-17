from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

from watchface_ai.layout import prepare_face
from watchface_ai.micreate import export_project
from watchface_ai.render import render_preview, render_static


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def test_render_is_deterministic_and_uses_device_dimensions() -> None:
    scene = prepare_face(EXAMPLE)
    preview = render_preview(scene)
    static = render_static(scene)
    assert preview.size == (432, 514)
    assert preview.mode == "RGB"
    assert static.size == (432, 514)
    assert preview.tobytes() == render_preview(scene).tobytes()


def test_export_contains_openable_project_structure(tmp_path: Path) -> None:
    scene = prepare_face(EXAMPLE)
    result = export_project(scene, tmp_path / "project")
    assert result.project_path.is_file()
    assert result.preview_path.is_file()

    root = ElementTree.parse(result.project_path).getroot()
    assert root.tag == "FaceProject"
    assert root.attrib["DeviceType"] == "465"
    assert root.find("Screen").attrib["Bitmap"] == "thumbnail.png"

    widgets = root.findall("Screen/Widget")
    assert len(widgets) == len(scene.fields) + 1
    assert widgets[0].attrib["Shape"] == "30"
    assert widgets[0].attrib["Bitmap"] == "static.png"

    numeric = widgets[1:]
    assert all(widget.attrib["Shape"] == "32" for widget in numeric)
    by_name = {widget.attrib["Name"]: widget for widget in numeric}
    assert by_name["time_hour"].attrib["Value_Src"] == "0811"
    assert by_name["steps"].attrib["Digits"] == "5"
    assert by_name["steps"].attrib["Blanking"] == "1"
    for widget in numeric:
        paths = widget.attrib["BitmapList"].split("|")
        assert len(paths) == 10
        assert all((result.images_dir / path).is_file() for path in paths)


def test_exported_text_is_reproducible(tmp_path: Path) -> None:
    scene = prepare_face(EXAMPLE)
    first = export_project(scene, tmp_path / "first")
    second = export_project(scene, tmp_path / "second")
    assert first.project_path.read_bytes() == second.project_path.read_bytes()
