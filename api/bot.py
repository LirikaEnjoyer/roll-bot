import json
import os
import random
import urllib.request
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler

TOKEN = os.environ.get("BOT_TOKEN", "")
SECRET = os.environ.get("WEBHOOK_SECRET", "")



# Особые ответы для /howgay: ник (маленькими буквами, без @) -> процент
HOWGAY_FIXED = {
    
}

HELP = (
    "Использование:\n"
    "/roll — число от 1 до 100\n"
    "/roll 50 — число от 1 до 50\n"
    "/roll 10 20 — число от 10 до 20\n"
    "/roll пицца суши роллы — случайное слово из списка\n"
    "/roll идти в кино, сидеть дома — варианты через запятую\n"
    "/howgay — случайный процент\n"
    "/d20 — бросок двадцатигранного кубика\n"

)


def send_message(chat_id, text):
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    data = json.dumps({"chat_id": chat_id, "text": text}).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    urllib.request.urlopen(req, timeout=8)


def is_int(s):
    try:
        int(s)
        return True
    except ValueError:
        return False


def send_photo(chat_id, photo_url, caption):
    url = f"https://api.telegram.org/bot{TOKEN}/sendPhoto"
    data = json.dumps(
        {"chat_id": chat_id, "photo": photo_url, "caption": caption}
    ).encode()
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    urllib.request.urlopen(req, timeout=8)


def photo_reply(text, user_id):
    """Команды, которые отвечают картинкой. Возвращает (путь_к_картинке, подпись) или None."""
    parts = text.split()
    if not parts:
        return None
    command = parts[0].split("@")[0].lower()

    if command == "/d20":
        n = random.randint(1, 20)
        return f"d20/{n}.png", f"🎲 d20: {n}"

   


def build_reply(text, username=None):
    parts = text.split(maxsplit=1)
    if not parts:
        return None
    command = parts[0].split("@")[0].lower()
    if command == "/howgay":
        if (username or "").lower() in HOWGAY_FIXED:
            percent = HOWGAY_FIXED[(username or "").lower()]
        else:
            percent = random.randint(0, 100)
        return f"🏳️‍🌈 you’re {percent}% gay"
    if command != "/roll":
        return None

    rest = parts[1].strip() if len(parts) > 1 else ""
    args = rest.split()

    # Режим чисел: пусто, одно или два целых числа без запятых
    if "," not in rest and len(args) <= 2 and all(is_int(a) for a in args):
        if len(args) == 0:
            low, high = 1, 100
        elif len(args) == 1:
            low, high = 1, int(args[0])
        else:
            low, high = int(args[0]), int(args[1])
        if low > high:
            low, high = high, low
        return f"🎲 {random.randint(low, high)} (от {low} до {high})"

    # Режим слов: через запятую или через пробел
    if "," in rest:
        options = [o.strip() for o in rest.split(",") if o.strip()]
    else:
        options = args

    if len(options) < 2:
        return HELP
    return f"🎯 {random.choice(options)}"


class handler(BaseHTTPRequestHandler):
    def _ok(self, body=b"ok"):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._ok(b"bot is alive")

    def do_POST(self):
        # Проверка секрета, чтобы никто посторонний не дёргал функцию
        if SECRET and self.headers.get("X-Telegram-Bot-Api-Secret-Token") != SECRET:
            self.send_response(403)
            self.end_headers()
            return

        try:
            length = int(self.headers.get("Content-Length", 0))
            update = json.loads(self.rfile.read(length) or b"{}")
            message = update.get("message") or {}
            text = message.get("text", "")
            chat_id = (message.get("chat") or {}).get("id")

            username = (message.get("from") or {}).get("username")
            user_id = (message.get("from") or {}).get("id")
            photo = photo_reply(text, user_id) if chat_id else None
            if photo:
                path, caption = photo
                host = self.headers.get("x-forwarded-host") or self.headers.get("Host")
                try:
                    send_photo(chat_id, f"https://{host}/{path}", caption)
                except Exception as e:
                    print("photo error:", e)
                    send_message(chat_id, caption)
            else:
                reply = build_reply(text, username) if chat_id else None
                if reply:
                    send_message(chat_id, reply)
        except Exception as e:
            print("error:", e)

        # Всегда отвечаем 200, иначе Telegram будет слать сообщение повторно
        self._ok()
