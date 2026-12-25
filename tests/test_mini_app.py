import pathlib
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]


class MiniAppTests(unittest.TestCase):
    def test_game_page_has_single_canvas_and_touch_controls(self):
        page = (ROOT / "game" / "index.html").read_text(encoding="utf-8")
        self.assertEqual(page.count('<canvas id="stage">'), 1)
        self.assertIn('id="pad"', page)
        self.assertIn('pointerdown', page)
        self.assertIn('id="attack"', page)
        self.assertIn('id="skill"', page)

    def test_game_has_computer_controlled_enemies(self):
        page = (ROOT / "game" / "index.html").read_text(encoding="utf-8")
        self.assertIn("spawnEnemy", page)
        self.assertIn("e.x+=dx/d*e.speed*dt", page)
        self.assertIn("function attack()", page)

    def test_bot_has_web_app_launch_button(self):
        bot = (ROOT / "bot.py").read_text(encoding="utf-8")
        self.assertIn('"web_app": {"url": game_url}', bot)
        self.assertIn("send_game_launch(api, chat_id, game_url)", bot)
        self.assertIn('{"command": "game"', bot)

    def test_game_url_requires_https(self):
        config = (ROOT / "config.py").read_text(encoding="utf-8")
        self.assertIn("def load_game_url()", config)
        self.assertIn('startswith("https://")', config)


if __name__ == "__main__":
    unittest.main()
