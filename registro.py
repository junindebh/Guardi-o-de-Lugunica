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


def verificar_em_combate(user_id: int) -> bool:
    try:
        import combate
        return combate.usuario_em_combate(user_id)
    except Exception:
        return False


RACAS = {
    "humano": {
        "nome": "Humano",
        "emoji": "👤",
        "hp": 100,
        "mana": 60,
        "ataque": 12,
        "defesa": 12,
        "espirito": 12,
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
        "espirito": 16,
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
        "espirito": 9,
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
        "espirito": 10,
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

GENEROS = {
    "homem": {
        "nome": "Homem",
        "emoji": "♂️",
        "titulo_cidadao": "Cidadão de Lugunica",
        "titulo_bispo": "Bispo do Pecado",
        "devoto_txt": "Devoto",
    },
    "mulher": {
        "nome": "Mulher",
        "emoji": "♀️",
        "titulo_cidadao": "Cidadã de Lugunica",
        "titulo_bispo": "Bispa do Pecado",
        "devoto_txt": "Devota",
    },
    "sem_genero": {
        "nome": "Sem Gênero",
        "emoji": "💠",
        "titulo_cidadao": "Habitante de Lugunica",
        "titulo_bispo": "Arauto do Pecado",
        "devoto_txt": "Seguidor(a)",
    },
}

ALINHAMENTOS = {
    "cidadao": {
        "nome": "Cidadão de Lugunica",
        "emoji": "🛡️",
        "resumo": (
            "Vive sob as leis do Reino do Dragão. Pode jurar lealdade aos **Acampamentos da Seleção Real**, "
            "despertar **Proteções Divinas** de Od Laguna e firmar contratos com **Espíritos** com facilidade."
        ),
    },
    "bispo": {
        "nome": "Bispo do Pecado",
        "emoji": "🌑",
        "resumo": (
            "Membro oculto do **Culto da Bruxa**. Escolhe uma **Bruxa do Pecado** para seguir, desperta "
            "**Autoridades**, recebe afinidade com o **Evangelho** e usa o *Miasma* para fortalecer poderes e submeter **Majus**."
        ),
    },
}

BRUXAS = {
    "echidna": {
        "nome": "Echidna",
        "titulo": "Bruxa da Ganância",
        "pecado": "Ganância",
        "emoji": "🦋",
        "cor": 0x95A5A6,
        "dadiva_nome": "Tomo da Sabedoria",
        "descricao": "Busca todo o saber do mundo. Amplia a sintonia com o Evangelho, o poder arcano e defesas de avareza.",
        "resumo_menu": "Pecado: Ganância • Sabedoria arcana, Evangelho e defesa",
    },
    "sekhmet": {
        "nome": "Sekhmet",
        "titulo": "Bruxa da Preguiça",
        "pecado": "Preguiça",
        "emoji": "🖐️",
        "cor": 0x8E44AD,
        "dadiva_nome": "Mão Invisível",
        "descricao": "Poder avassalador sem esforço físico. Permite manifestar golpes ocultos da Mão Invisível em batalha.",
        "resumo_menu": "Pecado: Preguiça • Golpes ocultos da Mão Invisível",
    },
    "minerva": {
        "nome": "Minerva",
        "titulo": "Bruxa da Ira",
        "pecado": "Ira",
        "emoji": "💢",
        "cor": 0xE74C3C,
        "dadiva_nome": "Fúria Distorcida",
        "descricao": "Lamenta o mundo com os punhos. Converte fúria e Miasma em impacto bruto e vigor regenerativo.",
        "resumo_menu": "Pecado: Ira • Converte fúria em impacto e regeneração",
    },
    "daphne": {
        "nome": "Daphne",
        "titulo": "Bruxa da Gula",
        "pecado": "Gula",
        "emoji": "🍽️",
        "cor": 0xD35400,
        "dadiva_nome": "Fome Insaciável",
        "descricao": "Criadora das Mabestas. Drena vitalidade das presas e concede aptidão natural para domar e controlar Majus.",
        "resumo_menu": "Pecado: Gula • Criadora das Mabestas; drena vigor e doma Majus",
    },
    "carmilla": {
        "nome": "Carmilla",
        "titulo": "Bruxa da Luxúria",
        "pecado": "Luxúria",
        "emoji": "🌹",
        "cor": 0xE84393,
        "dadiva_nome": "Noiva Sem Rosto",
        "descricao": "Cativa os sentidos de quem a encara, reduzindo a precisão e a força ofensiva dos inimigos.",
        "resumo_menu": "Pecado: Luxúria • Cativa inimigos reduzindo o ataque deles",
    },
    "typhon": {
        "nome": "Typhon",
        "titulo": "Bruxa da Soberba",
        "pecado": "Soberba",
        "emoji": "⚖️",
        "cor": 0x27AE60,
        "dadiva_nome": "Julgamento do Pecado",
        "descricao": "Julga os culpados sem hesitar, desferindo sentenças críticas que ignoram parte da defesa inimiga.",
        "resumo_menu": "Pecado: Soberba • Julgamento crítico que perfura defesas",
    },
    "satella": {
        "nome": "Satella",
        "titulo": "Bruxa da Inveja",
        "pecado": "Inveja",
        "emoji": "🌑",
        "cor": 0x5B2C6F,
        "dadiva_nome": "Sombras Devoradoras",
        "descricao": "A Bruxa mais temida de Lugunica. Fortalece o domínio sobre sombras, Miasma denso e Memória da Morte.",
        "resumo_menu": "Pecado: Inveja • Sombras devoradoras, Miasma e Retorno",
    },
    "pandora": {
        "nome": "Pandora",
        "titulo": "Bruxa da Vanglória",
        "pecado": "Vanglória",
        "emoji": "🕊️",
        "cor": 0x5DADE2,
        "dadiva_nome": "Reescrita da Ilusão",
        "descricao": "Guia oculta do Culto. Distorce fenômenos a seu favor para escapar de golpes fatais e alterar o destino.",
        "resumo_menu": "Pecado: Vanglória • Reescreve fenômenos para evitar danos",
    },
}

KIT_INICIAL_ITENS = {
    "appa": 3,
    "agua_espiritual": 2,
    "biscoito_viajante": 2,
    "pedra_magica": 0,
}

CHANCE_YIN = 0.02
CHANCE_YANG = 0.02
MAX_TENTATIVAS_YINYANG = 5


def ficha_esta_completa(jogador: Optional[dict]) -> bool:
    if not jogador:
        return False
    raca_ok = jogador.get("raca") in RACAS
    elem_ok = jogador.get("elemento") in ELEMENTOS
    gen_ok = jogador.get("genero") in GENEROS
    alin = jogador.get("alinhamento")
    if alin == "cidadao":
        alin_ok = True
    elif alin == "bispo":
        alin_ok = jogador.get("bruxa") in BRUXAS
    else:
        alin_ok = False
    return bool(raca_ok and elem_ok and gen_ok and alin_ok)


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
            "• ⚔️ **Caça e Evolução:** Enfrente Mabestas para ganhar **XP**, subir de **Nível** e distribuir **Pontos de Atributo**.\n"
            "• 🧬 **Raça e Portão (Gate):** Sua **Raça** define seus status e habilidade de Estamina; seu **Elemento** define sua magia.\n"
            "• ⚖️ **Luz ou Culto:** Viva como **Cidadão de Lugunica** (Seleção Real e Proteções Divinas) ou **Bispo do Pecado** (Bruxas, Evangelho e Autoridades).\n"
            "• 💀 **Retorno através da Morte:** Cair em batalha traz aprendizados de combate, mas acumula *Miasma*."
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
            f"`⚔️ ATQ {dados['ataque']} | 🛡️ DEF {dados['defesa']} | 🔮 ESP {dados['espirito']} | 💨 AGI {dados['agilidade']}`\n"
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
        description="Cada raça possui atributos iniciais próprios e uma habilidade única:\n\n"
        + "\n\n".join(linhas)
        + status_escolha,
        color=0x3498DB,
    )
    embed.set_footer(text="Criação de Personagem • Linhagem")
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
    embed.set_footer(text="Confirme seu elemento para avançar para a identidade do personagem!")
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
        "— toque em **Confirmar Escolha** para continuar!"
        if elemento_selecionado
        else "\n\n👇 *Abra o menu abaixo para escolher seu Elemento e depois confirme.*"
    )

    embed = discord.Embed(
        title="🔥 Etapa 3: Escolha o Elemento do seu Portão",
        description=intro + "\n\n".join(linhas) + status_escolha,
        color=0xE67E22,
    )
    embed.set_footer(text="Criação de Personagem • Afinidade Mágica")
    return embed


