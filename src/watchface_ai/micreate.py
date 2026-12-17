from __future__ import annotations

import hashlib
import re
import shutil
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from pathlib import Path

from .errors import WatchfaceError
from .fonts import FontResolver
from .aod import export_aod
from .render import (
    render_animation_sequence,
    render_background,
    render_chrome_overlay,
    render_contact_sheet,
    render_static,
    save_animation_gif,
)
from .scene import AnimationElement, FaceScene
from .spec import AnimationPlacement


@dataclass(frozen=True)
class FprjExport:
    project_path: Path
    images_dir: Path
    preview_path: Path
    preview_gif_path: Path | None = None
    contact_sheets: tuple[Path, ...] = ()
    aod_preview_path: Path | None = None


def numeric_project_id(scene: FaceScene) -> str:
    digest = hashlib.sha256(
        f"{scene.spec.device}:{scene.spec.id}".encode("utf-8")
    ).hexdigest()
    return str(100_000_000 + int(digest[:12], 16) % 900_000_000)


def _image_widget(
    screen: ElementTree.Element,
    scene: FaceScene,
    name: str,
    bitmap: str,
) -> None:
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "30",
            "Name": name,
            "Bitmap": bitmap,
            "X": "0",
            "Y": "0",
            "Width": str(scene.profile.width),
            "Height": str(scene.profile.height),
            "Alpha": "255",
            "Visible_Src": "0",
        },
    )


def _positioned_image_widget(
    screen: ElementTree.Element,
    layer,
) -> None:
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "30",
            "Name": f"image_{layer.id}",
            "Bitmap": f"layers/{layer.id}.png",
            "X": str(layer.x),
            "Y": str(layer.y),
            "Width": str(layer.width),
            "Height": str(layer.height),
            "Alpha": "255",
            "Visible_Src": "0",
        },
    )


def _numeric_widget(
    screen: ElementTree.Element,
    scene: FaceScene,
    field,
    atlas_paths: dict[str, list[str]],
) -> None:
    style = scene.styles[field.style_key]
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "32",
            "Name": field.name,
            "BitmapList": "|".join(atlas_paths[style.key]),
            "X": str(field.x),
            "Y": str(field.y),
            "Width": str(field.width),
            "Height": str(field.height),
            "Alpha": "255",
            "Visible_Src": "0",
            "Digits": str(field.digits),
            "Alignment": str(field.alignment),
            "Value_Src": field.source,
            "Spacing": str(style.spacing),
            "Blanking": "1" if field.blanking else "0",
        },
    )


def _animation_widget(
    screen: ElementTree.Element,
    animation: AnimationElement,
    frame_paths: list[str],
) -> None:
    suffix = re.sub(r"[^a-zA-Z0-9]+", "_", animation.id).strip("_")
    bitmap_list = "|".join(
        f"({index}):{path}" for index, path in enumerate(frame_paths)
    )
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "31",
            "Name": f"anim_[{animation.repeat}@{animation.frame_ms}]_{suffix}_RGBA",
            "BitmapList": bitmap_list,
            "X": str(animation.x),
            "Y": str(animation.y),
            "Width": str(animation.width),
            "Height": str(animation.height),
            "Alpha": "255",
            "Alignment": "0",
            "DefaultIndex": "0",
            "Value_Src": "0",
            "Spacing": "0",
            "Blanking": "0",
            "Visible_Src": "0",
            "Index_Src": "0",
        },
    )


def _analog_widget(
    screen: ElementTree.Element,
    scene: FaceScene,
) -> None:
    clock = scene.analog
    if clock is None:
        return
    radius = str(clock.radius)
    smooth = "1" if clock.smooth else "0"
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "27",
            "Name": "analog_clock",
            "X": str(clock.x),
            "Y": str(clock.y),
            "Width": str(clock.width),
            "Height": str(clock.height),
            "Alpha": "255",
            "Visible_Src": "0",
            "HourHandCorrection_En": smooth,
            "MinuteHandCorrection_En": smooth,
            "Background_ImageName": "analog/dial.png" if clock.show_dial else "",
            "BgImage_rotate_xc": radius,
            "BgImage_rotate_yc": radius,
            "HourHand_ImageName": "analog/hour.png",
            "HourImage_rotate_xc": radius,
            "HourImage_rotate_yc": radius,
            "MinuteHand_Image": "analog/minute.png",
            "MinuteImage_rotate_xc": radius,
            "MinuteImage_rotate_yc": radius,
            "SecondHand_Image": (
                "analog/second.png" if clock.second_hand is not None else ""
            ),
            "SecondImage_rotate_xc": radius,
            "SecondImage_rotate_yc": radius,
        },
    )


