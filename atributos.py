import asyncio
import os
from typing import Dict, Optional

import discord
from discord import app_commands
from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

try:
    from database import db as _db_externo
except ImportError:
    _db_externo = None

_cliente_mongo: Optional[AsyncIOMotorClient] = None

PONTOS_POR_NIVEL = 4

ESPIRITO_BASE_RACA = {
    "humano": 12,
    "meio_elfo": 16,
    "oni": 9,
    "homem_fera": 10,
}

KIT_INICIAL_ITENS = {
    "appa": 3,
    "agua_espiritual": 2,
    "biscoito_viajante": 2,
    "pedra_magica": 0,
}


def obter_db():
    global _cliente_mongo
    if _db_externo is not None:
        return _db_externo
    mongo_uri = os.getenv("MONGO_URI")
    if not mongo_uri:
        return None
    if _cliente_mongo is None:
        _cliente_mongo = AsyncIOMotorClient(
            mongo_uri, serverSelectionTimeoutMS=5000
        )
    return _cliente_mongo["lugunica_rpg"]


def verificar_em_combate(user_id: int) -> bool:
    try:
        import combate
        return combate.usuario_em_combate(user_id)
    except Exception:
        return False


async def garantir_campos_rpg(db, jogador: dict) -> dict:
    """Atualiza fichas criadas no registro.py adicionando Estamina, Espírito, Pontos e Inventário."""
    sets = {}
    raca = jogador.get("raca", "humano")
    nivel = jogador.get("nivel", 1)

    if "estamina_max" not in jogador:
        sets["estamina_max"] = 50 + (nivel - 1) * 2
        sets["estamina_atual"] = sets["estamina_max"]
    elif "estamina_atual" not in jogador:
        sets["estamina_atual"] = jogador["estamina_max"]

    if "espirito" not in jogador:
        base_esp = ESPIRITO_BASE_RACA.get(raca, 12)
        sets["espirito"] = base_esp + (nivel - 1)

    if "pontos_livres" not in jogador:
        sets["pontos_livres"] = 0

    if "pontos_gastos" not in jogador:
        sets["pontos_gastos"] = {
            "vitalidade": 0,
            "espirito": 0,
            "ataque": 0,
            "defesa": 0,
            "agilidade": 0,
        }

    if "inventario" not in jogador:
        sets["inventario"] = dict(KIT_INICIAL_ITENS)

    if "mortes" not in jogador:
        sets["mortes"] = 0

    if "miasma" not in jogador:
        sets["miasma"] = 0

    if sets:
        await db.jogadores.update_one({"_id": jogador["_id"]}, {"$set": sets})
        jogador = {**jogador, **sets}

    return jogador


def calcular_previa_status(jogador: dict, alocados: Dict[str, int]) -> dict:
    v_pts = alocados.get("vitalidade", 0)
    e_pts = alocados.get("espirito", 0)
    a_pts = alocados.get("ataque", 0)
    d_pts = alocados.get("defesa", 0)
    g_pts = alocados.get("agilidade", 0)

    ganho_hp = v_pts * 12
    ganho_mana = e_pts * 8
    ganho_estamina = (v_pts * 2) + (g_pts * 4)
    ganho_espirito = e_pts * 2
    ganho_ataque = a_pts * 2
    ganho_defesa = d_pts * 2
    ganho_agilidade = g_pts * 2

    return {
        "ganho_hp": ganho_hp,
        "ganho_mana": ganho_mana,
        "ganho_estamina": ganho_estamina,
        "ganho_espirito": ganho_espirito,
        "ganho_ataque": ganho_ataque,
        "ganho_defesa": ganho_defesa,
        "ganho_agilidade": ganho_agilidade,
        "hp_max": jogador.get("hp_max", 100) + ganho_hp,
        "mana_max": jogador.get("mana_max", 50) + ganho_mana,
        "estamina_max": jogador.get("estamina_max", 50) + ganho_estamina,
        "espirito": jogador.get("espirito", 12) + ganho_espirito,
        "ataque": jogador.get("ataque", 10) + ganho_ataque,
        "defesa": jogador.get("defesa", 10) + ganho_defesa,
        "agilidade": jogador.get("agilidade", 10) + ganho_agilidade,
    }


