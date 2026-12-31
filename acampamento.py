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

DURACAO_TEMPORADA_DIAS = 180
DURACAO_TEMPORADA_SEG = DURACAO_TEMPORADA_DIAS * 86400
DIAS_TRAVA_TROCA = 20
SEGUNDOS_TRAVA_TROCA = DIAS_TRAVA_TROCA * 86400

TAXA_DESERCAO_MOEDAS = 300
COOLDOWN_ACAO_CIDADE = 45.0
INTERVALO_SUPRIMENTO_DIARIO = 20 * 3600
META_MINIMA_PREMIO = 100
PONTOS_POR_NIVEL = 4

_cooldown_cidade: Dict[int, float] = {}

# Cache leve em memória para embeds síncronos (combate.py / loja.py / perfil.py)
_cache_estado_mundo: Dict[str, object] = {
    "era_numero": 1,
    "estado_reino": "paz",  # "paz", "reinado" ou "ruinas"
    "governante_atual": None,
    "fim_ts": int(time.time()) + DURACAO_TEMPORADA_SEG,
    "integridade_lugunica": 80,
}

REGIOES_DESTRUIDAS_CULTO = {
    "arlam": ("🔥", "Cinzas de Arlam (Destruída pelo Culto)"),
    "estrada": ("🏚️", "Escombros da Capital Real (Em Ruínas)"),
    "santuario": ("🌑", "Santuário Profanado (Destruído)"),
    "pristella": ("🌊", "Pristella Devastada em Miasma"),
    "augria": ("🏜️", "Abismo Sombrio de Augria"),
}

FACCOES = {
    "emilia": {
        "nome": "Acampamento de Emilia",
        "curto": "Emilia",
        "lider": "Emilia",
        "emoji": "❄️",
        "cor": 0x9B59B6,
        "alinhamento": "cidadao",
        "foco": "Magia & Espíritos",
        "lema": "Igualdade e harmonia entre humanos, meio-humanos e espíritos.",
        "bonus_desc": (
            "• **`+8%` a `+12%`** de Poder Mágico e Curas\n"
            "• **`+2` a `+4` Mana** regenerada por turno em `/cacar`\n"
            "• **`+8%`** de chance ao firmar Contratos com **Espíritos**"
        ),
        "resumo_menu": "Magia/Cura (+8% a +12%), Regen. Mana e +8% Contratos Espirituais",
        "edito_nome": "Édito da Harmonia Espiritual",
        "edito_desc": "+5% em Curas e +5% em Contratos Espirituais em todo o Reino.",
    },
    "crusch": {
        "nome": "Acampamento de Crusch",
        "curto": "Crusch",
        "lider": "Crusch Karsten",
        "emoji": "⚔️",
        "cor": 0x2ECC71,
        "alinhamento": "cidadao",
        "foco": "Combate Marcial",
        "lema": "Honra e força própria para erguer Lugunica sem depender do Dragão.",
        "bonus_desc": (
            "• **`+6%` a `+10%`** de Ataque (`ATQ`) e Defesa (`DEF`) em luta\n"
            "• **`+10%` a `+14%`** de **XP extra** ao vencer batalhas em `/cacar`"
        ),
        "resumo_menu": "+6% a +10% ATQ/DEF em batalha e +10% a +14% de XP em vitórias",
        "edito_nome": "Édito das Armas de Karsten",
        "edito_desc": "+6% de XP extra em combates nas 5 regiões para os Cidadãos.",
    },
    "priscilla": {
        "nome": "Acampamento de Priscilla",
        "curto": "Priscilla",
        "lider": "Priscilla Barielle",
        "emoji": "☀️",
        "cor": 0xE74C3C,
        "alinhamento": "cidadao",
        "foco": "Crítico & Soberania",
        "lema": "O mundo inteiro existe para curvar-se perante o brilho do Sol.",
        "bonus_desc": (
            "• **`+6%` a `+10%`** de Chance de Acerto Crítico\n"
            "• **`+12%`** de Dano Total causado enquanto seu HP estiver acima de `70%`"
        ),
        "resumo_menu": "+6% a +10% Chance Crítica e +12% Dano com HP acima de 70%",
        "edito_nome": "Édito do Sol Carmesim",
        "edito_desc": "+5% de Ataque ofensivo sob o estandarte real em Lugunica.",
    },
    "anastasia": {
        "nome": "Acampamento de Anastasia",
        "curto": "Anastasia",
        "lider": "Anastasia Hoshin",
        "emoji": "💰",
        "cor": 0xF1C40F,
        "alinhamento": "cidadao",
        "foco": "Comércio & Fortuna",
        "lema": "Ambição e prosperidade: um bom negócio fortalece todo o Reino.",
        "bonus_desc": (
            "• **`+12%` a `+16%`** de **Moedas extras** em vitórias de caça\n"
            "• **`8%` de Reembolso** nas compras da `/loja` e **`+4 🪙`** por Pedra vendida"
        ),
        "resumo_menu": "+12% a +16% Moedas, 8% reembolso na /loja e +4 Moedas/Pedra",
        "edito_nome": "Édito da Companhia Hoshin",
        "edito_desc": "+8% de Moedas extras em caçadas para os habitantes do Reino.",
    },
    "felt": {
        "nome": "Acampamento de Felt",
        "curto": "Felt",
        "lider": "Felt",
        "emoji": "🌪️",
        "cor": 0xE67E22,
        "alinhamento": "cidadao",
        "foco": "Agilidade & Saque",
        "lema": "Virar a nobreza do avesso e devolver o vento livre para as ruas!",
        "bonus_desc": (
            "• **`+6%` a `+10%`** de Esquiva e chance de Fugir em combate\n"
            "• **`+10%` a `+14%`** de chance de **saque extra** (Pedras e Suprimentos)"
        ),
        "resumo_menu": "+6% a +10% Esquiva/Fuga e +10% a +14% chance de drops extras",
        "edito_nome": "Édito dos Ventos Livres",
        "edito_desc": "+6% de chance extra de saque de Pedras Mágicas nas caçadas.",
    },
    "culto": {
        "nome": "Culto da Bruxa",
        "curto": "Culto da Bruxa",
        "lider": "Concílio do Pecado",
        "emoji": "🌑",
        "cor": 0x5B2C6F,
        "alinhamento": "bispo",
        "foco": "Miasma & Destruição",
        "lema": "Sabotar as cidades, espalhar o Miasma e reduzir Lugunica a cinzas.",
        "bonus_desc": (
            "• **`+8%` a `+12%`** de Dano Geral (Físico, Habilidade e Magia)\n"
            "• **`+10%`** de Moedas saqueadas e **Prestígio extra** baseado no Miasma"
        ),
        "resumo_menu": "Exclusivo para Bispos do Pecado • Dano sombrio, saque e sabotagem",
        "edito_nome": "Cataclismo da Bruxa — Lugunica Destruída",
        "edito_desc": "As regiões e cidades foram destruídas! Bispos ganham +10% Dano/Moedas nas ruínas.",
    },
}

CHAVES_CANDIDATAS = ["emilia", "crusch", "priscilla", "anastasia", "felt"]
TODAS_FACCOES = ["emilia", "crusch", "priscilla", "anastasia", "felt", "culto"]

PATENTES_REAIS = [
    (0, "Recruta do Acampamento", "🛡️"),
    (150, "Escudeiro(a) Real", "🗡️"),
    (450, "Cavaleiro(a) Juramentado(a)", "⚔️"),
    (1000, "Capitão(ã) da Guarda", "🦅"),
    (2200, "Primeiro-Cavaleiro", "👑"),
]

PATENTES_CULTO = [
    (0, "Acólito das Sombras", "🕯️"),
    (150, "Dedo Oculto", "🖐️"),
    (450, "Apóstolo do Miasma", "🌑"),
    (1000, "Cardeal do Pecado", "📕"),
    (2200, "Arcebispo Supremo", "👁️"),
]

PROJECAO_RANKING = {
    "_id": 1,
    "nome": 1,
    "raca": 1,
    "elemento": 1,
    "alinhamento": 1,
    "acampamento": 1,
    "bruxa": 1,
    "nivel": 1,
    "xp": 1,
    "moedas": 1,
    "miasma": 1,
    "prestigio_temporada": 1,
    "prestigio_total": 1,
    "criacao_concluida": 1,
}

