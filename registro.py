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
            f"*Dádiva ({b['dadiva_
