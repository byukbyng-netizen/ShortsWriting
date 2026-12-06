"""Evidence-grounded scenario builder for the dedicated regional Top5 composition."""
from __future__ import annotations

from typing import Any


class RegionalTop5Error(ValueError):
    """Regional Top5 source does not satisfy the render contract."""


METRICS = {
    "transaction_amount": {
        "header_suffix": "이번 주 최고가 거래 TOP5",
        "metric_label": "거래금액",
        "period_prefix": "집계 기간",
    },
    "trade_count": {
        "metric_label": "거래건수",
        "period_prefix": "집계 기준",
    },
    "record_high_rate": {"header_suffix": "신고가 갱신 TOP5", "metric_label": "신고가 갱신", "period_prefix": "비교 기간"},
    "volume_surge": {"header_suffix": "거래량 급증 TOP5", "metric_label": "거래량 급증", "period_prefix": "비교 기간"},
    "price_volume_strength": {"header_suffix": "가격·거래 동반 강세 TOP5", "metric_label": "가격·거래 동반 강세", "period_prefix": "비교 기간"},
    "rent_strength": {"header_suffix": "전세가 강세 TOP5", "metric_label": "전세가 강세", "period_prefix": "비교 기간"},
    "price_volatility": {"header_suffix": "가격 변동성 TOP5", "metric_label": "가격 변동성", "period_prefix": "비교 기간"},
}


def _required(source: dict[str, Any], key: str, context: str) -> Any:
    value = source.get(key)
    if value is None or (isinstance(value, str) and not value.strip()):
        raise RegionalTop5Error(f"{context}.{key} 필수값이 없습니다")
    return value.strip() if isinstance(value, str) else value


def _trade_count_detail(row: dict[str, Any], rank: Any) -> str:
    avg = _required(row, "avg_price_억", f"ranking[{rank}]")
    price_range = _required(row, "price_range", f"ranking[{rank}]")
    area = _required(row, "area_range_㎡", f"ranking[{rank}]")

    avg_text = avg if isinstance(avg, str) else f"{avg}억"
    if isinstance(price_range, dict):
        minimum = _required(price_range, "min_억", f"ranking[{rank}].price_range")
        maximum = _required(price_range, "max_억", f"ranking[{rank}].price_range")
        price_text = f"{minimum}억~{maximum}억"
    elif isinstance(price_range, str):
        price_text = price_range
    else:
        raise RegionalTop5Error(f"ranking[{rank}].price_range 형식이 올바르지 않습니다")
    area_text = area if isinstance(area, str) and area.endswith("㎡") else f"{area}㎡"
    return f"평균 {avg_text} · {price_text} · {area_text}"


def _trade_count_period_phrase(window_days: Any) -> str:
    return "최근 4주" if window_days == 28 else f"최근 {window_days}일"


def _header_suffix(metric: str, window_days: Any) -> str:
    if metric == "trade_count":
        return f"{_trade_count_period_phrase(window_days)} 거래량 TOP5"
    return METRICS[metric]["header_suffix"]


def _ui_title(payload: dict[str, Any], region: str, metric: str, window_days: Any) -> tuple[str, str]:
    """Use evidence-authored display text when a new integrated payload supplies it."""
    value = payload.get("ui_title")
    if value is None:
        return region, _header_suffix(metric, window_days)
    if not isinstance(value, dict):
        raise RegionalTop5Error("ui_title는 객체여야 합니다")
    line1 = str(value.get("line1") or "").strip()
    line2 = str(value.get("line2") or "").strip()
    if not line1 or not line2:
        raise RegionalTop5Error("ui_title.line1과 ui_title.line2가 필요합니다")
    return line1, line2


def _rank_row(row: dict[str, Any], metric: str) -> dict[str, Any]:
    rank = _required(row, "rank", "ranking")
    name = _required(row, "complex_name", f"ranking[{rank}]")
    district = _required(row, "district", f"ranking[{rank}]")
    legal_dong = str(row.get("legal_dong") or "").strip()
    if metric == "transaction_amount":
        primary = _required(row, "deal_amount_display", f"ranking[{rank}]")
        detail = " · ".join(
            str(_required(row, key, f"ranking[{rank}]"))
            for key in ("exclusive_area_display", "floor_display", "deal_date")
        )
    elif metric == "trade_count":
        primary = f"{_required(row, 'trade_count', f'ranking[{rank}]')}건"
        detail = _trade_count_detail(row, rank)
    else:
        primary = _required(row, "metric_display", f"ranking[{rank}]")
        detail = _required(row, "detail_display", f"ranking[{rank}]")
    # Same complex names recur across the four integrated regions. Prefix the
    # on-screen name with a compact region label, while leaving evidence and
    # YouTube metadata source names untouched.
    display_district = str(district).replace("강남구", "강남").replace("용인시", "용인").replace("수원시", "수원")
    prefix = f"{display_district} {legal_dong}" if legal_dong else display_district
    return {"rank": rank, "complex_name": f"{prefix}/{name}", "primary_value": primary, "detail": detail}