def criar_embed_atributos(
    jogador: dict,
    usuario: discord.abc.User,
    alocados: Optional[Dict[str, int]] = None,
    passo: int = 1,
) -> discord.Embed:
    alocados = alocados or {
        "vitalidade": 0,
        "espirito": 0,
        "ataque": 0,
        "defesa": 0,
        "agilidade": 0,
    }
    total_alocado = sum(alocados.values())
    pontos_banco = jogador.get("pontos_livres", 0)
    pontos_restantes = max(0, pontos_banco - total_alocado)

    previa = calcular_previa_status(jogador, alocados)
    nivel = jogador.get("nivel", 1)
    xp = jogador.get("xp", 0)
    xp_prox = nivel * 100

    def fmt_bonus(valor_atual: int, ganho: int) -> str:
        if ganho > 0:
            return f"**{valor_atual + ganho}** `(+{ganho})`"
        return f"**{valor_atual}**"

    embed = discord.Embed(
        title=f"📈 Atributos de {jogador.get('nome', usuario.display_name)}",
        description=(
            f"🏅 **Nível {nivel}** (`{xp}/{xp_prox} XP`) • "
            f"✨ **Pontos Livres:** `{pontos_restantes}`"
            + (
                f" *(Prévia: `{total_alocado}` selecionado(s) • Modo `+{passo}`)*"
                if pontos_banco > 0
                else ""
            )
        ),
        color=0x2ECC71 if pontos_restantes > 0 or total_alocado > 0 else 0x3498DB,
    )
    embed.set_thumbnail(url=usuario.display_avatar.url)

    hp_max_base = jogador.get("hp_max", 100)
    mana_max_base = jogador.get("mana_max", 50)
    est_max_base = jogador.get("estamina_max", 50)

    embed.add_field(
        name="❤️ Vitalidade (HP)",
        value=(
            f"{jogador.get('hp_atual', hp_max_base)}/"
            f"{fmt_bonus(hp_max_base, previa['ganho_hp'])}"
        ),
        inline=True,
    )
    embed.add_field(
        name="💧 Mana",
        value=(
            f"{jogador.get('mana_atual', mana_max_base)}/"
            f"{fmt_bonus(mana_max_base, previa['ganho_mana'])}"
        ),
        inline=True,
    )
    embed.add_field(
        name="⚡ Estamina",
        value=(
            f"{jogador.get('estamina_atual', est_max_base)}/"
            f"{fmt_bonus(est_max_base, previa['ganho_estamina'])}"
        ),
        inline=True,
    )

    bonus_crit_raca = 8 if jogador.get("raca") == "homem_fera" else 0
    bonus_esq_raca = 6 if jogador.get("raca") == "homem_fera" else 0
    chance_crit = min(50, 6 + bonus_crit_raca + int(previa["agilidade"] * 0.45))
    chance_esq = min(40, 4 + bonus_esq_raca + int(previa["agilidade"] * 0.35))

    embed.add_field(
        name="⚔️ Combate & Magia",
        value=(
            f"• ⚔️ **Ataque (ATQ):** {fmt_bonus(jogador.get('ataque', 10), previa['ganho_ataque'])}\n"
            f"• 🛡️ **Defesa (DEF):** {fmt_bonus(jogador.get('defesa', 10), previa['ganho_defesa'])}\n"
            f"• 🔮 **Espírito (ESP):** {fmt_bonus(jogador.get('espirito', 12), previa['ganho_espirito'])}\n"
            f"• 💨 **Agilidade (AGI):** {fmt_bonus(jogador.get('agilidade', 10), previa['ganho_agilidade'])} "
            f"*(`{chance_crit}%` Crít | `{chance_esq}%` Esq)*"
        ),
        inline=False,
    )

    embed.add_field(
        name="📋 Ganhos por Ponto Distribuído",
        value=(
            "❤️ **VIT:** `+12 HP Máx` e `+2 Estamina Máx`\n"
            "🔮 **ESP:** `+8 Mana Máx` e `+2 ESP` *(poder mágico e cura)*\n"
            "⚔️ **ATQ:** `+2 ATQ` *(dano físico e habilidades)*\n"
            "🛡️ **DEF:** `+2 DEF` *(redução de dano recebido)*\n"
            "💨 **AGI:** `+2 AGI` e `+4 Estamina Máx` *(crítico, esquiva e fuga)*"
        ),
        inline=False,
    )

    inv = jogador.get("inventario", {})
    resumo_itens = (
        f"🍎 Appas: `{inv.get('appa', 0)}` | "
        f"💧 Águas Esp.: `{inv.get('agua_espiritual', 0)}` | "
        f"🥖 Rações: `{inv.get('biscoito_viajante', 0)}` | "
        f"💎 Pedras Mágicas: `{inv.get('pedra_magica', 0)}`"
    )
    embed.add_field(
        name="🎒 Suprimentos & Marcas",
        value=(
            f"{resumo_itens}\n"
            f"💀 **Retornos pela Morte:** `{jogador.get('mortes', 0)}` • "
            f"🌑 **Miasma da Bruxa:** `{jogador.get('miasma', 0)}`"
        ),
        inline=False,
    )

    if pontos_banco > 0:
        embed.set_footer(
            text="Distribua seus pontos nos botões abaixo e toque em Salvar!"
        )
    else:
        embed.set_footer(
            text=f"Suba de nível com /cacar para ganhar +{PONTOS_POR_NIVEL} pontos por nível!"
        )

    return embed


