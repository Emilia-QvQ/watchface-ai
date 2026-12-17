from __future__ import annotations

from math import cos, radians, sin

from PIL import Image, ImageColor, ImageDraw

from .errors import WatchfaceError
from .scene import FaceContext, ProgressArc
from .spec import MetricId


SUPERSAMPLE = 4
DEFAULT_MAXIMUM = {
    MetricId.STEPS: 10000.0,
    MetricId.HEART_RATE: 200.0,
    MetricId.BATTERY: 100.0,
}


def _rgba(color: str, alpha: int) -> tuple[int, int, int, int]:
    return ImageColor.getrgb(color) + (alpha,)


def _ring_segment(
    dimension: int,
    radius: int,
    thickness: int,
    start_angle: int,
    sweep: float,
    color: str,
    alpha: int,
    flat_caps: bool,
) -> Image.Image:
    scale = SUPERSAMPLE
    size = dimension * scale
    center = (dimension / 2) * scale
    outer = (radius + thickness / 2) * scale
    inner = (radius - thickness / 2) * scale
    start_pixel = start_angle - 90
    steps = max(12, round(abs(sweep) * 1.5))
    angles = [
        radians(start_pixel + sweep * index / steps)
        for index in range(steps + 1)
    ]
    outer_points = [
        (center + cos(angle) * outer, center + sin(angle) * outer)
        for angle in angles
    ]
    inner_points = [
        (center + cos(angle) * inner, center + sin(angle) * inner)
        for angle in reversed(angles)
    ]
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    fill = _rgba(color, alpha)
    draw.polygon(outer_points + inner_points, fill=fill)
    if not flat_caps:
        cap = thickness * scale / 2
        for angle in (angles[0], angles[-1]):
            x = center + cos(angle) * (radius * scale)
            y = center + sin(angle) * (radius * scale)
            draw.ellipse((x - cap, y - cap, x + cap, y + cap), fill=fill)
    return image.resize((dimension, dimension), Image.Resampling.LANCZOS)


def _preview_value(context: FaceContext, source: MetricId) -> float:
    preview = context.spec.preview
    if source is MetricId.STEPS:
        return float(preview.steps)
    if source is MetricId.HEART_RATE:
        return float(preview.heart_rate)
    return float(preview.battery)


def _frame_indices(maximum: float) -> list[int]:
    upper = max(1, round(maximum))
    step = max(1, round(upper / 20))
    indices = list(range(0, upper + 1, step))
    if indices[-1] != upper:
        indices.append(upper)
    return indices


def _with_track(track: Image.Image, progress: Image.Image) -> Image.Image:
    frame = track.copy()
    frame.alpha_composite(progress)
    return frame


def build_arcs(context: FaceContext) -> tuple[ProgressArc, ...]:
    profile = context.profile
    palette = context.spec.palette
    elements: list[ProgressArc] = []
    for arc in context.spec.arcs:
        if arc.end_angle <= arc.start_angle:
            raise WatchfaceError(
                f"arc '{arc.id}' end_angle must be greater than start_angle"
            )
        maximum = (
            float(arc.max_value)
            if arc.max_value is not None
            else DEFAULT_MAXIMUM[arc.source]
        )
        dimension = (arc.radius + arc.thickness) * 2
        x = arc.center_x - dimension // 2
        y = arc.center_y - dimension // 2
        if x < 0 or y < 0 or x + dimension > profile.width or y + dimension > profile.height:
            raise WatchfaceError(f"arc '{arc.id}' leaves the device canvas")
        sweep = arc.end_angle - arc.start_angle
        value = max(arc.min_value, min(maximum, _preview_value(context, arc.source)))
        fraction = (value - arc.min_value) / (maximum - arc.min_value)
        color = palette.color(arc.color)
        track_color = palette.color(arc.track_color)
        track = _ring_segment(
            dimension,
            arc.radius,
            arc.thickness,
            arc.start_angle,
            sweep,
            track_color,
            76,
            arc.flat_caps,
        )
        progress = _ring_segment(
            dimension,
            arc.radius,
            arc.thickness,
            arc.start_angle,
            sweep * fraction,
            color,
            255,
            arc.flat_caps,
        )
        brush = Image.new("RGBA", (16, 16), _rgba(color, 255))
        image_frames: list[tuple[int, Image.Image]] = []
        if arc.render_mode == "image_list":
            for value_index in _frame_indices(maximum):
                state_fraction = max(
                    0.0,
                    min(1.0, (value_index - arc.min_value) / (maximum - arc.min_value)),
                )
                state_progress = _ring_segment(
                    dimension,
                    arc.radius,
                    arc.thickness,
                    arc.start_angle,
                    sweep * state_fraction,
                    color,
                    255,
                    arc.flat_caps,
                )
                image_frames.append(
                    (value_index, _with_track(track, state_progress))
                )
        elements.append(
            ProgressArc(
                id=arc.id,
                source=profile.sources[arc.source.value],
                center_x=arc.center_x,
                center_y=arc.center_y,
                radius=arc.radius,
                thickness=arc.thickness,
                start_angle=arc.start_angle,
                end_angle=arc.end_angle,
                min_value=arc.min_value,
                max_value=maximum,
                flat_caps=arc.flat_caps,
                render_mode=arc.render_mode,
                track=track,
                brush=brush,
                progress=progress,
                image_frames=tuple(image_frames),
            )
        )
    return tuple(elements)
