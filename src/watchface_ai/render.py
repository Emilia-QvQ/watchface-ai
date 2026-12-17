from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont, ImageOps

from .fonts import FontResolver
from .scene import AnimationElement, DigitStyle, FaceScene, NumberField
from .spec import AnimationPlacement


def _rgb(color: str) -> tuple[int, int, int]:
    return ImageColor.getrgb(color)


def _rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
    return _rgb(color) + (alpha,)


def _mix(
    first: tuple[int, int, int], second: tuple[int, int, int], amount: float
) -> tuple[int, int, int]:
    return tuple(
        round(first[index] + (second[index] - first[index]) * amount)
        for index in range(3)
    )


def _background(scene: FaceScene) -> Image.Image:
    width, height = scene.profile.width, scene.profile.height
    palette = scene.spec.palette
    if scene.background_path is not None:
        with Image.open(scene.background_path) as source:
            image = ImageOps.fit(
                source.convert("RGBA"),
                (width, height),
                method=Image.Resampling.LANCZOS,
            )
    else:
        image = Image.new("RGBA", (width, height))
        start = _rgb(palette.base)
        end = _rgb(palette.surface)
        draw = ImageDraw.Draw(image)
        for y in range(height):
            color = _mix(start, end, y / max(height - 1, 1))
            draw.line((0, y, width, y), fill=color + (255,))

    scrim = Image.new("RGBA", image.size, _rgba(palette.base, round(scene.spec.background.scrim * 255)))
    image.alpha_composite(scrim)
    return image


def _draw_background_details(scene: FaceScene, canvas: Image.Image) -> None:
    width, height = canvas.size
    palette = scene.spec.palette
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    glow_draw = ImageDraw.Draw(glow)
    glow_draw.ellipse(
        (round(width * 0.62), -round(height * 0.24), width + 120, round(height * 0.3)),
        fill=_rgba(palette.accent, 72),
    )
    glow_draw.ellipse(
        (-130, round(height * 0.54), round(width * 0.35), height + 140),
        fill=_rgba(palette.accent, 34),
    )
    glow = glow.filter(ImageFilter.GaussianBlur(58))
    canvas.alpha_composite(glow)

    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    draw.arc(
        (250, -72, 548, 226),
        start=76,
        end=225,
        fill=_rgba(palette.accent, 105),
        width=2,
    )
    draw.arc(
        (278, -42, 518, 198),
        start=82,
        end=213,
        fill=_rgba(palette.foreground, 26),
        width=1,
    )
    safe = scene.profile.safe_area
    draw.line(
        (safe.x, safe.y + 8, safe.x + 36, safe.y + 8),
        fill=_rgba(palette.accent, 220),
        width=3,
    )
    canvas.alpha_composite(overlay)


def _field_by_role(scene: FaceScene, role: str) -> NumberField | None:
    return next((field for field in scene.fields if field.role == role), None)


