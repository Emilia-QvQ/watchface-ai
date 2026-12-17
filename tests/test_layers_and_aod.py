from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

import yaml
from PIL import Image, ImageDraw

from watchface_ai.aod import render_aod_preview
from watchface_ai.layout import prepare_face
from watchface_ai.micreate import export_project
from watchface_ai.render import render_preview


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def write_feature_spec(tmp_path: Path) -> Path:
    assets = tmp_path / "assets"
    assets.mkdir()
    badge = Image.new("RGBA", (60, 60), (0, 0, 0, 0))
    draw = ImageDraw.Draw(badge)
    draw.ellipse((4, 4, 56, 56), fill=(255, 110, 66, 230))
    draw.ellipse((18, 18, 42, 42), fill=(6, 16, 25, 255))
    badge.save(assets / "badge.png")

    with EXAMPLE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    data["id"] = "feature-probe"
    data["name"] = "Feature Probe"
    data["images"] = [
        {
            "id": "back-mark",
            "source": "assets/badge.png",
            "layer": "behind",
            "fit": "contain",
            "opacity": 0.5,
            "box": {"x": 20, "y": 250, "width": 60, "height": 60},
        },
        {
            "id": "front-mark",
            "source": "assets/badge.png",
            "layer": "front",
            "fit": "contain",
            "opacity": 0.8,
            "box": {"x": 350, "y": 450, "width": 48, "height": 48},
        },
    ]
    data["aod"] = {
        "background": "#000000",
        "foreground": "#E0E0E0",
        "muted": "#707070",
        "show_date": True,
    }
    path = tmp_path / "watchface.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def test_image_layers_and_aod_render(tmp_path: Path) -> None:
    scene = prepare_face(write_feature_spec(tmp_path))
    assert [image.id for image in scene.images] == ["back-mark", "front-mark"]
    assert scene.images[0].image.size == (60, 60)
    assert scene.images[0].image.getpixel((30, 30))[3] == 128
    assert scene.aod is not None
    assert render_preview(scene).size == (432, 514)
    assert render_aod_preview(scene.aod).size == (432, 514)


def test_image_layers_and_aod_export(tmp_path: Path) -> None:
    scene = prepare_face(write_feature_spec(tmp_path))
    result = export_project(scene, tmp_path / "project")
    assert result.preview_gif_path is None
    assert result.aod_preview_path is not None
    assert result.aod_preview_path.is_file()
    assert (result.images_dir / "background.png").is_file()
    assert (result.images_dir / "chrome.png").is_file()
    assert (result.images_dir / "layers" / "back-mark.png").is_file()
    assert (result.project_path.parent / "AOD" / "AOD.fprj").is_file()
    assert (result.project_path.parent / "AOD" / "images" / "date" / "0.png").is_file()

    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    names = [widget.attrib["Name"] for widget in widgets]
    assert names[0] == "background_layer"
    assert names[1] == "image_back-mark"
    assert names[2] == "chrome_layer"
    assert names[-1] == "image_front-mark"

    aod_root = ElementTree.parse(
        result.project_path.parent / "AOD" / "AOD.fprj"
    ).getroot()
    aod_names = [
        widget.attrib["Name"]
        for widget in aod_root.findall("Screen/Widget")
    ]
    assert aod_names == [
        "aod_background",
        "aod_hour",
        "aod_minute",
        "aod_month",
        "aod_day",
    ]


def test_aod_can_omit_date(tmp_path: Path) -> None:
    path = write_feature_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["aod"]["show_date"] = False
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    assert [field.role for field in scene.aod.fields] == ["hour", "minute"]
    aod_preview = render_aod_preview(scene.aod)
    assert aod_preview.getpixel((0, 0)) == (0, 0, 0)
