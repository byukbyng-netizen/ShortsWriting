"""오프닝 훅 입력 계약.

roh-prod가 렌더 전에 넘기는 결론 카드다. 모든 값은 문자열이며 비어 있을 수 있다.

.. code-block:: json

    {
      "region_label": "수원 영통",
      "price_label": "9.48억",
      "badge": "신고가",
      "change_label": "",
      "line": "9.48억 신고가"
    }

``badge``(예: 신고가)와 ``change_label``(예: 직전 대비 +8,000만)은 보통 둘 중 하나만
채워진다. 파일이 없거나 형식이 잘못되면 훅 없이 기존 영상과 동일하게 렌더한다.
"""

from __future__ import annotations

import json
from pathlib import Path

OPENING_HOOK_FIELDS = (
    "region_label",
    "price_label",
    "badge",
    "change_label",
    "line",
)


def normalize_opening_hook(raw: object) -> dict | None:
    """다섯 문자열 필드로 정규화한다.

    사용할 내용이 없으면 ``None``을 반환한다.
    객체가 아니거나 값이 문자열이 아니면 ``ValueError``를 던진다.
    """
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("객체여야 합니다")

    cleaned: dict[str, str] = {}
    for key in OPENING_HOOK_FIELDS:
        if key not in raw or raw[key] is None:
            cleaned[key] = ""
            continue
        value = raw[key]
        if not isinstance(value, str):
            raise ValueError(f"{key}는 문자열이어야 합니다")
        cleaned[key] = value.strip()

    if not any(cleaned.values()):
        return None
    return cleaned


def coerce_opening_hook(raw: object) -> dict | None:
    """정규화에 실패하거나 비어 있으면 ``None``."""
    try:
        return normalize_opening_hook(raw)
    except ValueError:
        return None


def resolve_opening_hook(
    explicit_json_path: str | None,
    report_folder: str | Path | None,
) -> tuple[dict | None, str | None]:
    """훅과 경고 메시지를 반환한다.

    ``--opening-hook-json``이 있으면 그 파일만 본다. 파일이 잘못되어도
    ``meta.json``으로 넘어가지 않는다. 인자가 없을 때만 보고서 폴더의
    ``meta.json`` ``opening_hook`` 키를 읽는다.
    """
    if explicit_json_path:
        path = Path(explicit_json_path)
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            return None, f"opening hook JSON을 무시합니다 (파일을 찾을 수 없습니다): {path}"
        except (OSError, UnicodeError, json.JSONDecodeError):
            return None, f"opening hook JSON을 무시합니다 (JSON을 읽을 수 없습니다): {path}"
        try:
            return normalize_opening_hook(raw), None
        except ValueError as exc:
            return None, f"opening hook JSON을 무시합니다 ({exc}): {path}"

    if report_folder is None:
        return None, None

    meta_file = Path(report_folder) / "meta.json"
    if not meta_file.is_file():
        return None, None
    try:
        meta = json.loads(meta_file.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None, None
    if not isinstance(meta, dict) or "opening_hook" not in meta:
        return None, None
    try:
        return normalize_opening_hook(meta.get("opening_hook")), None
    except ValueError as exc:
        return None, f"meta.json의 opening_hook을 무시합니다 ({exc})"
