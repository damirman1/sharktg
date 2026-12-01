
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
response.raise_for_status()
result = response.json()

if not result.get("ok"):
    raise RuntimeError(
        f"Telegram отклонил setWebhook: {result.get('description', result)}"
    )

print("Webhook установлен:", result.get("description", "OK"))

print("\nПроверка Webhook:")

info_url = f"https://api.telegram.org/bot{TOKEN}/getWebhookInfo"

info = requests.get(
    info_url,
    timeout=20
)
info.raise_for_status()
webhook_info = info.json()

if not webhook_info.get("ok"):
    raise RuntimeError(
        f"Не удалось получить getWebhookInfo: "
        f"{webhook_info.get('description', webhook_info)}"
    )

details = webhook_info.get("result", {})
print({
    "url": details.get("url"),
    "pending_update_count": details.get("pending_update_count"),
    "last_error_message": details.get("last_error_message"),
    "allowed_updates": details.get("allowed_updates"),
})

print(info.json())
