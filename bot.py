import os
import discord
from discord.ext import commands
from aiohttp import web

# Defina os intents necessários (ative os 3 no Portal do Discord > aba Bot)
intents = discord.Intents.default()
intents.presences = True
intents.members = True
intents.message_content = True


async def handle_health(request):
    return web.Response(text="Bot online!")


async def start_webserver():
    app = web.Application()
    app.router.add_get("/", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    print(f"Servidor web ativo na porta {port}")


class MeuBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)

    async def setup_hook(self):
        await start_webserver()
        synced = await self.tree.sync()
        print(f"Comandos de barra sincronizados: {len(synced)}")

    async def on_ready(self):
        print(f"Bot conectado como {self.user}")


bot = MeuBot()


@bot.tree.command(name="ping", description="Verifica se o bot está online")
async def ping(interaction: discord.Interaction):
    latencia = round(bot.latency * 1000)
    await interaction.response.send_message(f"Pong! Latência: {latencia}ms")


token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
if not token:
    raise ValueError("Token não encontrado. Verifique a variável de ambiente no Render.")

bot.run(token)
