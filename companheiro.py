import asyncio
import os
import random
import sys
import time
import uuid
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

MAX_COMPANHEIROS = 6
NIVEL_MAX_VINCULO = 10
COOLDOWN_COMUNHAO = 60.0

_cooldown_comunhao: Dict[int, float] = {}

ITENS_LOJA_COMPANHEIRO = {
    "sino_domador": {
        "nome": "Grilhão Quebra-Chifre",
        "emoji": "⛓️",
        "preco": 160,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": (
            "*(Domador)* Permite tentar **domar uma Mabesta** derrotada em `/cacar` "
            "(consumido ao tentar domar se você não tiver Gula ou Manipulação de Majus)."
        ),
        "resumo_menu": "160 Moedas • Permite domar Mabestas derrotadas em /cacar",
        "resumo_uso": "Usado na vitória do /cacar para domar Mabestas",
    },
    "oferenda_espiritual": {
        "nome": "Cristal de Oferenda Espiritual",
        "emoji": "🎐",
        "preco": 140,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": (
            "*(Artes Espirituais)* Zera a espera de `/comunhao` (ou atrai Espírito na próxima caça) "
            "com mais chance de raridade elevada e **`+25%`** no contrato."
        ),
        "resumo_menu": "140 Moedas • Atrai Espíritos raros e +25% no contrato",
        "resumo_uso": "Ativa atração de Espírito raro e zera espera de /comunhao",
    },
}

ELEMENTOS_NOMES = {
    "fogo": ("🔥", "Fogo"),
    "agua": ("💧", "Água"),
    "vento": ("🌪️", "Vento"),
    "terra": ("🪨", "Terra"),
    "yin": ("🌑", "Yin"),
    "yang": ("☀️", "Yang"),
}

TIERS_ESPIRITOS = {
    "comum": {
        "raridade": "Comum",
        "cor": 0x95A5A6,
        "mult_poder": 0.34,
        "chance_base": 0.64,
        "pedras_libertar": 1,
        "nivel_min": 1,
        "peso": 48,
    },
    "raro": {
        "raridade": "Raro",
        "cor": 0x3498DB,
        "mult_poder": 0.46,
        "chance_base": 0.46,
        "pedras_libertar": 2,
        "nivel_min": 1,
        "peso": 31,
    },
    "epico": {
        "raridade": "Épico",
        "cor": 0x9B59B6,
        "mult_poder": 0.60,
        "chance_base": 0.30,
        "pedras_libertar": 4,
        "nivel_min": 13,
        "peso": 15,
    },
    "lendario": {
        "raridade": "Lendário",
        "cor": 0xF1C40F,
        "mult_poder": 0.78,
        "chance_base": 0.16,
        "pedras_libertar": 7,
        "nivel_min": 25,
        "peso": 6,
    },
}

CATALOGO_ESPIRITOS = {
    # ===================== MICRO-ESPÍRITOS (COMUM) =====================
    "micro_fogo": {
        "nome": "Micro-Espírito de Fogo",
        "emoji": "🔥",
        "elemento": "fogo",
        "tier": "comum",
        "papel_txt": "Dispara centelhas térmicas todo turno e amplia seu ataque.",
    },
    "micro_agua": {
        "nome": "Micro-Espírito de Água",
        "emoji": "💧",
        "elemento": "agua",
        "tier": "comum",
        "papel_txt": "Ataca com gotas de mana e regenera seu HP todo turno.",
    },
    "micro_vento": {
        "nome": "Micro-Espírito de Vento",
        "emoji": "🌪️",
        "elemento": "vento",
        "tier": "comum",
        "papel_txt": "Corta a defesa inimiga com brisas velozes.",
    },
    "micro_terra": {
        "nome": "Micro-Espírito de Terra",
        "emoji": "🪨",
        "elemento": "terra",
        "tier": "comum",
        "papel_txt": "Ergue cascalho protetor (+DEF) e golpeia o alvo.",
    },
    "micro_yin": {
        "nome": "Micro-Espírito de Yin",
        "emoji": "🌑",
        "elemento": "yin",
        "tier": "comum",
        "papel_txt": "Lança sombra espiritual, restaura Mana e pode cegar o alvo.",
    },
    "micro_yang": {
        "nome": "Micro-Espírito de Yang",
        "emoji": "☀️",
        "elemento": "yang",
        "tier": "comum",
        "papel_txt": "Irradia luz cálida (+ATQ/DEF) e restaura Estamina.",
    },
    # ===================== ESPÍRITOS MENORES (RARO) =====================
    "menor_fogo": {
        "nome": "Espírito Menor Carmesim",
        "emoji": "🔥",
        "elemento": "fogo",
        "tier": "raro",
        "papel_txt": "Explosões de calor/gelo todo turno e bônus ofensivo.",
    },
    "menor_agua": {
        "nome": "Espírito Menor Cristalina",
        "emoji": "💧",
        "elemento": "agua",
        "tier": "raro",
        "papel_txt": "Cura constante de HP por turno e estacas d'água.",
    },
    "menor_vento": {
        "nome": "Espírito Menor Zéfiro",
        "emoji": "🌪️",
        "elemento": "vento",
        "tier": "raro",
        "papel_txt": "Rajadas críticas que perfuram a defesa da Mabesta.",
    },
    "menor_terra": {
        "nome": "Espírito Menor de Quartzo",
        "emoji": "🪨",
        "elemento": "terra",
        "tier": "raro",
        "papel_txt": " Reforça sua Defesa contra golpes e ataca com rochas.",
    },
    "menor_yin": {
        "nome": "Espírito Menor Crepuscular",
        "emoji": "🌑",
        "elemento": "yin",
        "tier": "raro",
        "papel_txt": "Drena Mana para você e tem chance de aplicar Shamak.",
    },
    "menor_yang": {
        "nome": "Espírito Menor Alvorada",
        "emoji": "☀️",
        "elemento": "yang",
        "tier": "raro",
        "papel_txt": "Aumenta ATQ/DEF passivamente e revigora Estamina.",
    },
    # ===================== ESPÍRITOS MAIORES (ÉPICO) =====================
    "maior_fogo": {
        "nome": "Espírito Maior Salamandra Boreal",
        "emoji": "🔥",
        "elemento": "fogo",
        "tier": "epico",
        "papel_txt": "Chamas glaciais de alto impacto mágico a cada turno.",
    },
    "maior_agua": {
        "nome": "Espírito Maior Ninfa das Águas",
        "emoji": "💧",
        "elemento": "agua",
        "tier": "epico",
        "papel_txt": "Forte restauração contínua de HP e cristais perfurantes.",
    },
    "maior_vento": {
        "nome": "Espírito Maior Falcão Celeste",
        "emoji": "🌪️",
        "elemento": "vento",
        "tier": "epico",
        "papel_txt": "Lâminas sônicas com alta chance crítica e perfuração.",
    },
    "maior_terra": {
        "nome": "Espírito Maior Bastião de Jade",
        "emoji": "🪨",
        "elemento": "terra",
        "tier": "epico",
        "papel_txt": "Escudo mineral robusto (+DEF) e abalo sísmico.",
    },
    "maior_yin": {
        "nome": "Espírito Maior Espectro Astral",
        "emoji": "🌑",
        "elemento": "yin",
        "tier": "epico",
        "papel_txt": "Estacas de sombra, regeneração de Mana e névoa Shamak.",
    },
    "maior_yang": {
        "nome": "Espírito Maior Prisma Solar",
        "emoji": "☀️",
        "elemento": "yang",
        "tier": "epico",
        "papel_txt": "Bênção luminosa (+ATQ/DEF), dano solar e Estamina.",
    },
    # ===================== GRANDES ESPÍRITOS (LENDÁRIO) =====================
    "grande_fogo": {
        "nome": "Grande Espírito: Besta do Fim Glacial",
        "emoji": "❄️",
        "elemento": "fogo",
        "tier": "lendario",
        "papel_txt": "Zero Absoluto: dano massivo de temperatura e aura ofensiva.",
    },
    "grande_agua": {
        "nome": "Grande Espírito: Ondina Celeste de Od",
        "emoji": "💧",
        "elemento": "agua",
        "tier": "lendario",
        "papel_txt": "Maré Vital: grande cura de HP por turno e torrente espiritual.",
    },
    "grande_vento": {
        "nome": "Grande Espírito: Sílfide das Lâminas Reais",
        "emoji": "🌪️",
        "elemento": "vento",
        "tier": "lendario",
        "papel_txt": "Tempestade Cortante: ataques críticos que ignoram defesas.",
    },
    "grande_terra": {
        "nome": "Grande Espírito: Titã de Piroxênio",
        "emoji": "🪨",
        "elemento": "terra",
        "tier": "lendario",
        "papel_txt": "Muralha Eterna: alta proteção (+DEF) e esmagamento telúrico.",
    },
    "grande_yin": {
        "nome": "Grande Espírito: Guardião da Biblioteca",
        "emoji": "🌑",
        "elemento": "yin",
        "tier": "lendario",
        "papel_txt": "Minya & Shamak: estacas sombrias, recarga de Mana e cegueira.",
    },
    "grande_yang": {
        "nome": "Grande Espírito: Serafim Solar Carmesim",
        "emoji": "☀️",
        "elemento": "yang",
        "tier": "lendario",
        "papel_txt": "soberania Solar: eleva ATQ/DEF, queima o alvo e dá Estamina.",
    },
}

