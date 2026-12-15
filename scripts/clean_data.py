"""Repository-root launcher for the packaged cleaning command."""

import sys
from pathlib import Path

PACKAGE_SRC = Path(__file__).resolve().parents[1] / "bookmovie" / "src"
sys.path.insert(0, str(PACKAGE_SRC))

from bookmovie.cleaning import main


if __name__ == "__main__":
    main()
