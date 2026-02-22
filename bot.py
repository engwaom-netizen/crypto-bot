import requests
import time
import ccxt
import datetime
from threading import Thread
from http.server import HTTPServer, BaseHTTPRequestHandler

# --- 1. سيرفر وهمي لإبقاء البوت حياً على Render (مهم جداً) ---
class SimpleHTTPRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'Trading Bot is Alive and Running!')

def run_web_server():
    # بورت 10000 هو الافتراضي في Render
    server = HTTPServer(('0.0.0.0', 10000), SimpleHTTPRequestHandler)
    print("Web Server Started on port 10000")
    server.serve_forever()

# تشغيل السيرفر في خلفية البوت
Thread(target=run_web_server, daemon=True).start()

# --- 2. إعدادات البوت وتليجرام ---
TOKEN = "8290000874:AAE5Iuk-vcEt13M4H2sxXadVXy3VplyJYec"
CHAT_ID = "6810478440"

def send_telegram(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        data = {"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}
        requests.post(url, data=data, timeout=10)
    except Exception as e:
        print(f"Error sending to Telegram: {e}")

# --- 3. الدوال الحسابية للمؤشرات ---
def calc_rsi(closes, period=14):
    if len(closes) < period + 1: return 50
    gains, losses = [], []
    for i in range(1, len(closes)):
        diff = closes[i] - closes[i-1]
        gains.append(max(diff, 0))
        losses.append(abs(min(diff, 0)))
    avg_gain = sum(gains[-period:]) / period
    avg_loss = sum(losses[-period:]) / period
    if avg_loss == 0: return 100
    rs = avg_gain / avg_loss
    return 100 - (100 / (1 + rs))

def calc_ma(closes, period=50):
    if len(closes) < period: return closes[-1]
    return sum(closes[-period:]) / period

def calc_adx(highs, lows, closes, period=14):
    if len(closes) < period + 1: return 0, 0
    tr, plus_dm, minus_dm = [], [], []
    for i in range(1, len(closes)):
        tr.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
        up_move = highs[i] - highs[i-1]
        down_move = lows[i-1] - lows[i]
        plus_dm.append(up_move if up_move > down_move and up_move > 0 else 0)
        minus_dm.append(down_move if down_move > up_move and down_move > 0 else 0)
    atr = sum(tr[-period:]) / period
    if atr == 0: return 0, 0
    plus_di = 100 * (sum(plus_dm[-period:]) / atr)
    minus_di = 100 * (sum(minus_dm[-period:]) / atr)
    denom = plus_di + minus_di
    dx = abs(plus_di - minus_di) / denom * 100 if denom != 0 else 0
    return dx, atr

# --- 4. إعدادات المنصة ---
exchange = ccxt.binance()
symbols = {
    "BTC/USDT": "1h",
    "ETH/USDT": "1h",
    "XRP/USDT": "1h",
    "BNB/USDT": "1h"
}
RR = 2.0

send_telegram("🚀 **تم تشغيل البوت بالنسخة الكاملة على Render!**")

# --- 5. حلقة التداول الرئيسية ---
while True:
    found_signals = 0
    for symbol, tf in symbols.items():
        try:
            # جلب البيانات
            candles = exchange.fetch_ohlcv(symbol, timeframe=tf, limit=100)
            if len(candles) < 50: continue

            closes = [c[4] for c in candles]
            highs  = [c[2] for c in candles]
            lows   = [c[3] for c in candles]
            opens  = [c[1] for c in candles]

            # حساب المؤشرات
            rsi = calc_rsi(closes)
            ma  = calc_ma(closes)
            adx, atr = calc_adx(highs, lows, closes)

            last_close, last_open = closes[-1], opens[-1]
            prev_close, prev_open = closes[-2], opens[-2]
            
            # تحليل الشموع
            body = abs(last_close - last_open)
            candle_range = highs[-1] - lows[-1]
            
            hammer = (candle_range > 2.5 * body) and (last_close > last_open) and ((last_close - lows[-1]) > (0.5 * candle_range))
            shooting_star = (candle_range > 2.5 * body) and (last_close < last_open) and ((highs[-1] - last_close) > (0.5 * candle_range))
            engulfing_bull = (prev_close < prev_open) and (last_close > prev_open)
            engulfing_bear = (prev_close > prev_open) and (last_close < prev_open)

            # منطق الدخول (شراء)
            if adx > 20 and last_close > ma and (hammer or engulfing_bull) and rsi <= 45:
                msg = (f"🟢 **إشارة شراء: {symbol}**\n"
                       f"💰 السعر: {last_close}\n"
                       f"🎯 الهدف: {last_close + (atr*RR):.4f}\n"
                       f"🛑 الوقف: {last_close - atr:.4f}")
                send_telegram(msg)
                found_signals += 1

            # منطق الدخول (بيع)
            elif adx > 20 and last_close < ma and (shooting_star or engulfing_bear) and rsi >= 55:
                msg = (f"🔴 **إشارة بيع: {symbol}**\n"
                       f"💰 السعر: {last_close}\n"
                       f"🎯 الهدف: {last_close - (atr*RR):.4f}\n"
                       f"🛑 الوقف: {last_close + atr:.4f}")
                send_telegram(msg)
                found_signals += 1

        except Exception as e:
            print(f"Error checking {symbol}: {e}")

    # رسالة نبض كل 10 دقائق للتأكد أن البوت شغال في السيرفر
    send_telegram(f"📡 **تحديث الحالة**\nالوقت: `{datetime.datetime.now().strftime('%H:%M:%S')}`\nالبوت يعمل بنجاح.")
    
    # انتظار 10 دقائق قبل الفحص التالي (مناسب لفريم الساعة وللمجانية)
    time.sleep(600)
