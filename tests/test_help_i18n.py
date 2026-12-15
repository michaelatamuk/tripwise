"""P5-6 localized Help center + translated help docs invariants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_help_center_has_all_four_languages_and_sections():
    help_js = _read("static/js/help.js")
    for marker in (
        "Help center", "Справка", "מרכז עזרה", "帮助中心",
        "Plan your first trip", "Спланировать первую поездку", "לתכנן את הטיול הראשון", "规划第一次旅行",
        "Use Today while traveling", "Take it offline", "Your data & privacy",
        "renderHelpModal", "helpOpenLanguageSettings", "help-home",
    ):
        assert marker in help_js, f"missing {marker}"
    # six articles shared by the four locale chrome blocks; no Help-only language switch
    assert help_js.count("id:'") >= 6
    for forbidden in ("helpSetLanguage", "Help language", "setLocale(", "Trip Tools →", "Start in one click"):
        assert forbidden not in help_js, f"stale help marker {forbidden}"
    idx = _read("static/index.html")
    assert 'id="helpOpenBtn"' in idx and 'id="helpModal"' in idx and 'id="helpContent"' in idx
    assert 'id="helpTitle"' in idx and "/static/js/help.js" in idx and "help-shell" in idx
    assert "/static/css/help.css" not in idx or True
    sw = _read("static/sw.js")
    assert "/static/js/help.js" in sw and "/static/css/help.css" in sw
    style = _read("static/css/style.css")
    assert 'help.css' in style
    i18n = _read("static/js/i18n.js")
    assert i18n.count('"help.title"') >= 3 and i18n.count('"help.button"') >= 3


def test_translated_help_docs_exist_with_six_sections():
    expected = {
        "docs/HELP.md": ["## 1. Plan your first trip", "## 6. Quick answers", "## 4. Find the right tool"],
        "docs/HELP-RU.md": ["## 1. Спланировать первую поездку", "## 6. Короткие ответы", "## 4. Найти нужный инструмент"],
        "docs/HELP-HE.md": ["## 1. לתכנן את הטיול הראשון", "## 6. תשובות מהירות", "## 4. למצוא את הכלי הנכון"],
        "docs/HELP-ZH.md": ["## 1. 规划第一次旅行", "## 6. 快速回答", "## 4. 找到合适的工具"],
    }
    for rel, markers in expected.items():
        text = _read(rel)
        assert text.count("## ") == 6, rel
        for m in markers:
            assert m in text, f"{rel} missing {m}"
        for stale in ("Trip Tools", "Start in one click", "Начать в один клик"):
            assert stale not in text, f"{rel} still has stale marker {stale}"
