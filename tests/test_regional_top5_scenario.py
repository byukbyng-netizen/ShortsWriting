"""Evidence-grounded scenario contract for the dedicated regional Top5 renderer."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.regional_top5 import RegionalTop5Error, build_regional_top5_scenario


def _transaction_payload() -> dict:
    return {
        "rank_metric": "transaction_amount",
        "week": "2026-W37",
        "region": "용인시",
        "period": {"label": "2026-09-07 ~ 2026-09-13", "window_days": 7},
        "rankings": [
            {"rank": 1, "complex_name": "정자뜰마을태영데시앙2차", "deal_amount_display": "14억 5,000만원", "exclusive_area_display": "84.66㎡", "floor_display": "6층", "deal_date": "2026-09-10"},
            {"rank": 2, "complex_name": "벽산첼시빌", "deal_amount_display": "14억 2,000만원", "exclusive_area_display": "146.27㎡", "floor_display": "18층", "deal_date": "2026-09-08"},
            {"rank": 3, "complex_name": "광교자이더클래스", "deal_amount_display": "13억 3,000만원", "exclusive_area_display": "59.90㎡", "floor_display": "7층", "deal_date": "2026-09-12"},
            {"rank": 4, "complex_name": "한성", "deal_amount_display": "13억", "exclusive_area_display": "59.54㎡", "floor_display": "11층", "deal_date": "2026-09-12"},
            {"rank": 5, "complex_name": "심곡마을광교힐스테이트", "deal_amount_display": "13억", "exclusive_area_display": "134.32㎡", "floor_display": "8층", "deal_date": "2026-09-10"},
        ],
    }


def test_transaction_amount_scenario_is_a_top5_countdown_not_single_trade() -> None:
    scenario = build_regional_top5_scenario(_transaction_payload())

    assert scenario["content_type"] == "regional_top5"
    assert scenario["header"] == "용인시 이번 주 최고가 거래 TOP5"
    assert scenario["metric_label"] == "거래금액"
    assert [scene["kind"] for scene in scenario["scenes"]] == [
        "intro", "rank_pair", "rank_pair", "top_one", "board", "outro"
    ]
    assert [row["rank"] for row in scenario["scenes"][1]["rankings"]] == [5, 4]
    assert [row["rank"] for row in scenario["scenes"][2]["rankings"]] == [3, 2]
    top = scenario["scenes"][3]["rankings"][0]
    assert top == {
        "rank": 1,
        "complex_name": "정자뜰마을태영데시앙2차",
        "primary_value": "14억 5,000만원",
        "detail": "84.66㎡ · 6층 · 2026-09-10",
    }
    assert "실거래 분석 리포트" not in " ".join(scene["narration"] for scene in scenario["scenes"])


def test_transaction_amount_scenario_uses_supplied_verified_narrations() -> None:
    narrations = [
        "검증 대본 훅입니다.",
        "검증 대본 5위와 4위입니다.",
        "검증 대본 3위와 2위입니다.",
        "검증 대본 1위입니다.",
        "검증 대본 종합입니다.",
        "검증 대본 클로징입니다.",
    ]

    scenario = build_regional_top5_scenario(_transaction_payload(), narrations=narrations)

    assert [scene["narration"] for scene in scenario["scenes"]] == narrations


def test_trade_count_scenario_keeps_transaction_count_primary() -> None:
    payload = _transaction_payload()
    payload["rank_metric"] = "trade_count"
    payload["period"] = {"label": "최근 4주(2026-08-17 ~ 2026-09-13)", "window_days": 28}
    for rank, row in enumerate(payload["rankings"], start=1):
        row.pop("deal_amount_display")
        row.pop("exclusive_area_display")
        row.pop("floor_display")
        row.pop("deal_date")
        row["trade_count"] = 14 - rank
        row["avg_price_억"] = f"{rank}.1234억"
        row["price_range"] = "3억~5억"
        row["area_range_㎡"] = "60~84㎡"

    scenario = build_regional_top5_scenario(payload)

    assert scenario["header"] == "용인시 최근 4주 거래량 TOP5"
    assert scenario["metric_label"] == "거래건수"
    assert scenario["scenes"][3]["rankings"][0]["primary_value"] == "13건"
    assert scenario["scenes"][3]["rankings"][0]["detail"] == "평균 1.1234억 · 3억~5억 · 60~84㎡"


def test_trade_count_scenario_uses_window_days_in_custom_90_day_header() -> None:
    payload = _transaction_payload()
    payload["rank_metric"] = "trade_count"
    payload["period"] = {"label": "최근 90일(2026-06-16 ~ 2026-09-13)", "window_days": 90}
    for rank, row in enumerate(payload["rankings"], start=1):
        for key in ("deal_amount_display", "exclusive_area_display", "floor_display", "deal_date"):
            row.pop(key)
        row["trade_count"] = 14 - rank
        row["avg_price_억"] = f"{rank}.1234억"
        row["price_range"] = "3억~5억"
        row["area_range_㎡"] = "60~84㎡"

    scenario = build_regional_top5_scenario(payload)

    assert scenario["header"] == "용인시 최근 90일 거래량 TOP5"


def test_trade_count_scenario_formats_evidence_range_objects_without_raw_dicts() -> None:
    payload = _transaction_payload()
    payload["rank_metric"] = "trade_count"
    payload["period"] = {"label": "2026-08-17 ~ 2026-09-13", "window_days": 28}
    for rank, row in enumerate(payload["rankings"], start=1):
        for key in ("deal_amount_display", "exclusive_area_display", "floor_display", "deal_date"):
            row.pop(key)
        row["trade_count"] = 14 - rank
        row["avg_price_억"] = 4.4308
        row["price_range"] = {"min_억": 3.78, "max_억": 5.5}
        row["area_range_㎡"] = "60~84.45"

    scenario = build_regional_top5_scenario(payload)

    assert scenario["scenes"][3]["rankings"][0]["detail"] == "평균 4.4308억 · 3.78억~5.5억 · 60~84.45㎡"


def test_scenario_rejects_incomplete_rankings() -> None:
    payload = _transaction_payload()
    payload["rankings"] = payload["rankings"][:4]

    with pytest.raises(RegionalTop5Error, match="정확히 5개"):
        build_regional_top5_scenario(payload)


def test_satellite_scenario_builds_seven_rank_detail_scenes_in_rank_order() -> None:
    satellite_backgrounds = {rank: f"/assets/regional-top5/render/rank-{rank}.png" for rank in range(1, 6)}
    narrations = [f"검증된 7장면 대본 {index}" for index in range(1, 8)]

    scenario = build_regional_top5_scenario(
        _transaction_payload(),
        narrations=narrations,
        satellite_backgrounds=satellite_backgrounds,
    )

    assert [scene["kind"] for scene in scenario["scenes"]] == [
        "ranking_board",
        "rank_detail",
        "rank_detail",
        "rank_detail",
        "rank_detail",
        "rank_detail",
        "ranking_board_outro",
    ]
    assert [scene.get("rank") for scene in scenario["scenes"][1:6]] == [1, 2, 3, 4, 5]
    assert [scene["rankings"][0]["rank"] for scene in scenario["scenes"][1:6]] == [1, 2, 3, 4, 5]
    assert [scene["background_image_file"] for scene in scenario["scenes"][1:6]] == [
        satellite_backgrounds[rank] for rank in range(1, 6)
    ]
    assert "background_image_file" not in scenario["scenes"][0]
    assert scenario["scenes"][6]["isOutro"] is True


def test_satellite_scenario_rejects_missing_rank_background_mapping() -> None:
    satellite_backgrounds = {rank: f"/assets/regional-top5/render/rank-{rank}.png" for rank in range(1, 5)}
    narrations = [f"검증된 7장면 대본 {index}" for index in range(1, 8)]

    with pytest.raises(RegionalTop5Error, match="satellite.*5"):
        build_regional_top5_scenario(
            _transaction_payload(),
            narrations=narrations,
            satellite_backgrounds=satellite_backgrounds,
        )


def test_new_satellite_script_requires_exactly_seven_nonempty_narrations() -> None:
    satellite_backgrounds = {rank: f"/assets/regional-top5/render/rank-{rank}.png" for rank in range(1, 6)}

    with pytest.raises(RegionalTop5Error, match="7개"):
        build_regional_top5_scenario(
            _transaction_payload(),
            narrations=["대본"] * 6,
            satellite_backgrounds=satellite_backgrounds,
        )
