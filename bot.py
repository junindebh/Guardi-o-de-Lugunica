import asyncio
import os
from typing import Optional

import discord
from aiohttp import web
from discord import app_commands
from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.getenv("MONGO_URI")
mongo_client = (
    AsyncIOMotorClient(MONGO_URI, serverSelectionTimeoutMS=5000)
    if MONGO_URI
    else None
)


def obter_colecao_jogadores():
    if mongo_client is None:
        raise RuntimeError("Variável MONGO_URI não configurada.")
    return mongo_client["lugunica_rpg"]["jogadores"]


async def handle_health(request: web.Request) -> web.Response:
    return web.Response(text="Bot online!")


def truncar(texto: Optional[str], maximo: int = 950) -> str:
    if not texto:
        return "—"
    texto = str(texto)
    return texto if len(texto) <= maximo else f"{texto[: maximo - 3]}..."


def montar_perfil_embed(jogador: dict, aba: str = "geral") -> discord.Embed:
    nome = jogador.get("nome") or "Jogador"
    nivel = jogador.get("nivel", 1)
    embed = discord.Embed(
        title=f"{nome} • Nv. {nivel}",
        color=discord.Color.blurple(),
    )

    if aba == "geral":
        pg = jogador.get("pontos_gastos") or {}
        companheiros = jogador.get("companheiros") or []
        ativo_uid = jogador.get("companheiro_ativo_uid")
        comp_ativo = next((c for c in companheiros if c.get("uid") == ativo_uid), None)

        embed.description = "\n".join(
            [
                f"**XP:** {jogador.get('xp', 0)} • **Moedas:** {jogador.get('moedas', 0)} • **Mortes:** {jogador.get('mortes', 0)}",
                f"**Raça/Elemento:** {jogador.get('raca') or '—'} / {jogador.get('elemento') or '—'}",
                f"**Magia / Passiva:** {jogador.get('magia_inicial') or '—'} / {jogador.get('passiva') or '—'}",
                f"**Alinhamento / Gênero:** {jogador.get('alinhamento') or '—'} / {jogador.get('genero') or '—'}",
            ]
        )

        embed.add_field(
            name="Status",
            value="\n".join(
                [
                    f"HP: {jogador.get('hp_atual', 0)}/{jogador.get('hp_max', 0)}",
                    f"Mana: {jogador.get('mana_atual', 0)}/{jogador.get('mana_max', 0)}",
                    f"Estamina: {jogador.get('estamina_atual', 0)}/{jogador.get('estamina_max', 0)}",
                    f"Miasma: {jogador.get('miasma', 0)}",
                ]
            ),
            inline=True,
        )

        embed.add_field(
            name="Atributos",
            value="\n".join(
                [
                    f"ATQ: {jogador.get('ataque', 0)} | DEF: {jogador.get('defesa', 0)}",
                    f"AGI: {jogador.get('agilidade', 0)} | ESP: {jogador.get('espirito', 0)}",
                    f"Livres: {jogador.get('pontos_livres', 0)}",
                    (
                        f"Gastos: VIT {pg.get('vitalidade', 0)}, ESP {pg.get('espirito', 0)}, "
                        f"ATQ {pg.get('ataque', 0)}, DEF {pg.get('defesa', 0)}, AGI {pg.get('agilidade', 0)}"
                    ),
                ]
            ),
            inline=True,
        )

        if comp_ativo:
            embed.add_field(
                name="Companheiro Ativo",
                value=f"{comp_ativo.get('especie_id')} (Nv. {comp_ativo.get('nivel', 1)}, {comp_ativo.get('xp', 0)} XP)",
                inline=False,
            )

        missao = jogador.get("missao_od") or {}
        if missao.get("titulo"):
            corpo = f"{missao.get('descricao', '')}\nProgresso: {missao.get('progresso', 0)}/{missao.get('meta', 1)}"
            embed.add_field(
                name=f"Missão: {truncar(missao.get('titulo'), 120)}",
                value=truncar(corpo, 900),
                inline=False,
            )

    elif aba == "inventario":
        inv = jogador.get("inventario") or {}
        itens = [
            f"• **{item}**: {qtd}"
            for item, qtd in inv.items()
            if (qtd or 0) > 0
        ]
        comps = [
            f"• {c.get('especie_id')} ({c.get('tipo')}) — Nv. {c.get('nivel', 1)}"
            for c in (jogador.get("companheiros") or [])
        ]

        embed.add_field(
            name="Inventário",
            value=truncar("\n".join(itens) if itens else "Sem itens no momento."),
            inline=False,
        )
        embed.add_field(
            name="Companheiros",
            value=truncar("\n".join(comps) if comps else "Nenhum."),
            inline=False,
        )

    elif aba == "coliseu":
        col = jogador.get("coliseu") or {}
        od = jogador.get("od_laguna") or {}
        prot = jogador.get("protecao_divina") or {}

        embed.add_field(
            name="Coliseu",
            value="\n".join(
                [
                    f"Glória: {col.get('gloria', 0)} | V/D: {col.get('vitorias', 0)}/{col.get('derrotas', 0)}",
                    f"Streak: {col.get('streak', 0)} (Melhor: {col.get('melhor_streak', 0)})",
                    f"X1: {col.get('vitorias_x1', 0)} | 2v2: {col.get('vitorias_2v2', 0)} | Arena: {col.get('vitorias_arena', 0)}",
                ]
            ),
            inline=False,
        )

        prot_txt = (
            f"Proteção: {prot.get('id')} (Nv. {prot.get('nivel', 1)})"
            if prot.get("id")
            else "Proteção: nenhuma"
        )
        embed.add_field(
            name="Bênçãos & Od Laguna",
            value="\n".join(
                [
                    prot_txt,
                    f"Od Laguna: {od.get('favores', 0)} favores, {od.get('provacoes_concluidas', 0)} provações",
                ]
            ),
            inline=False,
        )

    return embed


