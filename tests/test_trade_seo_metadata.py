import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data_parser import build_shorts_seo_metadata


def test_trade_seo_metadata_rejects_missing_meta_json(tmp_path: Path):
    with pytest.raises(ValueError, match="meta.json"):
        build_shorts_seo_metadata(tmp_path)


def test_trade_seo_metadata_uses_required_meta_json_fields(tmp_path: Path):
    (tmp_path / "meta.json").write_text(
        '{"property":{"complex_name":"테스트단지","exclusive_area_m2":84.98},'
        '"trade":{"price_krw":1140000000,"deal_date":"2026-09-19","floor":15}}',
        encoding="utf-8",
    )

    meta = build_shorts_seo_metadata(tmp_path)

    assert meta["complex_name"] == "테스트단지"
    assert meta["trade_price"] == "11.4억"
    assert "2026.09.19" in meta["title"]


def test_trade_seo_metadata_preserves_hundred_manwon_precision(tmp_path: Path):
    (tmp_path / "meta.json").write_text(
        '{"property":{"complex_name":"죽전아이뷰","exclusive_area_m2":59.87},'
        '"trade":{"price_krw":907000000,"deal_date":"2026-09-19","floor":6}}',
        encoding="utf-8",
    )

    meta = build_shorts_seo_metadata(tmp_path)

    assert meta["trade_price"] == "9.07억"
    assert "9.07억" in meta["title"]
    assert "9.07억" in meta["description"]
    assert "죽전아이뷰 9.07억" in meta["tags"]
