import html
import logging
import os
import random
import re
from datetime import datetime

import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

logger = logging.getLogger(__name__)

API_BIN_X_RAPIDAPI_KEY = os.getenv("API_BIN_X_RAPIDAPI_KEY")
API_BIN_X_RAPIDAPI_HOST = os.getenv("API_BIN_X_RAPIDAPI_HOST")


def safe_escape(text):
    if text is None:
        return ""
    return html.escape(str(text))


class CreditCardGenerator:
    @staticmethod
    def calculate_luhn(partial_bin):
        def digits_of(n):
            return [int(d) for d in str(n)]

        digits = digits_of(partial_bin)
        odd_sum = sum(digits[-1::-2])
        even_sum = sum(sum(digits_of(2 * d)) for d in digits[-2::-2])
        check_digit = (10 - (odd_sum + even_sum) % 10) % 10
        return check_digit

    @staticmethod
    def generate_card_number(bin_prefix, target_length=16):
        clean_prefix = bin_prefix.replace("x", "").replace("X", "")
        card_number = clean_prefix
        while len(card_number) < target_length - 1:
            card_number += str(random.randint(0, 9))
        check_digit = CreditCardGenerator.calculate_luhn(card_number)
        return card_number + str(check_digit)

    @staticmethod
    def generate_expiry():
        current_year = datetime.now().year
        month = random.randint(1, 12)
        year = random.randint(current_year, current_year + 6)
        return f"{month:02d}|{year}"

    @staticmethod
    def generate_cvv():
        return f"{random.randint(100, 999)}"


