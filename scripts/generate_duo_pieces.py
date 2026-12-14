from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DUO_DIR = ROOT / "frontend" / "pieces" / "duo"

# Duolingo Chess inspired chunky, rounded, dual-tone vector palette
PALETTES = {
    "w": {
        "fill": "#FFFFFF",
        "shade": "#E2ECF4",
        "hi": "#FFFFFF",
        "stroke": "#A9BBCB",
        "base": "#CFDCE7",
        "detail": "#94A7B8",
        "eye": "#4B5C6B",
    },
    "b": {
        "fill": "#465564",
        "shade": "#333F4B",
        "hi": "#5E7184",
        "stroke": "#242D36",
        "base": "#2B3640",
        "detail": "#7D92A6",
        "eye": "#E2ECF4",
    },
}


def wrap_svg(body: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" fill="none">\n'
        '  <ellipse cx="50" cy="90" rx="31" ry="5.5" fill="#0F172A" fill-opacity="0.16"/>\n'
        f"{body}\n"
        "</svg>\n"
    )


def build_pawn(p: dict[str, str]) -> str:
    return wrap_svg(f"""  <!-- Base 3D lip -->
  <rect x="24" y="76" width="52" height="12" rx="6" fill="{p['base']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Body -->
  <path d="M31 77 C32 61 39 51 42 46 L58 46 C61 51 68 61 69 77 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <!-- Right shading -->
  <path d="M51 47 L57 47 C60 52 66 61 67 75 L51 75 Z" fill="{p['shade']}" opacity="0.65"/>
  <!-- Collar -->
  <rect x="34" y="42" width="32" height="9" rx="4.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Chunky round head -->
  <circle cx="50" cy="29" r="15.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <path d="M52 15.5 A13.5 13.5 0 0 1 52 42.5 A11 13.5 0 0 0 52 15.5 Z" fill="{p['shade']}" opacity="0.7"/>
  <!-- Cute specular highlight -->
  <ellipse cx="43.5" cy="23.5" rx="4.5" ry="3" transform="rotate(-25 43.5 23.5)" fill="{p['hi']}" opacity="0.75"/>""")


def build_rook(p: dict[str, str]) -> str:
    return wrap_svg(f"""  <!-- Base 3D lip -->
  <rect x="20" y="76" width="60" height="12" rx="6" fill="{p['base']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Tower body -->
  <path d="M28 76 L32 42 L68 42 L72 76 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <path d="M52 44 L66.5 44 L70 74.5 L52 74.5 Z" fill="{p['shade']}" opacity="0.65"/>
  <!-- Arch window detail -->
  <path d="M44 74 L44 61 A6 6 0 0 1 56 61 L56 74 Z" fill="{p['detail']}" opacity="0.45"/>
  <!-- Battlement crown (chunky rounded) -->
  <path d="M24 22 C24 19.5 26 18 28.5 18 L34.5 18 C37 18 39 19.5 39 22 L39 28 L43.5 28 L43.5 22 C43.5 19.5 45.5 18 48 18 L52 18 C54.5 18 56.5 19.5 56.5 22 L56.5 28 L61 28 L61 22 C61 19.5 63 18 65.5 18 L71.5 18 C74 18 76 19.5 76 22 L76 38 C76 41.5 73 44 69.5 44 L30.5 44 C27 44 24 41.5 24 38 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <!-- Top highlight -->
  <rect x="28" y="34" width="44" height="5" rx="2.5" fill="{p['shade']}" opacity="0.7"/>""")


def build_knight(p: dict[str, str]) -> str:
    return wrap_svg(f"""  <!-- Base 3D lip -->
  <rect x="20" y="76" width="60" height="12" rx="6" fill="{p['base']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Stylized rounded Duo-like horse silhouette -->
  <path d="M28 76 C28 63 36 56 41 49 C34 50 25 51 21 47 C17 43 19 36 25 32 L36 25 C37 18 41 13 46 13 C49 13 51 16 51 20 C61 20 71 27 74 39 C77 50 75 64 72 76 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <!-- Mane / back shade -->
  <path d="M55 23 C64 25 70 32 72 41 C75 51 73 64 70.5 74 L57 74 C60 60 60 44 55 23 Z" fill="{p['shade']}" opacity="0.7"/>
  <!-- Playful mane ridge -->
  <path d="M57 24 C66 28 70 37 70 48" stroke="{p['detail']}" stroke-width="4" stroke-linecap="round" opacity="0.55"/>
  <!-- Expressive friendly eye -->
  <circle cx="40" cy="32.5" r="3.4" fill="{p['eye']}"/>
  <circle cx="38.8" cy="31.3" r="1.1" fill="#FFFFFF"/>
  <!-- Cute nostril -->
  <circle cx="25.5" cy="41.5" r="1.7" fill="{p['detail']}" opacity="0.75"/>""")


