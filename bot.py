import os
import html
import logging
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("bot")

# ============================================================
# Health server (Render/Railway need an open port)
# ============================================================
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers()
        self.wfile.write(b"Fancy Text Bot alive.")
    def do_HEAD(self):
        self.send_response(200); self.send_header("Content-Type", "text/plain"); self.end_headers()
    def log_message(self, format, *args):
        return

def run_health_server():
    port = int(os.environ.get("PORT", 10000))
    HTTPServer(("0.0.0.0", port), HealthHandler).serve_forever()

# ============================================================
# Font style maps
# ============================================================
def _m(u, l, d=None, special=None):
    m = {}
    for i in range(26):
        m[chr(65 + i)] = chr(u + i)
        m[chr(97 + i)] = chr(l + i)
    if d:
        for i in range(10):
            m[chr(48 + i)] = chr(d + i)
    if special:
        m.update(special)
    return m

def _apply(t, m):
    return "".join(m.get(c, c) for c in t)

BOLD          = _m(0x1D400, 0x1D41A, 0x1D7CE)
ITALIC        = _m(0x1D434, 0x1D44E, special={"h": "ℎ"})
BOLD_ITALIC   = _m(0x1D468, 0x1D482)
SCRIPT        = _m(0x1D49C, 0x1D4B6, special={
    "B":"ℬ","E":"ℰ","F":"ℱ","H":"ℋ","I":"ℐ","L":"ℒ","M":"ℳ","R":"ℛ",
    "e":"ℯ","g":"ℊ","o":"ℴ"})
BOLD_SCRIPT   = _m(0x1D4D0, 0x1D4EA)
FRAKTUR       = _m(0x1D504, 0x1D51E, special={"C":"ℭ","H":"ℌ","I":"ℑ","R":"ℜ","Z":"ℨ"})
BOLD_FRAKTUR  = _m(0x1D56C, 0x1D586)
DOUBLE        = _m(0x1D538, 0x1D552, 0x1D7D8, special={
    "C":"ℂ","H":"ℍ","N":"ℕ","P":"ℙ","Q":"ℚ","R":"ℝ","Z":"ℤ"})
SANS          = _m(0x1D5A0, 0x1D5BA, 0x1D7E2)
SANS_BOLD     = _m(0x1D5D4, 0x1D5EE, 0x1D7EC)
SANS_ITALIC   = _m(0x1D608, 0x1D622)
MONO          = _m(0x1D670, 0x1D68A, 0x1D7F6)
FULLWIDTH     = _m(0xFF21, 0xFF41, 0xFF10)

CIRCLED = _m(0x24B6, 0x24D0)
CIRCLED["0"] = "⓪"
for _i in range(1, 10):
    CIRCLED[str(_i)] = chr(0x2460 + (_i - 1))

SQUARED = {}
for _i in range(26):
    SQUARED[chr(65 + _i)] = chr(0x1F130 + _i)
    SQUARED[chr(97 + _i)] = chr(0x1F130 + _i)

SMALLCAPS = {
    "a":"ᴀ","b":"ʙ","c":"ᴄ","d":"ᴅ","e":"ᴇ","f":"ꜰ","g":"ɢ","h":"ʜ","i":"ɪ",
    "j":"ᴊ","k":"ᴋ","l":"ʟ","m":"ᴍ","n":"ɴ","o":"ᴏ","p":"ᴘ","q":"ǫ","r":"ʀ",
    "s":"ꜱ","t":"ᴛ","u":"ᴜ","v":"ᴠ","w":"ᴡ","x":"x","y":"ʏ","z":"ᴢ"}
for _c in list(SMALLCAPS.keys()):
    SMALLCAPS[_c.upper()] = SMALLCAPS[_c]

FLIP = {
    "a":"ɐ","b":"q","c":"ɔ","d":"p","e":"ǝ","f":"ɟ","g":"ƃ","h":"ɥ","i":"ᴉ",
    "j":"ɾ","k":"ʞ","l":"l","m":"ɯ","n":"u","o":"o","p":"d","q":"b","r":"ɹ",
    "s":"s","t":"ʇ","u":"n","v":"ʌ","w":"ʍ","x":"x","y":"ʎ","z":"z",
    ".":"˙",",":"'","?":"¿","!":"¡","'":",","(":")",")":"(","&":"⅋"}

def flip_text(t):
    return "".join(reversed([FLIP.get(c, c) for c in t.lower()]))

def strike(t):
    return "".join(c + "\u0336" for c in t)

def underline(t):
    return "".join(c + "\u0332" for c in t)

STYLE_FUNCS = [
    lambda t: _apply(t, BOLD),
    lambda t: _apply(t, ITALIC),
    lambda t: _apply(t, BOLD_ITALIC),
    lambda t: _apply(t, SCRIPT),
    lambda t: _apply(t, BOLD_SCRIPT),
    lambda t: _apply(t, FRAKTUR),
    lambda t: _apply(t, BOLD_FRAKTUR),
    lambda t: _apply(t, DOUBLE),
    lambda t: _apply(t, SANS),
    lambda t: _apply(t, SANS_BOLD),
    lambda t: _apply(t, SANS_ITALIC),
    lambda t: _apply(t, MONO),
    lambda t: _apply(t, FULLWIDTH),
    lambda t: _apply(t, SMALLCAPS),
    lambda t: _apply(t, CIRCLED),
    lambda t: _apply(t, SQUARED),
    flip_text,
    strike,
    underline,
]

# ============================================================
# Handlers
# ============================================================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "✨ *Fancy Text Generator*\n\n"
        "Send me any text and I'll turn it into 19 stylish fonts you can use in your "
        "bio, username, captions and posts.\n\n"
        "Just type something below 👇",
        parse_mode="Markdown",
    )

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if not text:
        return
    if len(text) > 60:
        await update.message.reply_text("⚠️ A bit long — please send up to 60 characters.")
        return

    lines = []
    for f in STYLE_FUNCS:
        try:
            styled = f(text)
        except Exception:
            continue
        lines.append(f"<code>{html.escape(styled)}</code>")

    msg = "✨ <b>Tap any style to copy:</b>\n\n" + "\n".join(lines)
    await update.message.reply_text(msg, parse_mode="HTML")

# ============================================================
# Main
# ============================================================
def main():
    token = os.environ.get("BOT_TOKEN")
    if not token:
        log.critical("BOT_TOKEN env var missing!")
        return

    threading.Thread(target=run_health_server, daemon=True).start()

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    log.info("Fancy Text Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
