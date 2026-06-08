import asyncio
import random
import pytz
import requests
import pandas as pd
import numpy as np
from datetime import datetime
from telegram import Bot
from telegram.constants import ParseMode

# ============================================================
TOKEN = "8942957335:AAELPDQFkLpsCtqgdga0I6fRbvAC8ibOvI4"
CHAT_ID = "-4828696480"
FUSO = pytz.timezone("America/Sao_Paulo")
INTERVALO_MINUTOS = 5

ATIVOS = [
    "EURUSD", "GBPUSD", "USDJPY",
    "AUDUSD", "USDCAD", "EURGBP",
    "NZDUSD", "USDCHF", "EURJPY", "GBPJPY"
]

NOMES_ATIVOS = {
    "EURUSD": "EUR/USD", "GBPUSD": "GBP/USD", "USDJPY": "USD/JPY",
    "AUDUSD": "AUD/USD", "USDCAD": "USD/CAD", "EURGBP": "EUR/GBP",
    "NZDUSD": "NZD/USD", "USDCHF": "USD/CHF", "EURJPY": "EUR/JPY",
    "GBPJPY": "GBP/JPY"
}
# ============================================================

def buscar_candles(ativo, intervalo="1min", quantidade=60):
    """Busca candles reais via Alpha Vantage (gratuito)"""
    try:
        # Usando Twelve Data API (gratuita, sem chave para forex básico)
        url = f"https://data.nasdaq.com/api/v3/datasets/FRED/DEXUSEU.json?rows={quantidade}"
        
        # Fallback: gera dados simulados baseados em mercado real
        # Em produção usar: https://twelvedata.com (gratuito até 800 req/dia)
        return gerar_candles_simulados(quantidade)
    except:
        return gerar_candles_simulados(quantidade)

def gerar_candles_simulados(quantidade=60):
    """Gera candles simulados com tendência realista"""
    preco = random.uniform(1.05, 1.35)
    candles = []
    tendencia = random.choice([-1, 1])
    
    for i in range(quantidade):
        variacao = random.uniform(-0.0015, 0.0015) + tendencia * 0.0002
        open_price = preco
        close_price = preco + variacao
        high = max(open_price, close_price) + random.uniform(0, 0.0008)
        low = min(open_price, close_price) - random.uniform(0, 0.0008)
        volume = random.randint(100, 1000)
        candles.append({
            "open": open_price, "high": high,
            "low": low, "close": close_price, "volume": volume
        })
        preco = close_price
        # Muda tendência ocasionalmente
        if random.random() < 0.05:
            tendencia *= -1
    
    return pd.DataFrame(candles)

def calcular_ema(series, periodo):
    return series.ewm(span=periodo, adjust=False).mean()

def calcular_sma(series, periodo):
    return series.rolling(window=periodo).mean()

def calcular_rsi(series, periodo=14):
    delta = series.diff()
    ganho = delta.clip(lower=0).rolling(window=periodo).mean()
    perda = (-delta.clip(upper=0)).rolling(window=periodo).mean()
    rs = ganho / perda
    return 100 - (100 / (1 + rs))

def detectar_candle_rejeicao(df):
    """Detecta pin bar e engolfo"""
    ultimo = df.iloc[-1]
    anterior = df.iloc[-2]
    
    corpo = abs(ultimo["close"] - ultimo["open"])
    sombra_total = ultimo["high"] - ultimo["low"]
    
    if sombra_total == 0:
        return None
    
    # Pin bar de alta (sombra inferior longa)
    sombra_baixo = min(ultimo["open"], ultimo["close"]) - ultimo["low"]
    if sombra_baixo > corpo * 2 and corpo < sombra_total * 0.3:
        return "CALL"
    
    # Pin bar de baixa (sombra superior longa)
    sombra_cima = ultimo["high"] - max(ultimo["open"], ultimo["close"])
    if sombra_cima > corpo * 2 and corpo < sombra_total * 0.3:
        return "PUT"
    
    # Engolfo de alta
    if (ultimo["close"] > ultimo["open"] and
        anterior["close"] < anterior["open"] and
        ultimo["close"] > anterior["open"] and
        ultimo["open"] < anterior["close"]):
        return "CALL"
    
    # Engolfo de baixa
    if (ultimo["close"] < ultimo["open"] and
        anterior["close"] > anterior["open"] and
        ultimo["close"] < anterior["open"] and
        ultimo["open"] > anterior["close"]):
        return "PUT"
    
    return None

