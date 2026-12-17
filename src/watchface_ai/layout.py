from __future__ import annotations

from pathlib import Path
from typing import Callable

from PIL import Image

from .analog import build_analog_clock
from .animation import load_animations, load_image_layers
from .aod import build_aod_scene
from .arcs import build_arcs
from .digit_template import load_digit_template
from .errors import WatchfaceError
from .fonts import FontResolver
from .profile import Rect, load_profile
from .scene import DigitStyle, FaceContext, FaceScene, NumberField
from .spec import ColorRole, MetricId, WatchfaceSpec, load_spec


METRIC_SLOTS = {
    MetricId.STEPS: ("card-left", "card-right"),
    MetricId.HEART_RATE: ("card-left", "card-right"),
    MetricId.BATTERY: ("battery",),
}


def _resolve_project_file(base_dir: Path, relative: str, label: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute():
        raise WatchfaceError(f"{label} must be relative to the watchface document")
    root = base_dir.resolve()
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise WatchfaceError(f"{label} must stay inside the watchface directory")
    if not resolved.is_file():
        raise WatchfaceError(f"{label} does not exist: {relative}")
    return resolved


def load_context(spec_path: str | Path) -> FaceContext:
    path = Path(spec_path).resolve()
    try:
        spec = load_spec(path)
        profile = load_profile(spec.device)
    except Exception as error:
        if isinstance(error, WatchfaceError):
            raise
        raise WatchfaceError(str(error)) from error
    if spec.layout != "hero":
        overrides = profile.layout_overrides.get(spec.layout)
        if overrides is None:
            raise WatchfaceError(
                f"device profile '{profile.id}' has no layout '{spec.layout}'"
            )
        slots = dict(profile.slots)
        slots.update(overrides)
        profile = profile.model_copy(
            update={
                "slots": slots,
                "text_sizes": profile.layout_text_sizes.get(spec.layout, {}),
            }
        )
    return FaceContext(spec=spec, profile=profile, base_dir=path.parent)


def _validate_assets(context: FaceContext) -> tuple[Path | None, Path | None]:
    spec = context.spec
    background_path = None
    if spec.background.image is not None:
        background_path = _resolve_project_file(
            context.base_dir, spec.background.image, "background image"
        )
        try:
            with Image.open(background_path) as image:
                image.verify()
        except Exception as error:
            raise WatchfaceError(f"background image cannot be read: {error}") from error

    font_path = None
    if spec.typography.font_file is not None:
        font_path = _resolve_project_file(
            context.base_dir, spec.typography.font_file, "font file"
        )
        try:
            FontResolver(font_path).font(24)
        except Exception as error:
            raise WatchfaceError(f"font file cannot be read: {error}") from error
    return background_path, font_path


def _validate_slots(context: FaceContext) -> None:
    spec = context.spec
    profile = context.profile
    occupied = set()
    if spec.components.time is not None:
        occupied.add(spec.components.time.slot)
    if spec.components.date is not None:
        occupied.add(spec.components.date.slot)

    for metric in spec.components.metrics:
        if metric.slot not in METRIC_SLOTS[metric.id]:
            raise WatchfaceError(
                f"metric '{metric.id}' cannot use slot '{metric.slot}'; "
                f"allowed slots: {', '.join(METRIC_SLOTS[metric.id])}"
            )
        if metric.slot in occupied:
            raise WatchfaceError(f"slot '{metric.slot}' is used more than once")
        occupied.add(metric.slot)

    for slot in occupied:
        if slot not in profile.slots:
            raise WatchfaceError(
                f"device profile '{profile.id}' does not define slot '{slot}'"
            )


def _validate_sources(context: FaceContext) -> None:
    required = {"hour", "minute"}
    if context.spec.components.date is not None:
        required.update({"month", "day"})
    for metric in context.spec.components.metrics:
        required.add(metric.id.value)
    missing = sorted(required - set(context.profile.sources))
    if missing:
        raise WatchfaceError(
            f"device profile is missing data sources: {', '.join(missing)}"
        )


def _style(
    resolver: FontResolver, key: str, size: int, color: str, spacing: int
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


def _build_time_fields(
    context: FaceContext, resolver: FontResolver
) -> tuple[dict[str, DigitStyle], list[NumberField]]:
    spec = context.spec
    if spec.components.time is None:
        return {}, []
    slot = context.profile.slots["time"]
    style = _style(
        resolver,
        "time",
        context.profile.text_sizes.get("time", 96),
        spec.palette.color(spec.components.time.color),
        1,
    )
    pair_width = _field_width(style, 2)
    colon_width = max(8, round(style.cell_width * 0.28))
    gap = max(5, round(style.cell_width * 0.14))
    total_width = pair_width * 2 + colon_width + gap * 2
    if total_width > slot.width or style.cell_height > slot.height:
        raise WatchfaceError("time does not fit its slot with the selected font")
    start_x = slot.x + (slot.width - total_width) // 2
    y = slot.y + (slot.height - style.cell_height) // 2
    minute_x = start_x + pair_width + gap + colon_width + gap
    fields = [
        NumberField(
            name="time_hour",
            role="hour",
            slot="time",
            source=context.profile.sources["hour"],
            x=start_x,
            y=y,
            width=pair_width,
            height=style.cell_height,
            digits=2,
            blanking=False,
            alignment=0,
            style_key=style.key,
        ),
        NumberField(
            name="time_minute",
            role="minute",
            slot="time",
            source=context.profile.sources["minute"],
            x=minute_x,
            y=y,
            width=pair_width,
            height=style.cell_height,
            digits=2,
            blanking=False,
            alignment=0,
            style_key=style.key,
        ),
    ]
    return {style.key: style}, fields


def _build_date_fields(
    context: FaceContext, resolver: FontResolver
) -> tuple[dict[str, DigitStyle], list[NumberField]]:
    spec = context.spec
    if spec.components.date is None:
        return {}, []
    slot = context.profile.slots["date"]
    style = _style(
        resolver,
        "date",
        context.profile.text_sizes.get("date", 28),
        spec.palette.color(spec.components.date.color),
        1,
    )
    pair_width = _field_width(style, 2)
    dot_width = 8
    gap = 7
    total_width = pair_width * 2 + dot_width + gap * 2
    if total_width > slot.width or style.cell_height > slot.height:
        raise WatchfaceError("date does not fit its slot with the selected font")
    start_x = slot.x + (slot.width - total_width) // 2
    y = slot.y + (slot.height - style.cell_height) // 2
    day_x = start_x + pair_width + gap + dot_width + gap
    fields = [
        NumberField(
            name="date_month",
            role="month",
            slot="date",
            source=context.profile.sources["month"],
            x=start_x,
            y=y,
            width=pair_width,
            height=style.cell_height,
            digits=2,
            blanking=True,
            alignment=2,
            style_key=style.key,
        ),
        NumberField(
            name="date_day",
            role="day",
            slot="date",
            source=context.profile.sources["day"],
            x=day_x,
            y=y,
            width=pair_width,
            height=style.cell_height,
            digits=2,
            blanking=True,
            alignment=2,
            style_key=style.key,
        ),
    ]
    return {style.key: style}, fields


def _fitted_style(
    resolver: FontResolver,
    key: str,
    preferred_size: int,
    minimum_size: int,
    color: str,
    digits: int,
    available_width: int,
    spacing_at: Callable[[int], int],
) -> DigitStyle:
    size = preferred_size
    while size >= minimum_size:
        spacing = spacing_at(size)
        style = _style(resolver, key, size, color, spacing)
        if _field_width(style, digits) <= available_width:
            return style
        size -= 2
    raise WatchfaceError(
        f"metric '{key}' cannot fit {digits} digits with the selected font"
    )


def _build_metric_fields(
    context: FaceContext, resolver: FontResolver
) -> tuple[dict[str, DigitStyle], list[NumberField]]:
    spec = context.spec
    styles: dict[str, DigitStyle] = {}
    fields: list[NumberField] = []
    for metric in spec.components.metrics:
        slot = context.profile.slots[metric.slot]
        default_color = (
            ColorRole.ACCENT if metric.id is MetricId.BATTERY else ColorRole.FOREGROUND
        )
        color = spec.palette.color(metric.color or default_color)
        if metric.id is MetricId.BATTERY:
            digits = 3
            style = _fitted_style(
                resolver,
                metric.id.value,
                22,
                16,
                color,
                digits,
                slot.width - 59,
                lambda size: 0,
            )
            field_width = _field_width(style, digits)
            x = slot.x + 34
            y = slot.y + (slot.height - style.cell_height) // 2
        else:
            digits = 5 if metric.id is MetricId.STEPS else 3
            style = _fitted_style(
                resolver,
                metric.id.value,
                46,
                24,
                color,
                digits,
                slot.width - 32,
                lambda size: 1 if size >= 30 else 0,
            )
            field_width = _field_width(style, digits)
            x = slot.right - 16 - field_width
            y = slot.bottom - 15 - style.cell_height
        styles[style.key] = style
        fields.append(
            NumberField(
                name=metric.id.value,
                role=metric.id.value,
                slot=metric.slot,
                source=context.profile.sources[metric.id.value],
                x=x,
                y=y,
                width=field_width,
                height=style.cell_height,
                digits=digits,
                blanking=True,
                alignment=2,
                style_key=style.key,
            )
        )
    return styles, fields


def validate_scene(scene: FaceScene) -> None:
    profile = scene.profile
    safe = profile.safe_area
    for field in scene.fields:
        if field.style_key not in scene.styles:
            raise WatchfaceError(f"field '{field.name}' uses an unknown style")
        if field.source not in profile.sources.values():
            raise WatchfaceError(f"field '{field.name}' uses an unknown data source")
        slot = profile.slots.get(field.slot)
        if slot is None:
            raise WatchfaceError(f"field '{field.name}' uses an unknown slot")
        if (
            field.x < max(slot.x, safe.x)
            or field.y < max(slot.y, safe.y)
            or field.right > min(slot.right, safe.right)
            or field.bottom > min(slot.bottom, safe.bottom)
        ):
            raise WatchfaceError(f"field '{field.name}' leaves its slot or safe area")
    for index, left in enumerate(scene.fields):
        for right in scene.fields[index + 1 :]:
            overlap_x = min(left.right, right.right) - max(left.x, right.x)
            overlap_y = min(left.bottom, right.bottom) - max(left.y, right.y)
            if overlap_x > 0 and overlap_y > 0:
                raise WatchfaceError(
                    f"fields '{left.name}' and '{right.name}' overlap"
                )
    for animation in scene.animations:
        if (
            animation.x < 0
            or animation.y < 0
            or animation.right > profile.width
            or animation.bottom > profile.height
        ):
            raise WatchfaceError(
                f"animation '{animation.id}' leaves the device canvas"
            )
        if len(animation.frames) < 2:
            raise WatchfaceError(
                f"animation '{animation.id}' needs at least two frames"
            )
    for image in scene.images:
        if (
            image.x < 0
            or image.y < 0
            or image.x + image.width > profile.width
            or image.y + image.height > profile.height
        ):
            raise WatchfaceError(f"image layer '{image.id}' leaves the device canvas")


def build_scene(context: FaceContext) -> FaceScene:
    _validate_slots(context)
    _validate_sources(context)
    background_path, font_path = _validate_assets(context)
    digit_template = load_digit_template(context)
    resolver = FontResolver(font_path, digit_template)
    styles: dict[str, DigitStyle] = {}
    fields: list[NumberField] = []
    for style_map, field_list in (
        _build_time_fields(context, resolver),
        _build_date_fields(context, resolver),
        _build_metric_fields(context, resolver),
    ):
        styles.update(style_map)
        fields.extend(field_list)
    scene = FaceScene(
        spec=context.spec,
        profile=context.profile,
        base_dir=context.base_dir,
        font_path=font_path,
        background_path=background_path,
        digit_template=digit_template,
        styles=styles,
        fields=tuple(fields),
        animations=load_animations(context),
        images=load_image_layers(context),
        analog=build_analog_clock(context),
        arcs=build_arcs(context),
        aod=build_aod_scene(context, font_path, digit_template),
    )
    validate_scene(scene)
    return scene


def prepare_face(spec_path: str | Path) -> FaceScene:
    return build_scene(load_context(spec_path))