class ViewAtributos(discord.ui.View):
    def __init__(self, autor_id: int, jogador: dict, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id
        self.jogador = jogador
        self.passo = 1
        self.alocados: Dict[str, int] = {
            "vitalidade": 0,
            "espirito": 0,
            "ataque": 0,
            "defesa": 0,
            "agilidade": 0,
        }
        self._trava = asyncio.Lock()
        self._atualizar_botoes()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas o dono desta ficha pode distribuir estes pontos!",
                ephemeral=True,
            )
            return False
        return True

    def _pontos_restantes(self) -> int:
        return max(
            0, self.jogador.get("pontos_livres", 0) - sum(self.alocados.values())
        )

    def _atualizar_botoes(self):
        restantes = self._pontos_restantes()
        total_alocado = sum(self.alocados.values())
        sem_pontos = restantes <= 0

        self.btn_vit.disabled = sem_pontos
        self.btn_esp.disabled = sem_pontos
        self.btn_atq.disabled = sem_pontos
        self.btn_def.disabled = sem_pontos
        self.btn_agi.disabled = sem_pontos

        self.btn_vit.label = f"+{self.passo} VIT"
        self.btn_esp.label = f"+{self.passo} ESP"
        self.btn_atq.label = f"+{self.passo} ATQ"
        self.btn_def.label = f"+{self.passo} DEF"
        self.btn_agi.label = f"+{self.passo} AGI"

        self.btn_modo.label = f"Modo: +{self.passo}"
        self.btn_modo.disabled = self.jogador.get("pontos_livres", 0) < 5
        self.btn_limpar.disabled = total_alocado == 0
        self.btn_salvar.disabled = total_alocado == 0

    async def _adicionar(self, interaction: discord.Interaction, chave: str):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Termine sua batalha atual antes de alterar seus atributos!",
                ephemeral=True,
            )
            return

        restantes = self._pontos_restantes()
        qtd = min(self.passo, restantes)
        if qtd <= 0:
            await interaction.response.defer()
            return

        self.alocados[chave] += qtd
        self._atualizar_botoes()
        embed = criar_embed_atributos(
            self.jogador, interaction.user, self.alocados, self.passo
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="+1 VIT", emoji="❤️", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_vit(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._adicionar(interaction, "vitalidade")

    @discord.ui.button(
        label="+1 ESP", emoji="🔮", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_esp(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._adicionar(interaction, "espirito")

    @discord.ui.button(
        label="+1 ATQ", emoji="⚔️", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_atq(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._adicionar(interaction, "ataque")

    @discord.ui.button(
        label="+1 DEF", emoji="🛡️", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_def(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._adicionar(interaction, "defesa")

    @discord.ui.button(
        label="+1 AGI", emoji="💨", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_agi(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._adicionar(interaction, "agilidade")

    @discord.ui.button(
        label="Modo: +1", emoji="⚡", style=discord.ButtonStyle.secondary, row=1
    )
    async def btn_modo(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.passo = 5 if self.passo == 1 else 1
        self._atualizar_botoes()
        embed = criar_embed_atributos(
            self.jogador, interaction.user, self.alocados, self.passo
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="Limpar", emoji="🔄", style=discord.ButtonStyle.secondary, row=1
    )
    async def btn_limpar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        for k in self.alocados:
            self.alocados[k] = 0
        self._atualizar_botoes()
        embed = criar_embed_atributos(
            self.jogador, interaction.user, self.alocados, self.passo
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="Salvar", emoji="✅", style=discord.ButtonStyle.success, row=1
    )
    async def btn_salvar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha atual antes de salvar atributos!",
                    ephemeral=True,
                )
                return

            total_gasto = sum(self.alocados.values())
            if total_gasto <= 0:
                await interaction.response.defer()
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível no momento.", ephemeral=True
                )
                return

            await interaction.response.defer()
            previa = calcular_previa_status(self.jogador, self.alocados)

            inc_doc = {
                "pontos_livres": -total_gasto,
                "hp_max": previa["ganho_hp"],
                "hp_atual": previa["ganho_hp"],
                "mana_max": previa["ganho_mana"],
                "mana_atual": previa["ganho_mana"],
                "estamina_max": previa["ganho_estamina"],
                "estamina_atual": previa["ganho_estamina"],
                "espirito": previa["ganho_espirito"],
                "ataque": previa["ganho_ataque"],
                "defesa": previa["ganho_defesa"],
                "agilidade": previa["ganho_agilidade"],
                "pontos_gastos.vitalidade": self.alocados["vitalidade"],
                "pontos_gastos.espirito": self.alocados["espirito"],
                "pontos_gastos.ataque": self.alocados["ataque"],
                "pontos_gastos.defesa": self.alocados["defesa"],
                "pontos_gastos.agilidade": self.alocados["agilidade"],
            }

            resultado = await db.jogadores.update_one(
                {
                    "_id": interaction.user.id,
                    "pontos_livres": {"$gte": total_gasto},
                },
                {"$inc": inc_doc},
            )

            ficha_atualizada = await db.jogadores.find_one(
                {"_id": interaction.user.id}
            )
            if not ficha_atualizada:
                return

            self.jogador = await garantir_campos_rpg(db, ficha_atualizada)
            for k in self.alocados:
                self.alocados[k] = 0
            self._atualizar_botoes()

            if resultado.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Seus pontos disponíveis mudaram em outra mensagem. Painel atualizado!",
                    ephemeral=True,
                )

            embed = criar_embed_atributos(
                self.jogador, interaction.user, self.alocados, self.passo
            )
            view_final = (
                self if self.jogador.get("pontos_livres", 0) > 0 else None
            )
            await interaction.edit_original_response(
                content="✅ **Atributos distribuídos e salvos com sucesso!**",
                embed=embed,
                view=view_final,
            )


async def montar_painel_atributos(db, usuario: discord.abc.User):
    jogador = await db.jogadores.find_one({"_id": usuario.id})
    ficha_pronta = bool(
        jogador
        and (
            jogador.get("criacao_concluida")
            or (jogador.get("raca") and jogador.get("elemento"))
        )
    )
    if not ficha_pronta:
        return None, None

    jogador = await garantir_campos_rpg(db, jogador)
    embed = criar_embed_atributos(jogador, usuario)
    view = (
        ViewAtributos(usuario.id, jogador)
        if jogador.get("pontos_livres", 0) > 0
        else None
    )
    return embed, view


class Atributos(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    async def cog_app_command_error(
        self,
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ):
        if isinstance(error, app_commands.CommandOnCooldown):
            msg = f"⏳ Aguarde `{error.retry_after:.1f}s` antes de usar este comando novamente."
            if interaction.response.is_done():
                await interaction.followup.send(msg, ephemeral=True)
            else:
                await interaction.response.send_message(msg, ephemeral=True)
            return
        raise error

    @app_commands.command(
        name="atributos",
        description="Veja seus status completos de batalha e distribua seus Pontos de Atributo",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def atributos(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Finalize a luta antes de abrir a distribuição de pontos.",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique a variável `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return

        await interaction.response.defer()

        try:
            embed, view = await montar_painel_atributos(db, interaction.user)
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar o MongoDB: `{erro}`"
            )
            return

        if embed is None:
            await interaction.followup.send(
                "🏪 Você ainda não despertou em Lugunica! Use `/iniciar` para sair da loja de conveniência primeiro."
            )
            return

        if view is not None:
            await interaction.followup.send(embed=embed, view=view)
        else:
            await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(Atributos(bot))
