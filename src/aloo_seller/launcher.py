"""PyInstaller entry point for the one-file Windows executable."""

# Packaging retains domain modules through --collect-submodules aloo_seller.
# Do not import the Qt UI here; --smoke must run without loading Qt DLLs.
from aloo_seller.__main__ import main


if __name__ == "__main__":
    raise SystemExit(main())
