import json
from pathlib import Path
from typing import Any, Dict

LOCALES_DIR = Path(__file__).parent.parent / "locales"


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


class I18nManager:
    def __init__(self) -> None:
        self._translations: Dict[str, Dict[str, Any]] = {}
        self._load_translations()

    def _load_translations(self) -> None:
        for lang in ["tr", "en"]:
            file_path = LOCALES_DIR / f"{lang}.json"
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    self._translations[lang] = json.load(f)
            except (FileNotFoundError, json.JSONDecodeError):
                self._translations[lang] = {}

    def _safe_format(self, template: str, params: Dict[str, Any]) -> str:
        try:
            return template.format_map(_SafeDict(params))
        except Exception:
            return template

    def render_rule_message(
        self, rule_code: str, params: Dict[str, Any], lang: str = "tr"
    ) -> Dict[str, str]:
        """
        Hem düz metin (str) hem de {"title": ..., "description": ...} yapısındaki JSON kayıtlarını
        güvenli şekilde formatlayarak standart {"title": ..., "description": ...} sözlüğü döndürür.
        """
        lang_translations = self._translations.get(lang, self._translations.get("tr", {}))
        entry = lang_translations.get(rule_code)

        if not entry:
            return {"title": rule_code, "description": rule_code}

        if isinstance(entry, dict):
            title_tpl = entry.get("title", rule_code)
            desc_tpl = entry.get("description", "")
            return {
                "title": self._safe_format(title_tpl, params),
                "description": self._safe_format(desc_tpl, params),
            }

        # Eski düz metin (string) formatı için geriye dönük uyumluluk
        formatted = self._safe_format(str(entry), params)
        return {"title": rule_code, "description": formatted}


i18n = I18nManager()


def render_rule_message(
    rule_code: str, params: Dict[str, Any], lang: str = "tr"
) -> Dict[str, str]:
    return i18n.render_rule_message(rule_code, params, lang)