def criar_embed_escolha_genero(
    genero_selecionado: Optional[str] = None, atualizacao_ficha: bool = False
) -> discord.Embed:
    aviso_att = (
        "🔄 **Atualização da sua Ficha:** Seus níveis, moedas e atributos atuais serão mantidos! Falta apenas definir sua identidade e caminho em Lugunica.\n\n"
        if atualizacao_ficha
        else ""
    )

    linhas = []
    for chave, info in GENEROS.items():
        destaque = " 👈 *(Selecionado)*" if chave == genero_selecionado else ""
        linhas.append(
            f"{info['emoji']} **{info['nome']}**{destaque}\n"
            f"• Títulos no Reino / Culto: *{info['titulo_cidadao']}* ou *{info['titulo_bispo']}*"
        )

    status = (
        f"\n\n✅ **Selecionado:** {GENEROS[genero_selecionado]['emoji']} **{GENEROS[genero_selecionado]['nome']}** "
        "— toque em **Confirmar Escolha** para continuar!"
        if genero_selecionado
        else "\n\n👇 *Toque em uma das opções abaixo e depois confirme.*"
    )

    embed = discord.Embed(
        title="🪪 Etapa 4: Identidade do Personagem",
        description=(
            aviso_att
            + "Como o seu personagem será reconhecido nas terras de Lugunica? "
            "*(Esta escolha adapta seus títulos e diálogos, sem alterar seus status de combate.)*\n\n"
            + "\n\n".join(linhas)
            + status
        ),
        color=0x3498DB,
    )
    embed.set_footer(text="Criação de Personagem • Gênero")
    return embed


