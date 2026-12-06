# DEV_SPEC: 부동산 실거래 전환형 숏츠 생성기 (Remotion 최적화)

## 1. 목적
`BlogWriting` 프로젝트의 리서치 데이터와 인포그래픽 에셋 및 동적으로 전달되는 1분 대본을 바탕으로, 가독성과 정보 전달력을 극대화한 1080x1920 세로형 숏츠 MP4 비디오를 React 기반으로 자동 생성하고 자사 웹사이트(`roh-web.com`)로의 유입(CTA)을 극대화합니다.

---

## 2. 입력 인터페이스 규격 (Inputs)
파이프라인이 구동되는 보고서 폴더(`/Users/johan/Project/BlogWriting/output/[보고서명]/`) 하위에 배치되는 필수 입력 에셋 정의:
1. **`meta.json`**: 단지 기본 정보(아파트명, exclusive_area_m2, supply_area_m2, built_year) 및 당일 매매 실거래가(`price_krw`), 최근 거래 히스토리 데이터.
2. **`final.md`**: 상세 리서치 리포트 마크다운 본문.
3. **`images/`**: 대표 카드 이미지 자산 (`thumbnail.png`, `body-1.png` ~ `body-6.png`, `complex-photo.jpg` 전경 배경).
4. **`shorts.md` (최우선 대본 소스)**: `BlogWriting`이 생성하는, `## ` 구분 섹션(훅 → Scene 1..N → 클로징) 기반 완성 대본. 각 섹션은 `**화면**`(참조 이미지 경로), `**나레이션**`(`> "..."` 인용구), `**자막**` 필드를 포함. 존재하면 LLM 호출 없이 이 파일의 섹션 순서·이미지·나레이션을 그대로 씬으로 변환한다(`data_parser.build_shorts_scenario` → `parse_shorts_md`).
5. **`shorts_script.txt` 또는 `shorts_script.md`**: `shorts.md`가 없을 때 사용하는 로컬 규칙 기반 Fallback의 일부. 6대 씬 나레이션을 줄 단위로 나열한 단순 포맷(`Scene 1:` / `1씬:` 구분자).
   - *Fallback 순서*: `shorts.md` 없음 → `shorts_script.txt/md` 없음 → 파일럿 단지(성복동, 기흥) 큐레이션 대본 매핑 → `final.md`에서 가격 추이/입지 강점/규제·대출 리스크 관련 구문 동적 파싱. 이 경로는 LLM을 전혀 사용하지 않는다(과거 Gemini 연동은 제거됨).
6. **`opening_hook` (선택)**: 영상 초반 1.5–2초에 결론(가격)을 크게 보여 주는 훅. 없으면 화면·길이·매니페스트는 지금과 같다.
   - CLI: `python -m src.main --folder <보고서> --opening-hook-json <path>`
   - 인자를 생략하면 보고서 폴더 `meta.json`의 `opening_hook` 객체를 읽는다. CLI 경로를 주면 그 파일만 사용하고, 파일이 잘못되어도 `meta.json`으로 넘어가지 않는다.
   - JSON 객체. 키는 다섯 개이고 값은 모두 문자열(빈 문자열 허용)이다. 알 수 없는 키는 버린다.
     ```json
     {"region_label":"수원 영통","price_label":"9.48억","badge":"신고가","change_label":"","line":"9.48억 신고가"}
     ```
   - `price_label`을 가장 크게 그린다. `badge`가 있으면 빨간 배지(예: 신고가), `change_label`이 있으면 그 아래 노란 변동 문구(예: `직전 대비 +8,000만`)를 그린다. `price_label`이 비면 `line`을 큰 글씨로 쓴다.
   - 파일이 없거나, JSON이 아니거나, 값이 문자열이 아니거나, 다섯 필드가 모두 비어 있으면 경고만 남기고(빈 객체는 경고 없이) 훅 없이 계속 렌더한다.

---

