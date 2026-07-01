import os
import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    ChatJoinRequestHandler,
    CommandHandler,  
    ContextTypes  
)

# Enable logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)

# Configuration Constants (Loaded securely from Railway)
BOT_TOKEN = os.environ.get("BOT_TOKEN")
VIP_CHANNEL_ID = int(os.environ.get("VIP_CHANNEL_ID", "0"))

# --- LINK CONFIGURATION ---
ACCESS_LINK = os.environ.get("ACCESS_LINK", "https://t.me/+example_access")
DISCOUNT_LINK = os.environ.get("DISCOUNT_LINK", "https://www.hijabiplus.com/access?d=30")
DISCOUNT_50_LINK = os.environ.get("DISCOUNT_50_LINK", "https://www.hijabiplus.com/access?d=50")
NEW_GROUP_LINK = os.environ.get("NEW_GROUP_LINK", "https://t.me/+example_new_group")
ALT_GROUP_LINK = os.environ.get("ALT_GROUP_LINK", "https://t.me/+example_alt_group")

# --- PHOTO CONFIGURATION ---
PHOTO_30_DISCOUNT = os.environ.get("PHOTO_30_DISCOUNT", "https://64.media.tumblr.com/22524185cc9209bb029e6cde1a848eb4/81bad4d1c439aeb0-10/s500x750/e626504bdfa3156dfcc2594ec5dba972201a5d89.jpg")
PHOTO_50_DISCOUNT = os.environ.get("PHOTO_50_DISCOUNT", "https://64.media.tumblr.com/608d5796856f7bc1bdc3e45ce04954b3/36509c215920b5d4-f1/s500x750/269fef62cc5ac9460ffb2b62eaa22b3812d96fb4.jpg")
PHOTO_FREE_ACCESS = os.environ.get("PHOTO_FREE_ACCESS", "https://64.media.tumblr.com/499507883dfc3845c5ba3e5d803e7d95/a86dae9afb80d4dd-d5/s500x750/34a8cad10b882f8dac851eed1ab352e0b7845a51.jpg")

# --- TIMING CONFIGURATION (Strict 24-Hour Intervals) ---
TWENTY_FOUR_HOURS = 24 * 60 * 60  # 86400 seconds
# ----------------------------


