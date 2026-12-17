from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from PIL import Image

from watchface_ai.errors import WatchfaceError
from watchface_ai.layout import prepare_face
from watchface_ai.render import render_preview


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def write_variant(tmp_path: Path, change) -> Path:
    with EXAMPLE.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)
    change(data)
    target = tmp_path / "watchface.yaml"
    target.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return target


def test_layout_uses_semantic_sources() -> None:
    scene = prepare_face(EXAMPLE)
    fields = {field.role: field for field in scene.fields}
    assert fields["hour"].source == "0811"
    assert fields["minute"].source == "1011"
    assert fields["steps"].source == "0821"
    assert fields["heart_rate"].source == "0822"
    assert fields["battery"].source == "0841"
    assert fields["steps"].digits == 5
    assert fields["heart_rate"].digits == 3
    assert fields["battery"].blanking is True


def test_all_fields_stay_inside_their_slots() -> None:
    scene = prepare_face(EXAMPLE)
    for field in scene.fields:
        slot = scene.profile.slots[field.slot]
        assert slot.x <= field.x < field.right <= slot.right
        assert slot.y <= field.y < field.bottom <= slot.bottom


def test_duplicate_slot_is_rejected(tmp_path: Path) -> None:
    def change(data: dict) -> None:
        data["components"]["metrics"][1]["slot"] = "card-left"

    path = write_variant(tmp_path, change)
    with pytest.raises(WatchfaceError, match="used more than once"):
        prepare_face(path)


def test_metric_cannot_use_wrong_slot(tmp_path: Path) -> None:
    def change(data: dict) -> None:
        data["components"]["metrics"][0]["slot"] = "battery"

    path = write_variant(tmp_path, change)
    with pytest.raises(WatchfaceError, match="cannot use slot 'battery'"):
        prepare_face(path)


def test_asset_path_cannot_escape_project(tmp_path: Path) -> None:
    def change(data: dict) -> None:
        data["background"]["image"] = "../outside.png"

    path = write_variant(tmp_path, change)
    with pytest.raises(WatchfaceError, match="must stay inside"):
        prepare_face(path)


def test_background_image_is_resolved(tmp_path: Path) -> None:
    def change(data: dict) -> None:
        data["background"]["image"] = "assets/background.png"

    path = write_variant(tmp_path, change)
    assets = tmp_path / "assets"
    assets.mkdir()
    Image.new("RGB", (900, 1200), "#163652").save(assets / "background.png")
    scene = prepare_face(path)
    assert scene.background_path == (assets / "background.png").resolve()
    assert render_preview(scene).size == (432, 514)


def test_invert_layout_moves_cards_above_time(tmp_path: Path) -> None:
    def change(data: dict) -> None:
        data["layout"] = "invert"

    path = write_variant(tmp_path, change)
    scene = prepare_face(path)
    assert scene.profile.slots["card-left"].y == 94
    assert scene.profile.slots["time"].y == 278
    fields = {field.role: field for field in scene.fields}
    assert fields["steps"].bottom < fields["hour"].y
    assert fields["day"].y > fields["minute"].bottom
    assert render_preview(scene).size == (432, 514)


def test_banner_layout_places_time_and_date_in_top_band(tmp_path: Path) -> None:
    def change(data: dict) -> None:
        data["layout"] = "banner"
        data["background"]["decorations"] = False
        data["components"]["metrics"] = []

    path = write_variant(tmp_path, change)
    scene = prepare_face(path)
    fields = {field.role: field for field in scene.fields}
    assert fields["hour"].y == 17
    assert fields["minute"].bottom <= 134
    assert fields["month"].y >= 134
    assert fields["day"].bottom < 176
    assert render_preview(scene).size == (432, 514)


def test_poster_layout_keeps_only_time_in_top_band(tmp_path: Path) -> None:
    source = Path("examples/digit-template-demo/watchface.yaml")
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data["layout"] = "poster"
    data["components"].pop("date", None)
    target = tmp_path / "assets" / "navy-gold-digits.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((source.parent / "assets" / "navy-gold-digits.jpg").read_bytes())
    path = tmp_path / "watchface.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    assert [field.role for field in scene.fields] == ["hour", "minute"]
    assert scene.fields[0].y >= 34
    assert scene.fields[0].bottom <= 154


def test_poster_compact_adds_date_above_compact_time(tmp_path: Path) -> None:
    source = Path("examples/digit-template-demo/watchface.yaml")
    data = yaml.safe_load(source.read_text(encoding="utf-8"))
    data["layout"] = "poster-compact"
    target = tmp_path / "assets" / "navy-gold-digits.jpg"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((source.parent / "assets" / "navy-gold-digits.jpg").read_bytes())
    path = tmp_path / "watchface.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    scene = prepare_face(path)
    fields = {field.role: field for field in scene.fields}
    assert fields["hour"].bottom < fields["month"].y
    assert fields["minute"].bottom < fields["day"].y
    assert scene.styles["time"].size == 84
    assert scene.styles["date"].size == 24