def _narration(metric: str, rows: list[dict[str, Any]], region: str, period_label: str, window_days: Any) -> list[str]:
    metric_label = METRICS[metric]["metric_label"]
    top = rows[0]
    if metric == "transaction_amount":
        return [
            f"{region} {metric_label} Top 5입니다.",
            f"5위 {rows[4]['complex_name']} {rows[4]['primary_value']}, 4위 {rows[3]['complex_name']} {rows[3]['primary_value']}입니다.",
            f"3위 {rows[2]['complex_name']} {rows[2]['primary_value']}, 2위 {rows[1]['complex_name']} {rows[1]['primary_value']}입니다.",
            f"1위는 {top['complex_name']}, {top['primary_value']}입니다. 이번 기간 가장 높은 거래금액입니다.",
            "전체 순위는 화면에서 확인하세요.",
            "다음 주에 보고 싶은 지역을 댓글로 남겨주세요.",
        ]
    if metric != "trade_count":
        return [
            f"{region} {metric_label} Top 5입니다.",
            f"5위 {rows[4]['complex_name']} {rows[4]['primary_value']}, 4위 {rows[3]['complex_name']} {rows[3]['primary_value']}입니다.",
            f"3위 {rows[2]['complex_name']} {rows[2]['primary_value']}, 2위 {rows[1]['complex_name']} {rows[1]['primary_value']}입니다.",
            f"1위는 {top['complex_name']}, {top['primary_value']}입니다.",
            "전체 순위는 화면에서 확인하세요.",
            "다음 주에 보고 싶은 지역을 댓글로 남겨주세요.",
        ]
    trade_count_period = _trade_count_period_phrase(window_days)
    return [
        f"{region} {trade_count_period} Top 5입니다.",
        f"5위 {rows[4]['complex_name']} {rows[4]['primary_value']}, 4위 {rows[3]['complex_name']} {rows[3]['primary_value']}입니다.",
        f"3위 {rows[2]['complex_name']} {rows[2]['primary_value']}, 2위 {rows[1]['complex_name']} {rows[1]['primary_value']}입니다.",
        f"1위는 {top['complex_name']}, {top['primary_value']}입니다. {trade_count_period} 정상 매매 기준으로 가장 많은 거래가 집계됐습니다.",
        "전체 순위는 화면에서 확인하세요.",
        "다음 주에 보고 싶은 지역을 댓글로 남겨주세요.",
    ]


def _satellite_narration(metric: str, rows: list[dict[str, Any]], region: str, period_label: str) -> list[str]:
    metric_label = METRICS[metric]["metric_label"]
    return [
        f"{region} {period_label} {metric_label} Top 5 전체 순위입니다.",
        *[
            f"{row['rank']}위 {row['complex_name']}, {row['primary_value']}입니다. {row['detail']} 기준입니다."
            for row in rows
        ],
        "지역별 실거래 Top 5, 다음 순위도 계속 확인하세요.",
    ]


def _normalize_satellite_backgrounds(satellite_backgrounds: dict[int | str, str] | None) -> dict[int, str] | None:
    if satellite_backgrounds is None:
        return None
    normalized: dict[int, str] = {}
    for rank in range(1, 6):
        value = satellite_backgrounds.get(rank, satellite_backgrounds.get(str(rank)))
        if not isinstance(value, str) or not value.strip():
            raise RegionalTop5Error("satellite background mapping은 1위부터 5위까지 모두 필요합니다")
        normalized[rank] = value.strip()
    valid_keys = {"1", "2", "3", "4", "5"}
    extra = {str(key) for key in satellite_backgrounds if str(key) not in valid_keys}
    if extra:
        raise RegionalTop5Error(f"satellite background mapping에 지원하지 않는 rank가 있습니다: {', '.join(sorted(extra))}")
    return normalized


