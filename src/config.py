from pathlib import Path
from typing import Any
import os
import yaml
from dotenv import load_dotenv

from .utils import ROOT


def load_config(config_path: str | Path | None = None) -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    path = Path(config_path) if config_path else ROOT / "config" / "config.yaml"
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}

    # env overrides (minimal, explicit)
    cfg.setdefault("youtube", {})
    cfg.setdefault("safety", {})
    cfg.setdefault("script", {})

    if os.getenv("LLM_PROVIDER"):
        cfg["script"]["provider"] = os.getenv("LLM_PROVIDER")
    if os.getenv("YOUTUBE_PRIVACY_STATUS"):
        cfg["youtube"]["privacy_status"] = os.getenv("YOUTUBE_PRIVACY_STATUS")

    # approval gate from env (default false)
    approved_env = os.getenv("YOUTUBE_CHANNEL_APPROVED", "").lower()
    cfg["youtube"]["channel_approved_env"] = approved_env == "true"

    cfg["_root"] = str(ROOT)
    return cfg


def load_sources(path: str | Path | None = None) -> list[dict[str, Any]]:
    p = Path(path) if path else ROOT / "config" / "sources.yaml"
    with open(p, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return data.get("sources", [])
