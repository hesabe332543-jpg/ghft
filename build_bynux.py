# -*- coding: utf-8 -*-
"""Build the single-file version used by Bynux from the modular source files."""

from pathlib import Path


ROOT = Path(__file__).resolve().parent

MODULES = [
    "config.py",
    "telegram_api.py",
    "storage.py",
    "keyboards.py",
    "games.py",
    "bot.py",
]


def read_source(name):
    return (ROOT / name).read_text(encoding="utf-8").rstrip()


def build():
    parts = {name: read_source(name) for name in MODULES}

    game_import = (
        "from keyboards import (\n"
        "    ADVENTURE_MENU, MAIN_MENU, QUIZ_MENU, RPS_MENU, SIMPLE_MENU, XO_MENU,\n"
        ")\n"
    )
    parts["games.py"] = parts["games.py"].replace(game_import, "")

    bot_imports = (
        "from config import load_game_url, load_token\n"
        "from games import GameCenter\n"
        "from keyboards import GAMES_MENU, MAIN_MENU\n"
        "from storage import get_player, load_data, save_data\n"
        "from telegram_api import TelegramAPI, TelegramAPIError\n\n"
    )
    parts["bot.py"] = parts["bot.py"].replace(bot_imports, "")

    chunks = [
        "# -*- coding: utf-8 -*-",
        '"""Generated single-file build for Bynux. Edit source modules, not this file."""',
        "",
    ]

    for name in MODULES:
        chunks.extend([
            "# ===== " + name + " =====",
            parts[name],
            "",
        ])

    output = ROOT / "bynux_bot.py"
    output.write_text("\n".join(chunks).rstrip() + "\n", encoding="utf-8")
    print("Created:", output.name)


if __name__ == "__main__":
    build()
