import requests
import time
import ccxt
import datetime

# إعدادات التليجرام
TOKEN = "8290000874:AAE5Iuk-vcEt13M4H2sxXadVXy3VplyJYec"
CHAT_ID = "6810478440"

def send_telegram(msg):
    try:
        url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
        data = {"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}
        r = requests.post(url, data=data, timeout=10)
        return r.json()
    except Exception as e:
        print(f"❌ خطأ في إرسال تليجرام: {e}")

# دالة حساب RSI بشكل آمن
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

# دالة حساب المتوسط المتحرك
def calc_ma(closes, period=50):
    if len(closes) < period: return closes[-1]
    return sum(closes[-period:]) / period

# دالة حساب ADX و ATR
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

# الإعدادات العامة
exchange = ccxt.binance()
symbols = {
    "BTC/USDT": "1h",
    "ETH/USDT": "1h",
    "XRP/USDT": "1h",
    "LTC/USDT": "1h",
    "BNB/USDT": "1h"
}
RR = 2.0

send_telegram("🚀 **تشغيل البوت...** سيتم إرسال تحديث كل دورة فحص.")

while True:
    print(f"\n--- بدء دورة فحص جديدة: {datetime.datetime.now()} ---")
    
    found_signals = 0 # لحساب عدد الإشارات المكتشفة في هذه الدورة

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

            # منطق الدخول
            if adx > 20 and last_close > ma and (hammer or engulfing_bull) and rsi <= 45:
                msg = f"🟢 **شراء: {symbol}** | السعر: {last_close}"
                send_telegram(msg)
                found_signals += 1

            elif adx > 20 and last_close < ma and (shooting_star or engulfing_bear) and rsi >= 55:
                msg = f"🔴 **بيع: {symbol}** | السعر: {last_close}"
                send_telegram(msg)
                found_signals += 1

        except Exception as e:
            print(f"❌ خطأ في {symbol}: {e}")

    # --- التعديل الأهم: رسالة النبض الفورية ---
    status_msg = f"📡 **فحص مكتمل**\nالوقت: `{datetime.datetime.now().strftime('%H:%M:%S')}`\nالإشارات المكتشفة: {found_signals}"
    send_telegram(status_msg)
    
    print(f"✅ انتهت الدورة. انتظار 60 ثانية...")
    time.sleep(60) # يمكنك تقليلها لـ 30 ثانية إذا أردت سرعة أكبر
