import os
import json
import subprocess
from pathlib import Path
from src import config
from src.opening_hook import coerce_opening_hook

import shutil

def normalize_color_metadata(mp4_path: str):
    """
    H.264 VUI의 색상 태그를 BT.709로 완전히 명시합니다.

    Remotion의 --color-space=bt709는 색 범위(tv)와 primaries까지만 기록하고
    transfer/matrix는 unknown으로 남기는데, 일부 플레이어(QuickTime 등 AVFoundation 계열)는
    이 미정의 조합에서 재생을 거부하거나 색을 임의 추정합니다.
    스트림 복사(-c copy) + 비트스트림 필터라 재인코딩 없이 태그만 교정합니다.
    """
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:
        print(f"⚠️ ffmpeg를 찾을 수 없어 색상 메타데이터 보정을 건너뜁니다: {e}")
        return

    src = Path(mp4_path)
    tmp = src.with_name(f"{src.stem}__colortag.mp4")

    cmd = [
        ffmpeg, "-y", "-v", "error",
        "-i", str(src),
        "-c", "copy",
        "-bsf:v", "h264_metadata="
                  "video_full_range_flag=0:"
                  "colour_primaries=1:"
                  "transfer_characteristics=1:"
                  "matrix_coefficients=1",
        "-movflags", "+faststart",
        str(tmp),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0 or not tmp.exists():
        print(f"⚠️ 색상 메타데이터 보정 실패(원본 유지): {result.stderr.strip()[:300]}")
        tmp.unlink(missing_ok=True)
        return

    tmp.replace(src)
    print("🎨 색상 메타데이터 BT.709 정규화 완료 (재인코딩 없음)")

def render_shorts_video(report_data: dict, output_mp4_path: str, opening_hook: dict | None = None):
    """
    기존 MoviePy 대신 Remotion CLI를 실행하여 React 기반 고성능 렌더링을 구동합니다.

    opening_hook이 있으면 input_bundle에만 싣는다. 씬 길이는 바꾸지 않는다.
    """
    remotion_project_dir = Path(config.SHORTS_BASE_DIR) / "remotion_renderer"
    public_dir = remotion_project_dir / "public"

    # public 내 임시 에셋 폴더 물리적 생성
    public_assets_temp = public_dir / "assets" / "temp"
    public_images = public_dir / "images"
    public_fonts = public_dir / "fonts"

    # 이전 리포트의 이미지/오디오가 남아 번들이 오염되지 않도록 매 렌더마다 초기화
    # (씬 수가 줄어든 리포트에서 이전 씬 오디오가 남는 문제 방지)
    shutil.rmtree(public_assets_temp, ignore_errors=True)
    shutil.rmtree(public_images, ignore_errors=True)

    public_assets_temp.mkdir(parents=True, exist_ok=True)
    public_images.mkdir(parents=True, exist_ok=True)
    public_fonts.mkdir(parents=True, exist_ok=True)

    # Remotion이 @font-face로 로드할 수 있도록 나눔고딕 볼드 폰트를 public/fonts로 동기화
    shutil.copy2(config.get_font_path(), public_fonts / "NanumGothicBold.ttf")

    # 1. Remotion에 인풋으로 넘겨줄 input_bundle.json 구성
    input_bundle = {
        "header_title": report_data["header_title"],
        "template": os.getenv("SHORTS_TEMPLATE", "report"),
        "scenes": []
    }
    
    for scene in report_data["scenes"]:
        img_path = Path(scene["image_file"])
        complex_photo_path = img_path.parent / "complex-photo.jpg"
        if not complex_photo_path.exists():
            # complex-photo.jpg가 없으면 썸네일을 배경 대용으로 활용
            complex_photo_path = img_path.parent / "thumbnail.png"
            
        # 오디오 및 인포그래픽 이미지 파일을 public 폴더로 물리적 복사
        dest_audio = public_assets_temp / Path(scene["audio_path"]).name
        shutil.copy2(scene["audio_path"], dest_audio)
        
        dest_img = public_images / img_path.name
        shutil.copy2(img_path, dest_img)
        
        dest_complex = public_images / complex_photo_path.name
        shutil.copy2(complex_photo_path, dest_complex)
        
        # Webpack dev server에서 인식하는 상대 주소 매핑
        resolved_img = f"/images/{img_path.name}"
        resolved_audio = f"/assets/temp/{Path(scene['audio_path']).name}"
        resolved_complex = f"/images/{complex_photo_path.name}"
        
        input_bundle["scenes"].append({
            "scene_id": scene["scene_id"],
            "topic": scene.get("topic", ""),
            "caption": scene.get("caption", scene.get("topic", "")),
            "narration": scene.get("narration", ""),
            "image_file": resolved_img,
            "audio_file": resolved_audio,
            "complex_photo": resolved_complex,
            "subtitle_chunks": scene["subtitle_chunks"]
        })

    # 형식이 잘못된 훅은 번들에 넣지 않는다. 키가 없으면 Remotion은 오늘과 같은 화면을 그린다.
    normalized_hook = coerce_opening_hook(opening_hook)
    if normalized_hook:
        input_bundle["opening_hook"] = normalized_hook

    temp_json_path = Path(config.SHORTS_BASE_DIR) / "assets" / "temp" / "input_bundle.json"
    temp_json_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(temp_json_path, "w", encoding="utf-8") as f:
        json.dump(input_bundle, f, ensure_ascii=False, indent=2)
        
    print(f"📝 Remotion 데이터 번들 저장 완료: {temp_json_path}")

    # 2. Remotion CLI 호출
    # npx remotion render src/index.tsx ShortsVideo output.mp4 --props=...
    # --color-space=bt709 : 한정 범위(tv) + bt709로 정식 태깅.
    #   미지정 시 Remotion 기본값(bt601)과 JPEG 중간 프레임 때문에 full-range(pc) +
    #   bt470bg/unknown/unknown으로 태깅되어, QuickTime 등 일부 플레이어가 재생을 거부함.
    #   (--image-format=png은 색 정확도를 더 높이지만 프레임 인코딩이 무거워져
    #    폰트 로딩 delayRender가 타임아웃되므로 사용하지 않는다)
    cmd = [
        "npx", "remotion", "render",
        "src/index.tsx", "ShortsVideo",
        str(Path(output_mp4_path).resolve()),
        f"--props={temp_json_path.resolve()}",
        "--color-space=bt709"
    ]
    
    print(f"🎬 Remotion CLI 구동 시작: {' '.join(cmd)}")
    
    # 실행 환경변수 전달
    env = os.environ.copy()
    
    result = subprocess.run(
        cmd, 
        cwd=str(remotion_project_dir), 
        capture_output=True, 
        text=True,
        env=env
    )
    
    if result.returncode != 0:
        print(f"❌ Remotion Stdout:\n{result.stdout}")
        print(f"❌ Remotion Stderr:\n{result.stderr}")
        raise RuntimeError(f"Remotion 렌더링 중 오류가 발생했습니다. (Exit Code {result.returncode})")
        
    print("🎉 Remotion 기반 비디오 렌더링 및 인코딩 성공!")

    # 2-1. 플레이어 호환성을 위해 색상 메타데이터를 BT.709로 완전 명시 (재인코딩 없음)
    normalize_color_metadata(output_mp4_path)

    # 3. 비주얼 브랜드 일관성을 위해 첫 화면 (Scene 1) 프레임을 썸네일 이미지 파일로도 함께 추출 저장
    # remotion-cli에서 썸네일을 직접 지정한 프레임에서 추출해 줍니다.
    cover_thumbnail_path = str(Path(output_mp4_path).with_suffix("")) + "_thumbnail.png"
    thumb_cmd = [
        "npx", "remotion", "still",
        "src/index.tsx", "ShortsVideo",
        cover_thumbnail_path,
        "--frame=15", # 첫 씬(15프레임 부근) 썸네일 추출
        f"--props={temp_json_path.resolve()}",
        "--overwrite"
    ]
    print(f"🖼️ 썸네일 정적 이미지 추출 중: {' '.join(thumb_cmd)}")
    thumb_result = subprocess.run(
        thumb_cmd,
        cwd=str(remotion_project_dir),
        capture_output=True,
        text=True,
        env=env
    )
    
    if thumb_result.returncode != 0:
        print(f"⚠️ 썸네일 이미지 추출 경고:\n{thumb_result.stderr}")