## 3. 씬 구조
- **`shorts.md` 기반 생성 시**: 씬 개수와 순서는 `shorts.md`의 섹션 구성을 그대로 따른다(고정 6개가 아님 — 예: 훅 1개 + Scene 1~6 + 클로징 1개 = 8개 씬도 가능). 각 씬의 이미지는 해당 섹션의 `**화면**` 필드가 가리키는 파일(없으면 `thumbnail.png`), 나레이션은 `**나레이션**` 인용구를 그대로 사용한다.
- **로컬 규칙 기반 Fallback 시** (`shorts.md` 없음): 아래 고정 6대 씬 구조를 사용한다.
  1. **Scene 1 (Intro)**: 아파트명, 평수, 최근 실거래가 브리핑 및 시청자 후킹 (이미지: `thumbnail.png`)
  2. **Scene 2 (Trend)**: 시세 회복 타임라인 설명 (이미지: `body-1.png`)
  3. **Scene 3 (Infra)**: 입지 인프라 (지하철역 직결, GTX, 초등학교 도보권 등) 요약 (이미지: `body-2.png`)
  4. **Scene 4 (Market)**: 주변 단지 대비 시세 경쟁력 비교 (이미지: `thumbnail.png`)
  5. **Scene 5 (Point)**: 최근 시장 변화 포인트 (전세 급감 리스크, 반도체 호재 등) (이미지: `body-3.png` 또는 `body-4.png`)
  6. **Scene 6 (CTA)**: 웹사이트 상세 보고서 유도 및 좋아요/구독 유도 (이미지: `thumbnail.png`)

---

## 4. UI 및 1:3:1 Cinematic 레이아웃 규격 (1080x1920 세로형)
시청 몰입도를 최대로 올리기 위해 영상 화면을 세로형으로 삼등분 분할 구성합니다:

1. **상단 1/5 헤더 영역 (Height: 384px)**:
   - 순수 **Solid Black(#000000)** 바탕.
   - 대형 2줄 타이틀 배치: 첫 줄에는 단지명(58px, White), 둘째 줄에는 `평형 ∙ 실거래가 16.5억` 형태로 배치.
   - 가독성을 극대화하기 위해 평형에는 **Cyan Blue(#38bdf8)**, 실거래가 수치에는 **Yellow(#facc15)** 컬러 강조 효과를 부여합니다.
   
2. **중앙 3/5 인포그래픽 영역 (Height: 1152px)**:
   - 단지 전경사진(`complex-photo.jpg`)을 로드하여 가로세로 비율 유지 크롭 후 Blur(12px) 필터와 78% Slate 필터를 덮은 가동성 중심 배경 레이어 적용.
   - 그 위에 인포그래픽 이미지 카드가 가로 980px에 맞춰 배치되며, 재생 시간에 맞춰 **정방향 점진적 줌아웃(scale 1.0 ➔ 0.88) 및 2.5도 틸트(회전) 모션**을 통해 지루함을 방지합니다.

3. **하단 1/5 자막 & CTA 영역 (Height: 384px)**:
   - 순수 **Solid Black(#000000)** 바탕.
   - **2줄 대본 자막 디스플레이**: 최대 6단어/28글자 기준으로 청크를 모은 후, 대칭을 맞추어 중간에 강제 줄 바꿈(`\n`)이 삽입된 큰 폰트(48px, White) 자막을 오디오 싱크에 맞춰 출력합니다.
   - 최하단에는 `📊 상세 분석 리포트 확인 ➔ roh-web.com` 브랜드 CTA를 상시 고정하여 신뢰성과 전환율을 강화합니다.

---

## 5. 음성 합성 및 무비용 한국어 호흡 튜닝 전처리
- **TTS 엔진**: `TTS_ENGINE` 설정으로 이원화.
  - **기본**: [Voicebox](https://github.com/jamiepine/voicebox) 로컬 REST API(`http://127.0.0.1:17493`)를 통한 클론 보이스 합성 (`POST /generate` → 비동기 완료 대기 → `GET /audio/{id}`로 WAV 수신). 단어별 타이밍 데이터가 없어 자막 동기화는 청크별 글자수(+쉼표/말줄임표 가중치) 비례 추정 방식을 사용.
  - **폴백**: Voicebox 서버 미구동/에러 시 `edge-tts`(음성 모델: `ko-KR-InJoonNeural`, 발화 속도: `-5%`)로 자동 전환. edge-tts는 WordBoundary 이벤트로 단어별 타이밍을 정확히 제공.
- **한국어 호흡 및 발화 최적화 (Pre-processor)**: 아래 전처리는 두 엔진 모두에 동일하게 적용됩니다.
  - **정규식 기반 실거래가 치환 (`replace_price_phonetics`)**: 
    임의의 소수점 실거래 가격 패턴(`16.5억`, `10.3억원` 등)을 감지하기 위해 정규식(`(\d+)\.(\d+)억(?:원)?`)을 가동하여 억 및 천만 단위로 분류합니다.
  - **아라비아 숫자 완전 배제 (`num_to_korean_text`)**:
    TTS 엔진이 텍스트 내부의 숫자를 자의적으로 해석하여 조사를 중복 발화하는 에러(예: `"10억 3천만 원"` ➔ `"십억원 삼천만원"`)를 막기 위해, 모든 아라비아 숫자를 전처리 단계에서 순수 한글 발음용 문자열(**`"십억 삼천만 원"`**, **`"십육억 오천만 원"`**)로 100% 매핑 치환하여 전달합니다.
  - **쉼표(`,`)의 전략적 배치**: 주요 접속사(다만, 하지만, 그리고) 및 주요 조사 뒤에 쉼표를 삽입하여, 인공지능이 실제 성우처럼 **약 0.3초간 숨을 쉬어가며 억양의 완급 조절**을 취하도록 유도합니다.
  - **말줄임표(`...`) 전환**: 문장의 마침표를 말줄임표로 치환하여 다음 씬으로 연결될 때 자연스러운 휴지기를 획득합니다.
  - **주요 영문/수치 한글 풀어쓰기**: `35평형` ➔ `서른다섯 평형`, `12일` ➔ `십이일`, `roh-web.com` ➔ `로웹닷컴` 등으로 사전에 치환합니다.

---

## 6. 비디오 렌더링 엔진 (Remotion Integration)
- **런타임 환경**: React 18.3, TypeScript 5.4, Node.js, Puppeteer Chrome Headless / `remotion` `@remotion/cli` `@remotion/transitions` 4.0.231+
- **인터페이스 (`video_engine.render_shorts_video`)**:
  - 데이터 번들 `input_bundle.json`은 **`assets/temp/input_bundle.json`에 기록**하고, `npx remotion render`에 `--props=<절대경로>`로 전달합니다(`public/` 하위로 복사하지 않음).
  - `public/`에는 렌더가 `staticFile()`로 참조하는 **실제 에셋만 물리 복사**합니다: 씬 오디오 → `public/assets/temp/`, 인포그래픽·전경 이미지 → `public/images/`, 자막 폰트 → `public/fonts/NanumGothicBold.ttf`.
  - 매 렌더 시작 시 `public/assets/temp`, `public/images`를 **`rmtree`로 초기화**합니다. (씬 수가 줄어든 리포트에서 이전 렌더의 오디오·이미지가 남아 번들이 오염되는 문제 방지)
  - `complex-photo.jpg`가 없으면 `thumbnail.png`를 배경 대용으로 사용합니다.
- **씬 전환 및 타이밍 규격 (`timing.ts` 단일 소스)**: `Root.tsx(calculateMetadata)`와 `ShortsVideo.tsx`가 반드시 동일한 계산을 써야 하므로(어긋나면 영상 뒷부분이 조용히 잘림) 아래 값을 `timing.ts`에서 공유합니다.
  - `FPS = 30`, 씬 길이 = `subtitle_chunks[-1].end × FPS` + **tail padding 15프레임(≈0.5초)**, 최소 1초 보장.
  - 씬 간 **크로스페이드 12프레임** (`TransitionSeries` + `fade({ shouldFadeOutExitingScene: true })`). 나레이션 중첩을 막기 위해 tail padding(15f) 이하로 유지합니다.
  - 씬 오디오 **페이드 인/아웃 6프레임(≈0.2초)** 으로 전환 시 클릭/팝 노이즈 제거. 오디오가 짧을 때 `interpolate` 입력 범위가 비단조가 되지 않도록 `getSafeFadeFrames`로 보정.
  - **총 길이** = Σ(씬 길이) − (씬 수 − 1) × 12프레임. `calculateMetadata`로 오디오 총량에 맞춰 동적 연장(60초 초과 분량 지원).
- **폰트 로딩**: `fonts.ts`가 `delayRender`로 `NanumGothicBold.ttf` 로드 완료까지 프레임 캡처를 지연시켜 폰트 미적용 프레임이 찍히는 것을 방지합니다. 이미지도 네이티브 `<img>` 대신 Remotion `<Img>`를 사용해 로딩 미완료 프레임 깜빡임을 차단합니다.
- **props 미지정 방어**: `scenes`가 비어 있으면(Studio 단독 실행 등) 빈 화면 대신 실행 방법 안내 화면을 렌더합니다.
- **오프닝 훅 (`input_bundle.opening_hook`)**: 유효한 훅이 있을 때만 키를 넣는다. `report`와 `growth` 모두 합성 타임라인의 첫 60프레임(2초, 그중 45프레임=1.5초는 불투명) 동안 중앙 3/5 영역(y 384–1536)에만 결론 카드를 겹친다. 하단 자막 영역은 가리지 않고, 프레임을 추가하지 않아 `getTotalFrames`는 그대로다. 훅이 없으면 오버레이를 렌더하지 않는다. `growth` 1번 씬은 훅이 있을 때 고정 문구(`가격보다 먼저 볼 것` / `거래유형`) 대신 이 데이터를 쓰고, 그 2초 동안 본문 카드가 겹치지 않게 비운 뒤 기존 인포그래픽으로 돌아간다. `RegionalTop5Video`에는 넣지 않는다. 썸네일은 기존처럼 `--frame=15`라, 훅이 있을 때만 썸네일에도 카드가 담긴다.
- **색상 태깅 (`--color-space=bt709` + `normalize_color_metadata`)**:
  - Remotion 기본값(bt601)과 JPEG 중간 프레임 조합은 full-range(pc) + bt470bg로 태깅되어 QuickTime 등 일부 플레이어가 재생을 거부하므로 `--color-space=bt709`로 렌더합니다.
  - 그래도 transfer/matrix가 unknown으로 남으므로, 렌더 후 ffmpeg 비트스트림 필터(`h264_metadata`)로 `video_full_range_flag=0 / primaries=1 / transfer=1 / matrix=1`을 명시하고 `+faststart`를 적용합니다. **스트림 복사(`-c copy`)라 재인코딩이 없으며**, 실패해도 원본을 유지하고 경고만 남깁니다.
  - `--image-format=png`은 색 정확도가 더 높지만 프레임 인코딩이 무거워져 폰트 `delayRender`가 타임아웃되므로 사용하지 않습니다.

---

## 7. 산출물 규격 (Outputs)
`python -m src.main --folder <BlogWriting 보고서 폴더> [--output <경로>] [--opening-hook-json <훅 JSON>]` 실행 시, `--output` 미지정이면 **`ShortsWriting/output/[보고서 폴더명]/`** 하위에 검색 최적화 파일명으로 4종을 생성합니다.

- 파일명 규칙: `{단지명}_{평형}_{실거래가(소수점은 _)}_실거래_shorts.*` (예: `힐스테이트기흥_30평형_10_3억_실거래_shorts.mp4`) — 파일명 자체가 검색 알고리즘에 수집되므로 키워드를 포함시킵니다.
1. **`*_shorts.mp4`**: 1080x1920 / 30fps 최종 영상 (BT.709 태깅 완료).
2. **`*_shorts_thumbnail.png`**: `npx remotion still --frame=15`로 첫 씬에서 추출한 커버 썸네일. 추출 실패는 경고만 남기고 파이프라인을 중단하지 않습니다.
3. **`*_shorts.txt`**: 사람이 읽고 수동 업로드할 때 쓰는 SEO 정보 문서(권장 제목/설명/태그/파일명 팁).
4. **`*_shorts.json`**: `youtube_uploader`가 그대로 소비하는 **업로드 매니페스트**. `title` / `description` / `tags` / `video_path` / `thumbnail_path`를 담고, 오프닝 훅을 실제로 쓴 경우에만 `opening_hook`(위 §2의 다섯 문자열 필드)을 추가한다. 업로드 성공 시 `youtube_video_id` / `youtube_url` / `privacy_status` / `uploaded_at`이 추가 기록됩니다.

**SEO 메타 생성 규칙 (`data_parser.build_shorts_seo_metadata`)**: `meta.json`의 단지명·전용면적·공급면적(없으면 전용면적 기반 평형 추정)·`price_krw`·`deal_date`·`floor`로 아래를 계산하며, `.txt` 출력과 업로더 매니페스트가 **동일한 함수를 공유**합니다.
- 제목: `[실거래] {단지명} {평형} {가격} 거래 체결! ({거래일} 계약) #Shorts` (핵심 키워드 전면 배치, 업로드 시 100자 절단)
- 설명: 거래 요약 + `https://www.roh-web.com` CTA + 고정 해시태그 블록
- 태그: 단지명 조합 키워드 6종 + 일반 부동산/숏폼 키워드 6종

---

## 8. YouTube Shorts 자동 업로드 (`src/youtube_uploader.py`)
영상 생성과 분리된 독립 실행 단계입니다: `python -m src.youtube_uploader --folder output/<보고서명> [--privacy private|unlisted|public] [--force]`

- **인증**: YouTube Data API v3, 기본 스코프 `youtube.upload`(재생목록 기능을 켤 때만 `youtube` 스코프 추가). `token.json`이 있으면 재사용하고 만료 시 자동 refresh, 없으면 `client_secret.json`(GCP OAuth 2.0 데스크톱 앱)으로 브라우저 동의 플로우를 최초 1회 실행해 `token.json`에 저장합니다. 경로/카테고리/기본 공개범위는 모두 환경변수로 재정의 가능(`config.py`의 `YOUTUBE_*`, 기본 카테고리 22 People & Blogs, 기본 공개범위 `private`, `selfDeclaredMadeForKids=False`).
- **입력**: 대상 폴더의 `manifest.json`, 없으면 폴더 내 첫 `*.json`(= §7의 `*_shorts.json`)을 매니페스트로 사용합니다.
- **언어 지정**: `snippet.defaultLanguage` / `snippet.defaultAudioLanguage`를 `ko`로 명시합니다(`YOUTUBE_VIDEO_LANGUAGE` / `YOUTUBE_AUDIO_LANGUAGE`로 재정의 가능). 지정하지 않으면 Studio가 업로드마다 "동영상 언어를 선택하세요" 확인을 요구하고 한국어 자동 자막도 생성되지 않습니다. ("자막 인증(caption certification)"은 Data API에 노출되지 않는 필드라 미국 TV 방영분에 한해 Studio에서 수동 처리)
- **업로드**: `chunksize=-1` resumable upload로 진행률을 출력하며, `500/502/503/504/403` 응답은 **지수 백오프(1·2·4·8·16초)로 최대 5회 재시도**합니다.
- **썸네일**: `*_shorts_thumbnail.png`를 커스텀 썸네일로 설정하되, 파일이 없거나 채널 자격 미달로 실패하면 경고만 남기고 업로드는 성공 처리합니다.
- **재생목록 자동 편입 (`YOUTUBE_PLAYLIST_ENABLED`, 기본 `false` — 현재 배포 미적용)**: 켜면 업로드 직후 `YOUTUBE_PLAYLIST_TITLE`(기본 `부동산 실거래 레포트`) 재생목록을 내 채널에서 제목으로 조회(공백 무시 비교, 50개씩 페이지네이션)해 영상을 추가하고 매니페스트에 `playlist_id`/`playlist_title`을 기록합니다. `YOUTUBE_PLAYLIST_ID`로 조회를 건너뛸 수 있고, 재생목록이 없으면 보유 목록을 안내하고 건너뜁니다(업로드는 성공 처리). 이미 담긴 영상은 중복 추가하지 않으며, 이미 업로드된 영상은 재업로드 없이 재생목록 편입만 보정합니다. **켜는 순간 `youtube` 스코프가 필요해져 기존 `token.json`이 무효가 되고 브라우저 재동의가 필요합니다**(스코프 부족은 자동 감지 후 재동의 유도). GCP OAuth 동의 화면에도 해당 스코프를 미리 등록해야 합니다.
- **중복 방지**: 매니페스트에 `youtube_video_id`가 이미 있으면 건너뜁니다(`--force`로 재업로드). 성공 시 매니페스트에 영상 ID·URL·공개범위·업로드 시각(UTC ISO8601)을 기록합니다.

### 8.1 최초 1회 사전 준비 (GCP)
1. GCP 프로젝트에서 **YouTube Data API v3** 사용 설정.
2. **OAuth 동의 화면**: User Type `외부`, 범위에 `https://www.googleapis.com/auth/youtube.upload` 등록(재생목록 기능을 켤 경우 `https://www.googleapis.com/auth/youtube`도 추가). 게시 상태는 **프로덕션 권장**(§8.2 참조).
3. **OAuth 클라이언트 ID**는 반드시 **"데스크톱 앱"** 유형으로 발급 — 코드가 `flow.run_local_server(port=0)`(redirect `http://localhost`)를 사용하므로 웹 앱 유형은 동작하지 않습니다. 받은 JSON을 프로젝트 루트에 **`client_secret.json`** 이름으로 배치(경로는 `YOUTUBE_CLIENT_SECRET_PATH`로 재정의 가능).
4. 업로더를 처음 실행하면 브라우저 동의 후 루트에 `token.json`이 생성되고, 이후 실행은 무인으로 진행됩니다.
5. `client_secret*.json` / `token.json`은 `.gitignore`에 등록되어 커밋되지 않습니다.

> 파일럿 검증 완료(2026-08-16): 힐스테이트기흥 영상 업로드 + 커스텀 썸네일 설정까지 정상 동작 확인.

### 8.2 운영 제약 및 주의사항
- **refresh token 수명은 발급 시점의 게시 상태에 각인됩니다.** 동의 화면이 `테스트`인 상태에서 받은 토큰은 **7일 후 만료**되고, `프로덕션`에서 받은 토큰은 만료되지 않습니다. **프로덕션으로 전환해도 이미 발급된 토큰에는 소급 적용되지 않으므로, 전환 후 `token.json`을 지우고 재동의해야 합니다.**
  ```
  mv token.json token.json.bak && python -c "from src.youtube_uploader import get_authenticated_service; get_authenticated_service()"
  ```
  프로덕션에서도 권한 철회, 6개월 미사용, **요청 스코프 변경**(예: 재생목록 기능 활성화), 동일 계정·클라이언트 refresh token 100개 초과 시에는 무효화됩니다.
- **감사(audit) 전에는 공개 업로드가 불가합니다.** 심사받지 않은 API 클라이언트로 올린 영상은 `privacyStatus`를 `public`으로 지정해도 YouTube가 비공개로 잠급니다. 기본값이 `private`인 이유이며, 공개 전환은 당분간 YouTube Studio에서 수동으로 처리합니다.
- **할당량**: `videos.insert`는 1회 **1,600 units**, 일일 기본 할당량 10,000 units → **하루 약 6건**이 상한입니다. 초과 시 `quotaExceeded`가 발생하며 이는 재시도 대상 코드가 아니라 즉시 실패합니다(여러 폴더를 반복 실행할 때 주의).
- **썸네일 노출 범위**: 커스텀 썸네일은 **Shorts 피드에서는 표시되지 않습니다**(피드는 영상 첫 프레임을 그대로 재생). 채널 페이지 그리드·검색 결과·공유 링크 미리보기에서 노출되며, 본 파이프라인의 썸네일은 1080x1920 세로라 16:9로 표시되는 영역에서는 좌우 여백이 생깁니다.

---

## 9. 파이프라인 실행 순서 요약
```
python -m src.main --folder <BlogWriting 보고서 폴더> [--opening-hook-json <훅 JSON>]
  ├─ Step 1  시나리오 생성   data_parser.build_shorts_scenario → validate_and_clean_scenario   (§2, §3)
  ├─ Step 2  나레이션 합성   tts_engine.generate_scene_audio (Voicebox → edge-tts 폴백)        (§5)
  ├─ Step 3  영상 렌더링     video_engine.render_shorts_video (Remotion → BT.709 → 썸네일)     (§4, §6)
  └─ Step 4  SEO/매니페스트  data_parser.export_shorts_seo_metadata (.txt + .json)             (§7)

python -m src.youtube_uploader --folder output/<보고서명>
  └─ 매니페스트 기반 YouTube Shorts 업로드 및 결과 기록                                        (§8)
```
- 기본 대상 폴더는 `config.PILOT_TARGET_DIR`(`BLOGWRITING_OUTPUT_DIR` 환경변수 + 파일럿 단지명)입니다.
- Step 1~4는 **LLM을 전혀 호출하지 않습니다**(과거 Gemini 연동은 제거됨). 외부 네트워크 의존은 edge-tts 폴백과 YouTube 업로드뿐입니다.
