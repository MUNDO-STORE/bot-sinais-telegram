import asyncio
import random
from datetime import datetime
from telegram import Bot
from telegram.constants import ParseMode

# ============================================================
TOKEN = "8942957335:AAELPDQFkLpsCtqgdga0I6fRbvAC8ibOvI4"
CHAT_ID = "-4828696480"

ATIVOS = [
    "EUR/USD", "GBP/USD", "USD/JPY",
    "AUD/USD", "USD/CAD", "EUR/GBP",
    "NZD/USD", "USD/CHF", "EUR/JPY",
    "GBP/JPY", "EUR/USD (OTC)", "GBP/USD (OTC)",
]

# Intervalo entre sinais em minutos
INTERVALO_MINUTOS = 5
# ============================================================

def gerar_sinal():
    ativo = random.choice(ATIVOS)
    direcao = random.choice(["CALL", "PUT"])
    expiracao = random.choice(["M1", "M5"])
    return ativo, direcao, expiracao

def formatar_aviso(ativo, direcao, expiracao, hora):
    emoji_dir = "🟢" if direcao == "CALL" else "🔴"
    seta = "📈" if direcao == "CALL" else "📉"
    return (
        f"⚡️ *SINAL SE APROXIMANDO!* ⚡️\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"🕐 *ENTRADA EM 1 MINUTO!*\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 *Ativo:* `{ativo}`\n"
        f"⏰ *Horário:* `{hora}`\n"
        f"⏳ *Expiração:* `{expiracao}`\n"
        f"{emoji_dir} *Direção:* `{direcao}` {seta}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"⚠️ _Prepare-se! Entre exatamente no horário!_\n"
        f"💰 *Boa sorte! Boa entrada!* 🚀"
    )

def formatar_entrada(ativo, direcao, expiracao, hora):
    emoji_dir = "🟢" if direcao == "CALL" else "🔴"
    seta = "📈" if direcao == "CALL" else "📉"
    return (
        f"🚨 *HORA DE ENTRAR AGORA!* 🚨\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"📌 *Ativo:* `{ativo}`\n"
        f"⏰ *Horário:* `{hora}`\n"
        f"⏳ *Expiração:* `{expiracao}`\n"
        f"{emoji_dir} *Direção:* `{direcao}` {seta}\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"💥 *ENTRA AGORA!* Não perca! 💥"
    )

async def loop_sinais():
    bot = Bot(token=TOKEN)
    print("✅ Bot iniciado! Enviando sinais 24h a cada 5 minutos...")
    print("   Pressione CTRL+C para parar.\n")

    # Aguarda o próximo múltiplo de 5 minutos para sincronizar
    agora = datetime.now()
    segundos_espera = (INTERVALO_MINUTOS * 60) - (agora.minute % INTERVALO_MINUTOS) * 60 - agora.second
    if segundos_espera < 60:
        segundos_espera += INTERVALO_MINUTOS * 60
    
    # Envia primeiro sinal imediatamente como teste
    ativo, direcao, expiracao = gerar_sinal()
    agora = datetime.now()
    hora_entrada = agora.strftime("%H:%M")
    
    print(f"📤 Enviando sinal de teste agora: {ativo} {direcao} {expiracao}")
    await bot.send_message(
        chat_id=CHAT_ID,
        text=formatar_aviso(ativo, direcao, expiracao, hora_entrada),
        parse_mode=ParseMode.MARKDOWN
    )
    
    await asyncio.sleep(60)
    
    await bot.send_message(
        chat_id=CHAT_ID,
        text=formatar_entrada(ativo, direcao, expiracao, hora_entrada),
        parse_mode=ParseMode.MARKDOWN
    )
    print(f"✅ Sinal de teste enviado com sucesso!")
    print(f"⏳ Próximo sinal em {segundos_espera - 60}s...\n")
    
    await asyncio.sleep(max(segundos_espera - 60, 10))

    # Loop principal — sinais a cada 5 minutos para sempre
    while True:
        ativo, direcao, expiracao = gerar_sinal()
        agora = datetime.now()
        hora_entrada = agora.strftime("%H:%M")

        # Envia aviso (1 minuto antes)
        await bot.send_message(
            chat_id=CHAT_ID,
            text=formatar_aviso(ativo, direcao, expiracao, hora_entrada),
            parse_mode=ParseMode.MARKDOWN
        )
        print(f"📤 Aviso enviado: {ativo} {direcao} {expiracao} às {hora_entrada}")

        # Espera 1 minuto
        await asyncio.sleep(60)

        # Envia confirmação de entrada
        await bot.send_message(
            chat_id=CHAT_ID,
            text=formatar_entrada(ativo, direcao, expiracao, hora_entrada),
            parse_mode=ParseMode.MARKDOWN
        )
        print(f"🚨 Entrada enviada!")

        # Espera o restante dos 5 minutos (4 minutos)
        await asyncio.sleep((INTERVALO_MINUTOS - 1) * 60)

if __name__ == "__main__":
    asyncio.run(loop_sinais())
