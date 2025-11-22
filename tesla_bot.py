import logging
from telegram import Update, constants
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
import google.generativeai as genai
import os
import PIL.Image
from flask import Flask
import threading

# --- AYARLAR ---
GEMINI_API_KEY = "AIzaSyCkdFU6te2YVkHIfTKRixqgBVVo6DQ30ak"
TELEGRAM_TOKEN = "8374245198:AAHgl00eR82Byu-fxlNlhpnk13lk-suaISc"
DATA_FILE = "tesla_full_data.txt"
HEDEF_TOPIC_ID = 262036 

# --- RENDER İÇİN YAŞAM DESTEK ÜNİTESİ (BOT ÖLMESİN DİYE) ---
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot Calisiyor!"

def run_flask():
    # Render'ın verdiği portu dinle
    app.run(host='0.0.0.0', port=int(os.environ.get("PORT", 8080)))

def keep_alive():
    t = threading.Thread(target=run_flask)
    t.daemon = True
    t.start()

# --- GEMINI KURULUMU ---
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.0-flash') 
uploaded_manual = None

def upload_to_gemini():
    global uploaded_manual
    print(f"📤 Kılavuz yükleniyor...")
    try:
        if not os.path.exists(DATA_FILE): return False
        uploaded_manual = genai.upload_file(path=DATA_FILE, display_name="Tesla Manual")
        import time
        while uploaded_manual.state.name == "PROCESSING":
            time.sleep(2)
            uploaded_manual = genai.get_file(uploaded_manual.name)
        if uploaded_manual.state.name == "FAILED": return False
        print(f"✅ Kılavuz Hazır!")
        return True
    except: return False

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or update.message.message_thread_id != HEDEF_TOPIC_ID: return
    if not uploaded_manual: await update.message.reply_text("Hata: Kılavuz yok."); return

    prompt = [
        uploaded_manual, 
        "Sen Tesla uzmanısın. Sadece kılavuza göre cevap ver. Eylem sorularında YouTube linki ver.", 
        update.message.text
    ]
    try:
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, message_thread_id=HEDEF_TOPIC_ID, action=constants.ChatAction.TYPING)
        response = model.generate_content(prompt)
        await update.message.reply_text(response.text, disable_web_page_preview=True)
    except: pass

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or update.message.message_thread_id != HEDEF_TOPIC_ID: return
    try:
        photo_file = await update.message.photo[-1].get_file()
        await photo_file.download_to_drive("gelen_foto.jpg")
        img = PIL.Image.open("gelen_foto.jpg")
        prompt = [uploaded_manual, img, "Fotoğrafı yorumla.", update.message.caption or "Bu nedir?"]
        await context.bot.send_chat_action(chat_id=update.effective_chat.id, message_thread_id=HEDEF_TOPIC_ID, action=constants.ChatAction.TYPING)
        response = model.generate_content(prompt)
        await update.message.reply_text(response.text)
    except: pass

if __name__ == '__main__':
    print("🤖 BULUT BOT BAŞLATILIYOR...")
    keep_alive() # Sunucuyu ayakta tutan komut
    if upload_to_gemini():
        app_bot = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
        app_bot.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_text))
        app_bot.add_handler(MessageHandler(filters.PHOTO, handle_photo))
        print("Bot AKTİF!")
        app_bot.run_polling()
    else: print("Başlatılamadı.")