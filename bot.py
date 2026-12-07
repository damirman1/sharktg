import os
import time
import requests
from flask import Flask, request
from google import genai

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

GEMINI_MODEL = "gemini-3.5-flash-lite"

app = Flask(__name__)

def log_speed(func):
    def wrapper(*args):
        start_time = time.time()
        result = func(*args)
        elapsed = round(time.time() - start_time, 2)
        print(f"[ITStep LOG] {func.__name__} отработала за {elapsed} сек.")
        return result

    return wrapper

@app.route("/", methods=["GET"])
def home():
    return "Startup Shark Bot is running!", 200


class StartupPitch:
    def __init__(self, author, idea, score, verdict, comment, mode):
        self.author = author
        self.idea = idea
        self.score = score
        self.verdict = verdict
        self.comment = comment
        self.mode = mode

    def format_card(self):
        return (
            f"СТАРТАП-ПИТЧ ОТ: {self.author}\n"
            f"Идея: {self.idea}\n\n"
            f"Оценка инвестора: {self.score}/100\n"
            f"Вердикт: {self.verdict}\n"
            f"Разбор от инвестора: {self.comment}"
        )
    


class StartupArchive:
    def __init__(self):
        self.pitches = []

    def add_pitch(self, pitch):
        self.pitches.append(pitch)

    def clear(self):
        self.pitches = []

    def get_top(self, limit=5):
        if not self.pitches:
            return []
        sorted_list = bubble_sort_pitches(self.pitches)
        return sorted_list[:limit]

    def format_leaderboard(self):
        top_list = self.get_top(5)
        if not top_list:
            return "Пока нет ни одного стартапа! Напиши свою первую идею!"
        lines = ["ТОП СТАРТАПОВ ГРУППЫ:\n"]
        for place, pitch in enumerate(top_list, start=1):
            lines.append(
                f"({place}) {pitch.author} — {pitch.score}/100 | {pitch.verdict}\n"
                f"({pitch.comment})"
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

        avg_score = round(score_sum / total, 1)
        invest_percents = round((invest_count / total) * 100)

        return "\n".join([
            "Статистика группы:\n",
            f"Всего идей: {total}",
            f"Средний балл: {avg_score}/100",
            f"Получили «Инвестирую!»: {invest_count} ({invest_percents}%)",
            f"Лидер: {best_pitch.author} — {best_pitch.score}/100",
            f"Самая рискованная: {worst_pitch.author} — {worst_pitch.score}/100",
        ])

    def format_user_pitches(self, author_name):
        my_list = [pitch for pitch in self.pitches if pitch.author == author_name]

        if not my_list:
            return f"У тебя пока нет оцененных идей, {author_name}. Отправь первый стартап!"

        sorted_my = bubble_sort_pitches(my_list)
        best_score = sorted_my[0].score

        lines = [
            f"Мои стартапы ({author_name}):",
            f"Всего идей: {len(sorted_my)} | Личный рекорд: {best_score}/100\n",
        ]
        for num, pitch in enumerate(sorted_my, start=1):
            lines.append(f"{num}. {pitch.score}/100 ({pitch.verdict}) — {pitch.idea}")
        return "\n".join(lines)

@log_speed    
def ask_gemini(idea_text):
        if not GEMINI_API_KEY:
            return 0, "Ошибка настройки", "Не задан GEMINI_API_KEY на сервере" 
        client = genai.Client(api_key=GEMINI_API_KEY)
        prompt = (
            "Ты - харизматичный венчурный инвестор из Астаны (в стиле Shark Tank)."
            "Студент предлагает тебе идею стартапа. Оцени его с легким юмором, но конструктивно. \n"
            "Ответь СТРОГО  в таком формате из трех строк.\n"
            "SCORE: <целое число от 1 до 100> \n"
            "VERDICT: <одна из фраз: Инвестирую! /Подумаю!/ Мимо!> \n"
            "COMMENT: <2-3 коротких предложения: что круто, какой главный риск и один совет\n\n"
            f"Идея стартапа: {idea_text}"
        )

        try: 
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt
            )
            raw_text = response.text or ""
        except Exception as error:
            return 0,"Ошибка ИИ", f"Не удалось связаться с Gemini{error}"
        score = 50
        verdict = "Подумаю"
        comment = raw_text.strip()

    for line in raw_text.strip().splitlines():
        clean_line = line.strip()
        if clean_line.startswith("SCORE:"):
            value = clean_line.replace("SCORE:", "", 1).strip()
            digits = "".join(ch for ch in value if ch.isdigit())
            if digits:
                score = max(1, min(100, int(digits)))
        elif clean_line.startswith("VERDICT:"):
            verdict = clean_line.replace("VERDICT:", "", 1).strip()
        elif clean_line.startswith("COMMENT:"):
            comment = clean_line.replace("COMMENT:", "", 1).strip()

    return score, verdict, comment


def send_telegram_message(chat_id, text, with_menu=True):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
    }
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
    except Exception as error:
        print(f"Ошибка отправки в Телеграм: {error}")


def bubble_sort_pitches(items):
    sorted_list = items.copy()
    n = len(sorted_list)
    for i in range(n):
        swapped = False
        for j in range(0, n - i - 1):
            if sorted_list[j].score < sorted_list[j + 1].score:
                sorted_list[j], sorted_list[j + 1] = sorted_list[j + 1], sorted_list[j]
                swapped = True
        if not swapped:
            break
    return sorted_list


archive = StartupArchive()


@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True)
    if not data or "message" not in data:
        return "ok", 200

    message = data["message"]
    chat_id = message["chat"]["id"]
    user_name = message.get("from", {}).get("first_name", "Стартапер")
    text = message.get("text", "").strip()

    if not text:
        send_telegram_message(chat_id, "Пришли текстовую идею стартапа!")
        return "ok", 200

    if text == "/start":
        welcome = (
            f"Привет, {user_name}!\n"
            "Я Startup Shark Bot — ИИ-инвестор.\n\n"
            "Напиши мне любую идею стартапа, и я оценю её от 1 до 100!\n"
            "Команды:\n"
            "/top — рейтинг лучших стартапов\n"
            "/stats — статистика группы\n"
            "/my — мои стартапы\n"
            "/shark — режим Акулы\n"
            "/mentor — режим Ментора\n"
            "/indifferent — безразличный режим\n"
            "/clear — очистить рейтинг\n"
            "/help — помощь"
        )
        send_telegram_message(chat_id, welcome)
    elif text == "/help":
        help_text = (
            "Как пользоваться ботом:\n"
            "1. Просто отправь сообщение с идеей стартапа.\n"
            "2. Получи оценку и разбор от ИИ-инвестора.\n"
            "3. Выбери стиль оценки: Акула, Ментор или Безразличный."
        )
        send_telegram_message(chat_id, "".join(help_text))
    elif text == "/top":
        board = archive.format_leaderboard()
        send_telegram_message(chat_id, board)
    elif text == "/clear":
        archive.clear() 
        send_telegram_message(chat_id, "Рейтинг старапов очищен! Можно начать новый раунд.")
    else:
        score,verdict,comment = ask_gemini(text)
        new_pitch = StartupPitch(user_name, text, score, verdict, comment)
        archive.add_pitch(new_pitch)
        send_telegram_message(chat_id, new_pitch.format_card())

    return "ok", 200


if __name__ == "__main__":
    app.run(debug=True, port=5000)