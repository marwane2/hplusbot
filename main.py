import os
import logging
import asyncio
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    ChatJoinRequestHandler,
    CallbackQueryHandler,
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
DISCOUNT_LINK = os.environ.get("DISCOUNT_LINK", "https://www.hijabiplus.com/join?d=30")
DISCOUNT_50_LINK = os.environ.get("DISCOUNT_50_LINK", "https://www.hijabiplus.com/join?d=50")
NEW_GROUP_LINK = os.environ.get("NEW_GROUP_LINK", "https://t.me/+example_new_group")
ALT_GROUP_LINK = os.environ.get("ALT_GROUP_LINK", "https://t.me/+example_alt_group")

# --- PHOTO CONFIGURATION ---
PHOTO_30_DISCOUNT = os.environ.get("PHOTO_30_DISCOUNT", "https://64.media.tumblr.com/22524185cc9209bb029e6cde1a848eb4/81bad4d1c439aeb0-10/s500x750/e626504bdfa3156dfcc2594ec5dba972201a5d89.jpg")
PHOTO_50_DISCOUNT = os.environ.get("PHOTO_50_DISCOUNT", "https://64.media.tumblr.com/608d5796856f7bc1bdc3e45ce04954b3/36509c215920b5d4-f1/s500x750/269fef62cc5ac9460ffb2b62eaa22b3812d96fb4.jpg")
PHOTO_FREE_ACCESS = os.environ.get("PHOTO_FREE_ACCESS", "https://64.media.tumblr.com/499507883dfc3845c5ba3e5d803e7d95/a86dae9afb80d4dd-d5/s500x750/34a8cad10b882f8dac851eed1ab352e0b7845a51.jpg")

# --- TIMING CONFIGURATION ---
WAIT_TIME = 2400  # Seconds to check after they get preview link
FORTY_MINUTES = 2400  # 40 minutes in seconds for real production funnel
# ----------------------------


async def initiate_funnel(bot, job_queue, user_id: int):
    """Sends the preview link directly and schedules the first background check."""
    try:
        await bot.send_message(
            chat_id=user_id,
            text=f"Join H+ Previews:\n{ACCESS_LINK}\n\nKeep this chat so you don't miss out on new links!"
        )
        
        job_queue.run_once(
            check_vip_status_step_1, 
            when=WAIT_TIME, 
            data=user_id, 
            name=f"check1_{user_id}",
            job_kwargs={"misfire_grace_time": None}
        )
        logging.info(f"Funnel initiated directly for user {user_id}")
    except Exception as e:
        logging.error(f"Could not send message to user {user_id}: {e}")


async def start_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers the funnel immediately when a user starts the bot manually."""
    user_id = update.effective_user.id
    await initiate_funnel(context.bot, context.job_queue, user_id)


async def track_join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers when someone requests to join the main channel."""
    user_id = update.chat_join_request.from_user.id
    await initiate_funnel(context.bot, context.job_queue, user_id)


