import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

def check(name, ok, detail=""):
    status = "OK" if ok else "MISSING"
    print(f"[{status}] {name}" + (f" - {detail}" if detail else ""))
    return 0 if ok else 1


def main():
    failures = 0
    print("== HARD GAMING AI setup check ==")
    failures += check("Python", sys.version_info >= (3, 10), sys.version.split()[0])
    failures += check("ffmpeg", shutil.which("ffmpeg") is not None, shutil.which("ffmpeg") or "")
    failures += check("ffprobe", shutil.which("ffprobe") is not None, shutil.which("ffprobe") or "")
    failures += check("config.yaml", (ROOT / "config/config.yaml").exists())
    failures += check("sources.yaml", (ROOT / "config/sources.yaml").exists())
    failures += check(".env (optional)", (ROOT / ".env").exists(), "copy .env.example to .env")

    # optional deps
    for mod in ["requests", "feedparser", "yaml", "PIL", "edge_tts"]:
        try:
            __import__(mod if mod != "PIL" else "PIL")
            ok = True
        except Exception:
            ok = False
        failures += check(f"python:{mod}", ok)

    # YouTube secrets (only needed for publish)
    print("\n-- YouTube publish (only needed when you enable upload) --")
    has_secret = (ROOT / "config/client_secret.json").exists()
    has_token = (ROOT / "config/token.json").exists()
    has_approval = (ROOT / "data/approval.json").exists()
    check("client_secret.json", has_secret, "required for YouTube upload")
    check("token.json", has_token, "created after first OAuth login")
    check("data/approval.json", has_approval, "required manual approval gate")

    print("\nResult:", "READY (core)" if failures == 0 else f"{failures} issue(s) found")
    return 1 if failures else 0

if __name__ == "__main__":
    raise SystemExit(main())
