from __future__ import annotations

import xml.etree.ElementTree as ElementTree
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

from .errors import WatchfaceError
from .fonts import DigitTemplate, FontResolver
from .scene import AodScene, DigitStyle, FaceContext, NumberField


def _style(
    resolver: FontResolver,
    key: str,
    size: int,
    color: str,
    spacing: int,
) -> DigitStyle:
    metrics = resolver.digit_metrics(size)
    return DigitStyle(
        key=key,
        size=size,
        color=color,
        spacing=spacing,
        cell_width=metrics.width,
        cell_height=metrics.height,
        baseline=metrics.baseline,
    )


def _field_width(style: DigitStyle, digits: int) -> int:
    return style.cell_width * digits + style.spacing * (digits - 1)


def build_aod_scene(
    context: FaceContext,
    font_path: Path | None,
    digit_template: DigitTemplate | None,
) -> AodScene | None:
    aod = context.spec.aod
    if aod is None:
        return None
    profile = context.profile
    effective_template = digit_template if aod.use_digit_template else None
    resolver = FontResolver(font_path, effective_template)
    time_style = _style(resolver, "time", 88, aod.foreground, 1)
    pair_width = _field_width(time_style, 2)
    colon_width = max(8, round(time_style.cell_width * 0.28))
    gap = max(5, round(time_style.cell_width * 0.14))
    total_time_width = pair_width * 2 + colon_width + gap * 2
    if total_time_width > profile.width or time_style.cell_height > profile.height:
        raise WatchfaceError("AOD time does not fit the device canvas")
    start_x = (profile.width - total_time_width) // 2
    total_height = time_style.cell_height
    date_style = None
    date_fields: list[NumberField] = []
    if aod.show_date:
        date_style = _style(resolver, "date", 26, aod.muted, 1)
        date_pair = _field_width(date_style, 2)
        date_dot = 8
        date_gap = 7
        total_date_width = date_pair * 2 + date_dot + date_gap * 2
        total_height += 28 + date_style.cell_height
        if total_date_width > profile.width:
            raise WatchfaceError("AOD date does not fit the device canvas")
    start_y = (profile.height - total_height) // 2
    time_y = start_y
    minute_x = start_x + pair_width + gap + colon_width + gap
    fields = [
        NumberField(
            name="aod_hour",
            role="hour",
            slot="aod",
            source=profile.sources["hour"],
            x=start_x,
            y=time_y,
            width=pair_width,
            height=time_style.cell_height,
            digits=2,
            blanking=False,
            alignment=0,
            style_key="time",
        ),
        NumberField(
            name="aod_minute",
            role="minute",
            slot="aod",
            source=profile.sources["minute"],
            x=minute_x,
            y=time_y,
            width=pair_width,
            height=time_style.cell_height,
            digits=2,
            blanking=False,
            alignment=0,
            style_key="time",
        ),
    ]
    styles = {"time": time_style}
    if date_style is not None:
        date_y = time_y + time_style.cell_height + 28
        date_pair = _field_width(date_style, 2)
        date_dot = 8
        date_gap = 7
        total_date_width = date_pair * 2 + date_dot + date_gap * 2
        date_x = (profile.width - total_date_width) // 2
        day_x = date_x + date_pair + date_gap + date_dot + date_gap
        styles["date"] = date_style
        date_fields.extend(
            [
                NumberField(
                    name="aod_month",
                    role="month",
                    slot="aod",
                    source=profile.sources["month"],
                    x=date_x,
                    y=date_y,
                    width=date_pair,
                    height=date_style.cell_height,
                    digits=2,
                    blanking=True,
                    alignment=2,
                    style_key="date",
                ),
                NumberField(
                    name="aod_day",
                    role="day",
                    slot="aod",
                    source=profile.sources["day"],
                    x=day_x,
                    y=date_y,
                    width=date_pair,
                    height=date_style.cell_height,
                    digits=2,
                    blanking=True,
                    alignment=2,
                    style_key="date",
                ),
            ]
        )
    fields.extend(date_fields)
    preview = context.spec.preview
    return AodScene(
        width=profile.width,
        height=profile.height,
        device_type=profile.device_type,
        background=aod.background,
        foreground=aod.foreground,
        muted=aod.muted,
        font_path=font_path,
        digit_template=effective_template,
        time=preview.time,
        month=preview.month,
        day=preview.day,
        styles=styles,
        fields=tuple(fields),
    )


