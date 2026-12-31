import os
import discord
from discord import app_commands
from discord.ext import commands

try:
    from database import db
except ImportError:
    from motor.motor_asyncio import AsyncIOMotorClient

    mongo_uri = os.getenv("MONGO_URI")
    cliente_mongo = (
        AsyncIOMotorClient(mongo_uri, serverSelectionTimeoutMS=5000)
        if mongo_uri
        else None
    )
    db = cliente_mongo["lugunica_rpg"] if cliente_mongo is not None else None


class Perfil(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(
        name="perfil",
        description="Exibe sua ficha e seus status no Reino de Lugunica",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def perfil(self, interaction: discord.Interaction):
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique a variável `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return

        await interaction.response.defer()

        usuario_id = interaction.user.id

        try:
            jogador = await db.jogadores.find_one({"_id": usuario_id})
            if not jogador:
                jogador = {
                    "_id": usuario_id,
                    "nome": interaction.user.display_name,
                    "nivel": 1,
                    "xp": 0,
                    "hp_max": 100,
                    "hp_atual": 100,
                    "mana_max": 50,
                    "mana_atual": 50,
                    "moedas": 0,
                }
                await db.jogadores.insert_one(jogador)
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao conectar ao MongoDB: `{erro}`\n"
                "Verifique se o IP `0.0.0.0/0` está liberado em **Network Access** no MongoDB Atlas."
            )
            return

        embed = discord.Embed(
            title=f"📜 Perfil de {jogador['nome']}",
            color=discord.Color.blue(),
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.add_field(
            name="Rank/Nível",
            value=f"Nível {jogador['nivel']}",
            inline=True,
        )
        embed.add_field(
            name="XP",
            value=f"{jogador['xp']}",
            inline=True,
        )
        embed.add_field(
            name="Vitalidade (HP)",
            value=f"{jogador['hp_atual']}/{jogador['hp_max']}",
            inline=False,
        )
        embed.add_field(
            name="Mana",
            value=f"{jogador['mana_atual']}/{jogador['mana_max']}",
            inline=True,
        )
        embed.add_field(
            name="Moedas",
            value=f"{jogador['moedas']}",
            inline=True,
        )

        await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Perfil(bot))
