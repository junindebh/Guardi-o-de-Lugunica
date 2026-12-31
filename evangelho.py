import asyncio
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

PONTOS_POR_NIVEL = 4
COOLDOWN_TROCA_MISSAO = 45.0
_cooldown_missao: Dict[int, float] = {}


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


NOMES_REGIOES = {
    "arlam": "Floresta de Arlam",
    "estrada": "Estrada de Lugunica / Capital",
    "santuario": "Santuário",
    "pristella": "Pristella",
    "augria": "Dunas de Augria",
}


def regiao_por_nivel(nivel: int) -> str:
    if nivel <= 12:
        return "arlam"
    if nivel <= 24:
        return "estrada"
    if nivel <= 44:
        return "santuario"
    if nivel <= 69:
        return "pristella"
    return "augria"


BRUXAS_INFO = {
    "echidna": {
        "nome": "Echidna",
        "titulo": "Bruxa da Ganância",
        "pecado": "Ganância",
        "emoji": "🦋",
        "cor": 0x95A5A6,
        "dadiva_nome": "Tomo da Sabedoria",
        "resumo_menu": "Ganância • Escudo arcano, Mana e Previsão ampliada",
    },
    "sekhmet": {
        "nome": "Sekhmet",
        "titulo": "Bruxa da Preguiça",
        "pecado": "Preguiça",
        "emoji": "🖐️",
        "cor": 0x8E44AD,
        "dadiva_nome": "Mão Invisível",
        "resumo_menu": "Preguiça • Golpes extras da Mão Invisível na luta",
    },
    "minerva": {
        "nome": "Minerva",
        "titulo": "Bruxa da Ira",
        "pecado": "Ira",
        "emoji": "💢",
        "cor": 0xE74C3C,
        "dadiva_nome": "Fúria Distorcida",
        "resumo_menu": "Ira • Dano ampliado por Miasma e cura ao golpear",
    },
    "daphne": {
        "nome": "Daphne",
        "titulo": "Bruxa da Gula",
        "pecado": "Gula",
        "emoji": "🍽️",
        "cor": 0xD35400,
        "dadiva_nome": "Fome Insaciável",
        "resumo_menu": "Gula • Drena HP/Estamina e aptidão para domar Majus",
    },
    "carmilla": {
        "nome": "Carmilla",
        "titulo": "Bruxa da Luxúria",
        "pecado": "Luxúria",
        "emoji": "🌹",
        "cor": 0xE84393,
        "dadiva_nome": "Noiva Sem Rosto",
        "resumo_menu": "Luxúria • Cativa inimigos, reduzindo ataque e acerto",
    },
    "typhon": {
        "nome": "Typhon",
        "titulo": "Bruxa da Soberba",
        "pecado": "Soberba",
        "emoji": "⚖️",
        "cor": 0x27AE60,
        "dadiva_nome": "Julgamento do Pecado",
        "resumo_menu": "Soberba • Alta chance crítica e perfuração de defesa",
    },
    "satella": {
        "nome": "Satella",
        "titulo": "Bruxa da Inveja",
        "pecado": "Inveja",
        "emoji": "🌑",
        "cor": 0x5B2C6F,
        "dadiva_nome": "Sombras Devoradoras",
        "resumo_menu": "Inveja • Dano sombrio com Miasma e Memória da Morte",
    },
    "pandora": {
        "nome": "Pandora",
        "titulo": "Bruxa da Vanglória",
        "pecado": "Vanglória",
        "emoji": "🕊️",
        "cor": 0x5DADE2,
        "dadiva_nome": "Reescrita da Ilusão",
        "resumo_menu": "Vanglória • Chance de anular golpe fatal 1x por luta",
    },
}

AUTORIDADES = {
    "echidna": {
        "nome": "Autoridade da Ganância",
        "emoji": "🦋",
        "pecado": "Ganância",
        "descricao_nv": lambda nv: (
            f"Reduz o dano recebido em **{8 + nv * 2}%**, amplia a Previsão do Evangelho "
            f"em **+{4 + nv}%** e regenera **+{2 + nv} Mana** por turno."
        ),
    },
    "sekhmet": {
        "nome": "Autoridade da Preguiça (Mão Invisível)",
        "emoji": "🖐️",
        "pecado": "Preguiça",
        "descricao_nv": lambda nv: (
            f"Ao atacar com golpe, magia ou habilidade, tem **{22 + nv * 4}%** de chance "
            f"de invocar uma **Mão Invisível** causando **+{28 + nv * 6}%** de dano extra."
        ),
    },
    "minerva": {
        "nome": "Autoridade da Ira",
        "emoji": "💢",
        "pecado": "Ira",
        "descricao_nv": lambda nv: (
            f"Converte Miasma em até **+{12 + nv * 3}%** de dano e restaura "
            f"**{3 + nv}% do HP Máx** sempre que você golpeia o inimigo."
        ),
    },
    "daphne": {
        "nome": "Autoridade da Gula",
        "emoji": "🍽️",
        "pecado": "Gula",
        "descricao_nv": lambda nv: (
            f"Drena **{10 + nv * 3}%** do dano causado como HP, recupera **+{3 + nv} Estamina** "
            "por golpe ofensivo e concede aptidão natural para domar **Majus**."
        ),
    },
    "carmilla": {
        "nome": "Autoridade da Luxúria (Noiva Sem Rosto)",
        "emoji": "🌹",
        "pecado": "Luxúria",
        "descricao_nv": lambda nv: (
            f"Reduz o Ataque do inimigo em **{8 + nv * 2}%** e dá **{10 + nv * 2}%** de chance "
            "de a Mabesta hesitar hipnotizada e perder o turno."
        ),
    },
    "typhon": {
        "nome": "Autoridade da Soberba",
        "emoji": "⚖️",
        "pecado": "Soberba",
        "descricao_nv": lambda nv: (
            f"Concede **+{6 + nv * 2}%** de Chance Crítica e faz seus golpes críticos "
            f"causarem **+{12 + nv * 4}%** de dano de julgamento perfurante."
        ),
    },
    "satella": {
        "nome": "Autoridade da Inveja",
        "emoji": "🌑",
        "pecado": "Inveja",
        "descricao_nv": lambda nv: (
            f"canaliza Miasma para causar até **+{14 + nv * 4}%** de dano sombrio "
            "e fortalece a *Memória da Morte* para **+25% Dano / +18% Esquiva**."
        ),
    },
    "pandora": {
        "nome": "Autoridade da Vanglória",
        "emoji": "🕊️",
        "pecado": "Vanglória",
        "descricao_nv": lambda nv: (
            f"1x por combate, ao sofrer um golpe fatal, tem **{min(95, 45 + nv * 10)}%** de chance "
            f"de **reescrever o fenômeno**, anulando a morte com **{20 + nv * 3}% do HP**."
        ),
    },
}

