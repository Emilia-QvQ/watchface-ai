from __future__ import annotations

import re
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


HEX_COLOR = re.compile(r"^#[0-9A-Fa-f]{6}$")
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ColorRole(StrEnum):
    FOREGROUND = "foreground"
    ACCENT = "accent"
    MUTED = "muted"


class MetricId(StrEnum):
    STEPS = "steps"
    HEART_RATE = "heart_rate"
    BATTERY = "battery"


class AnimationPlacement(StrEnum):
    BEHIND = "behind"
    FRONT = "front"


class AnimationFit(StrEnum):
    CONTAIN = "contain"
    COVER = "cover"
    STRETCH = "stretch"


class PaletteSpec(StrictModel):
    base: str
    surface: str
    foreground: str
    accent: str
    muted: str

    @field_validator("base", "surface", "foreground", "accent", "muted")
    @classmethod
    def validate_color(cls, value: str) -> str:
        if not HEX_COLOR.fullmatch(value):
            raise ValueError("color must use #RRGGBB")
        return value.upper()

    def color(self, role: ColorRole) -> str:
        return getattr(self, role.value)


class BackgroundSpec(StrictModel):
    image: str | None = None
    scrim: float = Field(default=0.2, ge=0, le=0.9)
    decorations: bool = True


class DigitTemplateSpec(StrictModel):
    image: str
    columns: int = Field(default=5, ge=1, le=20)
    rows: int = Field(default=2, ge=1, le=20)
    order: str = "0123456789"

    @model_validator(mode="after")
    def validate_digit_order(self) -> DigitTemplateSpec:
        if len(self.order) != 10 or set(self.order) != set("0123456789"):
            raise ValueError("digit template order must contain 0-9 exactly once")
        if self.columns * self.rows != len(self.order):
            raise ValueError("digit template grid must contain one cell per digit")
        return self


class TypographySpec(StrictModel):
    font_file: str | None = None
    digit_template: DigitTemplateSpec | None = None


class PreviewSpec(StrictModel):
    time: str = "10:08"
    second: int = Field(default=0, ge=0, le=59)
    month: int = Field(default=12, ge=1, le=12)
    day: int = Field(default=17, ge=1, le=31)
    steps: int = Field(default=8421, ge=0, le=99999)
    heart_rate: int = Field(default=68, ge=0, le=999)
    battery: int = Field(default=87, ge=0, le=100)

    @field_validator("time")
    @classmethod
    def validate_time(cls, value: str) -> str:
        if not TIME_PATTERN.fullmatch(value):
            raise ValueError("time must use 24-hour HH:MM")
        return value


class TimeSpec(StrictModel):
    slot: Literal["time"] = "time"
    color: ColorRole = ColorRole.FOREGROUND


class DateSpec(StrictModel):
    slot: Literal["date"] = "date"
    color: ColorRole = ColorRole.MUTED


class MetricSpec(StrictModel):
    id: MetricId
    slot: Literal["card-left", "card-right", "battery"]
    color: ColorRole | None = None


class AnimationBox(StrictModel):
    x: int
    y: int
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class AnimationSpec(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,31}$")
    source: str
    layer: AnimationPlacement = AnimationPlacement.BEHIND
    fit: AnimationFit = AnimationFit.CONTAIN
    frame_ms: int = Field(default=90, ge=20, le=2000)
    repeat: int = Field(default=0, ge=0, le=999)
    box: AnimationBox | None = None


class ImageLayerSpec(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,31}$")
    source: str
    layer: AnimationPlacement = AnimationPlacement.BEHIND
    fit: AnimationFit = AnimationFit.CONTAIN
    opacity: float = Field(default=1, ge=0, le=1)
    box: AnimationBox | None = None


class AodSpec(StrictModel):
    background: str = "#000000"
    foreground: str = "#D8D8D8"
    muted: str = "#707070"
    show_date: bool = True
    use_digit_template: bool = False

    @field_validator("background", "foreground", "muted")
    @classmethod
    def validate_color(cls, value: str) -> str:
        if not HEX_COLOR.fullmatch(value):
            raise ValueError("color must use #RRGGBB")
        return value.upper()


class AnalogSpec(StrictModel):
    center_x: int
    center_y: int
    radius: int = Field(default=100, ge=40, le=215)
    hour_color: ColorRole = ColorRole.FOREGROUND
    minute_color: ColorRole = ColorRole.FOREGROUND
    second_color: ColorRole = ColorRole.ACCENT
    show_seconds: bool = True
    smooth: bool = True
    show_dial: bool = True


class ArcSpec(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,31}$")
    source: MetricId
    center_x: int
    center_y: int
    radius: int = Field(ge=12, le=210)
    thickness: int = Field(default=6, ge=2, le=28)
    start_angle: int = Field(default=-120, ge=-360, le=360)
    end_angle: int = Field(default=120, ge=-360, le=360)
    min_value: float = 0
    max_value: float | None = None
    color: ColorRole = ColorRole.ACCENT
    track_color: ColorRole = ColorRole.MUTED
    flat_caps: bool = False
    render_mode: Literal["image_list", "native"] = "image_list"

    @model_validator(mode="after")
    def validate_arc_range(self) -> ArcSpec:
        maximum = self.max_value
        if maximum is not None and maximum <= self.min_value:
            raise ValueError("arc max_value must be greater than min_value")
        if self.start_angle == self.end_angle:
            raise ValueError("arc start_angle and end_angle must differ")
        return self


class ComponentsSpec(StrictModel):
    time: TimeSpec | None = None
    date: DateSpec | None = None
    metrics: tuple[MetricSpec, ...] = ()

    @model_validator(mode="after")
    def validate_unique_metrics(self) -> ComponentsSpec:
        ids = [metric.id for metric in self.metrics]
        if len(ids) != len(set(ids)):
            raise ValueError("metric ids must be unique")
        return self


class WatchfaceSpec(StrictModel):
    version: Literal[1] = 1
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{1,47}$")
    name: str = Field(min_length=1, max_length=40)
    device: Literal["redmi-watch-5"]
    layout: Literal[
        "hero", "invert", "banner", "poster", "poster-compact"
    ] = "hero"
    palette: PaletteSpec
    background: BackgroundSpec = BackgroundSpec()
    typography: TypographySpec = TypographySpec()
    preview: PreviewSpec = PreviewSpec()
    components: ComponentsSpec
    analog: AnalogSpec | None = None
    arcs: tuple[ArcSpec, ...] = ()
    animations: tuple[AnimationSpec, ...] = ()
    images: tuple[ImageLayerSpec, ...] = ()
    aod: AodSpec | None = None

    @model_validator(mode="after")
    def validate_unique_animations(self) -> WatchfaceSpec:
        if self.components.time is None and self.analog is None:
            raise ValueError("a watchface needs digital time, analog time, or both")
        ids = [animation.id for animation in self.animations]
        if len(ids) != len(set(ids)):
            raise ValueError("animation ids must be unique")
        image_ids = [image.id for image in self.images]
        if len(image_ids) != len(set(image_ids)):
            raise ValueError("image layer ids must be unique")
        arc_ids = [arc.id for arc in self.arcs]
        if len(arc_ids) != len(set(arc_ids)):
            raise ValueError("arc ids must be unique")
        return self


def load_spec(path: str | Path) -> WatchfaceSpec:
    spec_path = Path(path).resolve()
    with spec_path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    if not isinstance(data, dict):
        raise ValueError("watchface document must be a YAML mapping")
    return WatchfaceSpec.model_validate(data)
