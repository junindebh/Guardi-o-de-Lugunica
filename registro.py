import asyncio
import os
import random
from typing import List, Optional, Tuple

import discord
from discord import app_commands
from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

try:
    from database import db as _db_externo
except ImportError:
    _db_externo = None

_cliente_mongo: Optional[AsyncIOMotorClient] = None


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


RACAS = {
    "humano": {
        "nome": "Humano",
        "emoji": "👤",
        "hp": 100,
        "mana": 60,
        "ataque": 12,
        "defesa": 12,
        "agilidade": 12,
        "passiva_nome": "Versatilidade",
        "passiva_desc": "Recebe +10% de XP e Moedas ao vencer combates.",
        "resumo_menu": "100 HP | 60 Mana • Equilibrado e +10% de XP/Moedas",
    },
    "meio_elfo": {
        "nome": "Meio-Elfo",
        "emoji": "🧝",
        "hp": 85,
        "mana": 90,
        "ataque": 10,
        "defesa": 10,
        "agilidade": 13,
        "passiva_nome": "Afinidade Espiritual",
        "passiva_desc": "Magias causam +15% de dano e regeneram Mana por turno.",
        "resumo_menu": "85 HP | 90 Mana • Dano mágico alto e regenera Mana",
    },
    "oni": {
        "nome": "Oni",
        "emoji": "👹",
        "hp": 125,
        "mana": 40,
        "ataque": 16,
        "defesa": 13,
        "agilidade": 10,
        "passiva_nome": "Chifre Desperto",
        "passiva_desc": "O Ataque físico sobe em +25% quando o HP cai abaixo de 50%.",
        "resumo_menu": "125 HP | 40 Mana • Alto ataque físico e Chifre Desperto",
    },
    "homem_fera": {
        "nome": "Homem-Fera",
        "emoji": "🐾",
        "hp": 95,
        "mana": 45,
        "ataque": 14,
        "defesa": 10,
        "agilidade": 16,
        "passiva_nome": "Instinto Selvagem",
        "passiva_desc": "Maior chance de acerto crítico e de esquiva em combate.",
        "resumo_menu": "95 HP | 45 Mana • Alta agilidade, crítico e esquiva",
    },
}

ELEMENTOS = {
    "fogo": {
        "nome": "Fogo",
        "emoji": "🔥",
        "raro": False,
        "cor": 0xE74C3C,
        "magia_nome": "Goa",
        "papel": "Dano Explosivo",
        "descricao": "Controla calor e gelo (estilo Emilia e Roswaal) para causar alto dano mágico direto.",
        "resumo_menu": "Magia: Goa • Controla calor/gelo para alto dano mágico",
    },
    "agua": {
        "nome": "Água",
        "emoji": "💧",
        "raro": False,
        "cor": 0x3498DB,
        "magia_nome": "Huma",
        "papel": "Sustentação e Cura",
        "descricao": "Recupera parte do próprio HP na luta e ataca com cristais d'água (estilo Felix e Rem).",
        "resumo_menu": "Magia: Huma • Cura parte do HP e ataca com água",
    },
    "vento": {
        "nome": "Vento",
        "emoji": "🌪️",
        "raro": False,
        "cor": 0x1ABC9C,
        "magia_nome": "Fura",
        "papel": "Velocidade Cortante",
        "descricao": "Dispara lâminas de ar velozes que ignoram parte da defesa inimiga (estilo Ram e Crusch).",
        "resumo_menu": "Magia: Fura • Lâminas de ar que ignoram parte da defesa",
    },
    "terra": {
        "nome": "Terra",
        "emoji": "🪨",
        "raro": False,
        "cor": 0xC27C0E,
        "magia_nome": "Dona",
        "papel": "Proteção Sísmica",
        "descricao": "Ataca com estacas de rocha e ergue uma barreira que reduz o próximo dano (estilo Otto).",
        "resumo_menu": "Magia: Dona • Ataca com rochas e reduz o próximo dano",
    },
    "yin": {
        "nome": "Yin (Sombra)",
        "emoji": "🌑",
        "raro": True,
        "cor": 0x71368A,
        "magia_nome": "Shamak",
        "papel": "Controle e Debuff Raro",
        "descricao": "Envolve o inimigo em névoa escura (estilo Beatrice e Subaru), reduzindo precisão e defesa.",
        "resumo_menu": "Magia: Shamak • Turva sentidos e reduz defesa inimiga",
    },
    "yang": {
        "nome": "Yang (Luz)",
        "emoji": "☀️",
        "raro": True,
        "cor": 0xF1C40F,
        "magia_nome": "Jiwald",
        "papel": "Luz Solar e Buff Raro",
        "descricao": "Dispara feixes de calor/luz (estilo Priscilla) e fortalece seu Ataque e Defesa.",
        "resumo_menu": "Magia: Jiwald • Raio de luz e bônus de Ataque/Defesa",
    },
}

