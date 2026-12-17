from __future__ import annotations

from importlib.resources import files

import yaml
from pydantic import BaseModel, ConfigDict, Field


class ProfileModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Rect(ProfileModel):
    x: int
    y: int
    width: int = Field(gt=0)
    height: int = Field(gt=0)

    @property
    def right(self) -> int:
        return self.x + self.width

    @property
    def bottom(self) -> int:
        return self.y + self.height


class AnimationLimits(ProfileModel):
    max_frames_per_layer: int = Field(gt=0)
    max_total_frames: int = Field(gt=0)
    min_frame_ms: int = Field(gt=0)
    max_frame_ms: int = Field(gt=0)


class DeviceProfile(ProfileModel):
    id: str
    label: str
    device_type: str
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    compile_id: str
    safe_area: Rect
    slots: dict[str, Rect]
    layout_overrides: dict[str, dict[str, Rect]] = {}
    layout_text_sizes: dict[str, dict[str, int]] = {}
    text_sizes: dict[str, int] = {}
    sources: dict[str, str]
    animation: AnimationLimits


def load_profile(device_id: str) -> DeviceProfile:
    resource = files("watchface_ai").joinpath("profiles", f"{device_id}.yaml")
    data = yaml.safe_load(resource.read_text(encoding="utf-8"))
    return DeviceProfile.model_validate(data)
