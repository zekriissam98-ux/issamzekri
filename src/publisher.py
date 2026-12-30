import json
import logging
from pathlib import Path
from typing import Any

from .utils import ROOT, load_json

log = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]


class ApprovalRequiredError(RuntimeError):
    pass


def _approval_file(config: dict) -> Path:
    return ROOT / "data" / "approval.json"


def is_approved(config: dict) -> bool:
    # Two gates: env/config explicit flag + approval.json manual record
    env_ok = bool(config.get("youtube", {}).get("channel_approved_env"))
    record = load_json(_approval_file(config), default={})
    file_ok = bool(record.get("approved")) and bool(record.get("channel"))
    # require manual approval flag in config too
    require_manual = config.get("youtube", {}).get("require_manual_approval", True)
    if require_manual:
        return env_ok and file_ok
    return env_ok


def assert_publish_allowed(config: dict) -> None:
    yt = config.get("youtube", {})
    safety = config.get("safety", {})
    if safety.get("dry_run", True):
        raise ApprovalRequiredError("dry_run is enabled. Publishing is blocked.")
    if not yt.get("enabled", False):
        raise ApprovalRequiredError("youtube.enabled is false. Publishing is blocked.")
    if not is_approved(config):
        raise ApprovalRequiredError(
            "Publishing blocked: channel owner approval is required. "
            "Set YOUTUBE_CHANNEL_APPROVED=true in .env AND create data/approval.json "
            'with {"approved": true, "channel": "<your-channel-name>"} after reviewing a test video.'
        )


def get_youtube_service(config: dict):
    """Build an authenticated YouTube API service. Requires user-provided OAuth credentials."""
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build
    except Exception as e:
        raise RuntimeError(
            "Google API libraries are not installed. Run: pip install -r requirements.txt"
        ) from e

    client_secret = Path(config.get("youtube", {}).get("client_secret_file", ROOT / "config" / "client_secret.json"))
    token_file = Path(config.get("youtube", {}).get("token_file", ROOT / "config" / "token.json"))
    if not client_secret.exists():
        raise FileNotFoundError(
            f"Missing OAuth client secret file: {client_secret}. "
            "Create a Google Cloud OAuth Desktop app and download client_secret.json."
        )

    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secret), SCOPES)
            creds = flow.run_local_server(port=0)
        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json(), encoding="utf-8")

    return build("youtube", "v3", credentials=creds)


def upload_video(
    video_path: str | Path,
    metadata: dict[str, Any],
    config: dict,
    thumbnail_path: str | Path | None = None,
) -> dict[str, Any]:
    """Upload a video to YouTube. BLOCKED unless approved and dry_run is off."""
    assert_publish_allowed(config)

    try:
        from googleapiclient.http import MediaFileUpload
    except Exception as e:
        raise RuntimeError("Missing googleapiclient. Install requirements.") from e

    youtube = get_youtube_service(config)
    video_path = Path(video_path)
    if not video_path.exists():
        raise FileNotFoundError(f"Video not found: {video_path}")

    privacy = config.get("youtube", {}).get("privacy_status", "private")
    category_id = str(config.get("youtube", {}).get("category_id", "20"))

    body = {
        "snippet": {
            "title": metadata["youtube_title"],
            "description": metadata["description"],
            "tags": metadata.get("tags", []),
            "categoryId": category_id,
            "defaultLanguage": "ar",
            "defaultAudioLanguage": "ar",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            log.info("Upload progress: %.1f%%", status.progress() * 100)

    video_id = response.get("id")
    log.info("Uploaded video id=%s", video_id)

    # thumbnail
    if thumbnail_path and Path(thumbnail_path).exists():
        try:
            thumb_media = MediaFileUpload(str(thumbnail_path), mimetype="image/png")
            youtube.thumbnails().set(videoId=video_id, media_body=thumb_media).execute()
            log.info("Thumbnail uploaded for %s", video_id)
        except Exception as e:
            log.warning("Thumbnail upload failed: %s", e)

    return {"video_id": video_id, "privacy_status": privacy, "response": response}
