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
