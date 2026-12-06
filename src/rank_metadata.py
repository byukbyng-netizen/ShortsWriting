"""RankWriting parsed.json → 지역 TOP5 쇼츠 업로드 메타데이터.

단일 실거래 파이프라인(data_parser)과 완전히 분리된 모듈입니다.
파일럿 단지 fallback 값을 쓰지 않으며, 필수 필드가 없으면 즉시 실패합니다.
"""

import json
import re
from datetime import date
from pathlib import Path

CONTENT_TYPE = "regional_top5"
MANIFEST_SUFFIX = "_rank_shorts.json"
TITLE_MAX_LENGTH = 100

SUPPORTED_METRICS = {
    "trade_count": {
        "metric_label": "거래건수",
        "row_field": "trade_count",
        "title_keyword": "거래량",
    },
    "transaction_amount": {
        "metric_label": "거래금액",
        "row_field": "deal_amount_display",
        "title_keyword": "최고가 거래",
    },
    "record_high_rate": {"metric_label": "신고가 갱신", "row_field": "metric_display", "title_keyword": "신고가 갱신"},
    "volume_surge": {"metric_label": "거래량 급증", "row_field": "metric_display", "title_keyword": "거래량 급증"},
    "price_volume_strength": {"metric_label": "가격·거래 동반 강세", "row_field": "metric_display", "title_keyword": "가격·거래 강세"},
    "rent_strength": {"metric_label": "전세가 강세", "row_field": "metric_display", "title_keyword": "전세가 강세"},
    "price_volatility": {"metric_label": "가격 변동성", "row_field": "metric_display", "title_keyword": "가격 변동성"},
}


class RankMetadataError(Exception):
    """RankWriting 입력이 메타데이터 생성 요건을 만족하지 못할 때 발생."""


def _require(container: dict, key: str, context: str):
    """필수 필드를 fail-closed로 읽습니다. 기본값 대체는 하지 않습니다."""
    if not isinstance(container, dict) or key not in container:
        raise RankMetadataError(f"{context}에 필수 필드 '{key}'가 없습니다.")
    value = container[key]
    if value is None or (isinstance(value, str) and not value.strip()):
        raise RankMetadataError(f"{context}의 필수 필드 '{key}' 값이 비어 있습니다.")
    return value.strip() if isinstance(value, str) else value


def load_rank_payload(source):
    """dict / parsed.json 경로 / 리포트 폴더를 받아 (payload, evidence_path)를 반환."""
    if isinstance(source, dict):
        return source, None

    path = Path(source)
    if path.is_dir():
        path = path / "parsed.json"
    if not path.is_file():
        raise RankMetadataError(f"parsed.json을 찾을 수 없습니다: {path}")

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RankMetadataError(f"parsed.json을 읽을 수 없습니다: {path} ({exc})") from exc
    if not isinstance(payload, dict):
        raise RankMetadataError(f"parsed.json 최상위가 객체가 아닙니다: {path}")
    return payload, str(path.resolve())


def _resolve_week(payload: dict, period_end: str) -> str:
    """payload에 week가 있으면 그대로, 없으면 기간 종료일의 ISO 주차로 계산."""
    if payload.get("week"):
        return str(payload["week"]).strip()
    try:
        end_date = date.fromisoformat(period_end[:10])
    except ValueError as exc:
        raise RankMetadataError(f"period.end 날짜 형식이 올바르지 않습니다: {period_end}") from exc
    iso = end_date.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def _slugify(value: str) -> str:
    slug = re.sub(r"[\s/\\]+", "-", value.strip())
    slug = re.sub(r"[^0-9A-Za-z가-힣\-_]", "", slug)
    return slug.strip("-")


def _validate_rankings(rankings, row_field: str, rank_metric: str) -> list:
    if not isinstance(rankings, list) or not rankings:
        raise RankMetadataError("rankings가 비어 있어 TOP 메타데이터를 만들 수 없습니다.")

    rows = []
    for index, row in enumerate(rankings, start=1):
        context = f"rankings[{index - 1}]"
        if not isinstance(row, dict):
            raise RankMetadataError(f"{context}가 객체가 아닙니다.")
        rows.append(
            {
                "rank": _require(row, "rank", context),
                "complex_name": _require(row, "complex_name", context),
                "district": _require(row, "district", context),
                "metric_value": _require(row, row_field, f"{context}({rank_metric})"),
            }
        )
    rows.sort(key=lambda row: row["rank"])
    return rows


def _build_title(top_row: dict, region: str, top_n: int, metric_spec: dict, week: str) -> str:
    """1위 단지명으로 시작하는 제목. 100자를 넘으면 꼬리부터 잘라냅니다."""
    head = top_row["complex_name"]
    tails = [
        f" 1위 | {region} 아파트 {metric_spec['title_keyword']} TOP{top_n} ({week}) #Shorts",
        f" 1위 | {region} 아파트 {metric_spec['title_keyword']} TOP{top_n} #Shorts",
        f" | {region} TOP{top_n} #Shorts",
        f" | TOP{top_n}",
    ]
    for tail in tails:
        title = f"{head}{tail}"
        if len(title) <= TITLE_MAX_LENGTH:
            return title
    return head[:TITLE_MAX_LENGTH]


def _trade_count_period_phrase(window_days) -> str:
    return "최근 4주" if window_days == 28 else f"최근 {window_days}일"


