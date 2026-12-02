
import os
import re
import logging
import hmac
import requests

from flask import Flask, request, jsonify
from google import genai

# =========================
# НАСТРОЙКИ
# =========================

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite"
)
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

telegram_url = (
    f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
)

# =========================
# КЛАСС СТАРТАПА
# =========================

class StartupPitch:

    def __init__(self, author, idea, score, verdict, comment):
        self.author = author
        self.idea = idea
        self.score = score
        self.verdict = verdict
        self.comment = comment

    def format_card(self):
        return (
            f"🦈 СТАРТАП-ПИТЧ ОТ: {self.author}\n\n"
            f"💡 Идея: {self.idea}\n\n"
            f"📊 Оценка инвестора: {self.score}/100\n"
            f"⚖️ Вердикт: {self.verdict}\n\n"
            f"📝 Разбор от инвестора:\n{self.comment}"
        )


# =========================
# АРХИВ СТАРТАПОВ
# =========================

class StartupArchive:

    def __init__(self):
        self.pitches = {}

    def add_pitch(self, chat_id, pitch):
        self.pitches.setdefault(chat_id, []).append(pitch)

    def clear(self, chat_id):
        self.pitches[chat_id] = []

    def get_top(self, limit=5):
        if len(self.pitches) == 0:
            return []
        sorted_list = bubble_sort_pitches(self.pitches)
            
        return sorted_list[:limit]


    def format_leaderboard(self, chat_id):
        top_list = self.get_top(chat_id)

        if not top_list:
            return (
                "Пока нет ни одного стартапа!\n"
                "Напиши свою первую идею."
            )

        lines = ["🏆 ТОП СТАРТАПОВ:\n"]

        for place, pitch in enumerate(top_list, 1):
            lines.append(
                f"{place}. {pitch.author}\n"
                f"Оценка: {pitch.score}/100\n"
                f"Вердикт: {pitch.verdict}\n"
                f"Разбор: {pitch.comment}\n"
            )

        return "\n".join(lines)
    
    def format_stats(self):
        total = len(self.pitches)
        if total == 0:
            return "Пока нет данных для статистики. Пришли первую идею стартапа!"
        score_sum = 0
        best_pitch = self.pitches[0]
        worst_pitch = self.pitches[0]
        invest_count = 0

        for pitch in self.pitches:
            score_sum += pitch.score
            
            if pitch.score > best_pitch.score:
                best_pitch = pitch
            
            if pitch.score < worst_pitch.score:
                worst_pitch = pitch

            if "Инвестирую" in pitch.verdict:
                invest_count += 1
        
        avg_score       = round((score_sum / total), 1)
        invest_percents = round((invest_count / total) * 100)

        return (
            f"Статистика группы:\n\n",
            f"Всего идей:{total}\n",
            f"Получили Инвестирую!:{invest_count}({invest_percents}%)\n",
            f"Лидер:{best_pitch.author} - {best_pitch.score}/100\n",
            f"Самая рискованная:{worst_pitch.author} - {worst_pitch.score}/100"
        )

    def format_user_pitches(self, author_name):
        my_list = []

        for pitch in self.pitches:
            if pitch.author == author_name:
                my_list.append(pitch)

        if len(my_list) == 0:
            return f"У тебя пока нет оцененных идей, {author_name}. Отправь первый стартап!"

        sorted_my = bubble_sort_pitches(my_list)
        best_score = sorted_my[0].score
        
        lines = [
            f"Мои стартапы: ({author_name})",
            f"Всего идей: (len{sorted_my}): Личный рекорд: {best_score}/100\n"
        ]
        num = 1
        for pitch in sorted_my:
            lines.append(f"{num} - {pitch.score}/100 ({pitch.verdict}) - {pitch.idea}")
            num+=1    
        return "\n".join(lines)

archive = StartupArchive()


# =========================
# GEMINI AI
# =========================

def ask_gemini(idea_text):

    if not GEMINI_API_KEY:
        return (
            0,
            "Ошибка настройки",
            "Не задан GEMINI_API_KEY в Vercel."
        )

    try:
        client = genai.Client(
            api_key=GEMINI_API_KEY
        )

        prompt = f"""
Ты — харизматичный венчурный инвестор из Астаны
в стиле Shark Tank.

Студент предлагает тебе идею стартапа.
Оцени её с лёгким юмором, но конструктивно.

Ответь строго в формате:

SCORE: число от 1 до 100
VERDICT: Инвестирую! или Подумаю или Мимо
COMMENT: 2-3 коротких предложения. Укажи сильную сторону,
главный риск и конкретный совет по улучшению.

Идея стартапа:
{idea_text}
"""

        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        raw_text = (response.text or "").strip()

        if not raw_text:
            raise ValueError("Gemini вернул пустой ответ")

        score_match = re.search(
            r"SCORE:\s*(\d+)",
            raw_text,
            re.IGNORECASE
        )

        verdict_match = re.search(
            r"VERDICT:\s*(.*)",
            raw_text,
            re.IGNORECASE
        )

        comment_match = re.search(
            r"COMMENT:\s*([\s\S]*)",
            raw_text,
            re.IGNORECASE
        )

        score = 50

        if score_match:
            score = int(score_match.group(1))

        score = max(1, min(100, score))

        verdict = "Подумаю"

        if verdict_match:
            verdict = verdict_match.group(1).strip()

        comment = raw_text

        if comment_match:
            comment = comment_match.group(1).strip()

        return score, verdict, comment

    except Exception:
        logger.exception("Ошибка Gemini")

        return (
            0,
            "Ошибка ИИ",
            "Не удалось получить ответ от Gemini. "
            "Попробуй отправить идею ещё раз."
        )


