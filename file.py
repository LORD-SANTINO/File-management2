import os
import json
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler

# Folder to save uploaded files
UPLOAD_FOLDER = "uploaded_files"
USER_DATA_FILE = "users.json"

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

def load_users():
    if not os.path.exists(USER_DATA_FILE):
        return set()
    with open(USER_DATA_FILE, "r") as f:
        return set(json.load(f))

def save_users(user_ids):
    with open(USER_DATA_FILE, "w") as f:
        json.dump(list(user_ids), f)

def load_user_data():
    if not os.path.exists(USER_DATA_FILE):
        return {}
    with open(USER_DATA_FILE, "r") as f:
        return json.load(f)  # Returns a dict {user_id: last_active_timestamp}

def save_user_data(data):
    with open(USER_DATA_FILE, "w") as f:
        json.dump(data, f)

def get_monthly_active_users():
    data = load_user_data()
    now = int(time.time())
    month_ago = now - (30 * 24 * 3600)
    monthly_users = [uid for uid, ts in data.items() if ts >= month_ago]
    return len(monthly_users)
        
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await track_user(update)
    await update.message.reply_text("Welcome! Send me any file, and I'll save it for you.\n"
                                    "Use /list to view saved files.\n"
                                    "Use /download to resend your file.\n"
                                    "CREATED BY @daxhr. Do not🚫 Pirate🫤."
                                   )

async def save_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await track_user(update)
    file = None
    filename = None

    if update.message.document:
        file = update.message.document
        filename = file.file_name
    elif update.message.photo:
        file = update.message.photo[-1]
        if update.message.caption:
            # Use caption as filename, add jpg extension
            filename = update.message.caption.strip() + ".jpg"
        else:
            await update.message.reply_text(
                "Please send the photo with the desired filename as the caption."
            )
            return

    if not file or not filename:
        await update.message.reply_text("Please send a supported file with a valid name.")
        return

    # Sanitize filename to remove problematic characters
    filename = filename.replace(" ", "_")

    file_id = file.file_id
    new_file = await context.bot.get_file(file_id)

    file_path = os.path.join(UPLOAD_FOLDER, filename)
    await new_file.download_to_drive(file_path)

    await update.message.reply_text(f"File saved as {filename}")

async def track_user(update: Update):
    user_id = str(update.message.from_user.id)
    data = load_user_data()
    data[user_id] = int(time.time())
    save_user_data(data)

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total_users = len(load_user_data())
    monthly_users = get_monthly_active_users()
    await update.message.reply_text(
        f"Total users: {total_users}\nMonthly active users: {monthly_users}"
               )

async def download_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /download filename")
        return
    filename = context.args[0]
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(file_path):
        await update.message.reply_text("File not found.")
        return
    with open(file_path, "rb") as f:
        await update.message.reply_document(f)

async def list_files(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    files = os.listdir(UPLOAD_FOLDER)
    if not files:
        await update.message.reply_text("No files saved yet.")
    else:
        file_list = "\n".join(f"{i+1}. {filename}" for i, filename in enumerate(files))
        await update.message.reply_text(f"Saved files:\n{file_list}")

async def deleteall(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    keyboard = [
        [
            InlineKeyboardButton("Yes", callback_data="confirm_delete_all"),
            InlineKeyboardButton("No", callback_data="cancel_delete_all")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "Are you sure you want to delete *all* your files? Click an option below to proceed.",
        reply_markup=reply_markup,
        parse_mode="Markdown"
    )

# Callback handler for button presses
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_delete_all":
        # Delete all files
        for filename in os.listdir(UPLOAD_FOLDER):
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.isfile(file_path):
                os.remove(file_path)
        await query.edit_message_text("All files erased from existence😈")

    elif query.data == "cancel_delete_all":
        await query.edit_message_text("File deletion cancelled.")

# Store filename temporarily for confirmation in user_data
async def delete_file(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args:
        await update.message.reply_text("Usage: /delete filename")
        return

    filename = context.args[0]
    file_path = os.path.join(UPLOAD_FOLDER, filename)

    if not os.path.exists(file_path):
        await update.message.reply_text(f"File '{filename}' not found.")
        return

    # Save filename in context.user_data for callback access
    context.user_data['delete_file'] = filename  

    keyboard = [
        [
            InlineKeyboardButton("Yes", callback_data="confirm_delete_file"),
            InlineKeyboardButton("No", callback_data="cancel_delete_file")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        f"Are you sure you want to delete the file '{filename}'? Click an option below to proceed.", 
        reply_markup=reply_markup
    )

# Callback query handler for delete confirmation
async def bbutton_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_delete_file":
        filename = context.user_data.get('delete_file')

        if filename:
            file_path = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.exists(file_path):
                os.remove(file_path)
                await query.edit_message_text(f"File '{filename}' deleted successfully.")
            else:
                await query.edit_message_text(f"File '{filename}' not found.")
            context.user_data.pop('delete_file', None)
        else:
            await query.edit_message_text("No file to delete.")
            
    elif query.data == "cancel_delete_file":
        context.user_data.pop('delete_file', None)
        await query.edit_message_text("File deletion cancelled.")     

def main():
    TOKEN = "8475885816:AAF2-plGqR-9mz62FiiqUBTpq1chcMrHEJY"
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("list", list_files))
    app.add_handler(CommandHandler("download", download_file))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("deleteall", deleteall))
    app.add_handler(CommandHandler("delete", delete_file))
    
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(CallbackQueryHandler(bbutton_handler))
            

    app.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, save_file))

    print("Bot started...")
    app.run_polling()

if __name__ == "__main__":
    main()
