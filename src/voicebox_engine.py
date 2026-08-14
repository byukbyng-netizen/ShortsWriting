import time
from pathlib import Path
import requests
from src import config
from src.tts_engine import split_text_into_two_lines

def _wait_for_generation(generation_id: str) -> dict:
    """Voicebox POST /generate는 비동기이므로 완료(completed/failed)까지 폴링합니다."""
    deadline = time.monotonic() + config.VOICEBOX_POLL_TIMEOUT_SEC
    url = f"{config.VOICEBOX_BASE_URL}/history/{generation_id}"
    while time.monotonic() < deadline:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        if data["status"] in ("completed", "failed"):
            return data
        time.sleep(config.VOICEBOX_POLL_INTERVAL_SEC)
    raise TimeoutError(f"Voicebox 음성 생성 대기 시간 초과 (generation_id={generation_id})")

def _group_words(words: list) -> list:
    """edge-tts 경로와 동일한 '최대 6단어 또는 28자' 기준으로 청크를 그룹핑합니다."""
    chunks = []
    current = []
    for w in words:
        current.append(w)
        if len(current) >= 6 or len(" ".join(current)) >= 28:
            chunks.append(current)
            current = []
    if current:
        chunks.append(current)
    return chunks

def _estimate_subtitle_chunks(text: str, total_duration: float) -> list:
    """
    Voicebox는 단어별 타이밍을 제공하지 않으므로, 청크별 글자수(+쉼표/말줄임표
    호흡 가중치)에 비례해 total_duration을 분배하는 방식으로 start/end를 추정합니다.
    """
    word_chunks = _group_words(text.split())
    if not word_chunks:
        return []

    def weight(chunk_words):
        combined = " ".join(chunk_words)
        return len(combined) + combined.count(",") * 2 + combined.count("...") * 3

    weights = [weight(c) for c in word_chunks]
    total_weight = sum(weights) or 1

    subtitle_chunks = []
    cursor = 0.0
    for chunk_words, w in zip(word_chunks, weights):
        start = cursor
        end = cursor + total_duration * (w / total_weight)
        subtitle_chunks.append({
            "start": start,
            "end": end,
            "text": split_text_into_two_lines(" ".join(chunk_words))
        })
        cursor = end

    # calculateMetadata가 subtitle_chunks[-1].end로 프레임 길이를 계산하므로
    # 부동소수점 누적 오차가 실제 오디오 길이를 넘거나 못 미치지 않도록 보정
    subtitle_chunks[-1]["end"] = total_duration
    return subtitle_chunks

def generate_scene_audio(optimized_text: str, output_audio_path: str):
    """
    Voicebox REST API(클론 보이스)로 음성을 합성하고, 글자수 비례 추정 방식으로
    자막 동기화 데이터를 생성합니다. edge-tts 경로와 동일한 (path, subtitle_chunks) 형태를 반환.
    """
    payload = {
        "profile_id": config.VOICEBOX_PROFILE_ID,
        "text": optimized_text,
        "language": config.VOICEBOX_LANGUAGE,
    }
    if config.VOICEBOX_INSTRUCT:
        payload["instruct"] = config.VOICEBOX_INSTRUCT
    resp = requests.post(f"{config.VOICEBOX_BASE_URL}/generate", json=payload, timeout=30)
    resp.raise_for_status()
    generation_id = resp.json()["id"]

    result = _wait_for_generation(generation_id)
    if result["status"] != "completed":
        raise RuntimeError(f"Voicebox 음성 생성 실패: {result.get('error')}")

    audio_resp = requests.get(f"{config.VOICEBOX_BASE_URL}/audio/{generation_id}", timeout=30)
    audio_resp.raise_for_status()

    # Voicebox는 WAV를 반환하므로 (edge-tts의 mp3와 달리) 확장자를 실제 포맷에 맞게 교정
    wav_path = str(Path(output_audio_path).with_suffix(".wav"))
    Path(wav_path).parent.mkdir(parents=True, exist_ok=True)
    with open(wav_path, "wb") as f:
        f.write(audio_resp.content)

    subtitle_chunks = _estimate_subtitle_chunks(optimized_text, result["duration"])
    return wav_path, subtitle_chunks
