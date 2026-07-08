import importlib
import logging
import os
import re
import subprocess
import sys
import traceback
from pathlib import Path

from dotenv import load_dotenv
from telegram import Update
from telegram.error import Conflict, NetworkError, TimedOut
from telegram.ext import Application, CommandHandler, ContextTypes

APP_NAME = "BHENZ"
LAUNCHER_NAME = "BHENZ Core Launcher"
AUTHOR = "Mrblack"
COPYRIGHT = "Copyright (c) Mrblack. All rights reserved."
PACKAGE_IMPORT_MAP = {
    "python-telegram-bot": "telegram",
    "python-dotenv": "dotenv",
}


def log(message, level="INFO"):
    print(f"[{APP_NAME}][{level}] {message}")

def _safe_print(message):
    try:
        print(message)
    except OSError:
        pass


def _read_requirements(requirements_path):
    lines = requirements_path.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.strip().startswith("#")]


def _requirement_to_module(requirement_entry):
    package_name = re.split(r"[<>=!~]", requirement_entry, maxsplit=1)[0].strip()
    if package_name in PACKAGE_IMPORT_MAP:
        return package_name, PACKAGE_IMPORT_MAP[package_name]
    return package_name, package_name.replace("-", "_")


def _check_requirements(requirements):
    statuses = []
    missing = []
    for requirement in requirements:
        package_name, import_name = _requirement_to_module(requirement)
        try:
            importlib.import_module(import_name)
            statuses.append((package_name, True))
        except Exception:
            statuses.append((package_name, False))
            missing.append(package_name)
    return statuses, missing


def ensure_requirements():
    requirements_path = Path(__file__).resolve().parent / "requirements.txt"
    if not requirements_path.exists():
        log("requirements.txt not found.", "ERROR")
        return False

    requirements = _read_requirements(requirements_path)
    if not requirements:
        log("requirements.txt is empty.", "ERROR")
        return False

    statuses, missing = _check_requirements(requirements)
    for package_name, is_ok in statuses:
        log(f"{package_name}: {'OK' if is_ok else 'MISSING'}")

    if not missing:
        log("All requirements are satisfied. ✅", "OK")
        return True

    log(f"Installing missing requirements: {', '.join(missing)}")
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(requirements_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        log("Failed to install requirements. ❌", "ERROR")
        if result.stderr:
            print(result.stderr.strip())
        return False

    statuses, missing = _check_requirements(requirements)
    for package_name, is_ok in statuses:
        log(f"{package_name}: {'OK' if is_ok else 'MISSING'}")

    if missing:
        log(f"Still missing: {', '.join(missing)}", "ERROR")
        return False

    log("All requirements are satisfied. ✅", "OK")
    return True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.effective_message:
        return

    user = update.effective_user
    if user and user.username:
        uname = user.username.lstrip("@")
        user_link = f'<a href="https://t.me/{uname}">{uname}</a>'
    elif user and user.first_name:
        user_link = user.first_name
    else:
        user_link = "User"

    message = (
        f"\u2728 <b>Welcome, {user_link}.</b>\n\n"
        "\U0001F680 <b>BHENZ Bot</b> is now active and ready to process your requests.\n"
        "You can generate cards, create fake profiles, validate BINs, and run token checks from one place.\n\n"
        "\U0001F4CC <b>Quick Start:</b>\n"
        "\u2022 Use <code>/help</code> to open the full Help Center menu\n\n"
        "\U0001F6E0\uFE0F Choose a command and BHENZ will handle the rest."
    )
    await update.effective_message.reply_text(
        message,
        parse_mode="HTML",
        disable_web_page_preview=True,
    )


async def global_error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    if isinstance(context.error, Conflict):
        log(
            "Conflict detected: another process is already using this bot token (getUpdates).",
            "ERROR",
        )
        context.application.stop_running()
        return

    if isinstance(context.error, (TimedOut, NetworkError)):
        log(f"Transient Telegram network issue: {context.error}", "WARNING")
        return

    logging.getLogger(__name__).error("Unhandled bot error", exc_info=context.error)
    try:
        if isinstance(update, Update) and update.effective_message:
            await update.effective_message.reply_text("An internal error occurred.")
    except Exception:
        pass


def build_application(token):
    from Modules import ccgen as ccgen_module
    from Modules import fake as fake_module
    from Modules import nftoken as nftoken_module
    from Modules import val as val_module
    from utils import help as help_module

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))

    ccgen_module.register_handlers(app)
    fake_module.register_handlers(app)
    nftoken_module.register_handlers(app)
    val_module.register_handlers(app)
    help_module.register_handlers(app)

    app.add_error_handler(global_error_handler)
    return app


def main():
    print("=" * 60)
    print(f"{APP_NAME} {LAUNCHER_NAME}")
    print("=" * 60)
    log(f"Author: {AUTHOR}")
    log(COPYRIGHT)

    if not ensure_requirements():
        sys.exit(1)

    load_dotenv()
    bot_token = os.getenv("BOT_TOKEN")
    if not bot_token:
        log("Missing BOT_TOKEN in .env", "ERROR")
        print("")
        _safe_print(COPYRIGHT)
        sys.exit(1)

    try:
        app = build_application(bot_token)
        log("Modules loaded: ccgen + fake + nftoken + val", "OK")
        log("Starting BHENZ core bot...")
        app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)
    except KeyboardInterrupt:
        log("Shutdown requested by user.")
    except Exception as exc:
        log(f"Startup failed: {exc}", "ERROR")
        traceback.print_exc()
        sys.exit(1)
    finally:
        print("")
        _safe_print(COPYRIGHT)


if __name__ == "__main__":
    main()
