import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from src import config

# Shared credential policy: the uploader and the read-only metrics collector use
# the same token file, so both required scopes must be retained on every refresh.
# Do not narrow this list to upload-only; doing so serializes upload-only metadata
# back into the shared token and blocks the metrics collector.
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
if config.YOUTUBE_PLAYLIST_ENABLED:
    SCOPES.append("https://www.googleapis.com/auth/youtube")
RETRYABLE_STATUS_CODES = {500, 502, 503, 504, 403}
MAX_RETRIES = 5

def get_authenticated_service():
    """
    token.json이 있으면 재사용(만료 시 자동 refresh)하고, 없으면 client_secret.json으로
    브라우저 OAuth 동의 플로우를 최초 1회 실행해 token.json에 저장합니다.
    """
    token_path = Path(config.YOUTUBE_TOKEN_PATH)
    client_secret_path = Path(config.YOUTUBE_CLIENT_SECRET_PATH)

    creds = None
    if token_path.exists():
        creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        # Scope 부족 credential은 삭제하거나 자동 재동의하지 않는다. 공유 token을
        # 보존한 채, 명시적으로 승인된 atomic reauthorization flow로만 교체한다.
        if creds and not creds.has_scopes(SCOPES):
            raise RuntimeError(
                "YouTube token scopes are insufficient for the shared uploader/metrics policy. "
                "Run the approved OAuth reauthorization workflow; the existing token was preserved."
            )

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secret_path.exists():
                raise FileNotFoundError(
                    f"YouTube OAuth 클라이언트 파일을 찾을 수 없습니다: {client_secret_path}\n"
                    "GCP 콘솔에서 OAuth 2.0 클라이언트 ID(데스크톱 앱)를 생성하고 "
                    f"client_secret.json을 위 경로에 배치하세요."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret_path), SCOPES)
            creds = flow.run_local_server(port=0)
        token_path.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)

