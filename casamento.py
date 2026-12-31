import asyncio
import datetime
import os
import random
import sys
import time
from typing import Dict, List, Optional, Tuple

import discord
from discord import app_commands
from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

try:
    from database import db as _db_externo
except ImportError:
    _db_externo = None

_cliente_mongo: Optional[AsyncIOMotorClient] = None

FUSO_BRT = datetime.timezone(datetime.timedelta(hours=-3))

NIVEL_MAX_LACO = 10
NIVEL_MIN_PRESENTE = 10
INTERVALO_MOMENTO_SEG = 12 * 3600       # 12 horas
COOLDOWN_DIVORCIO_SEG = 24 * 3600       # 24 horas após divórcio
TIMEOUT_PEDIDO_CASAMENTO_SEG = 120.0
REDUCAO_DESCANSO_CASAL_SEG = 10.0       # 35s -> 25s no /descansar
PONTOS_POR_NIVEL = 4

ITEM_ALIANCA_LOJA = {
    "nome": "Par de Alianças de Piroxênio",
    "emoji": "💍",
    "preco": 650,
    "alinhamento": None,
    "uso_combate": False,
    "descricao": "*(Matrimônio)* Joia dupla necessária para pedir alguém em casamento com `/casar` (também forjável em `/forja`).",
    "resumo_menu": "650 Moedas • Necessário para pedir em casamento (/casar)",
    "resumo_uso": "Use /casar @parceiro para propor casamento",
}

ITENS_PRESENTAVEIS = {
    "appa": ("🍎", "Appa Fresco"),
    "agua_espiritual": ("💧", "Água Espiritual"),
    "biscoito_viajante": ("🥖", "Ração de Viagem"),
    "pedra_magica": ("💎", "Pedra Mágica Bruta"),
    "carvao_magico": ("🔥", "Carvão Mágico"),
    "couro_tratado": ("🧥", "Couro de Mabesta Tratado"),
    "lingote_ferro": ("🧱", "Lingote de Aço de Lugunica"),
    "presa_wolgarm": ("🐺", "Presa de Wolgarm"),
    "minerio_real": ("⛏️", "Minério Real Bruto"),
    "quartzo_espiritual": ("🔮", "Quartzo Espiritual"),
    "escama_aquatica": ("🌊", "Escama Hidrodinâmica"),
    "areia_cristalina": ("🏜️", "Areia Cristalina"),
    "essencia_forja": ("⚗️", "Essência de Forja"),
}

CENAS_MOMENTO_CASAL = [
    "tomaram chá quente na varanda observando o pôr do sol sobre Lugunica",
    "passearam de gôndola pelos canais iluminados de Pristella",
    "observaram o céu estrelado sob a brisa calma de Arlam",
    "compartilharam uma refeição tranquila longe das batalhas do Reino",
]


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


def data_hoje_brt() -> str:
    return datetime.datetime.now(FUSO_BRT).strftime("%Y-%m-%d")


def barra_progresso(atual: int, maximo: int, blocos: int = 8) -> str:
    maximo = max(1, maximo)
    atual = max(0, min(atual, maximo))
    cheios = round((atual / maximo) * blocos)
    if atual > 0 and cheios == 0:
        cheios = 1
    return "▰" * cheios + "▱" * (blocos - cheios)


def xp_necessario_laco(nivel_laco: int) -> int:
    return 70 + (max(1, nivel_laco) * 55)


def jogador_esta_casado(jogador: Optional[dict]) -> bool:
    if not jogador:
        return False
    cas = jogador.get("casamento")
    return bool(isinstance(cas, dict) and cas.get("conjuge_id"))


def obter_titulo_uniao(casamento_doc: dict, alinhamento_proprio: str) -> Tuple[str, str]:
    if casamento_doc.get("amor_proibido"):
        return ("🌓", "Amor Proibido (Luz & Eclipse)")
    if alinhamento_proprio == "bispo":
        return ("🌑", "Pacto de Sangue & Miasma")
    return ("👑", "União Sob Od Laguna")


def calcular_mult_pve_casal(nivel_laco: int) -> float:
    # +4.0% no Nv.1 até +6.0% no Nv.10 (bônus leve que não desequilibra solteiros)
    nv = max(1, min(NIVEL_MAX_LACO, int(nivel_laco)))
    return 0.038 + (nv * 0.0022)


def calcular_mult_def_2v2_casal(nivel_laco: int) -> float:
    # +4.0% no Nv.1 até +6.0% no Nv.10 (exclusivo quando o casal luta junto no 2x2!)
    nv = max(1, min(NIVEL_MAX_LACO, int(nivel_laco)))
    return 1.0 + 0.038 + (nv * 0.0022)


def somar_xp_laco_dict(cas_doc: dict, ganho_xp: int) -> Tuple[dict, int]:
    novo = dict(cas_doc)
    nv = max(1, int(novo.get("nivel_laco", 1)))
    xp = int(novo.get("xp_laco", 0)) + ganho_xp
    subiu = 0

    while nv < NIVEL_MAX_LACO and xp >= xp_necessario_laco(nv):
        xp -= xp_necessario_laco(nv)
        nv += 1
        subiu += 1

    if nv >= NIVEL_MAX_LACO:
        nv = NIVEL_MAX_LACO
        xp = 0

    novo["nivel_laco"] = nv
    novo["xp_laco"] = xp
    return novo, subiu


async def adicionar_xp_laco_ambos(
    db, uid_a: int, uid_b: int, ganho_xp: int
) -> Tuple[Optional[dict], int]:
    """Adiciona XP de Laço de forma sincronizada nos dois cônjuges no MongoDB."""
    doc_a = await db.jogadores.find_one({"_id": uid_a})
    if not doc_a or not jogador_esta_casado(doc_a):
        return None, 0
    cas_a = doc_a["casamento"]
    if int(cas_a.get("conjuge_id", 0)) != uid_b:
        return cas_a, 0

    novo_cas_a, subiu = somar_xp_laco_dict(cas_a, ganho_xp)
    await db.jogadores.update_one(
        {"_id": uid_a},
        {
            "$set": {
                "casamento.nivel_laco": novo_cas_a["nivel_laco"],
                "casamento.xp_laco": novo_cas_a["xp_laco"],
            }
        },
    )
    await db.jogadores.update_one(
        {"_id": uid_b, "casamento.conjuge_id": uid_a},
        {
            "$set": {
                "casamento.nivel_laco": novo_cas_a["nivel_laco"],
                "casamento.xp_laco": novo_cas_a["xp_laco"],
            }
        },
    )
    return novo_cas_a, subiu


