# -*- coding: utf-8 -*-
"""Bynux Arabic Game Bot - main entry point."""

import json
import time
from datetime import date

from config import load_game_url, load_token
from games import GameCenter
from keyboards import GAMES_MENU, MAIN_MENU
from storage import get_player, load_data, save_data
from telegram_api import TelegramAPI, TelegramAPIError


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
