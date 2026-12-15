"""P5-6 localized Help center + translated help docs invariants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_help_center_has_all_four_languages_and_sections():
    help_js = _read("static/js/help.js")
    for marker in ("title: \"Help center\"", "title: \"Справка\"", "title: \"מרכז עזרה\"", "title: \"帮助中心\"",
                   "Start in one click", "Начать в один клик", "התחלה בקליק אחד", "一键开始",
                   "Accounts and privacy", "Аккаунт и приватность", "חשבון ופרטיות", "账户与隐私",
                   "helpSetLanguage", "renderHelpModal"):
        assert marker in help_js, f"missing {marker}"
    # each locale has 7 sections => 28 section objects total in the HELP catalog
    assert help_js.count("{ h: \"") == 28
    idx = _read("static/index.html")
    assert 'id="helpOpenBtn"' in idx and 'id="helpModal"' in idx and "/static/js/help.js" in idx
    sw = _read("static/sw.js")
    assert "/static/js/help.js" in sw
    i18n = _read("static/js/i18n.js")
    for phrase in ('"help.title": "Справка"', '"help.title": "מרכז עזרה"', '"help.title": "帮助中心"'):
        assert phrase in i18n
    assert i18n.count('"help.title"') >= 3 and i18n.count('"help.button"') >= 3


def test_translated_help_docs_exist_with_seven_sections():
    expected = {
        "docs/HELP.md": ["## 1. Start in one click", "## 7. Accounts and privacy"],
        "docs/HELP-RU.md": ["## 1. Начать в один клик", "## 7. Аккаунт и приватность"],
        "docs/HELP-HE.md": ["## 1. התחלה בקליק אחד", "## 7. חשבון ופרטיות"],
        "docs/HELP-ZH.md": ["## 1. 一键开始", "## 7. 账户与隐私"],
    }
    for rel, markers in expected.items():
        text = _read(rel)
        assert text.count("## ") == 7, rel
        for m in markers:
            assert m in text, f"{rel} missing {m}"