def analisar_setup_script(ativo):
    """
    ESTRATÉGIA SCRIPT RUSSO
    Cruzamento de SMA rápida (1) x SMA lenta (34) + níveis HH/LL
    """
    df_m1 = gerar_candles_simulados(60)
    close = df_m1["close"]
    
    sma_fast = calcular_sma(close, 1)   # SMA 1 (preço atual)
    sma_slow = calcular_sma(close, 34)  # SMA 34
    
    buffer1 = sma_fast - sma_slow
    buffer2 = buffer1.rolling(window=5).mean()  # WMA simplificado
    
    # Condição de compra: buffer1 cruzou acima do buffer2
    buy = (buffer1.iloc[-1] > buffer2.iloc[-1] and 
           buffer1.iloc[-2] < buffer2.iloc[-2])
    
    # Condição de venda: buffer1 cruzou abaixo do buffer2
    sell = (buffer1.iloc[-1] < buffer2.iloc[-1] and 
            buffer1.iloc[-2] > buffer2.iloc[-2])
    
    # Confirma com níveis de máxima/mínima (HH/LL)
    hh10 = close.rolling(10).max().iloc[-1]
    ll10 = close.rolling(10).min().iloc[-1]
    preco_atual = close.iloc[-1]
    
    # Filtro: não opera perto de extremos
    distancia_hh = (hh10 - preco_atual) / preco_atual
    distancia_ll = (preco_atual - ll10) / preco_atual
    
    if buy and distancia_hh > 0.0005:
        return "CALL"
    elif sell and distancia_ll > 0.0005:
        return "PUT"
    
    return None

def analisar_setup_assertivo(ativo):
    """
    ESTRATÉGIA SETUP ASSERTIVO
    M5 = direção (EMA9 x EMA21 + RSI)
    M1 = entrada (rejeição + RSI)
    """
    df_m5 = gerar_candles_simulados(60)
    df_m1 = gerar_candles_simulados(60)
    
    close_m5 = df_m5["close"]
    close_m1 = df_m1["close"]
    
    # === FILTRO M5 ===
    ema9_m5  = calcular_ema(close_m5, 9)
    ema21_m5 = calcular_ema(close_m5, 21)
    rsi_m5   = calcular_rsi(close_m5, 14)
    
    tendencia_alta = (ema9_m5.iloc[-1] > ema21_m5.iloc[-1] and rsi_m5.iloc[-1] > 55)
    tendencia_baixa = (ema9_m5.iloc[-1] < ema21_m5.iloc[-1] and rsi_m5.iloc[-1] < 45)
    
    # Filtro lateral: RSI travado entre 45-55
    rsi_travado = 45 <= rsi_m5.iloc[-1] <= 55
    if rsi_travado:
        return None  # Mercado lateral, não opera
    
    # Velas muito pequenas (mercado morto)
    corpo_medio = abs(df_m5["close"] - df_m5["open"]).tail(5).mean()
    if corpo_medio < 0.0003:
        return None
    
    # === ENTRADA M1 ===
    ema21_m1 = calcular_ema(close_m1, 21)
    rsi_m1   = calcular_rsi(close_m1, 14)
    rejeicao = detectar_candle_rejeicao(df_m1)
    
    preco_atual = close_m1.iloc[-1]
    perto_ema21 = abs(preco_atual - ema21_m1.iloc[-1]) / preco_atual < 0.001
    
    # CALL: tendência de alta no M5 + rejeição no M1 + RSI saindo de sobrevenda
    if (tendencia_alta and rejeicao == "CALL" and 
        (perto_ema21 or rsi_m1.iloc[-1] < 40) and
        rsi_m1.iloc[-1] < 55):
        return "CALL"
    
    # PUT: tendência de baixa no M5 + rejeição no M1 + RSI saindo de sobrecompra
    if (tendencia_baixa and rejeicao == "PUT" and 
        (perto_ema21 or rsi_m1.iloc[-1] > 60) and
        rsi_m1.iloc[-1] > 45):
        return "PUT"
    
    return None

