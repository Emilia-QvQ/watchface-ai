from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageStat

from .errors import WatchfaceError
from .fonts import DigitTemplate
from .scene import FaceContext


def _resolve_template(base_dir: Path, relative: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute():
        raise WatchfaceError("digit template image must be a relative path")
    root = base_dir.resolve()
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise WatchfaceError("digit template image must stay inside the watchface directory")
    if not resolved.is_file():
        raise WatchfaceError(f"digit template image does not exist: {relative}")
    return resolved


def _background_color(image: Image.Image) -> tuple[int, int, int]:
    width, height = image.size
    patches = [
        image.crop((0, 0, 24, 24)),
        image.crop((width - 24, 0, width, 24)),
        image.crop((0, height - 24, 24, height)),
        image.crop((width - 24, height - 24, width, height)),
    ]
    channels = list(zip(*(ImageStat.Stat(patch).median for patch in patches)))
    return tuple(round(sum(values) / len(values)) for values in channels)


def _extract_cell(
    cell: Image.Image,
    background: tuple[int, int, int],
) -> Image.Image:
    difference = _difference_map(
        cell,
        background,
    )

    def alpha_value(value: int) -> int:
        if value <= 18:
            return 0
        if value >= 42:
            return 255
        return round((value - 18) * 255 / 24)

    alpha = difference.point(alpha_value)
    bbox = alpha.getbbox()
    if bbox is None:
        raise WatchfaceError("digit template contains an empty grid cell")
    rgba = cell.convert("RGBA")
    rgba.putalpha(alpha)
    return rgba.crop(bbox)


def _difference_map(
    image: Image.Image,
    background: tuple[int, int, int],
) -> Image.Image:
    difference = ImageChops.difference(
        image,
        Image.new("RGB", image.size, background),
    )
    red, green, blue = difference.split()
    return ImageChops.lighter(ImageChops.lighter(red, green), blue)


def _column_blocks(image: Image.Image, columns: int) -> list[tuple[int, int]]:
    width, height = image.size
    binary = image.point(lambda value: 255 if value > 18 else 0)
    pixels = binary.load()
    active: list[bool] = []
    for x in range(width):
        count = 0
        for y in range(height):
            if pixels[x, y]:
                count += 1
        active.append(count > 2)
    blocks: list[tuple[int, int]] = []
    start = None
    for x, value in enumerate(active):
        if value and start is None:
            start = x
        if start is not None and (not value or x == width - 1):
            end = x if not value else x + 1
            if end - start > 8:
                blocks.append((start, end))
            start = None
    if len(blocks) != columns:
        raise WatchfaceError(
            f"digit template row contains {len(blocks)} glyphs; expected {columns}"
        )
    return blocks


def load_digit_template(context: FaceContext) -> DigitTemplate | None:
    definition = context.spec.typography.digit_template
    if definition is None:
        return None
    path = _resolve_template(context.base_dir, definition.image)
    try:
        with Image.open(path) as source:
            image = source.convert("RGB")
    except Exception as error:
        raise WatchfaceError(
            f"digit template image cannot be read: {error}"
        ) from error

    width, height = image.size
    background = _background_color(image)
    extracted: dict[str, Image.Image] = {}
    for row in range(definition.rows):
        top = round(row * height / definition.rows)
        bottom = round((row + 1) * height / definition.rows)
        row_image = image.crop((0, top, width, bottom))
        blocks = _column_blocks(
            _difference_map(row_image, background),
            definition.columns,
        )
        for column, (left, right) in enumerate(blocks):
            cell = image.crop((left, top, right, bottom))
            index = row * definition.columns + column
            extracted[definition.order[index]] = _extract_cell(cell, background)

    max_width = max(image.width for image in extracted.values())
    max_height = max(image.height for image in extracted.values())
    cell_width = max_width + 2
    cell_height = max_height + 2
    normalized: list[Image.Image] = []
    for digit in "0123456789":
        glyph = extracted[digit]
        canvas = Image.new("RGBA", (cell_width, cell_height), (0, 0, 0, 0))
        x = (cell_width - glyph.width) // 2
        y = cell_height - glyph.height - 1
        canvas.alpha_composite(glyph, (x, y))
        normalized.append(canvas)
    return DigitTemplate(
        width=cell_width,
        height=cell_height,
        images=tuple(normalized),
    )