PROTECOES_DIVINAS = {
    "espadachim": {
        "nome": "Proteção Divina do Mestre Espadachim",
        "emoji": "⚔️",
        "raridade": "Lendária",
        "peso": 6,
        "cor": 0xF1C40F,
        "descricao_nv": lambda nv: (
            f"Aumenta o dano de Ataques e Habilidades em **+{10 + nv * 3}%** "
            f"e concede **+{6 + nv}%** de Chance Crítica."
        ),
    },
    "fenix": {
        "nome": "Proteção Divina da Fênix",
        "emoji": "🔥",
        "raridade": "Lendária",
        "peso": 6,
        "cor": 0xE67E22,
        "descricao_nv": lambda nv: (
            f"1x por combate, ao cair a 0 HP, você renasce das cinzas com "
            f"**{25 + nv * 5}% do HP Máx** sem acionar o Retorno pela Morte."
        ),
    },
    "evasao_vento": {
        "nome": "Proteção Divina da Evasão de Vento",
        "emoji": "🌪️",
        "raridade": "Épica",
        "peso": 13,
        "cor": 0x1ABC9C,
        "descricao_nv": lambda nv: (
            f"Concede **+{7 + nv * 2}%** de Esquiva em combate e **+15%** de chance "
            "de escapar com sucesso ao usar Fugir."
        ),
    },
    "manipulacao_maju": {
        "nome": "Proteção Divina da Manipulação de Majus",
        "emoji": "🐺",
        "raridade": "Épica",
        "peso": 13,
        "cor": 0x9B59B6,
        "descricao_nv": lambda nv: (
            f"Mabestas hesitam diante de você (**-{8 + nv * 2}%** de dano recebido), "
            "**+12%** de chance de Pedra Mágica e aptidão para domar **Majus**."
        ),
    },
    "artes_espirituais": {
        "nome": "Proteção Divina da Afinidade Espiritual",
        "emoji": "✨",
        "raridade": "Épica",
        "peso": 14,
        "cor": 0x5DADE2,
        "descricao_nv": lambda nv: (
            f"Aumenta o poder das Magias do Portão em **+{10 + nv * 3}%**, reduz o custo "
            f"de Mana em **-{1 + (nv // 2)}** e facilita contratos com **Espíritos**."
        ),
    },
    "primeira_visao": {
        "nome": "Proteção Divina da Primeira Visão",
        "emoji": "⚡",
        "raridade": "Rara",
        "peso": 16,
        "cor": 0x3498DB,
        "descricao_nv": lambda nv: (
            "Garante esquiva automática contra o **1º ataque** inimigo na luta "
            f"e concede **+{10 + nv * 3}%** de dano no Turno 1."
        ),
    },
    "agua_curativa": {
        "nome": "Proteção Divina da Água Curativa",
        "emoji": "💧",
        "raridade": "Rara",
        "peso": 16,
        "cor": 0x2980B9,
        "descricao_nv": lambda nv: (
            f"Regenera **{3 + nv}% do HP Máx** ao fim de cada turno e amplia curas "
            f"de itens e magias em **+{15 + nv * 3}%**."
        ),
    },
    "sol_nascente": {
        "nome": "Proteção Divina do Sol",
        "emoji": "☀️",
        "raridade": "Rara",
        "peso": 16,
        "cor": 0xF39C12,
        "descricao_nv": lambda nv: (
            f"Fortalece seu Ataque e Defesa em **+{6 + nv * 2}%** sob a luz de Od Laguna "
            f"e concede **+{8 + nv * 2}%** de XP e Moedas em vitórias."
        ),
    },
}


def sortear_protecao_divina(excluir_id: Optional[str] = None) -> str:
    chaves = [k for k in PROTECOES_DIVINAS if k != excluir_id]
    pesos = [PROTECOES_DIVINAS[k]["peso"] for k in chaves]
    return random.choices(chaves, weights=pesos, k=1)[0]


def custo_evolucao_poder(nivel_atual: int) -> int:
    return nivel_atual + 1


def gerar_missao(nivel_jogador: int, para_bispo: bool = True) -> dict:
    reg_chave = regiao_por_nivel(nivel_jogador)
    reg_nome = NOMES_REGIOES[reg_chave]

    xp_base = round(55 + (nivel_jogador * 28) + ((nivel_jogador ** 1.15) * 5))
    moedas_base = round(35 + (nivel_jogador * 12))

    opcoes = [
        {
            "tipo": "abates_regiao",
            "regiao": reg_chave,
            "meta": 3,
            "titulo_bispo": "Presságio de Sangue",
            "desc_bispo": (
                f"*\"Três silhuetas cairão perante suas mãos em **{reg_nome}** antes que a página vire.\"*\n"
                f"• Derrote **3 inimigos** em **{reg_nome}** (ou região superior)."
            ),
            "titulo_cid": "Patrulha do Reino",
            "desc_cid": f"• Derrote **3 inimigos** em **{reg_nome}** (ou região superior) para proteger as rotas.",
            "mult": 1.0,
        },
        {
            "tipo": "vitoria_magia",
            "regiao": None,
            "meta": 2,
            "titulo_bispo": "Ecos do Portão Negro",
            "desc_bispo": (
                "*\"A mana deve transbordar duas vezes para saciar o livro.\"*\n"
                "• Vença **2 combates** utilizando sua **🔮 Magia** pelo menos uma vez."
            ),
            "titulo_cid": "Sintonia com Od Laguna",
            "desc_cid": "• Vença **2 combates** utilizando a **🔮 Magia** do seu Portão.",
            "mult": 0.95,
        },
        {
            "tipo": "vitoria_habilidade",
            "regiao": None,
            "meta": 2,
            "titulo_bispo": "Instinto Desperto",
            "desc_bispo": (
                "*\"Exiba a força do seu sangue em duas batalhas sem hesitar.\"*\n"
                "• Vença **2 combates** utilizando sua **⚡ Habilidade** de Raça."
            ),
            "titulo_cid": "Treinamento Marcial",
            "desc_cid": "• Vença **2 combates** utilizando sua **⚡ Habilidade** de Raça.",
            "mult": 0.95,
        },
        {
            "tipo": "sem_item",
            "regiao": None,
            "meta": 2,
            "titulo_bispo": "Provação da Avareza",
            "desc_bispo": (
                "*\"Não recorra a suprimentos mundanos; conquiste duas vitórias apenas com seu poder.\"*\n"
                "• Vença **2 combates** sem usar **🎒 Itens**."
            ),
            "titulo_cid": "Resistência de Cavaleiro",
            "desc_cid": "• Vença **2 combates** sem consumir **🎒 Itens** da mochila.",
            "mult": 1.05,
        },
        {
            "tipo": "abate_raro",
            "regiao": None,
            "meta": 1,
            "titulo_bispo": "Convergência da Anomalia",
            "desc_bispo": (
                "*\"Uma criatura incomum cruza os fios do destino. Destrua-a.\"*\n"
                "• Encontre e derrote **1 Mabesta Rara (`✨ [RARO]`)** em qualquer região."
            ),
            "titulo_cid": "Caçada de Elite",
            "desc_cid": "• Encontre e derrote **1 Mabesta Rara (`✨ [RARO]`)** em qualquer região.",
            "mult": 1.30,
        },
    ]

    pesos = [30, 22, 22, 16, 10]
    molde = random.choices(opcoes, weights=pesos, k=1)[0]

    return {
        "tipo": molde["tipo"],
        "regiao": molde["regiao"],
        "meta": molde["meta"],
        "progresso": 0,
        "titulo": molde["titulo_bispo"] if para_bispo else molde["titulo_cid"],
        "descricao": molde["desc_bispo"] if para_bispo else molde["desc_cid"],
        "xp": round(xp_base * molde["mult"]),
        "moedas": round(moedas_base * molde["mult"]),
    }


async def garantir_dados_evangelho(db, jogador: dict) -> dict:
    sets = {}
    alin = jogador.get("alinhamento", "cidadao")

    ev = jogador.get("evangelho")
    if not isinstance(ev, dict):
        ev = {
            "possui": (alin == "bispo"),
            "lacrado": False,
            "desperto": False,
            "rastrear_anomalias": False,
            "fragmentos_fator": 0,
            "profecias_concluidas": 0,
            "entregues_guarda": 0,
        }
        sets["evangelho"] = ev
    elif alin == "bispo" and not ev.get("possui"):
        ev = {**ev, "possui": True, "lacrado": False}
        sets["evangelho"] = ev

    od = jogador.get("od_laguna")
    if not isinstance(od, dict):
        od = {
            "favores": 1 if alin == "cidadao" else 0,
            "provacoes_concluidas": 0,
        }
        sets["od_laguna"] = od

    if "aptidao_maju" not in jogador:
        tem_gula = (
            alin == "bispo"
            and jogador.get("bruxa") == "daphne"
            and isinstance(jogador.get("autoridade"), dict)
        )
        tem_prot_maju = (
            isinstance(jogador.get("protecao_divina"), dict)
            and jogador["protecao_divina"].get("id") == "manipulacao_maju"
        )
        if tem_gula or tem_prot_maju:
            sets["aptidao_maju"] = True

    if sets:
        await db.jogadores.update_one({"_id": jogador["_id"]}, {"$set": sets})
        jogador = {**jogador, **sets}

    return jogador


