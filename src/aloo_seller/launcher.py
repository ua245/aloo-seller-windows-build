"""PyInstaller entry point for the one-file Windows executable."""

from aloo_seller.__main__ import main


if __name__ == "__main__":
    raise SystemExit(main())
