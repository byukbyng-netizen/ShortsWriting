"""Dedicated Remotion props must preserve regional Top5 semantics."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.regional_top5_renderer import (
    RegionalTop5RenderError,
    build_regional_top5_bundle,
    load_verified_shorts_md_narrations,
    prepare_satellite_backgrounds,
)


def test_render_bundle_uses_dedicated_template_and_rank_scene_kinds(tmp_path: Path) -> None:
    audio = tmp_path / "one.mp3"
    audio.write_bytes(b"fixture")
    scenario = {
        "content_type": "regional_top5",
        "region": "동탄",
        "week": "2026-W37",
        "rank_metric": "trade_count",
        "metric_label": "거래건수",
        "header": "동탄 최근 4주 거래량 TOP5",
        "period_label": "최근 4주(2026-08-17 ~ 2026-09-13)",
        "window_days": 28,
        "rankings": [{"rank": 1, "complex_name": "동탄역포레너스", "primary_value": "6건", "detail": "평균 5억"}],
        "scenes": [{"scene_id": 1, "kind": "intro", "rankings": [], "narration": "동탄 거래건수 Top 5입니다.", "audio_path": str(audio), "subtitle_chunks": []}],
    }

    bundle = build_regional_top5_bundle(scenario)

    assert bundle["template"] == "regional_top5"
    assert bundle["header"] == "동탄 최근 4주 거래량 TOP5"
    assert bundle["metric_label"] == "거래건수"
    assert bundle["rank_metric"] == "trade_count"
    assert bundle["scenes"][0]["kind"] == "intro"
    assert bundle["scenes"][0]["audio_file"] == "/assets/temp/one.mp3"
    assert "실거래가" not in bundle["header"]


def test_renderer_loads_exactly_six_verified_shorts_md_narrations(tmp_path: Path) -> None:
    (tmp_path / "shorts.md").write_text(
        """# 검증 대본

## 훅
**화면**: thumbnail.png
**나레이션**
> \"첫 번째 검증 문장입니다.\"

## Scene 1
**화면**: body-1.png
**나레이션**
> \"두 번째 검증 문장입니다.\"

## Scene 2
**화면**: body-2.png
**나레이션**
> \"세 번째 검증 문장입니다.\"

## Scene 3
**화면**: body-3.png
**나레이션**
> \"네 번째 검증 문장입니다.\"

## Scene 4
**화면**: body-4.png
**나레이션**
> \"다섯 번째 검증 문장입니다.\"

