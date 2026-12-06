"""RankWriting parsed.json → 지역 TOP5 쇼츠 메타데이터 생성 테스트."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import rank_metadata


TRANSACTION_AMOUNT_PAYLOAD = {
    "schema_version": "1.1",
    "rank_metric": "transaction_amount",
    "period": {
        "type": "rolling",
        "label": "최근 4주 누적",
        "start": "2026-08-24",
        "end": "2026-09-20",
        "window_days": 28,
        "latest_deal_date": "2026-09-19",
    },
    "region": "서울",
    "region_emoji": "🏙️",
    "display": {
        "period_label": "최근 4주(28일) 누적 · 기준일 2026-09-19",
        "metric_label": "거래 금액",
    },
    "rankings": [
        {
            "rank": 1,
            "complex_name": "현대7차",
            "district": "강남구 압구정동",
            "deal_amount_display": "78억 5,000만원",
            "deal_date": "2026-09-18",
        },
        {
            "rank": 2,
            "complex_name": "아크로리버파크",
            "district": "서초구 반포동",
            "deal_amount_display": "71억 원",
            "deal_date": "2026-09-15",
        },
        {
            "rank": 3,
            "complex_name": "래미안퍼스티지",
            "district": "서초구 반포동",
            "deal_amount_display": "64억 8,000만원",
            "deal_date": "2026-09-11",
        },
    ],
}

TRADE_COUNT_PAYLOAD = {
    "schema_version": "1.1",
    "rank_metric": "trade_count",
    "period": {
        "type": "rolling",
        "label": "최근 4주 누적",
        "start": "2026-08-24",
        "end": "2026-09-20",
        "window_days": 28,
        "latest_deal_date": "2026-09-19",
    },
    "region": "서울",
    "region_emoji": "🏙️",
    "display": {
        "period_label": "최근 4주(28일) 누적 · 기준일 2026-09-19",
        "metric_label": "거래 건수",
    },
    "rankings": [
        {"rank": 1, "complex_name": "주공아파트 5단지", "district": "송파구 잠실동", "trade_count": 34},
        {"rank": 2, "complex_name": "상계주공10(고층)", "district": "노원구 상계동", "trade_count": 21},
        {"rank": 3, "complex_name": "태강아파트(아이파크)", "district": "노원구 공릉동", "trade_count": 18},
        {"rank": 4, "complex_name": "잠실엘스", "district": "송파구 잠실동", "trade_count": 15},
        {"rank": 5, "complex_name": "한진한화그랑빌", "district": "노원구 월계동", "trade_count": 12},
    ],
}


def payload(base: dict) -> dict:
    return json.loads(json.dumps(base, ensure_ascii=False))


def write_parsed(tmp_path: Path, data: dict) -> Path:
    parsed_path = tmp_path / "parsed.json"
    parsed_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return parsed_path


# --------------------------------------------------------------------------
# 입력 로딩 (dict / 경로 / 폴더)
# --------------------------------------------------------------------------

def test_dict_입력은_evidence_path가_주어지면_메타데이터를_만든다():
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/ranking/parsed.json"
    )
    assert meta["evidence_path"] == "/tmp/ranking/parsed.json"


def test_dict_입력에_evidence_path가_없으면_실패한다():
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(payload(TRADE_COUNT_PAYLOAD))
    assert "evidence_path" in str(exc.value)


def test_파일_경로_입력은_evidence_path를_자동으로_채운다(tmp_path):
    parsed_path = write_parsed(tmp_path, payload(TRANSACTION_AMOUNT_PAYLOAD))
    meta = rank_metadata.build_rank_metadata(parsed_path)
    assert meta["evidence_path"] == str(parsed_path.resolve())


def test_폴더_경로_입력은_parsed_json을_찾는다(tmp_path):
    parsed_path = write_parsed(tmp_path, payload(TRADE_COUNT_PAYLOAD))
    meta = rank_metadata.build_rank_metadata(tmp_path)
    assert meta["evidence_path"] == str(parsed_path.resolve())


def test_존재하지_않는_경로는_실패한다(tmp_path):
    with pytest.raises(rank_metadata.RankMetadataError):
        rank_metadata.build_rank_metadata(tmp_path / "없는파일.json")


# --------------------------------------------------------------------------
# 필수 필드 부재 시 fail-closed
# --------------------------------------------------------------------------

@pytest.mark.parametrize("missing_key", ["rank_metric", "region", "period", "rankings"])
def test_최상위_필수_필드_누락시_실패한다(missing_key):
    data = payload(TRADE_COUNT_PAYLOAD)
    del data[missing_key]
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert missing_key in str(exc.value)


@pytest.mark.parametrize("missing_key", ["end", "window_days"])
def test_period_필수_필드_누락시_실패한다(missing_key):
    data = payload(TRADE_COUNT_PAYLOAD)
    del data["period"][missing_key]
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert missing_key in str(exc.value)


def test_빈_rankings는_실패한다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["rankings"] = []
    with pytest.raises(rank_metadata.RankMetadataError):
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")


@pytest.mark.parametrize("missing_key", ["rank", "complex_name", "district"])
def test_랭킹_행_필수_필드_누락시_실패한다(missing_key):
    data = payload(TRADE_COUNT_PAYLOAD)
    del data["rankings"][0][missing_key]
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert missing_key in str(exc.value)


def test_trade_count_지표인데_거래건수가_없으면_실패한다():
    data = payload(TRADE_COUNT_PAYLOAD)
    del data["rankings"][0]["trade_count"]
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert "trade_count" in str(exc.value)


def test_transaction_amount_지표인데_거래금액이_없으면_실패한다():
    data = payload(TRANSACTION_AMOUNT_PAYLOAD)
    del data["rankings"][0]["deal_amount_display"]
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert "deal_amount_display" in str(exc.value)


def test_지원하지_않는_rank_metric은_실패한다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["rank_metric"] = "price_change"
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert "price_change" in str(exc.value)


def test_빈_문자열_단지명은_누락으로_간주한다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["rankings"][0]["complex_name"] = "   "
    with pytest.raises(rank_metadata.RankMetadataError) as exc:
        rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert "complex_name" in str(exc.value)


# --------------------------------------------------------------------------
# 제목
# --------------------------------------------------------------------------

def test_제목은_1위_단지명으로_시작한다_trade_count():
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    assert meta["title"].startswith("주공아파트 5단지")


def test_제목은_1위_단지명으로_시작한다_transaction_amount():
    meta = rank_metadata.build_rank_metadata(
        payload(TRANSACTION_AMOUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    assert meta["title"].startswith("현대7차")


def test_제목은_100자를_넘지_않는다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["rankings"][0]["complex_name"] = "가" * 120
    data["region"] = "경기도용인시수지구성복동일대광역생활권"
    meta = rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert len(meta["title"]) <= 100
    assert meta["title"].startswith("가")


def test_제목은_실제_순위_개수만큼의_TopN을_쓴다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["rankings"] = data["rankings"][:3]
    meta = rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert "TOP3" in meta["title"]
    assert "TOP5" not in meta["title"]
    assert meta["top_n"] == 3


def test_순위가_5개면_Top5를_쓴다():
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    assert "TOP5" in meta["title"]
    assert meta["top_n"] == 5


# --------------------------------------------------------------------------
# 설명 / 태그
# --------------------------------------------------------------------------

def test_transaction_amount_설명_문구():
    meta = rank_metadata.build_rank_metadata(
        payload(TRANSACTION_AMOUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    description = meta["description"]
    assert "2026-08-24" in description and "2026-09-20" in description
    assert "정상 매매" in description
    assert "취소 제외" in description
    assert "거래금액 기준" in description


def test_trade_count_설명_문구():
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    assert "최근 4주 정상 매매 거래건수 기준" in meta["description"]
    assert "1위 주공아파트 5단지 · 송파구 잠실동 · 34건" in meta["description"]


def test_trade_count_90일_설명은_window_days에서_기간_문구를_만든다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["period"]["label"] = "최근 90일 누적"
    data["period"]["start"] = "2026-06-23"
    data["period"]["window_days"] = 90

    meta = rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")

    assert "최근 90일 정상 매매 거래건수 기준" in meta["description"]
    assert "최근 4주 정상 매매 거래건수 기준" not in meta["description"]


def test_설명에_상위_단지명이_모두_들어간다():
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    for row in TRADE_COUNT_PAYLOAD["rankings"]:
        assert row["complex_name"] in meta["description"]


def test_태그는_지역과_1위_단지를_포함한다():
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    tags = meta["tags"]
    assert isinstance(tags, list) and tags
    assert all(isinstance(tag, str) and tag.strip() for tag in tags)
    assert len(tags) == len(set(tags))
    assert "서울" in tags
    assert "주공아파트 5단지" in tags


# --------------------------------------------------------------------------
# 파일럿 fallback 금지
# --------------------------------------------------------------------------

@pytest.mark.parametrize("data", [TRADE_COUNT_PAYLOAD, TRANSACTION_AMOUNT_PAYLOAD])
def test_파일럿_fallback_값이_섞이지_않는다(data):
    meta = rank_metadata.build_rank_metadata(payload(data), evidence_path="/tmp/parsed.json")
    blob = json.dumps(meta, ensure_ascii=False)
    assert "힐스테이트기흥" not in blob
    assert "10억3천" not in blob
    assert "72㎡" not in blob


def test_data_parser_의_단일거래_SEO_빌더를_호출하지_않는다(monkeypatch):
    import src.data_parser as data_parser

    def explode(*args, **kwargs):
        raise AssertionError("build_shorts_seo_metadata must not be called")

    monkeypatch.setattr(data_parser, "build_shorts_seo_metadata", explode)
    monkeypatch.setattr(data_parser, "export_shorts_seo_metadata", explode)
    meta = rank_metadata.build_rank_metadata(
        payload(TRANSACTION_AMOUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    assert meta["title"]


# --------------------------------------------------------------------------
# 공통 메타 필드
# --------------------------------------------------------------------------

def test_메타데이터_공통_필드():
    meta = rank_metadata.build_rank_metadata(
        payload(TRANSACTION_AMOUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    assert meta["content_type"] == "regional_top5"
    assert meta["region"] == "서울"
    assert meta["rank_metric"] == "transaction_amount"
    assert meta["window_days"] == 28
    assert meta["week"] == "2026-W38"
    assert meta["evidence_path"] == "/tmp/parsed.json"


def test_명시적_week_값이_우선한다():
    data = payload(TRADE_COUNT_PAYLOAD)
    data["week"] = "2026-W30"
    meta = rank_metadata.build_rank_metadata(data, evidence_path="/tmp/parsed.json")
    assert meta["week"] == "2026-W30"


# --------------------------------------------------------------------------
# 매니페스트 export
# --------------------------------------------------------------------------

def test_매니페스트_파일명은_rank_shorts_규칙을_따른다(tmp_path):
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    manifest_path = rank_metadata.export_rank_manifest(
        meta,
        tmp_path,
        video_path="/videos/seoul.mp4",
        thumbnail_path="/videos/seoul_thumb.png",
    )
    assert manifest_path.name == f"{meta['slug']}_rank_shorts.json"
    assert manifest_path.name.endswith("_rank_shorts.json")
    assert manifest_path.parent == tmp_path


def test_매니페스트_내용은_업로드에_필요한_필드를_담는다(tmp_path):
    meta = rank_metadata.build_rank_metadata(
        payload(TRANSACTION_AMOUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    manifest_path = rank_metadata.export_rank_manifest(
        meta,
        tmp_path,
        video_path="/videos/seoul.mp4",
        thumbnail_path="/videos/seoul_thumb.png",
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["title"] == meta["title"]
    assert manifest["description"] == meta["description"]
    assert manifest["tags"] == meta["tags"]
    assert manifest["video_path"] == "/videos/seoul.mp4"
    assert manifest["thumbnail_path"] == "/videos/seoul_thumb.png"
    assert manifest["content_type"] == "regional_top5"
    assert manifest["week"] == meta["week"]
    assert manifest["region"] == "서울"
    assert manifest["evidence_path"] == "/tmp/parsed.json"
    assert manifest["rank_metric"] == "transaction_amount"
    assert manifest["window_days"] == 28


def test_매니페스트는_미디어를_생성하지_않는다(tmp_path):
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    manifest_path = rank_metadata.export_rank_manifest(
        meta,
        tmp_path,
        video_path=str(tmp_path / "없는영상.mp4"),
        thumbnail_path=str(tmp_path / "없는썸네일.png"),
    )
    assert [p.name for p in tmp_path.iterdir()] == [manifest_path.name]


def test_매니페스트는_video_path가_없으면_실패한다(tmp_path):
    meta = rank_metadata.build_rank_metadata(
        payload(TRADE_COUNT_PAYLOAD), evidence_path="/tmp/parsed.json"
    )
    with pytest.raises(rank_metadata.RankMetadataError):
        rank_metadata.export_rank_manifest(
            meta, tmp_path, video_path="", thumbnail_path="/videos/t.png"
        )