def upload_video(youtube, video_path: str, title: str, description: str, tags: list,
                  category_id: str, privacy_status: str) -> str:
    """Resumable upload로 영상을 업로드하고, 일시적 오류는 지수 백오프로 재시도합니다."""
    body = {
        "snippet": {
            "title": title[:100],
            "description": description,
            "tags": tags,
            "categoryId": category_id,
            # 언어를 명시하지 않으면 Studio가 업로드마다 "동영상 언어 선택"을 요구한다.
            # defaultAudioLanguage를 ko로 지정해야 한국어 자동 자막도 생성된다.
            "defaultLanguage": config.YOUTUBE_VIDEO_LANGUAGE,
            "defaultAudioLanguage": config.YOUTUBE_AUDIO_LANGUAGE,
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": config.YOUTUBE_MADE_FOR_KIDS,
        },
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4", chunksize=-1, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    retry = 0
    while response is None:
        try:
            status, response = request.next_chunk()
            if status:
                print(f"⏫ 업로드 진행률: {int(status.progress() * 100)}%")
        except HttpError as e:
            if e.resp.status in RETRYABLE_STATUS_CODES and retry < MAX_RETRIES:
                wait = 2 ** retry
                print(f"⚠️ 업로드 오류(status={e.resp.status}), {wait}초 후 재시도 ({retry + 1}/{MAX_RETRIES})")
                time.sleep(wait)
                retry += 1
                continue
            raise

    return response["id"]

def resolve_playlist_id(youtube, title: str) -> str:
    """
    내 채널 재생목록 중 제목이 일치하는 것의 ID를 찾습니다(공백 무시 비교).
    찾지 못하면 보유 재생목록 목록을 안내하고 빈 문자열을 반환합니다(업로드는 계속 진행).
    """
    if config.YOUTUBE_PLAYLIST_ID:
        return config.YOUTUBE_PLAYLIST_ID

    def normalize(t: str) -> str:
        return "".join(t.split())

    target = normalize(title)
    titles = []
    page_token = None
    while True:
        resp = youtube.playlists().list(
            part="id,snippet", mine=True, maxResults=50, pageToken=page_token
        ).execute()
        for item in resp.get("items", []):
            item_title = item["snippet"]["title"]
            titles.append(item_title)
            if normalize(item_title) == target:
                return item["id"]
        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    print(f"⚠️ '{title}' 재생목록을 찾지 못해 재생목록 추가를 건너뜁니다.")
    print(f"   내 채널 재생목록: {', '.join(titles) if titles else '(없음)'}")
    print("   YouTube에서 재생목록을 먼저 만들거나 YOUTUBE_PLAYLIST_ID 환경변수로 직접 지정하세요.")
    return ""

def add_to_playlist(youtube, playlist_id: str, video_id: str) -> bool:
    """영상을 재생목록에 추가합니다. 이미 담겨 있으면 중복 추가하지 않습니다."""
    try:
        existing = youtube.playlistItems().list(
            part="id", playlistId=playlist_id, videoId=video_id, maxResults=1
        ).execute()
        if existing.get("items"):
            print("⏭️ 이미 재생목록에 담겨 있어 추가를 건너뜁니다.")
            return True

        youtube.playlistItems().insert(
            part="snippet",
            body={
                "snippet": {
                    "playlistId": playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": video_id},
                }
            },
        ).execute()
        print(f"📚 재생목록 추가 완료 (playlist_id={playlist_id})")
        return True
    except HttpError as e:
        print(f"⚠️ 재생목록 추가 실패(업로드는 정상 완료됨): {e}")
        return False

def set_thumbnail(youtube, video_id: str, thumbnail_path: str):
    """커스텀 썸네일 설정을 시도합니다. 채널이 자격 미달이면 경고만 남기고 넘어갑니다."""
    if not Path(thumbnail_path).exists():
        print(f"⚠️ 썸네일 파일이 없어 건너뜁니다: {thumbnail_path}")
        return
    try:
        youtube.thumbnails().set(
            videoId=video_id, media_body=MediaFileUpload(thumbnail_path, mimetype="image/png")
        ).execute()
        print("🖼️ 썸네일 설정 완료")
    except HttpError as e:
        print(f"⚠️ 썸네일 설정 실패(채널 자격 미달일 수 있음, 무시하고 진행): {e}")

def main():
    parser = argparse.ArgumentParser(description="생성된 숏츠 영상을 YouTube Shorts로 업로드")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--folder", help="output/<보고서명> 폴더 경로 (manifest.json 포함)")
    source.add_argument("--manifest", help="업로드할 canonical manifest JSON 경로")
    parser.add_argument("--privacy", default=config.YOUTUBE_DEFAULT_PRIVACY, choices=["private", "unlisted", "public"])
    parser.add_argument("--force", action="store_true", help="이미 업로드된 기록이 있어도 다시 업로드")
    args = parser.parse_args()

    if args.manifest:
        manifest_path = Path(args.manifest)
        report_folder = manifest_path.parent
    else:
        report_folder = Path(args.folder)
        manifest_path = report_folder / "manifest.json"
        if not manifest_path.exists():
            # export_shorts_seo_metadata()가 <video-stem>.json으로 저장하므로 폴더 내에서 탐색
            candidates = list(report_folder.glob("*.json"))
            manifest_path = candidates[0] if candidates else manifest_path

    if not manifest_path.exists():
        print(f"❌ manifest.json을 찾을 수 없습니다: {report_folder}")
        print("   먼저 `python -m src.main --folder <BlogWriting 보고서 폴더>`로 영상을 생성하세요.")
        return

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if manifest.get("youtube_video_id") and not args.force:
        print(f"⏭️ 이미 업로드됨 (video_id={manifest['youtube_video_id']}, url={manifest.get('youtube_url')})")
        print("   다시 업로드하려면 --force를 사용하세요.")
        # 재업로드는 하지 않되, 재생목록에 아직 안 담긴 과거 업로드분은 여기서 보정한다.
        # (재생목록 기능이 꺼져 있으면 아무것도 하지 않고 종료)
        if config.YOUTUBE_PLAYLIST_ENABLED and not manifest.get("playlist_id"):
            try:
                youtube = get_authenticated_service()
            except FileNotFoundError as e:
                print(f"❌ {e}")
                return
            playlist_id = resolve_playlist_id(youtube, config.YOUTUBE_PLAYLIST_TITLE)
            if playlist_id and add_to_playlist(youtube, playlist_id, manifest["youtube_video_id"]):
                manifest["playlist_id"] = playlist_id
                manifest["playlist_title"] = config.YOUTUBE_PLAYLIST_TITLE
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return

    video_path = manifest["video_path"]
    if not Path(video_path).exists():
        print(f"❌ 영상 파일을 찾을 수 없습니다: {video_path}")
        return

    print("==================================================")
    print("📤 YouTube Shorts 업로드 시작")
    print(f"🎬 영상: {video_path}")
    print(f"📝 제목: {manifest['title']}")
    print(f"🔒 공개범위: {args.privacy}")
    print("==================================================")

    try:
        youtube = get_authenticated_service()
    except FileNotFoundError as e:
        print(f"❌ {e}")
        return

    video_id = upload_video(
        youtube, video_path, manifest["title"], manifest["description"], manifest["tags"],
        config.YOUTUBE_CATEGORY_ID, args.privacy
    )
    set_thumbnail(youtube, video_id, manifest.get("thumbnail_path", ""))

    if config.YOUTUBE_PLAYLIST_ENABLED:
        playlist_id = resolve_playlist_id(youtube, config.YOUTUBE_PLAYLIST_TITLE)
        if playlist_id and add_to_playlist(youtube, playlist_id, video_id):
            manifest["playlist_id"] = playlist_id
            manifest["playlist_title"] = config.YOUTUBE_PLAYLIST_TITLE

    video_url = f"https://youtube.com/shorts/{video_id}"
    manifest["youtube_video_id"] = video_id
    manifest["youtube_url"] = video_url
    manifest["privacy_status"] = args.privacy
    manifest["uploaded_at"] = datetime.now(timezone.utc).isoformat()
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print("==================================================")
    print("🎉 업로드 완료!")
    print(f"▶️ {video_url}")
    print("==================================================")

if __name__ == "__main__":
    main()