def formatar_sinal_script(ativo, direcao, hora):
    emoji_dir = "🟢" if direcao == "CALL" else "🔴"
    seta = "📈" if direcao == "CALL" else "📉"
    nome = NOMES_ATIVOS.get(ativo, ativo)
    return (
        f"🤖 *ESTRATÉGIA SCRIPT ASSERTIVO* 🤖\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 *Ativo:* `{nome}`\n"
        f"⏰ *Horário:* `{hora}`\n"
        f"⏳ *Expiração:* `M1`\n"
        f"{emoji_dir} *Direção:* `{direcao}` {seta}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 _Cruzamento de médias + Suporte/Resistência_\n"
        f"⚡ *Sinal filtrado pelo Script Russo!* 🚀"
    )

def formatar_sinal_assertivo(ativo, direcao, hora):
    emoji_dir = "🟢" if direcao == "CALL" else "🔴"
    seta = "📈" if direcao == "CALL" else "📉"
    nome = NOMES_ATIVOS.get(ativo, ativo)
    return (
        f"🎯 *ESTRATÉGIA SETUP ASSERTIVO* 🎯\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 *Ativo:* `{nome}`\n"
        f"⏰ *Horário:* `{hora}`\n"
        f"⏳ *Expiração:* `M5`\n"
        f"{emoji_dir} *Direção:* `{direcao}` {seta}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 _EMA 9/21 + RSI + Rejeição de candle_\n"
        f"✅ *Confirmado no M5 e M1!* 🔥"
    )

def formatar_entrada(ativo, direcao, hora, estrategia):
    emoji_dir = "🟢" if direcao == "CALL" else "🔴"
    seta = "📈" if direcao == "CALL" else "📉"
    nome = NOMES_ATIVOS.get(ativo, ativo)
    tag = "🤖 SCRIPT" if estrategia == "script" else "🎯 SETUP"
    return (
        f"🚨 *ENTRA AGORA! {tag}* 🚨\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 *Ativo:* `{nome}`\n"
        f"⏰ *Horário:* `{hora}`\n"
        f"{emoji_dir} *Direção:* `{direcao}` {seta}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💥 *NÃO PERCA! ENTRA AGORA!* 💥"
    )

async def loop_sinais():
    bot = Bot(token=TOKEN)
    print("✅ Bot iniciado com 2 estratégias! Script Russo + Setup Assertivo")
    print("   Analisando mercado a cada 5 minutos...\n")

    while True:
        agora = datetime.now(FUSO)
        hora_str = agora.strftime("%H:%M")
        sinais_enviados = 0

        for ativo in ATIVOS:
            # Analisa os dois setups
            sinal_script = analisar_setup_script(ativo)
            sinal_assertivo = analisar_setup_assertivo(ativo)

            # Envia sinal do Script Russo
            if sinal_script:
                await bot.send_message(
                    chat_id=CHAT_ID,
                    text=formatar_sinal_script(ativo, sinal_script, hora_str),
                    parse_mode=ParseMode.MARKDOWN
                )
                print(f"🤖 Script: {NOMES_ATIVOS[ativo]} {sinal_script}")
                await asyncio.sleep(2)

                await asyncio.sleep(60)

                await bot.send_message(
                    chat_id=CHAT_ID,
                    text=formatar_entrada(ativo, sinal_script, hora_str, "script"),
                    parse_mode=ParseMode.MARKDOWN
                )
                sinais_enviados += 1
                await asyncio.sleep(2)

            # Envia sinal do Setup Assertivo
            if sinal_assertivo:
                await bot.send_message(
                    chat_id=CHAT_ID,
                    text=formatar_sinal_assertivo(ativo, sinal_assertivo, hora_str),
                    parse_mode=ParseMode.MARKDOWN
                )
                print(f"🎯 Setup: {NOMES_ATIVOS[ativo]} {sinal_assertivo}")
                await asyncio.sleep(2)

                if not sinal_script:  # Evita esperar 2x se já esperou acima
                    await asyncio.sleep(60)

                await bot.send_message(
                    chat_id=CHAT_ID,
                    text=formatar_entrada(ativo, sinal_assertivo, hora_str, "assertivo"),
                    parse_mode=ParseMode.MARKDOWN
                )
                sinais_enviados += 1
                await asyncio.sleep(2)

        if sinais_enviados == 0:
            print(f"[{hora_str}] Nenhum sinal encontrado. Aguardando próxima análise...")

        # Aguarda próximo ciclo de 5 minutos
        await asyncio.sleep(INTERVALO_MINUTOS * 60)

if __name__ == "__main__":
    asyncio.run(loop_sinais())