def aplicar_ganho_xp_e_moedas(
    jogador: dict, xp_ganho: int, moedas_ganhas: int
) -> Tuple[dict, int]:
    nivel_atual = jogador.get("nivel", 1)
    xp_total = jogador.get("xp", 0) + xp_ganho
    moedas_total = jogador.get("moedas", 0) + moedas_ganhas

    niveis_subidos = 0
    while xp_total >= (nivel_atual * 100):
        xp_total -= nivel_atual * 100
        nivel_atual += 1
        niveis_subidos += 1

    pontos_livres = jogador.get("pontos_livres", 0) + (
        niveis_subidos * PONTOS_POR_NIVEL
    )
    hp_max = jogador.get("hp_max", 100) + (niveis_subidos * 5)
    mana_max = jogador.get("mana_max", 50) + (niveis_subidos * 3)
    est_max = jogador.get("estamina_max", 50) + (niveis_subidos * 2)

    campos_set = {
        "nivel": nivel_atual,
        "xp": xp_total,
        "moedas": moedas_total,
        "pontos_livres": pontos_livres,
        "hp_max": hp_max,
        "mana_max": mana_max,
        "estamina_max": est_max,
    }
    if niveis_subidos > 0:
        campos_set["hp_atual"] = hp_max
        campos_set["mana_atual"] = mana_max
        campos_set["estamina_atual"] = est_max

    return campos_set, niveis_subidos


# =====================================================================
# HOOKS USADOS PELO COMBATE.PY E PELO PERFIL (REGISTRO.PY)
# =====================================================================


def verificar_progresso_missao_combate(
    jogador: dict,
    regiao_chave: str,
    inimigo: dict,
    usou_magia: bool,
    usou_habilidade: bool,
    usou_item: bool,
) -> Tuple[Optional[str], Optional[dict], Optional[str]]:
    """
    Atualiza em memória e retorna (campo_mongo, nova_missao_dict, texto_resumo_vitoria).
    """
    alin = jogador.get("alinhamento", "cidadao")
    campo = "missao_evangelho" if alin == "bispo" else "missao_od"
    rotulo = "📖 Profecia do Evangelho" if alin == "bispo" else "✨ Provação de Od Laguna"
    cmd_resgate = "/evangelho" if alin == "bispo" else "/bencao"

    missao = jogador.get(campo)
    if not isinstance(missao, dict):
        return None, None, None

    meta = missao.get("meta", 1)
    atual = missao.get("progresso", 0)
    if atual >= meta:
        return (
            None,
            None,
            f"{rotulo}: **Concluída!** *(Resgate em `{cmd_resgate}`)*",
        )

    tipo = missao.get("tipo")
    avancou = False
    ordem_regioes = ["arlam", "estrada", "santuario", "pristella", "augria"]

    if tipo == "abates_regiao":
        alvo_reg = missao.get("regiao", "arlam")
        idx_atual = ordem_regioes.index(regiao_chave) if regiao_chave in ordem_regioes else 0
        idx_alvo = ordem_regioes.index(alvo_reg) if alvo_reg in ordem_regioes else 0
        if idx_atual >= idx_alvo:
            avancou = True
    elif tipo == "vitoria_magia" and usou_magia:
        avancou = True
    elif tipo == "vitoria_habilidade" and usou_habilidade:
        avancou = True
    elif tipo == "sem_item" and not usou_item:
        avancou = True
    elif tipo == "abate_raro" and inimigo.get("raro"):
        avancou = True

    if not avancou:
        return None, None, None

    novo_prog = min(meta, atual + 1)
    nova_missao = {**missao, "progresso": novo_prog}
    if novo_prog >= meta:
        texto = f"{rotulo}: **`{novo_prog}/{meta}` CONCLUÍDA!** *(Use `{cmd_resgate}`)*"
    else:
        texto = f"{rotulo}: `{novo_prog}/{meta}` *({missao.get('titulo', '')})*"

    return campo, nova_missao, texto


def processar_drop_evangelho_combate(
    jogador: dict, inimigo: dict
) -> Tuple[Optional[dict], Optional[str]]:
    """
    Rola drop de Evangelho Lacrado (para Cidadão) ou Página Negra/Fragmento (para Bispo).
    Retorna (dict_set_evangelho, texto_drop).
    """
    alin = jogador.get("alinhamento", "cidadao")
    ev = dict(jogador.get("evangelho") or {})

    eh_culto = "culto" in inimigo.get("id", "")
    eh_raro = bool(inimigo.get("raro"))

    if alin == "bispo":
        if not ev.get("desperto"):
            return None, None
        chance = 0.20 if eh_culto else (0.14 if eh_raro else 0.035)
        if random.random() < chance:
            ev["fragmentos_fator"] = ev.get("fragmentos_fator", 0) + 1
            return (
                ev,
                "🌑 **+1x Página do Evangelho** *(+1 Fragmento de Fator)*",
            )
        return None, None

    # Cidadão de Lugunica: só dropa um Evangelho Lacrado se não estiver segurando um
    if ev.get("possui") and ev.get("lacrado"):
        return None, None

    chance_livro = 0.18 if eh_culto else (0.10 if eh_raro else 0.035)
    if random.random() < chance_livro:
        ev["possui"] = True
        ev["lacrado"] = True
        return (
            ev,
            "📕 **Evangelho Negro Lacrado!** *(Use `/evangelho`)*",
        )

    return None, None


def anexar_resumo_no_embed_perfil(embed: discord.Embed, jogador: dict) -> discord.Embed:
    try:
        alin = jogador.get("alinhamento", "cidadao")
        linhas = []

        if alin == "bispo":
            ev = jogador.get("evangelho") or {}
            if ev.get("desperto"):
                modo = "🧭 Anomalias ON" if ev.get("rastrear_anomalias") else "👁️ Previsão Ativa"
                linhas.append(
                    f"📖 **Evangelho:** Desperto ({modo} • `{ev.get('fragmentos_fator', 0)}` Frag.)"
                )
            else:
                linhas.append("📕 **Evangelho:** Em Branco *(Desperte em `/evangelho`)*")

            aut = jogador.get("autoridade")
            bruxa_k = (aut.get("bruxa") if isinstance(aut, dict) else None) or jogador.get("bruxa")
            if isinstance(aut, dict) and bruxa_k in AUTORIDADES:
                info_a = AUTORIDADES[bruxa_k]
                nv_a = aut.get("nivel", 1)
                linhas.append(
                    f"{info_a['emoji']} **{info_a['nome']} (Nv. {nv_a}/5):** {info_a['descricao_nv'](nv_a)}"
                )
            else:
                linhas.append("🌑 **Autoridade:** Latente *(Desperte em `/evangelho`)*")
        else:
            ev = jogador.get("evangelho") or {}
            if ev.get("possui") and ev.get("lacrado"):
                linhas.append("📕 **Item Oculto:** Você carrega um *Evangelho Lacrado*! (`/evangelho`)")

            prot = jogador.get("protecao_divina")
            if isinstance(prot, dict) and prot.get("id") in PROTECOES_DIVINAS:
                info_p = PROTECOES_DIVINAS[prot["id"]]
                nv_p = prot.get("nivel", 1)
                linhas.append(
                    f"{info_p['emoji']} **{info_p['nome']} (Nv. {nv_p}/5):** {info_p['descricao_nv'](nv_p)}"
                )
            else:
                linhas.append("✨ **Proteção Divina:** Nenhuma ainda *(Use `/bencao`)*")

        if linhas and len(embed.fields) < 24:
            embed.add_field(
                name="📖 Evangelho & Poderes",
                value="\n".join(linhas),
                inline=False,
            )
    except Exception:
        pass
    return embed


def instalar_hook_perfil():
    mod_reg = sys.modules.get("registro")
    if mod_reg is not None and hasattr(mod_reg, "criar_embed_perfil"):
        fn_atual = getattr(mod_reg, "criar_embed_perfil")
        if not getattr(fn_atual, "_hook_evangelho", False):
            def _perfil_com_evangelho(jogador: dict, usuario_discord: discord.abc.User):
                emb = fn_atual(jogador, usuario_discord)
                return anexar_resumo_no_embed_perfil(emb, jogador)

            _perfil_com_evangelho._hook_evangelho = True
            setattr(mod_reg, "criar_embed_perfil", _perfil_com_evangelho)


