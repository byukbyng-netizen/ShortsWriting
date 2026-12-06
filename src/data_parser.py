import re
import json
from decimal import Decimal
from pathlib import Path
from typing import List, Dict, Any

from src.opening_hook import coerce_opening_hook

_SINO_KOREAN_UNITS = ["", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"]


def format_price_krw_as_eok(price_krw: object) -> str:
    """원 단위 실거래가를 반올림 없이 억 단위 문자열로 직렬화한다."""
    value = (Decimal(str(price_krw)) / Decimal(100_000_000)).normalize()
    return f"{format(value, 'f')}억"

def num_to_korean_text(num_str: str) -> str:
    """
    0부터 9999까지의 아라비아 숫자를 순수 한글 발음(사인-코리안) 글자로 변환합니다.
    """
    num = int(num_str)
    if num < 10:
        return _SINO_KOREAN_UNITS[num]

    parts = []
    for place, label in ((1000, "천"), (100, "백"), (10, "십")):
        digit = (num // place) % 10
        if digit > 0:
            parts.append((_SINO_KOREAN_UNITS[digit] if digit > 1 else "") + label)
    one = num % 10
    if one > 0:
        parts.append(_SINO_KOREAN_UNITS[one])
    return "".join(parts)

_NATIVE_KOREAN_UNITS = ["", "하나", "둘", "셋", "넷", "다섯", "여섯", "일곱", "여덟", "아홉"]
_NATIVE_KOREAN_TENS = ["", "열", "스물", "서른", "마흔", "쉰", "예순", "일흔", "여든", "아흔"]

def native_korean_number(num: int) -> str:
    """
    1부터 99까지의 아라비아 숫자를 순우리말(고유어) 수 표기(하나~아흔아홉)로 변환합니다.
    """
    if num < 10:
        return _NATIVE_KOREAN_UNITS[num]
    t = num // 10
    u = num % 10
    return _NATIVE_KOREAN_TENS[t] + _NATIVE_KOREAN_UNITS[u]


def prepare_regional_top5_tts_text(text: str) -> str:
    """Convert Regional Top5 notation to natural Korean speech without changing display text."""
    def spoken(raw: str) -> str:
        return num_to_korean_text(str(int(raw.replace(",", ""))))

    def week_repl(match: re.Match[str]) -> str:
        return f"{spoken(match.group(1))}년 {spoken(match.group(2))}주"

    def date_repl(match: re.Match[str]) -> str:
        return f"{spoken(match.group(1))}년 {spoken(match.group(2))}월 {spoken(match.group(3))}일"

    def area_repl(match: re.Match[str]) -> str:
        whole, fraction = match.group(1), match.group(2)
        value = spoken(whole)
        if fraction:
            value += "점" + "".join(spoken(digit) for digit in fraction)
        return f"{value} 평방미터"

    def price_repl(match: re.Match[str]) -> str:
        value = f"{spoken(match.group(1))}억"
        if match.group(2):
            value += f" {spoken(match.group(2))}만원"
        return value

    text = re.sub(r"(\d{4})-W(\d{1,2})\b", week_repl, text)
    text = re.sub(r"(\d{4})-(\d{2})-(\d{2})", date_repl, text)
    text = re.sub(r"(\d+)(?:\.(\d+))?㎡", area_repl, text)
    text = re.sub(r"(\d+)억(?:\s+(\d{1,3}(?:,\d{3})*))?만원", price_repl, text)
    text = re.sub(r"(\d+)억", lambda match: f"{spoken(match.group(1))}억", text)
    text = re.sub(r"(\d+)층", lambda match: f"{spoken(match.group(1))}층", text)
    return text


def convert_price_to_korean(text: str) -> str:
    """
    텍스트 내 "16.5억", "10억3천", "18억" 등 억 단위 가격 표현에 포함된
    아라비아 숫자를 순수 한글 발음 문자열(예: "십육억 오천만 원")로 100% 치환합니다.
    """
    def repl_decimal(match):
        eok_korean = num_to_korean_text(match.group(1))
        cheon = match.group(2)
        val_cheon = int(cheon)
        if len(cheon) == 1:
            val_cheon *= 10
        if val_cheon == 0:
            return f"{eok_korean}억 원"
        if val_cheon >= 10:
            cheon_str = f"{num_to_korean_text(str(val_cheon // 10))}천"
            if val_cheon % 10 > 0:
                cheon_str += f"{num_to_korean_text(str(val_cheon % 10))}백"
        else:
            cheon_str = f"{num_to_korean_text(str(val_cheon))}백"
        return f"{eok_korean}억 {cheon_str}만 원"

    def repl_compact(match):
        eok_korean = num_to_korean_text(match.group(1))
        cheon_korean = num_to_korean_text(match.group(2))
        return f"{eok_korean}억 {cheon_korean}천만 원"

    def repl_plain(match):
        return f"{num_to_korean_text(match.group(1))}억 원"

    def repl_man(match):
        raw_num = match.group(1).replace(",", "")
        return f"{num_to_korean_text(raw_num)}만 원"

    # 1. 소수점 억 (예: 16.5억, 10.3억원)
    text = re.sub(r'(\d+)\.(\d+)억(?:\s*원)?', repl_decimal, text)
    # 2. 압축형 억+천 (예: 10억3천, 10억 3천만원)
    text = re.sub(r'(\d+)억\s*(\d+)천(?:만)?(?:\s*원)?', repl_compact, text)
    # 3. 나머지 단순 정수 억 (예: 18억)
    text = re.sub(r'(?<!\.)(\d+)억(?:\s*원)?', repl_plain, text)
    # 4. 억 단위가 없는 순수 "만원" 표현 (쉼표 구분 포함, 예: 4,700만 원)
    text = re.sub(r'(\d{1,3}(?:,\d{3})*)만\s*원', repl_man, text)
    return text

def normalize_korean_numbers(text: str) -> str:
    """
    TTS가 숫자를 자연스럽게 한글로 발음하도록 치환합니다.
    예: 10.3억 -> 십억 삼천만 원, 18억 -> 십팔억 원, 72.90㎡ -> 72.90제곱미터
    """
    # 1. 금액 쉼표 제거 및 한글 읽기 지원 (예: 10억 3,000만원 -> 10억 3천만 원)
    text = text.replace("3,000만원", "3천만 원")
    text = text.replace("3,000만 원", "3천만 원")
    text = text.replace("3,000", "3천")

    # 2. 억 단위 가격 표현을 순수 한글 발음으로 완전 치환 (소수점/압축형/정수 모두 지원)
    text = convert_price_to_korean(text)

    # 3. 면적 단위 치환 (예: 72.90㎡ -> 72.90제곱미터)
    text = re.sub(r'(\d+\.?\d*)㎡', r'\1제곱미터', text)

    # 4. 층수 및 퍼센트 치환
    text = re.sub(r'(\d+)층', r'\1층', text)
    text = re.sub(r'(\d+)%', r'\1퍼센트', text)

    return text

def validate_and_clean_scenario(scenario_data: dict, *, preserve_numeric_strings: bool = False) -> dict:
    """시나리오 스키마 검사와 TTS용 나레이션 정제.

    RankWriting regional Top5는 parsed.json의 수치 문자열을 정본으로 삼으므로
    ``preserve_numeric_strings=True``일 때는 발음용 숫자 변환을 수행하지 않는다.
    """
    if "header_title" not in scenario_data:
        scenario_data["header_title"] = "부동산 실거래 보고서"
        
    if "scenes" not in scenario_data:
        raise ValueError("시나리오 데이터에 'scenes' 리스트가 존재하지 않습니다.")
        
    for scene in scenario_data["scenes"]:
        narration = scene.get("narration", "")
        scene["narration_clean"] = narration if preserve_numeric_strings else normalize_korean_numbers(narration)
        
    return scenario_data

def parse_narrations_from_markdown(final_md_path: Path, complex_name: str, area_pyeong: str, trade_price: str) -> List[str]:
    # 0. BlogWriting에서 생성하여 제공하는 shorts_script.txt / shorts_script.md 파일이 존재하는지 우선 검사
    report_folder = final_md_path.parent
    for filename in ["shorts_script.txt", "shorts_script.md"]:
        script_file = report_folder / filename
        if script_file.exists():
            try:
                content = script_file.read_text(encoding="utf-8")
                lines = [line.strip() for line in content.splitlines() if line.strip()]
                
                # 씬 레이블(예: Scene 1:, 1씬:, 1. 등) 제거 정규식
                scene_pattern = re.compile(r'^(Scene\s*\d+|씬\s*\d+|\d+씬|\d+\.)\s*:?\s*', re.IGNORECASE)
                
                parsed_scenes = []
                for line in lines:
                    cleaned_line = scene_pattern.sub('', line).strip()
                    if cleaned_line:
                        parsed_scenes.append(cleaned_line)
                        
                if len(parsed_scenes) >= 6:
                    print(f"🎯 BlogWriting 생성 대본 감지 ({filename}) 및 파싱 완료!")
                    return parsed_scenes[:6]
            except Exception as e:
                print(f"⚠️ {filename} 대본 파싱 오류로 기존 Fallback을 실행합니다: {e}")

    # 파일 경로 및 이름 기반 파일럿 단지 매칭으로 최고 품질의 프리미엄 대본 즉각 리턴
    folder_name = final_md_path.parent.name
    if "성복역롯데캐슬골드타운" in folder_name or "성복역롯데캐슬골드타운" in complex_name:
        return [
            f"용인 수지 대장주, 성복역롯데캐슬골드타운 {area_pyeong}이 최근 {trade_price}원에 실거래 체결되었습니다. 18억 돌판 이후 불과 12일 만에 1억 5천만 원이 급조정된 거래입니다.",
            "이번 거래는 최고가 대비 낙폭은 컸지만, 단지 평균 평당가인 4,700만 원선에 안착하여 사실상 거품이 빠진 단지 시세 한복판 거래입니다.",
            "신분당선 성복역과 수지 롯데몰이 지하통로로 완벽히 직결되는 압도적인 대중교통 및 생활 편의성을 지니고 있습니다.",
            "다만 수지초등학교 도보 10분 거리로 완전한 초품아는 아니며, 무작위 배정인 수지 중학군 특성상 학군 인프라는 평범합니다.",
            "현재 수지구 투기과열지구 지정으로 주담대가 4억 원에 묶여 있으며 실거주 전제라 최소 현금 12억 5천만 원이 필요합니다.",
            "해당 단지의 보다 상세한 전세가율과 미래 투자성 분석 리포트는 roh-web.com에서 지금 확인하세요. 좋아요! 구독! 해주세요."
        ]
    elif "힐스테이트기흥" in folder_name or "힐스테이트기흥" in complex_name:
        return [
            f"용인 기흥역 초역세권 단지인 힐스테이트기흥 {area_pyeong}이 최근 {trade_price}원에 실거래 체결되었습니다.",
            "5월 한 달 동안에만 10억 원 밑에서 10억 8천만 원까지 단기 급등하며 매서운 가격 회복세를 보이고 있습니다.",
            "수인분당선 기흥역 지하철역과 에이케이몰이 단지와 직결되는 압도적인 입지 편의성과 한성초 안심 학군이 최고의 무기입니다.",
            "기흥역세권 일대 단지들 중 최고가 리딩 단지로서, 인근 타 단지 대비 약 10% 수준 높은 시세 프라이싱을 형성하고 있습니다.",
            "다만 반도체 클러스터 호재가 선반영된 단기 급등 피로감과 최근 가파른 전세 매물 감소에 따른 변동성은 고려해야 합니다.",
            "해당 단지의 보다 상세한 전세가율과 미래 투자성 분석 리포트는 roh-web.com에서 지금 확인하세요. 좋아요! 구독! 해주세요."
        ]

    default_narrations = [
        f"{complex_name} 전용 {area_pyeong}이 최근 {trade_price}원에 실거래 체결되었습니다.",
        "해당 단지는 최근 거래량 회복 흐름과 함께 시세 회복세가 뚜렷하게 관측되고 있습니다.",
        "인근 주요 교통망과 다양한 생활 인프라 시설 이용이 편리한 뛰어난 정주 여건이 강점입니다.",
        "주변 유사 단지들과의 비교를 통해 해당 아파트의 상대적 가치가 높게 형성되어 있습니다.",
        "최근 대출 규제 영향과 시장 매수 심리 변화에 따른 단기적인 시세 변동성은 주의가 필요합니다.",
        "해당 단지의 보다 상세한 전세가율과 미래 투자성 분석 리포트는 roh-web.com에서 지금 확인하세요. 좋아요! 구독! 해주세요."
    ]
    
    if not final_md_path.exists():
        return default_narrations
        
    try:
        content = final_md_path.read_text(encoding="utf-8")
        
        # 마크다운 표 및 이미지 정보, 특수문자 제거 정규식
        clean_content = re.sub(r'!\[.*?\]\(.*?\)', '', content)
        clean_content = re.sub(r'\|.*?\|', '', clean_content) # 표 행 제거
        clean_content = re.sub(r'[\*\_\#\-\━]+', '', clean_content)
        
        # 문장 단위 분할
        raw_sentences = re.split(r'[.!?\n]', clean_content)
        sentences = []
        for s in raw_sentences:
            s_clean = s.strip()
            # 의미 있는 길이(15자 이상 90자 이하)의 문장만 필터링
            if 15 <= len(s_clean) <= 90:
                sentences.append(s_clean)
                
        # 1. 인프라 문장 추출 (역, 지하철, 지하통로, 도보, 초등학교, 학군 등)
        infra_keywords = ["역", "지하철", "지하통로", "도보", "초등학교", "학군", "학원", "위치"]
        infra_sent = None
        for s in sentences:
            if any(k in s for k in infra_keywords):
                infra_sent = s + "."
                break
                
        # 2. 가격 흐름 문장 추출 (시세, 낙폭, 가격, 평균가, 저점, 실거래)
        price_keywords = ["시세", "낙폭", "가격", "평균가", "실거래", "거래", "KB"]
        price_sent = None
        for s in sentences:
            if any(k in s for k in price_keywords) and s != infra_sent:
                price_sent = s + "."
                break
                
        # 3. 규제/리스크/포인트 문장 추출 (대출, 규제, LTV, DSR, 금리, 자금)
        reg_keywords = ["규제", "대출", "LTV", "금리", "DSR", "자금", "실거주"]
        reg_sent = None
        for s in sentences:
            if any(k in s for k in reg_keywords) and s not in (infra_sent, price_sent):
                reg_sent = s + "."
                break
                
        if price_sent:
            default_narrations[1] = f"{price_sent}"
        if infra_sent:
            default_narrations[2] = f"{infra_sent}"
        # Scene 4 도 입지 우위 관련 문장이므로 인프라 관련 2순위 문장을 사용해 매끄럽게 연결
        infra_sent2 = None
        for s in sentences:
            if any(k in s for k in infra_keywords) and s not in (infra_sent, price_sent, reg_sent):
                infra_sent2 = s + "."
                break
        if infra_sent2:
            default_narrations[3] = f"{infra_sent2}"
        if reg_sent:
            default_narrations[4] = f"{reg_sent}"
            
    except Exception as e:
        print(f"⚠️ final.md 동적 나레이션 추출 중 오류 발생: {e}")
        
    return default_narrations

def resolve_property_meta(report_folder: Path) -> Dict[str, str]:
    """
    meta.json에서 단지명/평형/실거래가를 읽어 헤더 타이틀까지 계산합니다.
    (로컬 규칙 기반 Fallback과 shorts.md 파서가 공통으로 사용)
    """
    meta_file = report_folder / "meta.json"

    complex_name = "단지명"
    area_pyeong = "평형"
    trade_price = "실거래가"

    if meta_file.exists():
        try:
            with open(meta_file, 'r', encoding='utf-8') as f:
                meta = json.load(f)
            prop = meta.get("property", {})
            trade = meta.get("trade", {})
            complex_name = prop.get("complex_name", complex_name)
            supply_area = prop.get("supply_area_m2")
            if supply_area:
                area_pyeong = f"{int(round(supply_area / 3.3))}평형"
            else:
                exclusive_area = prop.get("exclusive_area_m2", 72.90)
                # 전용면적으로부터 공급면적 평형 추정 (일반적으로 전용 84㎡ -> 35평형, 전용 72㎡ -> 30평형)
                if 70 <= exclusive_area < 75:
                    area_pyeong = "30평형"
                elif 80 <= exclusive_area < 85:
                    area_pyeong = "35평형"
                elif 55 <= exclusive_area < 60:
                    area_pyeong = "25평형"
                else:
                    area_pyeong = f"{int(round((exclusive_area * 1.35) / 3.3))}평형"
            price_krw = trade.get("price_krw", 1030000000)
            trade_price = format_price_krw_as_eok(price_krw)
        except Exception as e:
            print(f"⚠️ meta.json 파싱 오류로 기본값을 사용합니다: {e}")

    return {
        "complex_name": complex_name,
        "area_pyeong": area_pyeong,
        "trade_price": trade_price,
        "header_title": f"{complex_name} | {area_pyeong} | {trade_price}",
    }

def extract_image_links_from_markdown(md_content: str) -> List[Dict[str, str]]:
    """
    final.md에서 ![caption](./images/filename.png) 마크다운 마커를 파싱하여
    캡션과 상대 이미지 경로 목록을 추출합니다.
    """
    pattern = r'!\[(.*?)\]\(\./?(images/[^\)]+)\)'
    matches = re.findall(pattern, md_content)
    return [{"caption": caption, "image_path": img_path} for caption, img_path in matches]

def parse_shorts_md(shorts_md_path: Path, report_folder: Path) -> List[Dict[str, Any]]:
    """
    BlogWriting이 생성하는 shorts.md 포맷(`## ` 구분 훅/Scene N/클로징 섹션,
    **화면**/**나레이션** 필드)을 그대로 씬 리스트로 변환합니다.
    섹션 개수는 파일에 있는 그대로(고정 6개가 아님) 사용합니다.
    """
    content = shorts_md_path.read_text(encoding="utf-8")
    # 앞에 "\n"을 더해두면 파일이 타이틀/설명 블록 없이 "## "로 바로 시작해도
    # (예: 위성 7씬 대본) 첫 섹션이 통째로 사라지지 않는다.
    raw_sections = ("\n" + content).split("\n## ")[1:]

    scenes = []
    for raw in raw_sections:
        title_line, _, body = raw.partition("\n")
        title = title_line.strip()

        if title.startswith("제작 메모"):
            continue

        # 화면: **화면**: 줄에서 이미지 파일명을 찾는다. "images/body-1.png"와 "body-1.png"
        # 표기를 모두 지원 — 파일명만 뽑아 images/ 하위 경로로 고정 해석한다.
        screen_line_match = re.search(r'\*\*화면\*\*:?\s*(.+)', body)
        image_filename = "thumbnail.png"
        if screen_line_match:
            filename_match = re.search(r'[\w\-\.]+\.(?:png|jpe?g)', screen_line_match.group(1), re.IGNORECASE)
            if filename_match:
                image_filename = filename_match.group(0)
        image_rel = f"images/{image_filename}"

        # 자막: growth 템플릿은 shorts.md의 명시 자막을 중앙 오버레이로 크게 보여준다.
        # 기존 템플릿에는 영향을 주지 않도록 scene 메타데이터로만 보존한다.
        caption_match = re.search(r'\*\*자막\*\*:?\s*`?([^`\n]+)`?', body)
        caption = caption_match.group(1).strip() if caption_match else title

        # 나레이션: **나레이션** 아래 `> "..."` 인용 블록 추출 (여러 줄이면 이어붙임)
        marker = "**나레이션**"
        marker_idx = body.find(marker)
        if marker_idx == -1:
            continue
        quote_lines = []
        for line in body[marker_idx + len(marker):].splitlines():
            line = line.strip()
            if not line:
                if quote_lines:
                    break
                continue
            if line.startswith(">"):
                quote_lines.append(line.lstrip(">").strip())
            else:
                break
        if not quote_lines:
            continue
        narration = " ".join(quote_lines).strip().strip('"').strip()

        scenes.append({
            "scene_id": len(scenes) + 1,
            "topic": title,
            "caption": caption,
            "image_file": str(report_folder / image_rel),
            "narration": narration,
        })

    return scenes

def build_shorts_scenario(report_folder: Path) -> Dict[str, Any]:
    """
    숏츠 시나리오 생성의 단일 진입점.
    1) report_folder/shorts.md가 있으면 그 대본을 그대로 사용 (최우선)
    2) 없으면 기존 로컬 규칙 기반 Fallback(파일럿 큐레이션 대본 → shorts_script.txt/md → final.md 동적 추출)으로 생성
    """
    shorts_md_path = report_folder / "shorts.md"
    if shorts_md_path.exists():
        scenes = parse_shorts_md(shorts_md_path, report_folder)
        if scenes:
            print(f"🎯 shorts.md 대본 감지 및 파싱 완료! ({len(scenes)}개 씬)")
            meta = resolve_property_meta(report_folder)
            return {"header_title": meta["header_title"], "scenes": scenes}
        print("⚠️ shorts.md 파싱 결과가 비어 있어 로컬 규칙 기반 Fallback으로 전환합니다.")

    final_md_path = report_folder / "final.md"
    final_md_content = final_md_path.read_text(encoding="utf-8") if final_md_path.exists() else ""
    extracted_images = extract_image_links_from_markdown(final_md_content)
    return parse_blogwriting_dir_by_markdown_links(report_folder, extracted_images)

def parse_blogwriting_dir_by_markdown_links(report_folder: Path, extracted_images: List[Dict[str, str]]) -> Dict[str, Any]:
    """
    로컬 규칙 기반 Fallback 어댑터 (shorts.md가 없을 때 사용).
    final.md에서 파싱한 이미지 순서를 6대 씬에 고정 배치합니다.
    """
    property_meta = resolve_property_meta(report_folder)
    complex_name = property_meta["complex_name"]
    area_pyeong = property_meta["area_pyeong"]
    trade_price = property_meta["trade_price"]
    header_title = property_meta["header_title"]

    # 이미지 에셋 매핑 준비
    img_thumb = "images/thumbnail.png"
    img_body1 = "images/body-1.png"
    img_body2 = "images/body-2.png"
    img_body3 = "images/body-3.png"
    img_body4 = "images/body-4.png"
    
    # 추출한 이미지 정보가 있는 경우 덮어쓰기
    for img in extracted_images:
        path_str = img.get("image_path", "")
        if "thumbnail" in path_str:
            img_thumb = path_str
        elif "body-1" in path_str:
            img_body1 = path_str
        elif "body-2" in path_str:
            img_body2 = path_str
        elif "body-3" in path_str:
            img_body3 = path_str
        elif "body-4" in path_str:
            img_body4 = path_str

    final_md_path = report_folder / "final.md"
    dyn_narrations = parse_narrations_from_markdown(final_md_path, complex_name, area_pyeong, trade_price)

    scenes = [
        {
            "scene_id": 1,
            "topic": "basic_trade_info",
            "image_file": img_thumb,
            "narration": dyn_narrations[0]
        },
        {
            "scene_id": 2,
            "topic": "price_trend",
            "image_file": img_body1,
            "narration": dyn_narrations[1]
        },
        {
            "scene_id": 3,
            "topic": "infrastructure",
            "image_file": img_body2,
            "narration": dyn_narrations[2]
        },
        {
            "scene_id": 4,
            "topic": "market_comparison",
            "image_file": img_thumb,
            "narration": dyn_narrations[3]
        },
        {
            "scene_id": 5,
            "topic": "market_point",
            "image_file": img_body3,
            "narration": dyn_narrations[4]
        },
        {
            "scene_id": 6,
            "topic": "website_conversion",
            "image_file": img_thumb,
            "narration": dyn_narrations[5]
        }
    ]
    
    # 이미지 절대 경로로 치환
    for s in scenes:
        s["image_file"] = str(report_folder / s["image_file"].lstrip("./"))
        
    return {
        "header_title": header_title,
        "scenes": scenes
    }

def build_shorts_seo_metadata(report_folder: Path) -> Dict[str, Any]:
    """
    아파트명/평형/실거래가/거래일 기반으로 YouTube Shorts / 네이버 클립용
    제목·설명·태그를 계산해 구조화된 값으로 반환합니다.
    (export_shorts_seo_metadata의 .txt 출력과 youtube_uploader의 업로드 스니펫이 공유)
    """
    meta_file = report_folder / "meta.json"

    if not meta_file.exists():
        raise ValueError(f"SEO metadata requires meta.json: {meta_file}")

    try:
        with open(meta_file, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        prop = meta.get("property", {})
        trade = meta.get("trade", {})
        complex_name = prop["complex_name"]
        area_m2 = float(prop["exclusive_area_m2"])
        exclusive_area = f"{round(area_m2, 1)}㎡"

        supply_area = prop.get("supply_area_m2")
        if supply_area:
            area_pyeong = f"{int(round(supply_area / 3.3))}평형"
        elif 70 <= area_m2 < 75:
            area_pyeong = "30평형"
        elif 80 <= area_m2 < 85:
            area_pyeong = "35평형"
        elif 55 <= area_m2 < 60:
            area_pyeong = "25평형"
        else:
            area_pyeong = f"{int(round((area_m2 * 1.35) / 3.3))}평형"

        price_krw = trade["price_krw"]
        trade_price = format_price_krw_as_eok(price_krw)
        deal_date = trade["deal_date"].replace("-", ".")
        floor = f"{trade.get('floor', '미상')}층"
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as e:
        raise ValueError(f"invalid SEO meta.json: {meta_file}") from e

    # 유튜브 및 네이버 숏폼 알고리즘 맞춤형 타이틀/설명 생성
    # 1. 숏폼 검색 노출을 위한 최적 제목 구성 (핵심 키워드를 제목 앞부분에 배치)
    seo_title = f"[실거래] {complex_name} {area_pyeong} {trade_price} 거래 체결! ({deal_date} 계약) #Shorts"

    # 2. 본문 설명 구성 (CTA 웹사이트 유도 및 키워드 풍부화)
    seo_description = f"""🔥 {complex_name} {area_pyeong} ({exclusive_area}) {floor} 실거래 분석 브리핑!
최근 {deal_date}에 체결된 실거래 가격은 {trade_price}입니다.

자세한 전세가율 흐름 및 향후 매물 시세 전망 등 상세 분석 리포트는 아래 링크에서 확인하세요!
👉 상세 리포트 보기: https://www.roh-web.com

#Shorts #네이버클립 #부동산실거래가 #부동산 #아파트실거래 #실거래가조회 #부동산쇼츠"""

    # 3. 검색 태그/키워드 모음 (유튜브 태그 및 네이버 클립 해시태그에 등록할 키워드들)
    seo_tags = [
        complex_name,
        f"{complex_name} 실거래가",
        f"{complex_name} {area_pyeong}",
        f"{complex_name} {trade_price}",
        f"{complex_name} {deal_date}",
        f"{complex_name} 시세",
        "아파트 실거래가",
        "부동산 실거래가 조회",
        "부동산 숏츠",
        "네이버 숏츠",
        "유튜브 쇼츠",
        "네이버 클립"
    ]

    return {
        "title": seo_title,
        "description": seo_description,
        "tags": seo_tags,
        "complex_name": complex_name,
        "area_pyeong": area_pyeong,
        "trade_price": trade_price,
    }

def export_shorts_seo_metadata(
    report_folder: Path,
    output_file_path: Path,
    opening_hook: dict | None = None,
):
    """
    build_shorts_seo_metadata()의 결과를 사람이 읽기 좋은 .txt로 저장하고,
    같은 폴더에 youtube_uploader가 그대로 소비할 수 있는 manifest.json도 함께 저장합니다.
    """
    meta = build_shorts_seo_metadata(report_folder)
    seo_tags_str = ", ".join(meta["tags"])
    trade_price = meta["trade_price"]

    content = f"""==================================================
📢 [유튜브 쇼츠 / 네이버 클립] 업로드용 검색 최적화(SEO) 정보
==================================================

1. 권장 제목 (Video Title) - 100자 이내:
--------------------------------------------------
{meta["title"]}

2. 권장 설명 (Video Description) - 핵심 검색어 및 CTA 포함:
--------------------------------------------------
{meta["description"]}

3. 추천 검색 태그 (Search Tags / Keywords):
--------------------------------------------------
{seo_tags_str}

4. 파일 정보 및 SEO 팁:
--------------------------------------------------
* 파일명 자체가 알고리즘에 수집되므로, 동영상 파일명을 아래와 같이 저장하여 업로드하세요.
파일명: {meta["complex_name"]}_{meta["area_pyeong"]}_{trade_price.replace('.', '_')}_실거래_shorts.mp4
"""

    output_file_path.write_text(content, encoding="utf-8")
    print(f"📝 검색 최적화 SEO 메타데이터 파일 생성 완료: {output_file_path}")

    # youtube_uploader.py가 BlogWriting 원본 폴더 경로 없이도 업로드에 필요한
    # 제목/설명/태그/파일 경로를 읽을 수 있도록 구조화된 manifest도 함께 기록
    video_path = output_file_path.with_suffix(".mp4")
    thumbnail_path = f"{video_path.with_suffix('')}_thumbnail.png"
    manifest_path = output_file_path.with_suffix(".json")
    manifest = {
        "title": meta["title"],
        "description": meta["description"],
        "tags": meta["tags"],
        "video_path": str(video_path),
        "thumbnail_path": thumbnail_path,
    }
    # 훅이 없을 때는 키 자체를 넣지 않아 기존 매니페스트와 동일하게 유지한다.
    normalized_hook = coerce_opening_hook(opening_hook)
    if normalized_hook:
        manifest["opening_hook"] = normalized_hook
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"📦 업로드용 매니페스트 생성 완료: {manifest_path}")

    return {
        "complex_name": meta["complex_name"],
        "area_pyeong": meta["area_pyeong"],
        "trade_price": meta["trade_price"]
    }
