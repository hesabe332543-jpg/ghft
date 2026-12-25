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
