"""Download Google's pinned Face Landmarker task bundle."""

import urllib.request
from pathlib import Path

URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
DEST = Path(__file__).resolve().parents[1] / "models" / "face_landmarker.task"


def main():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if DEST.is_file() and DEST.stat().st_size > 1_000_000:
        print(f"Already downloaded: {DEST}")
        return
    temporary = DEST.with_suffix(".download")
    try:
        urllib.request.urlretrieve(URL, temporary)
        if temporary.stat().st_size < 1_000_000:
            raise RuntimeError("Model download is unexpectedly small")
        temporary.replace(DEST)
        print(f"Downloaded {DEST} ({DEST.stat().st_size:,} bytes)")
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
