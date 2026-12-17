from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL.Image import Image as PilImage

from .fonts import DigitTemplate
from .profile import DeviceProfile
from .spec import AnimationPlacement, WatchfaceSpec


@dataclass(frozen=True)
class FaceContext:
    spec: WatchfaceSpec
    profile: DeviceProfile
    base_dir: Path


@dataclass(frozen=True)
class DigitStyle:
    key: str
    size: int
    color: str
    spacing: int
    cell_width: int
    cell_height: int
    baseline: int

    @property
    def field_step(self) -> int:
        return self.cell_width + self.spacing


@dataclass(frozen=True)
class NumberField:
    name: str
    role: str
    slot: str
    source: str
    x: int
    y: int
    width: int
    height: int
    digits: int
    blanking: bool
    alignment: int
    style_key: str

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True)
class AnimationElement:
    id: str
    layer: AnimationPlacement
    source_path: Path
    x: int
    y: int
    width: int
    height: int
    frame_ms: int
    repeat: int
    frames: tuple[PilImage, ...]

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True)
class ImageLayer:
    id: str
    layer: AnimationPlacement
    source_path: Path
    x: int
    y: int
    width: int
    height: int
    image: PilImage


@dataclass(frozen=True)
class AnalogClock:
    center_x: int
    center_y: int
    radius: int
    dial: PilImage
    hour_hand: PilImage
    minute_hand: PilImage
    second_hand: PilImage | None
    smooth: bool
    show_dial: bool

    @property
    def x(self) -> int:
        return self.center_x - self.radius

    @property
    def y(self) -> int:
        return self.center_y - self.radius

    @property
    def width(self) -> int:
        return self.radius * 2

    @property
    def height(self) -> int:
        return self.radius * 2


@dataclass(frozen=True)
class ProgressArc:
    id: str
    source: str
    center_x: int
    center_y: int
    radius: int
    thickness: int
    start_angle: int
    end_angle: int
    min_value: float
    max_value: float
    flat_caps: bool
    render_mode: str
    track: PilImage
    brush: PilImage
    progress: PilImage
    image_frames: tuple[tuple[int, PilImage], ...] = ()

    @property
    def width(self) -> int:
        return (self.radius + self.thickness) * 2

    @property
    def height(self) -> int:
        return self.width

    @property
    def x(self) -> int:
        return self.center_x - self.width // 2

    @property
    def y(self) -> int:
        return self.center_y - self.height // 2


@dataclass(frozen=True)
class AodScene:
    width: int
    height: int
    device_type: str
    background: str
    foreground: str
    muted: str
    font_path: Path | None
    digit_template: DigitTemplate | None
    time: str
    month: int
    day: int
    styles: dict[str, DigitStyle]
    fields: tuple[NumberField, ...]


@dataclass(frozen=True)
class FaceScene:
    spec: WatchfaceSpec
    profile: DeviceProfile
    base_dir: Path
    font_path: Path | None
    digit_template: DigitTemplate | None
    background_path: Path | None
    styles: dict[str, DigitStyle]
    fields: tuple[NumberField, ...]
    animations: tuple[AnimationElement, ...] = ()
    images: tuple[ImageLayer, ...] = ()
    analog: AnalogClock | None = None
    arcs: tuple[ProgressArc, ...] = ()
    aod: AodScene | None = None