# =====================================================================
# EMBEDS DE /CASAR E /CASAL
# =====================================================================


def criar_embed_solteiro_guia(jogador: dict) -> discord.Embed:
    inv = jogador.get("inventario") or {}
    qtd_anel = int(inv.get("alianca_piroxenio", 0))
    agora = int(time.time())
    cd_ate = int(jogador.get("casamento_cooldown_ate_ts", 0))

    aviso_cd = (
        f"\n⏳ **Período de Reflexão Pós-Divórcio:** Liberado <t:{cd_ate}:R>.\n"
        if cd_ate > agora
        else ""
    )

    embed = discord.Embed(
        title="💍 Matrimônios em Lugunica — Você está Solteiro(a)",
        description=(
            "Em Lugunica, dois aventureiros podem unir seus destinos com um **Par de Alianças de Piroxênio**!\n"
            f"{aviso_cd}\n"
            f"📦 **Alianças na sua Mochila:** `{qtd_anel}x` 💍 *Par de Alianças de Piroxênio*\n\n"
            "**Como pedir alguém em casamento:**\n"
            "1️⃣ Adquira um **💍 Par de Alianças de Piroxênio** na **`/loja`** (`650 🪙`) ou forje com desconto na **`/forja`** (`220 🪙` + materiais).\n"
            "2️⃣ Use **`/casar @parceiro`** no chat para enviar o pedido oficial.\n\n"
            "**Vantagens Equilibradas do Casal:**\n"
            "• 🌲 **Caça & Descanso:** `+4%` a `+6%` de XP/Moedas em `/cacar` e `-10s` na espera do `/descansar`.\n"
            "• 👥 **Sintonia em Dupla (`2x2`):** `+4%` a `+6%` de Defesa e *Guarda Mútua (1x)* **apenas quando lutarem juntos no `/duelo2v2`** *(sem vantagem injusta no X1 ou Coliseu Solo)*.\n"
            "• 🎁 **Presente Diário & Momento a Dois:** Restaure energias juntos e troque `1 material/suprimento por dia` (Nv. 10+)."
        ),
        color=0xE84393,
    )
    embed.set_footer(text="Equilíbrio garantido: jogadores solteiros competem de igual para igual no X1 e no Coliseu!")
    return embed


def criar_embed_painel_casal(
    jogador: dict,
    conjuge_doc: Optional[dict],
    usuario: discord.abc.User,
) -> discord.Embed:
    cas = jogador["casamento"]
    alin_meu = jogador.get("alinhamento", "cidadao")
    em_t, nome_titulo = obter_titulo_uniao(cas, alin_meu)
    nv_laco = max(1, int(cas.get("nivel_laco", 1)))
    xp_laco = int(cas.get("xp_laco", 0))
    prox_xp = xp_necessario_laco(nv_laco)
    desde_ts = int(cas.get("desde_ts", int(time.time())))

    nome_par = (
        conjuge_doc.get("nome", cas.get("conjuge_nome", "Parceiro(a)"))
        if conjuge_doc
        else cas.get("conjuge_nome", "Parceiro(a)")
    )
    nv_par = int(conjuge_doc.get("nivel", 1)) if conjuge_doc else 1

    prog_txt = (
        "🌟 `LAÇO MÁXIMO ALCANÇADO`"
        if nv_laco >= NIVEL_MAX_LACO
        else f"`{barra_progresso(xp_laco, prox_xp, 8)}` (`{xp_laco}/{prox_xp} XP`)"
    )

    pct_pve = round(calcular_mult_pve_casal(nv_laco) * 100, 1)
    pct_def = round((calcular_mult_def_2v2_casal(nv_laco) - 1.0) * 100, 1)

    agora = int(time.time())
    ult_mom = int(cas.get("ultimo_momento_ts", 0))
    pronto_mom = (agora - ult_mom) >= INTERVALO_MOMENTO_SEG
    status_mom = (
        "🟢 **Disponível agora!**"
        if pronto_mom
        else f"⏳ Próximo <t:{ult_mom + INTERVALO_MOMENTO_SEG}:R>"
    )

    hoje = data_hoje_brt()
    ja_presenteou = cas.get("ultimo_presente_dia") == hoje
    ambos_nv10 = int(jogador.get("nivel", 1)) >= NIVEL_MIN_PRESENTE and nv_par >= NIVEL_MIN_PRESENTE
    if not ambos_nv10:
        status_pres = f"🔒 *Requer ambos Nv.{NIVEL_MIN_PRESENTE}+*"
    elif ja_presenteou:
        status_pres = "✅ *Já enviado hoje*"
    else:
        status_pres = "🟢 **Disponível hoje (`1x` item/material)!**"

    cor = (
        0x9B59B6
        if cas.get("amor_proibido")
        else (0x5B2C6F if alin_meu == "bispo" else 0xE84393)
    )

    embed = discord.Embed(
        title=f"💍 {jogador.get('nome', usuario.display_name)} & {nome_par}",
        description=(
            f"{em_t} **{nome_titulo}**\n"
            f"📅 **Unidos desde:** <t:{desde_ts}:D> (<t:{desde_ts}:R>)\n\n"
            f"❤️ **Nível de Afeição:** **Nv. {nv_laco}/{NIVEL_MAX_LACO}**\n"
            f"{prog_txt}"
        ),
        color=cor,
    )
    embed.set_thumbnail(url=usuario.display_avatar.url)

    embed.add_field(
        name="✨ Bônus Ativos do Laço",
        value=(
            f"• 🌲 **Caçadas (`/cacar`):** `+{pct_pve}%` de XP e Moedas extras\n"
            f"• 🏕️ **Acampamento (`/descansar`):** `-{int(REDUCAO_DESCANSO_CASAL_SEG)}s` de espera (`25s`)\n"
            f"• 👥 **Dupla Juntos (`/duelo2v2`):** `+{pct_def}% DEF` + *Guarda Mútua (1x)*\n"
            "• 🏟️ **X1 & Coliseu Solo:** *Sem bônus (disputa justa com solteiros)*"
        ),
        inline=False,
    )

    embed.add_field(
        name="💞 Interações Diárias do Casal",
        value=(
            f"• **Momento a Dois (12h):** {status_mom}\n"
            f"• **Presente Diário:** {status_pres}"
        ),
        inline=False,
    )

    embed.set_footer(
        text="Lutem juntos em /duelo2v2, cacem e compartilhem momentos para elevar o Nível de Afeição!"
    )
    return embed