CHANCE_YIN = 0.02
CHANCE_YANG = 0.02
MAX_TENTATIVAS_YINYANG = 5


def criar_embed_loja_conveniencia(nome_usuario: str) -> discord.Embed:
    embed = discord.Embed(
        title="🏪 Madrugada na Loja de Conveniência",
        description=(
            f"**{nome_usuario}**, as luzes frias da loja brilham na rua vazia. "
            "Você pega suas compras no caixa, caminha até a saída automática e "
            "esfrega os olhos pesados de sono...\n\n"
            "Toque no botão abaixo para sair pela porta."
        ),
        color=0x2C3E50,
    )
    embed.set_footer(text="Guardião de Lugunica • Prólogo")
    return embed


def criar_embed_explicacao_jogo() -> discord.Embed:
    embed = discord.Embed(
        title="🌌 Um Piscar de Olhos... Bem-vindo a Lugunica!",
        description=(
            "O asfalto escuro desaparece. Quando você abre os olhos, o sol forte ilumina "
            "ruas de pedra, carruagens puxadas por dragões terrestres e meio-humanos por toda parte!\n\n"
            "**Como funciona a sua jornada no RPG:**\n"
            "• ⚔️ **Caça e Evolução:** Enfrente Mabestas para ganhar **XP**, subir de **Nível** e juntar **Moedas**.\n"
            "• 🧬 **Raça e Portão (Gate):** Sua **Raça** define seus atributos físicos e passiva; seu **Elemento** define sua magia.\n"
            "• 🏕️ **Seleção Real e Poderes:** Entre em Acampamentos, compre itens e busque **Proteções Divinas** ou **Fatores de Bruxa**.\n"
            "• 💀 **Retorno através da Morte:** Cair em batalha traz aprendizados, mas deixa marcas de *Miasma*."
        ),
        color=0x5865F2,
    )
    embed.set_footer(text="Introdução • Toque abaixo para criar seu personagem")
    return embed


def criar_embed_escolha_raca(raca_selecionada: Optional[str] = None) -> discord.Embed:
    linhas = []
    for chave, dados in RACAS.items():
        destaque = " 👈 *(Selecionada)*" if chave == raca_selecionada else ""
        linhas.append(
            f"{dados['emoji']} **{dados['nome']}**{destaque}\n"
            f"`❤️ {dados['hp']} HP` • `💧 {dados['mana']} Mana` • "
            f"`⚔️ ATQ {dados['ataque']} | 🛡️ DEF {dados['defesa']} | 💨 AGI {dados['agilidade']}`\n"
            f"*Passiva ({dados['passiva_nome']}):* {dados['passiva_desc']}"
        )

    status_escolha = (
        f"\n\n✅ **Selecionado:** {RACAS[raca_selecionada]['emoji']} **{RACAS[raca_selecionada]['nome']}** "
        "— toque em **Confirmar Escolha** para continuar!"
        if raca_selecionada
        else "\n\n👇 *Abra o menu abaixo para selecionar sua Raça e depois confirme.*"
    )

    embed = discord.Embed(
        title="🧬 Etapa 1: Escolha sua Raça em Lugunica",
        description="Cada raça possui atributos iniciais próprios e uma habilidade passiva única:\n\n"
        + "\n\n".join(linhas)
        + status_escolha,
        color=0x3498DB,
    )
    embed.set_footer(text="Etapa 1 de 3 • Linhagem do Personagem")
    return embed