def _build_description(rows: list, region: str, period: dict, rank_metric: str, week: str) -> str:
    start = period["start"]
    end = period["end"]
    window_days = period["window_days"]
    lines = [
        f"{region} 아파트 TOP{len(rows)} ({week})",
        "",
    ]
    for row in rows:
        value = row["metric_value"]
        display_value = f"{value}건" if rank_metric == "trade_count" else str(value)
        lines.append(f"{row['rank']}위 {row['complex_name']} · {row['district']} · {display_value}")
    lines.append("")

    if rank_metric == "transaction_amount":
        lines.append(
            f"집계 기준: {start}~{end} 기간의 정상 매매 실거래만 집계(취소 제외)한 "
            "거래금액 기준 순위입니다."
        )
    elif rank_metric == "trade_count":
        lines.append(
            f"집계 기준: {start}~{end} 기간의 {_trade_count_period_phrase(window_days)} 정상 매매 거래건수 기준 순위이며 "
            "취소 거래는 제외했습니다."
        )
    else:
        lines.append(f"집계 기준: {start}~{end} 기간의 누적 ROH 정상 실거래·전월세 데이터를 기준으로 산정한 통합 순위입니다.")

    lines.append("출처: 국토교통부 실거래가 공개시스템")
    lines.append("")
    lines.append("#Shorts #부동산 #아파트실거래가 #부동산쇼츠")
    return "\n".join(lines)


def _build_tags(rows: list, region: str, metric_spec: dict) -> list:
    tags = [
        region,
        f"{region} 아파트",
        f"{region} 부동산",
        f"{region} 아파트 {metric_spec['metric_label']}",
        "아파트 실거래가",
        "부동산 실거래가 조회",
        "부동산 쇼츠",
    ]
    tags.extend(row["complex_name"] for row in rows)

    unique = []
    for tag in tags:
        tag = tag.strip()
        if tag and tag not in unique:
            unique.append(tag)
    return unique


def build_rank_metadata(source, evidence_path: str | None = None) -> dict:
    """RankWriting parsed.json으로 지역 TOP N 쇼츠의 제목/설명/태그 메타데이터를 만듭니다."""
    payload, loaded_evidence_path = load_rank_payload(source)

    evidence_path = evidence_path or loaded_evidence_path
    if not evidence_path:
        raise RankMetadataError(
            "dict 입력에는 근거 추적을 위한 evidence_path를 명시해야 합니다."
        )

    rank_metric = _require(payload, "rank_metric", "parsed.json")
    metric_spec = SUPPORTED_METRICS.get(rank_metric)
    if metric_spec is None:
        supported = ", ".join(sorted(SUPPORTED_METRICS))
        raise RankMetadataError(
            f"지원하지 않는 rank_metric입니다: {rank_metric} (지원: {supported})"
        )

    region = _require(payload, "region", "parsed.json")
    period = _require(payload, "period", "parsed.json")
    if not isinstance(period, dict):
        raise RankMetadataError("parsed.json의 'period'가 객체가 아닙니다.")

    period_start = _require(period, "start", "parsed.json.period")
    period_end = _require(period, "end", "parsed.json.period")
    window_days = _require(period, "window_days", "parsed.json.period")

    rankings = _require(payload, "rankings", "parsed.json")
    rows = _validate_rankings(rankings, metric_spec["row_field"], rank_metric)

    week = _resolve_week(payload, period_end)
    top_n = len(rows)

    return {
        "content_type": CONTENT_TYPE,
        "title": _build_title(rows[0], region, top_n, metric_spec, week),
        "description": _build_description(
            rows, region, {"start": period_start, "end": period_end, "window_days": window_days}, rank_metric, week
        ),
        "tags": _build_tags(rows, region, metric_spec),
        "week": week,
        "region": region,
        "evidence_path": evidence_path,
        "rank_metric": rank_metric,
        "window_days": window_days,
        "top_n": top_n,
        "period_start": period_start,
        "period_end": period_end,
        "slug": _slugify(f"{week}-{region}-{rank_metric}"),
        "rankings": rows,
    }


def export_rank_manifest(metadata: dict, output_dir, video_path: str, thumbnail_path: str) -> Path:
    """`<slug>_rank_shorts.json` 매니페스트만 기록합니다(미디어 생성 없음)."""
    if not isinstance(metadata, dict):
        raise RankMetadataError("metadata가 dict가 아닙니다.")
    if metadata.get("content_type") != CONTENT_TYPE:
        raise RankMetadataError(f"content_type이 {CONTENT_TYPE}가 아닙니다.")

    if not (isinstance(video_path, str) and video_path.strip()):
        raise RankMetadataError("video_path를 명시해야 합니다.")
    if not (isinstance(thumbnail_path, str) and thumbnail_path.strip()):
        raise RankMetadataError("thumbnail_path를 명시해야 합니다.")

    slug = _require(metadata, "slug", "metadata")
    manifest = {
        "title": _require(metadata, "title", "metadata"),
        "description": _require(metadata, "description", "metadata"),
        "tags": _require(metadata, "tags", "metadata"),
        "video_path": video_path.strip(),
        "thumbnail_path": thumbnail_path.strip(),
        "content_type": CONTENT_TYPE,
        "week": _require(metadata, "week", "metadata"),
        "region": _require(metadata, "region", "metadata"),
        "evidence_path": _require(metadata, "evidence_path", "metadata"),
        "rank_metric": _require(metadata, "rank_metric", "metadata"),
        "window_days": _require(metadata, "window_days", "metadata"),
        "top_n": _require(metadata, "top_n", "metadata"),
    }

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / f"{slug}{MANIFEST_SUFFIX}"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return manifest_path