## 클로징
**화면**: thumbnail.png
**나레이션**
> \"여섯 번째 검증 문장입니다.\"
""",
        encoding="utf-8",
    )

    narrations = load_verified_shorts_md_narrations(tmp_path)

    assert narrations == [
        "첫 번째 검증 문장입니다.",
        "두 번째 검증 문장입니다.",
        "세 번째 검증 문장입니다.",
        "네 번째 검증 문장입니다.",
        "다섯 번째 검증 문장입니다.",
        "여섯 번째 검증 문장입니다.",
    ]


def test_renderer_loads_exactly_seven_satellite_narrations_when_requested(tmp_path: Path) -> None:
    (tmp_path / "shorts.md").write_text(
        "\n\n".join(
            f"## Scene {index}\n**나레이션**\n> \"검증된 위성 장면 {index}입니다.\""
            for index in range(1, 8)
        ),
        encoding="utf-8",
    )

    narrations = load_verified_shorts_md_narrations(tmp_path, expected_scene_count=7)

    assert narrations == [f"검증된 위성 장면 {index}입니다." for index in range(1, 8)]


def test_prepare_satellite_backgrounds_validates_and_copies_rank_assets(tmp_path: Path) -> None:
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    manifest = {}
    for rank in range(1, 6):
        image = source_dir / f"rank-{rank}.png"
        image.write_bytes(f"png-{rank}".encode())
        manifest[str(rank)] = str(image)
    manifest_path = tmp_path / "satellite.json"
    manifest_path.write_text(__import__("json").dumps(manifest), encoding="utf-8")

    backgrounds = prepare_satellite_backgrounds(
        manifest_path,
        tmp_path / "assets",
        asset_prefix="/assets/regional-top5/test-render",
    )

    assert backgrounds == {rank: f"/assets/regional-top5/test-render/satellite-rank-{rank}.png" for rank in range(1, 6)}
    assert [(tmp_path / "assets" / f"satellite-rank-{rank}.png").read_bytes() for rank in range(1, 6)] == [
        f"png-{rank}".encode() for rank in range(1, 6)
    ]


def test_prepare_satellite_backgrounds_rejects_missing_rank_assets(tmp_path: Path) -> None:
    manifest_path = tmp_path / "satellite.json"
    manifest_path.write_text('{"1":"/no/such/file.png"}', encoding="utf-8")

    with pytest.raises(RegionalTop5RenderError, match="satellite.*1"):
        prepare_satellite_backgrounds(manifest_path, tmp_path / "assets", asset_prefix="/assets/x")


def test_render_bundle_preserves_rank_specific_satellite_background_file(tmp_path: Path) -> None:
    audio = tmp_path / "one.mp3"
    audio.write_bytes(b"fixture")
    scenario = {
        "content_type": "regional_top5",
        "region": "동탄",
        "week": "2026-W37",
        "rank_metric": "transaction_amount",
        "metric_label": "거래금액",
        "header": "동탄 이번 주 최고가 거래 TOP5",
        "period_label": "2026-09-07 ~ 2026-09-13",
        "window_days": 7,
        "rankings": [{"rank": 1, "complex_name": "동탄역포레너스", "primary_value": "11억", "detail": "84㎡ · 10층 · 2026-09-10"}],
        "scenes": [{
            "scene_id": 2,
            "kind": "rank_detail",
            "rank": 1,
            "rankings": [{"rank": 1, "complex_name": "동탄역포레너스", "primary_value": "11억", "detail": "84㎡ · 10층 · 2026-09-10"}],
            "background_image_file": "/assets/regional-top5/test/satellite-rank-1.png",
            "narration": "1위 상세입니다.",
            "audio_path": str(audio),
            "subtitle_chunks": [],
        }],
    }

    bundle = build_regional_top5_bundle(scenario)

    assert bundle["scenes"][0]["kind"] == "rank_detail"
    assert bundle["scenes"][0]["rank"] == 1
    assert bundle["scenes"][0]["background_image_file"] == "/assets/regional-top5/test/satellite-rank-1.png"


def _write_parsed(folder: Path) -> None:
    import json

    rankings = [
        {
            "rank": rank, "complex_name": f"단지{rank}", "district": "수지구",
            "deal_amount_display": f"{20 - rank}억", "exclusive_area_display": "84㎡",
            "floor_display": f"{rank}층", "deal_date": "2026-09-10",
        }
        for rank in range(1, 6)
    ]
    (folder / "parsed.json").write_text(json.dumps({
        "rank_metric": "transaction_amount", "week": "2026-W37", "region": "용인시",
        "period": {"label": "2026-09-07 ~ 2026-09-13", "start": "2026-09-07", "end": "2026-09-13", "window_days": 7},
        "rankings": rankings,
    }, ensure_ascii=False), encoding="utf-8")


def _write_script(folder: Path, count: int) -> None:
    (folder / "shorts.md").write_text(
        "\n\n".join(f"## Scene {i}\n**나레이션**\n> \"검증 대본 {i}\"" for i in range(1, count + 1)),
        encoding="utf-8",
    )


def test_regional_top5_tts_uses_spoken_korean_without_changing_display_narration(tmp_path: Path, monkeypatch) -> None:
    from src import regional_top5_renderer as renderer
    import types

    original = "2026-W36 수원시 2위 광교중흥에스클래스는 2026-09-05 84.97㎡ 12층이 19억 9,000만원에 거래됐어요."
    captured: list[str] = []

    def fake_audio(text, output_mp3_path, complex_name=""):
        captured.append(text)
        Path(output_mp3_path).write_bytes(b"mp3")
        return output_mp3_path, []

    monkeypatch.setitem(sys.modules, "src.tts_engine", types.SimpleNamespace(generate_scene_audio=fake_audio))
    monkeypatch.setattr(sys.modules["src"], "tts_engine", sys.modules["src.tts_engine"], raising=False)
    scenario = {"scenes": [{"scene_id": 1, "narration": original}]}

    renderer._prepare_audio(scenario, tmp_path)

    assert captured == [
        "이천이십육년 삼십육주 수원시 2위 광교중흥에스클래스는 이천이십육년 구월 오일 "
        "팔십사점구칠 평방미터 십이층이 십구억 구천만원에 거래됐어요."
    ]
    assert scenario["scenes"][0]["narration"] == original


def _stub_render_environment(monkeypatch, tmp_path: Path):
    import json
    import subprocess
    import types

    from src import regional_top5_renderer as renderer

    base = tmp_path / "base"
    (base / "remotion_renderer").mkdir(parents=True)
    monkeypatch.setattr(renderer.config, "SHORTS_BASE_DIR", base)

    def fake_audio(text, output_mp3_path, complex_name=""):
        Path(output_mp3_path).write_bytes(b"mp3")
        return output_mp3_path, []

    monkeypatch.setitem(sys.modules, "src.tts_engine", types.SimpleNamespace(generate_scene_audio=fake_audio))
    monkeypatch.setattr(sys.modules["src"], "tts_engine", sys.modules["src.tts_engine"], raising=False)

    def fake_run(command, **kwargs):
        Path(command[5]).write_bytes(b"media")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(renderer.subprocess, "run", fake_run)
    monkeypatch.setattr(renderer, "normalize_color_metadata", lambda path: None)
    return renderer, json


def test_render_entry_with_satellite_manifest_flows_rank_images_to_props(tmp_path: Path, monkeypatch) -> None:
    renderer, json = _stub_render_environment(monkeypatch, tmp_path)
    folder = tmp_path / "report"
    folder.mkdir()
    _parsed = _write_parsed(folder)
    _write_script(folder, 7)
    manifest = {}
    for rank in range(1, 6):
        image = tmp_path / f"sat-{rank}.png"
        image.write_bytes(f"png-{rank}".encode())
        manifest[str(rank)] = str(image)
    manifest_path = tmp_path / "satellite.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    result = renderer.render_regional_top5(
        folder, tmp_path / "out" / "top5.mp4", evidence_path="/evidence/parsed.json",
        manifest_dir=tmp_path / "manifest", satellite_manifest_path=manifest_path,
    )

    props = json.loads(Path(result["props_path"]).read_text(encoding="utf-8"))
    assert [scene["kind"] for scene in props["scenes"]] == [
        "ranking_board", "rank_detail", "rank_detail", "rank_detail", "rank_detail", "rank_detail", "ranking_board_outro",
    ]
    detail_scenes = props["scenes"][1:6]
    assert [scene["rank"] for scene in detail_scenes] == [1, 2, 3, 4, 5]
    prefix = f"/assets/regional-top5/{Path(result['asset_dir']).name}"
    assert [scene["background_image_file"] for scene in detail_scenes] == [
        f"{prefix}/satellite-rank-{rank}.png" for rank in range(1, 6)
    ]
    for rank in range(1, 6):
        assert (Path(result["asset_dir"]) / f"satellite-rank-{rank}.png").read_bytes() == f"png-{rank}".encode()
    assert "background_image_file" not in props["scenes"][0]
    assert "background_image_file" not in props["scenes"][6]


def test_render_entry_without_manifest_keeps_legacy_six_scene_behavior(tmp_path: Path, monkeypatch) -> None:
    renderer, json = _stub_render_environment(monkeypatch, tmp_path)
    folder = tmp_path / "report"
    folder.mkdir()
    _write_parsed(folder)
    _write_script(folder, 6)

    result = renderer.render_regional_top5(
        folder, tmp_path / "out" / "top5.mp4", evidence_path="/e.json", manifest_dir=tmp_path / "manifest"
    )

    props = json.loads(Path(result["props_path"]).read_text(encoding="utf-8"))
    assert [scene["kind"] for scene in props["scenes"]] == ["intro", "rank_pair", "rank_pair", "top_one", "board", "outro"]
    assert all("background_image_file" not in scene for scene in props["scenes"])


def test_render_entry_with_manifest_rejects_six_narrations_before_rendering(tmp_path: Path, monkeypatch) -> None:
    renderer, json = _stub_render_environment(monkeypatch, tmp_path)
    folder = tmp_path / "report"
    folder.mkdir()
    _write_parsed(folder)
    _write_script(folder, 6)
    manifest = {}
    for rank in range(1, 6):
        image = tmp_path / f"sat-{rank}.png"
        image.write_bytes(b"png")
        manifest[str(rank)] = str(image)
    manifest_path = tmp_path / "satellite.json"
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(RegionalTop5RenderError, match="7개"):
        renderer.render_regional_top5(
            folder, tmp_path / "out" / "top5.mp4", evidence_path="/e.json",
            manifest_dir=tmp_path / "manifest", satellite_manifest_path=manifest_path,
        )
    assert not (tmp_path / "out" / "top5.mp4").exists()


def test_render_entry_with_incomplete_manifest_fails_closed(tmp_path: Path, monkeypatch) -> None:
    renderer, json = _stub_render_environment(monkeypatch, tmp_path)
    folder = tmp_path / "report"
    folder.mkdir()
    _write_parsed(folder)
    _write_script(folder, 7)
    image = tmp_path / "sat-1.png"
    image.write_bytes(b"png")
    manifest_path = tmp_path / "satellite.json"
    manifest_path.write_text(json.dumps({"1": str(image)}), encoding="utf-8")

    with pytest.raises(RegionalTop5RenderError, match="satellite.*2"):
        renderer.render_regional_top5(
            folder, tmp_path / "out" / "top5.mp4", evidence_path="/e.json",
            manifest_dir=tmp_path / "manifest", satellite_manifest_path=manifest_path,
        )
    assert not (tmp_path / "out" / "top5.mp4").exists()


def test_prepare_satellite_backgrounds_rejects_invalid_json_and_non_object(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(RegionalTop5RenderError, match="satellite"):
        prepare_satellite_backgrounds(bad, tmp_path / "a", asset_prefix="/assets/x")
    listing = tmp_path / "list.json"
    listing.write_text("[]", encoding="utf-8")
    with pytest.raises(RegionalTop5RenderError, match="satellite"):
        prepare_satellite_backgrounds(listing, tmp_path / "a", asset_prefix="/assets/x")


def test_prepare_satellite_backgrounds_rejects_directory_and_unsupported_extension(tmp_path: Path) -> None:
    import json

    (tmp_path / "dir.png").mkdir()
    manifest_path = tmp_path / "satellite.json"
    manifest_path.write_text(json.dumps({"1": str(tmp_path / "dir.png")}), encoding="utf-8")
    with pytest.raises(RegionalTop5RenderError, match="satellite.*1"):
        prepare_satellite_backgrounds(manifest_path, tmp_path / "a", asset_prefix="/assets/x")

    script = tmp_path / "evil.sh"
    script.write_bytes(b"x")
    manifest_path.write_text(json.dumps({"1": str(script)}), encoding="utf-8")
    with pytest.raises(RegionalTop5RenderError, match="satellite.*1"):
        prepare_satellite_backgrounds(manifest_path, tmp_path / "a", asset_prefix="/assets/x")
