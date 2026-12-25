# -*- coding: utf-8 -*-
"""Generated single-file build for Bynux. Edit source modules, not this file."""

# ===== config.py =====
# -*- coding: utf-8 -*-
"""Configuration helpers for Bynux Arabic Game Bot."""

import os


def load_token():
    """Read token from environment, ignored local config, or Bynux input."""
    token = os.environ.get("BOT_TOKEN", "").strip()

    if not token:
        try:
            from config_local import BOT_TOKEN as local_token
            token = str(local_token).strip()
        except (ImportError, AttributeError):
            token = ""

    if token:
        return token

    print()
    print("إعداد اتصال Telegram")
    print("ألصق رمز BotFather في خانة الكتابة في Bynux ثم اضغط إرسال.")
    while True:
        try:
            token = input("BOT TOKEN > ").strip()
        except (EOFError, OSError) as exc:
            raise RuntimeError(
                "لم يستقبل Python الرمز من خانة Bynux. "
                "استخدم متغير البيئة BOT_TOKEN، أو أنشئ config_local.py "
                "محلياً مع BOT_TOKEN، أو فعّل إدخال Bynux."
            ) from exc
        if token:
            return token
        print("الرمز فارغ. حاول مرة أخرى.")


def load_game_url():
    """Read the public HTTPS URL of the Telegram Mini App."""
    url = os.environ.get("GAME_WEBAPP_URL", "").strip()
    if not url:
        try:
            from config_local import GAME_WEBAPP_URL as local_url
            url = str(local_url).strip()
        except (ImportError, AttributeError):
            url = ""
    if not url:
        url = "https://ghft-beta.vercel.app/"
    if url and not url.startswith("https://"):
        raise ValueError("رابط اللعبة يجب أن يبدأ بـ https://")
    return url

# ===== telegram_api.py =====
# -*- coding: utf-8 -*-
"""Small Telegram Bot API client using only Python's standard library."""

import json
import urllib.error
import urllib.parse
import urllib.request


class TelegramAPIError(Exception):
    def __init__(self, code, description):
        self.code = code
        self.description = description
        super().__init__(description)


class TelegramAPI:
    def __init__(self, token):
        if not token or ":" not in token:
            raise ValueError("رمز Telegram غير مكتمل.")
        self.base_url = "https://api.telegram.org/bot" + token + "/"

    def call(self, method, data=None, timeout=30):
        encoded = None
        if data is not None:
            encoded = urllib.parse.urlencode(data).encode("utf-8")

        request = urllib.request.Request(
            self.base_url + method,
            data=encoded,
            headers={"User-Agent": "Bynux-Arabic-Game-Bot/1.0"},
        )

        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            try:
                payload = json.loads(exc.read().decode("utf-8"))
                description = payload.get("description", str(exc))
            except Exception:
                description = str(exc)
            raise TelegramAPIError(exc.code, description) from exc
        except urllib.error.URLError as exc:
            raise ConnectionError(str(exc.reason)) from exc
        except TimeoutError as exc:
            raise ConnectionError("انتهت مهلة الاتصال.") from exc

        if not result.get("ok"):
            raise TelegramAPIError(
                result.get("error_code", 0),
                result.get("description", "Telegram API error"),
            )
        return result.get("result")

    def get_me(self):
        return self.call("getMe", timeout=20)

    def send_message(self, chat_id, text, reply_markup=None):
        data = {"chat_id": chat_id, "text": str(text)[:4000]}
        if reply_markup is not None:
            data["reply_markup"] = json.dumps(reply_markup, ensure_ascii=False)
        return self.call("sendMessage", data)

    def get_updates(self, offset=None, timeout=25):
        data = {
            "timeout": timeout,
            "allowed_updates": json.dumps(["message"]),
        }
        if offset is not None:
            data["offset"] = offset
        return self.call("getUpdates", data, timeout=timeout + 10)

# ===== storage.py =====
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

# ===== keyboards.py =====
# -*- coding: utf-8 -*-
"""Arabic Telegram reply keyboards."""


def make_keyboard(rows, resize=True):
    return {
        "keyboard": [[{"text": text} for text in row] for row in rows],
        "resize_keyboard": resize,
        "is_persistent": True,
    }


