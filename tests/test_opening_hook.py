import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_parser import export_shorts_seo_metadata
from src.opening_hook import (
    coerce_opening_hook,
    normalize_opening_hook,
    resolve_opening_hook,
)
from src import config
from src import video_engine

ROOT = Path(__file__).resolve().parents[1]

HOOK = {
    "region_label": "수원 영통",
    "price_label": "9.48억",
    "badge": "신고가",
    "change_label": "",
    "line": "9.48억 신고가",
}


def test_normalize_opening_hook_keeps_contract_fields():
    raw = {**HOOK, "extra": "버려짐", "region_label": "  수원 영통  "}

    assert normalize_opening_hook(raw) == HOOK


def test_normalize_opening_hook_blank_payload_is_absent():
    assert normalize_opening_hook(None) is None
    assert normalize_opening_hook({}) is None
    assert normalize_opening_hook({key: "  " for key in HOOK}) is None


def test_normalize_opening_hook_rejects_malformed_values():
    with pytest.raises(ValueError, match="객체"):
        normalize_opening_hook(["9.48억"])
    with pytest.raises(ValueError, match="price_label"):
        normalize_opening_hook({**HOOK, "price_label": 948000000})
    assert coerce_opening_hook({**HOOK, "badge": 1}) is None
    assert coerce_opening_hook(None) is None


def test_resolve_reads_explicit_json_file_including_bom(tmp_path: Path):
    path = tmp_path / "hook.json"
    path.write_text("\ufeff" + json.dumps(HOOK, ensure_ascii=False), encoding="utf-8")

    hook, warning = resolve_opening_hook(str(path), tmp_path)

    assert warning is None
    assert hook == HOOK


def test_resolve_ignores_missing_and_invalid_explicit_file(tmp_path: Path):
    missing, missing_warning = resolve_opening_hook(str(tmp_path / "missing.json"), tmp_path)
    assert missing is None
    assert missing_warning and "무시" in missing_warning

    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    hook, warning = resolve_opening_hook(str(broken), tmp_path)
    assert hook is None
    assert warning and "무시" in warning

    array_file = tmp_path / "array.json"
    array_file.write_text("[1]", encoding="utf-8")
    hook, warning = resolve_opening_hook(str(array_file), tmp_path)
    assert hook is None
    assert warning and "객체" in warning


def test_resolve_explicit_file_does_not_fall_back_to_meta(tmp_path: Path):
    meta_hook = {**HOOK, "price_label": "8억", "line": "8억"}
    (tmp_path / "meta.json").write_text(
        json.dumps({"opening_hook": meta_hook}, ensure_ascii=False),
        encoding="utf-8",
    )
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")

    hook, warning = resolve_opening_hook(str(broken), tmp_path)

    assert hook is None
    assert warning and "무시" in warning


def test_resolve_reads_meta_json_when_cli_omitted(tmp_path: Path):
    (tmp_path / "meta.json").write_text(
        json.dumps({"property": {"complex_name": "그대로"}, "opening_hook": HOOK}, ensure_ascii=False),
        encoding="utf-8",
    )

    hook, warning = resolve_opening_hook(None, tmp_path)

    assert warning is None
    assert hook == HOOK


def test_resolve_ignores_malformed_meta_hook_without_failing(tmp_path: Path):
    (tmp_path / "meta.json").write_text(
        json.dumps({"opening_hook": {"price_label": 1}}),
        encoding="utf-8",
    )

    hook, warning = resolve_opening_hook(None, tmp_path)

    assert hook is None
    assert warning and "meta.json" in warning

    (tmp_path / "meta.json").write_text("{", encoding="utf-8")
    hook, warning = resolve_opening_hook(None, tmp_path)
    assert hook is None
    assert warning is None


