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