def _arc_widget(
    screen: ElementTree.Element,
    arc,
    frame_paths: dict[int, str],
) -> None:
    dimension = arc.width
    if arc.render_mode == "image_list":
        bitmap_list = "|".join(
            f"({index}):{frame_paths[index]}" for index, _ in arc.image_frames
        )
        ElementTree.SubElement(
            screen,
            "Widget",
            {
                "Shape": "31",
                "Name": f"arc_{arc.id}",
                "BitmapList": bitmap_list,
                "X": str(arc.x),
                "Y": str(arc.y),
                "Width": str(dimension),
                "Height": str(dimension),
                "Alpha": "255",
                "Visible_Src": "0",
                "Alignment": "0",
                "DefaultIndex": "0",
                "Value_Src": "0",
                "Spacing": "0",
                "Blanking": "0",
                "Index_Src": arc.source,
            },
        )
        return
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "42",
            "Name": f"arc_{arc.id}",
            "X": str(arc.x),
            "Y": str(arc.y),
            "Width": str(dimension),
            "Height": str(dimension),
            "Alpha": "255",
            "Visible_Src": "0",
            "Rotate_xc": str(dimension // 2),
            "Rotate_yc": str(dimension // 2),
            "Radius": str(arc.radius),
            "Line_Width": str(arc.thickness),
            "Butt_cap_ending_style_En": "1" if arc.flat_caps else "0",
            "StartAngle": str(arc.start_angle),
            "EndAngle": str(arc.end_angle),
            "Range_Min": f"{arc.min_value:g}",
            "Range_Max": f"{arc.max_value:g}",
            "Range_MinStep": "0",
            "Range_Step": "1",
            "Background_ImageName": f"arcs/{arc.id}/track.png",
            "Foreground_ImageName": f"arcs/{arc.id}/brush.png",
            "Range_Max_Src": "0",
            "Range_Val_Src": arc.source,
        },
    )


