import argparse
from pathlib import Path
from src import config, data_parser, tts_engine, video_engine
from src.opening_hook import resolve_opening_hook

def main():
    parser = argparse.ArgumentParser(description="BlogWriting 연동 실거래 전환형 숏츠 생성 파이프라인")
    parser.add_argument(
        "--folder",
        default=str(config.PILOT_TARGET_DIR),
        help="BlogWriting output 아파트 실거래 보고서 폴더 경로"
    )
    parser.add_argument(
        "--output",
        default=None,
        help="최종 숏츠 동영상 출력 경로 (기본값: ShortsWriting/output/하위 폴더명_shorts.mp4)"
    )
    parser.add_argument(
        "--opening-hook-json",
        default=None,
        help=(
            "오프닝 훅 JSON 파일 경로. 키는 region_label, price_label, badge, "
            "change_label, line 이고 값은 모두 문자열이다. 없거나 형식이 잘못되면 무시한다."
        ),
    )
    args = parser.parse_args()

    # 입력 폴더 존재 확인
    report_folder = Path(args.folder)
    if not report_folder.exists():
        raise FileNotFoundError(f"BlogWriting 대상 폴더를 찾을 수 없습니다: {report_folder}")

    opening_hook, hook_warning = resolve_opening_hook(args.opening_hook_json, report_folder)
    if hook_warning:
        print(f"⚠️ {hook_warning}")

    # 임시 메타데이터 읽기로 키워드 추출
    temp_meta_file = report_folder / "meta.json"
    complex_name = "아파트"
    area_pyeong = "평형"
    trade_price = "실거래가"
    if temp_meta_file.exists():
        try:
            import json
            with open(temp_meta_file, 'r', encoding='utf-8') as f:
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
            trade_price = data_parser.format_price_krw_as_eok(price_krw)
        except Exception:
            pass

    # 출력 비디오 경로 결정 (검색 최적화를 위해 키워드 포함 파일명으로 자동 작명 및 보고서 타이틀 하위 폴더 분리)
    if args.output is None:
        report_title = report_folder.name
        # output/[보고서타이틀] 폴더 생성
        target_output_dir = config.SHORTS_OUTPUT_DIR / report_title
        target_output_dir.mkdir(parents=True, exist_ok=True)
        
        safe_price = trade_price.replace(".", "_")
        video_name = f"{complex_name}_{area_pyeong}_{safe_price}_실거래_shorts.mp4"
        output_path = str(target_output_dir / video_name)
    else:
        output_path = args.output

    print("==================================================")
    print("🚀 부동산 실거래 숏츠 자동 생성 파이프라인 시작")
    print(f"📍 대상 리포트 폴더: {report_folder}")
    print(f"🎬 최종 비디오 출력: {output_path}")
    if opening_hook:
        hook_summary = (
            opening_hook.get("line")
            or opening_hook.get("price_label")
            or opening_hook.get("region_label")
        )
        print(f"🪝 오프닝 훅: {hook_summary}")
    print("==================================================")

    # Step 1: 대본 및 시나리오 씬 생성 (shorts.md 최우선, 없으면 로컬 규칙 기반 Fallback)
    print("\n[Step 1] 리포트(shorts.md 우선, 없으면 final.md/meta.json/images) 분석 및 시나리오 생성...")
    raw_scenario = data_parser.build_shorts_scenario(report_folder)
    is_rankwriting = (report_folder / "parsed.json").is_file()
    scenario_data = data_parser.validate_and_clean_scenario(
        raw_scenario, preserve_numeric_strings=is_rankwriting
    )
    
    # Step 2: 나레이션 오디오 파일 생성 (Voicebox 우선, 실패 시 edge-tts 폴백)
    print("\n[Step 2] Voicebox(폴백: edge-tts) 기반 한국어 나레이션 음성 파일 생성...")
    config.SHORTS_TEMP_AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    for scene in scenario_data["scenes"]:
        audio_filename = f"temp_scene_{scene['scene_id']}.mp3"
        audio_path = str(config.SHORTS_TEMP_AUDIO_DIR / audio_filename)
        print(f"🎙️ Scene {scene['scene_id']} 음성 생성 중: \"{scene['narration_clean'][:30]}...\"")
        audio_path, sub_chunks = tts_engine.generate_scene_audio(
            text=scene["narration_clean"],
            output_mp3_path=audio_path,
            complex_name=complex_name
        )
        scene["audio_path"] = audio_path
        scene["subtitle_chunks"] = sub_chunks

    # Step 3: Remotion 비디오 씬 합성 및 렌더링
    print("\n[Step 3] Remotion 비디오 프레임 합성 및 최종 MP4 인코딩...")
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    video_engine.render_shorts_video(scenario_data, output_path, opening_hook=opening_hook)
    
    # Step 4: 유튜브 / 네이버 클립 검색 최적화(SEO) 정보 파일 저장
    print("\n[Step 4] 검색 키워드가 포함된 유튜브/네이버클립 업로드용 SEO 메타 정보파일 추출...")
    seo_meta_path = Path(output_path).with_suffix(".txt")
    data_parser.export_shorts_seo_metadata(
        report_folder, seo_meta_path, opening_hook=opening_hook
    )

    print("\n==================================================")
    print("🎉 부동산 실거래 숏츠 파이프라인 생성 완료!")
    print(f"▶️ 비디오 파일: {output_path}")
    print(f"▶️ 썸네일 이미지: {str(Path(output_path).with_suffix(''))}_thumbnail.png")
    print(f"▶️ 업로드용 SEO 정보: {seo_meta_path}")
    print("==================================================")

if __name__ == "__main__":
    main()
