import os
import time
import requests
from flask import Flask, request
from google import genai

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")

GEMINI_MODEL = "gemini-3.5-flash-lite"

app = Flask(__name__)

user_modes = {}

def get_role_prompt(mode):
    if mode == "mentor":
        return (
            "Ты - добрый и поддерживающий IT-ментор"
            "Хвали студента за смелость в решениях, мягко подсказывай улучшения и вдохнавляй на запуск"
        )
    return(
        "Ты - строгий и харизматичный венчурный инвестор из Астаны(в стиле Shark Tank)"
        "Оценивай идею с легким юмором, ищи слабые места в бизнес-модели, но давай честный совет."
    )

@app.route("/", methods=["GET"])
def home():
    return "Startup Shark Bot is running!", 200
    
    # tcp/ip
    # 1xx -информационные 
    # 100 - continue -> сервер получил начало запроса
    # и ждет остальную часть данных
    # 101 --> Switch Protocols --> червер готов сменить протокол
    # 2xx
    # 200 -> Ok --> успешный результат
    # 201 --> Created --> Запрос выполнен, создан новый ресурс
    # 202 --> Accepted --> Запрос принят в обработку, но еще завершен
    # 204 --> Not Content --> запрос выполнен, 
    # но тело ответа отсутствует
    # 3xx --> Перенаправления (редиректоры)
    # 302 --> Found --> временный перенос ресурса
    # 4xx --> Ошибки клиента
    # 400 --> Bad request --> некорректный запрос
    # 401 --> Unauthorized --> доступ к ресурсу запрещен
    # даже при наличии аутентификации
    # 404 --> Not Found --> запрошенный ресурс не найден
    # 408 --> Request Timeout --> сервер не дождался 
    # полного запроса от клиента за отведенное время
    # 429 --> Too Many Requests --> превышен лимит запросов
    # за единицу времени
    # 5xx --> Ошибки сервера
    # 500 --> Internal Server Error --> внутренняя ошибка сервера
    # 502 --> Bad Gateway --> шлюх получил некорректный ответ
    # от вышестоящего сервера
    # 503 --> Service Unavailable --> сервис временно недоступен
    # (техработы, перезагрузка сервиса)


class StartupPitch:
    def __init__(self, author, idea, score, verdict, comment, mode):
        self.author = author
        self.idea = idea
        self.score = score
        self.verdict = verdict
        self.comment = comment
        self.mode = mode

    def format_card(self):

        if self.mode == "shark":
            mode_lable = "Режим Акулы"
        else:
            mode_lable = "Режим Ментор"

        return (
            f"СТАРТАП-ПИТЧ ОТ: {self.author}\n"
            f"Стиль разбора: {mode_lable}\n"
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
        if len(self.pitches) == 0:
            return []
        sorted_list = bubble_sort_pitches(self.pitches)
          
        return sorted_list[:limit]

    def format_leaderboard(self):
        top_list = self.get_top(5)
        if len(top_list) == 0:
            return "Пока нет ниодного стартапа! Напиши свою первую идею!"
        lines = ["ТОП СТАРТАПОВ ГРУППЫ: \n"]
        place = 1
        for pitch in top_list:
            lines.append(f"({place}) {pitch.author} - {pitch.score}/100 | {pitch.verdict}\n"
                         f"({pitch.comment})"
                        )   
            place +=1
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

def log_speed(func):
    def wrapper(*args):
        start_time = time.time()
        result = func(*args)
        elapsed = round(time.time() - start_time, 2)
        print(f"[ITStep LOG] {func.__name__} отработала за {elapsed} сек.")
        return result

    return wrapper

@log_speed    
def ask_gemini(idea_text, mode="shark"):
        if not GEMINI_API_KEY:
            return 0, "Ошибка настройки", "Не задан GEMINI_API_KEY на сервере" 
        client = genai.Client(api_key=GEMINI_API_KEY)
        role_text = get_role_prompt(mode)

        prompt = (
            f"{role_text}\n",
            "Ответь СТРОГО  в таком формате из трех строк.\n"
            "SCORE: <целое число от 1 до 100> \n"
            "VERDICT: <одна из фраз: Инвестирую! /Подумаю!/ Мимо!> \n"
            "COMMENT: <2-3 коротких предложения: что круто, какой главный риск и один совет\n\n"
            f"Идея стартапа: {idea_text}"
        )

        try: 
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
            )
            raw_text = response.text or ""
        except Exception as error:
            return 0,"Ошибка ИИ", f"Не удалось связаться с Gemini{error}"
        score = 50
        verdict = "Подумаю"
        comment = raw_text.strip()

        lines = raw_text.strip().split("\n")

        for line in lines:
            clean_line = line.strip()
            # for (защита от  "85/100 или 85 баллов)
            if clean_line.startswith("SCORE: "):
                value = clean_line.replace("SCORE:","").strip()
                digits = ""
                for ch in value:
                    if ch.isdigit():
                        digits+= ch
                if digits !="":
                    score = int(digits)
                    if score > 100:
                        score = 100
                    if score < 1:
                        score = 1
            elif clean_line.startswith("VERDICT: "):
                verdict = clean_line.replace("VERDICT:","").strip()
            elif clean_line.startswith("COMMENT: "):
                comment = clean_line.replace("COMMENT:","").strip()
        
        return score,verdict,comment