# =====================================================================
# EMBEDS DO /EVANGELHO E /BENCAO
# =====================================================================


def criar_embed_evangelho_bispo(jogador: dict, usuario: discord.abc.User) -> discord.Embed:
    bruxa_k = jogador.get("bruxa", "satella")
    bruxa = BRUXAS_INFO.get(bruxa_k, BRUXAS_INFO["satella"])
    ev = jogador.get("evangelho") or {}
    desperto = bool(ev.get("desperto"))
    frags = ev.get("fragmentos_fator", 0)
    miasma = jogador.get("miasma", 1)

    if not desperto:
        embed = discord.Embed(
            title="📕 O Evangelho em Branco",
            description=(
                f"**{jogador.get('nome', usuario.display_name)}**, em suas mãos repousa um tomo de capa negra "
                "entregue pelo Culto da Bruxa. Suas páginas ainda estão vazias, aguardando ressoar "
                f"com o seu **Miasma** e o juramento a {bruxa['emoji']} **{bruxa['nome']} ({bruxa['titulo']})**.\n\n"
                "**Ao despertar o Evangelho você desbloqueia:**\n"
                "• 📜 **Profecias do Destino:** Missões ocultas que concedem XP, Moedas e *Fragmentos de Fator*.\n"
                "• 👁️ **Previsão em Combate:** Chance passiva de prever e anular totalmente golpes inimigos em `/cacar`.\n"
                "• 🧭 **Rastrear Anomalias:** Modo que atrai mais *Mabestas Raras (`✨`)* nas caçadas.\n"
                "• 🌑 **Despertar de Autoridade:** Recebe **+1 Fragmento de Fator** imediato para despertar sua Autoridade!"
            ),
            color=0x2C3E50,
        )
        embed.set_footer(text="Toque abaixo para despertar gratuitamente as escrituras do seu Evangelho!")
        return embed

    chance_prev = 16 if bruxa_k == "echidna" else 12
    rastreio_on = bool(ev.get("rastrear_anomalias"))

    embed = discord.Embed(
        title=f"📖 Evangelho do Culto — {bruxa['emoji']} {bruxa['pecado']}",
        description=(
            "*As letras negras se contorcem sobre o papel, revelando os passos que conduzem ao seu futuro desejado...*\n\n"
            f"🌑 **Fragmentos de Fator:** `{frags}` • "
            f"💀 **Miasma:** `{miasma}` • "
            f"📜 **Profecias Cumpridas:** `{ev.get('profecias_concluidas', 0)}`"
        ),
        color=bruxa["cor"],
    )

    embed.add_field(
        name="👁️ Dádivas do Livro Negro",
        value=(
            f"• **Previsão em Batalha:** `{chance_prev}%` de chance de prever e anular ataques inimigos.\n"
            f"• **Rastrear Anomalias:** {'🟢 **ATIVO** (`+15%` Mabestas Raras em `/cacar`)' if rastreio_on else '⚪ **Desativado** *(Foco normal de caça)*'}"
        ),
        inline=False,
    )

    aut = jogador.get("autoridade")
    info_aut = AUTORIDADES.get(bruxa_k, AUTORIDADES["satella"])
    if isinstance(aut, dict) and aut.get("nivel", 0) >= 1:
        nv = aut["nivel"]
        prox_txt = (
            f"Custo p/ Nv. {nv + 1}: `{custo_evolucao_poder(nv)}` Fragmentos"
            if nv < 5
            else "🌟 **NÍVEL MÁXIMO ALCANÇADO**"
        )
        embed.add_field(
            name=f"{info_aut['emoji']} {info_aut['nome']} — Nível {nv}/5",
            value=f"{info_aut['descricao_nv'](nv)}\n*{prox_txt}*",
            inline=False,
        )
    else:
        embed.add_field(
            name=f"{info_aut['emoji']} {info_aut['nome']} — Latente",
            value=(
                f"*Prévia (Nv. 1):* {info_aut['descricao_nv'](1)}\n"
                "🔓 **Custo para Despertar:** `1 Fragmento de Fator`"
            ),
            inline=False,
        )

    missao = jogador.get("missao_evangelho")
    if isinstance(missao, dict):
        prog = missao.get("progresso", 0)
        meta = missao.get("meta", 1)
        status_m = "✅ **PRONTA PARA RESGATE!**" if prog >= meta else f"⏳ Progresso: `{prog}/{meta}`"
        embed.add_field(
            name=f"📜 Profecia Atual: {missao.get('titulo', 'Escritura')}",
            value=(
                f"{missao.get('descricao', '')}\n"
                f"**Recompensa:** `+{missao.get('xp', 0)} XP` • `+{missao.get('moedas', 0)} Moedas` • `+1 Fragmento de Fator`\n"
                f"{status_m}"
            ),
            inline=False,
        )
    else:
        embed.add_field(
            name="📜 Profecia do Destino",
            value="*As páginas aguardam sua leitura. Toque em **Ler Nova Profecia** abaixo!*",
            inline=False,
        )

    embed.set_footer(text="Cumprir profecias em /cacar fortalece sua Autoridade no Culto da Bruxa.")
    return embed


def criar_embed_evangelho_cidadao(jogador: dict, usuario: discord.abc.User) -> discord.Embed:
    ev = jogador.get("evangelho") or {}
    possui_lacrado = bool(ev.get("possui") and ev.get("lacrado"))
    entregues = ev.get("entregues_guarda", 0)

    if not possui_lacrado:
        embed = discord.Embed(
            title="🛡️ Registros Proibidos de Lugunica",
            description=(
                f"**{jogador.get('nome', usuario.display_name)}**, como habitante leal do Reino do Dragão, "
                "você **não carrega um Evangelho** do Culto da Bruxa.\n\n"
                "• 📕 **Como encontrar um Evangelho?** Durante caçadas em `/cacar` (especialmente contra "
                "*Fanáticos do Culto* e *Mabestas Raras*), há uma pequena chance de encontrar um **Evangelho Negro Lacrado**.\n"
                "• ⚖️ **O que fazer se achar?** Você poderá entregá-lo à **Guarda Real** por recompensas e *Favores de Od Laguna*, "
                "vendê-lo no **Mercado Negro** por uma fortuna, ou **abri-lo e se corromper** em um *Bispo do Pecado*.\n\n"
                f"🏅 **Evangelhos já confiscados e entregues à Guarda:** `{entregues}`\n"
                "✨ **Seu Poder Real:** Use **`/bencao`** (ou o botão abaixo) para acessar suas **Proteções Divinas de Od Laguna**!"
            ),
            color=0x3498DB,
        )
        return embed

    nivel = jogador.get("nivel", 1)
    xp_guarda = round(80 + nivel * 35)
    moedas_guarda = round(65 + nivel * 18)
    moedas_mercado = round(moedas_guarda * 2.25)

    embed = discord.Embed(
        title="📕 ITEM PROIBIDO: Evangelho Negro Lacrado!",
        description=(
            "Você encontrou um **Evangelho do Culto da Bruxa** nas suas caçadas! "
            "Um sussurro frio parece emanar da capa escura. Qual será a sua decisão?\n\n"
            f"🛡️ **1. Entregar à Guarda Real**\n"
            f"Confisca o tomo com honra: recebe **`+{xp_guarda} XP`**, **`+{moedas_guarda} Moedas`** e **`+2 Favores de Od Laguna`** *(para `/bencao`)*.\n\n"
            f"💰 **2. Vender no Mercado Negro**\n"
            f"Negocia nos becos sem perguntas: recebe **`+{moedas_mercado} Moedas`** e **`+2x Pedras Mágicas`**.\n\n"
            "🌑 **3. Abrir e Ler o Evangelho (Trair o Reino)**\n"
            "⚠️ **Escolha Irreversível:** Você abandona a proteção de Od Laguna, escolhe uma **Bruxa do Pecado** "
            "e se torna permanentemente um **Bispo do Pecado** com o Evangelho já desperto e **+2 Fragmentos de Fator**!"
        ),
        color=0x71368A,
    )
    embed.set_footer(text="Escolha com sabedoria o destino deste livro proibido.")
    return embed


