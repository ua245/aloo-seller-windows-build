"""PyInstaller entry point for the one-file Windows executable."""

from aloo_seller import ads, ads_client, amazon, exports, finance, imports, inventory
from aloo_seller import keywords, operations, repricing, store, tavily, ui, vault
from aloo_seller.__main__ import main

# Keep domain modules referenced so one-file packaging retains them.
_PACKAGED = (ads, ads_client, amazon, exports, finance, imports, inventory,
             keywords, operations, repricing, store, tavily, ui, vault)


if __name__ == "__main__":
    raise SystemExit(main())