# =====================================================================
# VIEWS INTERATIVAS DE PEDIDO, PAINEL DO CASAL, PRESENTE E DIVÓRCIO
# =====================================================================


class ViewPedidoCasamento(discord.ui.View):
    def __init__(
        self,
        proponente: discord.abc.User,
        alvo: discord.abc.User,
        amor_proibido: bool,
    ):
        super().__init__(timeout=TIMEOUT_PEDIDO_CASAMENTO_SEG)
        self.proponente = proponente
        self.alvo = alvo
        self.amor_proibido = amor_proibido
        self._resolvido = False
        self._trava = asyncio.Lock()
        self.mensagem: Optional[discord.Message] = None

    async def on_timeout(self):
        if not self._resolvido and self.mensagem is not None:
            self._resolvido = True
            try:
                await self.mensagem.edit(
                    content="⏳ **O pedido de casamento expirou sem resposta.** *(As alianças permaneceram guardadas.)*",
                    view=None,
                )
            except Exception:
                pass

    @discord.ui.button(
        label="Aceitar Casamento!",
        emoji="💍",
        style=discord.ButtonStyle.success,
    )
    async def aceitar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if interaction.user.id != self.alvo.id:
            await interaction.response.send_message(
                f"⚠️ Apenas **{self.alvo.display_name}** pode responder a este pedido!",
                ephemeral=True,
            )
            return

        if self._trava.locked() or self._resolvido:
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(self.proponente.id) or verificar_em_combate(
                self.alvo.id
            ):
                await interaction.response.send_message(
                    "⚔️ Um dos dois está em combate ativo! Finalizem a luta antes de concluir a cerimônia.",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            d1 = await db.jogadores.find_one({"_id": self.proponente.id})
            d2 = await db.jogadores.find_one({"_id": self.alvo.id})
            if not d1 or not d2:
                return

            agora = int(time.time())
            if jogador_esta_casado(d1) or jogador_esta_casado(d2):
                self._resolvido = True
                self.stop()
                await interaction.edit_original_response(
                    content="⚠️ Um dos jogadores já firmou matrimônio em outra janela!",
                    view=None,
                )
                return

            if (
                int(d1.get("casamento_cooldown_ate_ts", 0)) > agora
                or int(d2.get("casamento_cooldown_ate_ts", 0)) > agora
            ):
                self._resolvido = True
                self.stop()
                await interaction.edit_original_response(
                    content="⏳ Um dos dois ainda está no período de espera de 24h após um divórcio!",
                    view=None,
                )
                return

            # Consome atomicamente 1x Par de Alianças de Piroxênio do proponente
            res_anel = await db.jogadores.update_one(
                {
                    "_id": self.proponente.id,
                    "inventario.alianca_piroxenio": {"$gte": 1},
                },
                {"$inc": {"inventario.alianca_piroxenio": -1}},
            )
            if res_anel.modified_count == 0:
                self._resolvido = True
                self.stop()
                await interaction.edit_original_response(
                    content=f"⚠️ **{self.proponente.display_name}** não possui mais o **💍 Par de Alianças de Piroxênio** na mochila!",
                    view=None,
                )
                return

            eh_proibido = d1.get("alinhamento", "cidadao") != d2.get(
                "alinhamento", "cidadao"
            )
            nome1 = d1.get("nome", self.proponente.display_name)
            nome2 = d2.get("nome", self.alvo.display_name)

            cas_doc_1 = {
                "conjuge_id": self.alvo.id,
                "conjuge_nome": nome2,
                "desde_ts": agora,
                "nivel_laco": 1,
                "xp_laco": 0,
                "ultimo_momento_ts": 0,
                "ultimo_presente_dia": "",
                "amor_proibido": eh_proibido,
            }
            cas_doc_2 = {
                "conjuge_id": self.proponente.id,
                "conjuge_nome": nome1,
                "desde_ts": agora,
                "nivel_laco": 1,
                "xp_laco": 0,
                "ultimo_momento_ts": 0,
                "ultimo_presente_dia": "",
                "amor_proibido": eh_proibido,
            }

            await db.jogadores.update_one(
                {"_id": self.proponente.id}, {"$set": {"casamento": cas_doc_1}}
            )
            await db.jogadores.update_one(
                {"_id": self.alvo.id}, {"$set": {"casamento": cas_doc_2}}
            )

            self._resolvido = True
            self.stop()

            em_t, nm_t = obter_titulo_uniao(
                cas_doc_1, d1.get("alinhamento", "cidadao")
            )
            emb_ok = discord.Embed(
                title=f"💍 Matrimônio Celebrado: {nome1} & {nome2}!",
                description=(
                    f"Os cristais de Piroxênio brilharam em sintonia! **{nome1}** e **{nome2}** agora estão unidos!\n\n"
                    f"• **Título da União:** {em_t} **{nm_t}**\n"
                    "• **Painel do Casal:** Usem **`/casal`** para compartilhar momentos, trocar presentes diários e acompanhar o **Nível de Afeição**!"
                ),
                color=0x9B59B6 if eh_proibido else 0xE84393,
            )
            await interaction.edit_original_response(
                content=f"🎉 Parabéns {self.proponente.mention} & {self.alvo.mention}!",
                embed=emb_ok,
                view=None,
            )

    @discord.ui.button(
        label="Recusar",
        emoji="💔",
        style=discord.ButtonStyle.secondary,
    )
    async def recusar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if interaction.user.id not in (self.proponente.id, self.alvo.id):
            await interaction.response.send_message(
                "⚠️ Você não faz parte deste pedido!", ephemeral=True
            )
            return
        self._resolvido = True
        self.stop()
        await interaction.response.edit_message(
            content=f"💔 **Pedido de casamento encerrado por {interaction.user.display_name}.** *(As alianças não foram gastas.)*",
            view=None,
        )


class MenuPresenteCasal(discord.ui.Select):
    def __init__(self, view_c: "ViewPainelCasal", opcoes: List[discord.SelectOption]):
        self.view_c = view_c
        super().__init__(
            placeholder="🎁 Escolha 1 item ou material para enviar ao seu par...",
            min_values=1,
            max_values=1,
            options=opcoes[:25],
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        await self.view_c.enviar_presente_escolhido(interaction, self.values[0])


class ViewPainelCasal(discord.ui.View):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        conjuge_doc: Optional[dict],
    ):
        super().__init__(timeout=240)
        self.autor_id = autor_id
        self.jogador = jogador
        self.conjuge_doc = conjuge_doc
        self._modo_presente = False
        self._confirmando_divorcio = False
        self._trava = asyncio.Lock()
        self._montar_componentes()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem abriu este painel pode usar estes botões! Use `/casal`.",
                ephemeral=True,
            )
            return False
        return True

    def _opcoes_presente_disponiveis(self) -> List[discord.SelectOption]:
        inv = self.jogador.get("inventario") or {}
        opcoes = []
        for item_id, (em, nm) in ITENS_PRESENTAVEIS.items():
            qtd = int(inv.get(item_id, 0))
            if qtd > 0:
                opcoes.append(
                    discord.SelectOption(
                        label=f"{nm} (Você tem: x{qtd})"[:100],
                        value=item_id,
                        emoji=em,
                        description="Enviar 1 unidade e ganhar +25 XP de Laço",
                    )
                )
        return opcoes

    def _montar_componentes(self):
        self.clear_items()
        cas = self.jogador.get("casamento") or {}

        if self._confirmando_divorcio:
            b_sim = discord.ui.Button(
                label="Confirmar Divórcio (Espera de 24h)",
                emoji="💔",
                style=discord.ButtonStyle.danger,
                row=0,
            )
            b_sim.callback = self.executar_divorcio
            self.add_item(b_sim)

            b_nao = discord.ui.Button(
                label="Cancelar",
                emoji="↩️",
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            b_nao.callback = self.cancelar_submenus
            self.add_item(b_nao)
            return

        if self._modo_presente:
            opcoes = self._opcoes_presente_disponiveis()
            if opcoes:
                self.add_item(MenuPresenteCasal(self, opcoes))
            b_voltar = discord.ui.Button(
                label="Voltar",
                emoji="↩️",
                style=discord.ButtonStyle.secondary,
                row=2 if opcoes else 0,
            )
            b_voltar.callback = self.cancelar_submenus
            self.add_item(b_voltar)
            return

        agora = int(time.time())
        ult_mom = int(cas.get("ultimo_momento_ts", 0))
        pronto_mom = (agora - ult_mom) >= INTERVALO_MOMENTO_SEG

        b_mom = discord.ui.Button(
            label="Momento a Dois",
            emoji="💞",
            style=(
                discord.ButtonStyle.success
                if pronto_mom
                else discord.ButtonStyle.secondary
            ),
            disabled=(not pronto_mom),
            row=0,
        )
        b_mom.callback = self.executar_momento
        self.add_item(b_mom)

        nv_par = int((self.conjuge_doc or {}).get("nivel", 1))
        ambos_nv10 = (
            int(self.jogador.get("nivel", 1)) >= NIVEL_MIN_PRESENTE
            and nv_par >= NIVEL_MIN_PRESENTE
        )
        ja_enviou = cas.get("ultimo_presente_dia") == data_hoje_brt()
        tem_itens = len(self._opcoes_presente_disponiveis()) > 0

        b_pres = discord.ui.Button(
            label="Enviar Presente (1/dia)",
            emoji="🎁",
            style=discord.ButtonStyle.primary,
            disabled=(not (ambos_nv10 and not ja_enviou and tem_itens)),
            row=0,
        )
        b_pres.callback = self.abrir_menu_presente
        self.add_item(b_pres)

        b_div = discord.ui.Button(
            label="Divorciar",
            emoji="💔",
            style=discord.ButtonStyle.danger,
            row=0,
        )
        b_div.callback = self.pedir_confirmacao_divorcio
        self.add_item(b_div)

    async def cancelar_submenus(self, interaction: discord.Interaction):
        self._modo_presente = False
        self._confirmando_divorcio = False
        self._montar_componentes()
        await interaction.response.edit_message(
            content=None,
            embed=criar_embed_painel_casal(
                self.jogador, self.conjuge_doc, interaction.user
            ),
            view=self,
        )

    async def abrir_menu_presente(self, interaction: discord.Interaction):
        self._modo_presente = True
        self._montar_componentes()
        await interaction.response.edit_message(
            content="🎁 **Selecione no menu abaixo qual item ou material de forja deseja enviar ao seu par:**",
            view=self,
        )

    async def pedir_confirmacao_divorcio(self, interaction: discord.Interaction):
        self._confirmando_divorcio = True
        self._montar_componentes()
        nome_par = (self.jogador.get("casamento") or {}).get(
            "conjuge_nome", "seu par"
        )
        await interaction.response.edit_message(
            content=(
                f"⚠️ **Tem certeza que deseja se divorciar de {nome_par}?** "
                "O Nível de Afeição será desfeito para ambos e haverá uma espera de **24 horas** antes de um novo casamento."
            ),
            view=self,
        )

    async def executar_momento(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de descansar com seu par!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual or not jogador_esta_casado(atual):
                return

            cas = atual["casamento"]
            agora = int(time.time())
            if (agora - int(cas.get("ultimo_momento_ts", 0))) < INTERVALO_MOMENTO_SEG:
                await interaction.followup.send(
                    "⏳ Vocês já tiveram um momento especial recentemente!",
                    ephemeral=True,
                )
                return

            conj_id = int(cas["conjuge_id"])
            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$set": {
                        "hp_atual": atual.get("hp_max", 100),
                        "mana_atual": atual.get("mana_max", 50),
                        "estamina_atual": atual.get("estamina_max", 50),
                        "casamento.ultimo_momento_ts": agora,
                    }
                },
            )
            _, subiu = await adicionar_xp_laco_ambos(db, self.autor_id, conj_id, 45)

            self.jogador = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.conjuge_doc = await db.jogadores.find_one({"_id": conj_id})
            self._montar_componentes()

            cena = random.choice(CENAS_MOMENTO_CASAL)
            nome_par = (self.conjuge_doc or {}).get(
                "nome", cas.get("conjuge_nome", "seu par")
            )
            txt_up = (
                f" 🎉 **O Laço subiu para o Nível {self.jogador['casamento']['nivel_laco']}!**"
                if subiu > 0
                else ""
            )
            await interaction.edit_original_response(
                content=(
                    f"💞 Você e **{nome_par}** {cena}!\n"
                    f"✨ **HP, Mana e Estamina restaurados a 100%** e **`+45 XP de Laço`**!{txt_up}"
                ),
                embed=criar_embed_painel_casal(
                    self.jogador, self.conjuge_doc, interaction.user
                ),
                view=self,
            )

    async def enviar_presente_escolhido(
        self, interaction: discord.Interaction, item_id: str
    ):
        if item_id not in ITENS_PRESENTAVEIS or self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de enviar presentes!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual or not jogador_esta_casado(atual):
                return

            cas = atual["casamento"]
            conj_id = int(cas["conjuge_id"])
            conj_doc = await db.jogadores.find_one({"_id": conj_id})
            if not conj_doc:
                return

            hoje = data_hoje_brt()
            if cas.get("ultimo_presente_dia") == hoje:
                await interaction.followup.send(
                    "⚠️ Você já enviou seu presente diário de hoje!",
                    ephemeral=True,
                )
                return

            if (
                int(atual.get("nivel", 1)) < NIVEL_MIN_PRESENTE
                or int(conj_doc.get("nivel", 1)) < NIVEL_MIN_PRESENTE
            ):
                await interaction.followup.send(
                    f"🔒 Ambos precisam estar no **Nível {NIVEL_MIN_PRESENTE}+** para trocar presentes!",
                    ephemeral=True,
                )
                return

            res_retira = await db.jogadores.update_one(
                {
                    "_id": self.autor_id,
                    f"inventario.{item_id}": {"$gte": 1},
                    "casamento.ultimo_presente_dia": {"$ne": hoje},
                },
                {
                    "$inc": {f"inventario.{item_id}": -1},
                    "$set": {"casamento.ultimo_presente_dia": hoje},
                },
            )
            if res_retira.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Você não possui mais este item ou já enviou um presente hoje!",
                    ephemeral=True,
                )
                return

            await db.jogadores.update_one(
                {"_id": conj_id},
                {"$inc": {f"inventario.{item_id}": 1}},
            )
            _, subiu = await adicionar_xp_laco_ambos(db, self.autor_id, conj_id, 25)

            self._modo_presente = False
            self.jogador = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.conjuge_doc = await db.jogadores.find_one({"_id": conj_id})
            self._montar_componentes()

            em_i, nm_i = ITENS_PRESENTAVEIS[item_id]
            nome_par = (self.conjuge_doc or {}).get("nome", "seu par")
            txt_up = (
                f" 🎉 **Laço Nv. {self.jogador['casamento']['nivel_laco']}!**"
                if subiu > 0
                else ""
            )
            await interaction.edit_original_response(
                content=(
                    f"🎁 Você enviou **`1x` {em_i} {nm_i}** para **{nome_par}** e ganhou **`+25 XP de Laço`**!{txt_up}"
                ),
                embed=criar_embed_painel_casal(
                    self.jogador, self.conjuge_doc, interaction.user
                ),
                view=self,
            )

    async def executar_divorcio(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta atual primeiro!", ephemeral=True
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual or not jogador_esta_casado(atual):
                return

            cas = atual["casamento"]
            conj_id = int(cas["conjuge_id"])
            nome_par = cas.get("conjuge_nome", "seu ex-par")
            cd_ate = int(time.time()) + COOLDOWN_DIVORCIO_SEG

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$unset": {"casamento": ""},
                    "$set": {"casamento_cooldown_ate_ts": cd_ate},
                },
            )
            await db.jogadores.update_one(
                {"_id": conj_id, "casamento.conjuge_id": self.autor_id},
                {
                    "$unset": {"casamento": ""},
                    "$set": {"casamento_cooldown_ate_ts": cd_ate},
                },
            )

            self.stop()
            ficha_solteira = await db.jogadores.find_one({"_id": self.autor_id}) or {}
            await interaction.edit_original_response(
                content=f"💔 **Divórcio concluído.** Seu vínculo matrimonial com **{nome_par}** foi encerrado.",
                embed=criar_embed_solteiro_guia(ficha_solteira),
                view=None,
            )