def criar_embed_roleta_yinyang(
    raca_chave: str, tentativas_restantes: int, historico: List[str]
) -> discord.Embed:
    raca = RACAS[raca_chave]
    yin = ELEMENTOS["yin"]
    yang = ELEMENTOS["yang"]

    bloco_historico = ""
    if historico:
        bloco_historico = "\n\n📜 **Resultados do Portão:**\n" + "\n".join(historico)

    embed = discord.Embed(
        title="🔮 Etapa 2: Despertar do Portão (Yin & Yang)",
        description=(
            f"Raça confirmada: {raca['emoji']} **{raca['nome']}**!\n\n"
            "Antes de escolher um elemento comum, você tem **5 tentativas** de despertar "
            "uma afinidade ancestral rara no seu Portão mágico:\n\n"
            f"{yin['emoji']} **{yin['nome']}** — *Magia: {yin['magia_nome']}*\n"
            f"{yin['descricao']}\n\n"
            f"{yang['emoji']} **{yang['nome']}** — *Magia: {yang['magia_nome']}*\n"
            f"{yang['descricao']}"
            f"{bloco_historico}\n\n"
            f"🎲 **Tentativas restantes:** `{tentativas_restantes}/{MAX_TENTATIVAS_YINYANG}`"
        ),
        color=0x9B59B6,
    )
    embed.set_footer(
        text="Se não sair Yin ou Yang nas 5 tentativas, você escolherá livremente entre os 4 elementos clássicos."
    )
    return embed


def criar_embed_raro_obtido(elemento_chave: str, tentativa_num: int) -> discord.Embed:
    elem = ELEMENTOS[elemento_chave]
    embed = discord.Embed(
        title=f"✨ AFINIDADE RARA DESPERTADA: {elem['emoji']} {elem['nome'].upper()}!",
        description=(
            f"Na **{tentativa_num}ª tentativa**, seu Portão brilhou intensamente e despertou uma magia rara em Lugunica!\n\n"
            f"**Elemento:** {elem['emoji']} **{elem['nome']}**\n"
            f"**Magia Inicial:** *{elem['magia_nome']}* ({elem['papel']})\n"
            f"**Efeito:** {elem['descricao']}\n\n"
            "Deseja manter essa afinidade rara na sua ficha ou prefere abrir mão dela para escolher um elemento comum?"
        ),
        color=elem["cor"],
    )
    embed.set_footer(text="Confirme para finalizar sua ficha!")
    return embed


def criar_embed_escolha_elemento_comum(
    elemento_selecionado: Optional[str] = None, veio_da_roleta: bool = True
) -> discord.Embed:
    chaves_comuns = ["fogo", "agua", "vento", "terra"]
    linhas = []
    for chave in chaves_comuns:
        dados = ELEMENTOS[chave]
        destaque = " 👈 *(Selecionado)*" if chave == elemento_selecionado else ""
        linhas.append(
            f"{dados['emoji']} **{dados['nome']}** — *Magia: {dados['magia_nome']}* ({dados['papel']}){destaque}\n"
            f"{dados['descricao']}"
        )

    intro = (
        "As 5 tentativas de Yin/Yang se encerraram e seu Portão estabilizou nos **quatro elementos clássicos** de Lugunica.\n\n"
        if veio_da_roleta
        else "Escolha livremente com qual dos **quatro elementos clássicos** o seu Portão terá afinidade.\n\n"
    )

    status_escolha = (
        f"\n\n✅ **Selecionado:** {ELEMENTOS[elemento_selecionado]['emoji']} **{ELEMENTOS[elemento_selecionado]['nome']}** "
        "— toque em **Confirmar Escolha** para concluir sua ficha!"
        if elemento_selecionado
        else "\n\n👇 *Abra o menu abaixo para escolher seu Elemento e depois confirme.*"
    )

    embed = discord.Embed(
        title="🔥 Etapa 3: Escolha o Elemento do seu Portão",
        description=intro + "\n\n".join(linhas) + status_escolha,
        color=0xE67E22,
    )
    embed.set_footer(text="Etapa 3 de 3 • Afinidade Mágica")
    return embed


