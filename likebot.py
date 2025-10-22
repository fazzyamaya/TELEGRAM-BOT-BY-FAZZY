import logging
import requests
import json
import os
from datetime import datetime, timedelta
import telebot
from telebot import types

# ---------------- CONFIG ----------------
BOT_TOKEN = "8321209822:AAG3ryvGXpWXMYemRnn6o8yifwTXXDcFjns"   # <-- put your bot token
API_BASE = "https://hacrrr-like.vercel.app/like"   # <-- put your API base URL
API_KEY = "DANGERxGAMER"                # <-- put your API key
OWNER_ID = 7431583417                    # <-- put your telegram id (int)

NORMAL_LIMIT = 1
VIP_LIMIT = 3

VIP_FILE = "vip__s.json"
USED_FILE = "us__ed.json"

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

bot = telebot.TeleBot(BOT_TOKEN)

# ------------ STORAGE HELPERS ------------
def load_json(path):
    if os.path.exists(path):
        with open(path, "r") as f:
            return json.load(f)
    return {}


def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def list_vips():
    return load_json(VIP_FILE)


def add_vip(user_id: str, days: int):
    vips = list_vips()
    exp_date = (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%d")
    vips[user_id] = exp_date
    save_json(VIP_FILE, vips)
    return exp_date


def remove_vip(user_id: str):
    vips = list_vips()
    if user_id in vips:
        del vips[user_id]
        save_json(VIP_FILE, vips)
        return True
    return False


def clean_expired_vips():
    vips = list_vips()
    now = datetime.now()
    updated = {u: d for u, d in vips.items() if datetime.strptime(d, "%Y-%m-%d") >= now}
    if updated != vips:
        save_json(VIP_FILE, updated)
    return updated


def used_today():
    return load_json(USED_FILE)


def update_usage(user_id: str):
    used = used_today()
    today = datetime.now().strftime("%Y-%m-%d")
    if user_id not in used or used[user_id].get("date") != today:
        used[user_id] = {"date": today, "uids": []}
    save_json(USED_FILE, used)
    return used


def remaining_slots(user_id: int):
    user_id = str(user_id)
    used = update_usage(user_id)
    today = datetime.now().strftime("%Y-%m-%d")
    entry = used[user_id]
    if entry["date"] != today:
        entry = {"date": today, "uids": []}
        used[user_id] = entry
        save_json(USED_FILE, used)

    if user_id == str(OWNER_ID):
        return float("inf")

    vips = clean_expired_vips()
    limit = VIP_LIMIT if user_id in vips else NORMAL_LIMIT
    return limit - len(entry["uids"])


def add_uid_usage(user_id: int, uid: str):
    user_id = str(user_id)
    used = update_usage(user_id)
    today = datetime.now().strftime("%Y-%m-%d")
    if used[user_id]["date"] != today:
        used[user_id] = {"date": today, "uids": []}
    if uid not in used[user_id]["uids"]:
        used[user_id]["uids"].append(uid)
    save_json(USED_FILE, used)


# ------------ API CALL ------------
def call_like_api(uid: str, region: str):
    url = f"{API_BASE}?uid={uid}&server_name={region}&key={API_KEY}"
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    return r.json()


# ------------ COMMANDS ------------
@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(message,
        "Welcome! 🎉\n\nCommands:\n"
        "/like <region> <uid>\n"
        "/vipstatus\n\nOwner only:\n/vipadd <tgid> <days>\n/vipremove <tgid>\n/viplist"
    )


@bot.message_handler(commands=['like'])
def like_cmd(message):
    args = message.text.split()[1:]
    if len(args) < 2:
        bot.reply_to(message, "Usage: /like <region> <uid>")
        return

    region = args[0].upper()
    uid = args[1]
    user_id = message.from_user.id

    slots = remaining_slots(user_id)
    if slots <= 0:
        bot.reply_to(message, "❌ You reached your daily UID limit.")
        return

    used = used_today()
    if str(user_id) in used and uid in used[str(user_id)]["uids"]:
        bot.reply_to(message, "⚠️ You already used this UID today.")
        return

    msg = bot.reply_to(message, "Sending like...")

    try:
        data = call_like_api(uid, region)
    except Exception as e:
        bot.edit_message_text(f"MAYBE THIS REGION IS UNAVAILABLE NOW .", message.chat.id, msg.message_id)
        return

    likes_given = int(data.get("LikesGivenByAPI", 0))
    before = data.get("LikesbeforeCommand")
    after = data.get("LikesafterCommand")
    name = data.get("PlayerNickname", "Unknown")
    uid_resp = data.get("UID", uid)
    status = int(data.get("status", 0))

    if likes_given == 0:
        text = (
            f"⚠️ Max likes reached.\n"
            f"Player: {name}\n"
            f"UID: {uid_resp}\n"
            f"Total Likes: {before}"
        )
    else:
        if status == 1:
            text = (
                f"✅ Likes sent successfully.\n"
                f"Player: {name}\n"
                f"UID: {uid_resp}\n"
                f"Before Likes: {before}\n"
                f"After Likes: {after}\n"
                f"Likes Added: {int(after) - int(before)}"
            )
        else:
            text = (
                f"✅ Request processed.\n"
                f"Player: {name}\n"
                f"UID: {uid_resp}\n"
                f"Total Likes: {after}"
            )

        add_uid_usage(user_id, uid)

    bot.edit_message_text(text, message.chat.id, msg.message_id)


@bot.message_handler(commands=['vipadd'])
def vip_add_cmd(message):
    if message.from_user.id != OWNER_ID:
        return
    args = message.text.split()[1:]
    if len(args) < 2:
        bot.reply_to(message, "Usage: /vipadd <tgid> <days>")
        return
    uid, days = args[0], int(args[1])
    exp = add_vip(uid, days)
    bot.reply_to(message, f"✅ Added VIP {uid} till {exp}")


@bot.message_handler(commands=['vipremove'])
def vip_remove_cmd(message):
    if message.from_user.id != OWNER_ID:
        return
    args = message.text.split()[1:]
    if len(args) < 1:
        bot.reply_to(message, "Usage: /vipremove <tgid>")
        return
    uid = args[0]
    ok = remove_vip(uid)
    if ok:
        bot.reply_to(message, f"❌ Removed VIP {uid}")
    else:
        bot.reply_to(message, "User not VIP.")


@bot.message_handler(commands=['viplist'])
def vip_list_cmd(message):
    if message.from_user.id != OWNER_ID:
        return
    vips = clean_expired_vips()
    if not vips:
        bot.reply_to(message, "No active VIPs.")
        return
    msg_text = "⭐ Active VIPs:\n"
    for u, d in vips.items():
        msg_text += f"- {u} → {d}\n"
    bot.reply_to(message, msg_text)


@bot.message_handler(commands=['vipstatus'])
def vip_status_cmd(message):
    user_id = message.from_user.id

    if user_id == OWNER_ID:
        bot.reply_to(message, "👑 You are the OWNER.\nUnlimited slots daily.")
        return

    vips = list_vips()
    if str(user_id) in vips:
        exp = vips[str(user_id)]
        slots = remaining_slots(user_id)
        bot.reply_to(message,
            f"⭐ You are a VIP!\n"
            f"Valid till: {exp}\n"
            f"Remaining slots today: {slots}"
        )
    else:
        slots = remaining_slots(user_id)
        bot.reply_to(message,
            f"🙂 You are a normal user.\n"
            f"Daily limit: {NORMAL_LIMIT}\n"
            f"Remaining slots today: {slots}"
        )


# ------------ MAIN ------------
if __name__ == "__main__":
    print("Bot is running...")
    bot.infinity_polling()