class PerfilView(discord.ui.View):
    def __init__(self, jogador: dict, autor_id: int, aba_atual: str = "geral"):
        super().__init__(timeout=600)
        self.jogador = jogador
        self.autor_id = autor_id
        self.aba_atual = aba_atual
        self._atualizar_estilos()

    def _atualizar_estilos(self):
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.style = (
                    discord.ButtonStyle.primary
                    if item.custom_id == self.aba_atual
                    else discord.ButtonStyle.secondary
                )

    async def _trocar_aba(self, interaction: discord.Interaction, aba: str):
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "Apenas quem abriu o perfil pode trocar de aba.",
                ephemeral=True,
            )
            return
        self.aba_atual = aba
        self._atualizar_estilos()
        embed = montar_perfil_embed(self.jogador, aba)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Geral", custom_id="geral")
    async def btn_geral(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._trocar_aba(interaction, "geral")

    @discord.ui.button(label="Inventário", custom_id="inventario")
    async def btn_inventario(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._trocar_aba(interaction, "inventario")

    @discord.ui.button(label="Coliseu", custom_id="coliseu")
    async def btn_coliseu(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._trocar_aba(interaction, "coliseu")


class ConfirmarResetView(discord.ui.View):
    def __init__(self, colecao_jogadores, alvo_id: int, autor_id: int):
        super().__init__(timeout=60)
        self.colecao = colecao_jogadores
        self.alvo_id = alvo_id
        self.autor_id = autor_id

    async def _verificar_autor(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "Apenas quem executou o comando pode confirmar.",
                ephemeral=True,
            )
            return False
        return True

    def _desabilitar_botoes(self):
        for item in self.children:
            if isinstance(item, discord.ui.Button):
                item.disabled = True

    @discord.ui.button(label="Confirmar reset", style=discord.ButtonStyle.danger)
    async def confirmar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._verificar_autor(interaction):
            return

        await interaction.response.defer()
        resultado = await self.colecao.delete_one({"_id": self.alvo_id})
        self._desabilitar_botoes()

        if resultado.deleted_count > 0:
            msg = f"Perfil de <@{self.alvo_id}> apagado. Ele pode refazer a ficha do zero."
        else:
            msg = f"Nenhum perfil encontrado para <@{self.alvo_id}>."

        await interaction.edit_original_response(content=msg, view=self)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.secondary)
    async def cancelar(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._verificar_autor(interaction):
            return

        self._desabilitar_botoes()
        await interaction.response.edit_message(content="Reset cancelado.", view=self)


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


@app_commands.command(
    name="perfil",
    description="Mostra o perfil de um jogador em abas.",
)
@app_commands.describe(usuario="Jogador para consultar (opcional)")
async def perfil_command(
    interaction: discord.Interaction,
    usuario: Optional[discord.Member] = None,
):
    alvo = usuario or interaction.user
    if mongo_client is None:
        await interaction.response.send_message(
            "Banco de dados não configurado no momento.",
            ephemeral=True,
        )
        return

    await interaction.response.defer()
    colecao = obter_colecao_jogadores()
    jogador = await colecao.find_one({"_id": alvo.id})
    if not jogador:
        await interaction.followup.send(
            f"Nenhum perfil encontrado para {alvo.mention}.",
            ephemeral=True,
        )
        return

    embed = montar_perfil_embed(jogador, "geral")
    view = PerfilView(jogador, interaction.user.id, "geral")
    await interaction.followup.send(embed=embed, view=view)


@app_commands.command(
    name="resetar",
    description="Apaga o perfil de um jogador para recriar do zero.",
)
@app_commands.describe(usuario="Jogador que terá o perfil resetado")
@app_commands.default_permissions(administrator=True)
async def resetar_command(
    interaction: discord.Interaction,
    usuario: discord.Member,
):
    if mongo_client is None:
        await interaction.response.send_message(
            "Banco de dados não configurado no momento.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(ephemeral=True)
    colecao = obter_colecao_jogadores()
    existe = await colecao.find_one(
        {"_id": usuario.id},
        projection={"_id": 1, "nome": 1},
    )
    if not existe:
        await interaction.followup.send(
            f"O jogador {usuario.mention} não tem perfil na coleção `jogadores`.",
            ephemeral=True,
        )
        return

    view = ConfirmarResetView(colecao, usuario.id, interaction.user.id)
    await interaction.followup.send(
        (
            f"⚠️ Tem certeza que queres apagar o perfil de **{existe.get('nome') or usuario.display_name}** "
            f"({usuario.mention})? Isso remove nível, itens, companheiros e progresso do culto."
        ),
        view=view,
        ephemeral=True,
    )


class GuardiaoBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.presences = True
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents)
        self.web_runner = None
        self.mongo_client = mongo_client

    async def iniciar_servidor_web(self):
        if self.web_runner is not None:
            return
        app = web.Application()
        app.router.add_get("/", handle_health)
        app.router.add_get("/health", handle_health)
        self.web_runner = web.AppRunner(app)
        await self.web_runner.setup()
        porta = int(os.getenv("PORT", "10000"))
        site = web.TCPSite(self.web_runner, "0.0.0.0", porta)
        await site.start()
        print(f"Servidor web ativo na porta {porta}", flush=True)

    async def carregar_extensoes(self):
        carregados = set()

        if os.path.isdir("cogs"):
            for arquivo in sorted(os.listdir("cogs")):
                if arquivo.endswith(".py") and not arquivo.startswith("_"):
                    nome = arquivo[:-3]
                    try:
                        await self.load_extension(f"cogs.{nome}")
                        carregados.add(nome)
                        print(f"Cog carregado: cogs.{nome}", flush=True)
                    except Exception as erro:
                        print(f"Erro ao carregar cogs.{nome}: {erro}", flush=True)

        ignorados = {"bot.py", "database.py", "perfil_e_reset.py"}
        for arquivo in sorted(os.listdir(".")):
            if (
                arquivo.endswith(".py")
                and arquivo not in ignorados
                and not arquivo.startswith(("_", "bot-", "bot_", "perfil_e_reset"))
            ):
                nome = arquivo[:-3]
                if nome in carregados:
                    continue
                try:
                    await self.load_extension(nome)
                    carregados.add(nome)
                    print(f"Cog carregado da raiz: {nome}", flush=True)
                except commands.NoEntryPointError:
                    pass
                except Exception as erro:
                    print(f"Erro ao carregar {nome}: {erro}", flush=True)

    async def setup_hook(self):
        await self.iniciar_servidor_web()
        await self.carregar_extensoes()

        if self.tree.get_command("ping") is None:
            self.tree.add_command(ping_command)

        if self.tree.get_command("perfil") is not None:
            self.tree.remove_command("perfil")
        self.tree.add_command(perfil_command)

        if self.tree.get_command("resetar") is not None:
            self.tree.remove_command("resetar")
        self.tree.add_command(resetar_command)

        try:
            sincronizados = await self.tree.sync()
            print(f"{len(sincronizados)} comando(s) sincronizado(s).", flush=True)
        except Exception as erro:
            print(f"Erro ao sincronizar comandos: {erro}", flush=True)

    async def on_ready(self):
        print(f"Bot conectado como {self.user} (ID: {self.user.id})", flush=True)


async def main():
    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
    if not token:
        raise ValueError(
            "Token não encontrado. Verifique a variável de ambiente DISCORD_TOKEN no Render."
        )

    bot = GuardiaoBot()
    await bot.iniciar_servidor_web()

    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