def criar_embed_perfil(jogador: dict, usuario_discord: discord.abc.User) -> discord.Embed:
    raca_info = RACAS.get(jogador.get("raca", ""), None)
    elem_info = ELEMENTOS.get(jogador.get("elemento", ""), None)

    cor_embed = elem_info["cor"] if elem_info else discord.Color.blue()
    nivel = jogador.get("nivel", 1)
    xp = jogador.get("xp", 0)
    xp_prox = nivel * 100

    embed = discord.Embed(
        title=f"📜 Perfil de {jogador.get('nome', usuario_discord.display_name)}",
        color=cor_embed,
    )
    embed.set_thumbnail(url=usuario_discord.display_avatar.url)

    texto_raca = (
        f"{raca_info['emoji']} {raca_info['nome']}" if raca_info else "Indefinida"
    )
    if elem_info:
        selo_raro = " ✨" if elem_info["raro"] else ""
        texto_elem = f"{elem_info['emoji']} {elem_info['nome']}{selo_raro}"
    else:
        texto_elem = "Indefinido"

    embed.add_field(name="🧬 Raça", value=texto_raca, inline=True)
    embed.add_field(name="🔮 Portão", value=texto_elem, inline=True)
    embed.add_field(
        name="🏅 Rank / Nível",
        value=f"Nível {nivel} (`{xp}/{xp_prox} XP`)",
        inline=True,
    )
    embed.add_field(
        name="❤️ Vitalidade (HP)",
        value=f"{jogador.get('hp_atual', 100)}/{jogador.get('hp_max', 100)}",
        inline=True,
    )
    embed.add_field(
        name="💧 Mana",
        value=f"{jogador.get('mana_atual', 50)}/{jogador.get('mana_max', 50)}",
        inline=True,
    )
    embed.add_field(
        name="🪙 Moedas",
        value=f"{jogador.get('moedas', 0)}",
        inline=True,
    )

    atq = jogador.get("ataque", raca_info["ataque"] if raca_info else 10)
    defesa = jogador.get("defesa", raca_info["defesa"] if raca_info else 10)
    agi = jogador.get("agilidade", raca_info["agilidade"] if raca_info else 10)
    embed.add_field(
        name="⚔️ Atributos",
        value=f"ATQ: **{atq}** | DEF: **{defesa}** | AGI: **{agi}**",
        inline=False,
    )

    if raca_info and elem_info:
        embed.add_field(
            name="✨ Habilidades Iniciais",
            value=(
                f"**Magia ({elem_info['magia_nome']}):** {elem_info['descricao']}\n"
                f"**Passiva ({raca_info['passiva_nome']}):** {raca_info['passiva_desc']}"
            ),
            inline=False,
        )

    return embed


async def finalizar_criacao_no_banco(
    db, usuario: discord.abc.User, raca_chave: str, elemento_chave: str
) -> dict:
    raca = RACAS[raca_chave]
    elem = ELEMENTOS[elemento_chave]

    atual = await db.jogadores.find_one({"_id": usuario.id}) or {}
    nivel = atual.get("nivel", 1)
    xp = atual.get("xp", 0)
    moedas = atual.get("moedas", 0)

    hp_max = raca["hp"] + (nivel - 1) * 15
    mana_max = raca["mana"] + (nivel - 1) * 10
    ataque = raca["ataque"] + (nivel - 1) * 2
    defesa = raca["defesa"] + (nivel - 1) * 2
    agilidade = raca["agilidade"] + (nivel - 1) * 2

    dados_finais = {
        "nome": usuario.display_name,
        "raca": raca_chave,
        "elemento": elemento_chave,
        "nivel": nivel,
        "xp": xp,
        "moedas": moedas,
        "hp_max": hp_max,
        "hp_atual": hp_max,
        "mana_max": mana_max,
        "mana_atual": mana_max,
        "ataque": ataque,
        "defesa": defesa,
        "agilidade": agilidade,
        "magia_inicial": elem["magia_nome"],
        "passiva": raca["passiva_nome"],
        "criacao_concluida": True,
    }

    await db.jogadores.update_one(
        {"_id": usuario.id},
        {
            "$set": dados_finais,
            "$unset": {
                "raca_temp": "",
                "elemento_raro_temp": "",
                "historico_roleta": "",
                "tentativa_raro_num": "",
            },
        },
        upsert=True,
    )
    dados_finais["_id"] = usuario.id
    return dados_finais


