"""P5-6 translated README files + real locale screenshots invariants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_translated_readmes_exist_link_languages_and_embed_screenshots():
    main = _read("README.md")
    for link in ("README-RU.md", "README-HE.md", "README-ZH.md"):
        assert link in main, f"main README missing language link {link}"
    expected = {
        "README-RU.md": ("# TripWise", "Запуск", "docs/screenshots/locale-ru.png", "README-HE.md", "README-ZH.md"),
        "README-HE.md": ("# TripWise", "הפעלה", "docs/screenshots/locale-he.png", "README-RU.md", "README-ZH.md"),
        "README-ZH.md": ("# TripWise", "运行", "docs/screenshots/locale-zh.png", "README-RU.md", "README-HE.md"),
    }
    for rel, markers in expected.items():
        text = _read(rel)
        for m in markers:
            assert m in text, f"{rel} missing {m}"
        assert "README.md" in text


def test_locale_screenshots_are_real_png_files():
    for loc in ("ru", "he", "zh"):
        p = ROOT / "docs" / "screenshots" / f"locale-{loc}.png"
        assert p.exists(), f"missing screenshot {p.name}"
        raw = p.read_bytes()
        assert raw[:8] == b"\x89PNG\r\n\x1a\n" and len(raw) > 50_000