class BINLookup:
    @staticmethod
    def get_bin_info(bin_prefix):
        if not API_BIN_X_RAPIDAPI_KEY or not API_BIN_X_RAPIDAPI_HOST:
            return None

        url = "https://binapi241.p.rapidapi.com/bin-lookup"
        headers = {
            "x-rapidapi-key": API_BIN_X_RAPIDAPI_KEY,
            "x-rapidapi-host": API_BIN_X_RAPIDAPI_HOST,
            "Content-Type": "application/json",
        }
        bin_6_digits = bin_prefix[:6] if len(bin_prefix) >= 6 else bin_prefix
        payload = {"bin_number": bin_6_digits}

        try:
            response = requests.post(url, json=payload, headers=headers, timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get("is_valid", False):
                    return {
                        "issuer": data.get("bank", "N/A"),
                        "country": data.get("country", "N/A"),
                        "currency": data.get("currency_code", "N/A"),
                        "brand": data.get("card_brand", "N/A"),
                        "type": data.get("card_type", "N/A"),
                        "category": data.get("card_category", "N/A"),
                    }
        except Exception as exc:
            logger.error("Error fetching BIN info: %s", exc)
        return None


class CCGenHandlers:
    def __init__(self):
        self.generator = CreditCardGenerator()
        self.bin_lookup = BINLookup()

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        welcome_message = (
            "💳 <b>Bhenz CC Generator</b> 🔥\n\n"
            "<b>🔧 Commands:</b>\n"
            "• <code>/gen 123456xxx</code> - Generate credit cards\n"
            "• <code>/cchelp</code> - Show this help\n"
            "• <code>/fake</code> - Fake user generator (separate module)\n"
            "• <code>/val 515426</code> - BIN validator\n\n"
            "<b>ℹ️ Usage:</b>\n"
            "Use <code>x</code> to represent random digits in the BIN pattern."
        )
        if update.effective_message:
            await update.effective_message.reply_text(welcome_message, parse_mode="HTML")

    async def gen_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not update.effective_message:
            return
        if not context.args:
            await update.effective_message.reply_text(
                "❌ <b>Invalid Usage</b>\n\n"
                "Usage: <code>/gen 123456xxx</code>\n"
                "📝 Example: <code>/gen 123456xxx</code>\n\n"
                "💡 Use 'x' for random digits!",
                parse_mode="HTML",
            )
            return

        temp_message = None
        try:
            temp_message = await update.effective_message.reply_text(
                "⏳ <b>Generating credit cards...</b>\n🔄 Processing your request...",
                parse_mode="HTML",
            )

            bin_pattern = context.args[0]
            bin_prefix = re.sub(r"[xX]+.*", "", bin_pattern)

            if len(bin_prefix) < 6:
                await temp_message.edit_text(
                    "❌ <b>Error:</b> BIN must be at least 6 digits long! 🚫",
                    parse_mode="HTML",
                )
                return

            await temp_message.edit_text(
                "⏳ <b>Generating credit cards...</b>\n"
                "🔍 Fetching BIN information...",
                parse_mode="HTML",
            )

            cards_raw = []
            generated_numbers = set()
            attempt = 0
            max_attempts = 50

            while len(cards_raw) < 10 and attempt < max_attempts:
                attempt += 1
                try:
                    card_number = self.generator.generate_card_number(bin_prefix)
                    if card_number not in generated_numbers:
                        generated_numbers.add(card_number)
                        expiry = self.generator.generate_expiry()
                        cvv = self.generator.generate_cvv()
                        cards_raw.append(f"{card_number}|{expiry}|{cvv}")
                except Exception as exc:
                    logger.error("Error generating card %s: %s", attempt, exc)
                    continue

            if not cards_raw:
                await temp_message.edit_text(
                    "❌ <b>Error:</b> Could not generate valid cards for this BIN! 🚫",
                    parse_mode="HTML",
                )
                return

            bin_info = None
            try:
                bin_info = self.bin_lookup.get_bin_info(bin_prefix)
            except Exception as exc:
                logger.error("Error getting BIN info: %s", exc)

            user = update.effective_user
            username_display = "Unknown User"
            try:
                if user and user.username:
                    username_display = f"@{user.username}"
                elif user and user.first_name:
                    username_display = user.first_name
            except Exception as exc:
                logger.error("Error getting user info: %s", exc)

            response_parts = []
            response_parts.append("💳 <b>Card Generated Successfully</b> ✅")
            response_parts.append(f"BIN ⇾ <code>{safe_escape(bin_prefix)}</code>")
            response_parts.append(f"Amount ⇾ <code>{len(cards_raw)}</code>")
            response_parts.append("")

            for card in cards_raw:
                response_parts.append(f"<code>{safe_escape(card)}</code>")

            if bin_info:
                response_parts.append("")
                response_parts.append(
                    f"📊 <b>Info:</b> {safe_escape(bin_info.get('brand', 'N/A'))} - "
                    f"{safe_escape(bin_info.get('type', 'N/A'))} - {safe_escape(bin_info.get('category', 'N/A'))}"
                )
                response_parts.append(f"🏢 <b>Issuer:</b> {safe_escape(bin_info.get('issuer', 'N/A'))}")
                response_parts.append(f"🌍 <b>Country:</b> {safe_escape(bin_info.get('country', 'N/A'))}")
                response_parts.append(f"💰 <b>Currency:</b> {safe_escape(bin_info.get('currency', 'N/A'))}")
            else:
                response_parts.append("")
                response_parts.append("📊 <b>Info:</b> N/A")
                response_parts.append("🏢 <b>Issuer:</b> N/A")
                response_parts.append("🌍 <b>Country:</b> N/A")
                response_parts.append("💰 <b>Currency:</b> N/A")

            response_parts.append("")
            response_parts.append(f"🤖 <b>Generated By:</b> {safe_escape(username_display)}")

            response = "\n".join(response_parts)
            if len(response) > 4000:
                response = response[:3950] + "\n\n... (truncated due to length)"

            await temp_message.delete()
            await update.effective_message.reply_text(response, parse_mode="HTML")

        except Exception as exc:
            logger.error("Error in gen_command: %s", exc, exc_info=True)
            try:
                if temp_message:
                    await temp_message.edit_text(
                        "❌ <b>Error generating cards!</b> 🚫\n\n"
                        "Please check your input format and try again. 🔄",
                        parse_mode="HTML",
                    )
                else:
                    await update.effective_message.reply_text(
                        "❌ <b>Error generating cards!</b> 🚫\n\n"
                        "Please check your input format and try again. 🔄",
                        parse_mode="HTML",
                    )
            except Exception as edit_error:
                logger.error("Error sending error message: %s", edit_error)
                await update.effective_message.reply_text("❌ Error generating cards! Please try again.")


def register_handlers(application: Application):
    handlers = CCGenHandlers()
    application.add_handler(CommandHandler("gen", handlers.gen_command))
    application.add_handler(CommandHandler("cchelp", handlers.start))
    return handlers