def criar_embed_escolha_alinhamento(
    genero_chave: str, alinhamento_selecionado: Optional[str] = None
) -> discord.Embed:
    gen = GENEROS.get(genero_chave, GENEROS["homem"])
    cid = ALINHAMENTOS["cidadao"]
    bis = ALINHAMENTOS["bispo"]

    dest_cid = " 👈 *(Selecionado)*" if alinhamento_selecionado == "cidadao" else ""
    dest_bis = " 👈 *(Selecionado)*" if alinhamento_selecionado == "bispo" else ""

    if alinhamento_selecionado == "cidadao":
        status = f"\n\n✅ **Selecionado:** 🛡️ **{gen['titulo_cidadao']}** — toque em **Confirmar Caminho** para finalizar sua ficha!"
    elif alinhamento_selecionado == "bispo":
        status = f"\n\n✅ **Selecionado:** 🌑 **{gen['titulo_bispo']}** — toque em **Confirmar Caminho** para escolher qual **Bruxa** você seguirá!"
    else:
        status = "\n\n👇 *Escolha seu destino nos botões abaixo e depois confirme.*"

    embed = discord.Embed(
        title="⚖️ Etapa 5: Qual Caminho Você Seguirá?",
        description=(
            "Diante das sombras e da glória deste novo mundo, dois destinos se abrem para você:\n\n"
            f"{cid['emoji']} **{gen['titulo_cidadao']}**{dest_cid}\n"
            f"{cid['resumo']}\n\n"
            f"{bis['emoji']} **{gen['titulo_bispo']} (Culto da Bruxa)**{dest_bis}\n"
            f"{bis['resumo']}"
            f"{status}"
        ),
        color=0x71368A if alinhamento_selecionado == "bispo" else 0x2ECC71,
    )
    embed.set_footer(text="Criação de Personagem • Alinhamento")
    return embed


def criar_embed_escolha_bruxa(bruxa_selecionada: Optional[str] = None) -> discord.Embed:
    linhas = []
    for chave, b in BRUXAS.items():
        destaque = " 👈 *(Selecionada)*" if chave == bruxa_selecionada else ""
        linhas.append(
            f"{b['emoji']} **{b['nome']} — {b['titulo']}**{destaque}\n"
            f"*Dádiva ({b['dadiva_nome']}):* {b['descricao']}"
        )

    if bruxa_selecionada and bruxa_selecionada in BRUXAS:
        b_sel = BRUXAS[bruxa_selecionada]
        status = (
            f"\n\n✅ **Juramento Selecionado:** {b_sel['emoji']} **{b_sel['nome']} ({b_sel['titulo']})** "
            "— toque em **Confirmar Juramento** para despertar no Culto!"
        )
        cor = b_sel["cor"]
    else:
        status = "\n\n👇 *Abra o menu abaixo para escolher qual Bruxa seguir e depois confirme.*"
        cor = 0x5B2C6F

    embed = discord.Embed(
        title="🌑 Juramento do Culto: Escolha sua Bruxa",
        description=(
            "O Miasma ecoa ao seu redor. Como Bispo do Pecado, escolha a qual **Bruxa** você entregará sua devoção:\n\n"
            + "\n\n".join(linhas)
            + status
        ),
        color=cor,
    )
    embed.set_footer(text="Culto da Bruxa • Escolha definitiva de Pecado e Autoridade")
    return embed


