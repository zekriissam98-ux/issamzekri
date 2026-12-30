import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.config import load_config
from src.publisher import get_youtube_service


def main():
    config = load_config()
    print("Starting YouTube OAuth flow...")
    print("A browser window will open. Sign in with the channel owner account.")
    service = get_youtube_service(config)
    # simple call to confirm auth
    resp = service.channels().list(part="snippet", mine=True).execute()
    items = resp.get("items", [])
    if not items:
        print("Authenticated, but no channel found for this account.")
        return
    ch = items[0]["snippet"]["title"]
    print(f"OK: connected channel: {ch}")
    print("Token saved to config/token.json (do NOT share it).")


if __name__ == "__main__":
    main()
