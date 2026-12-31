import os
import asyncio
import discord
from discord.ext import commands
from aiohttp import web

# Defina os intents necessários (ative-os também no Discord Developer Portal)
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
        self.loop.create_task(self.status_loop())

    async def status_loop(self):
        await self.wait_until_ready()
        while not self.is_closed():
            await self.change_presence(
                activity=discord.Game(name="Aventura em Lugunica")
            )
            await asyncio.sleep(60)

    async def on_ready(self):
        print(f"Logado como {self.user}")


bot = MeuBot()


@bot.command()
async def ping(ctx):
    await ctx.send(f"Pong! {round(bot.latency * 1000)}ms")


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise ValueError("A variável de ambiente DISCORD_TOKEN não foi definida.")
    bot.run(token)