async def handle_funnel_clicks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Processes the discount inline button clicks securely without overlapping jobs."""
    query = update.callback_query
    await query.answer()
    data = query.data
    user_id = int(data.split("_")[3])

    try:
        if data.startswith("claim_discount_30_"):
            await query.edit_message_caption(caption=f"⚡ Your 30% DISCOUNT link :\n{DISCOUNT_LINK}\n (Expires in 40 min)")
            
            try:
                for old_job in context.job_queue.jobs():
                    if old_job.name and f"30_{user_id}" in old_job.name:
                        old_job.schedule_removal()
            except Exception as je:
                logging.warning(f"Non-fatal cleanup skip for 30% job: {je}")

            context.job_queue.run_once(
                check_vip_status_after_30, 
                when=FORTY_MINUTES, 
                data=user_id, 
                name=f"click_after_30_{user_id}_{int(time.time())}",
                job_kwargs={"misfire_grace_time": None}
            )
            logging.info(f"User {user_id} clicked 30% offer. Started 40-minute timer for 50% fallback.")

        elif data.startswith("claim_discount_50_"):
            await query.edit_message_caption(caption=f"🔥 Your 50% DISCOUNT link :\n{DISCOUNT_50_LINK} \n (Expires in 40 min)")
            
            try:
                for old_job in context.job_queue.jobs():
                    if old_job.name and f"50_{user_id}" in old_job.name:
                        old_job.schedule_removal()
            except Exception as je:
                logging.warning(f"Non-fatal cleanup skip for 50% job: {je}")

            context.job_queue.run_once(
                check_vip_status_after_50, 
                when=FORTY_MINUTES, 
                data=user_id, 
                name=f"click_after_50_{user_id}_{int(time.time())}",
                job_kwargs={"misfire_grace_time": None}
            )
            logging.info(f"User {user_id} clicked 50% offer. Started 40-minute timer for Free Access fallback.")
            
    except Exception as e:
        logging.error(f"Error executing callback button logic for user {user_id}: {e}")


async def check_vip_status_step_1(context: ContextTypes.DEFAULT_TYPE):
    """First checkpoint after initial link delivery."""
    job = context.job
    user_id = job.data  

    try:
        member = await context.bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            keyboard = [[InlineKeyboardButton("⚡ 30% DISCOUNT", callback_data=f"claim_discount_30_{user_id}")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await context.bot.send_photo(
                chat_id=user_id,
                photo=PHOTO_30_DISCOUNT,
                caption="We noticed you haven't joined the VIP channel yet. Don't miss out! Here is a special discount :",
                reply_markup=reply_markup
            )
    except Exception as e:
        logging.error(f"Failed to execute verification step 1 for {user_id}: {e}")


async def check_vip_status_after_30(context: ContextTypes.DEFAULT_TYPE):
    """Triggers 40 minutes after the 30% button click. Offers 50% off if they haven't joined."""
    job = context.job
    user_id = job.data

    try:
        member = await context.bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            keyboard = [[InlineKeyboardButton("🔥 50% DISCOUNT", callback_data=f"claim_discount_50_{user_id}")]]
            reply_markup = InlineKeyboardMarkup(keyboard)

            await context.bot.send_photo(
                chat_id=user_id,
                photo=PHOTO_50_DISCOUNT,
                caption="🚨 LAST CHANCE! \n We've dropped the price to an ultimate 50% OFF for the next 40 minutes only!",
                reply_markup=reply_markup
            )
            logging.info(f"Delivered 50% off fallback option to user {user_id}")
    except Exception as e:
        logging.error(f"Error checking status after 30% delay for {user_id}: {e}")


async def check_vip_status_after_50(context: ContextTypes.DEFAULT_TYPE):
    """Triggers 40 minutes after the 50% button click. Drops the ultimate free access offer."""
    job = context.job
    user_id = job.data

    try:
        member = await context.bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            await send_free_access_lock(context.bot, user_id)
            logging.info(f"Delivered ultimate free access lock to user {user_id}")
    except Exception as e:
        logging.error(f"Error checking status after 50% delay for {user_id}: {e}")


async def send_free_access_lock(bot, user_id: int):
    """Helper framework to dispatch the final task locker uniformly."""
    try:
        member = await bot.get_chat_member(chat_id=VIP_CHANNEL_ID, user_id=user_id)
        is_vip = member.status in ["member", "administrator", "creator"]

        if not is_vip:
            await bot.send_photo(
                chat_id=user_id,
                photo=PHOTO_FREE_ACCESS,
                caption=f"""
We Are Giving Away Free Access To 10 People!
        
[6/10] Left

Get added to the channel in 30 seconds ❤️

⬇ Register on dating site with email (no need to use personal one) 

rebrand.ly/hplus-unlock-access

After completion click on 👉 /checkcompletion""",
            )
    except Exception as e:
        logging.error(f"Error sending free access message panel: {e}")


async def check_completion_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Triggers when the user clicks the /checkcompletion text command."""
    user_id = update.effective_user.id
    
    status_msg = await update.message.reply_text("🔄 Verifying registration completion... please wait.")
    await asyncio.sleep(2)
    
    try:
        await context.bot.delete_message(chat_id=user_id, message_id=status_msg.message_id)
    except Exception:
        pass  
        
    await update.message.reply_text(
        "Please complete the offer first or try again."
    )


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    # Handlers
    app.add_handler(CommandHandler("start", start_handler))
    app.add_handler(ChatJoinRequestHandler(track_join_request))
    app.add_handler(CallbackQueryHandler(handle_funnel_clicks))
    app.add_handler(CommandHandler("checkcompletion", check_completion_handler))

    logging.info("Bot logic is running...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)


if __name__ == "__main__":
    main()
