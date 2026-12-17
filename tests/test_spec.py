from __future__ import annotations

from copy import deepcopy
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from watchface_ai.spec import WatchfaceSpec, load_spec


EXAMPLE = Path("examples/midnight-pulse/watchface.yaml")


def example_data() -> dict:
    with EXAMPLE.open("r", encoding="utf-8") as file:
        return yaml.safe_load(file)


def test_load_example() -> None:
    spec = load_spec(EXAMPLE)
    assert spec.id == "midnight-pulse"
    assert spec.device == "redmi-watch-5"
    assert [metric.id.value for metric in spec.components.metrics] == [
        "steps",
        "heart_rate",
        "battery",
    ]


def test_unknown_field_is_rejected() -> None:
    data = example_data()
    data["components"]["time"]["position"] = [0, 0]
    with pytest.raises(ValidationError):
        WatchfaceSpec.model_validate(data)


def test_duplicate_metric_is_rejected() -> None:
    data = example_data()
    data["components"]["metrics"].append(deepcopy(data["components"]["metrics"][0]))
    with pytest.raises(ValidationError, match="metric ids must be unique"):
        WatchfaceSpec.model_validate(data)


@pytest.mark.parametrize("color", ["ff00aa", "#ff00aa11", "#xyzxyz"])
def test_invalid_color_is_rejected(color: str) -> None:
    data = example_data()
    data["palette"]["accent"] = color
    with pytest.raises(ValidationError):
        WatchfaceSpec.model_validate(data)


def test_invalid_preview_time_is_rejected() -> None:
    data = example_data()
    data["preview"]["time"] = "24:10"
    with pytest.raises(ValidationError, match="24-hour HH:MM"):
        WatchfaceSpec.model_validate(data)
