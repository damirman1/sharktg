
import os
import requests

TOKEN = os.getenv("TELEGRAM_TOKEN")
SECRET = os.getenv("WEBHOOK_SECRET")

WEBHOOK_URL = "https://sharktg.vercel.app/webhook"

if not TOKEN or not SECRET:
    raise ValueError(
        "Укажи TELEGRAM_TOKEN и WEBHOOK_SECRET"
    )

url = f"https://api.telegram.org/bot{TOKEN}/setWebhook"

response = requests.post(
    url,
    json={
        "url": WEBHOOK_URL,
        "secret_token": SECRET,
        "allowed_updates": ["message"]
    },
    timeout=20
)

print("Результат настройки:")
print(response.json())

print("\nПроверка Webhook:")

info_url = f"https://api.telegram.org/bot{TOKEN}/getWebhookInfo"

info = requests.get(
    info_url,
    timeout=20
)

print(info.json())