def build_regional_top5_scenario(
    payload: dict[str, Any], *, narrations: list[str] | None = None,
    satellite_backgrounds: dict[int | str, str] | None = None,
) -> dict[str, Any]:
    """Build Regional Top5 composition scenes from one exact evidence payload.

    No BlogWriting meta.json, single-trade fallback, or SEO data is read here.
    """
    if not isinstance(payload, dict):
        raise RegionalTop5Error("parsed payload는 객체여야 합니다")
    metric = _required(payload, "rank_metric", "parsed")
    if metric not in METRICS:
        raise RegionalTop5Error(f"지원하지 않는 rank_metric: {metric}")
    region = _required(payload, "region", "parsed")
    week = _required(payload, "week", "parsed")
    period = _required(payload, "period", "parsed")
    if not isinstance(period, dict):
        raise RegionalTop5Error("parsed.period는 객체여야 합니다")
    period_label = _required(period, "label", "parsed.period")
    window_days = _required(period, "window_days", "parsed.period")
    title_line1, title_line2 = _ui_title(payload, region, metric, window_days)
    rankings = _required(payload, "rankings", "parsed")
    if not isinstance(rankings, list) or len(rankings) != 5:
        raise RegionalTop5Error("rankings는 정확히 5개여야 합니다")

    rows = [_rank_row(row, metric) for row in rankings if isinstance(row, dict)]
    if len(rows) != 5 or [row["rank"] for row in sorted(rows, key=lambda item: item["rank"])] != [1, 2, 3, 4, 5]:
        raise RegionalTop5Error("rankings는 1위부터 5위까지 정확히 한 번씩 있어야 합니다")
    rows.sort(key=lambda item: item["rank"])
    satellite_mapping = _normalize_satellite_backgrounds(satellite_backgrounds)
    satellite_mode = satellite_mapping is not None
    generated_narrations = _satellite_narration(metric, rows, region, period_label) if satellite_mode else _narration(metric, rows, region, period_label, window_days)
    expected_narration_count = 7 if satellite_mode else 6
    if narrations is None:
        scene_narrations = generated_narrations
    else:
        if not isinstance(narrations, list) or len(narrations) != expected_narration_count:
            raise RegionalTop5Error(f"shorts.md 나레이션은 정확히 {expected_narration_count}개여야 합니다")
        scene_narrations = []
        for index, narration in enumerate(narrations, start=1):
            if not isinstance(narration, str) or not narration.strip():
                raise RegionalTop5Error(f"shorts.md scene {index} 나레이션이 비어 있습니다")
            scene_narrations.append(narration.strip())
    if satellite_mode:
        scenes: list[dict[str, Any]] = [
            {
                "scene_id": 1,
                "kind": "ranking_board",
                "rankings": list(rows),
                "narration": scene_narrations[0],
                "isOutro": False,
            }
        ]
        for index, row in enumerate(rows, start=2):
            scenes.append(
                {
                    "scene_id": index,
                    "kind": "rank_detail",
                    "rank": row["rank"],
                    "rankings": [row],
                    "background_image_file": satellite_mapping[row["rank"]],
                    "narration": scene_narrations[index - 1],
                }
            )
        scenes.append(
            {
                "scene_id": 7,
                "kind": "ranking_board_outro",
                "rankings": list(rows),
                "narration": scene_narrations[6],
                "isOutro": True,
            }
        )
        return {
            "content_type": "regional_top5",
            "region": region,
            "week": week,
            "rank_metric": metric,
            "metric_label": METRICS[metric]["metric_label"],
            "header": f"{title_line1} {title_line2}",
            "title_line1": title_line1,
            "title_line2": title_line2,
            "period_label": period_label,
            "window_days": window_days,
            "rankings": rows,
            "scenes": scenes,
        }
    kinds = ("intro", "rank_pair", "rank_pair", "top_one", "board", "outro")
    grouped = ([*rows], [rows[4], rows[3]], [rows[2], rows[1]], [rows[0]], [*rows], [rows[0]])

    return {
        "content_type": "regional_top5",
        "region": region,
        "week": week,
        "rank_metric": metric,
        "metric_label": METRICS[metric]["metric_label"],
        "header": f"{title_line1} {title_line2}",
        "title_line1": title_line1,
        "title_line2": title_line2,
        "period_label": period_label,
        "window_days": window_days,
        "rankings": rows,
        "scenes": [
            {"scene_id": index + 1, "kind": kind, "rankings": list(grouped[index]), "narration": scene_narrations[index]}
            for index, kind in enumerate(kinds)
        ],
    }
