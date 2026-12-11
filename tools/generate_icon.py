from __future__ import annotations

import sys
from pathlib import Path

RAPIDPY_ROOT = Path(__file__).resolve().parents[2]
if str(RAPIDPY_ROOT) not in sys.path:
    sys.path.insert(0, str(RAPIDPY_ROOT))

from rapidpy_common.app_icon import TileStyle, generate_icon_files, generate_icns, run_icon_cli

TILE = TileStyle(start_color="#939ca7", end_color="#5d6672")
FILL_RATIO = 0.78
SMALL_FILL_RATIO = 0.83
OPTICAL_OFFSET = (-0.012, -0.012)


def draw_icon(glyph_png: Path, output_png: Path, output_ico: Path) -> None:
    generate_icon_files(
        output_png=output_png,
        output_ico=output_ico,
        tile=TILE,
        glyph_path=glyph_png,
        fill_ratio=FILL_RATIO,
        small_fill_ratio=SMALL_FILL_RATIO,
        optical_offset=OPTICAL_OFFSET,
    )


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    return run_icon_cli(
        output_png=root / "assets" / "com_port_mapper_icon.png",
        output_ico=root / "assets" / "com_port_mapper_icon.ico",
        output_icns=root / "assets" / "com_port_mapper_icon.icns",
        iconset_name="com_port_mapper",
        tile=TILE,
        glyph_path=root / "assets" / "com_port_mapper_icon_glyph.png",
        fill_ratio=FILL_RATIO,
        small_fill_ratio=SMALL_FILL_RATIO,
        optical_offset=OPTICAL_OFFSET,
    )


if __name__ == "__main__":
    raise SystemExit(main())