def build_bishop(p: dict[str, str]) -> str:
    return wrap_svg(f"""  <!-- Base 3D lip -->
  <rect x="21" y="76" width="58" height="12" rx="6" fill="{p['base']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Lower robe -->
  <path d="M30 76 C32 63 37 56 40 53 L60 53 C63 56 68 63 70 76 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <path d="M51 54 L59 54 C62 57 66 64 68 74.5 L51 74.5 Z" fill="{p['shade']}" opacity="0.65"/>
  <!-- Collar ring -->
  <rect x="33" y="48" width="34" height="9" rx="4.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Teardrop mitre head -->
  <path d="M50 18 C64 25 69 38 62 49 L38 49 C31 38 36 25 50 18 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <path d="M50 20 C62 26 66 38 60.5 47.5 L50 47.5 Z" fill="{p['shade']}" opacity="0.65"/>
  <!-- Iconic diagonal mitre cut -->
  <path d="M52 29 L60 37" stroke="{p['stroke']}" stroke-width="3.8" stroke-linecap="round"/>
  <!-- Top rounded orb -->
  <circle cx="50" cy="14" r="6" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>""")


def build_queen(p: dict[str, str]) -> str:
    return wrap_svg(f"""  <!-- Base 3D lip -->
  <rect x="19" y="76" width="62" height="12" rx="6" fill="{p['base']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Crown skirt -->
  <path d="M27 76 L20 35 L38 49 L50 27 L62 49 L80 35 L73 76 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <!-- Right shading -->
  <path d="M50 30 L61.5 51 L77.5 38.5 L71.5 74.5 L50 74.5 Z" fill="{p['shade']}" opacity="0.62"/>
  <!-- Crown band -->
  <rect x="26" y="65" width="48" height="11" rx="5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Center gem -->
  <circle cx="50" cy="70.5" r="3.2" fill="{p['detail']}" opacity="0.7"/>
  <!-- Oversized rounded crown pearls -->
  <circle cx="19" cy="31" r="5.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <circle cx="50" cy="21" r="6.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <circle cx="81" cy="31" r="5.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>""")


def build_king(p: dict[str, str]) -> str:
    return wrap_svg(f"""  <!-- Base 3D lip -->
  <rect x="19" y="76" width="62" height="12" rx="6" fill="{p['base']}" stroke="{p['stroke']}" stroke-width="3.5"/>
  <!-- Chunky rounded cross on top -->
  <rect x="45.5" y="10" width="9" height="22" rx="4.5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.2"/>
  <rect x="38.5" y="15.5" width="23" height="8.5" rx="4.25" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.2"/>
  <!-- Royal double-lobed crown body -->
  <path d="M27 76 C21 63 17 47 24 38 C30 30 41 33 50 40 C59 33 70 30 76 38 C83 47 79 63 73 76 Z" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5" stroke-linejoin="round"/>
  <!-- Right shading -->
  <path d="M50 41.5 C59 35 69 32 74.5 39.5 C80.5 47.5 77 62 71.5 74.5 L50 74.5 Z" fill="{p['shade']}" opacity="0.62"/>
  <!-- Center ridge -->
  <path d="M50 40 L50 66" stroke="{p['stroke']}" stroke-width="3.2" stroke-linecap="round"/>
  <!-- Collar band -->
  <rect x="26" y="65" width="48" height="11" rx="5" fill="{p['fill']}" stroke="{p['stroke']}" stroke-width="3.5"/>""")


BUILDERS = {
    "P": build_pawn,
    "R": build_rook,
    "N": build_knight,
    "B": build_bishop,
    "Q": build_queen,
    "K": build_king,
}


def main() -> None:
    DUO_DIR.mkdir(parents=True, exist_ok=True)
    for color, palette in PALETTES.items():
        for kind, fn in BUILDERS.items():
            svg = fn(palette)
            (DUO_DIR / f"{color}{kind}.svg").write_text(svg, encoding="utf-8")
    print(f"[OK] Generated 12 Duolingo-style rounded vector pieces in {DUO_DIR}")


if __name__ == "__main__":
    main()