async def initiate_funnel(user_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Sends the initial preview link and schedules the Day 1 (24h) check. Ignores spam."""
    # Fetch or initialize data tracking for this specific user
    user_state = context.application.user_data.setdefault(user_id, {})
    
    # ANTI-SPAM CHECK: If they already started the funnel, stop here
    if user_state.get("funnel_active"):
        logging.info(f"User {user_id} tried to spam the funnel trigger. Ignored.")
        return

    try:
        # Flag the user as active so duplicate triggers are blocked
        user_state["funnel_active"] = True

        await context.bot.send_message(
            chat_id=user_id,
            text=f"Join H+ Previews:\n{ACCESS_LINK}\n\nKeep this chat so you don't miss out on new links!"
        )
        
        # Schedule Day 1 Check (Runs exactly 24 hours from now)
        context.job_queue.run_once(
            check_vip_status_day_1, 
            when=TWENTY_FOUR_HOURS, 
            data=user_id, 
            name=f"day1_{user_id}",
            job_kwargs={"misfire_grace_time": None}
        )
        
        logging.info(f"Funnel initiated. Scheduled Day 1 step for user {user_id}")
    except Exception as e:
        logging.error(f"Could not send message to user {user_id}: {e}")
        # Reset the flag if the initial message failed completely, allowing a retry
        user_state["funnel_active"] = False


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers the funnel immediately when a user starts the bot manually."""
    user_id = update.effective_user.id
    await initiate_funnel(user_id, context)


async def track_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers when someone requests to join the main channel."""
    user_id = update.chat_join_request.from_user.id
    await initiate_funnel(user_id, context)


async def check_vip_status_day_1(context: ContextTypes.DEFAULT_TYPE):
    """Triggers 24 hours after entry. Offers 30% off URL button, then schedules Day 2."""
    job = context.job
    user_id = job.data  

    try:
        member = await context.bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            keyboard = [
              [InlineKeyboardButton("⚡ 30% DISCOUNT", url=DISCOUNT_LINK)],
              [InlineKeyboardButton("H+ 🌶️ Previews", url=ACCESS_LINK)]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_photo(
                chat_id=user_id,
                photo=PHOTO_30_DISCOUNT,
                caption="We noticed you haven't joined the VIP channel yet. Don't miss out! \nHere is a special discount (Expires in 24h)",
                reply_markup=reply_markup
            )
            
        # Schedule Day 2 Check (Runs 24 hours after Day 1 check)
        context.job_queue.run_once(
            check_vip_status_day_2,
            when=TWENTY_FOUR_HOURS,
            data=user_id,
            name=f"day2_{user_id}",
            job_kwargs={"misfire_grace_time": None}
        )
        logging.info(f"Day 1 processed for {user_id}. Day 2 step scheduled.")
    except Exception as e:
        logging.error(f"Failed to execute Day 1 check for {user_id}: {e}")


async def check_vip_status_day_2(context: ContextTypes.DEFAULT_TYPE):
    """Triggers 24 hours after Day 1 (48h total). Offers 50% off URL button, then schedules Day 3."""
    job = context.job
    user_id = job.data

    try:
        member = await context.bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            keyboard = [
                [InlineKeyboardButton("🔥 50% DISCOUNT", url=DISCOUNT_50_LINK)],
                [InlineKeyboardButton("H+ 🌶️ Previews", url=ACCESS_LINK)]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await context.bot.send_photo(
                chat_id=user_id,
                photo=PHOTO_50_DISCOUNT,
                caption="🚨 LAST CHANCE! \nWe've dropped the price to an ultimate 50% OFF for you!\n(Expires in 24h)",
                reply_markup=reply_markup
            )
            
        # Schedule Day 3 Check (Runs 24 hours after Day 2 check)
        context.job_queue.run_once(
            check_vip_status_day_3,
            when=TWENTY_FOUR_HOURS,
            data=user_id,
            name=f"day3_{user_id}",
            job_kwargs={"misfire_grace_time": None}
        )
        logging.info(f"Day 2 processed for {user_id}. Day 3 step scheduled.")
    except Exception as e:
        logging.error(f"Error executing Day 2 check for {user_id}: {e}")


async def check_vip_status_day_3(context: ContextTypes.DEFAULT_TYPE):
    """Triggers 24 hours after Day 2 (72h total). Sends the final Free Access locker."""
    job = context.job
    user_id = job.data

    try:
        member = await context.bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            await context.bot.send_photo(
                chat_id=user_id,
                photo=PHOTO_FREE_ACCESS,
                caption=f"""
We Are Giving Away Free Access To <a href='{ACCESS_LINK}'>H+ 🌶️</a> !
        
[6/10] Left

Get added to the channel in 30 seconds ❤️

⬇ Register on dating site with email (no need to use personal one) 

rebrand.ly/hplus-unlock-access

After completion click on 👉 /checkcompletion""",
               parse_mode="HTML"
            )
        
            logging.info(f"Delivered Day 3 absolute free access lock to user {user_id}")
            
        # Clean up user state after the funnel concludes
        context.application.user_data.get(user_id, {}).pop("funnel_active", None)

    except Exception as e:
        logging.error(f"Error executing Day 3 check for {user_id}: {e}")


async def check_completion_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers when the user clicks the /checkcompletion text command."""
    user_id = update.effective_user.id
    status_msg = await update.message.reply_text("🔄 Verifying registration completion... please wait.")
    await asyncio.sleep(2)
    
    try:
        await context.bot.delete_message(chat_id=user_id, message_id=status_msg.message_id)
    except Exception:
        pass  
        
    await update.message.reply_text("Please complete the offer first or try again.")


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(ChatJoinRequestHandler(track_join_request))
    app.add_handler(CommandHandler("checkcompletion", check_completion_handler))

    logging.info("Bot logic is running with automatic 24h URL buttons...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