# Apenas Mabestas reais (exclui humanos, bandidos, mercenários e cultistas!)
CATALOGO_MAJUS = {
    "filhote_wolgarm": {
        "nome": "Filhote de Wolgarm",
        "emoji": "🐺",
        "raridade": "Comum",
        "cor": 0x95A5A6,
        "mult_poder": 0.36,
        "chance_base": 0.65,
        "pedras_libertar": 1,
        "papel": "feroz",
        "papel_txt": "Mordida veloz que causa dano físico extra todo turno.",
    },
    "wolgarm": {
        "nome": "Wolgarm",
        "emoji": "🐺",
        "raridade": "Comum",
        "cor": 0x2ECC71,
        "mult_poder": 0.41,
        "chance_base": 0.56,
        "pedras_libertar": 1,
        "papel": "feroz",
        "papel_txt": "Investida lupina feroz que amplia seu dano por turno.",
    },
    "cao_cacador": {
        "nome": "Cão-Caçador Sombrio",
        "emoji": "🐕‍🦺",
        "raridade": "Incomum",
        "cor": 0x3498DB,
        "mult_poder": 0.45,
        "chance_base": 0.50,
        "pedras_libertar": 2,
        "papel": "critico",
        "papel_txt": "Presas afiadas com alta chance de golpe crítico por turno.",
    },
    "wolgarm_xama": {
        "nome": "Wolgarm Alfa Xamã",
        "emoji": "🔥",
        "raridade": "Raro",
        "cor": 0xE67E22,
        "mult_poder": 0.55,
        "chance_base": 0.36,
        "pedras_libertar": 3,
        "papel": "dreno",
        "papel_txt": "Chamas de maldição que ferem o alvo e drenam HP/Estamina p/ você.",
    },
    "mabesta_estrada": {
        "nome": "Mabesta de Estrada",
        "emoji": "🐗",
        "raridade": "Incomum",
        "cor": 0xE67E22,
        "mult_poder": 0.48,
        "chance_base": 0.48,
        "pedras_libertar": 2,
        "papel": "guardiao",
        "papel_txt": "Couraça bruta: protege seu corpo (+DEF) e atropela o inimigo.",
    },
    "mabesta_pedra": {
        "nome": "Mabesta de Pedra",
        "emoji": "🪨",
        "raridade": "Raro",
        "cor": 0x1ABC9C,
        "mult_poder": 0.55,
        "chance_base": 0.40,
        "pedras_libertar": 3,
        "papel": "guardiao",
        "papel_txt": "Guarda pétrea: absorve impacto (+DEF alta) e golpeia pesado.",
    },
    "guardiao_nevoa": {
        "nome": "Guardião de Névoa",
        "emoji": "🌫️",
        "raridade": "Raro",
        "cor": 0x1ABC9C,
        "mult_poder": 0.56,
        "chance_base": 0.38,
        "pedras_libertar": 3,
        "papel": "nevoa",
        "papel_txt": "Garras ocultas que ferem e podem cegar o inimigo na névoa.",
    },
    "coelho_isolado": {
        "nome": "Coelho Voraz Desgarrado",
        "emoji": "🐇",
        "raridade": "Épico",
        "cor": 0x9B59B6,
        "mult_poder": 0.67,
        "chance_base": 0.25,
        "pedras_libertar": 5,
        "papel": "critico",
        "papel_txt": "Frenesi voraz: mordidas implacáveis com altíssima chance crítica!",
    },
    "criatura_canais": {
        "nome": "Criatura dos Canais",
        "emoji": "🦎",
        "raridade": "Raro",
        "cor": 0x3498DB,
        "mult_poder": 0.58,
        "chance_base": 0.38,
        "pedras_libertar": 3,
        "papel": "dreno",
        "papel_txt": "Bote anfíbio que fere o inimigo e revitaliza seu HP e Estamina.",
    },
    "sentinela_comportas": {
        "nome": "Sentinela das Comportas",
        "emoji": "🔱",
        "raridade": "Raro",
        "cor": 0x3498DB,
        "mult_poder": 0.59,
        "chance_base": 0.36,
        "pedras_libertar": 3,
        "papel": "guardiao",
        "papel_txt": "Escudo das águas: eleva sua Defesa e contra-ataca todo turno.",
    },
    "hidra_pristella": {
        "nome": "Hidra Escamada de Pristella",
        "emoji": "🐉",
        "raridade": "Épico",
        "cor": 0x9B59B6,
        "mult_poder": 0.70,
        "chance_base": 0.22,
        "pedras_libertar": 5,
        "papel": "colosso",
        "papel_txt": "Colosso das águas: aumenta ATQ/DEF do mestre e desfere sopro brutal.",
    },
    "escorpiao_areias": {
        "nome": "Escorpião das Areias",
        "emoji": "🦂",
        "raridade": "Épico",
        "cor": 0x8E44AD,
        "mult_poder": 0.66,
        "chance_base": 0.30,
        "pedras_libertar": 4,
        "papel": "feroz",
        "papel_txt": "Ferrão carmesim que perfura armaduras com alto dano físico.",
    },
    "verme_areia": {
        "nome": "Verme Abissal de Areia",
        "emoji": "🐛",
        "raridade": "Épico",
        "cor": 0x8E44AD,
        "mult_poder": 0.68,
        "chance_base": 0.28,
        "pedras_libertar": 4,
        "papel": "guardiao",
        "papel_txt": "Titã das dunas: absorve grande parte do perigo (+DEF) e esmaga.",
    },
    "centauro_oiran": {
        "nome": "Urso-Centauro Oiran",
        "emoji": "🔥",
        "raridade": "Lendário",
        "cor": 0xF1C40F,
        "mult_poder": 0.80,
        "chance_base": 0.16,
        "pedras_libertar": 7,
        "papel": "colosso",
        "papel_txt": "Rei das Dunas: aura de ATQ/DEF massiva e chamas devastadoras!",
    },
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


def xp_necessario_vinculo(nivel_vinculo: int) -> int:
    return 60 + (nivel_vinculo * 45)


def barra_curta(atual: int, maximo: int, blocos: int = 6) -> str:
    maximo = max(1, maximo)
    atual = max(0, min(atual, maximo))
    cheios = round((atual / maximo) * blocos)
    if atual > 0 and cheios == 0:
        cheios = 1
    return "▰" * cheios + "▱" * (blocos - cheios)


def jogador_tem_gula_maju(jogador: dict) -> bool:
    return bool(
        jogador.get("alinhamento") == "bispo"
        and jogador.get("bruxa") == "daphne"
    )


def jogador_tem_protecao_maju(jogador: dict) -> bool:
    if jogador.get("alinhamento") == "bispo":
        return False
    prot = jogador.get("protecao_divina")
    return bool(
        isinstance(prot, dict)
        and prot.get("id") == "manipulacao_maju"
        and prot.get("nivel", 0) >= 1
    )


def obter_info_catalogo(comp: dict) -> dict:
    cid = comp.get("especie_id", "")
    if comp.get("tipo") == "espirito":
        base = CATALOGO_ESPIRITOS.get(cid, CATALOGO_ESPIRITOS["micro_fogo"])
        t_info = TIERS_ESPIRITOS.get(base["tier"], TIERS_ESPIRITOS["comum"])
        return {
            "nome": base["nome"],
            "emoji": base["emoji"],
            "raridade": t_info["raridade"],
            "cor": t_info["cor"],
            "mult_poder": t_info["mult_poder"],
            "pedras_libertar": t_info["pedras_libertar"],
            "elemento": base["elemento"],
            "papel": base["elemento"],
            "papel_txt": base["papel_txt"],
        }
    base_m = CATALOGO_MAJUS.get(cid, CATALOGO_MAJUS["wolgarm"])
    return {
        "nome": base_m["nome"],
        "emoji": base_m["emoji"],
        "raridade": base_m["raridade"],
        "cor": base_m["cor"],
        "mult_poder": base_m["mult_poder"],
        "pedras_libertar": base_m["pedras_libertar"],
        "elemento": None,
        "papel": base_m["papel"],
        "papel_txt": base_m["papel_txt"],
    }


def nome_exibicao_comp(comp: dict) -> str:
    info = obter_info_catalogo(comp)
    apelido = (comp.get("apelido") or "").strip()
    if apelido:
        return f"{apelido} ({info['nome']})"
    return info["nome"]


def nome_curto_comp(comp: dict) -> str:
    info = obter_info_catalogo(comp)
    apelido = (comp.get("apelido") or "").strip()
    return apelido if apelido else info["nome"]


def obter_companheiro_ativo(jogador: Optional[dict]) -> Optional[dict]:
    if not jogador:
        return None
    uid_ativo = jogador.get("companheiro_ativo_uid")
    lista = jogador.get("companheiros")
    if not uid_ativo or not isinstance(lista, list):
        return None
    for c in lista:
        if isinstance(c, dict) and c.get("uid") == uid_ativo:
            return c
    return None


async def garantir_dados_companheiro(db, jogador: dict) -> dict:
    sets = {}
    if not isinstance(jogador.get("companheiros"), list):
        sets["companheiros"] = []
    if "companheiro_ativo_uid" not in jogador:
        sets["companheiro_ativo_uid"] = None

    lista_atual = sets.get("companheiros", jogador.get("companheiros", []))
    uid_atual = sets.get(
        "companheiro_ativo_uid", jogador.get("companheiro_ativo_uid")
    )
    if uid_atual and not any(
        isinstance(c, dict) and c.get("uid") == uid_atual for c in lista_atual
    ):
        sets["companheiro_ativo_uid"] = (
            lista_atual[0]["uid"] if lista_atual else None
        )

    if sets:
        await db.jogadores.update_one({"_id": jogador["_id"]}, {"$set": sets})
        jogador = {**jogador, **sets}
    return jogador


def adicionar_xp_vinculo_em_memoria(
    comp: dict, ganho_xp: int
) -> Tuple[dict, int]:
    comp_novo = dict(comp)
    nv = int(comp_novo.get("nivel", 1))
    xp = int(comp_novo.get("xp", 0)) + ganho_xp
    subiu = 0

    while nv < NIVEL_MAX_VINCULO and xp >= xp_necessario_vinculo(nv):
        xp -= xp_necessario_vinculo(nv)
        nv += 1
        subiu += 1

    if nv >= NIVEL_MAX_VINCULO:
        nv = NIVEL_MAX_VINCULO
        xp = 0

    comp_novo["nivel"] = nv
    comp_novo["xp"] = xp
    return comp_novo, subiu


def criar_instancia_companheiro(tipo: str, especie_id: str) -> dict:
    return {
        "uid": uuid.uuid4().hex[:8],
        "tipo": tipo,  # "espirito" ou "maju"
        "especie_id": especie_id,
        "apelido": None,
        "nivel": 1,
        "xp": 0,
    }


# =====================================================================
# SORTEIO E CHANCES DE CONTRATO (ESPÍRITOS) E DOMA (MAJUS)
# =====================================================================


def sortear_espirito_encontro(
    jogador: dict, usar_oferenda: bool = False
) -> str:
    nivel = jogador.get("nivel", 1)
    esp = jogador.get("espirito", 12)
    elem_portao = jogador.get("elemento", "fogo")

    tiers_validos = []
    pesos_tiers = []
    for t_key, t_info in TIERS_ESPIRITOS.items():
        if nivel >= t_info["nivel_min"] or (
            usar_oferenda and t_key == "epico" and nivel >= 6
        ):
            peso = float(t_info["peso"])
            if t_key in ("raro", "epico", "lendario"):
                peso += min(18.0, max(0, esp - 12) * 0.35)
            if usar_oferenda:
                if t_key == "comum":
                    peso *= 0.35
                elif t_key in ("epico", "lendario"):
                    peso *= 2.4
                else:
                    peso *= 1.4
            tiers_validos.append(t_key)
            pesos_tiers.append(max(1.0, peso))

    tier_escolhido = random.choices(tiers_validos, weights=pesos_tiers, k=1)[0]

    candidatos = [
        k
        for k, v in CATALOGO_ESPIRITOS.items()
        if v["tier"] == tier_escolhido
    ]
    pesos_elem = [
        2.2 if CATALOGO_ESPIRITOS[k]["elemento"] == elem_portao else 1.0
        for k in candidatos
    ]
    return random.choices(candidatos, weights=pesos_elem, k=1)[0]


def calcular_chance_contrato_espirito(
    jogador: dict, especie_id: str, bonus_extra: float = 0.0
) -> Tuple[float, List[str]]:
    esp_dados = CATALOGO_ESPIRITOS[especie_id]
    t_info = TIERS_ESPIRITOS[esp_dados["tier"]]
    chance = t_info["chance_base"]
    notas = []

    esp_attr = jogador.get("espirito", 12)
    b_esp = min(0.28, max(0, esp_attr - 10) * 0.008)
    if b_esp > 0:
        chance += b_esp
        notas.append(f"🔮 ESP `+{round(b_esp * 100)}%`")

    if jogador.get("raca") == "meio_elfo":
        chance += 0.15
        notas.append("🧝 Meio-Elfo `+15%`")

    if jogador.get("elemento") == esp_dados["elemento"]:
        chance += 0.12
        notas.append("🔮 Mesmo Portão `+12%`")

    alin = jogador.get("alinhamento", "cidadao")
    if alin == "cidadao":
        chance += 0.08
        notas.append("🛡️ Alma Pura `+8%`")
        prot = jogador.get("protecao_divina")
        if isinstance(prot, dict) and prot.get("id") == "artes_espirituais":
            b_prot = 0.12 + (int(prot.get("nivel", 1)) * 0.03)
            chance += b_prot
            notas.append(f"✨ Bênção Espiritual `+{round(b_prot * 100)}%`")
    else:
        if esp_dados["elemento"] == "yin":
            chance += 0.10
            notas.append("🌑 Ressonância Sombria `+10%`")
        else:
            chance -= 0.06
            notas.append("🌑 Miasma do Culto `-6%`")

    chance += bonus_extra
    return max(0.08, min(0.95, chance)), notas


def calcular_chance_domar_maju(
    jogador: dict, maju_id: str, modo_doma: str
) -> Tuple[float, str]:
    info = CATALOGO_MAJUS[maju_id]
    chance = info["chance_base"]

    atq = jogador.get("ataque", 12)
    agi = jogador.get("agilidade", 12)
    chance += min(0.18, max(0, (atq + agi) - 22) * 0.003)

    if modo_doma == "gula":
        aut = jogador.get("autoridade")
        nv_aut = int(aut.get("nivel", 0)) if isinstance(aut, dict) else 0
        b_miasma = min(0.12, jogador.get("miasma", 1) * 0.015)
        chance += 0.20 + (nv_aut * 0.04) + b_miasma
        motivo = "🍽️ Autoridade da Gula (Daphne)"
    elif modo_doma == "protecao":
        prot = jogador.get("protecao_divina")
        nv_p = int(prot.get("nivel", 1)) if isinstance(prot, dict) else 1
        chance += 0.22 + (nv_p * 0.04)
        motivo = "🐺 Proteção da Manipulação de Majus"
    elif modo_doma == "chifre_quebrado":
        chance += 0.15
        motivo = "💥 Chifre Quebrado em Combate"
    else:
        chance += 0.08
        motivo = "⛓️ Grilhão Quebra-Chifre"

    return max(0.12, min(0.95, chance)), motivo


# =====================================================================
# MECÂNICAS DO COMPANHEIRO EM COMBATE (/CACAR)
# =====================================================================


def mult_passivo_atq_companheiro(comp: Optional[dict]) -> float:
    if not comp:
        return 1.0
    info = obter_info_catalogo(comp)
    nv = int(comp.get("nivel", 1))
    if comp.get("tipo") == "espirito":
        if info["elemento"] in ("fogo", "yang"):
            return 1.0 + (0.05 + nv * 0.01)
    else:
        if info["papel"] == "colosso":
            return 1.0 + (0.08 + nv * 0.012)
        if info["papel"] == "feroz":
            return 1.0 + (0.04 + nv * 0.008)
    return 1.0


def mult_passivo_def_companheiro(comp: Optional[dict]) -> float:
    if not comp:
        return 1.0
    info = obter_info_catalogo(comp)
    nv = int(comp.get("nivel", 1))
    if comp.get("tipo") == "espirito":
        if info["elemento"] == "terra":
            return 1.0 + (0.14 + nv * 0.016)
        if info["elemento"] == "yang":
            return 1.0 + (0.06 + nv * 0.01)
    else:
        if info["papel"] == "guardiao":
            return 1.0 + (0.16 + nv * 0.016)
        if info["papel"] == "colosso":
            return 1.0 + (0.08 + nv * 0.012)
    return 1.0


def executar_acao_turno_companheiro(estado) -> None:
    comp = getattr(estado, "companheiro_ativo", None)
    if not comp or estado.encerrado:
        return
    if getattr(estado, "_turno_comp_executado", 0) >= estado.turno:
        return

    ini = estado.inimigo
    j = estado.jogador
    if ini.get("hp_atual", 0) <= 0 or j.get("hp_atual", 0) <= 0:
        return

    estado._turno_comp_executado = estado.turno
    info = obter_info_catalogo(comp)
    nv_vinc = int(comp.get("nivel", 1))
    fator_vinculo = 1.0 + ((nv_vinc - 1) * 0.08)
    nome_c = nome_curto_comp(comp)
    emoji_c = info["emoji"]
    nv_jog = j.get("nivel", 1)

    def_ini = float(ini.get("defesa", 5)) * (
        0.75 if getattr(estado, "turnos_shamak", 0) > 0 else 1.0
    )
    variacao = random.uniform(0.93, 1.08)

    if comp.get("tipo") == "espirito":
        esp = float(j.get("espirito", 12))
        sintonia = 1.10 if j.get("elemento") == info["elemento"] else 1.0
        poder = ((esp * 1.15) + (nv_jog * 1.2)) * info["mult_poder"] * fator_vinculo * sintonia * variacao
        elem = info["elemento"]

        if elem == "fogo":
            dano = max(2, round((poder * 1.15) - (def_ini * 0.16)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** disparou chamas espirituais causando **+{dano}** de dano!"
            )

        elif elem == "agua":
            dano = max(1, round((poder * 0.72) - (def_ini * 0.18)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            cura = max(5, round(poder * 0.78))
            cura_real = min(j["hp_max"] - j["hp_atual"], cura)
            j["hp_atual"] += cura_real
            txt_cura = f" e curou **+{cura_real} HP**" if cura_real > 0 else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** lançou cristais d'água (**+{dano}** dano{txt_cura})!"
            )

        elif elem == "vento":
            crit = random.random() < (0.28 + nv_vinc * 0.02)
            mult_c = 1.45 if crit else 1.0
            dano = max(2, round((poder * 1.02 * mult_c) - (def_ini * 0.08)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            txt_c = " 💥" if crit else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** cortou com lâminas de ar causando **+{dano}** de dano!{txt_c}"
            )

        elif elem == "terra":
            dano = max(2, round((poder * 0.88) - (def_ini * 0.18)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** golpeou com piroxênio (**+{dano}** dano • 🛡️ Guarda Ativa)!"
            )

        elif elem == "yin":
            dano = max(2, round((poder * 0.90) - (def_ini * 0.15)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            rec_m = min(j["mana_max"] - j["mana_atual"], 3 + (nv_vinc // 2))
            j["mana_atual"] += rec_m
            aplicou_shamak = False
            if getattr(estado, "turnos_shamak", 0) == 0 and random.random() < (0.24 + nv_vinc * 0.02):
                estado.turnos_shamak = 1
                aplicou_shamak = True
            extra = []
            if rec_m > 0:
                extra.append(f"`+{rec_m} Mana`")
            if aplicou_shamak:
                extra.append("🌑 *Shamak!*")
            sufixo = f" ({' • '.join(extra)})" if extra else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** lançou estaca sombria causando **+{dano}** de dano{sufixo}!"
            )

        else:  # yang
            dano = max(2, round((poder * 0.95) - (def_ini * 0.15)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            rec_e = min(
                j["estamina_max"] - j["estamina_atual"], 3 + (nv_vinc // 2)
            )
            j["estamina_atual"] += rec_e
            suf = f" (`+{rec_e} ⚡`)" if rec_e > 0 else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** irradiou feixe solar causando **+{dano}** de dano{suf}!"
            )

    else:  # MAJU
        atq = float(j.get("ataque", 12))
        sintonia_maju = (
            1.14
            if (jogador_tem_gula_maju(j) or jogador_tem_protecao_maju(j))
            else 1.0
        )
        poder = ((atq * 1.15) + (nv_jog * 1.25)) * info["mult_poder"] * fator_vinculo * sintonia_maju * variacao
        papel = info["papel"]

        if papel == "critico":
            crit = random.random() < (0.40 + nv_vinc * 0.02)
            mult_c = 1.50 if crit else 1.0
            dano = max(2, round((poder * 1.02 * mult_c) - (def_ini * 0.18)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            txt_c = " 💥 **CRÍTICO!**" if crit else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** avançou em frenesi causando **+{dano}** de dano!{txt_c}"
            )

        elif papel == "guardiao":
            dano = max(2, round((poder * 0.92) - (def_ini * 0.20)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** protegeu sua guarda e investiu causando **+{dano}** de dano!"
            )

        elif papel == "dreno":
            dano = max(2, round((poder * 0.94) - (def_ini * 0.18)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            cura = min(j["hp_max"] - j["hp_atual"], max(4, round(dano * 0.42)))
            rec_e = min(j["estamina_max"] - j["estamina_atual"], 3 + (nv_vinc // 3))
            j["hp_atual"] += cura
            j["estamina_atual"] += rec_e
            partes = []
            if cura > 0:
                partes.append(f"`+{cura} HP`")
            if rec_e > 0:
                partes.append(f"`+{rec_e} ⚡`")
            suf = f" ({' • '.join(partes)})" if partes else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** drenou a presa causando **+{dano}** de dano{suf}!"
            )

        elif papel == "nevoa":
            dano = max(2, round((poder * 0.95) - (def_ini * 0.16)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            cegou = False
            if getattr(estado, "turnos_shamak", 0) == 0 and random.random() < (0.26 + nv_vinc * 0.02):
                estado.turnos_shamak = 1
                cegou = True
            suf = " *(🌫️ Inimigo desorientado!)*" if cegou else ""
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** atacou entre a névoa causando **+{dano}** de dano!{suf}"
            )

        elif papel == "colosso":
            dano = max(3, round((poder * 1.18) - (def_ini * 0.15)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** devastou o campo causando **+{dano}** de dano colossal!"
            )

        else:  # feroz
            dano = max(2, round((poder * 1.14) - (def_ini * 0.18)))
            ini["hp_atual"] = max(0, ini["hp_atual"] - dano)
            estado.registrar_log(
                f"{emoji_c} **{nome_c}** rasgou o inimigo causando **+{dano}** de dano!"
            )


# =====================================================================
# EMBEDS E VIEWS DE COMUNHÃO, DOMA E /COMPANHEIRO
# =====================================================================


def criar_embed_encontro_espirito(
    jogador: dict,
    especie_id: str,
    titulo_local: str = "Comunhão Espiritual",
    bonus_extra: float = 0.0,
) -> discord.Embed:
    esp_dados = CATALOGO_ESPIRITOS[especie_id]
    t_info = TIERS_ESPIRITOS[esp_dados["tier"]]
    em_el, nome_el = ELEMENTOS_NOMES[esp_dados["elemento"]]

    chance_mana, notas = calcular_chance_contrato_espirito(
        jogador, especie_id, bonus_extra=bonus_extra
    )
    chance_pedra = min(0.95, chance_mana + 0.22)
    chance_oferenda = min(0.95, chance_mana + 0.25)

    inv = jogador.get("inventario") or {}
    pedras = inv.get("pedra_magica", 0)
    oferendas = inv.get("oferenda_espiritual", 0)
    bloco_notas = f"\n*Modificadores:* {' • '.join(notas)}" if notas else ""

    embed = discord.Embed(
        title=f"✨ {titulo_local}: {esp_dados['emoji']} {esp_dados['nome']}",
        description=(
            "A mana ao seu redor brilha suavemente e uma presença elemental se aproxima do seu **Portão**!\n\n"
            f"• **Classificação:** `{t_info['raridade']}` • **Elemento:** {em_el} **{nome_el}**\n"
            f"• **Efeito em Batalha:** {esp_dados['papel_txt']}\n\n"
            f"📊 **Chances de Firmar Contrato:**\n"
            f"• ✨ **Dialogar com Mana (`15 Mana`):** **`{round(chance_mana * 100)}%`**\n"
            f"• 💎 **Oferecer Piroxênio (`2 Pedras` — você tem `{pedras}`):** **`{round(chance_pedra * 100)}%`**"
            + (
                f"\n• 🎐 **Usar Cristal de Oferenda (`1x` — você tem `{oferendas}`):** **`{round(chance_oferenda * 100)}%`**"
                if oferendas > 0 and bonus_extra == 0.0
                else ""
            )
            + bloco_notas
        ),
        color=t_info["cor"],
    )
    embed.set_footer(
        text=f"Coleção atual: {len(jogador.get('companheiros') or [])}/{MAX_COMPANHEIROS} companheiros"
    )
    return embed


def criar_embed_painel_companheiro(
    jogador: dict,
    usuario: discord.abc.User,
    uid_selecionado: Optional[str] = None,
) -> discord.Embed:
    lista: List[dict] = jogador.get("companheiros") or []
    ativo = obter_companheiro_ativo(jogador)
    inv = jogador.get("inventario") or {}

    cor = 0x3498DB
    if ativo:
        cor = obter_info_catalogo(ativo)["cor"]

    aptidoes = []
    if jogador_tem_gula_maju(jogador):
        aptidoes.append("🍽️ **Autoridade da Gula** *(Doma Majus livremente)*")
    elif jogador_tem_protecao_maju(jogador):
        aptidoes.append("🐺 **Manipulação de Majus** *(Doma Majus livremente)*")
    if jogador.get("raca") == "meio_elfo":
        aptidoes.append("🧝 **Afinidade Espiritual** *(`+15%` Contratos)*")

    linha_apt = ("\n" + " • ".join(aptidoes)) if aptidoes else ""

    embed = discord.Embed(
        title=f"🐺 Espíritos & Majus de {jogador.get('nome', usuario.display_name)}",
        description=(
            f"🔮 **Espírito (ESP):** `{jogador.get('espirito', 12)}` • "
            f"💎 **Pedras:** `{inv.get('pedra_magica', 0)}` • "
            f"🍎 **Appas:** `{inv.get('appa', 0)}`\n"
            f"⛓️ **Grilhões:** `{inv.get('sino_domador', 0)}` • "
            f"🎐 **Oferendas:** `{inv.get('oferenda_espiritual', 0)}` • "
            f"📦 **Vagas:** `{len(lista)}/{MAX_COMPANHEIROS}`"
            f"{linha_apt}"
        ),
        color=cor,
    )
    embed.set_thumbnail(url=usuario.display_avatar.url)

    if ativo:
        info_a = obter_info_catalogo(ativo)
        nv_a = int(ativo.get("nivel", 1))
        xp_a = int(ativo.get("xp", 0))
        prox_a = xp_necessario_vinculo(nv_a)
        tipo_a = "✨ Espírito Contratado" if ativo.get("tipo") == "espirito" else "🐺 Maju Domado"
        prog_txt = (
            "🌟 `VÍNCULO MÁXIMO`"
            if nv_a >= NIVEL_MAX_VINCULO
            else f"`{barra_curta(xp_a, prox_a)}` (`{xp_a}/{prox_a} XP`)"
        )
        embed.add_field(
            name=f"⚔️ Companheiro Ativo: {info_a['emoji']} {nome_exibicao_comp(ativo)}",
            value=(
                f"**Tipo:** {tipo_a} (`{info_a['raridade']}`) • **Vínculo:** Nível **{nv_a}/{NIVEL_MAX_VINCULO}** {prog_txt}\n"
                f"**Habilidade por Turno:** {info_a['papel_txt']}"
            ),
            inline=False,
        )
    else:
        embed.add_field(
            name="⚔️ Companheiro Ativo",
            value=(
                "*Nenhum companheiro ativo no momento.*\n"
                "💡 Use **`/comunhao`** para buscar um Espírito ou derrote Mabestas em **`/cacar`** para domar um Maju!"
            ),
            inline=False,
        )

    if lista:
        linhas_col = []
        for idx, c in enumerate(lista, start=1):
            ic = obter_info_catalogo(c)
            eh_ativo = ativo and c.get("uid") == ativo.get("uid")
            eh_sel = c.get("uid") == uid_selecionado
            marcador_at = " ✅ *(Ativo)*" if eh_ativo else ""
            marcador_sel = " 👈" if eh_sel else ""
            tag_tipo = "Espírito" if c.get("tipo") == "espirito" else "Maju"
            linhas_col.append(
                f"`{idx}.` {ic['emoji']} **{nome_exibicao_comp(c)}** — Nv.**{c.get('nivel', 1)}** "
                f"*({tag_tipo} {ic['raridade']})*{marcador_at}{marcador_sel}"
            )
        embed.add_field(
            name=f"📜 Sua Coleção ({len(lista)}/{MAX_COMPANHEIROS})",
            value="\n".join(linhas_col),
            inline=False,
        )
    else:
        embed.add_field(
            name="📜 Como Conseguir Aliados em Lugunica",
            value=(
                "• ✨ **Espíritos:** Use `/comunhao` (ou encontre-os vagando durante `/cacar`) para firmar contratos baseados no seu **ESP**.\n"
                "• 🐺 **Majus (Mabestas):** Derrote Mabestas em `/cacar` tendo a *Autoridade da Gula*, a *Proteção da Manipulação de Majus*, "
                "quebrando o chifre no golpe final ou usando um **⛓️ Grilhão Quebra-Chifre** da `/loja`!"
            ),
            inline=False,
        )

    embed.set_footer(
        text="Selecione um aliado no menu abaixo para equipar, treinar vínculo, dar apelido ou libertar."
    )
    return embed


class ViewBaseAutor(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 240):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem iniciou esta interação pode usar estes botões!",
                ephemeral=True,
            )
            return False
        return True


class ViewEncontroEspirito(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        especie_id: str,
        bonus_extra: float = 0.0,
        regiao_retorno_cacada: Optional[str] = None,
    ):
        super().__init__(autor_id, timeout=180)
        self.jogador = jogador
        self.especie_id = especie_id
        self.bonus_extra = bonus_extra
        self.regiao_retorno_cacada = regiao_retorno_cacada
        self._trava = asyncio.Lock()
        self._encerrado = False
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        inv = self.jogador.get("inventario") or {}
        mana_atual = self.jogador.get("mana_atual", 0)
        pedras = inv.get("pedra_magica", 0)
        oferendas = inv.get("oferenda_espiritual", 0)
        lotado = len(self.jogador.get("companheiros") or []) >= MAX_COMPANHEIROS

        btn_mana = discord.ui.Button(
            label="Dialogar (15 Mana)",
            emoji="✨",
            style=discord.ButtonStyle.primary,
            disabled=(lotado or mana_atual < 15),
            row=0,
        )
        btn_mana.callback = self.tentar_com_mana
        self.add_item(btn_mana)

        btn_pedra = discord.ui.Button(
            label="Oferecer 2 Pedras (+22%)",
            emoji="💎",
            style=discord.ButtonStyle.success,
            disabled=(lotado or pedras < 2),
            row=0,
        )
        btn_pedra.callback = self.tentar_com_pedras
        self.add_item(btn_pedra)

        if oferendas > 0 and self.bonus_extra == 0.0:
            btn_of = discord.ui.Button(
                label="Usar Oferenda (+25%)",
                emoji="🎐",
                style=discord.ButtonStyle.success,
                disabled=lotado,
                row=0,
            )
            btn_of.callback = self.tentar_com_oferenda
            self.add_item(btn_of)

        if self.regiao_retorno_cacada:
            btn_seguir = discord.ui.Button(
                label="Absorver Mana e Caçar",
                emoji="⚔️",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_seguir.callback = self.absorver_e_cacar
            self.add_item(btn_seguir)
        else:
            btn_sair = discord.ui.Button(
                label="Deixar Partir",
                emoji="🕊️",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_sair.callback = self.deixar_partir
            self.add_item(btn_sair)

    async def tentar_com_mana(self, interaction: discord.Interaction):
        await self._processar_tentativa(interaction, modo="mana")

    async def tentar_com_pedras(self, interaction: discord.Interaction):
        await self._processar_tentativa(interaction, modo="pedras")

    async def tentar_com_oferenda(self, interaction: discord.Interaction):
        await self._processar_tentativa(interaction, modo="oferenda")

    async def _processar_tentativa(
        self, interaction: discord.Interaction, modo: str
    ):
        if self._trava.locked() or self._encerrado:
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta atual antes de firmar um contrato!",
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
            atual = await garantir_dados_companheiro(db, atual)

            lista = list(atual.get("companheiros") or [])
            if len(lista) >= MAX_COMPANHEIROS:
                await interaction.followup.send(
                    f"📦 Sua coleção está cheia (`{MAX_COMPANHEIROS}/{MAX_COMPANHEIROS}`)! Libere uma vaga em `/companheiro`.",
                    ephemeral=True,
                )
                return

            inv = dict(atual.get("inventario") or {})
            mana_at = atual.get("mana_atual", 0)
            bonus_modo = self.bonus_extra

            if modo == "mana":
                if mana_at < 15:
                    await interaction.followup.send(
                        "💧 Você precisa de pelo menos `15 Mana` (use `/descansar` ou Água Espiritual)!",
                        ephemeral=True,
                    )
                    return
                mana_at -= 15
            elif modo == "pedras":
                if inv.get("pedra_magica", 0) < 2:
                    await interaction.followup.send(
                        "💎 Você precisa de `2x Pedras Mágicas`!", ephemeral=True
                    )
                    return
                inv["pedra_magica"] -= 2
                bonus_modo += 0.22
            elif modo == "oferenda":
                if inv.get("oferenda_espiritual", 0) < 1:
                    await interaction.followup.send(
                        "🎐 Você não possui um Cristal de Oferenda Espiritual!",
                        ephemeral=True,
                    )
                    return
                inv["oferenda_espiritual"] -= 1
                bonus_modo += 0.25

            self._encerrado = True
            self.stop()

            chance_final, _ = calcular_chance_contrato_espirito(
                atual, self.especie_id, bonus_extra=bonus_modo
            )
            esp_dados = CATALOGO_ESPIRITOS[self.especie_id]
            t_info = TIERS_ESPIRITOS[esp_dados["tier"]]

            sucesso = random.random() < chance_final
            set_doc = {
                "mana_atual": mana_at,
                "inventario": inv,
            }

            if sucesso:
                novo_esp = criar_instancia_companheiro("espirito", self.especie_id)
                lista.append(novo_esp)
                set_doc["companheiros"] = lista
                equipou_auto = False
                if not atual.get("companheiro_ativo_uid"):
                    set_doc["companheiro_ativo_uid"] = novo_esp["uid"]
                    equipou_auto = True

                await db.jogadores.update_one(
                    {"_id": self.autor_id}, {"$set": set_doc}
                )
                ficha_nova = {**atual, **set_doc}

                txt_auto = (
                    "\n⚔️ **Equipado automaticamente** como seu Companheiro Ativo!"
                    if equipou_auto
                    else "\n💡 Use `/companheiro` se quiser colocá-lo como ativo!"
                )
                embed_ok = discord.Embed(
                    title=f"✨ Contrato Espiritual Firmado! [{t_info['raridade']}]",
                    description=(
                        f"{esp_dados['emoji']} **{esp_dados['nome']}** aceitou ressoar com o seu Portão!\n\n"
                        f"• **Habilidade em Combate:** {esp_dados['papel_txt']}"
                        f"{txt_auto}"
                    ),
                    color=t_info["cor"],
                )
                view_fim = ViewAtalhoPosContrato(
                    self.autor_id,
                    ficha_nova,
                    novo_esp["uid"],
                    self.regiao_retorno_cacada,
                )
                await interaction.edit_original_response(
                    embed=embed_ok, view=view_fim
                )
            else:
                await db.jogadores.update_one(
                    {"_id": self.autor_id}, {"$set": set_doc}
                )
                embed_falha = discord.Embed(
                    title="💨 O Espírito Dissipou-se na Mana...",
                    description=(
                        f"{esp_dados['emoji']} **{esp_dados['nome']}** observou seu Portão "
                        f"(*chance: `{round(chance_final * 100)}%`*), mas recuou suavemente para a atmosfera.\n\n"
                        "💡 *Aumentar seu atributo **🔮 ESP** em `/atributos` ou usar Pedras/Oferendas eleva suas chances!*"
                    ),
                    color=0x95A5A6,
                )
                view_fim = ViewAtalhoPosContrato(
                    self.autor_id,
                    {**atual, **set_doc},
                    None,
                    self.regiao_retorno_cacada,
                )
                await interaction.edit_original_response(
                    embed=embed_falha, view=view_fim
                )

    async def absorver_e_cacar(self, interaction: discord.Interaction):
        if self._trava.locked() or self._encerrado:
            await interaction.response.defer()
            return
        self._encerrado = True
        self.stop()

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível.", ephemeral=True
            )
            return

        await interaction.response.defer()
        atual = await db.jogadores.find_one({"_id": self.autor_id})
        if atual:
            nova_mana = min(
                atual.get("mana_max", 50),
                atual.get("mana_atual", 50) + max(12, atual.get("mana_max", 50) // 4),
            )
            novo_hp = min(
                atual.get("hp_max", 100),
                atual.get("hp_atual", 100) + max(15, atual.get("hp_max", 100) // 5),
            )
            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {"$set": {"mana_atual": nova_mana, "hp_atual": novo_hp}},
            )

        await interaction.edit_original_response(
            content="✨ *Você absorveu a mana pura do ambiente e seguiu adiante na caçada!*",
            view=None,
        )
        if _orig_iniciar_fluxo_cacada is not None:
            await _orig_iniciar_fluxo_cacada(
                interaction,
                db,
                self.regiao_retorno_cacada,
                usar_followup=True,
            )

    async def deixar_partir(self, interaction: discord.Interaction):
        self._encerrado = True
        self.stop()
        await interaction.response.edit_message(
            content="🕊️ *Você saudou o espírito em silêncio e deixou que ele seguisse pelo fluxo de Od.*",
            view=None,
        )


class ViewAtalhoPosContrato(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        uid_foco: Optional[str],
        regiao_cacada: Optional[str] = None,
    ):
        super().__init__(autor_id, timeout=120)
        self.jogador = jogador
        self.uid_foco = uid_foco
        self.regiao_cacada = regiao_cacada

        btn_comp = discord.ui.Button(
            label="Abrir Companheiros",
            emoji="🐺",
            style=discord.ButtonStyle.primary,
            row=0,
        )
        btn_comp.callback = self.abrir_companheiros
        self.add_item(btn_comp)

        if regiao_cacada:
            btn_cacar = discord.ui.Button(
                label="Continuar Caçada",
                emoji="⚔️",
                style=discord.ButtonStyle.success,
                row=0,
            )
            btn_cacar.callback = self.continuar_cacada
            self.add_item(btn_cacar)

    async def abrir_companheiros(self, interaction: discord.Interaction):
        db = obter_db()
        jog = self.jogador
        if db is not None:
            achado = await db.jogadores.find_one({"_id": self.autor_id})
            if achado:
                jog = await garantir_dados_companheiro(db, achado)

        embed = criar_embed_painel_companheiro(
            jog, interaction.user, uid_selecionado=self.uid_foco
        )
        view = ViewPainelCompanheiro(
            self.autor_id, jog, uid_selecionado=self.uid_foco
        )
        await interaction.response.edit_message(
            content=None, embed=embed, view=view
        )

    async def continuar_cacada(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você já está em um combate ativo!", ephemeral=True
            )
            return
        db = obter_db()
        if db is None or _orig_iniciar_fluxo_cacada is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        await interaction.edit_original_response(view=None)
        await _orig_iniciar_fluxo_cacada(
            interaction, db, self.regiao_cacada, usar_followup=True
        )


class ModalApelidoCompanheiro(discord.ui.Modal, title="Apelido do Companheiro"):
    novo_apelido = discord.ui.TextInput(
        label="Novo apelido (deixe vazio para remover)",
        placeholder="Ex.: Puck, Patrasche, Beatrice, Shaula...",
        required=False,
        max_length=24,
    )

    def __init__(self, view_painel: "ViewPainelCompanheiro", uid_alvo: str):
        super().__init__()
        self.view_painel = view_painel
        self.uid_alvo = uid_alvo

    async def on_submit(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível.", ephemeral=True
            )
            return

        apelido_limpo = (self.novo_apelido.value or "").strip()
        apelido_final = apelido_limpo[:24] if apelido_limpo else None

        await interaction.response.defer()
        atual = await db.jogadores.find_one({"_id": self.view_painel.autor_id})
        if not atual:
            return
        atual = await garantir_dados_companheiro(db, atual)

        lista = list(atual.get("companheiros") or [])
        alterou = False
        for c in lista:
            if c.get("uid") == self.uid_alvo:
                c["apelido"] = apelido_final
                alterou = True
                break

        if alterou:
            await db.jogadores.update_one(
                {"_id": self.view_painel.autor_id},
                {"$set": {"companheiros": lista}},
            )
            atual["companheiros"] = lista

        self.view_painel.jogador = atual
        self.view_painel._montar_componentes()
        embed = criar_embed_painel_companheiro(
            atual, interaction.user, uid_selecionado=self.uid_alvo
        )
        msg = (
            f"✏️ Apelido atualizado para **{apelido_final}**!"
            if apelido_final
            else "✏️ Apelido removido (usando nome original da espécie)."
        )
        await interaction.edit_original_response(
            content=msg, embed=embed, view=self.view_painel
        )


class MenuSelecaoCompanheiro(discord.ui.Select):
    def __init__(self, view_painel: "ViewPainelCompanheiro"):
        self.view_painel = view_painel
        lista = view_painel.jogador.get("companheiros") or []
        ativo_uid = view_painel.jogador.get("companheiro_ativo_uid")
        opcoes = []

        for c in lista[:25]:
            ic = obter_info_catalogo(c)
            uid = c["uid"]
            selo_at = " [ATIVO]" if uid == ativo_uid else ""
            lbl = f"{nome_curto_comp(c)} (Nv.{c.get('nivel', 1)}){selo_at}"
            if len(lbl) > 100:
                lbl = lbl[:97] + "..."
            desc = f"{ic['raridade']} • {ic['papel_txt']}"
            if len(desc) > 100:
                desc = desc[:97] + "..."
            opcoes.append(
                discord.SelectOption(
                    label=lbl,
                    value=uid,
                    emoji=ic["emoji"],
                    description=desc,
                    default=(uid == view_painel.uid_selecionado),
                )
            )

        super().__init__(
            placeholder="🐺 Escolha um Espírito ou Maju da sua coleção...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_painel.uid_selecionado = self.values[0]
        self.view_painel._confirmando_libertar = False
        self.view_painel._montar_componentes()
        embed = criar_embed_painel_companheiro(
            self.view_painel.jogador,
            interaction.user,
            uid_selecionado=self.view_painel.uid_selecionado,
        )
        await interaction.response.edit_message(
            content=None, embed=embed, view=self.view_painel
        )


class ViewPainelCompanheiro(ViewBaseAutor):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        uid_selecionado: Optional[str] = None,
    ):
        super().__init__(autor_id, timeout=300)
        self.jogador = jogador
        lista = jogador.get("companheiros") or []
        ativo_uid = jogador.get("companheiro_ativo_uid")
        if uid_selecionado and any(c.get("uid") == uid_selecionado for c in lista):
            self.uid_selecionado = uid_selecionado
        elif ativo_uid and any(c.get("uid") == ativo_uid for c in lista):
            self.uid_selecionado = ativo_uid
        elif lista:
            self.uid_selecionado = lista[0].get("uid")
        else:
            self.uid_selecionado = None

        self._confirmando_libertar = False
        self._trava = asyncio.Lock()
        self._montar_componentes()

    def _obter_selecionado(self) -> Optional[dict]:
        if not self.uid_selecionado:
            return None
        for c in self.jogador.get("companheiros") or []:
            if c.get("uid") == self.uid_selecionado:
                return c
        return None

    def _montar_componentes(self):
        self.clear_items()
        lista = self.jogador.get("companheiros") or []
        comp_sel = self._obter_selecionado()

        if self._confirmando_libertar and comp_sel:
            ic = obter_info_catalogo(comp_sel)
            btn_sim = discord.ui.Button(
                label=f"Confirmar Libertação (+{ic['pedras_libertar']} Pedras)",
                emoji="🕊️",
                style=discord.ButtonStyle.danger,
                row=0,
            )
            btn_sim.callback = self.confirmar_libertacao
            self.add_item(btn_sim)

            btn_nao = discord.ui.Button(
                label="Cancelar",
                emoji="↩️",
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            btn_nao.callback = self.cancelar_libertacao
            self.add_item(btn_nao)
            return

        if lista:
            self.add_item(MenuSelecaoCompanheiro(self))

        inv = self.jogador.get("inventario") or {}
        pedras = inv.get("pedra_magica", 0)
        appas = inv.get("appa", 0)
        ativo_uid = self.jogador.get("companheiro_ativo_uid")

        if comp_sel:
            ja_ativo = comp_sel.get("uid") == ativo_uid
            nv_max = int(comp_sel.get("nivel", 1)) >= NIVEL_MAX_VINCULO

            btn_eq = discord.ui.Button(
                label="Em Uso" if ja_ativo else "Definir Ativo",
                emoji="⚔️" if ja_ativo else "✅",
                style=(
                    discord.ButtonStyle.secondary
                    if ja_ativo
                    else discord.ButtonStyle.success
                ),
                disabled=ja_ativo,
                row=1,
            )
            btn_eq.callback = self.definir_ativo
            self.add_item(btn_eq)

            btn_pedra = discord.ui.Button(
                label="Treinar (2 Pedras)",
                emoji="💎",
                style=discord.ButtonStyle.primary,
                disabled=(nv_max or pedras < 2),
                row=1,
            )
            btn_pedra.callback = self.treinar_pedras
            self.add_item(btn_pedra)

            btn_appa = discord.ui.Button(
                label="Alimentar (2 Appas)",
                emoji="🍎",
                style=discord.ButtonStyle.primary,
                disabled=(nv_max or appas < 2),
                row=1,
            )
            btn_appa.callback = self.alimentar_appas
            self.add_item(btn_appa)

            btn_nome = discord.ui.Button(
                label="Apelido",
                emoji="✏️",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            btn_nome.callback = self.abrir_modal_apelido
            self.add_item(btn_nome)

        linha_extra = 2 if comp_sel else 0
        btn_com = discord.ui.Button(
            label="Comunhão Espiritual",
            emoji="✨",
            style=discord.ButtonStyle.primary,
            disabled=(len(lista) >= MAX_COMPANHEIROS),
            row=linha_extra,
        )
        btn_com.callback = self.iniciar_comunhao_painel
        self.add_item(btn_com)

        if comp_sel:
            if comp_sel.get("uid") == ativo_uid:
                btn_desc = discord.ui.Button(
                    label="Recolher Ativo",
                    emoji="💤",
                    style=discord.ButtonStyle.secondary,
                    row=linha_extra,
                )
                btn_desc.callback = self.recolher_ativo
                self.add_item(btn_desc)

            btn_lib = discord.ui.Button(
                label="Libertar",
                emoji="🕊️",
                style=discord.ButtonStyle.danger,
                row=linha_extra,
            )
            btn_lib.callback = self.pedir_confirmacao_libertar
            self.add_item(btn_lib)

    async def definir_ativo(self, interaction: discord.Interaction):
        if self._trava.locked() or not self.uid_selecionado:
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha atual antes de trocar de companheiro!",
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
            atual = await garantir_dados_companheiro(db, atual)

            alvo = next(
                (
                    c
                    for c in (atual.get("companheiros") or [])
                    if c.get("uid") == self.uid_selecionado
                ),
                None,
            )
            if not alvo:
                return

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {"$set": {"companheiro_ativo_uid": self.uid_selecionado}},
            )
            atual["companheiro_ativo_uid"] = self.uid_selecionado
            self.jogador = atual
            self._montar_componentes()

            ic = obter_info_catalogo(alvo)
            await interaction.edit_original_response(
                content=f"⚔️ **{ic['emoji']} {nome_exibicao_comp(alvo)}** agora lutará ao seu lado em `/cacar`!",
                embed=criar_embed_painel_companheiro(
                    atual, interaction.user, self.uid_selecionado
                ),
                view=self,
            )

    async def recolher_ativo(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua luta antes de recolher seu companheiro!",
                    ephemeral=True,
                )
                return
            db = obter_db()
            if db is None:
                return
            await interaction.response.defer()
            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {"$set": {"companheiro_ativo_uid": None}},
            )
            self.jogador["companheiro_ativo_uid"] = None
            self._montar_componentes()
            await interaction.edit_original_response(
                content="💤 *Seu companheiro foi recolhido para descansar.*",
                embed=criar_embed_painel_companheiro(
                    self.jogador, interaction.user, self.uid_selecionado
                ),
                view=self,
            )

    async def treinar_pedras(self, interaction: discord.Interaction):
        await self._fortalecer_vinculo(
            interaction, item_id="pedra_magica", custo=2, ganho_xp=55
        )

    async def alimentar_appas(self, interaction: discord.Interaction):
        await self._fortalecer_vinculo(
            interaction, item_id="appa", custo=2, ganho_xp=40
        )

    async def _fortalecer_vinculo(
        self,
        interaction: discord.Interaction,
        item_id: str,
        custo: int,
        ganho_xp: int,
    ):
        if self._trava.locked() or not self.uid_selecionado:
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de treinar seu companheiro!",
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
            atual = await garantir_dados_companheiro(db, atual)

            inv = dict(atual.get("inventario") or {})
            if inv.get(item_id, 0) < custo:
                await interaction.followup.send(
                    "⚠️ Recursos insuficientes na mochila!", ephemeral=True
                )
                return

            lista = list(atual.get("companheiros") or [])
            idx_alvo = next(
                (
                    i
                    for i, c in enumerate(lista)
                    if c.get("uid") == self.uid_selecionado
                ),
                None,
            )
            if idx_alvo is None:
                return

            comp_antigo = lista[idx_alvo]
            if int(comp_antigo.get("nivel", 1)) >= NIVEL_MAX_VINCULO:
                await interaction.followup.send(
                    "🌟 Este companheiro já atingiu o Nível Máximo de Vínculo!",
                    ephemeral=True,
                )
                return

            comp_novo, subiu = adicionar_xp_vinculo_em_memoria(
                comp_antigo, ganho_xp
            )
            lista[idx_alvo] = comp_novo
            inv[item_id] -= custo

            res = await db.jogadores.update_one(
                {
                    "_id": self.autor_id,
                    f"inventario.{item_id}": {"$gte": custo},
                },
                {
                    "$set": {
                        "companheiros": lista,
                        f"inventario.{item_id}": inv[item_id],
                    }
                },
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or {
                **atual,
                "companheiros": lista,
                "inventario": inv,
            }
            self.jogador = await garantir_dados_companheiro(db, ficha_nova)
            self._montar_componentes()

            ic = obter_info_catalogo(comp_novo)
            txt_up = (
                f" 🎉 **Subiu para Vínculo Nv. {comp_novo['nivel']}!**"
                if subiu > 0
                else ""
            )
            msg = (
                f"✨ **{ic['emoji']} {nome_curto_comp(comp_novo)}** recebeu `+{ganho_xp} XP de Vínculo`!{txt_up}"
                if res.modified_count > 0
                else "⚠️ Não foi possível concluir o treinamento."
            )
            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_painel_companheiro(
                    self.jogador, interaction.user, self.uid_selecionado
                ),
                view=self,
            )

    async def abrir_modal_apelido(self, interaction: discord.Interaction):
        if not self.uid_selecionado:
            await interaction.response.defer()
            return
        await interaction.response.send_modal(
            ModalApelidoCompanheiro(self, self.uid_selecionado)
        )

    async def pedir_confirmacao_libertar(self, interaction: discord.Interaction):
        comp_sel = self._obter_selecionado()
        if not comp_sel:
            await interaction.response.defer()
            return
        self._confirmando_libertar = True
        self._montar_componentes()
        ic = obter_info_catalogo(comp_sel)
        await interaction.response.edit_message(
            content=(
                f"⚠️ **Tem certeza que deseja libertar {ic['emoji']} {nome_exibicao_comp(comp_sel)} "
                f"(Nv. {comp_sel.get('nivel', 1)})?** Esta ação é permanente e devolverá `+{ic['pedras_libertar']}x 💎 Pedras Mágicas`."
            ),
            view=self,
        )

    async def cancelar_libertacao(self, interaction: discord.Interaction):
        self._confirmando_libertar = False
        self._montar_componentes()
        await interaction.response.edit_message(content=None, view=self)

    async def confirmar_libertacao(self, interaction: discord.Interaction):
        if self._trava.locked() or not self.uid_selecionado:
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de libertar um companheiro!",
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
            atual = await garantir_dados_companheiro(db, atual)

            lista = list(atual.get("companheiros") or [])
            removido = next(
                (c for c in lista if c.get("uid") == self.uid_selecionado),
                None,
            )
            self._confirmando_libertar = False
            if not removido:
                self.jogador = atual
                self._montar_componentes()
                await interaction.edit_original_response(
                    content=None,
                    embed=criar_embed_painel_companheiro(atual, interaction.user),
                    view=self,
                )
                return

            ic = obter_info_catalogo(removido)
            nova_lista = [
                c for c in lista if c.get("uid") != self.uid_selecionado
            ]
            novo_ativo = atual.get("companheiro_ativo_uid")
            if novo_ativo == self.uid_selecionado:
                novo_ativo = nova_lista[0]["uid"] if nova_lista else None

            inv = dict(atual.get("inventario") or {})
            inv["pedra_magica"] = (
                inv.get("pedra_magica", 0) + ic["pedras_libertar"]
            )

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$set": {
                        "companheiros": nova_lista,
                        "companheiro_ativo_uid": novo_ativo,
                        "inventario": inv,
                    }
                },
            )
            atual["companheiros"] = nova_lista
            atual["companheiro_ativo_uid"] = novo_ativo
            atual["inventario"] = inv

            self.jogador = atual
            self.uid_selecionado = (
                novo_ativo
                or (nova_lista[0]["uid"] if nova_lista else None)
            )
            self._montar_componentes()

            await interaction.edit_original_response(
                content=(
                    f"🕊️ Você desfez o vínculo com **{ic['emoji']} {nome_exibicao_comp(removido)}** "
                    f"e cristalizou **`+{ic['pedras_libertar']}x 💎 Pedra(s) Mágica(s)`**."
                ),
                embed=criar_embed_painel_companheiro(
                    atual, interaction.user, self.uid_selecionado
                ),
                view=self,
            )

    async def iniciar_comunhao_painel(self, interaction: discord.Interaction):
        await processar_comando_comunhao(interaction, editar_mensagem=True)


# =====================================================================
# HOOKS DINÂMICOS EM PERFIL.PY, LOJA.PY E COMBATE.PY
# =====================================================================

_orig_iniciar_fluxo_cacada = None


def anexar_companheiro_no_embed_perfil(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    try:
        for f in embed.fields:
            if "Companheiro" in getattr(f, "name", ""):
                return embed

        ativo = obter_companheiro_ativo(jogador)
        total = len(jogador.get("companheiros") or [])
        if ativo:
            ic = obter_info_catalogo(ativo)
            tipo_s = "✨ Espírito" if ativo.get("tipo") == "espirito" else "🐺 Maju"
            valor = (
                f"{ic['emoji']} **{nome_exibicao_comp(ativo)}** — Vínculo **Nv. {ativo.get('nivel', 1)}/{NIVEL_MAX_VINCULO}** "
                f"*({tipo_s} {ic['raridade']} • Coleção `{total}/{MAX_COMPANHEIROS}`)*\n"
                f"┗ {ic['papel_txt']}"
            )
        else:
            valor = (
                f"*Nenhum companheiro equipado (`{total}/{MAX_COMPANHEIROS}` na coleção).*\n"
                "💡 *Use `/comunhao` para Espíritos ou dome Mabestas em `/cacar`!*"
            )

        if len(embed.fields) < 24:
            embed.add_field(
                name="🐺 Companheiro Ativo",
                value=valor,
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
            if not getattr(fn_atual, "_hook_companheiro", False):
                def _criar_wrapper(fn_orig):
                    def _perfil_com_companheiro(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return anexar_companheiro_no_embed_perfil(emb, jogador)

                    _perfil_com_companheiro._hook_companheiro = True
                    _perfil_com_companheiro._hook_evangelho = getattr(
                        fn_orig, "_hook_evangelho", False
                    )
                    _perfil_com_companheiro._hook_loja = getattr(
                        fn_orig, "_hook_loja", False
                    )
                    return _perfil_com_companheiro

                setattr(mod, "criar_embed_perfil", _criar_wrapper(fn_atual))


def _instalar_hook_loja():
    mod_loja = sys.modules.get("loja")
    if mod_loja is None:
        return

    consumiveis = getattr(mod_loja, "CONSUMIVEIS", None)
    if isinstance(consumiveis, dict):
        for k, v in ITENS_LOJA_COMPANHEIRO.items():
            if k not in consumiveis:
                consumiveis[k] = dict(v)

    cls_view_inv = getattr(mod_loja, "ViewInventario", None)
    if cls_view_inv is not None and not getattr(
        cls_view_inv, "_hook_companheiro_inv", False
    ):
        orig_usar = cls_view_inv.usar_item_selecionado

        async def _usar_item_com_companheiro(self, interaction: discord.Interaction):
            if self.selecionado == "sino_domador":
                await interaction.response.send_message(
                    "⛓️ O **Grilhão Quebra-Chifre** não precisa ser ativado antes! "
                    "Basta tê-lo na mochila: ao derrotar uma Mabesta em `/cacar`, o botão **`⛓️ Domar Maju`** aparecerá automaticamente na vitória.",
                    ephemeral=True,
                )
                return

            if self.selecionado == "oferenda_espiritual":
                if verificar_em_combate(interaction.user.id):
                    await interaction.response.send_message(
                        "⚔️ Termine sua batalha antes de usar o Cristal de Oferenda!",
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
                atual = await garantir_dados_companheiro(db, atual)
                if len(atual.get("companheiros") or []) >= MAX_COMPANHEIROS:
                    await interaction.followup.send(
                        f"📦 Sua coleção já está cheia (`{MAX_COMPANHEIROS}/{MAX_COMPANHEIROS}`)! Libere espaço em `/companheiro` antes de usar a oferenda.",
                        ephemeral=True,
                    )
                    return

                res = await db.jogadores.update_one(
                    {
                        "_id": self.autor_id,
                        "inventario.oferenda_espiritual": {"$gte": 1},
                    },
                    {"$inc": {"inventario.oferenda_espiritual": -1}},
                )
                if res.modified_count == 0:
                    await interaction.followup.send(
                        "⚠️ Você não possui mais este cristal na mochila!",
                        ephemeral=True,
                    )
                    return

                _cooldown_comunhao.pop(self.autor_id, None)
                atual.setdefault("inventario", {})["oferenda_espiritual"] = max(
                    0,
                    atual.get("inventario", {}).get("oferenda_espiritual", 1) - 1,
                )
                especie_id = sortear_espirito_encontro(
                    atual, usar_oferenda=True
                )
                embed = criar_embed_encontro_espirito(
                    atual,
                    especie_id,
                    titulo_local="Ritual de Oferenda Espiritual",
                    bonus_extra=0.25,
                )
                view = ViewEncontroEspirito(
                    self.autor_id, atual, especie_id, bonus_extra=0.25
                )
                await interaction.edit_original_response(
                    content="🎐 **O Cristal de Oferenda ressoou intensamente e atraiu um Espírito!**",
                    embed=embed,
                    view=view,
                )
                return

            await orig_usar(self, interaction)

        cls_view_inv.usar_item_selecionado = _usar_item_com_companheiro
        cls_view_inv._hook_companheiro_inv = True


class _InteractionProxyVitoria:
    """Intercepta o edit_original_response da vitória em combate.py sem tocar em __slots__."""

    def __init__(self, real_interaction: discord.Interaction, interceptor):
        self._real = real_interaction
        self._interceptor = interceptor

    def __getattr__(self, name: str):
        return getattr(self._real, name)

    async def edit_original_response(self, **kwargs):
        await self._interceptor(self._real, kwargs)


def _criar_botao_domar_maju(
    autor_id: int,
    inimigo: dict,
    modo_doma: str,
    regiao_chave: str,
) -> discord.ui.Button:
    maju_id = inimigo["id"]
    rotulos = {
        "gula": "Domar Maju (Gula)",
        "protecao": "Domar Maju (Bênção)",
        "chifre_quebrado": "Domar (Chifre Rachado!)",
        "grilhao": "Domar Maju (1 Grilhão)",
    }
    btn = discord.ui.Button(
        label=rotulos.get(modo_doma, "Domar Maju"),
        emoji="⛓️",
        style=discord.ButtonStyle.success,
        row=1,
    )
    trava = asyncio.Lock()

    async def _callback_domar(interaction: discord.Interaction):
        if interaction.user.id != autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem derrotou esta Mabesta pode tentar domá-la!",
                ephemeral=True,
            )
            return
        if trava.locked() or btn.disabled:
            await interaction.response.defer()
            return

        async with trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta atual antes de domar!",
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
            atual = await db.jogadores.find_one({"_id": autor_id})
            if not atual:
                return
            atual = await garantir_dados_companheiro(db, atual)

            lista = list(atual.get("companheiros") or [])
            if len(lista) >= MAX_COMPANHEIROS:
                await interaction.followup.send(
                    f"📦 Seu estábulo/coleção está cheio (`{MAX_COMPANHEIROS}/{MAX_COMPANHEIROS}`)! "
                    "Use `/companheiro` para libertar um aliado antes de domar novos.",
                    ephemeral=True,
                )
                return

            inv = dict(atual.get("inventario") or {})
            if modo_doma == "grilhao":
                if inv.get("sino_domador", 0) < 1:
                    await interaction.followup.send(
                        "⛓️ Você não possui mais um **Grilhão Quebra-Chifre** na mochila!",
                        ephemeral=True,
                    )
                    return
                inv["sino_domador"] -= 1

            btn.disabled = True
            if btn.view is not None:
                try:
                    await interaction.edit_original_response(view=btn.view)
                except Exception:
                    pass

            chance, motivo_txt = calcular_chance_domar_maju(
                atual, maju_id, modo_doma
            )
            info_m = CATALOGO_MAJUS[maju_id]
            sucesso = random.random() < chance

            set_doc = {"inventario": inv}
            if sucesso:
                novo_maju = criar_instancia_companheiro("maju", maju_id)
                lista.append(novo_maju)
                set_doc["companheiros"] = lista
                equipou_auto = False
                if not atual.get("companheiro_ativo_uid"):
                    set_doc["companheiro_ativo_uid"] = novo_maju["uid"]
                    equipou_auto = True

                await db.jogadores.update_one(
                    {"_id": autor_id}, {"$set": set_doc}
                )
                ficha_nova = {**atual, **set_doc}

                txt_auto = (
                    "\n⚔️ **Equipado automaticamente** como seu Companheiro Ativo!"
                    if equipou_auto
                    else "\n💡 Acesse `/companheiro` para ativá-lo ou dar um apelido!"
                )
                emb_ok = discord.Embed(
                    title=f"🐺 Mabesta Submetida: {info_m['emoji']} {info_m['nome']}!",
                    description=(
                        f"Graças a **{motivo_txt}** (*chance: `{round(chance * 100)}%`*), "
                        f"o chifre de **{info_m['nome']}** cedeu à sua vontade!\n\n"
                        f"• **Raridade:** `{info_m['raridade']}`\n"
                        f"• **Habilidade por Turno:** {info_m['papel_txt']}"
                        f"{txt_auto}"
                    ),
                    color=info_m["cor"],
                )
                await interaction.followup.send(
                    embed=emb_ok,
                    view=ViewAtalhoPosContrato(
                        autor_id, ficha_nova, novo_maju["uid"], None
                    ),
                )
            else:
                if modo_doma == "grilhao":
                    await db.jogadores.update_one(
                        {"_id": autor_id}, {"$set": set_doc}
                    )
                emb_f = discord.Embed(
                    title="🐾 A Mabesta Escapou!",
                    description=(
                        f"{info_m['emoji']} **{info_m['nome']}** debateu-se ferozmente "
                        f"(*chance: `{round(chance * 100)}%`*) e fugiu para as sombras de Lugunica!"
                    ),
                    color=0x95A5A6,
                )
                await interaction.followup.send(embed=emb_f)

    btn.callback = _callback_domar
    return btn


def _instalar_hook_combate():
    global _orig_iniciar_fluxo_cacada
    mod_cb = sys.modules.get("combate")
    if mod_cb is None:
        return

    # 1. Hook EstadoCombate
    cls_estado = getattr(mod_cb, "EstadoCombate", None)
    if cls_estado is not None and not getattr(
        cls_estado, "_hook_companheiro", False
    ):
        orig_init = cls_estado.__init__
        orig_atq = cls_estado.obter_atq_efetivo
        orig_def = cls_estado.obter_def_efetiva
        orig_log = cls_estado.registrar_log
        tem_pos_aut = hasattr(cls_estado, "aplicar_pos_golpe_autoridade")
        orig_pos_aut = (
            getattr(cls_estado, "aplicar_pos_golpe_autoridade", None)
            if tem_pos_aut
            else None
        )

        def _novo_init(self, *args, **kwargs):
            orig_init(self, *args, **kwargs)
            self.companheiro_ativo = obter_companheiro_ativo(self.jogador)
            self._turno_comp_executado = 0
            if self.companheiro_ativo:
                ic = obter_info_catalogo(self.companheiro_ativo)
                self.logs.append(
                    f"🤝 {ic['emoji']} **{nome_curto_comp(self.companheiro_ativo)}** "
                    f"(Nv. {self.companheiro_ativo.get('nivel', 1)}) acompanha você na batalha!"
                )

        def _novo_atq(self) -> float:
            val = orig_atq(self)
            return val * mult_passivo_atq_companheiro(
                getattr(self, "companheiro_ativo", None)
            )

        def _nova_def(self) -> float:
            val = orig_def(self)
            return val * mult_passivo_def_companheiro(
                getattr(self, "companheiro_ativo", None)
            )

        if tem_pos_aut:
            def _novo_pos_aut(self, dano_causado: int):
                orig_pos_aut(self, dano_causado)
                executar_acao_turno_companheiro(self)

            cls_estado.aplicar_pos_golpe_autoridade = _novo_pos_aut

        def _novo_registrar_log(self, texto: str):
            orig_log(self, texto)
            # Se usou Item, falhou em Fugir, ou combate.py é v1, aciona o companheiro antes do turno da Mabesta!
            if not tem_pos_aut:
                if getattr(self, "_turno_comp_executado", 0) < self.turno:
                    executar_acao_turno_companheiro(self)
            else:
                if texto.startswith(("🍎", "💧 **Você bebeu", "🥖", "💎", "🏃")):
                    if getattr(self, "_turno_comp_executado", 0) < self.turno:
                        executar_acao_turno_companheiro(self)

        cls_estado.__init__ = _novo_init
        cls_estado.obter_atq_efetivo = _novo_atq
        cls_estado.obter_def_efetiva = _nova_def
        cls_estado.registrar_log = _novo_registrar_log
        cls_estado._hook_companheiro = True

    # 2. Hook criar_embed_combate
    fn_embed_cb = getattr(mod_cb, "criar_embed_combate", None)
    if fn_embed_cb is not None and not getattr(
        fn_embed_cb, "_hook_companheiro", False
    ):
        def _embed_combate_com_comp(estado):
            emb = fn_embed_cb(estado)
            comp = getattr(estado, "companheiro_ativo", None)
            if comp and len(emb.fields) >= 2:
                ic = obter_info_catalogo(comp)
                campo_jog = emb.fields[1]
                linha_comp = (
                    f"\n🤝 **Aliado:** {ic['emoji']} **{nome_curto_comp(comp)}** "
                    f"*(Nv.{comp.get('nivel', 1)})*"
                )
                if (
                    "🤝 **Aliado:**" not in campo_jog.value
                    and len(campo_jog.value) + len(linha_comp) <= 1024
                ):
                    emb.set_field_at(
                        1,
                        name=campo_jog.name,
                        value=campo_jog.value + linha_comp,
                        inline=campo_jog.inline,
                    )
            return emb

        _embed_combate_com_comp._hook_companheiro = True
        setattr(mod_cb, "criar_embed_combate", _embed_combate_com_comp)

    # 3. Hook ViewCombate._finalizar_vitoria (XP de Vínculo + Botão Domar Maju)
    cls_view_cb = getattr(mod_cb, "ViewCombate", None)
    if cls_view_cb is not None and not getattr(
        cls_view_cb, "_hook_companheiro_vit", False
    ):
        orig_vitoria = cls_view_cb._finalizar_vitoria

        async def _vitoria_com_companheiro(self, interaction: discord.Interaction, db):
            async def _interceptar_edicao(real_inter: discord.Interaction, kwargs: dict):
                emb = kwargs.get("embed")
                vw = kwargs.get("view")
                j = self.estado.jogador
                ini = self.estado.inimigo
                extras_desc = []

                # A) XP de Vínculo do Companheiro Ativo
                comp_at = getattr(self.estado, "companheiro_ativo", None)
                if comp_at and isinstance(j.get("companheiros"), list):
                    uid_at = comp_at.get("uid")
                    lista_c = list(j.get("companheiros") or [])
                    for i, c_item in enumerate(lista_c):
                        if c_item.get("uid") == uid_at and int(c_item.get("nivel", 1)) < NIVEL_MAX_VINCULO:
                            ganho_v = 28 if ini.get("raro") else 18
                            c_novo, subiu_v = adicionar_xp_vinculo_em_memoria(
                                c_item, ganho_v
                            )
                            lista_c[i] = c_novo
                            await db.jogadores.update_one(
                                {"_id": self.autor_id},
                                {"$set": {"companheiros": lista_c}},
                            )
                            ic_v = obter_info_catalogo(c_novo)
                            if subiu_v > 0:
                                extras_desc.append(
                                    f"🤝 **Vínculo Evoluiu!** {ic_v['emoji']} **{nome_curto_comp(c_novo)}** "
                                    f"alcançou o **Vínculo Nv. {c_novo['nivel']}**!"
                                )
                            else:
                                extras_desc.append(
                                    f"🤝 *Vínculo com {ic_v['emoji']} {nome_curto_comp(c_novo)}: `+{ganho_v} XP` "
                                    f"(`{c_novo['xp']}/{xp_necessario_vinculo(c_novo['nivel'])}`)*"
                                )
                            break

                # B) Oportunidade de Domar Maju (apenas Mabestas reais!)
                if ini.get("id") in CATALOGO_MAJUS and vw is not None:
                    inv_atual = j.get("inventario") or {}
                    modo_doma = None
                    if jogador_tem_gula_maju(j):
                        modo_doma = "gula"
                        extras_desc.append(
                            "🍽️ **Autoridade da Gula:** A Mabesta estremece diante do Miasma de Daphne — você pode domá-la!"
                        )
                    elif jogador_tem_protecao_maju(j):
                        modo_doma = "protecao"
                        extras_desc.append(
                            "🐺 **Manipulação de Majus:** Sua Proteção Divina permite submeter esta Mabesta!"
                        )
                    elif random.random() < 0.20:
                        modo_doma = "chifre_quebrado"
                        extras_desc.append(
                            "💥 **Chifre Rachado!** Seu golpe final rachou o chifre da Mabesta — tente domá-la gratuitamente!"
                        )
                    elif inv_atual.get("sino_domador", 0) > 0:
                        modo_doma = "grilhao"
                        extras_desc.append(
                            f"⛓️ **Grilhão Disponível (`x{inv_atual['sino_domador']}`):** Você pode tentar domar esta Mabesta!"
                        )

                    if modo_doma is not None:
                        qtd_row1 = sum(
                            1
                            for item in getattr(vw, "children", [])
                            if getattr(item, "row", 0) == 1
                        )
                        if qtd_row1 < 5:
                            vw.add_item(
                                _criar_botao_domar_maju(
                                    self.autor_id,
                                    ini,
                                    modo_doma,
                                    self.estado.regiao_chave,
                                )
                            )

                if emb is not None and extras_desc:
                    bloco_ex = "\n" + "\n".join(extras_desc)
                    if len(emb.description or "") + len(bloco_ex) <= 4096:
                        emb.description = (emb.description or "") + bloco_ex

                await real_inter.edit_original_response(**kwargs)

            proxy = _InteractionProxyVitoria(interaction, _interceptar_edicao)
            await orig_vitoria(self, proxy, db)

        cls_view_cb._finalizar_vitoria = _vitoria_com_companheiro
        cls_view_cb._hook_companheiro_vit = True

    # 4. Hook iniciar_fluxo_cacada (Aparição de Espíritos Selvagens durante /cacar)
    fn_fluxo = getattr(mod_cb, "iniciar_fluxo_cacada", None)
    if fn_fluxo is not None and not getattr(
        fn_fluxo, "_hook_companheiro_fluxo", False
    ):
        _orig_iniciar_fluxo_cacada = fn_fluxo

        async def _fluxo_cacada_com_espiritos(
            interaction: discord.Interaction,
            db,
            regiao_opcao: Optional[str],
            usar_followup: bool = True,
        ):
            try:
                jogador = await db.jogadores.find_one(
                    {"_id": interaction.user.id}
                )
                ficha_ok = bool(
                    jogador
                    and (
                        jogador.get("criacao_concluida")
                        or (jogador.get("raca") and jogador.get("elemento"))
                    )
                )
                if ficha_ok:
                    jogador = await garantir_dados_companheiro(db, jogador)
                    lotado = (
                        len(jogador.get("companheiros") or [])
                        >= MAX_COMPANHEIROS
                    )
                    nv_jog = jogador.get("nivel", 1)
                    regioes_cb = getattr(mod_cb, "REGIOES", {})
                    fn_rec = getattr(
                        mod_cb, "regiao_recomendada_por_nivel", lambda n: "arlam"
                    )
                    reg_chave = regiao_opcao or fn_rec(nv_jog)
                    reg_dados = regioes_cb.get(reg_chave, {"nivel_min": 1, "nome": "Lugunica"})

                    if not lotado and nv_jog >= reg_dados.get("nivel_min", 1):
                        chance_esp = 0.13
                        if jogador.get("raca") == "meio_elfo":
                            chance_esp += 0.05
                        prot = jogador.get("protecao_divina")
                        if (
                            isinstance(prot, dict)
                            and prot.get("id") == "artes_espirituais"
                        ):
                            chance_esp += 0.05

                        if random.random() < chance_esp:
                            fn_enc = getattr(
                                mod_cb, "encerrar_sessao_combate", None
                            )
                            if fn_enc:
                                fn_enc(interaction.user.id)

                            especie_id = sortear_espirito_encontro(
                                jogador, usar_oferenda=False
                            )
                            emb_esp = criar_embed_encontro_espirito(
                                jogador,
                                especie_id,
                                titulo_local=f"Aparição em {reg_dados.get('nome', 'Lugunica')}",
                            )
                            vw_esp = ViewEncontroEspirito(
                                interaction.user.id,
                                jogador,
                                especie_id,
                                bonus_extra=0.0,
                                regiao_retorno_cacada=reg_chave,
                            )
                            if usar_followup:
                                await interaction.followup.send(
                                    embed=emb_esp, view=vw_esp
                                )
                            else:
                                await interaction.response.send_message(
                                    embed=emb_esp, view=vw_esp
                                )
                            return
            except Exception:
                pass

            await _orig_iniciar_fluxo_cacada(
                interaction, db, regiao_opcao, usar_followup=usar_followup
            )

        _fluxo_cacada_com_espiritos._hook_companheiro_fluxo = True
        setattr(mod_cb, "iniciar_fluxo_cacada", _fluxo_cacada_com_espiritos)


def instalar_todos_hooks():
    _instalar_hook_perfil()
    _instalar_hook_loja()
    _instalar_hook_combate()


# =====================================================================
# FLUXO DO COMANDO /COMUNHAO E COG PRINCIPAL
# =====================================================================


async def processar_comando_comunhao(
    interaction: discord.Interaction, editar_mensagem: bool = False
):
    if verificar_em_combate(interaction.user.id):
        await interaction.response.send_message(
            "⚔️ Você está em combate! Finalize a luta antes de meditar com os Espíritos.",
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

    instalar_todos_hooks()
    agora = time.monotonic()
    restante = COOLDOWN_COMUNHAO - (
        agora - _cooldown_comunhao.get(interaction.user.id, 0.0)
    )
    if restante > 0:
        await interaction.response.send_message(
            f"⏳ A mana espiritual ao seu redor ainda está se estabilizando! Aguarde `{restante:.0f}s` "
            "(ou use um **🎐 Cristal de Oferenda Espiritual** em `/inventario` para atrair um Espírito imediatamente).",
            ephemeral=True,
        )
        return

    await interaction.response.defer()
    jogador = await db.jogadores.find_one({"_id": interaction.user.id})
    ficha_ok = bool(
        jogador
        and (
            jogador.get("criacao_concluida")
            or (jogador.get("raca") and jogador.get("elemento"))
        )
    )
    if not ficha_ok:
        msg = "🏪 Você ainda não despertou sua ficha em Lugunica! Use `/iniciar` primeiro."
        if editar_mensagem:
            await interaction.edit_original_response(
                content=msg, embed=None, view=None
            )
        else:
            await interaction.followup.send(msg)
        return

    jogador = await garantir_dados_companheiro(db, jogador)
    if len(jogador.get("companheiros") or []) >= MAX_COMPANHEIROS:
        msg_lot = (
            f"📦 Sua coleção já atingiu o limite de **`{MAX_COMPANHEIROS}/{MAX_COMPANHEIROS}`** companheiros! "
            "Use `/companheiro` para libertar um aliado antes de buscar novos contratos."
        )
        if editar_mensagem:
            await interaction.edit_original_response(content=msg_lot)
        else:
            await interaction.followup.send(msg_lot, ephemeral=True)
        return

    _cooldown_comunhao[interaction.user.id] = time.monotonic()
    especie_id = sortear_espirito_encontro(jogador, usar_oferenda=False)
    embed = criar_embed_encontro_espirito(
        jogador, especie_id, titulo_local="Comunhão Espiritual"
    )
    view = ViewEncontroEspirito(interaction.user.id, jogador, especie_id)

    if editar_mensagem:
        await interaction.edit_original_response(
            content=None, embed=embed, view=view
        )
    else:
        await interaction.followup.send(embed=embed, view=view)


class Companheiro(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_todos_hooks()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_todos_hooks()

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
        name="companheiro",
        description="Gerencie seus Espíritos contratados e Majus domados, evolua vínculo ou dê apelidos",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def companheiro(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Finalize a luta antes de gerenciar seus companheiros.",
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
        instalar_todos_hooks()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar o MongoDB: `{erro}`"
            )
            return

        ficha_ok = bool(
            jogador
            and (
                jogador.get("criacao_concluida")
                or (jogador.get("raca") and jogador.get("elemento"))
            )
        )
        if not ficha_ok:
            await interaction.followup.send(
                "🏪 Você ainda não despertou em Lugunica! Use `/iniciar` para sair da loja de conveniência primeiro."
            )
            return

        jogador = await garantir_dados_companheiro(db, jogador)
        embed = criar_embed_painel_companheiro(jogador, interaction.user)
        view = ViewPainelCompanheiro(interaction.user.id, jogador)
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="comunhao",
        description="Medite com o seu Portão para atrair Espíritos da natureza e tentar firmar contrato",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def comunhao(self, interaction: discord.Interaction):
        await processar_comando_comunhao(interaction, editar_mensagem=False)


async def _sincronizar_hooks_pos_boot():
    for atraso in (0.5, 2.5):
        await asyncio.sleep(atraso)
        instalar_todos_hooks()


async def setup(bot: commands.Bot):
    await bot.add_cog(Companheiro(bot))
    try:
        asyncio.create_task(_sincronizar_hooks_pos_boot())
    except Exception:
        instalar_todos_hooks()
