"""RankWriting renderer input contract: numeric source strings must survive TTS preparation."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import data_parser


def test_rankwriting_tts_preparation_preserves_numeric_source_strings() -> None:
    source = "동탄역린스트라우스 15억 2,000만원, 84.27㎡, 7층, 2026-09-09"

    scenario = data_parser.validate_and_clean_scenario(
        {"scenes": [{"narration": source}]}, preserve_numeric_strings=True
    )

    assert scenario["scenes"][0]["narration_clean"] == source


def test_default_tts_preparation_keeps_existing_normalization_behavior() -> None:
    scenario = data_parser.validate_and_clean_scenario(
        {"scenes": [{"narration": "15억"}]}
    )

    assert scenario["scenes"][0]["narration_clean"] != "15억"