MAIN_MENU = make_keyboard([
    ["🎮 الألعاب", "👤 حسابي"],
    ["🏆 المتصدرون", "🎁 المكافأة اليومية"],
    ["📖 التعليمات", "ℹ️ عن البوت"],
])

GAMES_MENU = make_keyboard([
    ["🎯 تخمين الرقم", "✊ حجر ورقة مقص"],
    ["⭕ XO ضد البوت", "🧠 تحدي الأسئلة"],
    ["⚔️ مغامرة الوحش"],
    ["⬅️ القائمة الرئيسية"],
])

SIMPLE_MENU = make_keyboard([
    ["⬅️ القائمة الرئيسية"],
    ["❌ إلغاء اللعبة"],
])

RPS_MENU = make_keyboard([
    ["✊ حجر", "✋ ورقة", "✌️ مقص"],
    ["❌ إلغاء اللعبة"],
])

XO_MENU = make_keyboard([
    ["1", "2", "3"],
    ["4", "5", "6"],
    ["7", "8", "9"],
    ["❌ إلغاء اللعبة"],
])

QUIZ_MENU = make_keyboard([
    ["أ", "ب", "ج"],
    ["❌ إلغاء اللعبة"],
])

ADVENTURE_MENU = make_keyboard([
    ["⚔️ هجوم", "🛡️ دفاع"],
    ["🧪 علاج", "🏃 هروب"],
    ["❌ إلغاء اللعبة"],
])

# ===== games.py =====
# -*- coding: utf-8 -*-
"""Five self-contained mini-games and reusable game logic."""

import random

WIN_LINES = (
    (0, 1, 2), (3, 4, 5), (6, 7, 8),
    (0, 3, 6), (1, 4, 7), (2, 5, 8),
    (0, 4, 8), (2, 4, 6),
)

QUESTIONS = [
    ("ما عاصمة اليمن؟", ["صنعاء", "عدن", "تعز"], 0),
    ("كم عدد أيام الأسبوع؟", ["خمسة", "سبعة", "عشرة"], 1),
    ("ما الكوكب الأحمر؟", ["الزهرة", "المريخ", "زحل"], 1),
    ("كم يساوي 7 × 8؟", ["54", "56", "64"], 1),
    ("ما أكبر محيط؟", ["الأطلسي", "الهندي", "الهادئ"], 2),
    ("ما سفينة الصحراء؟", ["الحصان", "الجمل", "الفيل"], 1),
    ("كم ضلعاً للمثلث؟", ["ثلاثة", "أربعة", "خمسة"], 0),
    ("ما ناتج 100 ÷ 4؟", ["20", "25", "40"], 1),
    ("أي عضو يضخ الدم؟", ["الرئة", "القلب", "المعدة"], 1),
    ("كم عدد حروف العربية؟", ["28", "22", "30"], 0),
]