def criar_embed_perfil(jogador: dict, usuario_discord: discord.abc.User) -> discord.Embed:
    raca_info = RACAS.get(jogador.get("raca", ""), None)
    elem_info = ELEMENTOS.get(jogador.get("elemento", ""), None)
    gen_info = GENEROS.get(jogador.get("genero", ""), GENEROS["homem"])
    alin = jogador.get("alinhamento", "cidadao")
    bruxa_info = BRUXAS.get(jogador.get("bruxa", ""), None)

    if alin == "bispo" and bruxa_info:
        cor_embed = bruxa_info["cor"]
    elif elem_info:
        cor_embed = elem_info["cor"]
    else:
        cor_embed = 0x3498DB

    nivel = jogador.get("nivel", 1)
    xp = jogador.get("xp", 0)
    xp_prox = nivel * 100
    pontos_livres = jogador.get("pontos_livres", 0)

    embed = discord.Embed(
        title=f"📜 Perfil de {jogador.get('nome', usuario_discord.display_name)}",
        color=cor_embed,
    )
    embed.set_thumbnail(url=usuario_discord.display_avatar.url)

    texto_genero = (
        f"{gen_info['emoji']} {gen_info['nome']}"
        if jogador.get("genero") in GENEROS
        else "Indefinido"
    )
    texto_raca = (
        f"{raca_info['emoji']} {raca_info['nome']}" if raca_info else "Indefinida"
    )
    if elem_info:
        selo_raro = " ✨" if elem_info["raro"] else ""
        texto_elem = f"{elem_info['emoji']} {elem_info['nome']}{selo_raro}"
    else:
        texto_elem = "Indefinido"

    embed.add_field(name="🪪 Gênero", value=texto_genero, inline=True)
    embed.add_field(name="🧬 Raça", value=texto_raca, inline=True)
    embed.add_field(name="🔮 Portão", value=texto_elem, inline=True)

    aviso_pts = f"\n✨ `+{pontos_livres} pts (/atributos)`" if pontos_livres > 0 else ""
    embed.add_field(
        name="🏅 Rank / Nível",
        value=f"Nível {nivel} (`{xp}/{xp_prox} XP`){aviso_pts}",
        inline=True,
    )
    embed.add_field(
        name="🪙 Moedas",
        value=f"{jogador.get('moedas', 0)}",
        inline=True,
    )
    embed.add_field(
        name="🌑 Miasma",
        value=f"{jogador.get('miasma', 0)} *(💀 {jogador.get('mortes', 0)})*",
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
    est_max = jogador.get("estamina_max", 50)
    est_atual = jogador.get("estamina_atual", est_max)
    embed.add_field(
        name="⚡ Estamina",
        value=f"{est_atual}/{est_max}",
        inline=True,
    )

    if alin == "bispo" and bruxa_info:
        caminho_txt = (
            f"🌑 **{gen_info['titulo_bispo']} ({bruxa_info['pecado']})**\n"
            f"{bruxa_info['emoji']} *{gen_info['devoto_txt']} de **{bruxa_info['nome']}**, a {bruxa_info['titulo']}*"
        )
    else:
        caminho_txt = (
            f"🛡️ **{gen_info['titulo_cidadao']}**\n"
            "*Sob a proteção do Reino do Dragão e de Od Laguna*"
        )
    embed.add_field(name="⚖️ Caminho em Lugunica", value=caminho_txt, inline=False)

    atq = jogador.get("ataque", raca_info["ataque"] if raca_info else 10)
    defesa = jogador.get("defesa", raca_info["defesa"] if raca_info else 10)
    esp = jogador.get("espirito", raca_info["espirito"] if raca_info else 12)
    agi = jogador.get("agilidade", raca_info["agilidade"] if raca_info else 10)
    embed.add_field(
        name="⚔️ Atributos",
        value=f"ATQ: **{atq}** | DEF: **{defesa}** | ESP: **{esp}** | AGI: **{agi}**",
        inline=False,
    )

    if raca_info and elem_info:
        linhas_hab = [
            f"**Magia ({elem_info['magia_nome']}):** {elem_info['descricao']}",
            f"**Passiva ({raca_info['passiva_nome']}):** {raca_info['passiva_desc']}",
        ]
        if alin == "bispo" and bruxa_info:
            linhas_hab.append(
                f"**Dádiva da Bruxa ({bruxa_info['dadiva_nome']}):** {bruxa_info['descricao']}"
            )
        else:
            linhas_hab.append(
                "**Vocação Real:** Apto a despertar *Proteções Divinas*, contratos com *Espíritos* e ingressar na *Seleção Real*."
            )
        embed.add_field(
            name="✨ Habilidades & Juramento",
            value="\n".join(linhas_hab),
            inline=False,
        )

    return embed


async def finalizar_criacao_no_banco(
    db,
    usuario: discord.abc.User,
    raca_chave: str,
    elemento_chave: str,
    genero_chave: str,
    alinhamento_chave: str,
    bruxa_chave: Optional[str] = None,
) -> dict:
    raca = RACAS[raca_chave]
    elem = ELEMENTOS[elemento_chave]
    bruxa = BRUXAS.get(bruxa_chave) if alinhamento_chave == "bispo" and bruxa_chave else None

    atual = await db.jogadores.find_one({"_id": usuario.id}) or {}
    ja_tinha_status = bool(
        atual.get("criacao_concluida")
        and atual.get("raca") in RACAS
        and atual.get("elemento") in ELEMENTOS
    )

    if ja_tinha_status:
        # Preserva todo o progresso já obtido em /cacar e /atributos
        miasma_atual = atual.get("miasma", 0)
        if alinhamento_chave == "bispo" and miasma_atual < 1:
            miasma_atual = 1

        dados_set = {
            "nome": usuario.display_name,
            "raca": raca_chave,
            "elemento": elemento_chave,
            "genero": genero_chave,
            "alinhamento": alinhamento_chave,
            "bruxa": bruxa_chave if bruxa else None,
            "pecado": bruxa["pecado"] if bruxa else None,
            "dadiva_bruxa": bruxa["dadiva_nome"] if bruxa else None,
            "miasma": miasma_atual,
            "criacao_concluida": True,
        }
        if "estamina_max" not in atual:
            nv = atual.get("nivel", 1)
            dados_set["estamina_max"] = 50 + (nv - 1) * 2
            dados_set["estamina_atual"] = dados_set["estamina_max"]
        if "espirito" not in atual:
            nv = atual.get("nivel", 1)
            dados_set["espirito"] = raca["espirito"] + (nv - 1)
        if "inventario" not in atual:
            dados_set["inventario"] = dict(KIT_INICIAL_ITENS)
        if "pontos_livres" not in atual:
            dados_set["pontos_livres"] = 0
        if "mortes" not in atual:
            dados_set["mortes"] = 0
    else:
        nivel = atual.get("nivel", 1)
        xp = atual.get("xp", 0)
        moedas = atual.get("moedas", 0)

        hp_max = raca["hp"] + (nivel - 1) * 5
        mana_max = raca["mana"] + (nivel - 1) * 3
        estamina_max = 50 + (nivel - 1) * 2
        ataque = raca["ataque"]
        defesa = raca["defesa"]
        espirito = raca["espirito"]
        agilidade = raca["agilidade"]
        pontos_livres = atual.get("pontos_livres", (nivel - 1) * 4)
        miasma_inicial = max(atual.get("miasma", 0), 1 if alinhamento_chave == "bispo" else 0)

        dados_set = {
            "nome": usuario.display_name,
            "raca": raca_chave,
            "elemento": elemento_chave,
            "genero": genero_chave,
            "alinhamento": alinhamento_chave,
            "bruxa": bruxa_chave if bruxa else None,
            "pecado": bruxa["pecado"] if bruxa else None,
            "dadiva_bruxa": bruxa["dadiva_nome"] if bruxa else None,
            "nivel": nivel,
            "xp": xp,
            "moedas": moedas,
            "hp_max": hp_max,
            "hp_atual": hp_max,
            "mana_max": mana_max,
            "mana_atual": mana_max,
            "estamina_max": estamina_max,
            "estamina_atual": estamina_max,
            "ataque": ataque,
            "defesa": defesa,
            "espirito": espirito,
            "agilidade": agilidade,
            "pontos_livres": pontos_livres,
            "pontos_gastos": atual.get(
                "pontos_gastos",
                {
                    "vitalidade": 0,
                    "espirito": 0,
                    "ataque": 0,
                    "defesa": 0,
                    "agilidade": 0,
                },
            ),
            "inventario": atual.get("inventario", dict(KIT_INICIAL_ITENS)),
            "mortes": atual.get("mortes", 0),
            "miasma": miasma_inicial,
            "magia_inicial": elem["magia_nome"],
            "passiva": raca["passiva_nome"],
            "criacao_concluida": True,
        }

    await db.jogadores.update_one(
        {"_id": usuario.id},
        {
            "$set": dados_set,
            "$unset": {
                "raca_temp": "",
                "elemento_temp": "",
                "elemento_raro_temp": "",
                "genero_temp": "",
                "alinhamento_temp": "",
                "historico_roleta": "",
                "tentativa_raro_num": "",
            },
        },
        upsert=True,
    )

    ficha_completa = await db.jogadores.find_one({"_id": usuario.id})
    return ficha_completa or {**atual, **dados_set, "_id": usuario.id}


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
        await db.jogadores.update_one(
            {"_id": interaction.user.id},
            {
                "$set": {
                    "raca_temp": self.raca_chave,
                    "elemento_temp": self.elemento_raro,
                },
                "$unset": {"elemento_raro_temp": "", "tentativa_raro_num": ""},
            },
            upsert=True,
        )
        embed = criar_embed_escolha_genero(None, atualizacao_ficha=False)
        await interaction.edit_original_response(
            embed=embed,
            view=ViewEscolhaGenero(
                self.autor_id,
                self.raca_chave,
                self.elemento_raro,
                atualizacao_ficha=False,
            ),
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
        await db.jogadores.update_one(
            {"_id": interaction.user.id},
            {
                "$set": {
                    "raca_temp": self.raca_chave,
                    "elemento_temp": self.elemento_selecionado,
                }
            },
            upsert=True,
        )
        embed = criar_embed_escolha_genero(None, atualizacao_ficha=False)
        await interaction.edit_original_response(
            embed=embed,
            view=ViewEscolhaGenero(
                self.autor_id,
                self.raca_chave,
                self.elemento_selecionado,
                atualizacao_ficha=False,
            ),
        )


class ViewEscolhaGenero(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        raca_chave: str,
        elemento_chave: str,
        genero_selecionado: Optional[str] = None,
        atualizacao_ficha: bool = False,
    ):
        super().__init__(autor_id)
        self.raca_chave = raca_chave
        self.elemento_chave = elemento_chave
        self.genero_selecionado = genero_selecionado
        self.atualizacao_ficha = atualizacao_ficha
        self._atualizar_botoes()

    def _atualizar_botoes(self):
        self.btn_homem.style = (
            discord.ButtonStyle.primary
            if self.genero_selecionado == "homem"
            else discord.ButtonStyle.secondary
        )
        self.btn_mulher.style = (
            discord.ButtonStyle.primary
            if self.genero_selecionado == "mulher"
            else discord.ButtonStyle.secondary
        )
        self.btn_sem_genero.style = (
            discord.ButtonStyle.primary
            if self.genero_selecionado == "sem_genero"
            else discord.ButtonStyle.secondary
        )
        self.btn_confirmar.disabled = self.genero_selecionado is None

    async def _selecionar(self, interaction: discord.Interaction, chave: str):
        self.genero_selecionado = chave
        self._atualizar_botoes()
        embed = criar_embed_escolha_genero(
            self.genero_selecionado, self.atualizacao_ficha
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="Homem", emoji="♂️", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_homem(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._selecionar(interaction, "homem")

    @discord.ui.button(
        label="Mulher", emoji="♀️", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_mulher(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._selecionar(interaction, "mulher")

    @discord.ui.button(
        label="Sem Gênero", emoji="💠", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_sem_genero(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._selecionar(interaction, "sem_genero")

    @discord.ui.button(
        label="Confirmar Escolha",
        emoji="✅",
        style=discord.ButtonStyle.success,
        disabled=True,
        row=1,
    )
    async def btn_confirmar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not self.genero_selecionado:
            await interaction.response.defer()
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível no momento.", ephemeral=True
            )
            return

        await interaction.response.defer()
        await db.jogadores.update_one(
            {"_id": interaction.user.id},
            {
                "$set": {
                    "raca_temp": self.raca_chave,
                    "elemento_temp": self.elemento_chave,
                    "genero_temp": self.genero_selecionado,
                }
            },
            upsert=True,
        )
        embed = criar_embed_escolha_alinhamento(self.genero_selecionado, None)
        await interaction.edit_original_response(
            embed=embed,
            view=ViewEscolhaAlinhamento(
                self.autor_id,
                self.raca_chave,
                self.elemento_chave,
                self.genero_selecionado,
            ),
        )


class ViewEscolhaAlinhamento(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        raca_chave: str,
        elemento_chave: str,
        genero_chave: str,
        alinhamento_selecionado: Optional[str] = None,
    ):
        super().__init__(autor_id)
        self.raca_chave = raca_chave
        self.elemento_chave = elemento_chave
        self.genero_chave = genero_chave
        self.alinhamento_selecionado = alinhamento_selecionado
        self._atualizar_botoes()

    def _atualizar_botoes(self):
        gen = GENEROS.get(self.genero_chave, GENEROS["homem"])
        self.btn_cidadao.label = gen["titulo_cidadao"]
        self.btn_bispo.label = gen["titulo_bispo"]

        self.btn_cidadao.style = (
            discord.ButtonStyle.primary
            if self.alinhamento_selecionado == "cidadao"
            else discord.ButtonStyle.secondary
        )
        self.btn_bispo.style = (
            discord.ButtonStyle.danger
            if self.alinhamento_selecionado == "bispo"
            else discord.ButtonStyle.secondary
        )
        self.btn_confirmar.disabled = self.alinhamento_selecionado is None

    async def _selecionar(self, interaction: discord.Interaction, chave: str):
        self.alinhamento_selecionado = chave
        self._atualizar_botoes()
        embed = criar_embed_escolha_alinhamento(
            self.genero_chave, self.alinhamento_selecionado
        )
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(
        label="Cidadão de Lugunica",
        emoji="🛡️",
        style=discord.ButtonStyle.secondary,
        row=0,
    )
    async def btn_cidadao(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._selecionar(interaction, "cidadao")

    @discord.ui.button(
        label="Bispo do Pecado",
        emoji="🌑",
        style=discord.ButtonStyle.secondary,
        row=0,
    )
    async def btn_bispo(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._selecionar(interaction, "bispo")

    @discord.ui.button(
        label="Confirmar Caminho",
        emoji="✅",
        style=discord.ButtonStyle.success,
        disabled=True,
        row=1,
    )
    async def btn_confirmar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if not self.alinhamento_selecionado:
            await interaction.response.defer()
            return

        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta atual antes de concluir o registro!",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível no momento.", ephemeral=True
            )
            return

        await interaction.response.defer()

        if self.alinhamento_selecionado == "cidadao":
            ficha = await finalizar_criacao_no_banco(
                db,
                interaction.user,
                self.raca_chave,
                self.elemento_chave,
                self.genero_chave,
                "cidadao",
                None,
            )
            embed = criar_embed_perfil(ficha, interaction.user)
            await interaction.edit_original_response(
                content="🎉 **Seu despertar em Lugunica foi concluído!** Aqui está sua ficha:",
                embed=embed,
                view=None,
            )
            return

        await db.jogadores.update_one(
            {"_id": interaction.user.id},
            {
                "$set": {
                    "raca_temp": self.raca_chave,
                    "elemento_temp": self.elemento_chave,
                    "genero_temp": self.genero_chave,
                    "alinhamento_temp": "bispo",
                }
            },
            upsert=True,
        )
        embed = criar_embed_escolha_bruxa(None)
        await interaction.edit_original_response(
            embed=embed,
            view=ViewEscolhaBruxa(
                self.autor_id,
                self.raca_chave,
                self.elemento_chave,
                self.genero_chave,
            ),
        )


class MenuBruxa(discord.ui.Select):
    def __init__(self, bruxa_atual: Optional[str] = None):
        opcoes = [
            discord.SelectOption(
                label=f"{dados['nome']} — {dados['titulo']}",
                value=chave,
                emoji=dados["emoji"],
                description=dados["resumo_menu"],
                default=(chave == bruxa_atual),
            )
            for chave, dados in BRUXAS.items()
        ]
        super().__init__(
            placeholder="🌑 Toque aqui para escolher qual Bruxa seguir...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        view: ViewEscolhaBruxa = self.view
        view.bruxa_selecionada = self.values[0]
        for opt in self.options:
            opt.default = opt.value == view.bruxa_selecionada
        view.botao_confirmar.disabled = False
        embed = criar_embed_escolha_bruxa(view.bruxa_selecionada)
        await interaction.response.edit_message(embed=embed, view=view)


class ViewEscolhaBruxa(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        raca_chave: str,
        elemento_chave: str,
        genero_chave: str,
        bruxa_selecionada: Optional[str] = None,
    ):
        super().__init__(autor_id)
        self.raca_chave = raca_chave
        self.elemento_chave = elemento_chave
        self.genero_chave = genero_chave
        self.bruxa_selecionada = bruxa_selecionada

        self.menu_bruxa = MenuBruxa(bruxa_selecionada)
        self.add_item(self.menu_bruxa)

        self.botao_confirmar = discord.ui.Button(
            label="Confirmar Juramento",
            emoji="✅",
            style=discord.ButtonStyle.success,
            disabled=(bruxa_selecionada is None),
            row=1,
        )
        self.botao_confirmar.callback = self.confirmar_bruxa
        self.add_item(self.botao_confirmar)

        self.botao_voltar = discord.ui.Button(
            label="Voltar ao Caminho",
            emoji="↩️",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        self.botao_voltar.callback = self.voltar_alinhamento
        self.add_item(self.botao_voltar)

    async def voltar_alinhamento(self, interaction: discord.Interaction):
        db = obter_db()
        if db is not None:
            await interaction.response.defer()
            await db.jogadores.update_one(
                {"_id": interaction.user.id},
                {"$unset": {"alinhamento_temp": ""}},
            )
            embed = criar_embed_escolha_alinhamento(self.genero_chave, None)
            await interaction.edit_original_response(
                embed=embed,
                view=ViewEscolhaAlinhamento(
                    self.autor_id,
                    self.raca_chave,
                    self.elemento_chave,
                    self.genero_chave,
                ),
            )
        else:
            embed = criar_embed_escolha_alinhamento(self.genero_chave, None)
            await interaction.response.edit_message(
                embed=embed,
                view=ViewEscolhaAlinhamento(
                    self.autor_id,
                    self.raca_chave,
                    self.elemento_chave,
                    self.genero_chave,
                ),
            )

    async def confirmar_bruxa(self, interaction: discord.Interaction):
        if not self.bruxa_selecionada:
            await interaction.response.send_message(
                "Selecione uma Bruxa no menu antes de confirmar.", ephemeral=True
            )
            return

        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta atual antes de concluir o juramento!",
                ephemeral=True,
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
            db,
            interaction.user,
            self.raca_chave,
            self.elemento_chave,
            self.genero_chave,
            "bispo",
            self.bruxa_selecionada,
        )
        bruxa = BRUXAS[self.bruxa_selecionada]
        embed = criar_embed_perfil(ficha, interaction.user)
        await interaction.edit_original_response(
            content=(
                f"🌑 **O Culto acolheu seu juramento a {bruxa['nome']} ({bruxa['titulo']})!** "
                "Aqui está sua ficha:"
            ),
            embed=embed,
            view=None,
        )


def montar_etapa_criacao(
    usuario: discord.abc.User, jogador: Optional[dict]
) -> Tuple[discord.Embed, discord.ui.View]:
    jogador = jogador or {}

    raca_definida = (
        jogador.get("raca")
        if jogador.get("raca") in RACAS
        else jogador.get("raca_temp")
    )
    elem_definido = (
        jogador.get("elemento")
        if jogador.get("elemento") in ELEMENTOS
        else jogador.get("elemento_temp")
    )
    genero_definido = (
        jogador.get("genero")
        if jogador.get("genero") in GENEROS
        else jogador.get("genero_temp")
    )
    alinhamento_definido = (
        jogador.get("alinhamento")
        if jogador.get("alinhamento") in ALINHAMENTOS
        else jogador.get("alinhamento_temp")
    )

    ja_tinha_ficha = bool(
        jogador.get("criacao_concluida")
        and jogador.get("raca") in RACAS
        and jogador.get("elemento") in ELEMENTOS
    )

    # Se já escolheu Raça e Elemento (novo fluxo ou ficha antiga atualizando)
    if raca_definida in RACAS and elem_definido in ELEMENTOS:
        if genero_definido not in GENEROS:
            return (
                criar_embed_escolha_genero(None, atualizacao_ficha=ja_tinha_ficha),
                ViewEscolhaGenero(
                    usuario.id,
                    raca_definida,
                    elem_definido,
                    atualizacao_ficha=ja_tinha_ficha,
                ),
            )

        if alinhamento_definido == "bispo":
            return (
                criar_embed_escolha_bruxa(None),
                ViewEscolhaBruxa(
                    usuario.id, raca_definida, elem_definido, genero_definido
                ),
            )

        return (
            criar_embed_escolha_alinhamento(genero_definido, None),
            ViewEscolhaAlinhamento(
                usuario.id, raca_definida, elem_definido, genero_definido
            ),
        )

    raro_temp = jogador.get("elemento_raro_temp")
    if raca_definida in RACAS and raro_temp in ("yin", "yang"):
        tentativa_num = jogador.get("tentativa_raro_num", 1)
        return (
            criar_embed_raro_obtido(raro_temp, tentativa_num),
            ViewConfirmarRaro(usuario.id, raca_definida, raro_temp),
        )

    if raca_definida in RACAS:
        tentativas = jogador.get(
            "tentativas_yinyang_restantes", MAX_TENTATIVAS_YINYANG
        )
        historico = jogador.get("historico_roleta", [])
        if tentativas <= 0:
            return (
                criar_embed_escolha_elemento_comum(None, veio_da_roleta=True),
                ViewEscolhaElementoComum(
                    usuario.id, raca_definida, veio_da_roleta=True
                ),
            )
        return (
            criar_embed_roleta_yinyang(raca_definida, tentativas, historico),
            ViewRoletaYinYang(usuario.id, raca_definida, tentativas, historico),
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
        description="Saia da loja de conveniência e defina sua Raça, Portão, Gênero e Caminho em Lugunica",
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

        if ficha_esta_completa(jogador):
            embed = criar_embed_perfil(jogador, interaction.user)
            await interaction.followup.send(
                "✅ Você já concluiu todo o seu despertar em Lugunica!",
                embed=embed,
            )
            return

        embed, view = montar_etapa_criacao(interaction.user, jogador)
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="perfil",
        description="Exibe sua ficha completa, Raça, Portão, Caminho e status no Reino de Lugunica",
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

        if not ficha_esta_completa(jogador):
            if alvo.id != interaction.user.id:
                # Se o outro jogador já tiver ficha v1 (Raça e Elemento), mostra mesmo assim
                if jogador and jogador.get("raca") in RACAS and jogador.get("elemento") in ELEMENTOS:
                    embed = criar_embed_perfil(jogador, alvo)
                    await interaction.followup.send(embed=embed)
                    return
                await interaction.followup.send(
                    f"🏪 **{alvo.display_name}** ainda não concluiu seu despertar em Lugunica!"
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
