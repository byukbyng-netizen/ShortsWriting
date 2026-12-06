from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from src import config
from src import youtube_uploader as uploader


def test_shared_uploader_scopes_preserve_metrics_readonly_access() -> None:
    assert uploader.SCOPES[:2] == [
        "https://www.googleapis.com/auth/youtube.upload",
        "https://www.googleapis.com/auth/youtube.readonly",
    ]


def test_insufficient_token_scopes_fail_closed_without_deletion(tmp_path, monkeypatch) -> None:
    token_path = tmp_path / "token.json"
    token_path.write_text("placeholder", encoding="utf-8")
    monkeypatch.setattr(config, "YOUTUBE_TOKEN_PATH", str(token_path))
    fake_credentials = MagicMock()
    fake_credentials.has_scopes.return_value = False

    with patch.object(uploader.Credentials, "from_authorized_user_file", return_value=fake_credentials):
        with pytest.raises(RuntimeError, match="existing token was preserved"):
            uploader.get_authenticated_service()

    assert token_path.exists()
