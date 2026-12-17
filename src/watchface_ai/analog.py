from __future__ import annotations

from math import cos, radians, sin

from PIL import Image, ImageColor, ImageDraw

from .errors import WatchfaceError
from .scene import AnalogClock, FaceContext


SUPERSAMPLE = 4


def _accent(
    color: str,
    alpha: int,
) -> tuple[int, int, int, int]:
    return ImageColor.getrgb(color) + (alpha,)


def _draw_dial(radius: int, palette) -> Image.Image:
    scale = SUPERSAMPLE
    size = radius * 2 * scale
    center = size / 2
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    outer = (radius - 2) * scale
    draw.ellipse(
        (
            center - outer,
            center - outer,
            center + outer,
            center + outer,
        ),
        outline=_accent(palette.muted, 105),
        width=2 * scale,
    )
    inner = (radius - 14) * scale
    draw.ellipse(
        (
            center - inner,
            center - inner,
            center + inner,
            center + inner,
        ),
        fill=_accent(palette.surface, 72),
        outline=_accent(palette.foreground, 24),
        width=1 * scale,
    )
    for index in range(60):
        angle = radians(index * 6)
        major = index % 5 == 0
        outer_radius = (radius - 18) * scale
        inner_radius = (
            (radius - (32 if major else 25)) * scale
        )
        start = (
            center + cos(angle) * inner_radius,
            center + sin(angle) * inner_radius,
        )
        end = (
            center + cos(angle) * outer_radius,
            center + sin(angle) * outer_radius,
        )
        draw.line(
            (start, end),
            fill=(
                _accent(palette.foreground, 190)
                if major
                else _accent(palette.muted, 95)
            ),
            width=(3 if major else 1) * scale,
        )
    return image.resize((radius * 2, radius * 2), Image.Resampling.LANCZOS)


def _draw_hand(
    radius: int,
    length_ratio: float,
    half_width: float,
    tail_ratio: float,
    color: str,
    cap_radius: float,
) -> Image.Image:
    scale = SUPERSAMPLE
    size = radius * 2 * scale
    center = radius * scale
    tip = center - radius * length_ratio * scale
    tail = center + radius * tail_ratio * scale
    width = half_width * scale
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    fill = _accent(color, 255)
    draw.polygon(
        [
            (center, tip),
            (center + width, center + width * 2),
            (center + width * 0.65, tail),
            (center - width * 0.65, tail),
            (center - width, center + width * 2),
        ],
        fill=fill,
    )
    cap = cap_radius * scale
    draw.ellipse(
        (center - cap, center - cap, center + cap, center + cap),
        fill=fill,
    )
    return image.resize((radius * 2, radius * 2), Image.Resampling.LANCZOS)


def build_analog_clock(context: FaceContext) -> AnalogClock | None:
    spec = context.spec
    analog = spec.analog
    if analog is None:
        return None
    profile = context.profile
    if (
        analog.center_x - analog.radius < 0
        or analog.center_y - analog.radius < 0
        or analog.center_x + analog.radius > profile.width
        or analog.center_y + analog.radius > profile.height
    ):
        raise WatchfaceError("analog clock leaves the device canvas")
    palette = spec.palette
    hour_color = palette.color(analog.hour_color)
    minute_color = palette.color(analog.minute_color)
    second_color = palette.color(analog.second_color)
    dial = (
        _draw_dial(analog.radius, palette)
        if analog.show_dial
        else Image.new(
            "RGBA",
            (analog.radius * 2, analog.radius * 2),
            (0, 0, 0, 0),
        )
    )
    return AnalogClock(
        center_x=analog.center_x,
        center_y=analog.center_y,
        radius=analog.radius,
        dial=dial,
        hour_hand=_draw_hand(
            analog.radius,
            0.5,
            4.4,
            0.045,
            hour_color,
            5.5,
        ),
        minute_hand=_draw_hand(
            analog.radius,
            0.76,
            3.0,
            0.06,
            minute_color,
            4.2,
        ),
        second_hand=(
            _draw_hand(
                analog.radius,
                0.88,
                1.25,
                0.16,
                second_color,
                2.7,
            )
            if analog.show_seconds
            else None
        ),
        smooth=analog.smooth,
        show_dial=analog.show_dial,
    )
