# -*- coding: utf-8 -*-
"""Atomic JSON storage for player profiles and game progress."""

import json
import os


DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bynux_game_data.json")


def load_data(path=DATA_FILE):
    if not os.path.exists(path):
        return {"players": {}, "owner_id": None}

    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError("ملف البيانات ليس كائناً صالحاً.")
        data.setdefault("players", {})
        data.setdefault("owner_id", None)
        return data
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("تحذير: تعذر قراءة ملف البيانات:", exc)
        return {"players": {}, "owner_id": None}


def save_data(data, path=DATA_FILE):
    temp_path = path + ".tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
        return True
    except OSError as exc:
        print("خطأ حفظ البيانات:", exc)
        try:
            if os.path.exists(temp_path):
                os.remove(temp_path)
        except OSError:
            pass
        return False


def get_player(data, user):
    players = data.setdefault("players", {})
    user_id = str(user.get("id", "unknown"))
    player = players.get(user_id)

    if not isinstance(player, dict):
        player = {
            "name": user.get("first_name", "لاعب"),
            "coins": 0,
            "xp": 0,
            "wins": 0,
            "games": 0,
            "daily_date": "",
            "game": None,
        }
        players[user_id] = player

    defaults = {
        "name": user.get("first_name", "لاعب"),
        "coins": 0,
        "xp": 0,
        "wins": 0,
        "games": 0,
        "daily_date": "",
        "game": None,
    }
    for key, value in defaults.items():
        player.setdefault(key, value)

    player["name"] = user.get("first_name", player["name"])
    return user_id, player