def export_project(scene: FaceScene, output_dir: str | Path) -> FprjExport:
    project_dir = Path(output_dir).resolve()
    images_dir = project_dir / "images"
    try:
        for managed_name in ("images", "AOD", "output"):
            managed = (project_dir / managed_name).resolve()
            if managed.parent != project_dir:
                raise WatchfaceError(f"unsafe managed output path: {managed}")
            if managed.exists():
                shutil.rmtree(managed)
        images_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise WatchfaceError(f"cannot create project directory: {error}") from error

    resolver = FontResolver(scene.font_path, scene.digit_template)
    has_animations = bool(scene.animations)
    has_visual_layers = bool(scene.animations or scene.images)
    if has_visual_layers:
        render_background(scene).save(images_dir / "background.png", format="PNG")
        render_chrome_overlay(scene).save(images_dir / "chrome.png", format="PNG")
    else:
        render_static(scene).save(images_dir / "static.png", format="PNG")
    rendered_animation = render_animation_sequence(scene)
    preview_path = images_dir / "thumbnail.png"
    rendered_animation.frames[0].save(preview_path, format="PNG")
    preview_gif_path = None
    if has_animations:
        preview_gif_path = images_dir / "preview.gif"
        save_animation_gif(rendered_animation, preview_gif_path)

    atlas_paths: dict[str, list[str]] = {}
    for key, style in scene.styles.items():
        relative_dir = Path("digits") / key
        target_dir = images_dir / relative_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        paths: list[str] = []
        for digit, image in enumerate(resolver.digit_atlas(style.size, style.color)):
            image.save(target_dir / f"{digit}.png", format="PNG")
            paths.append((relative_dir / f"{digit}.png").as_posix())
        atlas_paths[key] = paths

    animation_paths: dict[str, list[str]] = {}
    contact_sheets: list[Path] = []
    for animation in scene.animations:
        relative_dir = Path("animations") / animation.id
        target_dir = images_dir / relative_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        paths: list[str] = []
        for index, frame in enumerate(animation.frames):
            filename = f"{index:03}.png"
            frame.save(target_dir / filename, format="PNG")
            paths.append((relative_dir / filename).as_posix())
        animation_paths[animation.id] = paths
        contact_path = images_dir / "animations" / f"contact_{animation.id}.png"
        render_contact_sheet(scene, animation).save(contact_path, format="PNG")
        contact_sheets.append(contact_path)

    for image in scene.images:
        target_dir = images_dir / "layers"
        target_dir.mkdir(parents=True, exist_ok=True)
        image.image.save(target_dir / f"{image.id}.png", format="PNG")

    if scene.analog is not None:
        analog_dir = images_dir / "analog"
        analog_dir.mkdir(parents=True, exist_ok=True)
        if scene.analog.show_dial:
            scene.analog.dial.save(analog_dir / "dial.png", format="PNG")
        scene.analog.hour_hand.save(analog_dir / "hour.png", format="PNG")
        scene.analog.minute_hand.save(analog_dir / "minute.png", format="PNG")
        if scene.analog.second_hand is not None:
            scene.analog.second_hand.save(
                analog_dir / "second.png", format="PNG"
            )

    arc_image_paths: dict[str, dict[int, str]] = {}
    for arc in scene.arcs:
        arc_dir = images_dir / "arcs" / arc.id
        arc_dir.mkdir(parents=True, exist_ok=True)
        arc.track.save(arc_dir / "track.png", format="PNG")
        arc.brush.save(arc_dir / "brush.png", format="PNG")
        if arc.render_mode == "image_list":
            frames_dir = arc_dir / "frames"
            frames_dir.mkdir(parents=True, exist_ok=True)
            arc_frame_paths: dict[int, str] = {}
            for index, frame in arc.image_frames:
                relative = Path("arcs") / arc.id / "frames" / f"{index:05}.png"
                frame.save(images_dir / relative, format="PNG")
                arc_frame_paths[index] = relative.as_posix()
            arc_image_paths[arc.id] = arc_frame_paths

    root = ElementTree.Element(
        "FaceProject",
        {
            "DeviceType": scene.profile.device_type,
            "Id": numeric_project_id(scene),
        },
    )
    screen = ElementTree.SubElement(
        root,
        "Screen",
        {
            "Title": scene.spec.name,
            "Bitmap": "thumbnail.png",
        },
    )
    if has_visual_layers:
        _image_widget(screen, scene, "background_layer", "background.png")
        for image in scene.images:
            if image.layer is AnimationPlacement.BEHIND:
                _positioned_image_widget(screen, image)
        for animation in scene.animations:
            if animation.layer is AnimationPlacement.BEHIND:
                _animation_widget(
                    screen, animation, animation_paths[animation.id]
                )
        _image_widget(screen, scene, "chrome_layer", "chrome.png")
    else:
        _image_widget(screen, scene, "static_layer", "static.png")
    for arc in scene.arcs:
        _arc_widget(screen, arc, arc_image_paths.get(arc.id, {}))
    _analog_widget(screen, scene)
    for field in scene.fields:
        _numeric_widget(screen, scene, field, atlas_paths)
    if has_visual_layers:
        for animation in scene.animations:
            if animation.layer is AnimationPlacement.FRONT:
                _animation_widget(
                    screen, animation, animation_paths[animation.id]
                )
        for image in scene.images:
            if image.layer is AnimationPlacement.FRONT:
                _positioned_image_widget(screen, image)

    ElementTree.indent(root, space="  ")
    project_path = project_dir / f"{scene.spec.id}.fprj"
    xml_bytes = ElementTree.tostring(
        root, encoding="utf-8", xml_declaration=True
    )
    project_path.write_bytes(xml_bytes + b"\n")
    aod_preview_path = None
    if scene.aod is not None:
        export_aod(
            scene.aod,
            project_dir / "AOD",
            project_id=numeric_project_id(scene),
        )
        aod_preview_path = project_dir / "AOD" / "images" / "thumbnail.png"
    return FprjExport(
        project_path=project_path,
        images_dir=images_dir,
        preview_path=preview_path,
        preview_gif_path=preview_gif_path,
        contact_sheets=tuple(contact_sheets),
        aod_preview_path=aod_preview_path,
    )
