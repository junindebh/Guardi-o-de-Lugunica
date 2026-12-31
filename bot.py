import asyncio
import os
import sys
import threading
import time
import traceback
from typing import Optional, Union

import aiohttp
import discord
from aiohttp import web
from discord import app_commands
from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URI = os.getenv("MONGO_URI")
_mongo_client: Optional[AsyncIOMotorClient] = None


def obter_mongo_client() -> Optional[AsyncIOMotorClient]:
    """Inicializa o cliente do MongoDB dentro do event loop ativo."""
    global _mongo_client
    if _mongo_client is None and MONGO_URI:
        _mongo_client = AsyncIOMotorClient(
            MONGO_URI,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=5000,
            socketTimeoutMS=10000,
        )
    return _mongo_client


def obter_colecao_jogadores():
    cliente = obter_mongo_client()
    if cliente is None:
        raise RuntimeError("Variável MONGO_URI não configurada.")
    return cliente["lugunica_rpg"]["jogadores"]


async def buscar_jogador(colecao, alvo_id: Union[int, str]):
    jogador = await colecao.find_one({"_id": alvo_id})
    if jogador is None and isinstance(alvo_id, int):
        jogador = await colecao.find_one({"_id": str(alvo_id)})
    return jogador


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
    """Botões de abas com custom_id persistente tratado em on_interaction (não expira)."""

    def __init__(
        self,
        jogador: dict,
        autor_id: int,
        aba_atual: str = "geral",
        alvo_id: Optional[Union[int, str]] = None,
    ):
        super().__init__(timeout=60)
        self.jogador = jogador
        self.autor_id = autor_id
        self.aba_atual = aba_atual
        self.alvo_id = alvo_id if alvo_id is not None else jogador.get("_id", autor_id)

        abas = [
            ("Geral", "geral"),
            ("Inventário", "inventario"),
            ("Coliseu", "coliseu"),
        ]
        for rotulo, chave in abas:
            estilo = (
                discord.ButtonStyle.primary
                if chave == self.aba_atual
                else discord.ButtonStyle.secondary
            )
            self.add_item(
                discord.ui.Button(
                    label=rotulo,
                    style=estilo,
                    custom_id=f"perfil_aba:{chave}:{self.alvo_id}:{self.autor_id}",
                )
            )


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
        resultado = await asyncio.wait_for(
            self.colecao.delete_one({"_id": self.alvo_id}),
            timeout=6.0,
        )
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

        await interaction.response.defer()
        self._desabilitar_botoes()
        await interaction.edit_original_response(content="Reset cancelado.", view=self)


