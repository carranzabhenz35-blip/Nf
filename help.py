import asyncio
import logging

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.error import BadRequest, NetworkError, TimedOut
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

logger = logging.getLogger(__name__)

CB_HUB = "help:hub"
CB_ABOUT = "help:about"
CB_PRIVACY = "help:privacy"
CB_BACK = "help:back"
CB_CLOSE = "help:close"

MAX_RETRIES = 2
RETRY_DELAY_SECONDS = 1.2


def _user_link(user):
    if user and user.username:
        uname = user.username.lstrip("@")
        return f'<a href="https://t.me/{uname}">{uname}</a>'
    if user and user.first_name:
        return user.first_name
    return "User"


def _dashboard_text(user):
    return (
        f"\u2728 <b>Welcome, {_user_link(user)} to BHENZ Bot Help Center.</b>\n\n"
        "Here you can explore commands, read key bot information, and review privacy notes before use.\n\n"
        "\U0001F4CD <b>Tip:</b> Open <b>Command Hub</b> first to see complete command usage examples."
    )


def _command_hub_text():
    return (
        "\U0001F9ED <b>Command Hub</b>\n"
        "\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\n\n"
        "\U0001F4B3 <b>Card Tools</b>\n"
        "\u2022 <code>/gen 515426xxx</code> - Generate cards from BIN pattern\n"
        "\u2022 <code>/val 515426</code> - Validate a BIN using first 6 digits\n"
        "\u2022 <code>/cchelp</code> - CC module quick guide\n\n"
        "\U0001F464 <b>Identity Tools</b>\n"
        "\u2022 <code>/fake</code> - Generate random fake profile\n"
        "\u2022 <code>/fake us male</code> - Generate filtered profile\n"
        "\u2022 <code>/fakehelp</code> - Fake module quick guide\n\n"
        "\U0001F3AC <b>NFToken Tools</b>\n"
        "\u2022 <code>/chk &lt;cookie&gt;</code> - Check one cookie set\n"
        "\u2022 <code>/batch</code> - Enable file upload checking mode\n"
        "\u2022 <code>/nfhelp</code> - NFToken module quick guide"
    )


def _about_text():
    return (
        "\U0001F9FE <b>About BHENZ</b>\n"
        "\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\n\n"
        "\u2022 <b>Bot Name:</b> BHENZ\n"
        "\u2022 <b>Owner:</b> Bhenz\n"
        "\u2022 <b>Type:</b> Telegram utility assistant\n\n"
        "\U0001F9F0 <b>Programming Stack</b>\n"
        "\u2022 Python 3\n"
        "\u2022 python-telegram-bot\n"
        "\u2022 requests\n"
        "\u2022 python-dotenv\n\n"
        "\u2699\uFE0F <b>Core Capabilities</b>\n"
        "\u2022 BIN-based card pattern generation\n"
        "\u2022 Fake profile generation with filters\n"
        "\u2022 BIN validation\n"
        "\u2022 Netflix cookie/token checking workflows"
    )


def _privacy_text():
    return (
        "\U0001F510 <b>Privacy Policy</b>\n"
        "\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\u2501\n\n"
        "1. <b>Input Handling</b>\n"
        "Messages and uploaded files are processed only to perform requested bot actions.\n\n"
        "2. <b>Data Minimization</b>\n"
        "Only required fields are used during command execution.\n\n"
        "3. <b>Temporary Processing</b>\n"
        "Batch files and payloads are handled during runtime processing and are not intended as long-term storage.\n\n"
        "4. <b>Third-Party Requests</b>\n"
        "Some commands call external APIs, so relevant request data may be sent to those providers.\n\n"
        "5. <b>User Responsibility</b>\n"
        "Use the bot only for lawful purposes and only with data you are authorized to handle."
    )


def _dashboard_keyboard():
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("\U0001F9ED Command Hub", callback_data=CB_HUB)],
            [
                InlineKeyboardButton("\U0001F9FE About Me", callback_data=CB_ABOUT),
                InlineKeyboardButton("\U0001F510 Privacy Policy", callback_data=CB_PRIVACY),
            ],
            [InlineKeyboardButton("\u274C Close Help Menu", callback_data=CB_CLOSE)],
        ]
    )


def _subpage_keyboard():
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("\u2B05\uFE0F Back", callback_data=CB_BACK),
                InlineKeyboardButton("\u274C Close Menu", callback_data=CB_CLOSE),
            ]
        ]
    )


async def _with_retry(coro_factory):
    last_exc = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return await coro_factory()
        except (TimedOut, NetworkError) as exc:
            last_exc = exc
            if attempt >= MAX_RETRIES:
                break
            await asyncio.sleep(RETRY_DELAY_SECONDS * attempt)
    raise last_exc


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_message:
        return
    try:
        await _with_retry(
            lambda: update.effective_message.reply_text(
                _dashboard_text(update.effective_user),
                parse_mode="HTML",
                disable_web_page_preview=True,
                reply_markup=_dashboard_keyboard(),
            )
        )
    except (TimedOut, NetworkError) as exc:
        logger.warning("Help command network timeout: %s", exc)


async def _edit_help_message(query, text, markup):
    try:
        await _with_retry(
            lambda: query.edit_message_text(
                text=text,
                parse_mode="HTML",
                disable_web_page_preview=True,
                reply_markup=markup,
            )
        )
    except BadRequest as exc:
        # Ignore harmless 'message is not modified' events.
        if "message is not modified" not in str(exc).lower():
            raise


async def help_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not query:
        return

    try:
        await _with_retry(lambda: query.answer())
    except (TimedOut, NetworkError) as exc:
        logger.warning("Help callback answer timeout: %s", exc)
        return

    data = query.data or ""
    try:
        if data == CB_HUB:
            await _edit_help_message(query, _command_hub_text(), _subpage_keyboard())
            return
        if data == CB_ABOUT:
            await _edit_help_message(query, _about_text(), _subpage_keyboard())
            return
        if data == CB_PRIVACY:
            await _edit_help_message(query, _privacy_text(), _subpage_keyboard())
            return
        if data == CB_BACK:
            await _edit_help_message(query, _dashboard_text(update.effective_user), _dashboard_keyboard())
            return
        if data == CB_CLOSE:
            await _with_retry(lambda: query.edit_message_text("\u2705 Help menu closed."))
            return
    except (TimedOut, NetworkError) as exc:
        logger.warning("Help callback edit timeout: %s", exc)


def register_handlers(application: Application):
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CallbackQueryHandler(help_callback, pattern=r"^help:"))
