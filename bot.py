import os
import discord
from discord import app_commands
from discord.ext import commands
from aiohttp import web
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.getenv("MONGO_URI")
mongo_client = (
    AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    if MONGO_URI
    else None
)


async def handle_health(request: web.Request) -> web.Response:
    return web.Response(text="Bot online!")


@app_commands.command(
    name="ping",
    description="Verifica se o bot e o banco de dados estão online",
)
async def ping_command(interaction: discord.Interaction):
    await interaction.response.defer()
    latencia_ms = round(interaction.client.latency * 1000)

    if mongo_client is None:
        status_db = "❌ Variável MONGO_URI não configurada"
    else:
        try:
            await mongo_client.admin.command("ping")
            status_db = "✅ Conectado ao MongoDB"
        except Exception:
            status_db = "⚠️ Bloqueado ou indisponível (libere o IP 0.0.0.0/0 no MongoDB Atlas)"

    await interaction.followup.send(
        f"🏓 **Pong!** Latência: `{latencia_ms}ms`\n"
        f"🗄️ **Banco de Dados:** {status_db}"
    )


class GuardiaoBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.presences = True
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self.web_runner = None

    async def iniciar_servidor_web(self):
        app = web.Application()
        app.router.add_get("/", handle_health)
        app.router.add_get("/health", handle_health)
        self.web_runner = web.AppRunner(app)
        await self.web_runner.setup()
        porta = int(os.getenv("PORT", 10000))
        site = web.TCPSite(self.web_runner, "0.0.0.0", porta)
        await site.start()
        print(f"Servidor web ativo na porta {porta}")

    async def carregar_extensoes(self):
        carregados = set()

        if os.path.isdir("cogs"):
            for arquivo in sorted(os.listdir("cogs")):
                if arquivo.endswith(".py") and not arquivo.startswith("_"):
                    nome = arquivo[:-3]
                    try:
                        await self.load_extension(f"cogs.{nome}")
                        carregados.add(nome)
                        print(f"Cog carregado: cogs.{nome}")
                    except Exception as erro:
                        print(f"Erro ao carregar cogs.{nome}: {erro}")

        for arquivo in sorted(os.listdir(".")):
            if (
                arquivo.endswith(".py")
                and arquivo not in ("bot.py", "database.py")
                and not arquivo.startswith("_")
            ):
                nome = arquivo[:-3]
                if nome in carregados:
                    continue
                try:
                    await self.load_extension(nome)
                    carregados.add(nome)
                    print(f"Cog carregado da raiz: {nome}")
                except commands.NoEntryPointError:
                    pass
                except Exception as erro:
                    print(f"Erro ao carregar {nome}: {erro}")

    async def setup_hook(self):
        await self.iniciar_servidor_web()
        await self.carregar_extensoes()

        if self.tree.get_command("ping") is None:
            self.tree.add_command(ping_command)

        sincronizados = await self.tree.sync()
        print(f"{len(sincronizados)} comando(s) sincronizado(s).")

    async def on_ready(self):
        print(f"Bot conectado como {self.user} (ID: {self.user.id})")


if __name__ == "__main__":
    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise ValueError(
            "Token não encontrado. Verifique a variável de ambiente DISCORD_TOKEN no Render."
        )

    bot = GuardiaoBot()
    bot.run(token)
