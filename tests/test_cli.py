from __future__ import annotations

from pathlib import Path

import yaml

from watchface_ai.cli import main


EXAMPLE = "examples/midnight-pulse/watchface.yaml"


def test_validate_command(capsys) -> None:
    assert main(["validate", EXAMPLE]) == 0
    assert "OK: midnight-pulse" in capsys.readouterr().out


def test_doctor_reports_local_toolchain(monkeypatch, capsys) -> None:
    monkeypatch.delenv("MICREATE_COMPILER", raising=False)
    assert main(["doctor"]) == 0
    output = capsys.readouterr().out
    assert "watchface-ai:" in output
    assert "profile: redmi-watch-5" in output
    assert "compiler: not configured" in output


def test_doctor_rejects_missing_compiler(tmp_path: Path, capsys) -> None:
    missing = tmp_path / "compile.exe"
    assert main(["doctor", "--compiler", str(missing)]) == 1
    assert "compiler: missing" in capsys.readouterr().out


def test_preview_command(tmp_path: Path) -> None:
    output = tmp_path / "preview.png"
    assert main(["preview", EXAMPLE, "-o", str(output)]) == 0
    assert output.is_file()


def test_animated_preview_outputs_gif_and_contact_sheet(
    tmp_path: Path, capsys
) -> None:
    output = tmp_path / "preview.png"
    spec = "examples/orbit-signal/watchface.yaml"
    assert main(["preview", spec, "-o", str(output)]) == 0
    assert output.is_file()
    assert (tmp_path / "preview.gif").is_file()
    assert (tmp_path / "preview-orbit-frames.png").is_file()
    printed = capsys.readouterr().out
    assert "preview.gif" in printed
    assert "preview-orbit-frames.png" in printed


def test_preview_outputs_aod_image_when_enabled(tmp_path: Path) -> None:
    output = tmp_path / "preview.png"
    spec = tmp_path / "watchface.yaml"
    with open(EXAMPLE, "r", encoding="utf-8") as source:
        data = yaml.safe_load(source)
    data["aod"] = {"show_date": True}
    spec.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    assert main(["preview", str(spec), "-o", str(output)]) == 0
    assert (tmp_path / "preview-aod.png").is_file()