# =====================================================================
# HOOKS EM LOJA.PY, COMBATE.PY, PVP.PY (APENAS 2x2) E PERFIL.PY
# =====================================================================


class _InteractionProxyCasamento:
    def __init__(self, real_interaction: discord.Interaction, interceptor):
        self._real = real_interaction
        self._interceptor = interceptor

    def __getattr__(self, name: str):
        return getattr(self._real, name)

    async def edit_original_response(self, **kwargs):
        await self._interceptor(self._real, kwargs)


def _aplicar_xp_extra_casal(
    jogador: dict, xp_ganho: int
) -> Tuple[dict, int]:
    nivel_atual = int(jogador.get("nivel", 1))
    xp_total = int(jogador.get("xp", 0)) + xp_ganho
    subiu = 0
    while xp_total >= (nivel_atual * 100):
        xp_total -= nivel_atual * 100
        nivel_atual += 1
        subiu += 1

    campos = {"nivel": nivel_atual, "xp": xp_total}
    if subiu > 0:
        campos["pontos_livres"] = int(jogador.get("pontos_livres", 0)) + (
            subiu * PONTOS_POR_NIVEL
        )
        campos["hp_max"] = int(jogador.get("hp_max", 100)) + (subiu * 5)
        campos["mana_max"] = int(jogador.get("mana_max", 50)) + (subiu * 3)
        campos["estamina_max"] = int(jogador.get("estamina_max", 50)) + (
            subiu * 2
        )
        campos["hp_atual"] = campos["hp_max"]
        campos["mana_atual"] = campos["mana_max"]
        campos["estamina_atual"] = campos["estamina_max"]
    return campos, subiu


