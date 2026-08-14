import asyncio
import edge_tts
import re
from pathlib import Path
from src import config
from src.data_parser import num_to_korean_text, native_korean_number

def split_text_into_two_lines(text: str) -> str:
    """
    단어 리스트를 절반 지점에서 나누어 2줄(\n) 자막으로 만듭니다.
    """
    words = text.split()
    if len(words) <= 3:
        return text  # 3단어 이하의 짧은 단어는 개행 없이 출력
    mid = len(words) // 2
    return " ".join(words[:mid]) + "\n" + " ".join(words[mid:])

def preprocess_korean_text_for_breathing(text: str, complex_name: str = None) -> str:
    """
    TTS 기계음을 제거하기 위해 한글 조사/접속사 뒤에 쉼표를 배치하여 숨소리(호흡)를 유도하고,
    숫자와 단위를 발음 그대로 풀어써서 오독과 딱딱한 억양을 전면 수정합니다.
    가격의 아라비아 숫자 -> 한글 완전 치환은 data_parser.normalize_korean_numbers()에서
    선행 처리되므로, 여기서는 그 결과를 전제로 호흡/쉼표만 다룬다.
    """
    # 1. 주요 접속사 및 부사 뒤에 쉼표(호흡) 삽입
    pauses = ["다만", "하지만", "그리고", "한편", "그러나", "최근", "불과", "사실상", "현재"]
    for p in pauses:
        text = text.replace(f"{p} ", f"{p}, ")

    # 2. 아파트 단지명(임의의 단지에 일반 적용) 및 주요 체언 뒤에 끊어 읽기 쉼표 추가
    if complex_name:
        text = text.replace(f"{complex_name} ", f"{complex_name}, ")
    text = text.replace("직결되는 ", "직결되는, ")
    text = text.replace("묶여 있으며 ", "묶여 있으며, ")

    # 3. 완전 한글화된 가격("...억 원"/"...만 원") 뒤에 조사가 바로 붙는 경우 호흡 쉼표 삽입
    text = re.sub(r'(억 원|만 원)(에|이|은|는|을|이며)\s', r'\1\2, ', text)

    # 4. 평형 숫자를 순우리말 표기로 풀어쓰고 뒤에 호흡 쉼표 삽입 (예: 35평형이 -> 서른다섯 평형이, )
    def repl_pyeong(match):
        native = native_korean_number(int(match.group(1)))
        josa = match.group(2) or ""
        return f"{native} 평형{josa}, "
    text = re.sub(r'(\d+)평형(이|은|는|을|에)?\s', repl_pyeong, text)

    # 5. 일자 숫자를 한글 발음으로 풀어쓰고 뒤에 호흡 쉼표 삽입 (예: 12일 만에 -> 십이일 만에, )
    def repl_day(match):
        return f"{num_to_korean_text(match.group(1))}일 만에, "
    text = re.sub(r'(\d+)일 만에\s', repl_day, text)

    # 6. 도보 소요 시간(분) 숫자를 한글 발음으로 풀어쓰기 (예: 10분 -> 십분)
    text = re.sub(r'(\d+)분', lambda m: f"{num_to_korean_text(m.group(1))}분", text)

    text = text.replace("roh-web.com에서 ", "로웹닷컴에서, ")

    # 7. 마침표를 말줄임표로 변경하여 문장 간 충분한 쉬어가기(Pause) 확보
    text = text.replace(". ", "... ")

    return text

async def generate_speech_async(optimized_text: str, output_mp3_path: str, voice: str, rate: str):
    """edge-tts 비동기 스트림 저장 및 WordBoundary 기반 자막 동기화 데이터 생성"""
    communicate = edge_tts.Communicate(optimized_text, voice, rate=rate, boundary="WordBoundary")
    words = []
    
    # 미디어 저장과 메타데이터 수집을 동시에 스트리밍
    with open(output_mp3_path, "wb") as audio_file:
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                audio_file.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                # offset 및 duration은 100-nanosecond(10^7/sec) 단위를 초 단위로 변환
                start_sec = chunk["offset"] / 10000000.0
                duration_sec = chunk["duration"] / 10000000.0
                words.append({
                    "text": chunk["text"],
                    "start": start_sec,
                    "end": start_sec + duration_sec
                })
                
    # 단어들을 자막용 그룹(청크)으로 묶어 가독성 향상 (최대 6단어 또는 28글자 제한)
    subtitle_chunks = []
    current_words = []
    current_start = None
    
    for w in words:
        if current_start is None:
            current_start = w["start"]
        current_words.append(w["text"])
        current_end = w["end"]
        
        combined_text = " ".join(current_words)
        if len(current_words) >= 6 or len(combined_text) >= 28:
            formatted_text = split_text_into_two_lines(combined_text)
            subtitle_chunks.append({
                "start": current_start,
                "end": current_end,
                "text": formatted_text
            })
            current_words = []
            current_start = None
            
    # 남은 자막 수집
    if current_words:
        combined_text = " ".join(current_words)
        formatted_text = split_text_into_two_lines(combined_text)
        subtitle_chunks.append({
            "start": current_start,
            "end": words[-1]["end"],
            "text": formatted_text
        })
        
    return subtitle_chunks

def generate_scene_audio(text: str, output_mp3_path: str, voice: str = None, rate: str = None, complex_name: str = None):
    """
    설정된 TTS 엔진(config.TTS_ENGINE)으로 나레이션 오디오를 합성하는 디스패처.
    "voicebox"가 실패하면(서버 미구동/에러) edge-tts로 자동 폴백합니다.
    반환 형태는 엔진과 무관하게 항상 (오디오 경로, subtitle_chunks) 입니다.
    """
    optimized_text = preprocess_korean_text_for_breathing(text, complex_name)

    if config.TTS_ENGINE == "voicebox":
        try:
            from src import voicebox_engine
            return voicebox_engine.generate_scene_audio(optimized_text, output_mp3_path)
        except Exception as e:
            print(f"⚠️ Voicebox 음성 생성 실패, edge-tts로 폴백합니다: {e}")

    if voice is None:
        voice = config.DEFAULT_VOICE
    if rate is None:
        rate = config.DEFAULT_RATE

    # 출력 디렉토리 확인 및 생성
    Path(output_mp3_path).parent.mkdir(parents=True, exist_ok=True)

    # edge-tts 비동기 함수 실행 및 자막 동기화 정보 수집
    subtitle_chunks = asyncio.run(generate_speech_async(optimized_text, output_mp3_path, voice, rate))
    return output_mp3_path, subtitle_chunks