def criar_embed_bencao_cidadao(jogador: dict, usuario: discord.abc.User) -> discord.Embed:
    od = jogador.get("od_laguna") or {}
    favores = od.get("favores", 0)
    concluidas = od.get("provacoes_concluidas", 0)
    prot = jogador.get("protecao_divina")

    cor = 0x3498DB
    if isinstance(prot, dict) and prot.get("id") in PROTECOES_DIVINAS:
        cor = PROTECOES_DIVINAS[prot["id"]]["cor"]

    embed = discord.Embed(
        title="✨ Altar de Od Laguna — Proteções Divinas",
        description=(
            "*O berço das almas e da mana do mundo observa a sua jornada pelo Reino de Lugunica.*\n\n"
            f"🌟 **Favores de Od Laguna:** `{favores}` • "
            f"🏅 **Provações Reais Cumpridas:** `{concluidas}`"
        ),
        color=cor,
    )

    if isinstance(prot, dict) and prot.get("id") in PROTECOES_DIVINAS:
        p_info = PROTECOES_DIVINAS[prot["id"]]
        nv = prot.get("nivel", 1)
        prox_txt = (
            f"Custo p/ Nv. {nv + 1}: `{custo_evolucao_poder(nv)}` Favores  |  Nova Bênção: `2` Favores"
            if nv < 5
            else "🌟 **NÍVEL MÁXIMO ALCANÇADO**  |  Nova Bênção: `2` Favores"
        )
        embed.add_field(
            name=f"{p_info['emoji']} {p_info['nome']} [{p_info['raridade']}] — Nível {nv}/5",
            value=f"{p_info['descricao_nv'](nv)}\n*{prox_txt}*",
            inline=False,
        )
    else:
        embed.add_field(
            name="✨ Proteção Divina — Não Desperta",
            value=(
                "Você ainda não recebeu sua bênção natal de Od Laguna!\n"
                "🔓 **Custo do 1º Despertar:** `1 Favor de Od Laguna` *(Você já começa com 1 Favor gratuito!)*"
            ),
            inline=False,
        )

    missao = jogador.get("missao_od")
    if isinstance(missao, dict):
        prog = missao.get("progresso", 0)
        meta = missao.get("meta", 1)
        status_m = "✅ **PRONTA PARA RESGATE!**" if prog >= meta else f"⏳ Progresso: `{prog}/{meta}`"
        embed.add_field(
            name=f"📜 Provação Real: {missao.get('titulo', 'Missão')}",
            value=(
                f"{missao.get('descricao', '')}\n"
                f"**Recompensa:** `+{missao.get('xp', 0)} XP` • `+{missao.get('moedas', 0)} Moedas` • `+1 Favor de Od Laguna`\n"
                f"{status_m}"
            ),
            inline=False,
        )
    else:
        embed.add_field(
            name="📜 Provação da Guarda Real",
            value="*Nenhuma provação ativa. Toque em **Receber Provação** abaixo para ganhar Favores em `/cacar`!*",
            inline=False,
        )

    embed.set_footer(text="Raridades possíveis: Rara, Épica e Lendária (Mestre Espadachim / Fênix).")
    return embed


# =====================================================================
# VIEWS INTERATIVAS
# =====================================================================


class ViewBaseAutor(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem executou o comando pode interagir com este painel!",
                ephemeral=True,
            )
            return False
        return True