def normalize_digits(text):
    return str(text).translate(str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789"))


def xo_winner(board):
    """Return 1 for player, 2 for bot, 0 for draw, None if unfinished."""
    for a, b, c in WIN_LINES:
        if board[a] and board[a] == board[b] == board[c]:
            return board[a]
    return 0 if all(board) else None


def minimax(board, bot_turn, depth=0):
    result = xo_winner(board)
    if result == 2:
        return 10 - depth
    if result == 1:
        return depth - 10
    if result == 0:
        return 0

    if bot_turn:
        best = -100
        for index in range(9):
            if board[index] == 0:
                board[index] = 2
                best = max(best, minimax(board, False, depth + 1))
                board[index] = 0
        return best

    best = 100
    for index in range(9):
        if board[index] == 0:
            board[index] = 1
            best = min(best, minimax(board, True, depth + 1))
            board[index] = 0
    return best


def best_xo_move(board):
    best_score = -100
    best_move = None
    for index in range(9):
        if board[index] == 0:
            board[index] = 2
            score = minimax(board, False, 1)
            board[index] = 0
            if score > best_score:
                best_score, best_move = score, index
    return best_move


def format_xo(board):
    cells = []
    for index, value in enumerate(board):
        cells.append("❌" if value == 1 else "⭕" if value == 2 else str(index + 1))
    return (
        " | ".join(cells[:3]) + "\n---------\n"
        + " | ".join(cells[3:6]) + "\n---------\n"
        + " | ".join(cells[6:])
    )


def rps_result(player, opponent):
    if player == opponent:
        return "draw"
    wins = {
        ("rock", "scissors"),
        ("paper", "rock"),
        ("scissors", "paper"),
    }
    return "win" if (player, opponent) in wins else "loss"


class GameCenter:
    """Owns per-player game state. The caller supplies send() and save()."""

    def __init__(self, save_callback):
        self.save = save_callback

    def finish(self, player, won=False, coins=0, xp=5):
        player["games"] = int(player.get("games", 0)) + 1
        player["wins"] = int(player.get("wins", 0)) + int(bool(won))
        player["coins"] = int(player.get("coins", 0)) + coins
        player["xp"] = int(player.get("xp", 0)) + xp
        player["game"] = None
        self.save()

    def start(self, chat_id, player, title, send):
        starts = {
            "🎯 تخمين الرقم": self.start_guess,
            "✊ حجر ورقة مقص": self.start_rps,
            "⭕ XO ضد البوت": self.start_xo,
            "🧠 تحدي الأسئلة": self.start_quiz,
            "⚔️ مغامرة الوحش": self.start_adventure,
        }
        action = starts.get(title)
        if action:
            action(chat_id, player, send)

    def start_guess(self, chat_id, player, send):
        player["game"] = {
            "type": "guess",
            "secret": random.randint(1, 50),
            "tries": 7,
        }
        self.save()
        send(chat_id, "🎯 اخترت رقماً من 1 إلى 50. لديك 7 محاولات. اكتب تخمينك.", SIMPLE_MENU)

    def start_rps(self, chat_id, player, send):
        player["game"] = {"type": "rps", "you": 0, "bot": 0}
        self.save()
        send(chat_id, "✊ حجر ورقة مقص! أول من يفوز بجولتين يكسب. اختر حركتك:", RPS_MENU)

    def start_xo(self, chat_id, player, send):
        player["game"] = {"type": "xo", "board": [0] * 9}
        self.save()
        send(chat_id, "⭕ أنت ❌ وأنا ⭕. اختر رقماً من 1 إلى 9:\n\n" + format_xo([0] * 9), XO_MENU)

    def start_quiz(self, chat_id, player, send):
        player["game"] = {
            "type": "quiz",
            "order": random.sample(range(len(QUESTIONS)), 5),
            "pos": 0,
            "score": 0,
        }
        self.ask_quiz(chat_id, player, send)

    def ask_quiz(self, chat_id, player, send):
        game = player["game"]
        if game["pos"] >= 5:
            score = game["score"]
            self.finish(player, score >= 3, score * 3, score * 5)
            send(chat_id, "🏁 انتهى التحدي!\nالإجابات الصحيحة: "
                 + str(score) + " من 5\n🪙 العملات: " + str(score * 3)
                 + "\n⭐ الخبرة: " + str(score * 5), MAIN_MENU)
            return
        question, options, correct = QUESTIONS[game["order"][game["pos"]]]
        game["correct"] = correct
        self.save()
        send(
            chat_id,
            "🧠 السؤال " + str(game["pos"] + 1) + "/5\n\n" + question
            + "\n\nأ) " + options[0] + "\nب) " + options[1]
            + "\nج) " + options[2] + "\n\nاختر أ أو ب أو ج.",
            QUIZ_MENU,
        )

    def start_adventure(self, chat_id, player, send):
        player["game"] = {
            "type": "adventure",
            "hp": 100,
            "monster": random.randint(55, 75),
            "potions": 2,
            "defend": False,
        }
        self.save()
        send(chat_id, "🗺️ ظهر وحش أمامك! اهزمه لتحصل على 25 عملة.\n\n"
             + self.adventure_status(player["game"]), ADVENTURE_MENU)

    def adventure_status(self, game):
        return (
            "❤️ صحتك: " + str(game["hp"]) + "/100\n"
            "👹 صحة الوحش: " + str(game["monster"]) + "\n"
            "🧪 جرعات العلاج: " + str(game["potions"])
        )

    def handle(self, chat_id, player, text, send):
        game = player.get("game")
        if not isinstance(game, dict):
            return False

        kind = game.get("type")
        if kind == "guess":
            self.handle_guess(chat_id, player, text, send)
        elif kind == "rps":
            self.handle_rps(chat_id, player, text, send)
        elif kind == "xo":
            self.handle_xo(chat_id, player, text, send)
        elif kind == "quiz":
            self.handle_quiz(chat_id, player, text, send)
        elif kind == "adventure":
            self.handle_adventure(chat_id, player, text, send)
        else:
            player["game"] = None
            self.save()
            send(chat_id, "تمت إعادة ضبط اللعبة.")
        return True

    def handle_guess(self, chat_id, player, text, send):
        try:
            number = int(normalize_digits(text))
        except ValueError:
            send(chat_id, "اكتب رقماً صحيحاً بين 1 و50.", SIMPLE_MENU)
            return
        game = player["game"]
        if not 1 <= number <= 50:
            send(chat_id, "اختر رقماً بين 1 و50.", SIMPLE_MENU)
            return
        game["tries"] -= 1
        if number == game["secret"]:
            reward = 12 + game["tries"] * 2
            self.finish(player, True, reward, 15)
            send(chat_id, "🎉 صحيح! ربحت " + str(reward) + " عملة و15 XP.", MAIN_MENU)
        elif game["tries"] <= 0:
            secret = game["secret"]
            self.finish(player, False, 0, 2)
            send(chat_id, "انتهت المحاولات. الرقم الصحيح كان " + str(secret) + ".", MAIN_MENU)
        else:
            clue = "⬆️ الرقم أكبر." if number < game["secret"] else "⬇️ الرقم أصغر."
            self.save()
            send(chat_id, clue + "\nالمحاولات المتبقية: " + str(game["tries"]), SIMPLE_MENU)

    def handle_rps(self, chat_id, player, text, send):
        choices = {
            "✊ حجر": "rock", "حجر": "rock",
            "✋ ورقة": "paper", "ورقة": "paper",
            "✌️ مقص": "scissors", "مقص": "scissors",
        }
        yours = choices.get(text)
        if not yours:
            send(chat_id, "اختر حجر أو ورقة أو مقص من الأزرار.", RPS_MENU)
            return
        bot = random.choice(("rock", "paper", "scissors"))
        names = {"rock": "حجر ✊", "paper": "ورقة ✋", "scissors": "مقص ✌️"}
        result = rps_result(yours, bot)
        game = player["game"]
        if result == "win":
            game["you"] += 1
            outcome = "فزت بهذه الجولة! 🎉"
        elif result == "loss":
            game["bot"] += 1
            outcome = "فزت أنا بهذه الجولة!"
        else:
            outcome = "تعادلنا."
        message = ("أنت: " + names[yours] + "\nأنا: " + names[bot]
                   + "\n" + outcome + "\nالنتيجة: "
                   + str(game["you"]) + " - " + str(game["bot"]))
        if game["you"] >= 2:
            self.finish(player, True, 10, 12)
            send(chat_id, message + "\n🏆 فزت بالمباراة! +10 عملات.", MAIN_MENU)
        elif game["bot"] >= 2:
            self.finish(player, False, 0, 4)
            send(chat_id, message + "\n😄 فزت أنا! حاول مجدداً.", MAIN_MENU)
        else:
            self.save()
            send(chat_id, message + "\nالجولة التالية:", RPS_MENU)

    def handle_xo(self, chat_id, player, text, send):
        try:
            move = int(normalize_digits(text)) - 1
        except ValueError:
            send(chat_id, "اختر رقماً من 1 إلى 9.", XO_MENU)
            return
        if move not in range(9):
            send(chat_id, "اختر رقماً من 1 إلى 9.", XO_MENU)
            return
        board = player["game"]["board"]
        if board[move] != 0:
            send(chat_id, "هذه الخانة مشغولة.\n\n" + format_xo(board), XO_MENU)
            return
        board[move] = 1
        result = xo_winner(board)
        if result == 1:
            self.finish(player, True, 20, 20)
            send(chat_id, "🎉 فزت عليّ!\n\n" + format_xo(board) + "\n+20 عملة.", MAIN_MENU)
            return
        if result == 0:
            self.finish(player, False, 5, 10)
            send(chat_id, "🤝 تعادلنا!\n\n" + format_xo(board), MAIN_MENU)
            return
        bot_move = best_xo_move(board)
        if bot_move is not None:
            board[bot_move] = 2
        result = xo_winner(board)
        if result == 2:
            self.finish(player, False, 0, 5)
            send(chat_id, "😎 فزت عليك هذه المرة!\n\n" + format_xo(board), MAIN_MENU)
        elif result == 0:
            self.finish(player, False, 5, 10)
            send(chat_id, "🤝 تعادلنا!\n\n" + format_xo(board), MAIN_MENU)
        else:
            self.save()
            send(chat_id, "دورك الآن ❌\n\n" + format_xo(board), XO_MENU)

    def handle_quiz(self, chat_id, player, text, send):
        picks = {"أ": 0, "ب": 1, "ج": 2}
        if text not in picks:
            send(chat_id, "اختر أ أو ب أو ج.", QUIZ_MENU)
            return
        game = player["game"]
        if picks[text] == game["correct"]:
            game["score"] += 1
            send(chat_id, "✅ إجابة صحيحة!")
        else:
            send(chat_id, "❌ إجابة غير صحيحة.")
        game["pos"] += 1
        self.save()
        self.ask_quiz(chat_id, player, send)

    def handle_adventure(self, chat_id, player, text, send):
        game = player["game"]
        if text == "🏃 هروب":
            player["game"] = None
            self.save()
            send(chat_id, "انسحبت من المعركة.", MAIN_MENU)
            return
        if text == "⚔️ هجوم":
            damage = random.randint(13, 24)
            game["monster"] -= damage
            message = "⚔️ ألحقت بالوحش " + str(damage) + " ضرراً."
        elif text == "🛡️ دفاع":
            game["defend"] = True
            message = "🛡️ استعددت للدفاع."
        elif text == "🧪 علاج":
            if game["potions"] <= 0 or game["hp"] >= 100:
                send(chat_id, "لا يمكنك استخدام العلاج الآن.", ADVENTURE_MENU)
                return
            heal = min(random.randint(22, 35), 100 - game["hp"])
            game["hp"] += heal
            game["potions"] -= 1
            message = "🧪 استعدت " + str(heal) + " نقطة صحة."
        else:
            send(chat_id, "اختر أحد أزرار المعركة.", ADVENTURE_MENU)
            return

        if game["monster"] <= 0:
            self.finish(player, True, 25, 25)
            send(chat_id, message + "\n🏆 هزمت الوحش! ربحت 25 عملة.", MAIN_MENU)
            return

        damage = random.randint(9, 17)
        if game["defend"]:
            damage = max(3, damage // 2)
            game["defend"] = False
        game["hp"] -= damage
        message += "\n👹 هاجمك الوحش وألحق بك " + str(damage) + " ضرراً."
        if game["hp"] <= 0:
            self.finish(player, False, 0, 5)
            send(chat_id, message + "\n💤 خسرت المعركة.", MAIN_MENU)
        else:
            self.save()
            send(chat_id, message + "\n\n" + self.adventure_status(game), ADVENTURE_MENU)

# ===== bot.py =====
# -*- coding: utf-8 -*-
"""Bynux Arabic Game Bot - main entry point."""

import json
import time
from datetime import date


BOT_TITLE = "مركز الألعاب العربي"
PAUSED = False
DATA = load_data()


def persist():
    save_data(DATA)


def send(api, chat_id, text, markup=None):
    return api.send_message(chat_id, text, markup)


def game_launch_markup(game_url):
    if not game_url:
        return None
    return {
        "inline_keyboard": [[{
            "text": "🎮 العب الآن",
            "web_app": {"url": game_url},
        }]]
    }


def send_game_launch(api, chat_id, game_url):
    if not game_url:
        send(
            api, chat_id,
            "🎮 شاشة اللعبة جاهزة في ملفات المشروع، لكن رابط HTTPS لم يُضبط بعد. "
            "فعّل GitHub Pages ثم ضع الرابط في GAME_WEBAPP_URL داخل config_local.py.",
            MAIN_MENU,
        )
        return
    send(
        api, chat_id,
        "🏰 حارس القلعة\nاضغط الزر لفتح اللعبة الرسومية والقتال ضد وحوش الكمبيوتر.",
        game_launch_markup(game_url),
    )


def player_level(player):
    return 1 + int(player.get("xp", 0)) // 100


def show_profile(api, chat_id, player):
    text = (
        "👤 حسابك: " + player["name"] + "\n\n"
        "⭐ المستوى: " + str(player_level(player)) + "\n"
        "✨ الخبرة: " + str(player["xp"]) + " XP\n"
        "🪙 العملات: " + str(player["coins"]) + "\n"
        "🏅 الانتصارات: " + str(player["wins"]) + "\n"
        "🎮 الألعاب المكتملة: " + str(player["games"]) + "\n\n"
        "كل 100 XP ترفع مستواك."
    )
    send(api, chat_id, text, MAIN_MENU)


def show_leaderboard(api, chat_id):
    ranked = sorted(
        DATA["players"].values(),
        key=lambda p: (int(p.get("wins", 0)), int(p.get("xp", 0))),
        reverse=True,
    )[:10]
    if not ranked:
        send(api, chat_id, "لا يوجد لاعبون في الترتيب بعد.", MAIN_MENU)
        return
    lines = ["🏆 أفضل اللاعبين:"]
    for index, player in enumerate(ranked, 1):
        lines.append(
            str(index) + ". " + player.get("name", "لاعب")
            + " — " + str(player.get("wins", 0)) + " فوز"
            + "، " + str(player.get("xp", 0)) + " XP"
        )
    send(api, chat_id, "\n".join(lines), MAIN_MENU)


def daily_reward(api, chat_id, player):
    today = date.today().isoformat()
    if player.get("daily_date") == today:
        send(api, chat_id, "🎁 أخذت مكافأتك اليومية. عُد غداً!", MAIN_MENU)
        return
    player["daily_date"] = today
    player["coins"] += 15
    player["xp"] += 5
    persist()
    send(api, chat_id, "🎁 مبروك! حصلت على 15 عملة و5 نقاط خبرة.", MAIN_MENU)


def register_commands(api):
    commands = [
        {"command": "start", "description": "تشغيل البوت"},
        {"command": "games", "description": "فتح الألعاب"},
        {"command": "game", "description": "فتح اللعبة الرسومية"},
        {"command": "profile", "description": "حساب اللاعب"},
        {"command": "top", "description": "المتصدرون"},
        {"command": "daily", "description": "المكافأة اليومية"},
        {"command": "cancel", "description": "إلغاء اللعبة"},
        {"command": "help", "description": "المساعدة"},
        {"command": "status", "description": "حالة البوت"},
    ]
    api.call("setMyCommands", {
        "commands": json.dumps(commands, ensure_ascii=False)
    })


def handle_update(api, games, update, game_url=""):
    global PAUSED

    message = update.get("message")
    if not message:
        return

    chat = message.get("chat", {})
    user = message.get("from", {})
    chat_id = chat.get("id")
    text = (message.get("text") or "").strip()

    if chat_id is None or not user or not text:
        return

    user_id, player = get_player(DATA, user)
    command = text.split()[0].split("@")[0].lower() if text.startswith("/") else ""

    if command == "/start":
        if chat.get("type") == "private" and DATA.get("owner_id") is None:
            DATA["owner_id"] = int(user.get("id", 0))
        player["game"] = None
        persist()
        send(
            api, chat_id,
            "🎮 أهلاً وسهلاً يا " + player["name"] + "!\n\n"
            "مرحباً بك في " + BOT_TITLE + ".\n"
            "افتح لعبة حارس القلعة والعب مباشرة ضد وحوش الكمبيوتر، "
            "أو استخدم الألعاب النصية القديمة من القائمة. ❤️",
            MAIN_MENU,
        )
        send_game_launch(api, chat_id, game_url)
        return

    if command == "/help" or text == "📖 التعليمات":
        send(
            api, chat_id,
            "📖 التعليمات:\nاختر الألعاب ثم اختر لعبة واتبع الأزرار.\n"
            "اجمع العملات والخبرة وارفع مستواك.\n\n"
            "/start /games /profile /top /daily /cancel /status",
            MAIN_MENU,
        )
        return

    if command == "/status":
        send(api, chat_id, "✅ البوت متصل. الحالة: " + ("متوقف مؤقتاً" if PAUSED else "يعمل"), MAIN_MENU)
        return

    if command == "/game" or text == "🎮 افتح اللعبة":
        send_game_launch(api, chat_id, game_url)
        return

    if command == "/games" or text == "🎮 الألعاب":
        player["game"] = None
        persist()
        send_game_launch(api, chat_id, game_url)
        send(api, chat_id, "أو اختر إحدى الألعاب النصية:", GAMES_MENU)
        return

    if command == "/profile" or text == "👤 حسابي":
        show_profile(api, chat_id, player)
        return

    if command == "/top" or text == "🏆 المتصدرون":
        show_leaderboard(api, chat_id)
        return

    if command == "/daily" or text == "🎁 المكافأة اليومية":
        daily_reward(api, chat_id, player)
        return

    if command == "/cancel" or text == "❌ إلغاء اللعبة":
        if player.get("game"):
            player["game"] = None
            persist()
            send(api, chat_id, "تم إلغاء اللعبة.", MAIN_MENU)
        else:
            send(api, chat_id, "لا توجد لعبة نشطة.", MAIN_MENU)
        return

    if text == "⬅️ القائمة الرئيسية":
        player["game"] = None
        persist()
        send(api, chat_id, "القائمة الرئيسية:", MAIN_MENU)
        return

    if text == "ℹ️ عن البوت":
        send(api, chat_id, "🎮 " + BOT_TITLE + "\nالإصدار: 1.0\nخمس ألعاب، حسابات، خبرة، عملات وحفظ تقدم.", MAIN_MENU)
        return

    if command in ("/pause", "/resume"):
        if int(user.get("id", -1)) != DATA.get("owner_id"):
            send(api, chat_id, "هذا الأمر مخصص لمدير البوت.")
            return
        PAUSED = command == "/pause"
        send(api, chat_id, "⏸️ تم إيقاف اللعب مؤقتاً." if PAUSED else "▶️ تم استئناف اللعب.", MAIN_MENU)
        return

    if PAUSED:
        send(api, chat_id, "⏸️ اللعب متوقف مؤقتاً.")
        return

    games.start(chat_id, player, text, lambda cid, msg, kb=None: send(api, cid, msg, kb))
    if player.get("game") and text in (
        "🎯 تخمين الرقم", "✊ حجر ورقة مقص", "⭕ XO ضد البوت",
        "🧠 تحدي الأسئلة", "⚔️ مغامرة الوحش",
    ):
        return

    if player.get("game"):
        handled = games.handle(
            chat_id, player, text,
            lambda cid, msg, kb=None: send(api, cid, msg, kb),
        )
        if handled:
            return

    send(api, chat_id, "اختر «🎮 الألعاب» أو أرسل /help.", MAIN_MENU)


def main():
    print("================================")
    print("BYNUX ARABIC GAME BOT")
    print("================================")

    token = load_token()
    api = TelegramAPI(token)

    print("🔄 جارٍ اختبار الاتصال...")
    info = api.get_me()
    print("✅ تم الاتصال بنجاح!")
    print("اسم البوت:", info.get("first_name", ""))
    print("المستخدم: @" + info.get("username", ""))

    api.call("deleteWebhook", {"drop_pending_updates": "false"})
    try:
        register_commands(api)
        print("✅ تم إعداد أوامر Telegram.")
    except Exception as exc:
        print("تحذير إعداد الأوامر:", exc)

    games = GameCenter(persist)
    game_url = load_game_url()
    if game_url:
        print("🎮 رابط اللعبة:", game_url)
    else:
        print("⚠️ رابط اللعبة غير مضبوط بعد. أضف GAME_WEBAPP_URL بعد نشر GitHub Pages.")
    print("🎮 مركز الألعاب يعمل الآن. أرسل /start في Telegram.")

    offset = None
    while True:
        try:
            updates = api.get_updates(offset=offset, timeout=25)
            for update in updates:
                offset = update["update_id"] + 1
                try:
                    handle_update(api, games, update, game_url)
                except Exception as exc:
                    print("خطأ في معالجة تحديث:", exc)
        except TelegramAPIError as exc:
            if exc.code == 409:
                print("❌ توجد نسخة أخرى تستخدم getUpdates. أوقف النسخة الأخرى.")
                time.sleep(8)
            else:
                print("خطأ Telegram:", exc.description)
                time.sleep(5)
        except (ConnectionError, TimeoutError, OSError) as exc:
            print("⚠️ مشكلة اتصال:", exc)
            print("🔄 إعادة المحاولة خلال 5 ثوانٍ...")
            time.sleep(5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("تم إيقاف البوت.")
    except Exception as exc:
        print("❌ توقف التشغيل:", exc)