RACAS_EMOJIS = {
    "humano": "👤",
    "meio_elfo": "🧝",
    "oni": "👹",
    "homem_fera": "🐾",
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


def barra_progresso(atual: int, maximo: int, blocos: int = 8) -> str:
    maximo = max(1, maximo)
    atual = max(0, min(atual, maximo))
    cheios = round((atual / maximo) * blocos)
    if atual > 0 and cheios == 0:
        cheios = 1
    return "▰" * cheios + "▱" * (blocos - cheios)


def obter_faccao_efetiva(jogador: Optional[dict]) -> Optional[str]:
    if not jogador:
        return None
    if jogador.get("alinhamento") == "bispo":
        return "culto"
    acamp = jogador.get("acampamento")
    if acamp in CHAVES_CANDIDATAS:
        return acamp
    return None


def obter_patente_info(jogador: dict) -> Tuple[int, str, str, Optional[int]]:
    """Retorna (indice_0_a_4, nome_patente, emoji_patente, meta_proxima)."""
    prest_total = int(jogador.get("prestigio_total", 0))
    tabela = (
        PATENTES_CULTO
        if jogador.get("alinhamento") == "bispo"
        else PATENTES_REAIS
    )
    idx_atual = 0
    for idx, (min_pts, _, _) in enumerate(tabela):
        if prest_total >= min_pts:
            idx_atual = idx
    _, nome_p, emoji_p = tabela[idx_atual]
    prox_meta = (
        tabela[idx_atual + 1][0] if (idx_atual + 1) < len(tabela) else None
    )
    return idx_atual, nome_p, emoji_p, prox_meta


def xp_necessario_faccao(nivel_base: int) -> int:
    return 400 * max(1, nivel_base)


def _criar_registro_faccoes_vazio(preservar_niveis: Optional[dict] = None) -> dict:
    preservar_niveis = preservar_niveis or {}
    dados = {}
    for fk in TODAS_FACCOES:
        ant = preservar_niveis.get(fk) or {}
        dados[fk] = {
            "nivel": max(1, int(ant.get("nivel", 1))),
            "xp_cofre": int(ant.get("xp_cofre", 0)),
            "poder_pontos": 0,
            "tesouro_pontos": 0,
            "cidade_pontos": 0,
        }
    return dados


def _atualizar_cache_mundo(estado_doc: dict) -> None:
    _cache_estado_mundo["era_numero"] = int(estado_doc.get("era_numero", 1))
    _cache_estado_mundo["estado_reino"] = estado_doc.get("estado_reino", "paz")
    _cache_estado_mundo["governante_atual"] = estado_doc.get("governante_atual")
    _cache_estado_mundo["fim_ts"] = int(
        estado_doc.get("fim_ts", int(time.time()) + DURACAO_TEMPORADA_SEG)
    )
    _cache_estado_mundo["integridade_lugunica"] = int(
        estado_doc.get("integridade_lugunica", 80)
    )


def troca_faccao_bloqueada(estado_doc: Optional[dict] = None) -> Tuple[bool, int]:
    """Retorna (bloqueada, dias_restantes). Bloqueia nos últimos 20 dias da temporada!"""
    agora = int(time.time())
    fim_ts = int(
        (estado_doc or _cache_estado_mundo).get(
            "fim_ts", agora + DURACAO_TEMPORADA_SEG
        )
    )
    restante_seg = max(0, fim_ts - agora)
    dias_rest = restante_seg // 86400
    return (restante_seg <= SEGUNDOS_TRAVA_TROCA), dias_rest


def formatar_tempo_restante(fim_ts: int) -> str:
    rest = max(0, fim_ts - int(time.time()))
    dias = rest // 86400
    horas = (rest % 86400) // 3600
    if dias > 0:
        return f"{dias}d {horas}h"
    minutos = (rest % 3600) // 60
    return f"{horas}h {minutos}m"


async def garantir_dados_jogador_acampamento(db, jogador: dict) -> dict:
    sets = {}
    if jogador.get("alinhamento") == "bispo" and jogador.get("acampamento") != "culto":
        sets["acampamento"] = "culto"
    elif "acampamento" not in jogador:
        sets["acampamento"] = None

    if "prestigio_temporada" not in jogador:
        sets["prestigio_temporada"] = 0
    if "prestigio_total" not in jogador:
        sets["prestigio_total"] = 0
    if "ultimo_suprimento_ts" not in jogador:
        sets["ultimo_suprimento_ts"] = 0
    if not isinstance(jogador.get("titulos_temporada"), list):
        sets["titulos_temporada"] = []

    if sets:
        await db.jogadores.update_one({"_id": jogador["_id"]}, {"$set": sets})
        jogador = {**jogador, **sets}
    return jogador


def calcular_placar_temporada(
    estado_doc: dict, todos_jogadores: List[dict]
) -> List[dict]:
    """
    Calcula a pontuação oficial (0 a 1000) das 6 facções nos 3 Pilares:
      1. Ranking & Poder (35% -> até 350 pts): poder_pontos + bônus Top 10 Nível/XP
      2. Tesouro / Fundo (30% -> até 300 pts): tesouro_pontos doados ao cofre
      3. Cidades (35% -> até 350 pts): Apoio aos Cidadãos (Candidatas) vs. Sabotagem/Destruição (Culto)
    """
    faccoes_db = estado_doc.get("faccoes") or {}

    membros_contagem = {fk: 0 for fk in TODAS_FACCOES}
    for j in todos_jogadores:
        fk = obter_faccao_efetiva(j)
        if fk in membros_contagem:
            membros_contagem[fk] += 1

    # Bônus do Top 10 Nível/XP para o Pilar 1
    ordenados_nv = sorted(
        todos_jogadores,
        key=lambda x: (int(x.get("nivel", 1)), int(x.get("xp", 0))),
        reverse=True,
    )
    pesos_top10 = [120, 95, 75, 60, 50, 35, 30, 25, 20, 15]
    bonus_top = {fk: 0 for fk in TODAS_FACCOES}
    for idx, j_top in enumerate(ordenados_nv[:10]):
        fk_t = obter_faccao_efetiva(j_top)
        if fk_t in bonus_top:
            bonus_top[fk_t] += pesos_top10[idx]

    brutos = {}
    for fk in TODAS_FACCOES:
        f_doc = faccoes_db.get(fk) or {}
        p_bruto = int(f_doc.get("poder_pontos", 0)) + bonus_top[fk]
        t_bruto = int(f_doc.get("tesouro_pontos", 0))
        c_bruto = int(f_doc.get("cidade_pontos", 0))
        brutos[fk] = {
            "nivel": max(1, int(f_doc.get("nivel", 1))),
            "xp_cofre": int(f_doc.get("xp_cofre", 0)),
            "poder_bruto": p_bruto,
            "tesouro_bruto": t_bruto,
            "cidade_bruto": c_bruto,
            "soma_bruta": p_bruto + t_bruto + c_bruto,
            "membros": membros_contagem[fk],
        }

    max_p = max((b["poder_bruto"] for b in brutos.values()), default=0)
    max_t = max((b["tesouro_bruto"] for b in brutos.values()), default=0)
    max_c = max((b["cidade_bruto"] for b in brutos.values()), default=0)

    resultados = []
    for fk in TODAS_FACCOES:
        b = brutos[fk]
        nota_p = round(350 * (b["poder_bruto"] / max_p)) if max_p > 0 else 0
        nota_t = round(300 * (b["tesouro_bruto"] / max_t)) if max_t > 0 else 0
        nota_c = round(350 * (b["cidade_bruto"] / max_c)) if max_c > 0 else 0
        nota_total = nota_p + nota_t + nota_c

        resultados.append(
            {
                "faccao": fk,
                "info": FACCOES[fk],
                "nivel": b["nivel"],
                "xp_cofre": b["xp_cofre"],
                "membros": b["membros"],
                "poder_bruto": b["poder_bruto"],
                "tesouro_bruto": b["tesouro_bruto"],
                "cidade_bruto": b["cidade_bruto"],
                "soma_bruta": b["soma_bruta"],
                "nota_poder": nota_p,
                "nota_tesouro": nota_t,
                "nota_cidade": nota_c,
                "pontuacao_total": nota_total,
            }
        )

    resultados.sort(
        key=lambda r: (
            r["pontuacao_total"],
            r["soma_bruta"],
            r["membros"],
        ),
        reverse=True,
    )
    return resultados


async def carregar_jogadores_ranking(db) -> List[dict]:
    cursor = db.jogadores.find(
        {"raca": {"$exists": True}}, PROJECAO_RANKING
    )
    return await cursor.to_list(length=2000)


async def adicionar_progresso_faccao(
    db,
    faccao_chave: str,
    poder_add: int = 0,
    tesouro_add: int = 0,
    cidade_add: int = 0,
    xp_cofre_add: int = 0,
    delta_integridade: int = 0,
    sabotar_rival_chave: Optional[str] = None,
    sabotar_rival_qtd: int = 0,
) -> dict:
    estado = await obter_ou_iniciar_temporada(db)
    faccoes = dict(estado.get("faccoes") or _criar_registro_faccoes_vazio())
    f_alvo = dict(
        faccoes.get(faccao_chave)
        or {
            "nivel": 1,
            "xp_cofre": 0,
            "poder_pontos": 0,
            "tesouro_pontos": 0,
            "cidade_pontos": 0,
        }
    )

    f_alvo["poder_pontos"] = max(0, int(f_alvo.get("poder_pontos", 0)) + poder_add)
    f_alvo["tesouro_pontos"] = max(
        0, int(f_alvo.get("tesouro_pontos", 0)) + tesouro_add
    )
    f_alvo["cidade_pontos"] = max(
        0, int(f_alvo.get("cidade_pontos", 0)) + cidade_add
    )

    nv = max(1, int(f_alvo.get("nivel", 1)))
    xp_c = int(f_alvo.get("xp_cofre", 0)) + xp_cofre_add
    while nv < 10 and xp_c >= xp_necessario_faccao(nv):
        xp_c -= xp_necessario_faccao(nv)
        nv += 1
    if nv >= 10:
        nv = 10
        xp_c = 0
    f_alvo["nivel"] = nv
    f_alvo["xp_cofre"] = xp_c
    faccoes[faccao_chave] = f_alvo

    if (
        sabotar_rival_chave
        and sabotar_rival_chave in CHAVES_CANDIDATAS
        and sabotar_rival_qtd > 0
    ):
        f_riv = dict(faccoes.get(sabotar_rival_chave) or {})
        if f_riv:
            f_riv["cidade_pontos"] = max(
                0, int(f_riv.get("cidade_pontos", 0)) - sabotar_rival_qtd
            )
            faccoes[sabotar_rival_chave] = f_riv

    nova_integ = max(
        0,
        min(
            100,
            int(estado.get("integridade_lugunica", 80)) + delta_integridade,
        ),
    )

    await db.selecao_real.update_one(
        {"_id": "estado_global"},
        {
            "$set": {
                "faccoes": faccoes,
                "integridade_lugunica": nova_integ,
            }
        },
    )
    estado["faccoes"] = faccoes
    estado["integridade_lugunica"] = nova_integ
    _atualizar_cache_mundo(estado)
    return estado


async def obter_ou_iniciar_temporada(db) -> dict:
    agora = int(time.time())
    estado = await db.selecao_real.find_one({"_id": "estado_global"})

    if not estado:
        estado = {
            "_id": "estado_global",
            "era_numero": 1,
            "inicio_ts": agora,
            "fim_ts": agora + DURACAO_TEMPORADA_SEG,
            "estado_reino": "paz",
            "governante_atual": None,
            "integridade_lugunica": 80,
            "ultimo_vencedor": None,
            "historico_eras": [],
            "faccoes": _criar_registro_faccoes_vazio(),
        }
        await db.selecao_real.update_one(
            {"_id": "estado_global"}, {"$setOnInsert": estado}, upsert=True
        )
        estado = await db.selecao_real.find_one({"_id": "estado_global"}) or estado
        _atualizar_cache_mundo(estado)
        return estado

    if agora >= int(estado.get("fim_ts", agora + 1)):
        estado = await encerrar_e_virar_temporada(db, estado)

    _atualizar_cache_mundo(estado)
    return estado


async def encerrar_e_virar_temporada(db, estado_antigo: dict) -> dict:
    """
    Apura o vencedor dos 6 meses (Candidata Real vs. Culto da Bruxa),
    aplica a Coroação ou a Destruição de Lugunica, entrega os baús e abre a nova Era!
    """
    agora = int(time.time())
    era_encerrada = int(estado_antigo.get("era_numero", 1))
    jogadores = await carregar_jogadores_ranking(db)
    placar = calcular_placar_temporada(estado_antigo, jogadores)

    lider = placar[0]
    vencedor_fk = lider["faccao"]
    teve_atividade = lider["soma_bruta"] > 0

    if not teve_atividade:
        novo_inicio = agora
        novo_fim = agora + DURACAO_TEMPORADA_SEG
        await db.selecao_real.update_one(
            {"_id": "estado_global", "era_numero": era_encerrada},
            {"$set": {"inicio_ts": novo_inicio, "fim_ts": novo_fim}},
        )
        atualizado = await db.selecao_real.find_one({"_id": "estado_global"})
        return atualizado or estado_antigo

    culto_venceu = vencedor_fk == "culto"
    novo_estado_reino = "ruinas" if culto_venceu else "reinado"
    nova_integridade = 25 if culto_venceu else 85

    registro_era = {
        "era": era_encerrada,
        "faccao": vencedor_fk,
        "nome_faccao": FACCOES[vencedor_fk]["nome"],
        "emoji": FACCOES[vencedor_fk]["emoji"],
        "pontuacao": lider["pontuacao_total"],
        "soma_bruta": lider["soma_bruta"],
        "cidades_destruidas": culto_venceu,
        "encerrado_ts": agora,
    }

    historico = list(estado_antigo.get("historico_eras") or [])
    historico.append(registro_era)
    if len(historico) > 12:
        historico = historico[-12:]

    novas_faccoes = _criar_registro_faccoes_vazio(
        estado_antigo.get("faccoes")
    )

    novo_doc = {
        "era_numero": era_encerrada + 1,
        "inicio_ts": agora,
        "fim_ts": agora + DURACAO_TEMPORADA_SEG,
        "estado_reino": novo_estado_reino,
        "governante_atual": vencedor_fk,
        "integridade_lugunica": nova_integridade,
        "ultimo_vencedor": registro_era,
        "historico_eras": historico,
        "faccoes": novas_faccoes,
    }

    res = await db.selecao_real.update_one(
        {"_id": "estado_global", "era_numero": era_encerrada},
        {"$set": novo_doc},
    )

    if res.modified_count > 0:
        # Distribuir premiações aos membros ativos da facção campeã e virar o prestígio sazonal
        membros_vencedores = [
            j
            for j in jogadores
            if obter_faccao_efetiva(j) == vencedor_fk
            and int(j.get("prestigio_temporada", 0)) > 0
        ]
        maior_prest = max(
            (int(j.get("prestigio_temporada", 0)) for j in membros_vencedores),
            default=0,
        )
        meta_efetiva = min(META_MINIMA_PREMIO, max(20, maior_prest // 2))

        for j in jogadores:
            j_id = j["_id"]
            prest_sazonal = int(j.get("prestigio_temporada", 0))
            eh_campeao = (
                obter_faccao_efetiva(j) == vencedor_fk
                and prest_sazonal >= meta_efetiva
            )

            if eh_campeao:
                if culto_venceu:
                    moedas_p = min(5000, 1800 + (prest_sazonal * 2))
                    pedras_p = min(25, 10 + (prest_sazonal // 100))
                    premio_obj = {
                        "era": era_encerrada,
                        "faccao": "culto",
                        "culto_destruiu": True,
                        "moedas": moedas_p,
                        "pedras": pedras_p,
                        "fragmentos_fator": 3,
                        "favores_od": 0,
                        "miasma_extra": 3,
                    }
                    medalha = f"🔥 Destruidor de Lugunica — {era_encerrada}ª Era (Culto da Bruxa)"
                else:
                    info_f = FACCOES[vencedor_fk]
                    moedas_p = min(4500, 1500 + (prest_sazonal * 2))
                    pedras_p = min(22, 8 + (prest_sazonal // 120))
                    premio_obj = {
                        "era": era_encerrada,
                        "faccao": vencedor_fk,
                        "culto_destruiu": False,
                        "moedas": moedas_p,
                        "pedras": pedras_p,
                        "fragmentos_fator": 0,
                        "favores_od": 3,
                        "miasma_extra": 0,
                    }
                    medalha = f"👑 Campeão da {era_encerrada}ª Seleção Real ({info_f['curto']})"

                doc_completo = await db.jogadores.find_one({"_id": j_id}) or {}
                titulos_atuais = list(doc_completo.get("titulos_temporada") or [])
                if medalha not in titulos_atuais:
                    titulos_atuais.append(medalha)

                await db.jogadores.update_one(
                    {"_id": j_id},
                    {
                        "$set": {
                            "prestigio_temporada": 0,
                            "premio_temporada_pendente": premio_obj,
                            "titulos_temporada": titulos_atuais,
                        }
                    },
                )
            elif prest_sazonal > 0:
                await db.jogadores.update_one(
                    {"_id": j_id},
                    {"$set": {"prestigio_temporada": 0}},
                )

    estado_final = await db.selecao_real.find_one({"_id": "estado_global"})
    return estado_final or {"_id": "estado_global", **novo_doc}


def aplicar_xp_personagem_em_memoria(
    jogador: dict, xp_ganho: int
) -> Tuple[dict, int]:
    nivel_atual = int(jogador.get("nivel", 1))
    xp_total = int(jogador.get("xp", 0)) + xp_ganho

    niveis_subidos = 0
    while xp_total >= (nivel_atual * 100):
        xp_total -= nivel_atual * 100
        nivel_atual += 1
        niveis_subidos += 1

    campos = {
        "nivel": nivel_atual,
        "xp": xp_total,
    }
    if niveis_subidos > 0:
        campos["pontos_livres"] = int(jogador.get("pontos_livres", 0)) + (
            niveis_subidos * PONTOS_POR_NIVEL
        )
        campos["hp_max"] = int(jogador.get("hp_max", 100)) + (niveis_subidos * 5)
        campos["mana_max"] = int(jogador.get("mana_max", 50)) + (niveis_subidos * 3)
        campos["estamina_max"] = int(jogador.get("estamina_max", 50)) + (
            niveis_subidos * 2
        )
        campos["hp_atual"] = campos["hp_max"]
        campos["mana_atual"] = campos["mana_max"]
        campos["estamina_atual"] = campos["estamina_max"]
    return campos, niveis_subidos


# =====================================================================
# BÔNUS PASSIVOS DAS FACÇÕES E DO ESTADO DO REINO (PAZ / REINADO / RUÍNAS)
# =====================================================================


def _escala_patente(jogador: dict) -> float:
    idx, _, _, _ = obter_patente_info(jogador)
    return idx * 0.01  # +0% a +4% conforme a patente!


def obter_banner_estado_reino(estado_doc: dict) -> str:
    est = estado_doc.get("estado_reino", "paz")
    gov = estado_doc.get("governante_atual")
    ult = estado_doc.get("ultimo_vencedor") or {}

    if est == "ruinas" or gov == "culto":
        era_v = ult.get("era", max(1, int(estado_doc.get("era_numero", 2)) - 1))
        return (
            f"🔥 **CATACLISMO ATIVO ({era_v}ª Era): LUGUNICA EM RUÍNAS!**\n"
            "*O Culto da Bruxa venceu a última temporada e destruiu as cidades e santuários! "
            "Bispos recebem `+10% Dano e Moedas` nos escombros enquanto o Reino tenta reconstruir.*"
        )
    if est == "reinado" and gov in CHAVES_CANDIDATAS:
        f_gov = FACCOES[gov]
        era_v = ult.get("era", max(1, int(estado_doc.get("era_numero", 2)) - 1))
        return (
            f"👑 **REINADO ATUAL ({era_v}ª Era): {f_gov['emoji']} Rainha {f_gov['lider']}**\n"
            f"*{f_gov['edito_nome']}:* {f_gov['edito_desc']}"
        )
    return (
        "⚖️ **ESTADO DO REINO:** *Trono Vago — O Conselho dos Sábios aguarda a decisão da Pedra do Dragão.*"
    )


# =====================================================================
# EMBEDS DE /ACAMPAMENTO E /RANKING
# =====================================================================


def criar_embed_escolha_candidata(
    estado_doc: dict,
    selecionada: Optional[str] = None,
    modo_troca: bool = False,
) -> discord.Embed:
    fim_ts = int(estado_doc.get("fim_ts", int(time.time()) + DURACAO_TEMPORADA_SEG))
    era = int(estado_doc.get("era_numero", 1))

    aviso_troca = (
        f"⚠️ **Troca de Bandeira (Deserção):** Mudar de candidata custa **`{TAXA_DESERCAO_MOEDAS} Moedas`** "
        "e reduz seu **Prestígio da Temporada em `-40%`** *(sua Patente Total é mantida)*.\n\n"
        if modo_troca
        else ""
    )

    linhas = []
    for fk in CHAVES_CANDIDATAS:
        f = FACCOES[fk]
        sel = " 👈 *(Selecionada)*" if fk == selecionada else ""
        linhas.append(
            f"{f['emoji']} **{f['nome']}** — *{f['foco']}*{sel}\n"
            f"{f['bonus_desc']}"
        )

    status_sel = (
        f"\n\n✅ **Candidata Selecionada:** {FACCOES[selecionada]['emoji']} **{FACCOES[selecionada]['lider']}** "
        "— toque no botão verde abaixo para confirmar seu juramento!"
        if selecionada in CHAVES_CANDIDATAS
        else "\n\n👇 *Selecione uma das 5 Candidatas Reais no menu abaixo.*"
    )

    embed = discord.Embed(
        title=(
            "🔄 Trocar Juramento na Seleção Real"
            if modo_troca
            else f"👑 {era}ª Seleção Real de Lugunica — Escolha seu Acampamento"
        ),
        description=(
            aviso_troca
            + f"⏳ **Desfecho da Temporada (6 Meses):** <t:{fim_ts}:R> (`{formatar_tempo_restante(fim_ts)}` restantes)\n"
            f"🔒 *A troca de facção fecha automaticamente faltando **{DIAS_TRAVA_TROCA} dias** para o resultado.*\n\n"
            + "\n\n".join(linhas)
            + status_sel
        ),
        color=FACCOES[selecionada]["cor"] if selecionada in FACCOES else 0x3498DB,
    )
    embed.set_footer(
        text="Vence a facção com maior pontuação nos 3 Pilares: Ranking, Tesouro e Apoio nas Cidades!"
    )
    return embed


def criar_embed_painel_acampamento(
    jogador: dict,
    usuario: discord.abc.User,
    estado_doc: dict,
    placar: List[dict],
) -> discord.Embed:
    fk = obter_faccao_efetiva(jogador) or "emilia"
    f_info = FACCOES[fk]
    eh_culto = fk == "culto"

    fim_ts = int(estado_doc.get("fim_ts", int(time.time()) + DURACAO_TEMPORADA_SEG))
    era = int(estado_doc.get("era_numero", 1))
    integ = int(estado_doc.get("integridade_lugunica", 80))
    travado, _ = troca_faccao_bloqueada(estado_doc)

    pos_rank = 1
    dados_placar = placar[0]
    for idx, item_p in enumerate(placar, start=1):
        if item_p["faccao"] == fk:
            pos_rank = idx
            dados_placar = item_p
            break

    nv_base = dados_placar["nivel"]
    xp_cofre = dados_placar["xp_cofre"]
    prox_cofre = xp_necessario_faccao(nv_base)
    prog_cofre = (
        "🌟 `NÍVEL MÁXIMO`"
        if nv_base >= 10
        else f"`{barra_progresso(xp_cofre, prox_cofre, 6)}` (`{xp_cofre}/{prox_cofre}`)"
    )

    _, nome_pat, emoji_pat, prox_pat = obter_patente_info(jogador)
    prest_saz = int(jogador.get("prestigio_temporada", 0))
    prest_tot = int(jogador.get("prestigio_total", 0))

    txt_trava = (
        " • 🔒 **RETA FINAL (Trocas Bloqueadas!)**"
        if travado
        else f" • 🔓 *Troca trava em <{DIAS_TRAVA_TROCA}d*"
    )

    embed = discord.Embed(
        title=f"{f_info['emoji']} {f_info['nome']} — {era}ª Temporada",
        description=(
            f"*{f_info['lema']}*\n\n"
            f"{obter_banner_estado_reino(estado_doc)}\n\n"
            f"⏳ **Resultado da Seleção:** <t:{fim_ts}:R> (`{formatar_tempo_restante(fim_ts)}`){txt_trava}\n"
            f"🏙️ **Integridade das Cidades de Lugunica:** `{barra_progresso(integ, 100, 8)}` **`{integ}%`**"
        ),
        color=f_info["cor"],
    )
    embed.set_thumbnail(url=usuario.display_avatar.url)

    rotulo_cidade = (
        "🔥 Destruição/Sabotagem" if eh_culto else "🤝 Apoio aos Cidadãos"
    )
    embed.add_field(
        name=f"🏰 Base Nv. {nv_base}/10 • Posição Atual: #{pos_rank} ({dados_placar['pontuacao_total']}/1000 pts)",
        value=(
            f"📦 **Evolução da Base:** {prog_cofre} • 👥 **Membros:** `{dados_placar['membros']}`\n"
            f"• ⚔️ **Ranking & Poder (35%):** `{dados_placar['nota_poder']}/350` *(Bruto: `{dados_placar['poder_bruto']}`)*\n"
            f"• 🪙 **Tesouro Doado (30%):** `{dados_placar['nota_tesouro']}/300` *(Bruto: `{dados_placar['tesouro_bruto']}`)*\n"
            f"• {rotulo_cidade} **(35%):** `{dados_placar['nota_cidade']}/350` *(Bruto: `{dados_placar['cidade_bruto']}`)*"
        ),
        inline=False,
    )

    prox_pat_txt = (
        f" *(Próx. Patente: `{prox_pat}`)*" if prox_pat is not None else " *(Patente Máxima!)*"
    )
    premio_pend = jogador.get("premio_temporada_pendente")
    alerta_premio = (
        "\n🎁 **VOCÊ TEM UM BAÚ DE CAMPEÃO DA TEMPORADA PRONTO PARA RESGATE ABAIXO!**"
        if isinstance(premio_pend, dict)
        else ""
    )

    embed.add_field(
        name=f"{emoji_pat} Sua Posição: {nome_pat}",
        value=(
            f"🎖️ **Prestígio na Temporada:** `{prest_saz}` • 🌟 **Prestígio Total:** `{prest_tot}`{prox_pat_txt}\n"
            f"{f_info['bonus_desc']}"
            f"{alerta_premio}"
        ),
        inline=False,
    )

    rodape = (
        "Sabote as cidades, oferte ao Culto e vença os 6 meses para destruir Lugunica!"
        if eh_culto
        else "Ajude os cidadãos, doe ao cofre e vença caçadas para coroar sua Candidata em 6 meses!"
    )
    embed.set_footer(text=rodape)
    return embed


def criar_embed_acoes_cidade(jogador: dict, estado_doc: dict) -> discord.Embed:
    fk = obter_faccao_efetiva(jogador) or "emilia"
    f_info = FACCOES[fk]
    eh_culto = fk == "culto"
    inv = jogador.get("inventario") or {}
    integ = int(estado_doc.get("integridade_lugunica", 80))

    recursos_txt = (
        f"🪙 **Moedas:** `{jogador.get('moedas', 0)}` • "
        f"🍎 **Appas:** `{inv.get('appa', 0)}` • "
        f"💧 **Mana:** `{jogador.get('mana_atual', 0)}/{jogador.get('mana_max', 50)}` • "
        f"⚡ **Estam.:** `{jogador.get('estamina_atual', 0)}/{jogador.get('estamina_max', 50)}`\n"
        f"🏙️ **Integridade Atual de Lugunica:** `{barra_progresso(integ, 100, 8)}` **`{integ}%`**\n"
        "──────────────────────────\n"
    )

    if not eh_culto:
        embed = discord.Embed(
            title=f"🏙️ Ajudar Cidadãos de Lugunica — {f_info['emoji']} {f_info['curto']}",
            description=(
                recursos_txt
                + "Apoiar o povo nas vilas e na Capital fortalece o **3º Pilar da Seleção Real (35%)** e reergue Lugunica:\n\n"
                "🍎 **1. Distribuir Mantimentos (`2x Appas Frescos`)**\n"
                "Alimenta famílias e refugiados em Arlam e nos distritos pobres.\n"
                "┗ Ganha **`+35 Apoio Cívico`**, **`+35 Prestígio`**, **`+45 XP`** e **`+1%` Integridade**.\n\n"
                "💧 **2. Curar & Reerguer Vilas (`20 Mana` + `15 Estamina`)**\n"
                "Usa seu Portão e suor nos abrigos e enfermarias das cidades.\n"
                "┗ Ganha **`+30 Apoio Cívico`**, **`+30 Prestígio`**, **`+40 XP`** e **`+1%` Integridade**.\n\n"
                "🛡️ **3. Financiar Patrulha & Obras (`100 Moedas`)**\n"
                "Reforça a segurança das estradas e comportas de Pristella.\n"
                "┗ Ganha **`+45 Apoio Cívico`**, **`+45 Prestígio`**, **`+50 XP`** e **`+2%` Integridade**."
            ),
            color=f_info["cor"],
        )
        embed.set_footer(
            text="Cada ação cívica aproxima sua Candidata do Trono do Dragão!"
        )
    else:
        embed = discord.Embed(
            title="🔥 Sabotagem & Ações Negativas nas Cidades — 🌑 Culto da Bruxa",
            description=(
                recursos_txt
                + "Espalhe o caos nos centros urbanos para dominar o **3º Pilar (35%)**, corroer os pontos rivais e preparar a **Destruição de Lugunica**:\n\n"
                "🧪 **1. Contaminar Poços com Miasma (`20 Mana` + `15 Estamina`)**\n"
                "Envenena canais e fontes da Capital com energia sombria.\n"
                "┗ Ganha **`+32 Destruição`**, **`+32 Prestígio`**, **`+40 XP`**, **`+1 Miasma`**, **`-1%` Integridade** e tira **`-10 Cívico`** da candidata líder!\n\n"
                "🔥 **2. Incendiar Caravanas de Suprimentos (`2x Appas` como isca)**\n"
                "Destrói mantimentos reais nas rotas de Arlam e espalha pânico.\n"
                "┗ Ganha **`+40 Destruição`**, **`+40 Prestígio`**, **`+50 XP`**, **`-2%` Integridade** e tira **`-14 Cívico`** da candidata líder!\n\n"
                "🌑 **3. Subornar Mercenários & Semear Terror (`100 Moedas`)**\n"
                "Financia tumultos e emboscadas noturnas nas cidades do Reino.\n"
                "┗ Ganha **`+48 Destruição`**, **`+48 Prestígio`**, **`+55 XP`**, **`-2%` Integridade** e tira **`-18 Cívico`** da candidata líder!"
            ),
            color=0x5B2C6F,
        )
        embed.set_footer(
            text="Se o Culto vencer ao fim dos 6 meses, Lugunica inteira será destruída!"
        )
    return embed


def criar_embed_cofre_faccao(
    jogador: dict, estado_doc: dict, placar: List[dict]
) -> discord.Embed:
    fk = obter_faccao_efetiva(jogador) or "emilia"
    f_info = FACCOES[fk]
    eh_culto = fk == "culto"
    inv = jogador.get("inventario") or {}

    dados_p = next((p for p in placar if p["faccao"] == fk), placar[0])
    nv_base = dados_p["nivel"]
    xp_cofre = dados_p["xp_cofre"]
    prox_cofre = xp_necessario_faccao(nv_base)

    titulo = (
        "🌑 Altar de Oferendas Ocultas — Culto da Bruxa"
        if eh_culto
        else f"🏰 Tesouro Coletivo — {f_info['emoji']} {f_info['nome']}"
    )

    embed = discord.Embed(
        title=titulo,
        description=(
            f"🪙 **Suas Moedas:** `{jogador.get('moedas', 0)}` • "
            f"💎 **Suas Pedras Mágicas:** `{inv.get('pedra_magica', 0)}`\n"
            f"🏰 **Nível da Base:** `Nv. {nv_base}/10` "
            + (
                "(`MÁXIMO`)"
                if nv_base >= 10
                else f"(`{xp_cofre}/{prox_cofre} XP de Base`)"
            )
            + f"\n💰 **Pontos de Tesouro na Temporada (30%):** `{dados_p['nota_tesouro']}/300` *(Total: `{dados_p['tesouro_bruto']}`)*\n"
            "──────────────────────────\n"
            "Contribuir para o cofre eleva o **2º Pilar da Seleção Real**, evolui o nível coletivo da base "
            "(melhorando o Suprimento Diário de todos os membros) e concede **Prestígio**:\n\n"
            "• 🪙 **Doar `150 Moedas`** $\\rightarrow$ **`+15 Tesouro`**, **`+15 Prestígio`** e `+40 XP da Base`\n"
            "• 💰 **Doar `500 Moedas`** $\\rightarrow$ **`+55 Tesouro`**, **`+55 Prestígio`** e `+145 XP da Base`\n"
            "• 💎 **Doar `3 Pedras Mágicas`** $\\rightarrow$ **`+45 Tesouro`**, **`+45 Prestígio`** e `+120 XP da Base`"
        ),
        color=f_info["cor"],
    )
    embed.set_footer(
        text="Toda contribuição fica registrada na disputa semestral pelo destino de Lugunica."
    )
    return embed


def criar_embed_ranking(
    aba: str,
    autor_id: int,
    estado_doc: dict,
    jogadores: List[dict],
) -> discord.Embed:
    era = int(estado_doc.get("era_numero", 1))
    fim_ts = int(estado_doc.get("fim_ts", int(time.time()) + DURACAO_TEMPORADA_SEG))
    integ = int(estado_doc.get("integridade_lugunica", 80))
    travado, _ = troca_faccao_bloqueada(estado_doc)

    medalhas_top = ["🥇", "🥈", "🥉"]

    if aba == "faccoes":
        placar = calcular_placar_temporada(estado_doc, jogadores)
        linhas = []
        for idx, r in enumerate(placar, start=1):
            icone_pos = medalhas_top[idx - 1] if idx <= 3 else f"`#{idx}`"
            fi = r["info"]
            rot_cid = "Destr." if r["faccao"] == "culto" else "Cívico"
            linhas.append(
                f"{icone_pos} {fi['emoji']} **{fi['nome']}** — **`{r['pontuacao_total']}/1000 pts`** *(Nv.{r['nivel']} • 👥 {r['membros']})*\n"
                f"┗ `⚔️ Poder {r['nota_poder']}/350` | `🪙 Tesouro {r['nota_tesouro']}/300` | `🏙️ {rot_cid} {r['nota_cidade']}/350`"
            )

        aviso_lock = (
            "🔒 **Trocas de facção bloqueadas (Reta final <20 dias!)**"
            if travado
            else f"🔓 *Trocas abertas até {DIAS_TRAVA_TROCA} dias antes do fim*"
        )
        embed = discord.Embed(
            title=f"👑 {era}ª Seleção Real vs. Culto da Bruxa — Placar Geral",
            description=(
                f"{obter_banner_estado_reino(estado_doc)}\n\n"
                f"⏳ **Fim da Temporada (6 Meses):** <t:{fim_ts}:R> (`{formatar_tempo_restante(fim_ts)}`)\n"
                f"🏙️ **Integridade das Cidades:** `{barra_progresso(integ, 100, 8)}` **`{integ}%`** • {aviso_lock}\n"
                "──────────────────────────\n"
                + "\n\n".join(linhas)
            ),
            color=placar[0]["info"]["cor"] if placar else 0xF1C40F,
        )
        embed.set_footer(
            text="Se uma Candidata vencer, ela governa Lugunica; se o Culto vencer, Lugunica é destruída!"
        )
        return embed

    if aba == "historico":
        hist = list(reversed(estado_doc.get("historico_eras") or []))
        if not hist:
            corpo = (
                "*Nenhuma temporada de 6 meses foi encerrada ainda.*\n\n"
                f"A **{era}ª Era** está em andamento e decidirá o futuro do Reino <t:{fim_ts}:R>!"
            )
        else:
            linhas_h = []
            for h in hist[:10]:
                ts_fim = int(h.get("encerrado_ts", 0))
                data_str = f"<t:{ts_fim}:D>" if ts_fim > 0 else "Registro Antigo"
                if h.get("cidades_destruidas"):
                    linhas_h.append(
                        f"🔥 **{h['era']}ª Era — CATACLISMO DO CULTO DA BRUXA** ({data_str})\n"
                        f"┗ Pontuação: **`{h.get('pontuacao', 0)}/1000`** • *As cidades de Lugunica foram reduzidas a ruínas!*"
                    )
                else:
                    linhas_h.append(
                        f"👑 **{h['era']}ª Era — {h.get('emoji', '🛡️')} Reinado de {h.get('nome_faccao', 'Lugunica')}** ({data_str})\n"
                        f"┗ Pontuação: **`{h.get('pontuacao', 0)}/1000`** • *O Reino prosperou sob a Pedra do Dragão.*"
                    )
            corpo = "\n\n".join(linhas_h)

        embed = discord.Embed(
            title="🏛️ Crônicas de Lugunica — Hall das Eras",
            description=corpo,
            color=0x9B59B6,
        )
        embed.set_footer(text="Histórico permanente das Eleições Reais e Cataclismos de 6 meses.")
        return embed

    # Rankings Individuais: nivel, moedas, prestigio
    if aba == "nivel":
        ordenados = sorted(
            jogadores,
            key=lambda x: (int(x.get("nivel", 1)), int(x.get("xp", 0))),
            reverse=True,
        )
        titulo = "🏅 Ranking de Lugunica — Top Nível & XP"
        cor = 0x3498DB
    elif aba == "moedas":
        ordenados = sorted(
            jogadores,
            key=lambda x: (int(x.get("moedas", 0)), int(x.get("nivel", 1))),
            reverse=True,
        )
        titulo = "🪙 Ranking de Lugunica — Maiores Fortunas"
        cor = 0xF1C40F
    else:  # prestigio
        ordenados = sorted(
            jogadores,
            key=lambda x: (
                int(x.get("prestigio_temporada", 0)),
                int(x.get("prestigio_total", 0)),
            ),
            reverse=True,
        )
        titulo = f"🎖️ Ranking da {era}ª Temporada — Top Prestígio"
        cor = 0x2ECC71

    if not ordenados:
        embed = discord.Embed(
            title=titulo,
            description="*Nenhum aventureiro despertou em Lugunica ainda! Use `/iniciar`.*",
            color=cor,
        )
        return embed

    linhas_jog = []
    minha_pos = None
    meu_reg = None

    for idx, j in enumerate(ordenados, start=1):
        if j.get("_id") == autor_id:
            minha_pos = idx
            meu_reg = j

        if idx <= 10:
            med = medalhas_top[idx - 1] if idx <= 3 else f"`#{idx:02d}`"
            em_raca = RACAS_EMOJIS.get(j.get("raca", ""), "👤")
            fk_j = obter_faccao_efetiva(j)
            em_fac = FACCOES[fk_j]["emoji"] if fk_j in FACCOES else "🏳️"
            nome_j = j.get("nome", f"Aventureiro {j.get('_id')}")
            destaque = " **(Você)**" if j.get("_id") == autor_id else ""

            if aba == "nivel":
                detalhe = f"Nível **{j.get('nivel', 1)}** (`{j.get('xp', 0)} XP`)"
            elif aba == "moedas":
                detalhe = f"**`{j.get('moedas', 0)}`** 🪙 *(Nv.{j.get('nivel', 1)})*"
            else:
                detalhe = (
                    f"**`{j.get('prestigio_temporada', 0)}`** Prestígio "
                    f"*(Total: `{j.get('prestigio_total', 0)}`)*"
                )

            linhas_jog.append(
                f"{med} {em_fac} {em_raca} **{nome_j}**{destaque} — {detalhe}"
            )

    embed = discord.Embed(
        title=titulo,
        description="\n".join(linhas_jog),
        color=cor,
    )

    if minha_pos is not None and meu_reg is not None:
        embed.set_footer(
            text=f"Sua colocação no servidor: #{minha_pos} de {len(ordenados)} aventureiros registrados."
        )
    else:
        embed.set_footer(
            text=f"Total de {len(ordenados)} aventureiros registrados em Lugunica."
        )
    return embed


# =====================================================================
# VIEWS INTERATIVAS DE /ACAMPAMENTO E /RANKING
# =====================================================================


class ViewBaseAutor(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem executou o comando pode usar estes botões!",
                ephemeral=True,
            )
            return False
        return True


class MenuCandidataReal(discord.ui.Select):
    def __init__(self, view_esc: "ViewEscolherAcampamento"):
        self.view_esc = view_esc
        acamp_atual = view_esc.jogador.get("acampamento")
        opcoes = []

        for fk in CHAVES_CANDIDATAS:
            if view_esc.modo_troca and fk == acamp_atual:
                continue
            f = FACCOES[fk]
            opcoes.append(
                discord.SelectOption(
                    label=f"{f['nome']} ({f['foco']})",
                    value=fk,
                    emoji=f["emoji"],
                    description=f["resumo_menu"][:100],
                    default=(fk == view_esc.selecionada),
                )
            )

        super().__init__(
            placeholder="👑 Escolha a Candidata da Seleção Real...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_esc.selecionada = self.values[0]
        self.view_esc._montar_componentes()
        embed = criar_embed_escolha_candidata(
            self.view_esc.estado_doc,
            self.view_esc.selecionada,
            self.view_esc.modo_troca,
        )
        await interaction.response.edit_message(
            content=None, embed=embed, view=self.view_esc
        )


class ViewEscolherAcampamento(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        estado_doc: dict,
        modo_troca: bool = False,
    ):
        super().__init__(autor_id)
        self.jogador = jogador
        self.estado_doc = estado_doc
        self.modo_troca = modo_troca
        self.selecionada: Optional[str] = None
        self._trava = asyncio.Lock()
        self._montar_componentes()

    def _montar_componentes(self):
        self.clear_items()
        self.add_item(MenuCandidataReal(self))

        rotulo_conf = (
            f"Confirmar Troca (-{TAXA_DESERCAO_MOEDAS} Moedas)"
            if self.modo_troca
            else "Jurar Lealdade"
        )
        btn_ok = discord.ui.Button(
            label=rotulo_conf,
            emoji="✅",
            style=(
                discord.ButtonStyle.danger
                if self.modo_troca
                else discord.ButtonStyle.success
            ),
            disabled=(self.selecionada not in CHAVES_CANDIDATAS),
            row=1,
        )
        btn_ok.callback = self.confirmar_escolha
        self.add_item(btn_ok)

        if self.modo_troca:
            btn_voltar = discord.ui.Button(
                label="Cancelar",
                emoji="↩️",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_voltar.callback = self.voltar_painel
            self.add_item(btn_voltar)
        else:
            btn_rk = discord.ui.Button(
                label="Ver Placar Geral",
                emoji="📊",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_rk.callback = self.abrir_placar
            self.add_item(btn_rk)

    async def voltar_painel(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        estado = await obter_ou_iniciar_temporada(db)
        jogs = await carregar_jogadores_ranking(db)
        placar = calcular_placar_temporada(estado, jogs)
        embed = criar_embed_painel_acampamento(
            self.jogador, interaction.user, estado, placar
        )
        await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=ViewPainelAcampamento(self.autor_id, self.jogador, estado),
        )

    async def abrir_placar(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        estado = await obter_ou_iniciar_temporada(db)
        jogs = await carregar_jogadores_ranking(db)
        embed = criar_embed_ranking("faccoes", self.autor_id, estado, jogs)
        await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=ViewRanking(self.autor_id, estado, jogs, aba_inicial="faccoes"),
        )

    async def confirmar_escolha(self, interaction: discord.Interaction):
        if self.selecionada not in CHAVES_CANDIDATAS or self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta atual antes de jurar lealdade!",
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
            estado = await obter_ou_iniciar_temporada(db)
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_jogador_acampamento(db, atual)

            if atual.get("alinhamento") == "bispo":
                await interaction.followup.send(
                    "🌑 Como **Bispo do Pecado**, sua lealdade pertence exclusivamente ao **Culto da Bruxa**!",
                    ephemeral=True,
                )
                return

            acamp_antigo = atual.get("acampamento")
            eh_troca = acamp_antigo in CHAVES_CANDIDATAS

            if eh_troca:
                travado, dias_rest = troca_faccao_bloqueada(estado)
                if travado:
                    await interaction.followup.send(
                        f"🔒 **Troca Bloqueada!** Faltam apenas `{dias_rest}` dia(s) para o resultado da Seleção Real "
                        f"(bloqueio ativo nos últimos **{DIAS_TRAVA_TROCA} dias** para manter o equilíbrio).",
                        ephemeral=True,
                    )
                    return

                if acamp_antigo == self.selecionada:
                    await interaction.followup.send(
                        "✅ Você já faz parte deste acampamento!", ephemeral=True
                    )
                    return

                if int(atual.get("moedas", 0)) < TAXA_DESERCAO_MOEDAS:
                    await interaction.followup.send(
                        f"🪙 Você precisa de `{TAXA_DESERCAO_MOEDAS} Moedas` para cobrir os custos de deserção!",
                        ephemeral=True,
                    )
                    return

                novo_prest_saz = round(
                    int(atual.get("prestigio_temporada", 0)) * 0.60
                )
                res = await db.jogadores.update_one(
                    {
                        "_id": self.autor_id,
                        "moedas": {"$gte": TAXA_DESERCAO_MOEDAS},
                    },
                    {
                        "$inc": {"moedas": -TAXA_DESERCAO_MOEDAS},
                        "$set": {
                            "acampamento": self.selecionada,
                            "prestigio_temporada": novo_prest_saz,
                        },
                    },
                )
                if res.modified_count == 0:
                    await interaction.followup.send(
                        "⚠️ Moedas insuficientes para concluir a troca!",
                        ephemeral=True,
                    )
                    return
                texto_msg = (
                    f"🔄 Você trocou de bandeira e jurou lealdade ao **{FACCOES[self.selecionada]['emoji']} "
                    f"{FACCOES[self.selecionada]['nome']}**!"
                )
            else:
                await db.jogadores.update_one(
                    {"_id": self.autor_id},
                    {"$set": {"acampamento": self.selecionada}},
                )
                texto_msg = (
                    f"👑 **Juramento firmado!** Bem-vindo(a) ao **{FACCOES[self.selecionada]['emoji']} "
                    f"{FACCOES[self.selecionada]['nome']}**!"
                )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            ficha_nova = await garantir_dados_jogador_acampamento(db, ficha_nova)
            jogs = await carregar_jogadores_ranking(db)
            placar = calcular_placar_temporada(estado, jogs)

            embed = criar_embed_painel_acampamento(
                ficha_nova, interaction.user, estado, placar
            )
            await interaction.edit_original_response(
                content=texto_msg,
                embed=embed,
                view=ViewPainelAcampamento(self.autor_id, ficha_nova, estado),
            )


class ViewPainelAcampamento(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict, estado_doc: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self.estado_doc = estado_doc
        self._trava = asyncio.Lock()
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        eh_culto = obter_faccao_efetiva(self.jogador) == "culto"

        btn_cid = discord.ui.Button(
            label="Sabotar Cidades" if eh_culto else "Ajudar Cidadãos",
            emoji="🔥" if eh_culto else "🏙️",
            style=(
                discord.ButtonStyle.danger
                if eh_culto
                else discord.ButtonStyle.success
            ),
            row=0,
        )
        btn_cid.callback = self.abrir_acoes_cidade
        self.add_item(btn_cid)

        btn_cofre = discord.ui.Button(
            label="Ofertar ao Culto" if eh_culto else "Doar ao Cofre",
            emoji="🌑" if eh_culto else "🏰",
            style=discord.ButtonStyle.primary,
            row=0,
        )
        btn_cofre.callback = self.abrir_cofre
        self.add_item(btn_cofre)

        agora = int(time.time())
        ult_sup = int(self.jogador.get("ultimo_suprimento_ts", 0))
        em_espera_sup = (agora - ult_sup) < INTERVALO_SUPRIMENTO_DIARIO

        btn_sup = discord.ui.Button(
            label="Tributo Diário" if eh_culto else "Suprimento Diário",
            emoji="🎁",
            style=(
                discord.ButtonStyle.secondary
                if em_espera_sup
                else discord.ButtonStyle.success
            ),
            row=0,
        )
        btn_sup.callback = self.resgatar_diario
        self.add_item(btn_sup)

        btn_rk = discord.ui.Button(
            label="Placar (6 Meses)",
            emoji="📊",
            style=discord.ButtonStyle.secondary,
            row=0,
        )
        btn_rk.callback = self.ir_para_ranking
        self.add_item(btn_rk)

        premio_pend = self.jogador.get("premio_temporada_pendente")
        if isinstance(premio_pend, dict):
            destruiu = bool(premio_pend.get("culto_destruiu"))
            btn_pr = discord.ui.Button(
                label=(
                    "Resgatar Espólios da Destruição!"
                    if destruiu
                    else "Resgatar Baú da Seleção Real!"
                ),
                emoji="🔥" if destruiu else "👑",
                style=(
                    discord.ButtonStyle.danger
                    if destruiu
                    else discord.ButtonStyle.success
                ),
                row=1,
            )
            btn_pr.callback = self.resgatar_premio_temporada
            self.add_item(btn_pr)

        if not eh_culto:
            travado, _ = troca_faccao_bloqueada(self.estado_doc)
            btn_troca = discord.ui.Button(
                label=(
                    f"Troca Bloqueada (<{DIAS_TRAVA_TROCA}d)"
                    if travado
                    else "Trocar Candidata"
                ),
                emoji="🔒" if travado else "🔄",
                style=discord.ButtonStyle.secondary,
                disabled=travado,
                row=1,
            )
            btn_troca.callback = self.abrir_troca_candidata
            self.add_item(btn_troca)

    async def abrir_acoes_cidade(self, interaction: discord.Interaction):
        embed = criar_embed_acoes_cidade(self.jogador, self.estado_doc)
        await interaction.response.edit_message(
            content=None,
            embed=embed,
            view=ViewAcoesCidade(self.autor_id, self.jogador, self.estado_doc),
        )

    async def abrir_cofre(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        estado = await obter_ou_iniciar_temporada(db)
        jogs = await carregar_jogadores_ranking(db)
        placar = calcular_placar_temporada(estado, jogs)
        embed = criar_embed_cofre_faccao(self.jogador, estado, placar)
        await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=ViewCofreFaccao(self.autor_id, self.jogador, estado),
        )

    async def ir_para_ranking(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        estado = await obter_ou_iniciar_temporada(db)
        jogs = await carregar_jogadores_ranking(db)
        embed = criar_embed_ranking("faccoes", self.autor_id, estado, jogs)
        await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=ViewRanking(self.autor_id, estado, jogs, aba_inicial="faccoes"),
        )

    async def abrir_troca_candidata(self, interaction: discord.Interaction):
        travado, dias_rest = troca_faccao_bloqueada(self.estado_doc)
        if travado:
            await interaction.response.send_message(
                f"🔒 Faltam `{dias_rest}` dia(s) para o resultado da Seleção Real! "
                f"A troca de facção fica bloqueada nos últimos **{DIAS_TRAVA_TROCA} dias**.",
                ephemeral=True,
            )
            return
        embed = criar_embed_escolha_candidata(
            self.estado_doc, None, modo_troca=True
        )
        await interaction.response.edit_message(
            content=None,
            embed=embed,
            view=ViewEscolherAcampamento(
                self.autor_id, self.jogador, self.estado_doc, modo_troca=True
            ),
        )

    async def resgatar_diario(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de resgatar suprimentos!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            agora = int(time.time())
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_jogador_acampamento(db, atual)

            ult = int(atual.get("ultimo_suprimento_ts", 0))
            faltam = INTERVALO_SUPRIMENTO_DIARIO - (agora - ult)
            if faltam > 0:
                horas = faltam // 3600
                mins = (faltam % 3600) // 60
                await interaction.response.send_message(
                    f"⏳ Você já retirou seu suprimento diário! Próximo resgate em `{horas}h {mins}m`.",
                    ephemeral=True,
                )
                return

            await interaction.response.defer()
            estado = await obter_ou_iniciar_temporada(db)
            fk = obter_faccao_efetiva(atual) or "emilia"
            nv_base = int(
                ((estado.get("faccoes") or {}).get(fk) or {}).get("nivel", 1)
            )
            idx_pat, _, _, _ = obter_patente_info(atual)

            moedas_g = 60 + (nv_base * 20) + (idx_pat * 25)
            ganha_pedra = nv_base >= 4

            inc_doc = {
                "moedas": moedas_g,
                "inventario.appa": 1,
                "prestigio_temporada": 12,
                "prestigio_total": 12,
            }
            if ganha_pedra:
                inc_doc["inventario.pedra_magica"] = 1

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$inc": inc_doc,
                    "$set": {"ultimo_suprimento_ts": agora},
                },
            )
            estado = await adicionar_progresso_faccao(
                db, fk, poder_add=6, xp_cofre_add=15
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_jogador_acampamento(db, ficha_nova)
            self.estado_doc = estado
            self._montar_botoes()

            jogs = await carregar_jogadores_ranking(db)
            placar = calcular_placar_temporada(estado, jogs)
            extra_pedra = ", `+1x 💎 Pedra Mágica`" if ganha_pedra else ""
            await interaction.edit_original_response(
                content=(
                    f"🎁 **Suprimento Diário Resgatado!** Você recebeu **`+{moedas_g} 🪙`**, "
                    f"`+1x 🍎 Appa Fresco`{extra_pedra} e **`+12 Prestígio`**!"
                ),
                embed=criar_embed_painel_acampamento(
                    self.jogador, interaction.user, estado, placar
                ),
                view=self,
            )

    async def resgatar_premio_temporada(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de abrir o baú da temporada!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            premio = atual.get("premio_temporada_pendente")
            if not isinstance(premio, dict):
                await interaction.followup.send(
                    "⚠️ Nenhum prêmio pendente encontrado.", ephemeral=True
                )
                return

            moedas_p = int(premio.get("moedas", 1500))
            pedras_p = int(premio.get("pedras", 8))
            frags_p = int(premio.get("fragmentos_fator", 0))
            favores_p = int(premio.get("favores_od", 0))
            miasma_p = int(premio.get("miasma_extra", 0))
            destruiu = bool(premio.get("culto_destruiu"))
            era_p = int(premio.get("era", 1))

            inc_doc = {
                "moedas": moedas_p,
                "inventario.pedra_magica": pedras_p,
            }
            if frags_p > 0:
                inc_doc["evangelho.fragmentos_fator"] = frags_p
            if favores_p > 0:
                inc_doc["od_laguna.favores"] = favores_p
            if miasma_p > 0:
                inc_doc["miasma"] = miasma_p

            res = await db.jogadores.update_one(
                {
                    "_id": self.autor_id,
                    "premio_temporada_pendente": {"$exists": True},
                },
                {
                    "$inc": inc_doc,
                    "$unset": {"premio_temporada_pendente": ""},
                },
            )
            if res.modified_count == 0:
                return

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_jogador_acampamento(db, ficha_nova)
            estado = await obter_ou_iniciar_temporada(db)
            self.estado_doc = estado
            self._montar_botoes()

            jogs = await carregar_jogadores_ranking(db)
            placar = calcular_placar_temporada(estado, jogs)

            if destruiu:
                texto_premio = (
                    f"🔥 **TRIUNFO DO CULTO ({era_p}ª Era) — LUGUNICA DESTRUÍDA!**\n"
                    f"Dos escombros da Capital você saqueou **`+{moedas_p} 🪙`**, **`+{pedras_p}x 💎 Pedras Mágicas`**, "
                    f"**`+{frags_p} Fragmentos de Fator`** *(p/ `/evangelho`)* e **`+{miasma_p} Miasma`**!"
                )
            else:
                fk_v = premio.get("faccao", "emilia")
                nome_f = FACCOES.get(fk_v, FACCOES["emilia"])["nome"]
                texto_premio = (
                    f"👑 **VITÓRIA NA {era_p}ª SELEÇÃO REAL — {nome_f.upper()}!**\n"
                    f"Pela coroação você recebeu **`+{moedas_p} 🪙`**, **`+{pedras_p}x 💎 Pedras Mágicas`** "
                    f"e **`+{favores_p} Favores de Od Laguna`** *(p/ `/bencao`)*!"
                )

            await interaction.edit_original_response(
                content=texto_premio,
                embed=criar_embed_painel_acampamento(
                    self.jogador, interaction.user, estado, placar
                ),
                view=self,
            )


class ViewAcoesCidade(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict, estado_doc: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self.estado_doc = estado_doc
        self._trava = asyncio.Lock()
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        eh_culto = obter_faccao_efetiva(self.jogador) == "culto"
        inv = self.jogador.get("inventario") or {}
        appas = int(inv.get("appa", 0))
        mana = int(self.jogador.get("mana_atual", 0))
        estam = int(self.jogador.get("estamina_atual", 0))
        moedas = int(self.jogador.get("moedas", 0))

        if not eh_culto:
            b1 = discord.ui.Button(
                label="Doar 2 Appas (+35)",
                emoji="🍎",
                style=discord.ButtonStyle.success,
                disabled=(appas < 2),
                row=0,
            )
            b1.callback = self._criar_cb("appas")
            self.add_item(b1)

            b2 = discord.ui.Button(
                label="Curar Vila (20MP/15⚡)",
                emoji="💧",
                style=discord.ButtonStyle.primary,
                disabled=(mana < 20 or estam < 15),
                row=0,
            )
            b2.callback = self._criar_cb("energia")
            self.add_item(b2)

            b3 = discord.ui.Button(
                label="Patrulha (100 Moedas)",
                emoji="🛡️",
                style=discord.ButtonStyle.primary,
                disabled=(moedas < 100),
                row=0,
            )
            b3.callback = self._criar_cb("moedas")
            self.add_item(b3)
        else:
            b1 = discord.ui.Button(
                label="Miasma Poços (20MP/15⚡)",
                emoji="🧪",
                style=discord.ButtonStyle.danger,
                disabled=(mana < 20 or estam < 15),
                row=0,
            )
            b1.callback = self._criar_cb("energia")
            self.add_item(b1)

            b2 = discord.ui.Button(
                label="Queimar Estoques (2 Appas)",
                emoji="🔥",
                style=discord.ButtonStyle.danger,
                disabled=(appas < 2),
                row=0,
            )
            b2.callback = self._criar_cb("appas")
            self.add_item(b2)

            b3 = discord.ui.Button(
                label="Semear Terror (100 Moedas)",
                emoji="🌑",
                style=discord.ButtonStyle.danger,
                disabled=(moedas < 100),
                row=0,
            )
            b3.callback = self._criar_cb("moedas")
            self.add_item(b3)

        btn_voltar = discord.ui.Button(
            label="Voltar ao Acampamento",
            emoji="↩️",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        btn_voltar.callback = self.voltar
        self.add_item(btn_voltar)

    def _criar_cb(self, modo: str):
        async def _exec(interaction: discord.Interaction):
            await self._executar_acao_cidade(interaction, modo)

        return _exec

    async def voltar(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        estado = await obter_ou_iniciar_temporada(db)
        jogs = await carregar_jogadores_ranking(db)
        placar = calcular_placar_temporada(estado, jogs)
        embed = criar_embed_painel_acampamento(
            self.jogador, interaction.user, estado, placar
        )
        await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=ViewPainelAcampamento(self.autor_id, self.jogador, estado),
        )

    async def _executar_acao_cidade(
        self, interaction: discord.Interaction, modo: str
    ):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta atual antes de agir nas cidades!",
                    ephemeral=True,
                )
                return

            agora_mono = time.monotonic()
            rest = COOLDOWN_ACAO_CIDADE - (
                agora_mono - _cooldown_cidade.get(self.autor_id, 0.0)
            )
            if rest > 0:
                await interaction.response.send_message(
                    f"⏳ Aguarde `{rest:.0f}s` antes de realizar outra ação nas cidades!",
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
            atual = await garantir_dados_jogador_acampamento(db, atual)
            fk = obter_faccao_efetiva(atual)
            if not fk:
                return
            eh_culto = fk == "culto"

            inv = dict(atual.get("inventario") or {})
            filtro = {"_id": self.autor_id}
            inc_jog: Dict[str, int] = {}

            if modo == "appas":
                if int(inv.get("appa", 0)) < 2:
                    await interaction.followup.send(
                        "🍎 Você precisa de pelo menos `2x Appas Frescos`!",
                        ephemeral=True,
                    )
                    return
                filtro["inventario.appa"] = {"$gte": 2}
                inc_jog["inventario.appa"] = -2
                pts_cidade = 40 if eh_culto else 35
                xp_ganho = 50 if eh_culto else 45
                delta_int = -2 if eh_culto else 1
                dreno_riv = 14 if eh_culto else 0
                narrativa = (
                    "🔥 **Sabotagem concluída!** Você incendiou estoques reais nas rotas de Arlam!"
                    if eh_culto
                    else "🍎 **Apoio Cívico!** Você distribuiu mantimentos às famílias de Lugunica!"
                )
            elif modo == "energia":
                if (
                    int(atual.get("mana_atual", 0)) < 20
                    or int(atual.get("estamina_atual", 0)) < 15
                ):
                    await interaction.followup.send(
                        "💧 Você precisa de `20 Mana` e `15 Estamina` (use `/descansar` se precisar)!",
                        ephemeral=True,
                    )
                    return
                filtro["mana_atual"] = {"$gte": 20}
                filtro["estamina_atual"] = {"$gte": 15}
                inc_jog["mana_atual"] = -20
                inc_jog["estamina_atual"] = -15
                if eh_culto:
                    inc_jog["miasma"] = 1
                pts_cidade = 32 if eh_culto else 30
                xp_ganho = 40
                delta_int = -1 if eh_culto else 1
                dreno_riv = 10 if eh_culto else 0
                narrativa = (
                    "🧪 **Poços Contaminados!** Seu Miasma se espalhou pelos canais da cidade (`+1 Miasma`)!"
                    if eh_culto
                    else "💧 **Auxílio Comunitário!** Você curou feridos e ajudou a reerguer os abrigos!"
                )
            else:  # moedas
                if int(atual.get("moedas", 0)) < 100:
                    await interaction.followup.send(
                        "🪙 Você precisa de `100 Moedas`!", ephemeral=True
                    )
                    return
                filtro["moedas"] = {"$gte": 100}
                inc_jog["moedas"] = -100
                pts_cidade = 48 if eh_culto else 45
                xp_ganho = 55 if eh_culto else 50
                delta_int = -2 if eh_culto else 2
                dreno_riv = 18 if eh_culto else 0
                narrativa = (
                    "🌑 **Terror Urbano!** Mercenários espalharam o caos nos distritos reais!"
                    if eh_culto
                    else "🛡️ **Patrulha Financiada!** As ruas e estradas do Reino ficaram mais seguras!"
                )

            # Simula XP após descontos de mana/estamina
            copia_xp = dict(atual)
            if "mana_atual" in inc_jog:
                copia_xp["mana_atual"] = max(0, copia_xp["mana_atual"] - 20)
            if "estamina_atual" in inc_jog:
                copia_xp["estamina_atual"] = max(
                    0, copia_xp["estamina_atual"] - 15
                )
            campos_xp, subiu = aplicar_xp_personagem_em_memoria(
                copia_xp, xp_ganho
            )

            inc_jog["prestigio_temporada"] = pts_cidade
            inc_jog["prestigio_total"] = pts_cidade
            if subiu > 0:
                # Se subiu de nível, restaura HP/Mana/Estamina via $set sem conflitar com $inc
                inc_jog.pop("mana_atual", None)
                inc_jog.pop("estamina_atual", None)

            res = await db.jogadores.update_one(
                filtro,
                {"$inc": inc_jog, "$set": campos_xp},
            )
            if res.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Recursos insuficientes para concluir a ação!",
                    ephemeral=True,
                )
                return

            _cooldown_cidade[self.autor_id] = time.monotonic()

            # Se for o Culto da Bruxa, sabota a candidata real que tiver mais pontos cívicos!
            alvo_sabotado = None
            estado_at = await obter_ou_iniciar_temporada(db)
            if eh_culto and dreno_riv > 0:
                facs_db = estado_at.get("faccoes") or {}
                candidatas_ordenadas = sorted(
                    CHAVES_CANDIDATAS,
                    key=lambda k: int((facs_db.get(k) or {}).get("cidade_pontos", 0)),
                    reverse=True,
                )
                if (
                    candidatas_ordenadas
                    and int(
                        (facs_db.get(candidatas_ordenadas[0]) or {}).get(
                            "cidade_pontos", 0
                        )
                    )
                    > 0
                ):
                    alvo_sabotado = candidatas_ordenadas[0]

            novo_estado = await adicionar_progresso_faccao(
                db,
                fk,
                cidade_add=pts_cidade,
                xp_cofre_add=pts_cidade * 2,
                delta_integridade=delta_int,
                sabotar_rival_chave=alvo_sabotado,
                sabotar_rival_qtd=dreno_riv,
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_jogador_acampamento(db, ficha_nova)
            self.estado_doc = novo_estado
            self._montar_botoes()

            extra_sab = (
                f" *(Sabotou `-{dreno_riv}` pts de {FACCOES[alvo_sabotado]['curto']}!)*"
                if alvo_sabotado
                else ""
            )
            extra_up = (
                f" 🎉 **Nível {campos_xp['nivel']}!**" if subiu > 0 else ""
            )
            rot_pts = "Destruição" if eh_culto else "Apoio Cívico"

            await interaction.edit_original_response(
                content=(
                    f"{narrativa}\n"
                    f"✨ **`+{pts_cidade}` {rot_pts}** • **`+{pts_cidade}` Prestígio** • `+{xp_ganho} XP`{extra_sab}{extra_up}"
                ),
                embed=criar_embed_acoes_cidade(self.jogador, self.estado_doc),
                view=self,
            )


class ViewCofreFaccao(ViewBaseAutor):
    def __init__(self, autor_id: int, jogador: dict, estado_doc: dict):
        super().__init__(autor_id)
        self.jogador = jogador
        self.estado_doc = estado_doc
        self._trava = asyncio.Lock()
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        moedas = int(self.jogador.get("moedas", 0))
        pedras = int((self.jogador.get("inventario") or {}).get("pedra_magica", 0))

        b1 = discord.ui.Button(
            label="Doar 150 Moedas",
            emoji="🪙",
            style=discord.ButtonStyle.success,
            disabled=(moedas < 150),
            row=0,
        )
        b1.callback = self._criar_cb_doar("m150")
        self.add_item(b1)

        b2 = discord.ui.Button(
            label="Doar 500 Moedas",
            emoji="💰",
            style=discord.ButtonStyle.success,
            disabled=(moedas < 500),
            row=0,
        )
        b2.callback = self._criar_cb_doar("m500")
        self.add_item(b2)

        b3 = discord.ui.Button(
            label="Doar 3 Pedras",
            emoji="💎",
            style=discord.ButtonStyle.primary,
            disabled=(pedras < 3),
            row=0,
        )
        b3.callback = self._criar_cb_doar("p3")
        self.add_item(b3)

        btn_v = discord.ui.Button(
            label="Voltar ao Acampamento",
            emoji="↩️",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        btn_v.callback = self.voltar
        self.add_item(btn_v)

    def _criar_cb_doar(self, pacote: str):
        async def _doar(interaction: discord.Interaction):
            await self._processar_doacao(interaction, pacote)

        return _doar

    async def voltar(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        estado = await obter_ou_iniciar_temporada(db)
        jogs = await carregar_jogadores_ranking(db)
        placar = calcular_placar_temporada(estado, jogs)
        embed = criar_embed_painel_acampamento(
            self.jogador, interaction.user, estado, placar
        )
        await interaction.edit_original_response(
            content=None,
            embed=embed,
            view=ViewPainelAcampamento(self.autor_id, self.jogador, estado),
        )

    async def _processar_doacao(
        self, interaction: discord.Interaction, pacote: str
    ):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de doar ao cofre!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_jogador_acampamento(db, atual)
            fk = obter_faccao_efetiva(atual)
            if not fk:
                return

            if pacote == "m150":
                filtro = {"_id": self.autor_id, "moedas": {"$gte": 150}}
                inc_doc = {
                    "moedas": -150,
                    "prestigio_temporada": 15,
                    "prestigio_total": 15,
                }
                pts_tesouro, xp_base, desc_txt = 15, 40, "`150 Moedas`"
            elif pacote == "m500":
                filtro = {"_id": self.autor_id, "moedas": {"$gte": 500}}
                inc_doc = {
                    "moedas": -500,
                    "prestigio_temporada": 55,
                    "prestigio_total": 55,
                }
                pts_tesouro, xp_base, desc_txt = 55, 145, "`500 Moedas`"
            else:
                filtro = {
                    "_id": self.autor_id,
                    "inventario.pedra_magica": {"$gte": 3},
                }
                inc_doc = {
                    "inventario.pedra_magica": -3,
                    "prestigio_temporada": 45,
                    "prestigio_total": 45,
                }
                pts_tesouro, xp_base, desc_txt = 45, 120, "`3x 💎 Pedras Mágicas`"

            res = await db.jogadores.update_one(filtro, {"$inc": inc_doc})
            if res.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Recursos insuficientes para esta doação!",
                    ephemeral=True,
                )
                return

            novo_estado = await adicionar_progresso_faccao(
                db, fk, tesouro_add=pts_tesouro, xp_cofre_add=xp_base
            )
            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_jogador_acampamento(db, ficha_nova)
            self.estado_doc = novo_estado
            self._montar_botoes()

            jogs = await carregar_jogadores_ranking(db)
            placar = calcular_placar_temporada(novo_estado, jogs)
            await interaction.edit_original_response(
                content=(
                    f"🏰 **Contribuição registrada!** Você doou {desc_txt} e rendeu "
                    f"**`+{pts_tesouro}` Tesouro** e **`+{pts_tesouro}` Prestígio**!"
                ),
                embed=criar_embed_cofre_faccao(self.jogador, novo_estado, placar),
                view=self,
            )


class ViewRanking(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        estado_doc: dict,
        jogadores: List[dict],
        aba_inicial: str = "faccoes",
    ):
        super().__init__(autor_id)
        self.estado_doc = estado_doc
        self.jogadores = jogadores
        self.aba = aba_inicial
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        abas = [
            ("faccoes", "Seleção (6m)", "👑"),
            ("nivel", "Nível", "🏅"),
            ("moedas", "Fortuna", "🪙"),
            ("prestigio", "Prestígio", "🎖️"),
            ("historico", "Eras", "🏛️"),
        ]
        for chave, rotulo, emoji in abas:
            btn = discord.ui.Button(
                label=rotulo,
                emoji=emoji,
                style=(
                    discord.ButtonStyle.primary
                    if self.aba == chave
                    else discord.ButtonStyle.secondary
                ),
                row=0,
            )
            btn.callback = self._criar_cb_aba(chave)
            self.add_item(btn)

        btn_acamp = discord.ui.Button(
            label="Meu Acampamento / Culto",
            emoji="🏕️",
            style=discord.ButtonStyle.success,
            row=1,
        )
        btn_acamp.callback = self.ir_meu_acampamento
        self.add_item(btn_acamp)

    def _criar_cb_aba(self, nova_aba: str):
        async def _trocar(interaction: discord.Interaction):
            db = obter_db()
            self.aba = nova_aba
            if db is not None:
                await interaction.response.defer()
                self.estado_doc = await obter_ou_iniciar_temporada(db)
                self.jogadores = await carregar_jogadores_ranking(db)
                self._montar_botoes()
                embed = criar_embed_ranking(
                    self.aba, self.autor_id, self.estado_doc, self.jogadores
                )
                await interaction.edit_original_response(
                    content=None, embed=embed, view=self
                )
            else:
                self._montar_botoes()
                embed = criar_embed_ranking(
                    self.aba, self.autor_id, self.estado_doc, self.jogadores
                )
                await interaction.response.edit_message(
                    content=None, embed=embed, view=self
                )

        return _trocar

    async def ir_meu_acampamento(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta antes de abrir o painel do acampamento!",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            return
        await interaction.response.defer()
        jogador = await db.jogadores.find_one({"_id": self.autor_id})
        if not jogador or not (
            jogador.get("raca") and jogador.get("elemento")
        ):
            await interaction.followup.send(
                "🏪 Use `/iniciar` para despertar seu personagem primeiro!",
                ephemeral=True,
            )
            return

        jogador = await garantir_dados_jogador_acampamento(db, jogador)
        estado = await obter_ou_iniciar_temporada(db)
        fk = obter_faccao_efetiva(jogador)

        if fk is None:
            embed = criar_embed_escolha_candidata(estado, None, modo_troca=False)
            view = ViewEscolherAcampamento(
                self.autor_id, jogador, estado, modo_troca=False
            )
        else:
            jogs = await carregar_jogadores_ranking(db)
            placar = calcular_placar_temporada(estado, jogs)
            embed = criar_embed_painel_acampamento(
                jogador, interaction.user, estado, placar
            )
            view = ViewPainelAcampamento(self.autor_id, jogador, estado)

        await interaction.edit_original_response(
            content=None, embed=embed, view=view
        )


# =====================================================================
# HOOKS DINÂMICOS (PERFIL, COMBATE, LOJA, COMPANHEIRO E EVANGELHO)
# =====================================================================


class _InteractionProxyAcampamento:
    def __init__(self, real_interaction: discord.Interaction, interceptor):
        self._real = real_interaction
        self._interceptor = interceptor

    def __getattr__(self, name: str):
        return getattr(self._real, name)

    async def edit_original_response(self, **kwargs):
        await self._interceptor(self._real, kwargs)


def anexar_acampamento_no_embed_perfil(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    try:
        for f in embed.fields:
            if "Seleção Real" in getattr(f, "name", "") or "Concílio do Culto" in getattr(
                f, "name", ""
            ):
                return embed

        fk = obter_faccao_efetiva(jogador)
        _, nome_pat, emoji_pat, _ = obter_patente_info(jogador)
        prest_saz = int(jogador.get("prestigio_temporada", 0))
        prest_tot = int(jogador.get("prestigio_total", 0))
        titulos = jogador.get("titulos_temporada") or []

        if fk in FACCOES:
            fi = FACCOES[fk]
            linhas = [
                f"{fi['emoji']} **{fi['nome']}** • {emoji_pat} *{nome_pat}*",
                f"🎖️ Prestígio Sazonal: **`{prest_saz}`** *(Total: `{prest_tot}`)*",
            ]
        else:
            linhas = [
                "🏳️ *Sem Acampamento Real definido — jure lealdade em `/acampamento`!*"
            ]

        if titulos:
            ultimos_t = " • ".join(titulos[-2:])
            linhas.append(f"🏛️ **Honrarias de Era:** {ultimos_t}")

        nome_campo = (
            "🌑 Concílio do Culto & Era"
            if fk == "culto"
            else "🏕️ Acampamento & Seleção Real"
        )
        if len(embed.fields) < 24:
            embed.add_field(
                name=nome_campo,
                value="\n".join(linhas),
                inline=False,
            )
    except Exception:
        pass
    return embed


def _instalar_hook_perfil():
    for nome_mod in ("perfil", "registro"):
        mod = sys.modules.get(nome_mod)
        if mod is not None and hasattr(mod, "criar_embed_perfil"):
            fn_atual = getattr(mod, "criar_embed_perfil")
            if not getattr(fn_atual, "_hook_acampamento", False):
                def _criar_wrapper(fn_orig):
                    def _perfil_com_acampamento(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return anexar_acampamento_no_embed_perfil(emb, jogador)

                    _perfil_com_acampamento.__dict__.update(
                        getattr(fn_orig, "__dict__", {})
                    )
                    _perfil_com_acampamento._hook_acampamento = True
                    return _perfil_com_acampamento

                setattr(mod, "criar_embed_perfil", _criar_wrapper(fn_atual))


def _instalar_hook_companheiro():
    mod_comp = sys.modules.get("companheiro")
    if mod_comp is None or not hasattr(
        mod_comp, "calcular_chance_contrato_espirito"
    ):
        return
    fn_atual = getattr(mod_comp, "calcular_chance_contrato_espirito")
    if getattr(fn_atual, "_hook_acampamento", False):
        return

    def _chance_esp_com_acampamento(
        jogador: dict, especie_id: str, bonus_extra: float = 0.0
    ) -> Tuple[float, List[str]]:
        chance, notas = fn_atual(jogador, especie_id, bonus_extra=bonus_extra)
        fk = obter_faccao_efetiva(jogador)
        if fk == "emilia":
            chance = min(0.95, chance + 0.08)
            notas.append("❄️ Acamp. Emilia `+8%`")
        if (
            _cache_estado_mundo.get("estado_reino") == "reinado"
            and _cache_estado_mundo.get("governante_atual") == "emilia"
        ):
            chance = min(0.95, chance + 0.05)
            notas.append("👑 Édito Emilia `+5%`")
        return chance, notas

    _chance_esp_com_acampamento._hook_acampamento = True
    setattr(
        mod_comp,
        "calcular_chance_contrato_espirito",
        _chance_esp_com_acampamento,
    )


def _instalar_hook_evangelho():
    """Bloqueia traição via Evangelho Lacrado nos últimos 20 dias da temporada!"""
    mod_ev = sys.modules.get("evangelho")
    if mod_ev is None:
        return
    cls_corr = getattr(mod_ev, "ViewCorromperParaBispo", None)
    if cls_corr is None or getattr(cls_corr, "_hook_trava_temporada", False):
        return

    orig_conf = cls_corr.confirmar_corrupcao

    async def _confirmar_corrupcao_com_trava(
        self, interaction: discord.Interaction
    ):
        db = obter_db()
        if db is not None:
            estado = await obter_ou_iniciar_temporada(db)
            travado, dias_rest = troca_faccao_bloqueada(estado)
            if travado:
                await interaction.response.send_message(
                    f"🔒 **Traição Bloqueada na Reta Final!** Faltam apenas `{dias_rest}` dia(s) para o desfecho da Seleção Real. "
                    f"Ninguém pode mudar de facção nos últimos **{DIAS_TRAVA_TROCA} dias** da temporada!",
                    ephemeral=True,
                )
                return
        await orig_conf(self, interaction)

    cls_corr.confirmar_corrupcao = _confirmar_corrupcao_com_trava
    cls_corr._hook_trava_temporada = True


def _instalar_hook_loja():
    mod_loja = sys.modules.get("loja")
    if mod_loja is None:
        return

    # 1. Reflete Lugunica Destruída pelo Culto na vitrine da /loja
    fn_emb_loja = getattr(mod_loja, "criar_embed_loja", None)
    if fn_emb_loja is not None and not getattr(
        fn_emb_loja, "_hook_acampamento", False
    ):
        def _embed_loja_com_era(
            jogador: dict, aba: str, item_selecionado: Optional[str] = None
        ):
            emb = fn_emb_loja(jogador, aba, item_selecionado)
            if _cache_estado_mundo.get("estado_reino") == "ruinas":
                eh_b = jogador.get("alinhamento") == "bispo"
                if eh_b and "Triunfante" not in (emb.title or ""):
                    emb.title = (emb.title or "").replace(
                        "🌑 Mercado Negro dos Becos",
                        "🔥 Mercado Negro das Ruínas (Domínio do Culto)",
                    )
                elif not eh_b and "Escombros" not in (emb.title or ""):
                    emb.title = (emb.title or "").replace(
                        "🏪 Distrito Comercial de Lugunica",
                        "🏚️ Mercado de Sobreviventes (Capital em Ruínas)",
                    )
            return emb

        _embed_loja_com_era._hook_acampamento = True
        setattr(mod_loja, "criar_embed_loja", _embed_loja_com_era)

    # 2. Bônus comercial do Acampamento de Anastasia (8% reembolso + 4 moedas/pedra)
    cls_vloja = getattr(mod_loja, "ViewLoja", None)
    if cls_vloja is not None and not getattr(
        cls_vloja, "_hook_anastasia", False
    ):
        orig_comp_sup = cls_vloja._executar_compra_suprimento
        orig_comp_eq = cls_vloja._executar_compra_equipamento
        orig_vend_pedra = cls_vloja._vender_pedras

        async def _compra_sup_anastasia(
            self, interaction: discord.Interaction, qtd: int
        ):
            moedas_antes = int(self.jogador.get("moedas", 0))

            async def _interc(real_i: discord.Interaction, kw: dict):
                msg = kw.get("content") or ""
                if (
                    obter_faccao_efetiva(self.jogador) == "anastasia"
                    and msg.startswith("🛒")
                ):
                    gasto = max(0, moedas_antes - int(self.jogador.get("moedas", 0)))
                    reembolso = max(1, round(gasto * 0.08)) if gasto > 0 else 0
                    db = obter_db()
                    if reembolso > 0 and db is not None:
                        await db.jogadores.update_one(
                            {"_id": self.autor_id},
                            {"$inc": {"moedas": reembolso}},
                        )
                        self.jogador["moedas"] = (
                            int(self.jogador.get("moedas", 0)) + reembolso
                        )
                        kw["content"] = (
                            msg + f" *(💰 Bônus Hoshin: `+{reembolso} 🪙` reembolsados!)*"
                        )
                        kw["embed"] = mod_loja.criar_embed_loja(
                            self.jogador, self.aba, self.selecionado
                        )
                await real_i.edit_original_response(**kw)

            await orig_comp_sup(
                self, _InteractionProxyAcampamento(interaction, _interc), qtd
            )

        async def _compra_eq_anastasia(
            self, interaction: discord.Interaction, equipar_agora: bool
        ):
            moedas_antes = int(self.jogador.get("moedas", 0))

            async def _interc(real_i: discord.Interaction, kw: dict):
                msg = kw.get("content") or ""
                if obter_faccao_efetiva(self.jogador) == "anastasia" and (
                    msg.startswith("🛒") or msg.startswith("⚡")
                ):
                    gasto = max(0, moedas_antes - int(self.jogador.get("moedas", 0)))
                    reembolso = max(1, round(gasto * 0.08)) if gasto > 0 else 0
                    db = obter_db()
                    if reembolso > 0 and db is not None:
                        await db.jogadores.update_one(
                            {"_id": self.autor_id},
                            {"$inc": {"moedas": reembolso}},
                        )
                        self.jogador["moedas"] = (
                            int(self.jogador.get("moedas", 0)) + reembolso
                        )
                        kw["content"] = (
                            msg + f" *(💰 Bônus Hoshin: `+{reembolso} 🪙` reembolsados!)*"
                        )
                        kw["embed"] = mod_loja.criar_embed_loja(
                            self.jogador, self.aba, self.selecionado
                        )
                await real_i.edit_original_response(**kw)

            await orig_comp_eq(
                self,
                _InteractionProxyAcampamento(interaction, _interc),
                equipar_agora,
            )

        async def _venda_pedras_anastasia(
            self, interaction: discord.Interaction, qtd: int
        ):
            pedras_antes = int(
                (self.jogador.get("inventario") or {}).get("pedra_magica", 0)
            )

            async def _interc(real_i: discord.Interaction, kw: dict):
                msg = kw.get("content") or ""
                if obter_faccao_efetiva(
                    self.jogador
                ) == "anastasia" and msg.startswith("💰 Você vendeu"):
                    pedras_dep = int(
                        (self.jogador.get("inventario") or {}).get(
                            "pedra_magica", 0
                        )
                    )
                    vendidas = max(0, pedras_antes - pedras_dep)
                    extra = vendidas * 4
                    db = obter_db()
                    if extra > 0 and db is not None:
                        await db.jogadores.update_one(
                            {"_id": self.autor_id},
                            {"$inc": {"moedas": extra}},
                        )
                        self.jogador["moedas"] = (
                            int(self.jogador.get("moedas", 0)) + extra
                        )
                        kw["content"] = (
                            msg + f" *(💰 Companhia Hoshin: `+{extra} 🪙` extras!)*"
                        )
                        kw["embed"] = mod_loja.criar_embed_loja(
                            self.jogador, self.aba, self.selecionado
                        )
                await real_i.edit_original_response(**kw)

            await orig_vend_pedra(
                self, _InteractionProxyAcampamento(interaction, _interc), qtd
            )

        cls_vloja._executar_compra_suprimento = _compra_sup_anastasia
        cls_vloja._executar_compra_equipamento = _compra_eq_anastasia
        cls_vloja._vender_pedras = _venda_pedras_anastasia
        cls_vloja._hook_anastasia = True


def _instalar_hook_combate():
    mod_cb = sys.modules.get("combate")
    if mod_cb is None:
        return

    # 1. Passivas de Combate das Facções & Éditos / Ruínas em EstadoCombate
    cls_est = getattr(mod_cb, "EstadoCombate", None)
    if cls_est is not None and not getattr(cls_est, "_hook_acampamento", False):
        orig_atq = cls_est.obter_atq_efetivo
        orig_def = cls_est.obter_def_efetiva
        orig_crit = cls_est.rolar_critico
        tem_global = hasattr(cls_est, "bonus_dano_global")
        orig_global = getattr(cls_est, "bonus_dano_global", None)
        tem_cura = hasattr(cls_est, "mult_cura")
        orig_cura = getattr(cls_est, "mult_cura", None)

        def _novo_atq_acamp(self) -> float:
            val = orig_atq(self)
            fk = obter_faccao_efetiva(self.jogador)
            esc = _escala_patente(self.jogador)
            if fk == "crusch":
                val *= 1.0 + (0.06 + esc)
            if (
                _cache_estado_mundo.get("estado_reino") == "reinado"
                and _cache_estado_mundo.get("governante_atual") == "priscilla"
                and self.jogador.get("alinhamento") != "bispo"
            ):
                val *= 1.05
            return val

        def _nova_def_acamp(self) -> float:
            val = orig_def(self)
            fk = obter_faccao_efetiva(self.jogador)
            if fk == "crusch":
                val *= 1.0 + (0.06 + _escala_patente(self.jogador))
            return val

        def _novo_crit_acamp(self, bonus_extra: float = 0.0) -> bool:
            fk = obter_faccao_efetiva(self.jogador)
            if fk == "priscilla":
                bonus_extra += 0.06 + _escala_patente(self.jogador)
            return orig_crit(self, bonus_extra=bonus_extra)

        if tem_global and orig_global is not None:
            def _novo_global_acamp(self, fisico_ou_hab: bool = True) -> float:
                mult = orig_global(self, fisico_ou_hab=fisico_ou_hab)
                fk = obter_faccao_efetiva(self.jogador)
                esc = _escala_patente(self.jogador)

                if fk == "emilia" and not fisico_ou_hab:
                    mult *= 1.0 + (0.08 + esc)
                elif fk == "priscilla":
                    hp_at = self.jogador.get("hp_atual", 100)
                    hp_mx = max(1, self.jogador.get("hp_max", 100))
                    if (hp_at / hp_mx) >= 0.70:
                        mult *= 1.12
                elif fk == "culto":
                    mult *= 1.0 + (0.08 + esc)
                    if _cache_estado_mundo.get("estado_reino") == "ruinas":
                        mult *= 1.10
                return mult

            cls_est.bonus_dano_global = _novo_global_acamp

        if tem_cura and orig_cura is not None:
            def _nova_cura_acamp(self) -> float:
                mult = orig_cura(self)
                fk = obter_faccao_efetiva(self.jogador)
                if fk == "emilia":
                    mult *= 1.0 + (0.08 + _escala_patente(self.jogador))
                if (
                    _cache_estado_mundo.get("estado_reino") == "reinado"
                    and _cache_estado_mundo.get("governante_atual") == "emilia"
                ):
                    mult *= 1.05
                return mult

            cls_est.mult_cura = _nova_cura_acamp

        cls_est.obter_atq_efetivo = _novo_atq_acamp
        cls_est.obter_def_efetiva = _nova_def_acamp
        cls_est.rolar_critico = _novo_crit_acamp
        cls_est._hook_acampamento = True

    # 2. Visual de Lugunica Destruída pelo Culto em criar_embed_combate
    fn_emb_cb = getattr(mod_cb, "criar_embed_combate", None)
    if fn_emb_cb is not None and not getattr(
        fn_emb_cb, "_hook_acampamento", False
    ):
        def _embed_combate_com_era(estado):
            emb = fn_emb_cb(estado)
            if _cache_estado_mundo.get("estado_reino") == "ruinas":
                reg_k = getattr(estado, "regiao_chave", "arlam")
                if reg_k in REGIOES_DESTRUIDAS_CULTO:
                    em_d, nome_d = REGIOES_DESTRUIDAS_CULTO[reg_k]
                    emb.title = f"{em_d} {nome_d} — Turno {estado.turno}"
                    if not estado.inimigo.get("raro"):
                        emb.color = 0x8E44AD
                    aviso_ruina = "🔥 *A região está em ruínas após o triunfo do Culto da Bruxa!*\n"
                    if estado.turno == 1 and "em ruínas após o triunfo" not in (
                        emb.description or ""
                    ):
                        emb.description = aviso_ruina + (emb.description or "")
            return emb

        _embed_combate_com_era._hook_acampamento = True
        setattr(mod_cb, "criar_embed_combate", _embed_combate_com_era)

    # 3. Turno (Regen Mana Emilia + Esquiva/Fuga Felt) e Vitória (Prestígio, Poder, XP/Moedas/Drops)
    cls_vcb = getattr(mod_cb, "ViewCombate", None)
    if cls_vcb is not None and not getattr(
        cls_vcb, "_hook_acampamento_vcb", False
    ):
        orig_turno = cls_vcb._processar_turno
        orig_vit = cls_vcb._finalizar_vitoria

        async def _turno_com_acampamento(
            self,
            interaction: discord.Interaction,
            acao: str,
            item_id: Optional[str] = None,
        ):
            j = self.estado.jogador
            fk = obter_faccao_efetiva(j)
            bonus_agi_felt = 0
            if fk == "felt":
                # +18 a +28 AGI temporária durante a resolução equivale a ~+6% a +10% Esquiva/Fuga!
                idx_p, _, _, _ = obter_patente_info(j)
                bonus_agi_felt = 18 + (idx_p * 3)
                j["agilidade"] = int(j.get("agilidade", 10)) + bonus_agi_felt

            turno_antes = self.estado.turno
            try:
                await orig_turno(self, interaction, acao, item_id=item_id)
            finally:
                if bonus_agi_felt > 0:
                    j["agilidade"] = max(
                        1, int(j.get("agilidade", 10)) - bonus_agi_felt
                    )

            # Regeneração de Mana por turno do Acampamento de Emilia
            if (
                fk == "emilia"
                and not self.estado.encerrado
                and self.estado.turno > turno_antes
                and j["mana_atual"] < j["mana_max"]
            ):
                idx_p, _, _, _ = obter_patente_info(j)
                ganho_m = min(
                    j["mana_max"] - j["mana_atual"], 2 + (idx_p // 2)
                )
                if ganho_m > 0:
                    j["mana_atual"] += ganho_m
                    db = obter_db()
                    if db is not None:
                        await db.jogadores.update_one(
                            {"_id": self.autor_id},
                            {"$set": {"mana_atual": j["mana_atual"]}},
                        )

        async def _vitoria_com_acampamento(
            self, interaction: discord.Interaction, db
        ):
            async def _interc_vit(real_i: discord.Interaction, kw: dict):
                try:
                    estado_glob = await obter_ou_iniciar_temporada(db)
                    j = self.estado.jogador
                    ini = self.estado.inimigo
                    fk = obter_faccao_efetiva(j)

                    if fk in FACCOES:
                        esc = _escala_patente(j)
                        est_reino = estado_glob.get("estado_reino", "paz")
                        gov = estado_glob.get("governante_atual")

                        prest_g = 10 + (int(ini.get("nivel", 1)) // 4)
                        if ini.get("raro"):
                            prest_g += 12
                        if fk == "culto":
                            prest_g += min(10, int(j.get("miasma", 1)))

                        xp_extra = 0
                        moedas_extra = 0
                        drop_felt_txt = ""
                        inc_v: Dict[str, int] = {
                            "prestigio_temporada": prest_g,
                            "prestigio_total": prest_g,
                        }

                        if fk == "crusch":
                            xp_extra += max(
                                2, round(int(ini.get("xp", 20)) * (0.10 + esc))
                            )
                        if (
                            est_reino == "reinado"
                            and gov == "crusch"
                            and fk != "culto"
                        ):
                            xp_extra += max(
                                2, round(int(ini.get("xp", 20)) * 0.06)
                            )

                        if fk == "anastasia":
                            moedas_extra += max(
                                2,
                                round(
                                    int(ini.get("moedas", 15)) * (0.12 + esc)
                                ),
                            )
                        elif fk == "culto":
                            mult_c = (
                                0.20 if est_reino == "ruinas" else 0.10
                            )
                            moedas_extra += max(
                                2, round(int(ini.get("moedas", 15)) * mult_c)
                            )

                        if (
                            est_reino == "reinado"
                            and gov == "anastasia"
                            and fk != "culto"
                        ):
                            moedas_extra += max(
                                2, round(int(ini.get("moedas", 15)) * 0.08)
                            )

                        chance_saque_extra = 0.0
                        if fk == "felt":
                            chance_saque_extra += 0.10 + esc
                        if (
                            est_reino == "reinado"
                            and gov == "felt"
                            and fk != "culto"
                        ):
                            chance_saque_extra += 0.06

                        if (
                            chance_saque_extra > 0
                            and random.random() < chance_saque_extra
                        ):
                            inc_v["inventario.pedra_magica"] = 1
                            drop_felt_txt = " • `+1x 💎 Pedra (Saque Felt)`"

                        if moedas_extra > 0:
                            inc_v["moedas"] = moedas_extra

                        # Aplica XP extra com segurança caso cruze o limite de nível
                        set_v = {}
                        if xp_extra > 0:
                            ficha_db = await db.jogadores.find_one(
                                {"_id": self.autor_id}
                            )
                            if ficha_db:
                                campos_xp, _ = aplicar_xp_personagem_em_memoria(
                                    ficha_db, xp_extra
                                )
                                set_v.update(campos_xp)

                        upd_op = {"$inc": inc_v}
                        if set_v:
                            upd_op["$set"] = set_v
                        await db.jogadores.update_one(
                            {"_id": self.autor_id}, upd_op
                        )

                        await adicionar_progresso_faccao(
                            db,
                            fk,
                            poder_add=prest_g,
                            xp_cofre_add=max(10, prest_g),
                        )

                        emb = kw.get("embed")
                        if emb is not None:
                            fi = FACCOES[fk]
                            partes_b = [f"`+{prest_g} Prestígio`"]
                            if xp_extra > 0:
                                partes_b.append(f"`+{xp_extra} XP`")
                            if moedas_extra > 0:
                                partes_b.append(f"`+{moedas_extra} 🪙`")
                            linha_fac = (
                                f"\n{fi['emoji']} **{fi['curto']}:** "
                                + " • ".join(partes_b)
                                + drop_felt_txt
                            )
                            if (
                                len(emb.description or "") + len(linha_fac)
                                <= 4096
                            ):
                                emb.description = (
                                    emb.description or ""
                                ) + linha_fac
                except Exception:
                    pass

                await real_i.edit_original_response(**kw)

            await orig_vit(
                self, _InteractionProxyAcampamento(interaction, _interc_vit), db
            )

        cls_vcb._processar_turno = _turno_com_acampamento
        cls_vcb._finalizar_vitoria = _vitoria_com_acampamento
        cls_vcb._hook_acampamento_vcb = True

    # 4. Se Lugunica estiver em Ruínas, aumenta aparição de Mabestas Raras!
    fn_gerar = getattr(mod_cb, "gerar_inimigo", None)
    if fn_gerar is not None and not getattr(
        fn_gerar, "_hook_acampamento", False
    ):
        def _gerar_inimigo_com_era(
            regiao_chave: str,
            nivel_jogador: int,
            miasma: int = 0,
            **kwargs,
        ):
            if _cache_estado_mundo.get("estado_reino") == "ruinas":
                miasma = miasma + 8
            return fn_gerar(regiao_chave, nivel_jogador, miasma=miasma, **kwargs)

        _gerar_inimigo_com_era._hook_acampamento = True
        setattr(mod_cb, "gerar_inimigo", _gerar_inimigo_com_era)


def instalar_todos_hooks_acampamento():
    _instalar_hook_perfil()
    _instalar_hook_companheiro()
    _instalar_hook_evangelho()
    _instalar_hook_loja()
    _instalar_hook_combate()


# =====================================================================
# COG PRINCIPAL (/ACAMPAMENTO E /RANKING)
# =====================================================================


class Acampamento(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_todos_hooks_acampamento()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_todos_hooks_acampamento()
        db = obter_db()
        if db is not None:
            try:
                await obter_ou_iniciar_temporada(db)
            except Exception:
                pass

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
        name="acampamento",
        description="Acesse seu Acampamento da Seleção Real ou o Culto da Bruxa, ajude/sabote cidades e doe ao cofre",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def acampamento(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Finalize a luta antes de visitar seu acampamento.",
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
        instalar_todos_hooks_acampamento()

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
                "🏪 Conclua seu despertar completo em Lugunica (incluindo seu Caminho) usando `/iniciar` ou `/perfil` primeiro!"
            )
            return

        jogador = await garantir_dados_jogador_acampamento(db, jogador)
        estado = await obter_ou_iniciar_temporada(db)
        fk = obter_faccao_efetiva(jogador)

        if fk is None:
            embed = criar_embed_escolha_candidata(
                estado, None, modo_troca=False
            )
            view = ViewEscolherAcampamento(
                interaction.user.id, jogador, estado, modo_troca=False
            )
            await interaction.followup.send(embed=embed, view=view)
            return

        jogadores_todos = await carregar_jogadores_ranking(db)
        placar = calcular_placar_temporada(estado, jogadores_todos)
        embed = criar_embed_painel_acampamento(
            jogador, interaction.user, estado, placar
        )
        view = ViewPainelAcampamento(interaction.user.id, jogador, estado)
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="ranking",
        description="Veja o placar da Seleção Real vs. Culto (6 meses), Top Nível, Fortuna, Prestígio e Hall das Eras",
    )
    @app_commands.describe(
        categoria="Escolha qual placar de Lugunica deseja abrir (opcional)"
    )
    @app_commands.choices(
        categoria=[
            app_commands.Choice(
                name="👑 Guerra de 6 Meses: Seleção Real vs. Culto",
                value="faccoes",
            ),
            app_commands.Choice(
                name="🏅 Top Nível & XP", value="nivel"
            ),
            app_commands.Choice(
                name="🪙 Top Fortuna (Moedas)", value="moedas"
            ),
            app_commands.Choice(
                name="🎖️ Top Prestígio da Temporada", value="prestigio"
            ),
            app_commands.Choice(
                name="🏛️ Hall das Eras (Campeões & Cataclismos)",
                value="historico",
            ),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def ranking(
        self,
        interaction: discord.Interaction,
        categoria: Optional[app_commands.Choice[str]] = None,
    ):
        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique a variável `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return

        await interaction.response.defer()
        instalar_todos_hooks_acampamento()

        try:
            estado = await obter_ou_iniciar_temporada(db)
            jogadores_todos = await carregar_jogadores_ranking(db)
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao carregar o ranking no MongoDB: `{erro}`"
            )
            return

        aba = categoria.value if categoria else "faccoes"
        embed = criar_embed_ranking(
            aba, interaction.user.id, estado, jogadores_todos
        )
        view = ViewRanking(
            interaction.user.id, estado, jogadores_todos, aba_inicial=aba
        )
        await interaction.followup.send(embed=embed, view=view)


async def _sincronizar_hooks_pos_boot():
    for atraso in (0.5, 2.5, 6.0):
        await asyncio.sleep(atraso)
        instalar_todos_hooks_acampamento()


async def setup(bot: commands.Bot):
    await bot.add_cog(Acampamento(bot))
    try:
        asyncio.create_task(_sincronizar_hooks_pos_boot())
    except Exception:
        instalar_todos_hooks_acampamento()