def anexar_casamento_no_embed_perfil(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    try:
        for f in embed.fields:
            if "Laço Matrimonial" in getattr(f, "name", ""):
                return embed

        if jogador_esta_casado(jogador):
            cas = jogador["casamento"]
            em_t, nm_t = obter_titulo_uniao(
                cas, jogador.get("alinhamento", "cidadao")
            )
            desde_ts = int(cas.get("desde_ts", int(time.time())))
            nv_l = int(cas.get("nivel_laco", 1))
            valor = (
                f"💍 **{cas.get('conjuge_nome', 'Parceiro(a)')}** • ❤️ Afeição **Nv. {nv_l}/{NIVEL_MAX_LACO}**\n"
                f"┗ {em_t} *{nm_t}* • Desde <t:{desde_ts}:D>"
            )
        else:
            valor = "🕊️ *Solteiro(a) em Lugunica* *(Use `/casar` ou `/casal`)*"

        if len(embed.fields) < 24:
            embed.add_field(
                name="💍 Laço Matrimonial",
                value=valor,
                inline=False,
            )
    except Exception:
        pass
    return embed


def _instalar_hook_loja_casamento():
    mod_loja = sys.modules.get("loja")
    if mod_loja is None:
        return
    cons = getattr(mod_loja, "CONSUMIVEIS", None)
    if isinstance(cons, dict) and "alianca_piroxenio" not in cons:
        cons["alianca_piroxenio"] = dict(ITEM_ALIANCA_LOJA)


def _instalar_hook_combate_casamento():
    mod_cb = sys.modules.get("combate")
    if mod_cb is None:
        return

    # 1. Reduz cooldown de /descansar em -10s para quem é casado
    fn_desc = getattr(mod_cb, "executar_descanso", None)
    if fn_desc is not None and not getattr(fn_desc, "_hook_casamento", False):
        async def _descanso_com_casamento(
            interaction: discord.Interaction, via_botao: bool = False
        ):
            cd_dict = getattr(mod_cb, "_cooldown_descanso", None)
            ts_antes = cd_dict.get(interaction.user.id, 0.0) if isinstance(cd_dict, dict) else 0.0

            await fn_desc(interaction, via_botao=via_botao)

            if isinstance(cd_dict, dict):
                ts_depois = cd_dict.get(interaction.user.id, 0.0)
                if ts_depois > ts_antes:
                    db = obter_db()
                    if db is not None:
                        jog = await db.jogadores.find_one({"_id": interaction.user.id})
                        if jogador_esta_casado(jog):
                            cd_dict[interaction.user.id] = (
                                ts_depois - REDUCAO_DESCANSO_CASAL_SEG
                            )

        _descanso_com_casamento._hook_casamento = True
        setattr(mod_cb, "executar_descanso", _descanso_com_casamento)

    # 2. Bônus leve PvE (+4% a +6% XP/Moedas) e +6 XP de Laço na Vitória do /cacar
    cls_vcb = getattr(mod_cb, "ViewCombate", None)
    if cls_vcb is not None and not getattr(cls_vcb, "_hook_casamento_vit", False):
        orig_vit = cls_vcb._finalizar_vitoria

        async def _vitoria_com_casamento(
            self, interaction: discord.Interaction, db
        ):
            async def _interc_c(real_i: discord.Interaction, kw: dict):
                try:
                    j = self.estado.jogador
                    if jogador_esta_casado(j):
                        cas = j["casamento"]
                        conj_id = int(cas["conjuge_id"])
                        nv_l = int(cas.get("nivel_laco", 1))
                        mult = calcular_mult_pve_casal(nv_l)
                        ini = self.estado.inimigo

                        xp_ex = max(1, round(int(ini.get("xp", 20)) * mult))
                        moedas_ex = max(1, round(int(ini.get("moedas", 15)) * mult))

                        ficha_db = await db.jogadores.find_one({"_id": self.autor_id})
                        if ficha_db:
                            campos_xp, _ = _aplicar_xp_extra_casal(ficha_db, xp_ex)
                            await db.jogadores.update_one(
                                {"_id": self.autor_id},
                                {
                                    "$inc": {"moedas": moedas_ex},
                                    "$set": campos_xp,
                                },
                            )
                            _, subiu_l = await adicionar_xp_laco_ambos(
                                db, self.autor_id, conj_id, 6
                            )

                            emb = kw.get("embed")
                            if emb is not None:
                                txt_up_l = " *(🎉 Laço Subiu!)*" if subiu_l > 0 else ""
                                linha_c = (
                                    f"\n💍 **Bônus de Casal:** `+{xp_ex} XP` • "
                                    f"`+{moedas_ex} 🪙` • `+6 XP de Laço`{txt_up_l}"
                                )
                                if len(emb.description or "") + len(linha_c) <= 4096:
                                    emb.description = (emb.description or "") + linha_c
                except Exception:
                    pass
                await real_i.edit_original_response(**kw)

            await orig_vit(
                self, _InteractionProxyCasamento(interaction, _interc_c), db
            )

        cls_vcb._finalizar_vitoria = _vitoria_com_casamento
        cls_vcb._hook_casamento_vit = True


def _instalar_hook_pvp_casamento():
    """
    Aplica Sintonia de Par (+4% a +6% DEF + Guarda Mútua 1x + XP de Laço)
    EXCLUSIVAMENTE em partidas 2x2 onde os dois cônjuges lutam juntos na mesma dupla!
    Zero efeito em X1 ou Coliseu Solo.
    """
    mod_pvp = sys.modules.get("pvp")
    if mod_pvp is None:
        return

    # 1. Guarda metadado de casamento no LutadorArena
    cls_lut = getattr(mod_pvp, "LutadorArena", None)
    if cls_lut is not None and not getattr(cls_lut, "_hook_casamento", False):
        orig_l_init = cls_lut.__init__
        orig_l_def = cls_lut.obter_def_efetiva

        def _lut_init_casal(self, doc: dict, equipe: str, eh_ia: bool = False):
            orig_l_init(self, doc, equipe, eh_ia=eh_ia)
            self.casamento_doc = doc.get("casamento") if isinstance(doc.get("casamento"), dict) else None
            self.sintonia_casal_2v2 = False
            self.mult_def_casal_2v2 = 1.0

        def _lut_def_casal(self) -> float:
            d = orig_l_def(self)
            if getattr(self, "sintonia_casal_2v2", False):
                d *= getattr(self, "mult_def_casal_2v2", 1.0)
            return d

        cls_lut.__init__ = _lut_init_casal
        cls_lut.obter_def_efetiva = _lut_def_casal
        cls_lut._hook_casamento = True

    # 2. Detecta casal na mesma equipe APENAS quando modo == "2v2"
    cls_est_pvp = getattr(mod_pvp, "EstadoArenaPvP", None)
    if cls_est_pvp is not None and not getattr(
        cls_est_pvp, "_hook_casamento", False
    ):
        orig_e_init = cls_est_pvp.__init__

        def _est_pvp_init_casal(
            self,
            modo: str,
            equipe_azul: list,
            equipe_vermelha: list,
            aposta: int = 0,
        ):
            orig_e_init(self, modo, equipe_azul, equipe_vermelha, aposta=aposta)
            self.guarda_casal_disponivel = {"azul": False, "vermelha": False}

            if self.modo == "2v2":
                for nome_eq, lista_eq in (
                    ("azul", self.equipe_azul),
                    ("vermelha", self.equipe_vermelha),
                ):
                    if len(lista_eq) == 2:
                        a, b = lista_eq[0], lista_eq[1]
                        cas_a = getattr(a, "casamento_doc", None)
                        if (
                            not a.eh_ia
                            and not b.eh_ia
                            and isinstance(cas_a, dict)
                            and int(cas_a.get("conjuge_id", 0)) == b.uid
                        ):
                            nv_l = int(cas_a.get("nivel_laco", 1))
                            mult_d = calcular_mult_def_2v2_casal(nv_l)
                            a.sintonia_casal_2v2 = True
                            b.sintonia_casal_2v2 = True
                            a.mult_def_casal_2v2 = mult_d
                            b.mult_def_casal_2v2 = mult_d
                            self.guarda_casal_disponivel[nome_eq] = True
                            self.logs.append(
                                f"💍 **Sintonia de Casal:** **{a.nome}** & **{b.nome}** lutam unidos (`+DEF` e *Guarda Mútua 1x*)!"
                            )

        cls_est_pvp.__init__ = _est_pvp_init_casal
        cls_est_pvp._hook_casamento = True

    # 3. Guarda Mútua 1x em resolver_acao_arena (exclusivo 2x2)
    fn_res = getattr(mod_pvp, "resolver_acao_arena", None)
    if fn_res is not None and not getattr(fn_res, "_hook_casamento", False):
        def _resolver_com_guarda_casal(estado, ator, acao: str, alvo=None):
            alvo_real = alvo or estado.obter_alvo_atual(ator)
            hp_antes = alvo_real.hp_atual if alvo_real else 0

            fn_res(estado, ator, acao, alvo=alvo)

            if (
                estado.modo == "2v2"
                and alvo_real is not None
                and getattr(alvo_real, "sintonia_casal_2v2", False)
                and hp_antes > alvo_real.hp_atual
            ):
                eq_nome = alvo_real.equipe
                disp = getattr(estado, "guarda_casal_disponivel", {})
                if disp.get(eq_nome) and alvo_real.hp_atual <= round(
                    alvo_real.hp_max * 0.35
                ):
                    lista_eq = (
                        estado.equipe_azul
                        if eq_nome == "azul"
                        else estado.equipe_vermelha
                    )
                    parceiro = next(
                        (x for x in lista_eq if x.uid != alvo_real.uid and x.vivo),
                        None,
                    )
                    if parceiro and parceiro.hp_atual > round(
                        parceiro.hp_max * 0.40
                    ):
                        dano_sofrido = hp_antes - alvo_real.hp_atual
                        absorvido = min(
                            parceiro.hp_atual - 15,
                            max(4, round(dano_sofrido * 0.30)),
                        )
                        if absorvido > 0:
                            disp[eq_nome] = False
                            era_nocaute = alvo_real.hp_atual == 0
                            alvo_real.hp_atual = min(
                                alvo_real.hp_max, alvo_real.hp_atual + absorvido
                            )
                            parceiro.hp_atual -= absorvido
                            if era_nocaute and estado.logs and "nocauteado" in estado.logs[-1]:
                                estado.logs.pop()
                            estado.registrar_log(
                                f"💍 **Guarda do Casal!** **{parceiro.nome}** protegeu **{alvo_real.nome}** absorvendo **{absorvido}** de dano!"
                            )

        _resolver_com_guarda_casal._hook_casamento = True
        setattr(mod_pvp, "resolver_acao_arena", _resolver_com_guarda_casal)

    # 4. +35 XP de Laço ao concluir partida 2x2 juntos
    fn_fim = getattr(mod_pvp, "finalizar_partida_pvp", None)
    if fn_fim is not None and not getattr(fn_fim, "_hook_casamento", False):
        async def _finalizar_pvp_com_casal(
            db, estado, equipe_vencedora: str, motivo_extra: str = ""
        ):
            emb = await fn_fim(
                db, estado, equipe_vencedora, motivo_extra=motivo_extra
            )
            if estado.modo == "2v2" and db is not None:
                for lista_eq in (estado.equipe_azul, estado.equipe_vermelha):
                    if len(lista_eq) == 2 and getattr(
                        lista_eq[0], "sintonia_casal_2v2", False
                    ):
                        a, b = lista_eq[0], lista_eq[1]
                        _, subiu = await adicionar_xp_laco_ambos(
                            db, a.uid, b.uid, 35
                        )
                        txt_l = (
                            f"\n💍 **Laço de {a.nome} & {b.nome}:** `+35 XP de Laço`"
                            + (" *(🎉 Subiu de Nível!)*" if subiu > 0 else "")
                        )
                        if len(emb.description or "") + len(txt_l) <= 4096:
                            emb.description = (emb.description or "") + txt_l
            return emb

        _finalizar_pvp_com_casal._hook_casamento = True
        setattr(mod_pvp, "finalizar_partida_pvp", _finalizar_pvp_com_casal)


def _instalar_hook_perfil_casamento():
    for nome_mod in ("perfil", "registro"):
        mod_p = sys.modules.get(nome_mod)
        if mod_p is not None and hasattr(mod_p, "criar_embed_perfil"):
            fn_p = getattr(mod_p, "criar_embed_perfil")
            if not getattr(fn_p, "_hook_casamento_perfil", False):
                def _criar_w(fn_orig):
                    def _perfil_com_casamento(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return anexar_casamento_no_embed_perfil(emb, jogador)

                    _perfil_com_casamento.__dict__.update(
                        getattr(fn_orig, "__dict__", {})
                    )
                    _perfil_com_casamento._hook_casamento_perfil = True
                    return _perfil_com_casamento

                setattr(mod_p, "criar_embed_perfil", _criar_w(fn_p))


def instalar_hooks_casamento():
    _instalar_hook_loja_casamento()
    _instalar_hook_combate_casamento()
    _instalar_hook_pvp_casamento()
    _instalar_hook_perfil_casamento()


# =====================================================================
# COG PRINCIPAL (/CASAR, /CASAL E /DIVORCIO)
# =====================================================================


class Casamento(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_hooks_casamento()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_hooks_casamento()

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
        name="casar",
        description="Peça outro jogador em casamento usando um Par de Alianças de Piroxênio",
    )
    @app_commands.describe(
        parceiro="Jogador(a) a quem você deseja propor matrimônio"
    )
    @app_commands.checks.cooldown(1, 4.0, key=lambda i: i.user.id)
    async def casar(
        self, interaction: discord.Interaction, parceiro: discord.Member
    ):
        if parceiro.bot or parceiro.id == interaction.user.id:
            await interaction.response.send_message(
                "⚠️ Escolha outro jogador real do servidor para propor casamento!",
                ephemeral=True,
            )
            return

        if verificar_em_combate(interaction.user.id) or verificar_em_combate(
            parceiro.id
        ):
            await interaction.response.send_message(
                "⚔️ Você ou a pessoa escolhida está em uma luta ativa no momento!",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado (`MONGO_URI`).",
                ephemeral=True,
            )
            return

        await interaction.response.defer()
        instalar_hooks_casamento()

        d1 = await db.jogadores.find_one({"_id": interaction.user.id})
        d2 = await db.jogadores.find_one({"_id": parceiro.id})

        if not d1 or not (d1.get("raca") and d1.get("elemento")):
            await interaction.followup.send(
                "🏪 Desperte seu personagem primeiro usando `/iniciar`!"
            )
            return
        if not d2 or not (d2.get("raca") and d2.get("elemento")):
            await interaction.followup.send(
                f"🏪 **{parceiro.display_name}** ainda não despertou sua ficha em Lugunica (`/iniciar`)!"
            )
            return

        if jogador_esta_casado(d1):
            nome_atual = d1["casamento"].get("conjuge_nome", "alguém")
            await interaction.followup.send(
                f"💍 Você já é casado(a) com **{nome_atual}**! Veja em `/casal`."
            )
            return
        if jogador_esta_casado(d2):
            await interaction.followup.send(
                f"💍 **{parceiro.display_name}** já possui um matrimônio ativo em Lugunica!"
            )
            return

        agora = int(time.time())
        cd1 = int(d1.get("casamento_cooldown_ate_ts", 0))
        cd2 = int(d2.get("casamento_cooldown_ate_ts", 0))
        if cd1 > agora:
            await interaction.followup.send(
                f"⏳ Você se divorciou recentemente! Poderá casar novamente <t:{cd1}:R>."
            )
            return
        if cd2 > agora:
            await interaction.followup.send(
                f"⏳ **{parceiro.display_name}** está em período pós-divórcio e poderá casar <t:{cd2}:R>."
            )
            return

        inv1 = d1.get("inventario") or {}
        if int(inv1.get("alianca_piroxenio", 0)) < 1:
            await interaction.followup.send(
                "💍 Você precisa de **`1x Par de Alianças de Piroxênio`** na mochila para fazer o pedido!\n"
                "💡 Adquira na **`/loja`** (`650 🪙`) ou forje mais barato na **`/forja`** (`220 🪙` + materiais)."
            )
            return

        eh_proibido = d1.get("alinhamento", "cidadao") != d2.get(
            "alinhamento", "cidadao"
        )
        nota_proibido = (
            "\n🌓 **Amor Proibido:** *Um habitante do Reino e um devoto do Culto da Bruxa desafiam as leis do mundo!*"
            if eh_proibido
            else ""
        )

        embed = discord.Embed(
            title="💍 Pedido Oficial de Casamento em Lugunica!",
            description=(
                f"**{d1.get('nome', interaction.user.display_name)}** ergueu um **Par de Alianças de Piroxênio** "
                f"e pediu a mão de **{d2.get('nome', parceiro.display_name)}** em matrimônio!"
                f"{nota_proibido}\n\n"
                "⏳ *O pedido permanece aberto por 2 minutos abaixo.*"
            ),
            color=0x9B59B6 if eh_proibido else 0xE84393,
        )
        view = ViewPedidoCasamento(interaction.user, parceiro, eh_proibido)
        msg = await interaction.followup.send(
            content=f"💍 {parceiro.mention}, você recebeu um pedido de casamento!",
            embed=embed,
            view=view,
            wait=True,
        )
        view.mensagem = msg

    @app_commands.command(
        name="casal",
        description="Abra o painel do seu matrimônio, veja o Nível de Afeição, tenha momentos a dois e envie presentes",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def casal(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta atual antes de abrir o painel do casal!",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado (`MONGO_URI`).",
                ephemeral=True,
            )
            return

        await interaction.response.defer()
        instalar_hooks_casamento()

        jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        if not jogador or not (
            jogador.get("raca") and jogador.get("elemento")
        ):
            await interaction.followup.send(
                "🏪 Desperte seu personagem primeiro usando `/iniciar`!"
            )
            return

        if not jogador_esta_casado(jogador):
            await interaction.followup.send(
                embed=criar_embed_solteiro_guia(jogador)
            )
            return

        conj_id = int(jogador["casamento"]["conjuge_id"])
        conj_doc = await db.jogadores.find_one({"_id": conj_id})
        embed = criar_embed_painel_casal(jogador, conj_doc, interaction.user)
        view = ViewPainelCasal(interaction.user.id, jogador, conj_doc)
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="divorcio",
        description="Encerre seu matrimônio atual em Lugunica (aplica espera de 24h para novo casamento)",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def divorcio(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta atual primeiro!", ephemeral=True
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado (`MONGO_URI`).",
                ephemeral=True,
            )
            return

        await interaction.response.defer()
        jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        if not jogador or not jogador_esta_casado(jogador):
            await interaction.followup.send(
                "🕊️ Você não possui um casamento ativo no momento!"
            )
            return

        conj_id = int(jogador["casamento"]["conjuge_id"])
        conj_doc = await db.jogadores.find_one({"_id": conj_id})
        view = ViewPainelCasal(interaction.user.id, jogador, conj_doc)
        view._confirmando_divorcio = True
        view._montar_componentes()
        nome_par = jogador["casamento"].get("conjuge_nome", "seu par")
        await interaction.followup.send(
            content=(
                f"⚠️ **Confirmação de Divórcio:** Deseja encerrar sua união com **{nome_par}**? "
                "Ambos terão uma espera de **24h** antes de casar novamente."
            ),
            embed=criar_embed_painel_casal(jogador, conj_doc, interaction.user),
            view=view,
        )


async def _sincronizar_hooks_casamento_boot():
    for atraso in (0.5, 2.5, 5.5):
        await asyncio.sleep(atraso)
        instalar_hooks_casamento()


async def setup(bot: commands.Bot):
    await bot.add_cog(Casamento(bot))
    try:
        asyncio.create_task(_sincronizar_hooks_casamento_boot())
    except Exception:
        instalar_hooks_casamento()