def send_telegram_message(chat_id, text, with_menu=True):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id":chat_id,
        "text":text
    }

    if with_menu:
        payload["reply_markup"] = {
            "keyboard": [
                [{"text" : "Топ-5"}, {"text" : "Статистика"}], 
                [{"text" : "Мои идеи"}, {"text" : "Очистить"}], 
                [{"text" : "Режим Акулы"}, {"text" : "Режим Ментора"}], 
            ],
            "resize_keyboard": True,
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
        for j in range(0, n-i-1):
            if sorted_list[j].score < sorted_list[j+1].score:
                temp = sorted_list[j]
                sorted_list[j] = sorted_list[j+1]
                sorted_list[j+1] = temp
                swapped = True
        if not swapped:
            break
    return sorted_list

archive = StartupArchive()

@app.route("/webhook", methods=["POST"])
def webhook():
    data = request.get_json(silent=True)
    if not data or "message" not in data:
        return "ok",200

    message = data["message"]
    chat_id = message["chat"]["id"]
    user_name = message.get("from",{}).get("first_name", "Стартерпак")    
    text = message.get("text", "").strip()

    if text == "":
        send_telegram_message(chat_id,"Пришли текстовую идею стартапа!")
        return "ok",200

    if text == "/start":
        welcome = (
            f"Привет, {user_name}\n",
            "Я Startup Shark Bot - ИИ-инвестор\n\n",
            "напиши мне любую идею стартапа, и я оценю ее от 1 до 100!\n",
            "Команды: \n",
            "/top - рейтинг лучших старапов\n",
            "/clear - очистить рейтинг\n",
            "/help - помощь"
        )
        send_telegram_message(chat_id, "".join(welcome))
    elif text == "/help":
        help_text =(
            "Как пользоваться ботом: \n",
            "1. Просто отправь сообщение с идеей стартапа \n",
            "2. Получи оценку и разбор от ИИ-инвестора \n",
            "3. Нажми /top, чтобы увитдеть рейтинг лучших идей!"
        )
        send_telegram_message(chat_id, "".join(help_text))
    elif text == "/top" or text == "Топ-5":
        board = archive.format_leaderboard()
        send_telegram_message(chat_id, board)
    elif text == "/clear" or text == "Очистить":
        archive.clear() 
        send_telegram_message(chat_id, "Рейтинг старапов очищен! Можно начать новый раунд.")
    elif text == "/stats" or text == "Статистика":
        send_telegram_message(chat_id, archive.format_stats())
    elif text == "/my" or text == "Мои идеи":
        send_telegram_message(chat_id, archive.format_user_pitches())
    elif text == "/shark" or text == "Режим Акулы":
        user_modes[chat_id] = "shark"
        send_telegram_message(chat_id, "Включен режим Акулы!")
    elif text == "/mentor" or text == "Режим Ментора":
        user_modes[chat_id] = "mentor"
        send_telegram_message(chat_id, "Включен режим Ментора!")
    else:
        current_mode = user_modes.get(chat_id, "shark")
        score,verdict,comment = ask_gemini(text)
        new_pitch = StartupPitch(user_name, text, score, verdict, comment, current_mode)
        archive.add_pitch(new_pitch)
        send_telegram_message(chat_id, new_pitch.format_card())
    return "ok", 200

# python bot.py
if __name__ == "__main__":
    app.run(debug=True, port=5000)