def _aod_chrome(scene: AodScene) -> Image.Image:
    canvas = Image.new("RGBA", (scene.width, scene.height), scene.background + "FF")
    draw = ImageDraw.Draw(canvas)
    hour = next(field for field in scene.fields if field.role == "hour")
    minute = next(field for field in scene.fields if field.role == "minute")
    center_x = (hour.right + minute.x) // 2
    center_y = hour.y + hour.height // 2
    radius = max(3, scene.styles["time"].size // 18)
    offset = round(radius * 2.1)
    for center in (center_y - offset, center_y + offset):
        draw.ellipse(
            (center_x - radius, center - radius, center_x + radius, center + radius),
            fill=scene.foreground + "FF",
        )
    month = next((field for field in scene.fields if field.role == "month"), None)
    day = next((field for field in scene.fields if field.role == "day"), None)
    if month is not None and day is not None:
        dot_x = (month.right + day.x) // 2
        dot_y = month.y + month.height // 2
        draw.ellipse(
            (dot_x - 2, dot_y - 2, dot_x + 2, dot_y + 2),
            fill=scene.muted + "FF",
        )
    return canvas


def render_aod_background(scene: AodScene) -> Image.Image:
    return _aod_chrome(scene).convert("RGB")


def _draw_aod_numbers(
    canvas: Image.Image,
    scene: AodScene,
) -> None:
    resolver = FontResolver(scene.font_path, scene.digit_template)
    hour, minute = (int(part) for part in scene.time.split(":"))
    values = {
        "hour": hour,
        "minute": minute,
        "month": scene.month,
        "day": scene.day,
    }
    atlases = {
        key: resolver.digit_atlas(style.size, style.color)
        for key, style in scene.styles.items()
    }
    for field in scene.fields:
        style = scene.styles[field.style_key]
        text = str(max(values[field.role], 0)).zfill(field.digits)[-field.digits :]
        hiding = field.blanking
        for index, character in enumerate(text):
            if hiding and character == "0":
                continue
            hiding = False
            canvas.alpha_composite(
                atlases[style.key][int(character)],
                (field.x + index * style.field_step, field.y),
            )


def render_aod_preview(scene: AodScene) -> Image.Image:
    canvas = _aod_chrome(scene)
    _draw_aod_numbers(canvas, scene)
    return canvas.convert("RGB")


def export_aod(
    scene: AodScene,
    aod_dir: str | Path,
    project_id: str,
) -> Path:
    target = Path(aod_dir).resolve()
    images_dir = target / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    render_aod_background(scene).save(images_dir / "background.png", format="PNG")
    render_aod_preview(scene).save(images_dir / "thumbnail.png", format="PNG")

    resolver = FontResolver(scene.font_path, scene.digit_template)
    atlas_paths: dict[str, list[str]] = {}
    for key, style in scene.styles.items():
        digit_dir = images_dir / key
        digit_dir.mkdir(parents=True, exist_ok=True)
        paths: list[str] = []
        for digit, image in enumerate(resolver.digit_atlas(style.size, style.color)):
            image.save(digit_dir / f"{digit}.png", format="PNG")
            paths.append(f"{key}/{digit}.png")
        atlas_paths[key] = paths

    root = ElementTree.Element(
        "FaceProject",
        {
            "DeviceType": scene.device_type,
            "Id": project_id,
        },
    )
    screen = ElementTree.SubElement(
        root,
        "Screen",
        {
            "Title": "AOD",
            "Bitmap": "thumbnail.png",
        },
    )
    ElementTree.SubElement(
        screen,
        "Widget",
        {
            "Shape": "30",
            "Name": "aod_background",
            "Bitmap": "background.png",
            "X": "0",
            "Y": "0",
            "Width": str(scene.width),
            "Height": str(scene.height),
            "Alpha": "255",
            "Visible_Src": "0",
        },
    )
    for field in scene.fields:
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
    ElementTree.indent(root, space="  ")
    destination = target / "AOD.fprj"
    destination.write_bytes(
        ElementTree.tostring(root, encoding="utf-8", xml_declaration=True) + b"\n"
    )
    return destination
