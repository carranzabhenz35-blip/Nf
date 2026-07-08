import re

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from Modules.ccgen import API_BIN_X_RAPIDAPI_HOST, API_BIN_X_RAPIDAPI_KEY

BIN_LOOKUP_URL = "https://binapi241.p.rapidapi.com/bin-lookup"


def _country_flag_from_code(code):
    if not code or len(code) != 2 or not code.isalpha():
        return ""
    code = code.upper()
    return chr(127397 + ord(code[0])) + chr(127397 + ord(code[1]))


def _lookup_bin_details(bin_6):
    if not API_BIN_X_RAPIDAPI_KEY or not API_BIN_X_RAPIDAPI_HOST:
        return None, "Missing API_BIN_X_RAPIDAPI_KEY or API_BIN_X_RAPIDAPI_HOST in .env."

    headers = {
        "x-rapidapi-key": API_BIN_X_RAPIDAPI_KEY,
        "x-rapidapi-host": API_BIN_X_RAPIDAPI_HOST,
        "Content-Type": "application/json",
    }
    payload = {"bin_number": bin_6}

    try:
        response = requests.post(BIN_LOOKUP_URL, json=payload, headers=headers, timeout=12)
    except Exception as exc:
        return None, f"Request error: {exc}"

    if response.status_code != 200:
        return None, f"HTTP {response.status_code}"

    try:
        data = response.json()
    except Exception:
        return None, "Invalid JSON response from BIN API."

    if not data.get("is_valid", False):
        return None, "invalid"

    country_name = str(data.get("country") or "N/A").upper()
    country_code = (
        str(data.get("country_code") or data.get("country_iso2") or data.get("iso2") or "").upper()
    )

    details = {
        "brand": str(data.get("card_brand") or "N/A").upper(),
        "type": str(data.get("card_type") or "N/A").upper(),
        "category": str(data.get("card_category") or "N/A").upper(),
        "issuer": str(data.get("bank") or "N/A").upper(),
        "country": country_name,
        "country_flag": _country_flag_from_code(country_code),
        "currency": str(data.get("currency_code") or "N/A").upper(),
    }
    return details, None


async def val_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_message:
        return

    if not context.args:
        await update.effective_message.reply_text(
            "❌ Invalid usage.\nUse: /val <bin>\nExample: /val 515426"
        )
        return

    input_value = context.args[0]
    digits = re.sub(r"\D", "", input_value)
    if len(digits) < 6:
        await update.effective_message.reply_text(
            "❌ BIN must contain at least 6 digits.\nExample: /val 515426"
        )
        return

    bin_6 = digits[:6]
    temp_message = await update.effective_message.reply_text(
        "⏳ Looking up BIN details..."
    )

    details, error = _lookup_bin_details(bin_6)
    if error:
        if error == "invalid":
            invalid_message = (
                f"𝗕𝗜𝗡: {bin_6}\n"
                "𝗥𝗲𝘀𝗽𝗼𝗻𝘀𝗲: This Bin is Invalid ❌"
            )
            await temp_message.edit_text(invalid_message)
            return

        await temp_message.edit_text(f"❌ {error}")
        return

    country_with_flag = details["country"]
    if details["country_flag"]:
        country_with_flag = f"{country_with_flag} {details['country_flag']}"

    response_message = (
        f"𝗕𝗜𝗡: {bin_6}\n"
        f"𝗖𝗮𝗿𝗱 𝗕𝗿𝗮𝗻𝗱: {details['brand']} 💳\n"
        f"𝗜𝗻𝗳𝗼: {details['brand']} - {details['type']} - {details['category']}\n"
        f"𝐈𝐬𝐬𝐮𝐞𝐫: {details['issuer']}\n"
        f"𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country_with_flag}\n"
        f"𝗖𝘂𝗿𝗿𝗲𝗻𝗰𝘆: {details['currency']}\n"
        "𝗥𝗲𝘀𝗽𝗼𝗻𝘀𝗲: This Bin is Valid ✅"
    )
    await temp_message.edit_text(response_message)


def register_handlers(application: Application):
    application.add_handler(CommandHandler("val", val_command))
