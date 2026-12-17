from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

import pytest
import yaml
from PIL import Image, ImageDraw, features

from watchface_ai.errors import WatchfaceError
from watchface_ai.layout import prepare_face
from watchface_ai.micreate import export_project
from watchface_ai.render import render_animation_sequence, render_preview


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def make_apng(path: Path, frame_count: int = 3) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames: list[Image.Image] = []
    for index in range(frame_count):
        frame = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
        draw = ImageDraw.Draw(frame)
        x = 10 + (index * 3) % 46
        draw.ellipse((x, 24, x + 24, 48), fill=(255, 100, 56, 255))
        draw.rectangle(
            (0, 0, (index * 2) % 79 + 1, 2),
            fill=(100, 200, 255, 255),
        )
        frames.append(frame)
    frames[0].save(
        path,
        format="PNG",
        save_all=True,
        append_images=frames[1:],
        duration=80,
        loop=0,
        disposal=2,
    )


def write_animated_spec(
    tmp_path: Path,
    *,
    frame_count: int = 3,
    front: bool = False,
) -> Path:
    make_apng(tmp_path / "assets" / "orbit.png", frame_count)
    with EXAMPLE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    data["id"] = "animated-probe"
    data["name"] = "Animated Probe"
    data["animations"] = [
        {
            "id": "orbit",
            "source": "assets/orbit.png",
            "layer": "behind",
            "fit": "contain",
            "frame_ms": 80,
            "repeat": 0,
            "box": {"x": 146, "y": 96, "width": 140, "height": 140},
        }
    ]
    if front:
        data["animations"].append(
            {
                "id": "spark",
                "source": "assets/orbit.png",
                "layer": "front",
                "fit": "contain",
                "frame_ms": 80,
                "repeat": 0,
                "box": {"x": 36, "y": 36, "width": 48, "height": 48},
            }
        )
    target = tmp_path / "watchface.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return target


def test_apng_frames_are_loaded_and_animated(tmp_path: Path) -> None:
    scene = prepare_face(write_animated_spec(tmp_path))
    assert len(scene.animations) == 1
    animation = scene.animations[0]
    assert len(animation.frames) == 3
    assert animation.frames[0].size == (140, 140)
    assert animation.frames[0].mode == "RGBA"

    rendered = render_animation_sequence(scene)
    assert rendered.frame_ms == 80
    assert len(rendered.frames) == 3
    assert rendered.frames[0].tobytes() != rendered.frames[1].tobytes()
    assert render_preview(scene).tobytes() == rendered.frames[0].tobytes()


def test_animated_export_uses_background_chrome_and_animation_layers(
    tmp_path: Path,
) -> None:
    scene = prepare_face(write_animated_spec(tmp_path))
    result = export_project(scene, tmp_path / "project")
    assert result.preview_gif_path is not None
    assert result.preview_gif_path.is_file()
    assert len(result.contact_sheets) == 1
    assert result.contact_sheets[0].is_file()
    assert (result.images_dir / "background.png").is_file()
    assert (result.images_dir / "chrome.png").is_file()
    assert not (result.images_dir / "static.png").exists()

    root = ElementTree.parse(result.project_path).getroot()
    widgets = root.findall("Screen/Widget")
    assert widgets[0].attrib["Name"] == "background_layer"
    assert widgets[1].attrib["Shape"] == "31"
    assert widgets[1].attrib["Name"] == "anim_[0@80]_orbit_RGBA"
    assert widgets[1].attrib["BitmapList"].startswith(
        "(0):animations/orbit/000.png|(1):animations/orbit/001.png"
    )
    assert widgets[1].attrib["Index_Src"] == "0"
    assert widgets[2].attrib["Name"] == "chrome_layer"
    assert all(widget.attrib["Shape"] == "32" for widget in widgets[3:])
    assert (result.images_dir / "animations" / "orbit" / "000.png").is_file()

    with Image.open(result.preview_gif_path) as gif:
        assert getattr(gif, "n_frames", 1) == 3


def test_front_animation_is_exported_after_dynamic_numbers(tmp_path: Path) -> None:
    scene = prepare_face(write_animated_spec(tmp_path, front=True))
    result = export_project(scene, tmp_path / "project")
    widgets = ElementTree.parse(result.project_path).getroot().findall(
        "Screen/Widget"
    )
    animation_widgets = [
        widget
        for widget in widgets
        if widget.attrib.get("Shape") == "31"
    ]
    assert [widget.attrib["Name"] for widget in animation_widgets] == [
        "anim_[0@80]_orbit_RGBA",
        "anim_[0@80]_spark_RGBA",
    ]
    assert widgets[-1].attrib["Name"] == "anim_[0@80]_spark_RGBA"
    assert widgets[-1].attrib["Shape"] == "31"


def test_frame_ms_outside_device_profile_is_rejected(tmp_path: Path) -> None:
    path = write_animated_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["animations"][0]["frame_ms"] = 30
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    with pytest.raises(WatchfaceError, match="outside 40..1000"):
        prepare_face(path)


def test_animation_box_must_stay_on_canvas(tmp_path: Path) -> None:
    path = write_animated_spec(tmp_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["animations"][0]["box"]["x"] = 400
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    with pytest.raises(WatchfaceError, match="leaves the 432x514 canvas"):
        prepare_face(path)


def test_total_frame_limit_is_enforced(tmp_path: Path) -> None:
    path = write_animated_spec(tmp_path, frame_count=31, front=True)
    with pytest.raises(WatchfaceError, match="62 frames in total"):
        prepare_face(path)


@pytest.mark.parametrize(
    ("suffix", "image_format", "feature"),
    [
        (".gif", "GIF", None),
        (".webp", "WEBP", "webp"),
    ],
)
def test_animated_file_formats(
    tmp_path: Path,
    suffix: str,
    image_format: str,
    feature: str | None,
) -> None:
    if feature is not None and not features.check(feature):
        pytest.skip(f"Pillow does not support {feature}")
    path = write_animated_spec(tmp_path)
    target = tmp_path / "assets" / f"orbit{suffix}"
    with Image.open(tmp_path / "assets" / "orbit.png") as source:
        frames = []
        for index in range(source.n_frames):
            source.seek(index)
            frames.append(source.convert("RGBA").copy())
    frames[0].save(
        target,
        format=image_format,
        save_all=True,
        append_images=frames[1:],
        duration=80,
        loop=0,
        disposal=2,
    )
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["animations"][0]["source"] = f"assets/orbit{suffix}"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    assert len(scene.animations[0].frames) >= 2


def test_png_frame_directory_uses_natural_order(tmp_path: Path) -> None:
    path = write_animated_spec(tmp_path)
    frames_dir = tmp_path / "assets" / "sequence"
    frames_dir.mkdir()
    colors = [(255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255)]
    for name, color in zip(("frame1.png", "frame2.png", "frame10.png"), colors):
        Image.new("RGBA", (20, 20), color).save(frames_dir / name)
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["animations"][0]["source"] = "assets/sequence"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    pixels = [
        frame.getpixel((frame.width // 2, frame.height // 2))
        for frame in scene.animations[0].frames
    ]
    assert pixels == colors