@app_commands.command(
    name="ping",
    description="Verifica se o bot e o banco de dados estão online",
)
async def ping_command(interaction: discord.Interaction):
    await interaction.response.defer()
    latencia_ms = round(interaction.client.latency * 1000)

    cliente = obter_mongo_client()
    if cliente is None:
        status_db = "❌ Variável MONGO_URI não configurada"
    else:
        try:
            await asyncio.wait_for(cliente.admin.command("ping"), timeout=4.0)
            status_db = "✅ Conectado ao MongoDB"
        except Exception as erro:
            print(f"Erro no ping do MongoDB: {erro}", flush=True)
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
    await interaction.response.defer()

    alvo = usuario or interaction.user
    if obter_mongo_client() is None:
        await interaction.followup.send(
            "Banco de dados não configurado no momento.",
            ephemeral=True,
        )
        return

    colecao = obter_colecao_jogadores()
    jogador = await asyncio.wait_for(buscar_jogador(colecao, alvo.id), timeout=6.0)
    if not jogador:
        await interaction.followup.send(
            f"Nenhum perfil encontrado para {alvo.mention}.",
            ephemeral=True,
        )
        return

    embed = montar_perfil_embed(jogador, "geral")
    view = PerfilView(jogador, interaction.user.id, "geral", alvo_id=alvo.id)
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
    await interaction.response.defer(ephemeral=True)

    if obter_mongo_client() is None:
        await interaction.followup.send(
            "Banco de dados não configurado no momento.",
            ephemeral=True,
        )
        return

    colecao = obter_colecao_jogadores()
    existe = await asyncio.wait_for(
        colecao.find_one({"_id": usuario.id}, projection={"_id": 1, "nome": 1}),
        timeout=6.0,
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
        self.web_runner: Optional[web.AppRunner] = None
        self.mongo_client = obter_mongo_client()
        self._keepalive_task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._ultimo_batimento = time.monotonic()
        self._watchdog_ativo = True

    async def iniciar_servidor_web(self):
        if self.web_runner is not None:
            return
        app = web.Application()
        app.router.add_get("/", handle_health)
        app.router.add_get("/health", handle_health)
        app.router.add_get("/healthz", handle_health)
        self.web_runner = web.AppRunner(app)
        await self.web_runner.setup()
        porta = int(os.getenv("PORT", "10000"))
        site = web.TCPSite(self.web_runner, "0.0.0.0", porta)
        await site.start()
        print(f"Servidor web ativo na porta {porta}", flush=True)

    def _iniciar_watchdog(self):
        def _monitorar():
            while self._watchdog_ativo:
                time.sleep(10)
                if not self._watchdog_ativo:
                    break
                atraso = time.monotonic() - self._ultimo_batimento
                if atraso > 60:
                    print(
                        f"[WATCHDOG] Event loop travado por {atraso:.1f}s! Reiniciando processo...",
                        flush=True,
                    )
                    frames = sys._current_frames()
                    main_frame = frames.get(threading.main_thread().ident)
                    if main_frame is not None:
                        print("".join(traceback.format_stack(main_frame)), flush=True)
                    os._exit(1)

        t = threading.Thread(target=_monitorar, name="loop-watchdog", daemon=True)
        t.start()

    async def _loop_batimento(self):
        while not self.is_closed():
            self._ultimo_batimento = time.monotonic()
            await asyncio.sleep(5)

    async def _loop_keepalive(self):
        await self.wait_until_ready()
        url_base = os.getenv(
            "RENDER_EXTERNAL_URL",
            "https://guardiao-de-lugunica.onrender.com",
        ).rstrip("/")
        url_health = f"{url_base}/health"
        timeout = aiohttp.ClientTimeout(total=10)

        while not self.is_closed():
            await asyncio.sleep(600)
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.get(url_health) as resp:
                        await resp.read()
            except Exception:
                pass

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

    async def on_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ):
        causa = getattr(error, "original", error)
        nome_cmd = getattr(interaction.command, "name", "desconhecido")
        print(
            f"[ERRO COMANDO] /{nome_cmd} por {interaction.user} ({interaction.user.id}): {causa}",
            flush=True,
        )
        traceback.print_exception(type(causa), causa, causa.__traceback__)

        if isinstance(error, app_commands.MissingPermissions):
            texto = "❌ Você não tem permissão para usar este comando."
        elif isinstance(error, app_commands.CommandOnCooldown):
            texto = f"⏳ Aguarde `{error.retry_after:.1f}s` para usar este comando novamente."
        else:
            texto = f"⚠️ Ocorreu um erro ao executar `/{nome_cmd}`: `{type(causa).__name__}: {causa}`"

        try:
            if not interaction.response.is_done():
                await interaction.response.send_message(texto, ephemeral=True)
            else:
                await interaction.followup.send(texto, ephemeral=True)
        except Exception as erro_envio:
            print(f"Falha ao responder erro da interação: {erro_envio}", flush=True)

    async def on_interaction(self, interaction: discord.Interaction):
        if interaction.type != discord.InteractionType.component:
            return

        dados = interaction.data or {}
        custom_id = str(dados.get("custom_id") or "")
        if not custom_id.startswith("perfil_aba:"):
            return

        partes = custom_id.split(":")
        if len(partes) != 4:
            return

        _, aba, alvo_str, autor_str = partes
        try:
            autor_id = int(autor_str)
        except ValueError:
            return

        if interaction.user.id != autor_id:
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    "Apenas quem abriu o perfil pode trocar de aba.",
                    ephemeral=True,
                )
            return

        try:
            if not interaction.response.is_done():
                await interaction.response.defer()

            try:
                alvo_id: Union[int, str] = int(alvo_str)
            except ValueError:
                alvo_id = alvo_str

            colecao = obter_colecao_jogadores()
            jogador = await asyncio.wait_for(
                buscar_jogador(colecao, alvo_id),
                timeout=6.0,
            )
            if not jogador:
                await interaction.followup.send(
                    "Perfil não encontrado no banco de dados.",
                    ephemeral=True,
                )
                return

            embed = montar_perfil_embed(jogador, aba)
            view = PerfilView(jogador, autor_id, aba, alvo_id=alvo_id)
            await interaction.edit_original_response(embed=embed, view=view)
        except Exception as erro:
            print(f"Erro ao trocar aba do perfil: {erro}", flush=True)
            traceback.print_exc()

    async def setup_hook(self):
        await self.iniciar_servidor_web()
        self._ultimo_batimento = time.monotonic()
        self._heartbeat_task = asyncio.create_task(self._loop_batimento())
        self._keepalive_task = asyncio.create_task(self._loop_keepalive())
        self._iniciar_watchdog()

        self.tree.on_error = self.on_app_command_error

        await self.carregar_extensoes()

        for nome_cmd, cmd_obj in (
            ("ping", ping_command),
            ("perfil", perfil_command),
            ("resetar", resetar_command),
        ):
            if self.tree.get_command(nome_cmd) is not None:
                self.tree.remove_command(nome_cmd)
            self.tree.add_command(cmd_obj)

        try:
            sincronizados = await self.tree.sync()
            print(f"{len(sincronizados)} comando(s) sincronizado(s).", flush=True)
        except Exception as erro:
            print(f"Erro ao sincronizar comandos: {erro}", flush=True)

    async def on_ready(self):
        print(f"Bot conectado como {self.user} (ID: {self.user.id})", flush=True)

    async def close(self):
        self._watchdog_ativo = False
        for tarefa in (self._heartbeat_task, self._keepalive_task):
            if tarefa is not None:
                tarefa.cancel()
        if self.web_runner is not None:
            await self.web_runner.cleanup()
            self.web_runner = None
        await super().close()


async def main():
    discord.utils.setup_logging()
    token = os.getenv("DISCORD_TOKEN") or os.getenv("TOKEN")
    if not token:
        raise ValueError(
            "Token não encontrado. Verifique a variável de ambiente DISCORD_TOKEN no Render."
        )

    bot = GuardiaoBot()
    await bot.iniciar_servidor_web()

    async with bot:
        await bot.start(token, reconnect=True)


if __name__ == "__main__":
    asyncio.run(main())