def test_cli_help_includes_opening_hook_json():
    result = subprocess.run(
        [sys.executable, "-m", "src.main", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert "--opening-hook-json" in result.stdout


def _write_meta(folder: Path) -> None:
    (folder / "meta.json").write_text(
        '{"property":{"complex_name":"테스트단지","exclusive_area_m2":84.98},'
        '"trade":{"price_krw":948000000,"deal_date":"2026-09-19","floor":12}}',
        encoding="utf-8",
    )


def test_manifest_records_hook_without_changing_seo_text(tmp_path: Path):
    _write_meta(tmp_path)
    plain_txt = tmp_path / "plain_shorts.txt"
    hooked_txt = tmp_path / "hooked_shorts.txt"

    export_shorts_seo_metadata(tmp_path, plain_txt)
    export_shorts_seo_metadata(tmp_path, hooked_txt, opening_hook={**HOOK, "extra": "nope"})

    assert hooked_txt.read_text(encoding="utf-8") == plain_txt.read_text(encoding="utf-8")
    plain_manifest = json.loads(plain_txt.with_suffix(".json").read_text(encoding="utf-8"))
    hooked_manifest = json.loads(hooked_txt.with_suffix(".json").read_text(encoding="utf-8"))
    assert "opening_hook" not in plain_manifest
    assert hooked_manifest["opening_hook"] == HOOK
    for key in ("title", "description", "tags"):
        assert hooked_manifest[key] == plain_manifest[key]


def test_manifest_omits_malformed_hook(tmp_path: Path):
    _write_meta(tmp_path)
    txt = tmp_path / "shorts.txt"

    export_shorts_seo_metadata(tmp_path, txt, opening_hook={"badge": 1})

    manifest = json.loads(txt.with_suffix(".json").read_text(encoding="utf-8"))
    assert "opening_hook" not in manifest


def _scene_files(tmp_path: Path) -> dict:
    image = tmp_path / "shots" / "card.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"png")
    (image.parent / "complex-photo.jpg").write_bytes(b"jpg")
    audio = tmp_path / "audio" / "temp_scene_1.mp3"
    audio.parent.mkdir()
    audio.write_bytes(b"mp3")
    return {
        "header_title": "테스트단지 | 30평형 | 9.48억",
        "scenes": [
            {
                "scene_id": 1,
                "topic": "intro",
                "caption": "캡션",
                "narration": "나레이션",
                "image_file": str(image),
                "audio_path": str(audio),
                "subtitle_chunks": [{"start": 0.0, "end": 3.0, "text": "자막은 아래에 남는다"}],
            }
        ],
    }


def _render(tmp_path: Path, monkeypatch, report_data: dict, opening_hook):
    base = tmp_path / "shorts-base"
    monkeypatch.setattr(config, "SHORTS_BASE_DIR", base)
    monkeypatch.setattr(
        video_engine.subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args=args[:1], returncode=0, stdout="", stderr=""),
    )
    video_engine.render_shorts_video(
        report_data,
        str(tmp_path / "out" / "sample_shorts.mp4"),
        opening_hook=opening_hook,
    )
    bundle_path = base / "assets" / "temp" / "input_bundle.json"
    assert bundle_path.is_file()
    return json.loads(bundle_path.read_text(encoding="utf-8"))


def test_render_writes_opening_hook_into_input_bundle(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("SHORTS_TEMPLATE", "growth")

    bundle = _render(tmp_path, monkeypatch, _scene_files(tmp_path), {**HOOK, "ignored": True})

    assert bundle["template"] == "growth"
    assert bundle["opening_hook"] == HOOK
    assert bundle["scenes"][0]["scene_id"] == 1
    assert bundle["scenes"][0]["image_file"] == "/images/card.png"
    assert bundle["scenes"][0]["audio_file"] == "/assets/temp/temp_scene_1.mp3"
    assert bundle["scenes"][0]["subtitle_chunks"][0]["text"] == "자막은 아래에 남는다"
    assert "수원 영통" in (tmp_path / "shorts-base" / "assets" / "temp" / "input_bundle.json").read_text(encoding="utf-8")


def test_render_omits_opening_hook_when_absent_or_malformed(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("SHORTS_TEMPLATE", raising=False)
    report_data = _scene_files(tmp_path)

    absent = _render(tmp_path, monkeypatch, report_data, None)
    assert absent["template"] == "report"
    assert "opening_hook" not in absent
    assert list(absent) == ["header_title", "template", "scenes"]

    malformed = _render(tmp_path, monkeypatch, report_data, {"price_label": 9.48, "badge": "신고가"})
    assert "opening_hook" not in malformed
    assert malformed["scenes"] == absent["scenes"]