class ViewBaseAutor(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 600):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem iniciou esta criação pode usar estes botões! Use `/iniciar` para começar a sua.",
                ephemeral=True,
            )
            return False
        return True


class ViewLojaConveniencia(ViewBaseAutor):
    def __init__(self, autor_id: int):
        super().__init__(autor_id)

    @discord.ui.button(
        label="Sair da Loja de Conveniência",
        emoji="🏪",
        style=discord.ButtonStyle.success,
    )
    async def botao_sair_loja(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        embed = criar_embed_explicacao_jogo()
        await interaction.response.edit_message(
            embed=embed, view=ViewExplicacaoJogo(self.autor_id)
        )


class ViewExplicacaoJogo(ViewBaseAutor):
    def __init__(self, autor_id: int):
        super().__init__(autor_id)

    @discord.ui.button(
        label="Criar Meu Personagem",
        emoji="⚔️",
        style=discord.ButtonStyle.primary,
    )
    async def botao_iniciar_ficha(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        embed = criar_embed_escolha_raca(None)
        await interaction.response.edit_message(
            embed=embed, view=ViewEscolhaRaca(self.autor_id)
        )


class MenuRaca(discord.ui.Select):
    def __init__(self, raca_atual: Optional[str] = None):
        opcoes = [
            discord.SelectOption(
                label=dados["nome"],
                value=chave,
                emoji=dados["emoji"],
                description=dados["resumo_menu"],
                default=(chave == raca_atual),
            )
            for chave, dados in RACAS.items()
        ]
        super().__init__(
            placeholder="🧬 Toque aqui para escolher sua Raça...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        view: ViewEscolhaRaca = self.view
        view.raca_selecionada = self.values[0]
        for opt in self.options:
            opt.default = opt.value == view.raca_selecionada
        view.botao_confirmar.disabled = False
        embed = criar_embed_escolha_raca(view.raca_selecionada)
        await interaction.response.edit_message(embed=embed, view=view)


class ViewEscolhaRaca(ViewBaseAutor):
    def __init__(self, autor_id: int, raca_selecionada: Optional[str] = None):
        super().__init__(autor_id)
        self.raca_selecionada = raca_selecionada
        self.menu_raca = MenuRaca(raca_selecionada)
        self.add_item(self.menu_raca)

        self.botao_confirmar = discord.ui.Button(
            label="Confirmar Escolha",
            emoji="✅",
            style=discord.ButtonStyle.success,
            disabled=(raca_selecionada is None),
            row=1,
        )
        self.botao_confirmar.callback = self.confirmar_raca
        self.add_item(self.botao_confirmar)

    async def confirmar_raca(self, interaction: discord.Interaction):
        if not self.raca_selecionada:
            await interaction.response.send_message(
                "Selecione uma raça no menu antes de confirmar.", ephemeral=True
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível no momento.", ephemeral=True
            )
            return

        await interaction.response.defer()

        jogador = await db.jogadores.find_one({"_id": interaction.user.id}) or {}
        tentativas = jogador.get(
            "tentativas_yinyang_restantes", MAX_TENTATIVAS_YINYANG
        )
        historico = jogador.get("historico_roleta", [])

        await db.jogadores.update_one(
            {"_id": interaction.user.id},
            {
                "$set": {
                    "nome": interaction.user.display_name,
                    "raca_temp": self.raca_selecionada,
                    "tentativas_yinyang_restantes": tentativas,
                    "historico_roleta": historico,
                }
            },
            upsert=True,
        )

        if tentativas <= 0:
            embed = criar_embed_escolha_elemento_comum(None, veio_da_roleta=True)
            nova_view = ViewEscolhaElementoComum(
                self.autor_id, self.raca_selecionada, veio_da_roleta=True
            )
        else:
            embed = criar_embed_roleta_yinyang(
                self.raca_selecionada, tentativas, historico
            )
            nova_view = ViewRoletaYinYang(
                self.autor_id, self.raca_selecionada, tentativas, historico
            )

        await interaction.edit_original_response(embed=embed, view=nova_view)


class ViewRoletaYinYang(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        raca_chave: str,
        tentativas_restantes: int,
        historico: Optional[List[str]] = None,
    ):
        super().__init__(autor_id)
        self.raca_chave = raca_chave
        self.tentativas_restantes = tentativas_restantes
        self.historico = list(historico or [])
        self._trava = asyncio.Lock()
        self._encerrada = False

        self.botao_girar = discord.ui.Button(
            label=f"Despertar Portão ({tentativas_restantes}/{MAX_TENTATIVAS_YINYANG})",
            emoji="🎲",
            style=discord.ButtonStyle.primary,
        )
        self.botao_girar.callback = self.girar_portao
        self.add_item(self.botao_girar)

    async def girar_portao(self, interaction: discord.Interaction):
        if self._trava.locked() or self._encerrada:
            await interaction.response.defer()
            return

        async with self._trava:
            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível no momento.", ephemeral=True
                )
                return

            await interaction.response.defer()

            jogador = await db.jogadores.find_one({"_id": interaction.user.id}) or {}
            restantes_db = jogador.get(
                "tentativas_yinyang_restantes", self.tentativas_restantes
            )

            if restantes_db <= 0:
                self._encerrada = True
                embed = criar_embed_escolha_elemento_comum(None, veio_da_roleta=True)
                await interaction.edit_original_response(
                    embed=embed,
                    view=ViewEscolhaElementoComum(
                        self.autor_id, self.raca_chave, veio_da_roleta=True
                    ),
                )
                return

            tentativa_atual = (MAX_TENTATIVAS_YINYANG - restantes_db) + 1
            novas_restantes = restantes_db - 1
            self.tentativas_restantes = novas_restantes

            sorteio = random.random()
            if sorteio < CHANCE_YIN:
                raro_obtido = "yin"
            elif sorteio < (CHANCE_YIN + CHANCE_YANG):
                raro_obtido = "yang"
            else:
                raro_obtido = None

            if raro_obtido:
                self._encerrada = True
                elem = ELEMENTOS[raro_obtido]
                self.historico.append(
                    f"• `{tentativa_atual}ª tentativa:` ✨ **{elem['emoji']} {elem['nome']} despertou!**"
                )
                await db.jogadores.update_one(
                    {"_id": interaction.user.id},
                    {
                        "$set": {
                            "tentativas_yinyang_restantes": novas_restantes,
                            "historico_roleta": self.historico,
                            "elemento_raro_temp": raro_obtido,
                            "tentativa_raro_num": tentativa_atual,
                        }
                    },
                    upsert=True,
                )
                embed = criar_embed_raro_obtido(raro_obtido, tentativa_atual)
                await interaction.edit_original_response(
                    embed=embed,
                    view=ViewConfirmarRaro(
                        self.autor_id, self.raca_chave, raro_obtido
                    ),
                )
                return

            self.historico.append(
                f"• `{tentativa_atual}ª tentativa:` 💨 Apenas mana comum circulou pelo Portão."
            )
            await db.jogadores.update_one(
                {"_id": interaction.user.id},
                {
                    "$set": {
                        "tentativas_yinyang_restantes": novas_restantes,
                        "historico_roleta": self.historico,
                    }
                },
                upsert=True,
            )

            if novas_restantes <= 0:
                self._encerrada = True
                embed = criar_embed_escolha_elemento_comum(None, veio_da_roleta=True)
                await interaction.edit_original_response(
                    embed=embed,
                    view=ViewEscolhaElementoComum(
                        self.autor_id, self.raca_chave, veio_da_roleta=True
                    ),
                )
            else:
                self.botao_girar.label = (
                    f"Despertar Portão ({novas_restantes}/{MAX_TENTATIVAS_YINYANG})"
                )
                embed = criar_embed_roleta_yinyang(
                    self.raca_chave, novas_restantes, self.historico
                )
                await interaction.edit_original_response(embed=embed, view=self)


class ViewConfirmarRaro(ViewBaseAutor):
    def __init__(self, autor_id: int, raca_chave: str, elemento_raro: str):
        super().__init__(autor_id)
        self.raca_chave = raca_chave
        self.elemento_raro = elemento_raro

    @discord.ui.button(
        label="Confirmar Elemento Raro",
        emoji="✅",
        style=discord.ButtonStyle.success,
    )
    async def confirmar_raro(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível no momento.", ephemeral=True
            )
            return

        await interaction.response.defer()
        ficha = await finalizar_criacao_no_banco(
            db, interaction.user, self.raca_chave, self.elemento_raro
        )
        embed = criar_embed_perfil(ficha, interaction.user)
        await interaction.edit_original_response(
            content="🎉 **Seu despertar em Lugunica foi concluído!** Aqui está sua ficha:",
            embed=embed,
            view=None,
        )

    @discord.ui.button(
        label="Escolher Elemento Comum",
        emoji="🔄",
        style=discord.ButtonStyle.secondary,
    )
    async def trocar_para_comum(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        db = obter_db()
        if db is not None:
            await interaction.response.defer()
            await db.jogadores.update_one(
                {"_id": interaction.user.id},
                {"$unset": {"elemento_raro_temp": "", "tentativa_raro_num": ""}},
            )
            embed = criar_embed_escolha_elemento_comum(None, veio_da_roleta=False)
            await interaction.edit_original_response(
                embed=embed,
                view=ViewEscolhaElementoComum(
                    self.autor_id, self.raca_chave, veio_da_roleta=False
                ),
            )
        else:
            embed = criar_embed_escolha_elemento_comum(None, veio_da_roleta=False)
            await interaction.response.edit_message(
                embed=embed,
                view=ViewEscolhaElementoComum(
                    self.autor_id, self.raca_chave, veio_da_roleta=False
                ),
            )


class MenuElementoComum(discord.ui.Select):
    def __init__(self, elemento_atual: Optional[str] = None):
        chaves_comuns = ["fogo", "agua", "vento", "terra"]
        opcoes = [
            discord.SelectOption(
                label=ELEMENTOS[chave]["nome"],
                value=chave,
                emoji=ELEMENTOS[chave]["emoji"],
                description=ELEMENTOS[chave]["resumo_menu"],
                default=(chave == elemento_atual),
            )
            for chave in chaves_comuns
        ]
        super().__init__(
            placeholder="🔥 Toque aqui para escolher seu Elemento...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        view: ViewEscolhaElementoComum = self.view
        view.elemento_selecionado = self.values[0]
        for opt in self.options:
            opt.default = opt.value == view.elemento_selecionado
        view.botao_confirmar.disabled = False
        embed = criar_embed_escolha_elemento_comum(
            view.elemento_selecionado, veio_da_roleta=view.veio_da_roleta
        )
        await interaction.response.edit_message(embed=embed, view=view)


class ViewEscolhaElementoComum(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        raca_chave: str,
        elemento_selecionado: Optional[str] = None,
        veio_da_roleta: bool = True,
    ):
        super().__init__(autor_id)
        self.raca_chave = raca_chave
        self.elemento_selecionado = elemento_selecionado
        self.veio_da_roleta = veio_da_roleta

        self.menu_elemento = MenuElementoComum(elemento_selecionado)
        self.add_item(self.menu_elemento)

        self.botao_confirmar = discord.ui.Button(
            label="Confirmar Escolha",
            emoji="✅",
            style=discord.ButtonStyle.success,
            disabled=(elemento_selecionado is None),
            row=1,
        )
        self.botao_confirmar.callback = self.confirmar_elemento
        self.add_item(self.botao_confirmar)

    async def confirmar_elemento(self, interaction: discord.Interaction):
        if not self.elemento_selecionado:
            await interaction.response.send_message(
                "Selecione um elemento no menu antes de confirmar.", ephemeral=True
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível no momento.", ephemeral=True
            )
            return

        await interaction.response.defer()
        ficha = await finalizar_criacao_no_banco(
            db, interaction.user, self.raca_chave, self.elemento_selecionado
        )
        embed = criar_embed_perfil(ficha, interaction.user)
        await interaction.edit_original_response(
            content="🎉 **Seu despertar em Lugunica foi concluído!** Aqui está sua ficha:",
            embed=embed,
            view=None,
        )


def montar_etapa_criacao(
    usuario: discord.abc.User, jogador: Optional[dict]
) -> Tuple[discord.Embed, discord.ui.View]:
    jogador = jogador or {}
    raca_temp = jogador.get("raca_temp")
    raro_temp = jogador.get("elemento_raro_temp")

    if raca_temp in RACAS and raro_temp in ("yin", "yang"):
        tentativa_num = jogador.get("tentativa_raro_num", 1)
        return (
            criar_embed_raro_obtido(raro_temp, tentativa_num),
            ViewConfirmarRaro(usuario.id, raca_temp, raro_temp),
        )

    if raca_temp in RACAS:
        tentativas = jogador.get(
            "tentativas_yinyang_restantes", MAX_TENTATIVAS_YINYANG
        )
        historico = jogador.get("historico_roleta", [])
        if tentativas <= 0:
            return (
                criar_embed_escolha_elemento_comum(None, veio_da_roleta=True),
                ViewEscolhaElementoComum(usuario.id, raca_temp, veio_da_roleta=True),
            )
        return (
            criar_embed_roleta_yinyang(raca_temp, tentativas, historico),
            ViewRoletaYinYang(usuario.id, raca_temp, tentativas, historico),
        )

    return (
        criar_embed_loja_conveniencia(usuario.display_name),
        ViewLojaConveniencia(usuario.id),
    )


class Registro(commands.Cog):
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
        name="iniciar",
        description="Saia da loja de conveniência e desperte sua Raça e Portão em Lugunica",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def iniciar(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique a variável `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return

        await interaction.response.defer()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao conectar ao MongoDB: `{erro}`"
            )
            return

        if jogador and (
            jogador.get("criacao_concluida")
            or (jogador.get("raca") and jogador.get("elemento"))
        ):
            embed = criar_embed_perfil(jogador, interaction.user)
            await interaction.followup.send(
                "✅ Você já saiu da loja de conveniência e despertou sua ficha em Lugunica!",
                embed=embed,
            )
            return

        embed, view = montar_etapa_criacao(interaction.user, jogador)
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="perfil",
        description="Exibe sua ficha completa, Raça, Portão e status no Reino de Lugunica",
    )
    @app_commands.describe(usuario="Veja o perfil de outro jogador (opcional)")
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def perfil(
        self,
        interaction: discord.Interaction,
        usuario: Optional[discord.Member] = None,
    ):
        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique a variável `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return

        await interaction.response.defer()
        alvo = usuario or interaction.user

        try:
            jogador = await db.jogadores.find_one({"_id": alvo.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao conectar ao MongoDB: `{erro}`"
            )
            return

        ficha_pronta = bool(
            jogador
            and (
                jogador.get("criacao_concluida")
                or (jogador.get("raca") and jogador.get("elemento"))
            )
        )

        if not ficha_pronta:
            if alvo.id != interaction.user.id:
                await interaction.followup.send(
                    f"🏪 **{alvo.display_name}** ainda não saiu da loja de conveniência para despertar em Lugunica!"
                )
                return

            embed, view = montar_etapa_criacao(interaction.user, jogador)
            await interaction.followup.send(embed=embed, view=view)
            return

        embed = criar_embed_perfil(jogador, alvo)
        await interaction.followup.send(embed=embed)


async def setup(bot: commands.Bot):
    if "perfil" in bot.extensions:
        await bot.unload_extension("perfil")
    elif "Perfil" in bot.cogs:
        await bot.remove_cog("Perfil")

    if bot.tree.get_command("perfil") is not None:
        bot.tree.remove_command("perfil")

    await bot.add_cog(Registro(bot))
