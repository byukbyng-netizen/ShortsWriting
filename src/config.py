import os
from pathlib import Path

# Project Roots
SHORTS_BASE_DIR = Path(__file__).resolve().parent.parent
BLOGWRITING_DEFAULT_OUTPUT_DIR = Path(
    os.getenv("BLOGWRITING_OUTPUT_DIR", "/Users/johan/Project/BlogWriting/output")
)

# Default Pilot Target Folder
PILOT_FOLDER_NAME = "힐스테이트기흥-72㎡-10억3천"
PILOT_TARGET_DIR = BLOGWRITING_DEFAULT_OUTPUT_DIR / PILOT_FOLDER_NAME

# ShortsWriting Dedicated Output Paths (Isolated from BlogWriting)
SHORTS_OUTPUT_DIR = SHORTS_BASE_DIR / "output"
SHORTS_TEMP_AUDIO_DIR = SHORTS_BASE_DIR / "assets" / "temp"

# Video Canvas Specifications (1080x1920)
CANVAS_WIDTH = 1080
CANVAS_HEIGHT = 1920
FPS = 30

COLOR_HEADER_TEXT = "#F8FAFC"        # Slate-50 Header Text

# TTS Configuration
DEFAULT_VOICE = "ko-KR-InJoonNeural" # 신뢰감 있는 남성 톤
DEFAULT_RATE = "-5%"                 # 명확성 유지를 위한 rate

# TTS Engine Selection ("voicebox" 기본, 서버 다운/에러 시 edge-tts로 자동 폴백)
TTS_ENGINE = os.getenv("TTS_ENGINE", "voicebox")

# Voicebox (로컬 음성 클로닝) 설정 — https://github.com/jamiepine/voicebox
VOICEBOX_BASE_URL = os.getenv("VOICEBOX_BASE_URL", "http://127.0.0.1:17493")
VOICEBOX_PROFILE_ID = os.getenv("VOICEBOX_PROFILE_ID", "a6b3e1aa-26db-4957-a8db-cdc889c29d71")  # "아나운서" 클론 보이스
VOICEBOX_LANGUAGE = "ko"
VOICEBOX_POLL_INTERVAL_SEC = 0.5
VOICEBOX_POLL_TIMEOUT_SEC = 120
VOICEBOX_INSTRUCT = os.getenv(
    "VOICEBOX_INSTRUCT",
    "신뢰감 있는 뉴스 아나운서처럼 차분하고 또박또박한 발음으로, 감정 기복 없이 안정적인 톤으로 말해주세요.",
)

# YouTube Data API v3 업로드 설정
YOUTUBE_CLIENT_SECRET_PATH = os.getenv("YOUTUBE_CLIENT_SECRET_PATH", str(SHORTS_BASE_DIR / "client_secret.json"))
YOUTUBE_TOKEN_PATH = os.getenv("YOUTUBE_TOKEN_PATH", str(SHORTS_BASE_DIR / "token.json"))
YOUTUBE_CATEGORY_ID = os.getenv("YOUTUBE_CATEGORY_ID", "22")  # People & Blogs
YOUTUBE_DEFAULT_PRIVACY = os.getenv("YOUTUBE_DEFAULT_PRIVACY", "private")
# 제목/설명 언어와 음성 트랙 언어. 지정하지 않으면 YouTube Studio가 업로드마다
# "동영상 언어를 선택하세요" 확인을 요구하고, 한국어 자동 자막도 생성되지 않는다.
YOUTUBE_VIDEO_LANGUAGE = os.getenv("YOUTUBE_VIDEO_LANGUAGE", "ko")
YOUTUBE_AUDIO_LANGUAGE = os.getenv("YOUTUBE_AUDIO_LANGUAGE", "ko")
YOUTUBE_MADE_FOR_KIDS = False

# 업로드한 영상을 자동으로 재생목록에 담는 기능 (기본 비활성).
# 활성화하면 재생목록 조회/추가를 위해 youtube 스코프가 추가로 필요해지고,
# 기존 token.json이 무효가 되어 브라우저 재동의를 다시 거쳐야 한다.
# 켜려면: YOUTUBE_PLAYLIST_ENABLED=true
YOUTUBE_PLAYLIST_ENABLED = os.getenv("YOUTUBE_PLAYLIST_ENABLED", "false").strip().lower() in ("1", "true", "yes", "on")
# 대상 재생목록은 제목으로 조회한다(내 채널 재생목록 한정).
# 동명이 여러 개이거나 조회를 건너뛰고 싶으면 YOUTUBE_PLAYLIST_ID로 직접 지정한다.
YOUTUBE_PLAYLIST_TITLE = os.getenv("YOUTUBE_PLAYLIST_TITLE", "부동산 실거래 레포트")
YOUTUBE_PLAYLIST_ID = os.getenv("YOUTUBE_PLAYLIST_ID", "")

# Font Path Configuration
FONT_PATH = str(SHORTS_BASE_DIR / "fonts" / "NanumGothicBold.ttf")
# Fallback font path if local NanumGothicBold.ttf is missing
FALLBACK_FONT_PATH = "/System/Library/Fonts/Supplemental/AppleGothic.ttf"

def get_font_path() -> str:
    if os.path.exists(FONT_PATH):
        return FONT_PATH
    return FALLBACK_FONT_PATH
