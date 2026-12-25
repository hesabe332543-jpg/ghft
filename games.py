# -*- coding: utf-8 -*-
"""Five self-contained mini-games and reusable game logic."""

import random
from keyboards import (
    ADVENTURE_MENU, MAIN_MENU, QUIZ_MENU, RPS_MENU, SIMPLE_MENU, XO_MENU,
)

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
