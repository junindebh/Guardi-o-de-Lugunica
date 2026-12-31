import os
import discord
from discord import app_commands
from discord.ext import commands
from aiohttp import web
from motor.motor_asyncio import AsyncIOMotorClient

from perfil_e_reset import registrar_comandos, montar_perfil_embed, PerfilView

MONGO_URI = os.getenv("MONGO_URI")
mongo_client = (
    AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    if MONGO_URI
    else None
)


class LugunicaBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        super().__init__(command_prefix="!", intents=intents)
        self.mongo_client = mongo_client

    async def setup_hook(self):
        registrar_comandos(
            self.tree,
            lambda interaction: self.mongo_client["lugunica_rpg"]["jogadores"],
        )
        guild_id = os.getenv("GUILD_ID")
        if guild_id:
            guild = discord.Object(id=int(guild_id))
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
        else:
            await self.tree.sync()


bot = LugunicaBot()


@bot.event
async def on_ready():
    print(f"Bot conectado como {bot.user} (ID: {bot.user.id})")


@bot.tree.command(name="perfil", description="Mostra o perfil de um jogador em abas.")
@app_commands.describe(usuario="Jogador para consultar (opcional)")
async def perfil(interaction: discord.Interaction, usuario: discord.Member | None = None):
    alvo = usuario or interaction.user
    if not bot.mongo_client:
        await interaction.response.send_message(
            "Banco de dados não configurado no momento.", ephemeral=True
        )
        return

    colecao = bot.mongo_client["lugunica_rpg"]["jogadores"]
    jogador = await colecao.find_one({"_id": alvo.id})
    if not jogador:
        await interaction.response.send_message(
            f"Nenhum perfil encontrado para {alvo.mention}.", ephemeral=True
        )
        return

    embed = montar_perfil_embed(jogador, "geral")
    view = PerfilView(jogador, interaction.user.id, "geral")
    await interaction.response.send_message(embed=embed, view=view)


async def iniciar_servidor_web():
    app = web.Application()

    async def health(request):
        return web.Response(text="OK")

    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", "10000"))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
    if not token:
        raise RuntimeError("Token do Discord não encontrado nas variáveis de ambiente.")
    await iniciar_servidor_web()
    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
