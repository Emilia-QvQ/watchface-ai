from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFont


@dataclass(frozen=True)
class DigitMetrics:
    width: int
    height: int
    baseline: int


@dataclass(frozen=True)
class DigitTemplate:
    width: int
    height: int
    images: tuple[Image.Image, ...]


class FontResolver:
    def __init__(
        self,
        font_path: Path | None,
        digit_template: DigitTemplate | None = None,
    ):
        self.font_path = font_path
        self.digit_template = digit_template
        self._fonts: dict[int, ImageFont.FreeTypeFont] = {}

    def font(self, size: int) -> ImageFont.FreeTypeFont:
        if size not in self._fonts:
            if self.font_path is None:
                self._fonts[size] = ImageFont.load_default(size=size)
            else:
                self._fonts[size] = ImageFont.truetype(str(self.font_path), size=size)
        return self._fonts[size]

    def digit_metrics(self, size: int) -> DigitMetrics:
        font = self.font(size)
        ascent, descent = font.getmetrics()
        if self.digit_template is not None:
            height = ascent + descent
            scale = height / self.digit_template.height
            return DigitMetrics(
                width=max(1, round(self.digit_template.width * scale)),
                height=max(1, height),
                baseline=ascent,
            )
        width = max(round(font.getlength(str(digit))) for digit in range(10))
        return DigitMetrics(width=max(width, 1), height=ascent + descent, baseline=ascent)

    def digit_atlas(self, size: int, color: str) -> list[Image.Image]:
        metrics = self.digit_metrics(size)
        if self.digit_template is not None:
            return [
                image.convert("RGBa")
                .resize((metrics.width, metrics.height), Image.Resampling.LANCZOS)
                .convert("RGBA")
                for image in self.digit_template.images
            ]
        font = self.font(size)
        fill = ImageColor.getrgb(color) + (255,)
        atlas: list[Image.Image] = []
        for digit in range(10):
            image = Image.new("RGBA", (metrics.width, metrics.height), (0, 0, 0, 0))
            draw = ImageDraw.Draw(image)
            draw.text(
                (metrics.width / 2, metrics.baseline),
                str(digit),
                font=font,
                fill=fill,
                anchor="ms",
            )
            atlas.append(image)
        return atlas