# =========================
# ОТПРАВКА СООБЩЕНИЙ
# =========================

def send_telegram_message(chat_id, message):

    if not TELEGRAM_TOKEN:
        logger.error("Не задан TELEGRAM_TOKEN")
        return False

    url = f"{telegram_url}/sendMessage"

    payload = {
        "chat_id": chat_id,
        "text": str(message)
    }

    try:
        response = requests.post(
            url,
            json=payload,
            timeout=15
        )

        result = response.json()

        if not result.get("ok"):
            logger.error(
                "Telegram API error: %s",
                result
            )
            return False

        return True

    except Exception:
        logger.exception("Ошибка отправки Telegram")
        return False
    
def bubble_sort_pitches(items):
    sorted_list = items.copy()
    n = len(sorted_list)
    for i in range(n):
        swapped  = False
        for j in range(0, n - i - 1):
            if sorted_list[j].score < sorted_list[j+1].score:
                temp = sorted_list[j]
                sorted_list[j] = sorted_list[j + 1]
                sorted_list[j + 1 ] = temp
                swapped = True
        if not swapped:
            break
    return sorted_list

# =========================
# ГЛАВНАЯ СТРАНИЦА
# =========================

@app.route("/", methods=["GET"])
def home():

    return jsonify({
        "status": "online",
        "bot": "Startup Shark Bot",
        "webhook": "/webhook"
    }), 200


# =========================
# TELEGRAM WEBHOOK
# =========================

@app.route("/webhook", methods=["POST"])
def webhook():

    if not TELEGRAM_TOKEN:
        return "Telegram token is missing", 500

    # Проверяем секрет Webhook
    if WEBHOOK_SECRET:
        received_secret = request.headers.get(
            "X-Telegram-Bot-Api-Secret-Token",
            ""
        )

        if not hmac.compare_digest(
            received_secret,
            WEBHOOK_SECRET
        ):
            return "Forbidden", 403

    data = request.get_json(silent=True)

    if not data:
        return "OK", 200

    message = data.get("message")

    if not message:
        return "OK", 200

    chat = message.get("chat", {})
    chat_id = chat.get("id")

    if not chat_id:
        return "OK", 200

    user = message.get("from", {})
    user_name = user.get("first_name", "Стартапер")

    text = message.get("text", "").strip()

    if not text:
        send_telegram_message(
            chat_id,
            "Пришли текстовую идею стартапа!"
        )
        return "OK", 200

    # /start
    if text == "/start" or text.startswith("/start@"):

        welcome = (
            f"Привет, {user_name}! 🦈\n\n"
            "Я Startup Shark Bot — ИИ-инвестор.\n\n"
            "Отправь мне идею своего стартапа, "
            "и я оценю её от 1 до 100!\n\n"
            "📌 Команды:\n"
            "/top — рейтинг стартапов\n"
            "/clear — очистить рейтинг\n"
            "/help — помощь"
        )

        send_telegram_message(chat_id, welcome)

    # /help
    elif text == "/help" or text.startswith("/help@"):

        help_text = (
            "🦈 КАК ПОЛЬЗОВАТЬСЯ БОТОМ:\n\n"
            "1. Отправь идею своего стартапа.\n"
            "2. Дождись оценки от ИИ-инвестора.\n"
            "3. Получи вердикт и рекомендации.\n"
            "4. Используй /top для просмотра рейтинга.\n\n"
            "Команды:\n"
            "/start — запуск\n"
            "/top — рейтинг\n"
            "/clear — очистка рейтинга\n"
            "/help — помощь"
        )

        send_telegram_message(chat_id, help_text)

    # /top
    elif text == "/top" or text.startswith("/top@"):

        board = archive.format_leaderboard(chat_id)

        send_telegram_message(chat_id, board)

    # /clear
    elif text == "/clear" or text.startswith("/clear@"):

        archive.clear(chat_id)

        send_telegram_message(
            chat_id,
            "🧹 Рейтинг очищен! Можно начинать новый раунд."
        )

    # ОЦЕНКА ИДЕИ
    else:

        send_telegram_message(
            chat_id,
            "🦈 Инвестор изучает твою идею..."
        )

        score, verdict, comment = ask_gemini(text)

        new_pitch = StartupPitch(
            user_name,
            text,
            score,
            verdict,
            comment
        )

        archive.add_pitch(chat_id, new_pitch)

        send_telegram_message(
            chat_id,
            new_pitch.format_card()
        )

    return "OK", 200


# =========================
# ЛОКАЛЬНЫЙ ЗАПУСК
# =========================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
