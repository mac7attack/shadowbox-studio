"""Download open-licensed Google Fonts and their OFL license files into fonts/."""
from __future__ import annotations

import os
import sys
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl"

FONTS = [
    ("greatvibes", "GreatVibes-Regular.ttf", f"{BASE}/greatvibes/GreatVibes-Regular.ttf", f"{BASE}/greatvibes/OFL.txt"),
    ("pacifico", "Pacifico-Regular.ttf", f"{BASE}/pacifico/Pacifico-Regular.ttf", f"{BASE}/pacifico/OFL.txt"),
    ("playfairdisplay", "PlayfairDisplay-Bold.ttf", f"{BASE}/playfairdisplay/PlayfairDisplay%5Bwght%5D.ttf", f"{BASE}/playfairdisplay/OFL.txt"),
    ("montserrat", "Montserrat-Bold.ttf", f"{BASE}/montserrat/Montserrat%5Bwght%5D.ttf", f"{BASE}/montserrat/OFL.txt"),
    ("allertastencil", "AllertaStencil-Regular.ttf", f"{BASE}/allertastencil/AllertaStencil-Regular.ttf", f"{BASE}/allertastencil/OFL.txt"),
]

# Static fallback URLs in case a variable font fails or needs static weights
FALLBACKS = {
    "PlayfairDisplay-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/playfairdisplay/static/PlayfairDisplay-Bold.ttf",
    "Montserrat-Bold.ttf": "https://raw.githubusercontent.com/google/fonts/main/ofl/montserrat/static/Montserrat-Bold.ttf",
}


def download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "ShadowboxStudio/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        dest.write_bytes(resp.read())


def main() -> None:
    out_dir = Path(os.environ.get("FONTS_DIR", Path(__file__).resolve().parent.parent / "fonts"))
    out_dir.mkdir(parents=True, exist_ok=True)

    for folder, filename, url, lic_url in FONTS:
        dest = out_dir / filename
        if not dest.exists():
            # Prefer static Bold for variable families if available
            primary_url = FALLBACKS.get(filename, url)
            try:
                print(f"Downloading {filename} from {primary_url}")
                download(primary_url, dest)
            except Exception as exc:
                if primary_url != url:
                    print(f"Static fallback failed ({exc}), trying {url}")
                    download(url, dest)
                else:
                    raise
        lic_dest = out_dir / f"{folder}-OFL.txt"
        if not lic_dest.exists():
            try:
                download(lic_url, lic_dest)
            except Exception as exc:
                print(f"Warning: could not fetch license for {folder}: {exc}", file=sys.stderr)

    print(f"All fonts ready in {out_dir}")


if __name__ == "__main__":
    main()