class ViewEvangelhoBispo(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self._trava = asyncio.Lock()
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        ev = self.jogador.get("evangelho") or {}

        if not ev.get("desperto"):
            btn_desp = discord.ui.Button(
                label="Despertar Páginas Negras",
                emoji="🌑",
                style=discord.ButtonStyle.danger,
                row=0,
            )
            btn_desp.callback = self.despertar_evangelho
            self.add_item(btn_desp)
            return

        missao = self.jogador.get("missao_evangelho")
        if not isinstance(missao, dict):
            btn_ler = discord.ui.Button(
                label="Ler Nova Profecia",
                emoji="📜",
                style=discord.ButtonStyle.primary,
                row=0,
            )
            btn_ler.callback = self.nova_profecia
            self.add_item(btn_ler)
        elif missao.get("progresso", 0) >= missao.get("meta", 1):
            btn_resg = discord.ui.Button(
                label="Cumprir Profecia (Resgatar)",
                emoji="✨",
                style=discord.ButtonStyle.success,
                row=0,
            )
            btn_resg.callback = self.resgatar_profecia
            self.add_item(btn_resg)
        else:
            btn_trocar = discord.ui.Button(
                label="Virar Página (Trocar)",
                emoji="🔄",
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            btn_trocar.callback = self.trocar_profecia
            self.add_item(btn_trocar)

        frags = ev.get("fragmentos_fator", 0)
        aut = self.jogador.get("autoridade")
        if not isinstance(aut, dict):
            btn_aut = discord.ui.Button(
                label="Despertar Autoridade (1 Frag.)",
                emoji="🌑",
                style=discord.ButtonStyle.danger,
                disabled=(frags < 1),
                row=0,
            )
            btn_aut.callback = self.evoluir_autoridade
            self.add_item(btn_aut)
        else:
            nv = aut.get("nivel", 1)
            if nv < 5:
                custo = custo_evolucao_poder(nv)
                btn_aut = discord.ui.Button(
                    label=f"Evoluir Autoridade ({custo} Frag.)",
                    emoji="⬆️",
                    style=discord.ButtonStyle.danger,
                    disabled=(frags < custo),
                    row=0,
                )
                btn_aut.callback = self.evoluir_autoridade
                self.add_item(btn_aut)

        rastreio = bool(ev.get("rastrear_anomalias"))
        btn_rast = discord.ui.Button(
            label=f"Anomalias: {'ON' if rastreio else 'OFF'}",
            emoji="🧭",
            style=(
                discord.ButtonStyle.success
                if rastreio
                else discord.ButtonStyle.secondary
            ),
            row=1,
        )
        btn_rast.callback = self.alternar_anomalias
        self.add_item(btn_rast)

    async def despertar_evangelho(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha atual antes de realizar o ritual!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_evangelho(db, atual)
            ev = dict(atual.get("evangelho") or {})

            if not ev.get("desperto"):
                ev["possui"] = True
                ev["lacrado"] = False
                ev["desperto"] = True
                ev["fragmentos_fator"] = ev.get("fragmentos_fator", 0) + 1
                nova_m = gerar_missao(atual.get("nivel", 1), para_bispo=True)
                await db.jogadores.update_one(
                    {"_id": self.autor_id},
                    {"$set": {"evangelho": ev, "missao_evangelho": nova_m}},
                )
                atual["evangelho"] = ev
                atual["missao_evangelho"] = nova_m

            self.jogador = atual
            self._montar_botoes()
            embed = criar_embed_evangelho_bispo(self.jogador, interaction.user)
            await interaction.edit_original_response(
                content="🌑 **As páginas negras despertaram! Você recebeu `+1 Fragmento de Fator`!**",
                embed=embed,
                view=self,
            )

    async def nova_profecia(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            nova_m = gerar_missao(atual.get("nivel", 1), para_bispo=True)
            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": {"missao_evangelho": nova_m}}
            )
            atual["missao_evangelho"] = nova_m
            self.jogador = atual
            self._montar_botoes()
            await interaction.edit_original_response(
                embed=criar_embed_evangelho_bispo(self.jogador, interaction.user),
                view=self,
            )

    async def trocar_profecia(self, interaction: discord.Interaction):
        agora = time.monotonic()
        rest = COOLDOWN_TROCA_MISSAO - (agora - _cooldown_missao.get(self.autor_id, 0.0))
        if rest > 0:
            await interaction.response.send_message(
                f"⏳ Aguarde `{rest:.0f}s` antes de virar a página do Evangelho novamente.",
                ephemeral=True,
            )
            return
        _cooldown_missao[self.autor_id] = agora
        await self.nova_profecia(interaction)

    async def resgatar_profecia(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de resgatar a profecia!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            missao = atual.get("missao_evangelho")
            if not isinstance(missao, dict) or missao.get("progresso", 0) < missao.get("meta", 1):
                self.jogador = atual
                self._montar_botoes()
                await interaction.edit_original_response(
                    embed=criar_embed_evangelho_bispo(self.jogador, interaction.user),
                    view=self,
                )
                return

            xp_g = missao.get("xp", 60)
            moedas_g = missao.get("moedas", 40)
            campos_xp, subiu = aplicar_ganho_xp_e_moedas(atual, xp_g, moedas_g)

            ev = dict(atual.get("evangelho") or {})
            ev["fragmentos_fator"] = ev.get("fragmentos_fator", 0) + 1
            ev["profecias_concluidas"] = ev.get("profecias_concluidas", 0) + 1

            prox_missao = gerar_missao(campos_xp["nivel"], para_bispo=True)
            campos_set = {
                **campos_xp,
                "evangelho": ev,
                "miasma": atual.get("miasma", 1) + 1,
                "missao_evangelho": prox_missao,
            }

            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": campos_set}
            )
            self.jogador = {**atual, **campos_set}
            self._montar_botoes()

            txt_up = (
                f" 🎉 **Subiu para o Nível {campos_xp['nivel']}!** (`+{subiu * PONTOS_POR_NIVEL}` pts em `/atributos`)"
                if subiu > 0
                else ""
            )
            await interaction.edit_original_response(
                content=(
                    f"✨ **Profecia cumprida!** Você ganhou `+{xp_g} XP`, `+{moedas_g} Moedas` "
                    f"e **`+1 Fragmento de Fator`**!{txt_up}"
                ),
                embed=criar_embed_evangelho_bispo(self.jogador, interaction.user),
                view=self,
            )

    async def evoluir_autoridade(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de despertar ou evoluir sua Autoridade!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return

            ev = dict(atual.get("evangelho") or {})
            frags = ev.get("fragmentos_fator", 0)
            bruxa_k = atual.get("bruxa", "satella")
            aut = atual.get("autoridade")

            if not isinstance(aut, dict):
                custo = 1
                novo_nv = 1
            else:
                nv_atual = aut.get("nivel", 1)
                if nv_atual >= 5:
                    return
                custo = custo_evolucao_poder(nv_atual)
                novo_nv = nv_atual + 1

            if frags < custo:
                await interaction.followup.send(
                    f"⚠️ Fragmentos insuficientes! Você precisa de `{custo}` Fragmento(s).",
                    ephemeral=True,
                )
                return

            ev["fragmentos_fator"] = frags - custo
            nova_aut = {"bruxa": bruxa_k, "nivel": novo_nv}
            campos_set = {"evangelho": ev, "autoridade": nova_aut}
            if bruxa_k == "daphne":
                campos_set["aptidao_maju"] = True

            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": campos_set}
            )
            self.jogador = {**atual, **campos_set}
            self._montar_botoes()

            info_a = AUTORIDADES.get(bruxa_k, AUTORIDADES["satella"])
            acao_txt = "despertou" if novo_nv == 1 else f"evoluiu para o Nível {novo_nv}"
            await interaction.edit_original_response(
                content=f"🌑 **Fator de Bruxa ressoou! {info_a['emoji']} {info_a['nome']} {acao_txt}!**",
                embed=criar_embed_evangelho_bispo(self.jogador, interaction.user),
                view=self,
            )

    async def alternar_anomalias(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            ev = dict(self.jogador.get("evangelho") or {})
            novo_estado = not bool(ev.get("rastrear_anomalias"))
            ev["rastrear_anomalias"] = novo_estado

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {"$set": {"evangelho.rastrear_anomalias": novo_estado}},
            )
            self.jogador["evangelho"] = ev
            self._montar_botoes()
            await interaction.edit_original_response(
                embed=criar_embed_evangelho_bispo(self.jogador, interaction.user),
                view=self,
            )


class MenuCorrupcaoBruxa(discord.ui.Select):
    def __init__(self, bruxa_atual: Optional[str] = None):
        opcoes = [
            discord.SelectOption(
                label=f"{dados['nome']} — {dados['titulo']}",
                value=chave,
                emoji=dados["emoji"],
                description=dados["resumo_menu"],
                default=(chave == bruxa_atual),
            )
            for chave, dados in BRUXAS_INFO.items()
        ]
        super().__init__(
            placeholder="🌑 Escolha a Bruxa a quem entregará sua alma...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        view: ViewCorromperParaBispo = self.view
        view.bruxa_selecionada = self.values[0]
        for opt in self.options:
            opt.default = opt.value == view.bruxa_selecionada
        view.btn_confirmar.disabled = False
        b = BRUXAS_INFO[view.bruxa_selecionada]
        info_a = AUTORIDADES[view.bruxa_selecionada]
        embed = discord.Embed(
            title="🌑 Juramento Proibido ao Evangelho",
            description=(
                "⚠️ **Atenção:** Ao confirmar, você deixará de ser Cidadão de Lugunica e perderá qualquer "
                "Proteção Divina de Od Laguna (convertida em Fragmentos extras do Fator de Bruxa).\n\n"
                f"**Bruxa Selecionada:** {b['emoji']} **{b['nome']} ({b['titulo']})**\n"
                f"**Autoridade ({info_a['nome']}):** {info_a['descricao_nv'](1)}"
            ),
            color=b["cor"],
        )
        await interaction.response.edit_message(embed=embed, view=view)


class ViewCorromperParaBispo(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self.bruxa_selecionada: Optional[str] = None
        self._trava = asyncio.Lock()

        self.add_item(MenuCorrupcaoBruxa(None))

        self.btn_confirmar = discord.ui.Button(
            label="Confirmar Traição e Virar Bispo",
            emoji="🌑",
            style=discord.ButtonStyle.danger,
            disabled=True,
            row=1,
        )
        self.btn_confirmar.callback = self.confirmar_corrupcao
        self.add_item(self.btn_confirmar)

        self.btn_cancelar = discord.ui.Button(
            label="Voltar",
            emoji="↩️",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        self.btn_cancelar.callback = self.voltar
        self.add_item(self.btn_cancelar)

    async def voltar(self, interaction: discord.Interaction):
        embed = criar_embed_evangelho_cidadao(self.jogador, interaction.user)
        await interaction.response.edit_message(
            embed=embed, view=ViewEvangelhoCidadao(self.autor_id, self.jogador)
        )

    async def confirmar_corrupcao(self, interaction: discord.Interaction):
        if not self.bruxa_selecionada or self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de realizar este juramento!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            ev = dict(atual.get("evangelho") or {})
            if not (ev.get("possui") and ev.get("lacrado")):
                await interaction.followup.send(
                    "⚠️ Este Evangelho Lacrado já foi utilizado!", ephemeral=True
                )
                return

            prot_antiga = atual.get("protecao_divina")
            bonus_frags = prot_antiga.get("nivel", 1) if isinstance(prot_antiga, dict) else 0

            b = BRUXAS_INFO[self.bruxa_selecionada]
            ev["possui"] = True
            ev["lacrado"] = False
            ev["desperto"] = True
            ev["fragmentos_fator"] = ev.get("fragmentos_fator", 0) + 2 + bonus_frags

            nova_missao = gerar_missao(atual.get("nivel", 1), para_bispo=True)
            campos_set = {
                "alinhamento": "bispo",
                "bruxa": self.bruxa_selecionada,
                "pecado": b["pecado"],
                "dadiva_bruxa": b["dadiva_nome"],
                "miasma": atual.get("miasma", 0) + 2,
                "evangelho": ev,
                "missao_evangelho": nova_missao,
                "aptidao_maju": (self.bruxa_selecionada == "daphne"),
            }

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$set": campos_set,
                    "$unset": {"protecao_divina": "", "missao_od": ""},
                },
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or {
                **atual,
                **campos_set,
            }
            embed_bispo = criar_embed_evangelho_bispo(ficha_nova, interaction.user)
            await interaction.edit_original_response(
                content=(
                    f"🌑 **Você abriu o Evangelho e jurou devoção a {b['nome']} ({b['titulo']})!** "
                    f"Recebeu **`+{2 + bonus_frags}` Fragmentos de Fator**!"
                ),
                embed=embed_bispo,
                view=ViewEvangelhoBispo(self.autor_id, ficha_nova),
            )


class ViewEvangelhoCidadao(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self._trava = asyncio.Lock()
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        ev = self.jogador.get("evangelho") or {}
        possui_lacrado = bool(ev.get("possui") and ev.get("lacrado"))

        if possui_lacrado:
            btn_guarda = discord.ui.Button(
                label="Entregar à Guarda Real",
                emoji="🛡️",
                style=discord.ButtonStyle.success,
                row=0,
            )
            btn_guarda.callback = self.entregar_guarda
            self.add_item(btn_guarda)

            btn_merc = discord.ui.Button(
                label="Vender no Mercado Negro",
                emoji="💰",
                style=discord.ButtonStyle.primary,
                row=0,
            )
            btn_merc.callback = self.vender_mercado
            self.add_item(btn_merc)

            btn_ler = discord.ui.Button(
                label="Ler o Evangelho (Virar Bispo)",
                emoji="🌑",
                style=discord.ButtonStyle.danger,
                row=1,
            )
            btn_ler.callback = self.abrir_menu_corrupcao
            self.add_item(btn_ler)
        else:
            btn_od = discord.ui.Button(
                label="Abrir Altar de Od Laguna (/bencao)",
                emoji="✨",
                style=discord.ButtonStyle.primary,
                row=0,
            )
            btn_od.callback = self.ir_para_bencao
            self.add_item(btn_od)

    async def ir_para_bencao(self, interaction: discord.Interaction):
        embed = criar_embed_bencao_cidadao(self.jogador, interaction.user)
        await interaction.response.edit_message(
            embed=embed, view=ViewBencaoCidadao(self.autor_id, self.jogador)
        )

    async def abrir_menu_corrupcao(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="🌑 Abrir as Páginas Proibidas...",
            description=(
                "As sombras do livro sussurram no seu coração. Se decidir trair o Reino de Lugunica, "
                "selecione no menu abaixo a qual **Bruxa do Pecado** você entregará sua alma:"
            ),
            color=0x5B2C6F,
        )
        await interaction.response.edit_message(
            embed=embed,
            view=ViewCorromperParaBispo(self.autor_id, self.jogador),
        )

    async def entregar_guarda(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de ir à Guarda Real!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_evangelho(db, atual)
            ev = dict(atual.get("evangelho") or {})
            if not (ev.get("possui") and ev.get("lacrado")):
                return

            nivel = atual.get("nivel", 1)
            xp_g = round(80 + nivel * 35)
            moedas_g = round(65 + nivel * 18)
            campos_xp, subiu = aplicar_ganho_xp_e_moedas(atual, xp_g, moedas_g)

            ev["possui"] = False
            ev["lacrado"] = False
            ev["entregues_guarda"] = ev.get("entregues_guarda", 0) + 1

            od = dict(atual.get("od_laguna") or {})
            od["favores"] = od.get("favores", 0) + 2

            campos_set = {**campos_xp, "evangelho": ev, "od_laguna": od}
            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": campos_set}
            )
            self.jogador = {**atual, **campos_set}
            self._montar_botoes()

            txt_up = f" 🎉 **Subiu para o Nível {campos_xp['nivel']}!**" if subiu > 0 else ""
            await interaction.edit_original_response(
                content=(
                    f"🛡️ **Evangelho confiscado pela Guarda Real!** Você recebeu `+{xp_g} XP`, "
                    f"`+{moedas_g} Moedas` e **`+2 Favores de Od Laguna`**!{txt_up}"
                ),
                embed=criar_embed_evangelho_cidadao(self.jogador, interaction.user),
                view=self,
            )

    async def vender_mercado(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de negociar no Mercado Negro!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_evangelho(db, atual)
            ev = dict(atual.get("evangelho") or {})
            if not (ev.get("possui") and ev.get("lacrado")):
                return

            nivel = atual.get("nivel", 1)
            moedas_guarda = round(65 + nivel * 18)
            moedas_merc = round(moedas_guarda * 2.25)

            ev["possui"] = False
            ev["lacrado"] = False
            inv = dict(atual.get("inventario") or {})
            inv["pedra_magica"] = inv.get("pedra_magica", 0) + 2

            campos_set = {
                "moedas": atual.get("moedas", 0) + moedas_merc,
                "inventario": inv,
                "evangelho": ev,
            }
            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": campos_set}
            )
            self.jogador = {**atual, **campos_set}
            self._montar_botoes()

            await interaction.edit_original_response(
                content=(
                    f"💰 **Negócio fechado nas sombras!** Você vendeu o tomo por "
                    f"**`+{moedas_merc} Moedas`** e **`+2x Pedras Mágicas`**!"
                ),
                embed=criar_embed_evangelho_cidadao(self.jogador, interaction.user),
                view=self,
            )


class ViewBencaoCidadao(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self._trava = asyncio.Lock()
        self._confirmando_reroll = False
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        od = self.jogador.get("od_laguna") or {}
        favores = od.get("favores", 0)
        prot = self.jogador.get("protecao_divina")

        if self._confirmando_reroll:
            btn_sim = discord.ui.Button(
                label="Confirmar Nova Bênção (-2 Favores)",
                emoji="🎲",
                style=discord.ButtonStyle.danger,
                row=0,
            )
            btn_sim.callback = self.executar_reroll
            self.add_item(btn_sim)

            btn_nao = discord.ui.Button(
                label="Cancelar",
                emoji="↩️",
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            btn_nao.callback = self.cancelar_reroll
            self.add_item(btn_nao)
            return

        if not isinstance(prot, dict) or prot.get("id") not in PROTECOES_DIVINAS:
            btn_desp = discord.ui.Button(
                label="Receber Bênção (1 Favor)",
                emoji="✨",
                style=discord.ButtonStyle.success,
                disabled=(favores < 1),
                row=0,
            )
            btn_desp.callback = self.despertar_protecao
            self.add_item(btn_desp)
        else:
            nv = prot.get("nivel", 1)
            if nv < 5:
                custo = custo_evolucao_poder(nv)
                btn_up = discord.ui.Button(
                    label=f"Fortalecer ({custo} Favores)",
                    emoji="⬆️",
                    style=discord.ButtonStyle.success,
                    disabled=(favores < custo),
                    row=0,
                )
                btn_up.callback = self.evoluir_protecao
                self.add_item(btn_up)

            btn_reroll = discord.ui.Button(
                label="Nova Bênção (2 Favores)",
                emoji="🎲",
                style=discord.ButtonStyle.secondary,
                disabled=(favores < 2),
                row=0,
            )
            btn_reroll.callback = self.pedir_confirmacao_reroll
            self.add_item(btn_reroll)

        missao = self.jogador.get("missao_od")
        if not isinstance(missao, dict):
            btn_m = discord.ui.Button(
                label="Receber Provação",
                emoji="📜",
                style=discord.ButtonStyle.primary,
                row=1,
            )
            btn_m.callback = self.nova_provacao
            self.add_item(btn_m)
        elif missao.get("progresso", 0) >= missao.get("meta", 1):
            btn_resg = discord.ui.Button(
                label="Concluir Provação (Resgatar)",
                emoji="🏅",
                style=discord.ButtonStyle.success,
                row=1,
            )
            btn_resg.callback = self.resgatar_provacao
            self.add_item(btn_resg)
        else:
            btn_tr = discord.ui.Button(
                label="Trocar Provação",
                emoji="🔄",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_tr.callback = self.trocar_provacao
            self.add_item(btn_tr)

    async def pedir_confirmacao_reroll(self, interaction: discord.Interaction):
        self._confirmando_reroll = True
        self._montar_botoes()
        await interaction.response.edit_message(
            content="⚠️ **Tem certeza?** Sortear uma nova Proteção Divina substituirá a atual por uma nova no **Nível 1**.",
            view=self,
        )

    async def cancelar_reroll(self, interaction: discord.Interaction):
        self._confirmando_reroll = False
        self._montar_botoes()
        await interaction.response.edit_message(content=None, view=self)

    async def despertar_protecao(self, interaction: discord.Interaction):
        await self._sortear_nova_protecao(interaction, custo=1, excluir_atual=False)

    async def executar_reroll(self, interaction: discord.Interaction):
        self._confirmando_reroll = False
        await self._sortear_nova_protecao(interaction, custo=2, excluir_atual=True)

    async def _sortear_nova_protecao(
        self, interaction: discord.Interaction, custo: int, excluir_atual: bool
    ):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua luta antes de orar a Od Laguna!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_evangelho(db, atual)
            od = dict(atual.get("od_laguna") or {})
            if od.get("favores", 0) < custo:
                await interaction.followup.send(
                    "⚠️ Favores de Od Laguna insuficientes!", ephemeral=True
                )
                return

            atual_id = (
                atual["protecao_divina"].get("id")
                if excluir_atual and isinstance(atual.get("protecao_divina"), dict)
                else None
            )
            sorteada_id = sortear_protecao_divina(excluir_id=atual_id)
            p_info = PROTECOES_DIVINAS[sorteada_id]

            od["favores"] -= custo
            nova_prot = {"id": sorteada_id, "nivel": 1}
            campos_set = {
                "od_laguna": od,
                "protecao_divina": nova_prot,
                "aptidao_maju": (sorteada_id == "manipulacao_maju"),
            }

            if not isinstance(atual.get("missao_od"), dict):
                campos_set["missao_od"] = gerar_missao(
                    atual.get("nivel", 1), para_bispo=False
                )

            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": campos_set}
            )
            self.jogador = {**atual, **campos_set}
            self._montar_botoes()

            await interaction.edit_original_response(
                content=(
                    f"✨ **Od Laguna abençoou sua alma com: {p_info['emoji']} "
                    f"{p_info['nome']} [{p_info['raridade']}]!**"
                ),
                embed=criar_embed_bencao_cidadao(self.jogador, interaction.user),
                view=self,
            )

    async def evoluir_protecao(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua luta antes de fortalecer sua Proteção Divina!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            prot = atual.get("protecao_divina")
            if not isinstance(prot, dict) or prot.get("nivel", 1) >= 5:
                return

            nv_atual = prot.get("nivel", 1)
            custo = custo_evolucao_poder(nv_atual)
            od = dict(atual.get("od_laguna") or {})
            if od.get("favores", 0) < custo:
                await interaction.followup.send(
                    f"⚠️ Você precisa de `{custo}` Favores de Od Laguna!",
                    ephemeral=True,
                )
                return

            od["favores"] -= custo
            nova_prot = {"id": prot["id"], "nivel": nv_atual + 1}
            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {"$set": {"od_laguna": od, "protecao_divina": nova_prot}},
            )
            self.jogador = {**atual, "od_laguna": od, "protecao_divina": nova_prot}
            self._montar_botoes()

            p_info = PROTECOES_DIVINAS[prot["id"]]
            await interaction.edit_original_response(
                content=(
                    f"🌟 **Sua {p_info['emoji']} {p_info['nome']} alcançou o Nível {nv_atual + 1}!**"
                ),
                embed=criar_embed_bencao_cidadao(self.jogador, interaction.user),
                view=self,
            )

    async def nova_provacao(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            nova_m = gerar_missao(atual.get("nivel", 1), para_bispo=False)
            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": {"missao_od": nova_m}}
            )
            atual["missao_od"] = nova_m
            self.jogador = atual
            self._montar_botoes()
            await interaction.edit_original_response(
                embed=criar_embed_bencao_cidadao(self.jogador, interaction.user),
                view=self,
            )

    async def trocar_provacao(self, interaction: discord.Interaction):
        agora = time.monotonic()
        rest = COOLDOWN_TROCA_MISSAO - (agora - _cooldown_missao.get(self.autor_id, 0.0))
        if rest > 0:
            await interaction.response.send_message(
                f"⏳ Aguarde `{rest:.0f}s` antes de solicitar outra provação.",
                ephemeral=True,
            )
            return
        _cooldown_missao[self.autor_id] = agora
        await self.nova_provacao(interaction)

    async def resgatar_provacao(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de concluir a provação!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            missao = atual.get("missao_od")
            if not isinstance(missao, dict) or missao.get("progresso", 0) < missao.get("meta", 1):
                self.jogador = atual
                self._montar_botoes()
                await interaction.edit_original_response(
                    embed=criar_embed_bencao_cidadao(self.jogador, interaction.user),
                    view=self,
                )
                return

            xp_g = missao.get("xp", 60)
            moedas_g = missao.get("moedas", 40)
            campos_xp, subiu = aplicar_ganho_xp_e_moedas(atual, xp_g, moedas_g)

            od = dict(atual.get("od_laguna") or {})
            od["favores"] = od.get("favores", 0) + 1
            od["provacoes_concluidas"] = od.get("provacoes_concluidas", 0) + 1

            prox_missao = gerar_missao(campos_xp["nivel"], para_bispo=False)
            campos_set = {**campos_xp, "od_laguna": od, "missao_od": prox_missao}

            await db.jogadores.update_one(
                {"_id": self.autor_id}, {"$set": campos_set}
            )
            self.jogador = {**atual, **campos_set}
            self._montar_botoes()

            txt_up = (
                f" 🎉 **Subiu para o Nível {campos_xp['nivel']}!** (`+{subiu * PONTOS_POR_NIVEL}` pts em `/atributos`)"
                if subiu > 0
                else ""
            )
            await interaction.edit_original_response(
                content=(
                    f"🏅 **Provação concluída!** Você recebeu `+{xp_g} XP`, `+{moedas_g} Moedas` "
                    f"e **`+1 Favor de Od Laguna`**!{txt_up}"
                ),
                embed=criar_embed_bencao_cidadao(self.jogador, interaction.user),
                view=self,
            )


# =====================================================================
# COG PRINCIPAL
# =====================================================================


class Evangelho(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_hook_perfil()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_hook_perfil()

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
        name="evangelho",
        description="Consulte o Evangelho, cumpra Profecias, evolua sua Autoridade ou decida sobre tomos achados",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def evangelho(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Finalize a luta antes de abrir o Evangelho.",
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
        instalar_hook_perfil()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar o MongoDB: `{erro}`"
            )
            return

        if not jogador or not (
            jogador.get("raca")
            and jogador.get("elemento")
            and jogador.get("alinhamento")
        ):
            await interaction.followup.send(
                "🏪 Conclua seu registro completo (incluindo seu Caminho em Lugunica) usando `/iniciar` ou `/perfil` primeiro!"
            )
            return

        jogador = await garantir_dados_evangelho(db, jogador)

        if jogador.get("alinhamento") == "bispo":
            embed = criar_embed_evangelho_bispo(jogador, interaction.user)
            view = ViewEvangelhoBispo(interaction.user.id, jogador)
            await interaction.followup.send(embed=embed, view=view)
        else:
            embed = criar_embed_evangelho_cidadao(jogador, interaction.user)
            view = ViewEvangelhoCidadao(interaction.user.id, jogador)
            await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="bencao",
        description="Acesse o Altar de Od Laguna para despertar e evoluir sua Proteção Divina",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def bencao(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Finalize a luta antes de visitar o Altar de Od Laguna.",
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
        instalar_hook_perfil()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar o MongoDB: `{erro}`"
            )
            return

        if not jogador or not (
            jogador.get("raca")
            and jogador.get("elemento")
            and jogador.get("alinhamento")
        ):
            await interaction.followup.send(
                "🏪 Conclua seu despertar em Lugunica usando `/iniciar` ou `/perfil` primeiro!"
            )
            return

        if jogador.get("alinhamento") == "bispo":
            await interaction.followup.send(
                "⚡ **Od Laguna rejeita o seu Miasma!** Como devoto do Culto da Bruxa, seu poder vem das **Autoridades** em `/evangelho`."
            )
            return

        jogador = await garantir_dados_evangelho(db, jogador)
        embed = criar_embed_bencao_cidadao(jogador, interaction.user)
        view = ViewBencaoCidadao(interaction.user.id, jogador)
        await interaction.followup.send(embed=embed, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(Evangelho(bot))
