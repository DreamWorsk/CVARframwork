"""RU/EN dictionaries and live language switch in the Qt editor."""

from __future__ import annotations

import unittest

from framework.i18n import language, language_keys_match, set_language, t


class DictionaryTests(unittest.TestCase):
    def test_ru_and_en_have_the_same_keys(self) -> None:
        self.assertTrue(language_keys_match())
        self.assertTrue(t("nav.home"))
        self.assertTrue(t("settings.title"))


class EditorLanguageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_language_switch_retranslates_editor(self) -> None:
        from editor.theme import apply_theme
        from editor.main_window import MainWindow

        previous = language()
        apply_theme(self.app)
        window = MainWindow()
        try:
            set_language("ru", persist=False)
            window.retranslate_ui()
            self.assertEqual(window._nav_buttons["home"].text(), "Главная")
            self.assertEqual(window._nav_buttons["scene"].text(), "Редактор сцены")
            self.assertTrue(window._nav_buttons["settings"].isEnabled())
            self.assertEqual(window.play_button.text(), "Просмотр")
            window.apply_language("en")
            self.assertEqual(language(), "en")
            self.assertEqual(window._nav_buttons["home"].text(), "Home")
            self.assertEqual(window._nav_buttons["logic"].text(), "Interaction Logic")
            self.assertEqual(window.game_page.title_label.text(), "Game Systems")
            window.apply_language("ru")
            self.assertEqual(window.scene_page.hierarchy_title.text(), "Иерархия")
            self.assertEqual(window.logic_page.rules_title.text(), "Логика взаимодействий")
        finally:
            window.close()
            set_language(previous, persist=True)


if __name__ == "__main__":
    unittest.main()
