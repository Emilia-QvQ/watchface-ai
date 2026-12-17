from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageOps

from .errors import WatchfaceError
from .scene import AnimationElement, FaceContext, ImageLayer
from .spec import AnimationFit, AnimationSpec


IMAGE_EXTENSIONS = {".apng", ".gif", ".png", ".webp"}


def _natural_key(value: str) -> list[int | str]:
    return [
        int(part) if part.isdigit() else part.lower()
        for part in re.split(r"(\d+)", value)
    ]


def _resolve_source(base_dir: Path, relative: str, animation_id: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute():
        raise WatchfaceError(
            f"animation '{animation_id}' source must be relative to the watchface"
        )
    root = base_dir.resolve()
    resolved = (root / candidate).resolve()
    if not resolved.is_relative_to(root):
        raise WatchfaceError(
            f"animation '{animation_id}' source must stay inside the watchface directory"
        )
    if not resolved.exists():
        raise WatchfaceError(
            f"animation '{animation_id}' source does not exist: {relative}"
        )
    return resolved


def _load_file_frames(path: Path, animation_id: str, limit: int) -> list[Image.Image]:
    if path.suffix.lower() not in IMAGE_EXTENSIONS:
        raise WatchfaceError(
            f"animation '{animation_id}' uses an unsupported file type: {path.suffix}"
        )
    try:
        with Image.open(path) as source:
            frame_count = int(getattr(source, "n_frames", 1))
            if frame_count < 2:
                raise WatchfaceError(
                    f"animation '{animation_id}' source contains only one frame"
                )
            if frame_count > limit:
                raise WatchfaceError(
                    f"animation '{animation_id}' has {frame_count} frames; "
                    f"the device limit is {limit}"
                )
            frames: list[Image.Image] = []
            for index in range(frame_count):
                source.seek(index)
                frames.append(source.convert("RGBA").copy())
            return frames
    except WatchfaceError:
        raise
    except Exception as error:
        raise WatchfaceError(
            f"animation '{animation_id}' source cannot be read: {error}"
        ) from error


def _load_directory_frames(
    folder: Path, animation_id: str, limit: int
) -> list[Image.Image]:
    paths = sorted(
        (
            path
            for path in folder.iterdir()
            if path.is_file() and path.suffix.lower() == ".png"
        ),
        key=lambda path: _natural_key(path.name),
    )
    if len(paths) < 2:
        raise WatchfaceError(
            f"animation '{animation_id}' directory needs at least two PNG frames"
        )
    if len(paths) > limit:
        raise WatchfaceError(
            f"animation '{animation_id}' has {len(paths)} frames; "
            f"the device limit is {limit}"
        )
    frames: list[Image.Image] = []
    try:
        for path in paths:
            with Image.open(path) as image:
                frames.append(image.convert("RGBA").copy())
    except Exception as error:
        raise WatchfaceError(
            f"animation '{animation_id}' frames cannot be read: {error}"
        ) from error
    return frames


def _fit_image(
    source: Image.Image,
    fit: AnimationFit,
    width: int,
    height: int,
) -> Image.Image:
    if fit is AnimationFit.COVER:
        return ImageOps.fit(
            source,
            (width, height),
            method=Image.Resampling.LANCZOS,
        )
    if fit is AnimationFit.STRETCH:
        return source.resize((width, height), Image.Resampling.LANCZOS)
    resized = ImageOps.contain(
        source,
        (width, height),
        method=Image.Resampling.LANCZOS,
    )
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.alpha_composite(
        resized,
        ((width - resized.width) // 2, (height - resized.height) // 2),
    )
    return canvas


def load_animations(context: FaceContext) -> tuple[AnimationElement, ...]:
    spec = context.spec
    profile = context.profile
    limits = profile.animation
    elements: list[AnimationElement] = []
    total_frames = 0
    for animation in spec.animations:
        if not limits.min_frame_ms <= animation.frame_ms <= limits.max_frame_ms:
            raise WatchfaceError(
                f"animation '{animation.id}' frame_ms {animation.frame_ms} is outside "
                f"{limits.min_frame_ms}..{limits.max_frame_ms}"
            )
        source_path = _resolve_source(context.base_dir, animation.source, animation.id)
        if source_path.is_dir():
            source_frames = _load_directory_frames(
                source_path, animation.id, limits.max_frames_per_layer
            )
        else:
            source_frames = _load_file_frames(
                source_path, animation.id, limits.max_frames_per_layer
            )
        total_frames += len(source_frames)
        if total_frames > limits.max_total_frames:
            raise WatchfaceError(
                f"animations use {total_frames} frames in total; "
                f"the device limit is {limits.max_total_frames}"
            )
        if animation.box is None:
            x, y = 0, 0
            width, height = profile.width, profile.height
        else:
            x, y = animation.box.x, animation.box.y
            width, height = animation.box.width, animation.box.height
            if x < 0 or y < 0 or x + width > profile.width or y + height > profile.height:
                raise WatchfaceError(
                    f"animation '{animation.id}' box leaves the {profile.width}x"
                    f"{profile.height} canvas"
                )
        frames = tuple(
            _fit_image(frame, animation.fit, width, height)
            for frame in source_frames
        )
        elements.append(
            AnimationElement(
                id=animation.id,
                layer=animation.layer,
                source_path=source_path,
                x=x,
                y=y,
                width=width,
                height=height,
                frame_ms=animation.frame_ms,
                repeat=animation.repeat,
                frames=frames,
            )
        )
    return tuple(elements)


def load_image_layers(context: FaceContext) -> tuple[ImageLayer, ...]:
    profile = context.profile
    elements: list[ImageLayer] = []
    for layer in context.spec.images:
        source_path = _resolve_source(context.base_dir, layer.source, layer.id)
        if source_path.is_dir():
            raise WatchfaceError(
                f"image layer '{layer.id}' source must be a single image file"
            )
        if source_path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp"}:
            raise WatchfaceError(
                f"image layer '{layer.id}' uses an unsupported file type: "
                f"{source_path.suffix}"
            )
        try:
            with Image.open(source_path) as source:
                source.seek(0)
                original = source.convert("RGBA").copy()
        except Exception as error:
            raise WatchfaceError(
                f"image layer '{layer.id}' cannot be read: {error}"
            ) from error
        if layer.box is None:
            x, y = 0, 0
            width, height = profile.width, profile.height
        else:
            x, y = layer.box.x, layer.box.y
            width, height = layer.box.width, layer.box.height
            if x < 0 or y < 0 or x + width > profile.width or y + height > profile.height:
                raise WatchfaceError(
                    f"image layer '{layer.id}' box leaves the {profile.width}x"
                    f"{profile.height} canvas"
                )
        fitted = _fit_image(original, layer.fit, width, height)
        if layer.opacity < 1:
            alpha = fitted.getchannel("A").point(
                lambda value: round(value * layer.opacity)
            )
            fitted.putalpha(alpha)
        elements.append(
            ImageLayer(
                id=layer.id,
                layer=layer.layer,
                source_path=source_path,
                x=x,
                y=y,
                width=width,
                height=height,
                image=fitted,
            )
        )
    return tuple(elements)