def render_chrome_overlay(scene: FaceScene) -> Image.Image:
    palette = scene.spec.palette
    resolver = FontResolver(scene.font_path)
    overlay = Image.new(
        "RGBA", (scene.profile.width, scene.profile.height), (0, 0, 0, 0)
    )
    draw = ImageDraw.Draw(overlay)

    hour = _field_by_role(scene, "hour")
    minute = _field_by_role(scene, "minute")
    if hour is not None and minute is not None:
        center_x = (hour.right + minute.x) // 2
        center_y = hour.y + hour.height // 2
        radius = max(4, scene.styles[hour.style_key].size // 15)
        offset = round(radius * 2.1)
        for center in (center_y - offset, center_y + offset):
            draw.ellipse(
                (center_x - radius, center - radius, center_x + radius, center + radius),
                fill=_rgba(palette.accent, 255),
            )

    month = _field_by_role(scene, "month")
    day = _field_by_role(scene, "day")
    if month is not None and day is not None:
        center_x = (month.right + day.x) // 2
        center_y = month.y + month.height // 2
        draw.ellipse(
            (center_x - 2, center_y - 2, center_x + 2, center_y + 2),
            fill=_rgba(palette.accent, 255),
        )

    label_font = resolver.font(12)
    unit_font = resolver.font(10)
    for metric in scene.spec.components.metrics:
        slot = scene.profile.slots[metric.slot]
        if metric.id.value in {"steps", "heart_rate"}:
            draw.rounded_rectangle(
                (slot.x, slot.y, slot.right, slot.bottom),
                radius=20,
                fill=_rgba(palette.surface, 224),
                outline=_rgba(palette.foreground, 24),
                width=1,
            )
            draw.line(
                (slot.x + 16, slot.y + 17, slot.x + 29, slot.y + 17),
                fill=_rgba(palette.accent, 255),
                width=3,
            )
            label = "STEPS" if metric.id.value == "steps" else "HEART"
            draw.text(
                (slot.x + 36, slot.y + 17),
                label,
                font=label_font,
                fill=_rgba(palette.muted, 255),
                anchor="lm",
            )
            unit = "TODAY" if metric.id.value == "steps" else "BPM"
            draw.text(
                (slot.x + 17, slot.bottom - 18),
                unit,
                font=unit_font,
                fill=_rgba(palette.muted, 210),
                anchor="lb",
            )
        elif metric.id.value == "battery":
            draw.rounded_rectangle(
                (slot.x, slot.y, slot.right, slot.bottom),
                radius=18,
                fill=_rgba(palette.surface, 228),
                outline=_rgba(palette.accent, 120),
                width=1,
            )
            center_y = slot.y + slot.height // 2
            draw.rounded_rectangle(
                (slot.x + 12, center_y - 7, slot.x + 25, center_y + 7),
                radius=3,
                outline=_rgba(palette.accent, 255),
                width=2,
            )
            draw.rounded_rectangle(
                (slot.x + 26, center_y - 3, slot.x + 29, center_y + 3),
                radius=1,
                fill=_rgba(palette.accent, 255),
            )
            draw.rectangle(
                (slot.x + 16, center_y - 3, slot.x + 21, center_y + 3),
                fill=_rgba(palette.accent, 210),
            )
            field = _field_by_role(scene, "battery")
            if field is not None:
                draw.text(
                    (field.right + 3, center_y),
                    "%",
                    font=unit_font,
                    fill=_rgba(palette.accent, 255),
                    anchor="lm",
                )

    return overlay


def render_background(scene: FaceScene) -> Image.Image:
    canvas = _background(scene)
    if scene.spec.background.decorations:
        _draw_background_details(scene, canvas)
    return canvas


def render_static(scene: FaceScene) -> Image.Image:
    canvas = render_background(scene)
    canvas.alpha_composite(render_chrome_overlay(scene))
    return canvas


def _preview_values(scene: FaceScene) -> Mapping[str, int]:
    preview = scene.spec.preview
    hour, minute = (int(part) for part in preview.time.split(":"))
    return {
        "hour": hour,
        "minute": minute,
        "second": preview.second,
        "month": preview.month,
        "day": preview.day,
        "steps": preview.steps,
        "heart_rate": preview.heart_rate,
        "battery": preview.battery,
    }


def _paste_analog(canvas: Image.Image, scene: FaceScene) -> None:
    clock = scene.analog
    if clock is None:
        return
    values = _preview_values(scene)
    hour = values["hour"] % 12
    minute = values["minute"]
    second = values["second"]
    if clock.smooth:
        hour_angle = (hour + (minute + second / 60) / 60) * 30
        minute_angle = (minute + second / 60) * 6
    else:
        hour_angle = hour * 30
        minute_angle = minute * 6
    second_angle = second * 6
    if clock.show_dial:
        canvas.alpha_composite(clock.dial, (clock.x, clock.y))
    hands: list[tuple[Image.Image, float]] = [
        (clock.hour_hand, hour_angle),
        (clock.minute_hand, minute_angle),
    ]
    if clock.second_hand is not None:
        hands.append((clock.second_hand, second_angle))
    center = (clock.radius, clock.radius)
    for hand, angle in hands:
        rotated = hand.rotate(
            -angle,
            resample=Image.Resampling.BICUBIC,
            center=center,
        )
        canvas.alpha_composite(rotated, (clock.x, clock.y))


def _draw_number(
    canvas: Image.Image,
    field: NumberField,
    style: DigitStyle,
    atlas: list[Image.Image],
    value: int,
) -> None:
    text = str(max(value, 0)).zfill(field.digits)[-field.digits :]
    hiding_zeros = field.blanking
    for index, character in enumerate(text):
        if hiding_zeros and character == "0":
            continue
        hiding_zeros = False
        x = field.x + index * style.field_step
        canvas.alpha_composite(atlas[int(character)], (x, field.y))


def _draw_numbers(canvas: Image.Image, scene: FaceScene) -> None:
    resolver = FontResolver(scene.font_path, scene.digit_template)
    atlases: dict[str, list[Image.Image]] = {}
    values = _preview_values(scene)
    for field in scene.fields:
        style = scene.styles[field.style_key]
        if style.key not in atlases:
            atlases[style.key] = resolver.digit_atlas(style.size, style.color)
        _draw_number(canvas, field, style, atlases[style.key], values[field.role])


def _paste_animations(
    canvas: Image.Image,
    animations: tuple[AnimationElement, ...],
    time_ms: int,
) -> None:
    for animation in animations:
        frame_index = (time_ms // animation.frame_ms) % len(animation.frames)
        canvas.alpha_composite(animation.frames[frame_index], (animation.x, animation.y))


def _paste_images(canvas: Image.Image, scene: FaceScene, front: bool) -> None:
    for image in scene.images:
        if (image.layer is AnimationPlacement.FRONT) == front:
            canvas.alpha_composite(image.image, (image.x, image.y))


def _paste_arcs(canvas: Image.Image, scene: FaceScene) -> None:
    for arc in scene.arcs:
        canvas.alpha_composite(arc.track, (arc.x, arc.y))
        canvas.alpha_composite(arc.progress, (arc.x, arc.y))


def _compose_frame(scene: FaceScene, time_ms: int) -> Image.Image:
    canvas = render_background(scene)
    _paste_images(canvas, scene, front=False)
    _paste_animations(
        canvas,
        tuple(
            animation
            for animation in scene.animations
            if animation.layer is AnimationPlacement.BEHIND
        ),
        time_ms,
    )
    canvas.alpha_composite(render_chrome_overlay(scene))
    _paste_arcs(canvas, scene)
    _paste_analog(canvas, scene)
    _draw_numbers(canvas, scene)
    _paste_animations(
        canvas,
        tuple(
            animation
            for animation in scene.animations
            if animation.layer is AnimationPlacement.FRONT
        ),
        time_ms,
    )
    _paste_images(canvas, scene, front=True)
    return canvas.convert("RGB")


@dataclass(frozen=True)
class RenderedAnimation:
    frames: tuple[Image.Image, ...]
    frame_ms: int


def render_animation_sequence(scene: FaceScene) -> RenderedAnimation:
    if not scene.animations:
        return RenderedAnimation(frames=(_compose_frame(scene, 0),), frame_ms=100)
    step_ms = min(animation.frame_ms for animation in scene.animations)
    periods = [
        animation.frame_ms * len(animation.frames) for animation in scene.animations
    ]
    period_ms = math.lcm(*periods)
    frame_count = min(max(period_ms // step_ms, 1), 60)
    return RenderedAnimation(
        frames=tuple(
            _compose_frame(scene, index * step_ms) for index in range(frame_count)
        ),
        frame_ms=step_ms,
    )


def render_preview(scene: FaceScene) -> Image.Image:
    return _compose_frame(scene, 0)


def save_animation_gif(rendered: RenderedAnimation, path) -> None:
    palette_frames = [
        frame.convert("P", palette=Image.Palette.ADAPTIVE, colors=256)
        for frame in rendered.frames
    ]
    palette_frames[0].save(
        path,
        format="GIF",
        save_all=True,
        append_images=palette_frames[1:],
        duration=rendered.frame_ms,
        loop=0,
        disposal=2,
        optimize=False,
    )


def render_contact_sheet(
    scene: FaceScene,
    animation: AnimationElement,
    max_samples: int = 24,
) -> Image.Image:
    frame_count = len(animation.frames)
    if frame_count <= max_samples:
        indices = list(range(frame_count))
    else:
        indices = [
            round(index * (frame_count - 1) / (max_samples - 1))
            for index in range(max_samples)
        ]
    columns = 4
    rows = math.ceil(len(indices) / columns)
    margin = 10
    cell_width = 128
    cell_height = 148
    palette = scene.spec.palette
    sheet = Image.new(
        "RGB",
        (
            columns * cell_width + margin,
            rows * cell_height + margin,
        ),
        _rgb(palette.base),
    )
    draw = ImageDraw.Draw(sheet)
    label_font = FontResolver(scene.font_path).font(10)
    for position, frame_index in enumerate(indices):
        column = position % columns
        row = position // columns
        left = margin + column * cell_width
        top = margin + row * cell_height
        draw.rounded_rectangle(
            (left, top, left + cell_width - 8, top + cell_height - 8),
            radius=10,
            fill=_rgb(palette.surface),
            outline=_rgb(palette.muted),
            width=1,
        )
        thumbnail = ImageOps.contain(
            animation.frames[frame_index],
            (cell_width - 28, cell_height - 44),
            method=Image.Resampling.LANCZOS,
        )
        thumb_x = left + (cell_width - 8 - thumbnail.width) // 2
        thumb_y = top + 7 + (cell_height - 44 - thumbnail.height) // 2
        sheet.paste(thumbnail, (thumb_x, thumb_y), thumbnail)
        draw.text(
            (left + 8, top + cell_height - 22),
            f"{animation.id} / {frame_index + 1:02}",
            font=label_font,
            fill=_rgb(palette.muted),
            anchor="lm",
        )
    return sheet
