from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from watchface_ai.errors import WatchfaceError
from watchface_ai.layout import prepare_face
from watchface_ai.spec import WatchfaceSpec


SPEC = Path("examples/digit-template-demo/watchface.yaml")


def test_digit_template_extracts_ten_transparent_glyphs() -> None:
    scene = prepare_face(SPEC)
    template = scene.digit_template
    assert template is not None
    assert len(template.images) == 10
    assert template.width == 167
    assert template.height == 278
    assert all(image.size == (167, 278) for image in template.images)
    for image in template.images:
        assert image.mode == "RGBA"
        assert image.getpixel((0, 0))[3] == 0
        assert image.getchannel("A").getextrema()[1] == 255
    assert scene.aod is not None
    assert scene.aod.digit_template is None


def test_digit_template_order_must_cover_zero_to_nine(tmp_path: Path) -> None:
    data = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    data["typography"]["digit_template"]["order"] = "0000000000"
    with pytest.raises(ValidationError, match="0-9 exactly once"):
        WatchfaceSpec.model_validate(data)


def test_digit_template_grid_must_match_order(tmp_path: Path) -> None:
    data = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    data["typography"]["digit_template"]["rows"] = 3
    with pytest.raises(ValidationError, match="one cell per digit"):
        WatchfaceSpec.model_validate(data)


def test_missing_digit_template_is_rejected(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    data = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    data["typography"]["digit_template"]["image"] = "assets/missing.jpg"
    path = tmp_path / "watchface.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    with pytest.raises(WatchfaceError, match="does not exist"):
        prepare_face(path)
