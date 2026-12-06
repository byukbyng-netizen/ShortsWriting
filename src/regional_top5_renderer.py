"""Dedicated renderer for regional Top5 evidence payloads.

This path deliberately bypasses the single-trade ``src.main`` fallback model.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import uuid
from pathlib import Path
from typing import Any

from src import config
from src.data_parser import parse_shorts_md, prepare_regional_top5_tts_text
from src.rank_metadata import build_rank_metadata, export_rank_manifest
from src.regional_top5 import build_regional_top5_scenario
from src.video_engine import normalize_color_metadata


class RegionalTop5RenderError(RuntimeError):
    """Regional Top5 render failed before a usable MP4 was produced."""


SATELLITE_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def load_verified_shorts_md_narrations(folder: Path, *, expected_scene_count: int = 6) -> list[str]:
    """Read the reviewed narration lines from a Regional Top5 ``shorts.md``.

    Regional ranking visuals and numeric fields remain evidence-derived; only
    narration is sourced from the reviewed script. Missing or malformed scripts
    must stop rendering instead of reverting to a generic narration template.
    Legacy six-scene artifacts and the opt-in seven-scene satellite mode share
    this loader via ``expected_scene_count``.
    """
    shorts_md_path = folder / "shorts.md"
    if not shorts_md_path.is_file():
        raise RegionalTop5RenderError(f"shorts.md가 없습니다: {shorts_md_path}")
    scenes = parse_shorts_md(shorts_md_path, folder)
    narrations = [str(scene.get("narration") or "").strip() for scene in scenes]
    if len(narrations) != expected_scene_count or any(not narration for narration in narrations):
        raise RegionalTop5RenderError(f"shorts.md에는 비어 있지 않은 나레이션 {expected_scene_count}개가 필요합니다")
    return narrations


def prepare_satellite_backgrounds(
    manifest_path: Path, asset_dir: Path, *, asset_prefix: str
) -> dict[int, str]:
    """Validate a rank->local-image satellite manifest and materialize it into ``asset_dir``.

    Strict opt-in only: every rank 1..5 must map to an existing local file. Missing or
    unreadable entries fail closed rather than falling back to a generic background.
    This performs no ROH cache lookup; the manifest paths are used as-is.
    """
    manifest_path = Path(manifest_path)
    try:
        raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegionalTop5RenderError(f"satellite manifest를 읽을 수 없습니다: {manifest_path}") from exc
    if not isinstance(raw, dict):
        raise RegionalTop5RenderError(f"satellite manifest는 객체여야 합니다: {manifest_path}")

    backgrounds: dict[int, str] = {}
    sources: dict[int, Path] = {}
    for rank in range(1, 6):
        value = raw.get(str(rank), raw.get(rank))
        if not isinstance(value, str) or not value.strip():
            raise RegionalTop5RenderError(f"satellite manifest에 rank {rank} 자산 경로가 없습니다")
        source_path = Path(value.strip()).expanduser().resolve()
        if not source_path.is_file():
            raise RegionalTop5RenderError(f"satellite manifest의 rank {rank} 자산 파일을 찾을 수 없습니다: {source_path}")
        if source_path.suffix.lower() not in SATELLITE_IMAGE_SUFFIXES:
            raise RegionalTop5RenderError(f"satellite manifest의 rank {rank} 자산은 이미지 파일이어야 합니다: {source_path.name}")
        sources[rank] = source_path

    asset_dir.mkdir(parents=True, exist_ok=True)
    for rank, source_path in sources.items():
        dest_name = f"satellite-rank-{rank}{source_path.suffix.lower()}"
        shutil.copy2(source_path, asset_dir / dest_name)
        backgrounds[rank] = f"{asset_prefix.rstrip('/')}/{dest_name}"
    return backgrounds


def build_regional_top5_bundle(scenario: dict[str, Any], *, asset_prefix: str = "/assets/temp") -> dict[str, Any]:
    """Translate scenario audio paths to Remotion static-file paths without fallback fields."""
    if scenario.get("content_type") != "regional_top5":
        raise RegionalTop5RenderError("regional_top5 scenario가 아닙니다")
    scenes = []
    for scene in scenario.get("scenes", []):
        audio_path = Path(str(scene.get("audio_path") or ""))
        if not audio_path.is_file():
            raise RegionalTop5RenderError(f"scene {scene.get('scene_id')} audio_path가 없습니다")
        scene_copy = dict(scene)
        scene_copy["audio_file"] = f"{asset_prefix.rstrip('/')}/{audio_path.name}"
        scene_copy.pop("audio_path", None)
        scenes.append(scene_copy)
    return {
        "template": "regional_top5",
        "content_type": "regional_top5",
        "header": scenario["header"],
        "title_line1": scenario["title_line1"],
        "title_line2": scenario["title_line2"],
        "region": scenario["region"],
        "week": scenario["week"],
        "rank_metric": scenario["rank_metric"],
        "metric_label": scenario["metric_label"],
        "period_label": scenario["period_label"],
        "window_days": scenario["window_days"],
        "rankings": scenario["rankings"],
        "scenes": scenes,
    }


def _load_payload(folder: Path) -> dict[str, Any]:
    parsed_path = folder / "parsed.json"
    try:
        return json.loads(parsed_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RegionalTop5RenderError(f"parsed.json을 읽을 수 없습니다: {parsed_path}") from exc


def _prepare_audio(scenario: dict[str, Any], asset_dir: Path) -> None:
    from src import tts_engine

    asset_dir.mkdir(parents=True, exist_ok=True)
    for scene in scenario["scenes"]:
        local_audio = asset_dir / f"scene-{scene['scene_id']}.mp3"
        tts_text = prepare_regional_top5_tts_text(scene["narration"])
        audio_path, subtitle_chunks = tts_engine.generate_scene_audio(
            text=tts_text, output_mp3_path=str(local_audio), complex_name=""
        )
        path = Path(audio_path)
        if not path.is_file() or path.stat().st_size == 0:
            raise RegionalTop5RenderError(f"scene {scene['scene_id']} TTS audio가 생성되지 않았습니다")
        scene["audio_path"] = str(path)
        scene["subtitle_chunks"] = subtitle_chunks


def _render_thumbnail(remotion_dir: Path, props_path: Path, thumbnail_path: Path) -> None:
    command = [
        "npx", "remotion", "still", "src/index.tsx", "RegionalTop5Video", str(thumbnail_path),
        "--frame=15", f"--props={props_path}", "--overwrite", "--timeout=120000",
    ]
    result = subprocess.run(command, cwd=remotion_dir, capture_output=True, text=True)
    if result.returncode != 0 or not thumbnail_path.is_file() or thumbnail_path.stat().st_size == 0:
        raise RegionalTop5RenderError((result.stderr or result.stdout or "remotion still failed")[-2000:])


def render_regional_top5(
    folder: Path,
    output_path: Path,
    *,
    evidence_path: str | None = None,
    manifest_dir: Path | None = None,
    satellite_manifest_path: Path | str | None = None,
) -> dict[str, Any]:
    """Render an evidence-grounded Top5 MP4 to an explicit, caller-owned output path.

    ``satellite_manifest_path`` is the strict opt-in for the seven-scene satellite mode;
    without it the legacy six-scene behavior is unchanged.
    """
    folder = Path(folder).resolve()
    output_path = Path(output_path).resolve()
    render_id = uuid.uuid4().hex
    remotion_dir = Path(config.SHORTS_BASE_DIR) / "remotion_renderer"
    public_assets = remotion_dir / "public" / "assets" / "regional-top5" / render_id
    asset_prefix = f"/assets/regional-top5/{render_id}"
    payload = _load_payload(folder)
    if satellite_manifest_path is None:
        scenario = build_regional_top5_scenario(payload, narrations=load_verified_shorts_md_narrations(folder))
    else:
        narrations = load_verified_shorts_md_narrations(folder, expected_scene_count=7)
        satellite_backgrounds = prepare_satellite_backgrounds(
            Path(satellite_manifest_path), public_assets, asset_prefix=asset_prefix
        )
        scenario = build_regional_top5_scenario(
            payload, narrations=narrations, satellite_backgrounds=satellite_backgrounds
        )
    _prepare_audio(scenario, public_assets)
    bundle = build_regional_top5_bundle(scenario, asset_prefix=asset_prefix)
    props_path = output_path.parent / f"{output_path.stem}.regional-top5-props.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    props_path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")
    command = [
        "npx", "remotion", "render", "src/index.tsx", "RegionalTop5Video", str(output_path),
        f"--props={props_path}", "--color-space=bt709", "--timeout=120000",
    ]
    result = subprocess.run(command, cwd=remotion_dir, capture_output=True, text=True)
    if result.returncode != 0 or not output_path.is_file() or output_path.stat().st_size == 0:
        raise RegionalTop5RenderError((result.stderr or result.stdout or "remotion render failed")[-2000:])
    normalize_color_metadata(str(output_path))

    thumbnail_path = output_path.with_name(f"{output_path.stem}_thumbnail.png")
    _render_thumbnail(remotion_dir, props_path, thumbnail_path)

    metadata = build_rank_metadata(folder, evidence_path=evidence_path)
    if metadata["rank_metric"] != scenario["rank_metric"]:
        raise RegionalTop5RenderError("parsed.json의 rank_metric이 scenario와 일치하지 않습니다")
    target_manifest_dir = Path(manifest_dir or folder).resolve()
    manifest_path = export_rank_manifest(
        metadata,
        target_manifest_dir,
        video_path=str(output_path),
        thumbnail_path=str(thumbnail_path),
    )
    return {
        "output_path": str(output_path),
        "thumbnail_path": str(thumbnail_path),
        "manifest_path": str(manifest_path),
        "props_path": str(props_path),
        "asset_dir": str(public_assets),
        "scenario": scenario,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a dedicated regional Top5 Shorts composition")
    parser.add_argument("--folder", required=True, help="RankWriting folder containing parsed.json")
    parser.add_argument("--output", required=True, help="Explicit MP4 output path")
    parser.add_argument("--evidence-path", help="Immutable evidence path recorded in the canonical manifest")
    parser.add_argument("--manifest-dir", help="Directory for the canonical *_rank_shorts.json manifest")
    parser.add_argument(
        "--satellite-manifest",
        help="Opt in to the 7-scene satellite mode: JSON mapping ranks 1-5 to local image files",
    )
    args = parser.parse_args()
    result = render_regional_top5(
        Path(args.folder), Path(args.output),
        evidence_path=args.evidence_path,
        manifest_dir=Path(args.manifest_dir) if args.manifest_dir else None,
        satellite_manifest_path=Path(args.satellite_manifest) if args.satellite_manifest else None,
    )
    print(json.dumps({key: value for key, value in result.items() if key != "scenario"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
