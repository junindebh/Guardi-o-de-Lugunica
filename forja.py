import asyncio
import os
import random
import sys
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

REFINO_MAXIMO = 5

SLOTS_NOMES = {
    "arma": ("🗡️", "Arma"),
    "armadura": ("🛡️", "Armadura"),
    "amuleto": ("💍", "Amuleto"),
}

ORDEM_BONUS = [
    ("hp_max", "❤️", "HP Máx"),
    ("mana_max", "💧", "Mana Máx"),
    ("estamina_max", "⚡", "Estamina Máx"),
    ("ataque", "⚔️", "ATQ"),
    ("defesa", "🛡️", "DEF"),
    ("espirito", "🔮", "ESP"),
    ("agilidade", "💨", "AGI"),
]

# Insumos compráveis na /loja (e também direto na aba Materiais de /forja) + Aliança de Casamento
ITENS_LOJA_FORJA_E_CASAMENTO = {
    "carvao_magico": {
        "nome": "Carvão Mágico",
        "emoji": "🔥",
        "preco": 35,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": "*(Insumo de Forja)* Combustível arcano usado para forjar e refinar em `/forja`.",
        "resumo_menu": "35 Moedas • Combustível arcano para /forja",
        "resumo_uso": "Material usado na bigorna de /forja",
    },
    "couro_tratado": {
        "nome": "Couro de Mabesta Tratado",
        "emoji": "🧥",
        "preco": 45,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": "*(Insumo de Forja)* Couro reforçado usado em trajes, empunhaduras e armaduras em `/forja`.",
        "resumo_menu": "45 Moedas • Couro reforçado para armaduras em /forja",
        "resumo_uso": "Material usado na bigorna de /forja",
    },
    "lingote_ferro": {
        "nome": "Lingote de Aço de Lugunica",
        "emoji": "🧱",
        "preco": 60,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": "*(Insumo de Forja)* Barra metálica pura para forjar armas e couraças em `/forja`.",
        "resumo_menu": "60 Moedas • Metal puro para forjar armas em /forja",
        "resumo_uso": "Material usado na bigorna de /forja",
    },
    "alianca_piroxenio": {
        "nome": "Par de Alianças de Piroxênio",
        "emoji": "💍",
        "preco": 650,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": "*(Matrimônio)* Joia dupla necessária para pedir alguém em casamento com `/casar` (também forjável em `/forja`).",
        "resumo_menu": "650 Moedas • Necessário para pedir em casamento (/casar)",
        "resumo_uso": "Use /casar @parceiro para propor casamento",
    },
}

# Catálogo completo de materiais da Forja (todos salvos em jogador["inventario"][id])
MATERIAIS_FORJA = {
    "carvao_magico": {
        "nome": "Carvão Mágico",
        "emoji": "🔥",
        "origem": "Loja / Forja (35 🪙)",
        "preco_compra": 35,
    },
    "couro_tratado": {
        "nome": "Couro de Mabesta Tratado",
        "emoji": "🧥",
        "origem": "Loja / Forja (45 🪙)",
        "preco_compra": 45,
    },
    "lingote_ferro": {
        "nome": "Lingote de Aço de Lugunica",
        "emoji": "🧱",
        "origem": "Loja / Forja (60 🪙)",
        "preco_compra": 60,
    },
    "presa_wolgarm": {
        "nome": "Presa de Wolgarm",
        "emoji": "🐺",
        "origem": "Caça: Floresta de Arlam",
        "preco_compra": None,
    },
    "minerio_real": {
        "nome": "Minério Real Bruto",
        "emoji": "⛏️",
        "origem": "Caça: Estrada / Capital",
        "preco_compra": None,
    },
    "quartzo_espiritual": {
        "nome": "Quartzo Espiritual",
        "emoji": "🔮",
        "origem": "Caça: Santuário",
        "preco_compra": None,
    },
    "escama_aquatica": {
        "nome": "Escama Hidrodinâmica",
        "emoji": "🌊",
        "origem": "Caça: Pristella",
        "preco_compra": None,
    },
    "areia_cristalina": {
        "nome": "Areia Cristalina",
        "emoji": "🏜️",
        "origem": "Caça: Dunas de Augria",
        "preco_compra": None,
    },
    "essencia_forja": {
        "nome": "Essência de Forja",
        "emoji": "⚗️",
        "origem": "Desmontar itens em /forja",
        "preco_compra": None,
    },
}

DROP_REGIAO_MATERIAL = {
    "arlam": "presa_wolgarm",
    "estrada": "minerio_real",
    "santuario": "quartzo_espiritual",
    "pristella": "escama_aquatica",
    "augria": "areia_cristalina",
}

QUALIDADES_BIGORNA = {
    "comum": {
        "ordem": 0,
        "nome_cid": "Comum",
        "nome_bis": "Comum",
        "emoji": "⚒️",
        "mult": 1.00,
        "min_extra": 0,
        "peso": 45,
    },
    "superior": {
        "ordem": 1,
        "nome_cid": "Superior",
        "nome_bis": "Superior",
        "emoji": "✨",
        "mult": 1.12,
        "min_extra": 1,
        "peso": 32,
    },
    "obra_prima": {
        "ordem": 2,
        "nome_cid": "Obra-Prima",
        "nome_bis": "Obra-Prima",
        "emoji": "🔥",
        "mult": 1.25,
        "min_extra": 2,
        "peso": 17,
    },
    "draconico": {
        "ordem": 3,
        "nome_cid": "Dracônico",
        "nome_bis": "Abissal",
        "emoji": "🐉",
        "mult": 1.40,
        "min_extra": 3,
        "peso": 6,
    },
}

TABELA_REFINO = {
    # alvo_nv: (chance_base, moedas, pedras, carvao, essencia)
    1: (0.90, 120, 1, 1, 0),
    2: (0.75, 240, 2, 2, 1),
    3: (0.58, 420, 3, 2, 1),
    4: (0.42, 700, 5, 3, 2),
    5: (0.28, 1100, 8, 4, 3),
}

INFUSOES_PIROXENIO = {
    "fogo": {
        "nome": "Piroxênio de Fogo",
        "curto": "Fogo",
        "emoji": "🔥",
        "apenas_bispo": False,
        "pedras": 3,
        "essencia": 1,
        "moedas": 200,
        "miasma_custo": 0,
        "bonus_escala": {"ataque": 3, "espirito": 2},
        "efeito_combate": "+4% Dano de Magia e Habilidade em /cacar",
    },
    "agua": {
        "nome": "Piroxênio de Água",
        "curto": "Água",
        "emoji": "💧",
        "apenas_bispo": False,
        "pedras": 3,
        "essencia": 1,
        "moedas": 200,
        "miasma_custo": 0,
        "bonus_escala": {"hp_max": 18, "mana_max": 10},
        "efeito_combate": "+6% Potência de Curas em /cacar",
    },
    "vento": {
        "nome": "Piroxênio de Vento",
        "curto": "Vento",
        "emoji": "🌪️",
        "apenas_bispo": False,
        "pedras": 3,
        "essencia": 1,
        "moedas": 200,
        "miasma_custo": 0,
        "bonus_escala": {"agilidade": 3, "ataque": 2},
        "efeito_combate": "+3% Chance Crítica extra em /cacar",
    },
    "terra": {
        "nome": "Piroxênio de Terra",
        "curto": "Terra",
        "emoji": "🪨",
        "apenas_bispo": False,
        "pedras": 3,
        "essencia": 1,
        "moedas": 200,
        "miasma_custo": 0,
        "bonus_escala": {"defesa": 3, "hp_max": 15},
        "efeito_combate": "+4% Defesa efetiva extra em /cacar",
    },
    "yin": {
        "nome": "Piroxênio de Yin",
        "curto": "Yin",
        "emoji": "🌑",
        "apenas_bispo": False,
        "pedras": 4,
        "essencia": 1,
        "moedas": 240,
        "miasma_custo": 0,
        "bonus_escala": {"espirito": 3, "mana_max": 12},
        "efeito_combate": "+2 Mana regenerada por turno em /cacar",
    },
    "yang": {
        "nome": "Piroxênio de Yang",
        "curto": "Yang",
        "emoji": "☀️",
        "apenas_bispo": False,
        "pedras": 4,
        "essencia": 1,
        "moedas": 240,
        "miasma_custo": 0,
        "bonus_escala": {"ataque": 2, "defesa": 2, "estamina_max": 8},
        "efeito_combate": "+3 Estamina regenerada por turno em /cacar",
    },
    "miasma": {
        "nome": "Infusão de Miasma Profano",
        "curto": "Miasma",
        "emoji": "🩸",
        "apenas_bispo": True,
        "pedras": 4,
        "essencia": 1,
        "moedas": 240,
        "miasma_custo": 1,
        "bonus_escala": {"ataque": 3, "espirito": 3},
        "efeito_combate": "+5% Dano sombrio canalizado em /cacar",
    },
}

# Equipamentos exclusivos criados na Bigorna (registrados em loja.EQUIPAMENTOS com alinhamento="exclusivo_forja")
EQUIPAMENTOS_EXCLUSIVOS_FORJA = {
    "lamina_wolgarm": {
        "nome": "Lâmina de Presa de Wolgarm",
        "emoji": "🐺",
        "slot": "arma",
        "nivel_min": 5,
        "preco": 320,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"ataque": 7, "agilidade": 4},
        "descricao": "Forjada com presas afiadas de Arlam; rápida e letal em caçadas iniciais.",
    },
    "gibao_wolgarm": {
        "nome": "Gibão de Pelagem Lupina",
        "emoji": "🧥",
        "slot": "armadura",
        "nivel_min": 5,
        "preco": 310,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"hp_max": 42, "defesa": 5, "estamina_max": 10},
        "descricao": "Armadura leve costurada com couro tratado e pelagem densa de Mabesta.",
    },
    "claymore_real_forjada": {
        "nome": "Claymore Real de Kararagi",
        "emoji": "⚔️",
        "slot": "arma",
        "nivel_min": 15,
        "preco": 820,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"ataque": 15, "defesa": 6, "agilidade": 4},
        "descricao": "Espada longa de aço real temperada pelos mestres armeiros do Reino.",
    },
    "foice_profana_culto": {
        "nome": "Foice Profana de Miasma",
        "emoji": "🌑",
        "slot": "arma",
        "nivel_min": 15,
        "preco": 820,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"ataque": 16, "espirito": 8, "mana_max": 20},
        "descricao": "Lâmina ritual banhada em miasma nas forjas ocultas do Culto da Bruxa.",
    },
    "talisma_ferreiro": {
        "nome": "Talismã da Chama & Bigorna",
        "emoji": "🎐",
        "slot": "amuleto",
        "nivel_min": 16,
        "preco": 840,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"ataque": 7, "espirito": 7, "hp_max": 45, "estamina_max": 15},
        "descricao": "Amuleto metálico gravado com runas térmicas que ampliam vigor e foco.",
    },
    "cetro_quartzo_forjado": {
        "nome": "Báculo de Quartzo Puro",
        "emoji": "🔮",
        "slot": "arma",
        "nivel_min": 28,
        "preco": 1950,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"espirito": 24, "mana_max": 60, "agilidade": 7},
        "descricao": "Canalizador arcano esculpido nos cristais espirituais do Santuário.",
    },
    "couraca_quartzo_forjada": {
        "nome": "Couraça Prisma do Santuário",
        "emoji": "🛡️",
        "slot": "armadura",
        "nivel_min": 28,
        "preco": 1950,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"hp_max": 145, "defesa": 20, "espirito": 10},
        "descricao": "Placas minerais que refratam impactos físicos e estabilizam o Portão.",
    },
    "alabarda_comportas": {
        "nome": "Alabarda Hidrodinâmica de Pristella",
        "emoji": "🔱",
        "slot": "arma",
        "nivel_min": 48,
        "preco": 4100,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"ataque": 34, "espirito": 24, "agilidade": 14},
        "descricao": "Arma de haste forjada com escamas raras das profundezas de Pristella.",
    },
    "armadura_sagrada_dragao": {
        "nome": "Armadura Sagrada de Volcanica",
        "emoji": "👑",
        "slot": "armadura",
        "nivel_min": 50,
        "preco": 4400,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"hp_max": 270, "defesa": 34, "estamina_max": 30},
        "descricao": "Obra-prima defensiva abençoada para os guardiões juramentados de Lugunica.",
    },
    "manto_eclipse_profano": {
        "nome": "Vestimenta Abissal do Eclipse",
        "emoji": "🩸",
        "slot": "armadura",
        "nivel_min": 50,
        "preco": 4400,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"hp_max": 220, "defesa": 24, "espirito": 22, "mana_max": 55},
        "descricao": "Traje cerimonial tecido nas trevas para amplificar Autoridades e magias.",
    },
    "espada_astral_augria": {
        "nome": "Lâmina Astral das Dunas",
        "emoji": "🏜️",
        "slot": "arma",
        "nivel_min": 72,
        "preco": 9200,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {"ataque": 52, "espirito": 36, "agilidade": 22, "defesa": 18},
        "descricao": "Espada vítrea fundida com areia cristalina sob o calor extremo de Augria.",
    },
    "reliquia_forjada_pleiades": {
        "nome": "Núcleo Forjado de Pleiades",
        "emoji": "🌟",
        "slot": "amuleto",
        "nivel_min": 72,
        "preco": 9600,
        "pedras": 0,
        "alinhamento": "exclusivo_forja",
        "bonus": {
            "ataque": 36,
            "espirito": 40,
            "defesa": 25,
            "hp_max": 210,
            "mana_max": 95,
        },
        "descricao": "Artefato supremo digno dos conquistadores da Torre de Vigia de Pleiades.",
    },
}

RECEITAS_FORJA = {
    "alianca_piroxenio": {
        "tipo_saida": "consumivel",
        "item_id": "alianca_piroxenio",
        "nome": "Par de Alianças de Piroxênio",
        "emoji": "💍",
        "nivel_min": 1,
        "alinhamento": None,
        "moedas": 220,
        "materiais": {
            "pedra_magica": 2,
            "lingote_ferro": 2,
            "carvao_magico": 2,
        },
        "resumo": "Joia para pedir em casamento (/casar) com grande economia",
    },
    "lamina_wolgarm": {
        "tipo_saida": "equipamento",
        "item_id": "lamina_wolgarm",
        "alinhamento": None,
        "moedas": 140,
        "materiais": {
            "presa_wolgarm": 3,
            "lingote_ferro": 2,
            "carvao_magico": 1,
        },
    },
    "gibao_wolgarm": {
        "tipo_saida": "equipamento",
        "item_id": "gibao_wolgarm",
        "alinhamento": None,
        "moedas": 135,
        "materiais": {
            "presa_wolgarm": 3,
            "couro_tratado": 2,
            "carvao_magico": 1,
        },
    },
    "claymore_real_forjada": {
        "tipo_saida": "equipamento",
        "item_id": "claymore_real_forjada",
        "alinhamento": "cidadao",
        "moedas": 420,
        "materiais": {
            "minerio_real": 4,
            "lingote_ferro": 3,
            "pedra_magica": 2,
        },
    },
    "foice_profana_culto": {
        "tipo_saida": "equipamento",
        "item_id": "foice_profana_culto",
        "alinhamento": "bispo",
        "moedas": 420,
        "materiais": {
            "minerio_real": 4,
            "lingote_ferro": 2,
            "pedra_magico_alias": 0,
            "pedra_magica": 2,
            "carvao_magico": 2,
        },
    },
    "talisma_ferreiro": {
        "tipo_saida": "equipamento",
        "item_id": "talisma_ferreiro",
        "alinhamento": None,
        "moedas": 440,
        "materiais": {
            "minerio_real": 3,
            "carvao_magico": 2,
            "pedra_magica": 2,
        },
    },
    "cetro_quartzo_forjado": {
        "tipo_saida": "equipamento",
        "item_id": "cetro_quartzo_forjado",
        "alinhamento": None,
        "moedas": 1150,
        "materiais": {
            "quartzo_espiritual": 5,
            "carvao_magico": 3,
            "pedra_magica": 5,
            "essencia_forja": 1,
        },
    },
    "couraca_quartzo_forjada": {
        "tipo_saida": "equipamento",
        "item_id": "couraca_quartzo_forjada",
        "alinhamento": None,
        "moedas": 1150,
        "materiais": {
            "quartzo_espiritual": 5,
            "couro_tratado": 3,
            "pedra_magica": 5,
            "essencia_forja": 1,
        },
    },
    "alabarda_comportas": {
        "tipo_saida": "equipamento",
        "item_id": "alabarda_comportas",
        "alinhamento": None,
        "moedas": 2600,
        "materiais": {
            "escama_aquatica": 6,
            "lingote_ferro": 4,
            "pedra_magica": 8,
            "essencia_forja": 2,
        },
    },
    "armadura_sagrada_dragao": {
        "tipo_saida": "equipamento",
        "item_id": "armadura_sagrada_dragao",
        "alinhamento": "cidadao",
        "moedas": 2800,
        "materiais": {
            "escama_aquatica": 6,
            "couro_tratado": 4,
            "pedra_magica": 9,
            "essencia_forja": 2,
        },
    },
    "manto_eclipse_profano": {
        "tipo_saida": "equipamento",
        "item_id": "manto_eclipse_profano",
        "alinhamento": "bispo",
        "moedas": 2800,
        "materiais": {
            "escama_aquatica": 6,
            "couro_tratado": 4,
            "pedra_magica": 9,
            "essencia_forja": 2,
        },
    },
    "espada_astral_augria": {
        "tipo_saida": "equipamento",
        "item_id": "espada_astral_augria",
        "alinhamento": None,
        "moedas": 6200,
        "materiais": {
            "areia_cristalina": 8,
            "lingote_ferro": 6,
            "pedra_magica": 16,
            "essencia_forja": 4,
        },
    },
    "reliquia_forjada_pleiades": {
        "tipo_saida": "equipamento",
        "item_id": "reliquia_forjada_pleiades",
        "alinhamento": None,
        "moedas": 6500,
        "materiais": {
            "areia_cristalina": 8,
            "carvao_magico": 6,
            "pedra_magica": 18,
            "essencia_forja": 4,
        },
    },
}
# Limpa chave auxiliar
RECEITAS_FORJA["foice_profana_culto"]["materiais"].pop("pedra_magico_alias", None)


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


def obter_catalogo_equipamentos() -> Dict[str, dict]:
    mod_loja = sys.modules.get("loja")
    if mod_loja is not None and isinstance(
        getattr(mod_loja, "EQUIPAMENTOS", None), dict
    ):
        for k, v in EQUIPAMENTOS_EXCLUSIVOS_FORJA.items():
            if k not in mod_loja.EQUIPAMENTOS:
                mod_loja.EQUIPAMENTOS[k] = dict(v)
        return mod_loja.EQUIPAMENTOS
    return dict(EQUIPAMENTOS_EXCLUSIVOS_FORJA)


def formatar_bonus(bonus: Dict[str, int], curto: bool = False) -> str:
    partes = []
    for campo, emoji, rotulo in ORDEM_BONUS:
        val = int(bonus.get(campo, 0))
        if val != 0:
            sinal = "+" if val > 0 else ""
            if curto:
                partes.append(f"{sinal}{val} {rotulo.replace(' Máx', '')}")
            else:
                partes.append(f"{emoji} `{sinal}{val} {rotulo}`")
    return (" | ".join(partes)) if curto else (" • ".join(partes))


def sortear_qualidade_bigorna() -> str:
    chaves = list(QUALIDADES_BIGORNA.keys())
    pesos = [QUALIDADES_BIGORNA[k]["peso"] for k in chaves]
    return random.choices(chaves, weights=pesos, k=1)[0]


def nome_qualidade(qual_id: str, eh_bispo: bool = False) -> str:
    q = QUALIDADES_BIGORNA.get(qual_id, QUALIDADES_BIGORNA["comum"])
    return q["nome_bis"] if eh_bispo else q["nome_cid"]


def formatar_tag_aprimoramento(
    meta_eq: Optional[dict], eh_bispo: bool = False
) -> str:
    if not isinstance(meta_eq, dict):
        return ""
    partes = []
    ref = int(meta_eq.get("refino", 0))
    if ref > 0:
        partes.append(f"+{ref}")
    qual = meta_eq.get("qualidade", "comum")
    if qual in QUALIDADES_BIGORNA and qual != "comum":
        q_info = QUALIDADES_BIGORNA[qual]
        partes.append(f"{q_info['emoji']} {nome_qualidade(qual, eh_bispo)}")
    inf = meta_eq.get("infusao")
    if inf in INFUSOES_PIROXENIO:
        i_info = INFUSOES_PIROXENIO[inf]
        partes.append(f"{i_info['emoji']} {i_info['curto']}")
    return f" [{' • '.join(partes)}]" if partes else ""


def calcular_bonus_efetivo(
    eq_id: str,
    meta_eq: Optional[dict] = None,
    catalogo: Optional[Dict[str, dict]] = None,
) -> Dict[str, int]:
    cat = catalogo or obter_catalogo_equipamentos()
    info = cat.get(eq_id)
    if not info:
        return {}

    base = dict(info.get("bonus") or {})
    if not isinstance(meta_eq, dict):
        return base

    qual = meta_eq.get("qualidade", "comum")
    q_info = QUALIDADES_BIGORNA.get(qual, QUALIDADES_BIGORNA["comum"])
    ref = max(0, min(REFINO_MAXIMO, int(meta_eq.get("refino", 0))))
    inf = meta_eq.get("infusao")

    resultado: Dict[str, int] = {}
    for stat, val_base in base.items():
        if val_base <= 0:
            resultado[stat] = val_base
            continue
        # 1) Escala de Qualidade
        if qual != "comum":
            val_q = max(
                val_base + q_info["min_extra"],
                round(val_base * q_info["mult"]),
            )
        else:
            val_q = val_base

        # 2) Escala de Refino (+8% por nível, mín +1 por nível)
        if ref > 0:
            val_r = max(val_q + ref, round(val_q * (1.0 + ref * 0.08)))
        else:
            val_r = val_q

        resultado[stat] = val_r

    # 3) Bônus Elemental da Infusão de Piroxênio
    if inf in INFUSOES_PIROXENIO:
        escala_nv = 1 + (max(1, int(info.get("nivel_min", 1))) // 20)
        for stat_i, ganho_base in INFUSOES_PIROXENIO[inf]["bonus_escala"].items():
            resultado[stat_i] = resultado.get(stat_i, 0) + (ganho_base * escala_nv)

    return resultado


def calcular_novos_status_com_delta(
    jogador: dict, delta_bonus: Dict[str, int]
) -> dict:
    hp_max = max(20, int(jogador.get("hp_max", 100)) + delta_bonus.get("hp_max", 0))
    mana_max = max(
        10, int(jogador.get("mana_max", 50)) + delta_bonus.get("mana_max", 0)
    )
    est_max = max(
        20,
        int(jogador.get("estamina_max", 50)) + delta_bonus.get("estamina_max", 0),
    )

    atq = max(1, int(jogador.get("ataque", 10)) + delta_bonus.get("ataque", 0))
    defesa = max(1, int(jogador.get("defesa", 10)) + delta_bonus.get("defesa", 0))
    esp = max(1, int(jogador.get("espirito", 10)) + delta_bonus.get("espirito", 0))
    agi = max(1, int(jogador.get("agilidade", 10)) + delta_bonus.get("agilidade", 0))

    hp_atual = max(1, min(int(jogador.get("hp_atual", hp_max)), hp_max))
    mana_atual = max(0, min(int(jogador.get("mana_atual", mana_max)), mana_max))
    est_atual = max(0, min(int(jogador.get("estamina_atual", est_max)), est_max))

    return {
        "hp_max": hp_max,
        "hp_atual": hp_atual,
        "mana_max": mana_max,
        "mana_atual": mana_atual,
        "estamina_max": est_max,
        "estamina_atual": est_atual,
        "ataque": atq,
        "defesa": defesa,
        "espirito": esp,
        "agilidade": agi,
    }


async def garantir_dados_forja(db, jogador: dict) -> dict:
    sets = {}
    if not isinstance(jogador.get("inventario"), dict):
        sets["inventario"] = {
            "appa": 3,
            "agua_espiritual": 2,
            "biscoito_viajante": 2,
            "pedra_magica": 0,
        }
    if not isinstance(jogador.get("arsenal"), dict):
        sets["arsenal"] = {}
    if not isinstance(jogador.get("equipados"), dict):
        sets["equipados"] = {"arma": None, "armadura": None, "amuleto": None}
    if not isinstance(jogador.get("equip_snapshots"), dict):
        sets["equip_snapshots"] = {"arma": None, "armadura": None, "amuleto": None}
    if not isinstance(jogador.get("forja_meta"), dict):
        sets["forja_meta"] = {}

    if sets:
        await db.jogadores.update_one({"_id": jogador["_id"]}, {"$set": sets})
        jogador = {**jogador, **sets}
    return jogador


def listar_equipamentos_possuidos(jogador: dict) -> List[Tuple[str, bool, int]]:
    """Retorna lista de (eq_id, esta_equipado, qtd_mochila) sem duplicar IDs."""
    cat = obter_catalogo_equipamentos()
    equipados = jogador.get("equipados") or {}
    arsenal = jogador.get("arsenal") or {}
    vistos = set()
    saida: List[Tuple[str, bool, int]] = []

    for slot in ("arma", "armadura", "amuleto"):
        eq_id = equipados.get(slot)
        if eq_id and eq_id in cat and eq_id not in vistos:
            vistos.add(eq_id)
            saida.append((eq_id, True, int(arsenal.get(eq_id, 0))))

    for eq_id, qtd in arsenal.items():
        if int(qtd) > 0 and eq_id in cat and eq_id not in vistos:
            vistos.add(eq_id)
            saida.append((eq_id, False, int(qtd)))

    return saida


def contar_infusoes_ativas(jogador: dict) -> Dict[str, int]:
    equipados = jogador.get("equipados") or {}
    fmeta = jogador.get("forja_meta") or {}
    contagem: Dict[str, int] = {}
    for slot in ("arma", "armadura", "amuleto"):
        eq_id = equipados.get(slot)
        if eq_id and isinstance(fmeta.get(eq_id), dict):
            inf = fmeta[eq_id].get("infusao")
            if inf in INFUSOES_PIROXENIO:
                contagem[inf] = contagem.get(inf, 0) + 1
    return contagem


def formatar_custo_materiais(
    moedas: int, materiais: Dict[str, int], inv: Optional[dict] = None
) -> str:
    partes = []
    if moedas > 0:
        partes.append(f"`{moedas} 🪙`")
    for mat_id, qtd in materiais.items():
        if qtd <= 0:
            continue
        if mat_id == "pedra_magica":
            em, nm = "💎", "Pedra Mágica"
        else:
            m_info = MATERIAIS_FORJA.get(
                mat_id, {"emoji": "📦", "nome": mat_id}
            )
            em, nm = m_info["emoji"], m_info["nome"]
        if inv is not None:
            tenho = int(inv.get(mat_id, 0))
            ok = "✅" if tenho >= qtd else "❌"
            partes.append(f"{em} `{tenho}/{qtd}` {nm} {ok}")
        else:
            partes.append(f"{em} `{qtd}x {nm}`")
    return " • ".join(partes)


def calcular_retorno_desmonte(eq_id: str, meta_eq: Optional[dict]) -> Dict[str, int]:
    cat = obter_catalogo_equipamentos()
    info = cat.get(eq_id, {})
    preco = int(info.get("preco", 120))
    nv_min = int(info.get("nivel_min", 1))
    ref = int((meta_eq or {}).get("refino", 0))

    essencias = max(1, (nv_min // 14) + (1 if preco >= 1200 else 0) + ref)
    lingotes = 1 + (1 if info.get("slot") == "arma" and nv_min >= 15 else 0)
    couros = 1 if info.get("slot") == "armadura" else 0
    pedras = (1 if nv_min >= 25 else 0) + (ref // 2)

    ret = {"essencia_forja": essencias, "carvao_magico": 1}
    if lingotes > 0:
        ret["lingote_ferro"] = lingotes
    if couros > 0:
        ret["couro_tratado"] = couros
    if pedras > 0:
        ret["pedra_magica"] = pedras
    return ret


# =====================================================================
# EMBED DO PAINEL /FORJA (5 ABAS)
# =====================================================================


def filtrar_receitas_jogador(alinhamento: str) -> List[str]:
    saida = []
    for r_id, r in RECEITAS_FORJA.items():
        if r["alinhamento"] in (None, alinhamento):
            saida.append(r_id)
    return saida


def criar_embed_forja(
    jogador: dict,
    aba: str,
    selecionado: Optional[str] = None,
    infusao_escolhida: Optional[str] = None,
) -> discord.Embed:
    alin = jogador.get("alinhamento", "cidadao")
    eh_bispo = alin == "bispo"
    inv = jogador.get("inventario") or {}
    fmeta = jogador.get("forja_meta") or {}
    moedas = int(jogador.get("moedas", 0))
    pedras = int(inv.get("pedra_magica", 0))
    essencias = int(inv.get("essencia_forja", 0))
    nivel = int(jogador.get("nivel", 1))
    cat = obter_catalogo_equipamentos()

    titulo_oficina = (
        "🌑 Forja Profana de Miasma"
        if eh_bispo
        else "🔨 Grande Forja de Kararagi & Lugunica"
    )
    cor = 0x5B2C6F if eh_bispo else 0xD35400

    cabecalho = (
        f"🪙 **Moedas:** `{moedas}` • 💎 **Pedras:** `{pedras}` • "
        f"⚗️ **Essências:** `{essencias}` • 🏅 **Nível:** `{nivel}`\n"
        "──────────────────────────\n"
    )

    if aba == "forjar":
        titulo = f"{titulo_oficina} — 🔨 Criar na Bigorna"
        chaves = filtrar_receitas_jogador(alin)
        linhas = []
        for r_id in chaves:
            rec = RECEITAS_FORJA[r_id]
            sel = " 👈" if r_id == selecionado else ""
            if rec["tipo_saida"] == "consumivel":
                qtd_at = int(inv.get(r_id, 0))
                linhas.append(
                    f"{rec['emoji']} **{rec['nome']}** *(Na bolsa: `{qtd_at}`)*{sel}\n"
                    f"┗ {rec['resumo']} • Custo: {formatar_custo_materiais(rec['moedas'], rec['materiais'])}"
                )
            else:
                eq = cat[rec["item_id"]]
                tag_meta = formatar_tag_aprimoramento(fmeta.get(r_id), eh_bispo)
                nv_req = f"🔒 Nv.{eq['nivel_min']}" if nivel < eq["nivel_min"] else f"Nv.{eq['nivel_min']}+"
                linhas.append(
                    f"{eq['emoji']} **{eq['nome']}{tag_meta}** *({nv_req})*{sel}\n"
                    f"┗ {formatar_bonus(eq['bonus'], curto=True)} • {formatar_custo_materiais(rec['moedas'], rec['materiais'])}"
                )

        detalhe_sel = ""
        if selecionado and selecionado in RECEITAS_FORJA:
            rec_s = RECEITAS_FORJA[selecionado]
            detalhe_sel = (
                "\n\n📋 **Verificação da Receita Selecionada:**\n"
                + formatar_custo_materiais(rec_s["moedas"], rec_s["materiais"], inv=inv)
            )
        corpo = "\n\n".join(linhas) + detalhe_sel
        rodape = "Qualidades possíveis na batida: Comum (45%), Superior (32%), Obra-Prima (17%) e Dracônico/Abissal (6%)!"

    elif aba == "refinar":
        titulo = f"{titulo_oficina} — ⬆️ Refino Seguro (+1 a +5)"
        possuidos = listar_equipamentos_possuidos(jogador)
        if not possuidos:
            corpo = (
                "*Você ainda não possui nenhum equipamento equipado ou na mochila.*\n"
                "💡 Compre uma peça inicial em `/loja` ou crie uma na aba **🔨 Forjar**!"
            )
        else:
            linhas = []
            for eq_id, esta_eq, qtd_bag in possuidos[:12]:
                eq = cat[eq_id]
                meta_i = fmeta.get(eq_id) or {}
                ref_i = int(meta_i.get("refino", 0))
                calor_i = int(meta_i.get("calor", 0))
                bonus_ef = calcular_bonus_efetivo(eq_id, meta_i, cat)
                tag_m = formatar_tag_aprimoramento(meta_i, eh_bispo)
                onde = "✅ Equipado" if esta_eq else f"🎒 Mochila x{qtd_bag}"
                sel = " 👈" if eq_id == selecionado else ""
                txt_calor = f" • 🔥 Calor `+{calor_i}%`" if calor_i > 0 else ""
                linhas.append(
                    f"{eq['emoji']} **{eq['nome']}{tag_m}** *({onde}{txt_calor})*{sel}\n"
                    f"┗ Atual: {formatar_bonus(bonus_ef, curto=True)}"
                )
            corpo = "\n\n".join(linhas)

            if selecionado and selecionado in cat:
                meta_s = dict(fmeta.get(selecionado) or {})
                ref_at = int(meta_s.get("refino", 0))
                calor_at = int(meta_s.get("calor", 0))
                if ref_at >= REFINO_MAXIMO:
                    corpo += "\n\n🌟 **Este equipamento já atingiu o Refino Máximo (`+5`)!**"
                else:
                    alvo_nv = ref_at + 1
                    ch_b, c_moedas, c_ped, c_carv, c_ess = TABELA_REFINO[alvo_nv]
                    ch_tot = min(0.98, ch_b + (calor_at / 100.0))
                    prev_bonus = calcular_bonus_efetivo(
                        selecionado, {**meta_s, "refino": alvo_nv}, cat
                    )
                    mat_req = {"pedra_magica": c_ped, "carvao_magico": c_carv}
                    if c_ess > 0:
                        mat_req["essencia_forja"] = c_ess
                    corpo += (
                        f"\n\n🔨 **Próximo Nível (`+{alvo_nv}`) — Chance: `{round(ch_tot * 100)}%`** "
                        f"*(Base `{round(ch_b * 100)}%` + Calor `+{calor_at}%`)*\n"
                        f"• **Prévia `+{alvo_nv}`:** {formatar_bonus(prev_bonus, curto=True)}\n"
                        f"• **Custo:** {formatar_custo_materiais(c_moedas, mat_req, inv=inv)}\n"
                        "*🛡️ Refino Seguro: se falhar, o item NÃO quebra e acumula `+15%` de Calor da Bigorna!*"
                    )
        rodape = "Funciona em armas da Loja, Forja, Relíquias de Raid e Troféus do Coliseu!"

    elif aba == "infundir":
        titulo = f"{titulo_oficina} — 🔮 Infusão de Piroxênio"
        linhas_inf = []
        for inf_k, inf_d in INFUSOES_PIROXENIO.items():
            if inf_d["apenas_bispo"] and not eh_bispo:
                continue
            marc = " 👈" if inf_k == infusao_escolhida else ""
            custo_m = (
                f" + `{inf_d['miasma_custo']} Miasma`"
                if inf_d["miasma_custo"] > 0
                else ""
            )
            linhas_inf.append(
                f"{inf_d['emoji']} **{inf_d['nome']}** (`{inf_d['moedas']} 🪙` • `{inf_d['pedras']} 💎` • `{inf_d['essencia']} ⚗️`{custo_m}){marc}\n"
                f"┗ {inf_d['efeito_combate']}"
            )

        resumo_item = "\n\n👇 *Selecione o equipamento e o Piroxênio nos menus abaixo.*"
        if selecionado and selecionado in cat:
            eq_s = cat[selecionado]
            tag_s = formatar_tag_aprimoramento(fmeta.get(selecionado), eh_bispo)
            resumo_item = f"\n\n🎯 **Item Alvo:** {eq_s['emoji']} **{eq_s['nome']}{tag_s}**"
            if infusao_escolhida and infusao_escolhida in INFUSOES_PIROXENIO:
                meta_prev = {**(fmeta.get(selecionado) or {}), "infusao": infusao_escolhida}
                prev_b = calcular_bonus_efetivo(selecionado, meta_prev, cat)
                resumo_item += (
                    f"\n✨ **Prévia com {INFUSOES_PIROXENIO[infusao_escolhida]['nome']}:** "
                    f"{formatar_bonus(prev_b, curto=True)}"
                )

        corpo = "\n".join(linhas_inf) + resumo_item
        rodape = "Os efeitos passivos de combate acumulam pelas 3 peças equipadas (Arma, Armadura e Amuleto)."

    elif aba == "desmontar":
        titulo = f"{titulo_oficina} — ♻️ Desmontar & Extrair Essência"
        arsenal = jogador.get("arsenal") or {}
        desmontaveis = [
            (eq_id, int(qtd))
            for eq_id, qtd in arsenal.items()
            if int(qtd) > 0 and eq_id in cat
        ]
        if not desmontaveis:
            corpo = (
                "*Você não possui equipamentos reservas desequipados na mochila para desmontar.*\n\n"
                "🛡️ **Proteção Ativa:** Itens atualmente vestidos no seu corpo ficam ocultos aqui "
                "para evitar desmontes acidentais (use `/equipar` se quiser tirar uma peça antes)."
            )
        else:
            linhas_d = []
            for eq_id, qtd in desmontaveis[:15]:
                eq = cat[eq_id]
                ret = calcular_retorno_desmonte(eq_id, fmeta.get(eq_id))
                sel = " 👈" if eq_id == selecionado else ""
                linhas_d.append(
                    f"• {eq['emoji']} **{eq['nome']}** (`x{qtd}`){sel}\n"
                    f"  ┗ Extrai: {formatar_custo_materiais(0, ret)}"
                )
            corpo = (
                "Desmonte equipamentos antigos da mochila na bigorna para extrair **⚗️ Essência de Forja** e recuperar materiais:\n\n"
                + "\n".join(linhas_d)
            )
        rodape = "Essências de Forja são usadas em receitas avançadas, refinos +2..+5 e Infusões de Piroxênio."

    else:  # materiais
        titulo = f"{titulo_oficina} — 📦 Bolsa de Materiais & Insumos"
        linhas_m = [
            f"• 💎 **Pedra Mágica Bruta:** **`x{pedras}`** *(Caça / Raids / Loja)*"
        ]
        for mat_id, m_info in MATERIAIS_FORJA.items():
            qtd_m = int(inv.get(mat_id, 0))
            linhas_m.append(
                f"• {m_info['emoji']} **{m_info['nome']}:** **`x{qtd_m}`** *({m_info['origem']})*"
            )
        qtd_anel = int(inv.get("alianca_piroxenio", 0))
        linhas_m.append(
            f"\n💍 **Par de Alianças de Piroxênio:** **`x{qtd_anel}`** *(Para `/casar`)*"
        )
        corpo = "\n".join(linhas_m)
        rodape = "Use os botões abaixo para comprar pacotes rápidos de insumos básicos ou cace nas 5 regiões!"

    embed = discord.Embed(
        title=titulo,
        description=cabecalho + corpo,
        color=cor,
    )
    embed.set_footer(text=rodape)
    return embed


# =====================================================================
# COMPONENTES INTERATIVOS DO /FORJA
# =====================================================================


class ViewBaseAutorForja(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas o dono desta bigorna pode usar estes botões! Use `/forja`.",
                ephemeral=True,
            )
            return False
        return True


class MenuReceitaForja(discord.ui.Select):
    def __init__(self, view_f: "ViewForja"):
        self.view_f = view_f
        alin = view_f.jogador.get("alinhamento", "cidadao")
        cat = obter_catalogo_equipamentos()
        opcoes = []

        for r_id in filtrar_receitas_jogador(alin):
            rec = RECEITAS_FORJA[r_id]
            if rec["tipo_saida"] == "consumivel":
                lbl = rec["nome"]
                em = rec["emoji"]
                desc = f"Nv.1+ • {rec['moedas']} Moedas + Materiais • {rec['resumo']}"
            else:
                eq = cat[rec["item_id"]]
                lbl = f"{eq['nome']} (Nv.{eq['nivel_min']})"
                em = eq["emoji"]
                desc = f"{rec['moedas']} Moedas • {formatar_bonus(eq['bonus'], curto=True)}"
            opcoes.append(
                discord.SelectOption(
                    label=lbl[:100],
                    value=r_id,
                    emoji=em,
                    description=desc[:100],
                    default=(r_id == view_f.selecionado),
                )
            )

        super().__init__(
            placeholder="🔨 Escolha uma receita para forjar na bigorna...",
            min_values=1,
            max_values=1,
            options=opcoes[:25],
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_f.selecionado = self.values[0]
        self.view_f._montar_componentes()
        await interaction.response.edit_message(
            content=None,
            embed=criar_embed_forja(
                self.view_f.jogador, self.view_f.aba, self.view_f.selecionado
            ),
            view=self.view_f,
        )


class MenuEquipamentoForja(discord.ui.Select):
    def __init__(
        self,
        view_f: "ViewForja",
        apenas_mochila: bool = False,
        linha: int = 1,
    ):
        self.view_f = view_f
        cat = obter_catalogo_equipamentos()
        fmeta = view_f.jogador.get("forja_meta") or {}
        eh_bispo = view_f.jogador.get("alinhamento") == "bispo"
        opcoes = []

        if apenas_mochila:
            arsenal = view_f.jogador.get("arsenal") or {}
            lista_base = [
                (eq_id, False, int(qtd))
                for eq_id, qtd in arsenal.items()
                if int(qtd) > 0 and eq_id in cat
            ]
        else:
            lista_base = listar_equipamentos_possuidos(view_f.jogador)

        for eq_id, esta_eq, qtd_bag in lista_base[:25]:
            eq = cat[eq_id]
            tag = formatar_tag_aprimoramento(fmeta.get(eq_id), eh_bispo)
            onde = "[EQUIPADO]" if esta_eq else f"(x{qtd_bag})"
            lbl = f"{eq['nome']}{tag} {onde}"
            bonus_ef = calcular_bonus_efetivo(eq_id, fmeta.get(eq_id), cat)
            desc = formatar_bonus(bonus_ef, curto=True)
            opcoes.append(
                discord.SelectOption(
                    label=lbl[:100],
                    value=eq_id,
                    emoji=eq["emoji"],
                    description=desc[:100],
                    default=(eq_id == view_f.selecionado),
                )
            )

        super().__init__(
            placeholder="⚔️ Selecione o equipamento alvo...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=linha,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_f.selecionado = self.values[0]
        self.view_f._montar_componentes()
        await interaction.response.edit_message(
            content=None,
            embed=criar_embed_forja(
                self.view_f.jogador,
                self.view_f.aba,
                self.view_f.selecionado,
                self.view_f.infusao_escolhida,
            ),
            view=self.view_f,
        )


class MenuTipoInfusao(discord.ui.Select):
    def __init__(self, view_f: "ViewForja"):
        self.view_f = view_f
        eh_bispo = view_f.jogador.get("alinhamento") == "bispo"
        opcoes = []

        for inf_k, inf_d in INFUSOES_PIROXENIO.items():
            if inf_d["apenas_bispo"] and not eh_bispo:
                continue
            desc = f"{inf_d['moedas']} Moedas + {inf_d['pedras']} Pedras + {inf_d['essencia']} Essência • {inf_d['efeito_combate']}"
            opcoes.append(
                discord.SelectOption(
                    label=inf_d["nome"][:100],
                    value=inf_k,
                    emoji=inf_d["emoji"],
                    description=desc[:100],
                    default=(inf_k == view_f.infusao_escolhida),
                )
            )

        super().__init__(
            placeholder="🔮 Escolha o elemento do Piroxênio para infundir...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=2,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_f.infusao_escolhida = self.values[0]
        self.view_f._montar_componentes()
        await interaction.response.edit_message(
            content=None,
            embed=criar_embed_forja(
                self.view_f.jogador,
                self.view_f.aba,
                self.view_f.selecionado,
                self.view_f.infusao_escolhida,
            ),
            view=self.view_f,
        )


class ViewForja(ViewBaseAutorForja):
    def __init__(
        self, autor_id: int, jogador: dict, aba_inicial: str = "forjar"
    ):
        super().__init__(autor_id)
        self.jogador = jogador
        self.aba = aba_inicial
        self.selecionado: Optional[str] = None
        self.infusao_escolhida: Optional[str] = None
        self._trava = asyncio.Lock()
        self._montar_componentes()

    def _tem_materiais(self, moedas_custo: int, mat_req: Dict[str, int]) -> bool:
        if int(self.jogador.get("moedas", 0)) < moedas_custo:
            return False
        inv = self.jogador.get("inventario") or {}
        for k, q in mat_req.items():
            if int(inv.get(k, 0)) < q:
                return False
        return True

    def _montar_componentes(self):
        self.clear_items()
        cat = obter_catalogo_equipamentos()

        abas = [
            ("forjar", "Forjar", "🔨"),
            ("refinar", "Refinar", "⬆️"),
            ("infundir", "Infundir", "🔮"),
            ("desmontar", "Desmontar", "♻️"),
            ("materiais", "Materiais", "📦"),
        ]
        for ch, rot, em in abas:
            btn = discord.ui.Button(
                label=rot,
                emoji=em,
                style=(
                    discord.ButtonStyle.primary
                    if self.aba == ch
                    else discord.ButtonStyle.secondary
                ),
                row=0,
            )
            btn.callback = self._cb_aba(ch)
            self.add_item(btn)

        if self.aba == "forjar":
            self.add_item(MenuReceitaForja(self))
            rec = RECEITAS_FORJA.get(self.selecionado or "")
            pode_forjar = bool(
                rec and self._tem_materiais(rec["moedas"], rec["materiais"])
            )

            btn_f = discord.ui.Button(
                label="Forjar p/ Mochila",
                emoji="🔨",
                style=discord.ButtonStyle.primary,
                disabled=(not pode_forjar),
                row=2,
            )
            btn_f.callback = self.forjar_mochila
            self.add_item(btn_f)

            eh_eq = bool(rec and rec["tipo_saida"] == "equipamento")
            nv_ok = bool(
                eh_eq
                and int(self.jogador.get("nivel", 1))
                >= int(cat[rec["item_id"]]["nivel_min"])
            )
            btn_fe = discord.ui.Button(
                label="Forjar e Equipar",
                emoji="⚡",
                style=discord.ButtonStyle.success,
                disabled=(not (pode_forjar and eh_eq and nv_ok)),
                row=2,
            )
            btn_fe.callback = self.forjar_e_equipar
            self.add_item(btn_fe)

        elif self.aba == "refinar":
            possuidos = listar_equipamentos_possuidos(self.jogador)
            if possuidos:
                if not self.selecionado or not any(
                    x[0] == self.selecionado for x in possuidos
                ):
                    self.selecionado = possuidos[0][0]
                self.add_item(
                    MenuEquipamentoForja(self, apenas_mochila=False, linha=1)
                )

                meta_s = (self.jogador.get("forja_meta") or {}).get(
                    self.selecionado or ""
                ) or {}
                ref_at = int(meta_s.get("refino", 0))
                pode_ref = False
                rot_ref = "Refino Máximo (+5)"
                if ref_at < REFINO_MAXIMO:
                    alvo_nv = ref_at + 1
                    _, cm, cp, cc, ce = TABELA_REFINO[alvo_nv]
                    reqs = {"pedra_magica": cp, "carvao_magico": cc}
                    if ce > 0:
                        reqs["essencia_forja"] = ce
                    pode_ref = self._tem_materiais(cm, reqs)
                    rot_ref = f"Bater na Bigorna (+{alvo_nv})"

                btn_r = discord.ui.Button(
                    label=rot_ref,
                    emoji="⬆️",
                    style=discord.ButtonStyle.success,
                    disabled=(not pode_ref),
                    row=2,
                )
                btn_r.callback = self.executar_refino
                self.add_item(btn_r)

        elif self.aba == "infundir":
            possuidos = listar_equipamentos_possuidos(self.jogador)
            if possuidos:
                if not self.selecionado or not any(
                    x[0] == self.selecionado for x in possuidos
                ):
                    self.selecionado = possuidos[0][0]
                self.add_item(
                    MenuEquipamentoForja(self, apenas_mochila=False, linha=1)
                )
                self.add_item(MenuTipoInfusao(self))

                inf_d = INFUSOES_PIROXENIO.get(self.infusao_escolhida or "")
                pode_inf = False
                if inf_d:
                    reqs_i = {
                        "pedra_magica": inf_d["pedras"],
                        "essencia_forja": inf_d["essencia"],
                    }
                    miasma_ok = (
                        int(self.jogador.get("miasma", 0)) >= inf_d["miasma_custo"]
                    )
                    pode_inf = miasma_ok and self._tem_materiais(
                        inf_d["moedas"], reqs_i
                    )

                btn_i = discord.ui.Button(
                    label="Infundir Piroxênio",
                    emoji="🔮",
                    style=discord.ButtonStyle.success,
                    disabled=(not pode_inf),
                    row=3,
                )
                btn_i.callback = self.executar_infusao
                self.add_item(btn_i)

        elif self.aba == "desmontar":
            arsenal = self.jogador.get("arsenal") or {}
            tem_bag = any(
                int(qtd) > 0 and eq_id in cat for eq_id, qtd in arsenal.items()
            )
            if tem_bag:
                self.add_item(
                    MenuEquipamentoForja(self, apenas_mochila=True, linha=1)
                )
                sel_ok = bool(
                    self.selecionado
                    and int(arsenal.get(self.selecionado, 0)) > 0
                )
                btn_d = discord.ui.Button(
                    label="Desmontar 1x Unidade",
                    emoji="♻️",
                    style=discord.ButtonStyle.danger,
                    disabled=(not sel_ok),
                    row=2,
                )
                btn_d.callback = self.executar_desmonte
                self.add_item(btn_d)

        else:  # materiais (compra rápida de insumos básicos)
            moedas = int(self.jogador.get("moedas", 0))
            pacotes = [
                ("carvao_magico", "3x Carvão (105 🪙)", "🔥", 3, 105),
                ("couro_tratado", "3x Couro (135 🪙)", "🧥", 3, 135),
                ("lingote_ferro", "3x Lingote (180 🪙)", "🧱", 3, 180),
            ]
            for mat_id, rot, em, qtd_p, custo_p in pacotes:
                btn_m = discord.ui.Button(
                    label=rot,
                    emoji=em,
                    style=discord.ButtonStyle.success,
                    disabled=(moedas < custo_p),
                    row=1,
                )
                btn_m.callback = self._cb_compra_insumo(mat_id, qtd_p, custo_p)
                self.add_item(btn_m)

    def _cb_aba(self, nova_aba: str):
        async def _trocar(interaction: discord.Interaction):
            self.aba = nova_aba
            self.selecionado = None
            self.infusao_escolhida = None
            self._montar_componentes()
            await interaction.response.edit_message(
                content=None,
                embed=criar_embed_forja(self.jogador, self.aba),
                view=self,
            )

        return _trocar

    def _cb_compra_insumo(self, mat_id: str, qtd: int, custo: int):
        async def _comprar(interaction: discord.Interaction):
            if self._trava.locked():
                await interaction.response.defer()
                return
            async with self._trava:
                if verificar_em_combate(interaction.user.id):
                    await interaction.response.send_message(
                        "⚔️ Termine sua batalha antes de negociar insumos!",
                        ephemeral=True,
                    )
                    return
                db = obter_db()
                if db is None:
                    return
                await interaction.response.defer()

                # Respeita reembolso de 8% do Acampamento de Anastasia
                atual = await db.jogadores.find_one({"_id": self.autor_id})
                if not atual or int(atual.get("moedas", 0)) < custo:
                    await interaction.followup.send(
                        "🪙 Moedas insuficientes!", ephemeral=True
                    )
                    return

                reembolso = (
                    max(1, round(custo * 0.08))
                    if atual.get("alinhamento") != "bispo"
                    and atual.get("acampamento") == "anastasia"
                    else 0
                )
                custo_liq = custo - reembolso

                res = await db.jogadores.update_one(
                    {"_id": self.autor_id, "moedas": {"$gte": custo}},
                    {
                        "$inc": {
                            "moedas": -custo_liq,
                            f"inventario.{mat_id}": qtd,
                        }
                    },
                )
                ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
                self.jogador = await garantir_dados_forja(db, ficha_nova)
                self._montar_componentes()

                m_info = MATERIAIS_FORJA[mat_id]
                extra_ana = f" *(💰 Hoshin `+{reembolso} 🪙`)*" if reembolso > 0 else ""
                msg = (
                    f"📦 Adquirido: **`+{qtd}x` {m_info['emoji']} {m_info['nome']}**!{extra_ana}"
                    if res.modified_count > 0
                    else "⚠️ Saldo insuficiente."
                )
                await interaction.edit_original_response(
                    content=msg,
                    embed=criar_embed_forja(self.jogador, self.aba),
                    view=self,
                )

        return _comprar

    async def forjar_mochila(self, interaction: discord.Interaction):
        await self._executar_forja(interaction, equipar_agora=False)

    async def forjar_e_equipar(self, interaction: discord.Interaction):
        await self._executar_forja(interaction, equipar_agora=True)

    async def _executar_forja(
        self, interaction: discord.Interaction, equipar_agora: bool
    ):
        if not self.selecionado or self.selecionado not in RECEITAS_FORJA:
            await interaction.response.defer()
            return
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de usar a bigorna!",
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
            atual = await garantir_dados_forja(db, atual)

            rec = RECEITAS_FORJA[self.selecionado]
            if rec["alinhamento"] and atual.get("alinhamento") != rec["alinhamento"]:
                await interaction.followup.send(
                    "⚠️ Esta receita pertence a outro Caminho!", ephemeral=True
                )
                return

            cat = obter_catalogo_equipamentos()
            if rec["tipo_saida"] == "equipamento" and equipar_agora:
                nv_req = int(cat[rec["item_id"]]["nivel_min"])
                if int(atual.get("nivel", 1)) < nv_req:
                    await interaction.followup.send(
                        f"🔒 Você precisa alcançar o **Nível {nv_req}** para equipar esta peça!",
                        ephemeral=True,
                    )
                    return

            filtro = {"_id": self.autor_id, "moedas": {"$gte": rec["moedas"]}}
            for mat_k, mat_q in rec["materiais"].items():
                if mat_q > 0:
                    filtro[f"inventario.{mat_k}"] = {"$gte": mat_q}

            # Caso 1: Par de Alianças de Piroxênio (Consumível Social)
            if rec["tipo_saida"] == "consumivel":
                inc_doc = {
                    "moedas": -rec["moedas"],
                    f"inventario.{rec['item_id']}": 1,
                }
                for mat_k, mat_q in rec["materiais"].items():
                    if mat_q > 0:
                        inc_doc[f"inventario.{mat_k}"] = -mat_q

                res = await db.jogadores.update_one(filtro, {"$inc": inc_doc})
                if res.modified_count == 0:
                    await interaction.followup.send(
                        "⚠️ Materiais ou Moedas insuficientes para concluir a forja!",
                        ephemeral=True,
                    )
                    return

                ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
                self.jogador = await garantir_dados_forja(db, ficha_nova)
                self._montar_componentes()
                await interaction.edit_original_response(
                    content="💍 **Forjado com perfeição!** Você criou **`1x Par de Alianças de Piroxênio`** *(use `/casar @parceiro`)*!",
                    embed=criar_embed_forja(
                        self.jogador, self.aba, self.selecionado
                    ),
                    view=self,
                )
                return

            # Caso 2: Equipamento com Sorteio de Qualidade na Bigorna
            eq_id = rec["item_id"]
            eq = cat[eq_id]
            slot = eq["slot"]
            eh_bispo = atual.get("alinhamento") == "bispo"

            qual_sorteada = sortear_qualidade_bigorna()
            fmeta = dict(atual.get("forja_meta") or {})
            meta_antiga = dict(fmeta.get(eq_id) or {})
            qual_antiga = meta_antiga.get("qualidade", "comum")

            # Mantém sempre a MAIOR qualidade alcançada naquele ID (preservando refinos/infusões!)
            ordem_nova = QUALIDADES_BIGORNA[qual_sorteada]["ordem"]
            ordem_ant = QUALIDADES_BIGORNA.get(
                qual_antiga, QUALIDADES_BIGORNA["comum"]
            )["ordem"]
            qual_final = qual_sorteada if ordem_nova >= ordem_ant else qual_antiga

            nova_meta = {
                "qualidade": qual_final,
                "refino": int(meta_antiga.get("refino", 0)),
                "infusao": meta_antiga.get("infusao"),
                "calor": int(meta_antiga.get("calor", 0)),
            }
            fmeta[eq_id] = nova_meta
            bonus_novo = calcular_bonus_efetivo(eq_id, nova_meta, cat)

            inv_novo = dict(atual.get("inventario") or {})
            for mat_k, mat_q in rec["materiais"].items():
                if mat_q > 0:
                    inv_novo[mat_k] = max(0, int(inv_novo.get(mat_k, 0)) - mat_q)

            arsenal = dict(atual.get("arsenal") or {})
            equipados = dict(atual.get("equipados") or {})
            snapshots = dict(atual.get("equip_snapshots") or {})
            moedas_rest = int(atual.get("moedas", 0)) - rec["moedas"]

            set_doc = {
                "moedas": moedas_rest,
                "inventario": inv_novo,
                "forja_meta": fmeta,
            }

            if equipados.get(slot) == eq_id:
                # Já estava com uma cópia equipada: guarda a nova cópia na mochila E já atualiza o status se subiu qualidade!
                arsenal[eq_id] = int(arsenal.get(eq_id, 0)) + 1
                snap_at = (snapshots.get(slot) or {}).get("bonus") or eq["bonus"]
                delta = {
                    k: bonus_novo.get(k, 0) - int(snap_at.get(k, 0))
                    for k in set(snap_at) | set(bonus_novo)
                }
                set_doc.update(calcular_novos_status_com_delta(atual, delta))
                snapshots[slot] = {"id": eq_id, "bonus": bonus_novo}
                set_doc["arsenal"] = arsenal
                set_doc["equip_snapshots"] = snapshots
            elif equipar_agora:
                antigo_id = equipados.get(slot)
                bonus_ant = {}
                if antigo_id:
                    arsenal[antigo_id] = int(arsenal.get(antigo_id, 0)) + 1
                    snap_old = snapshots.get(slot)
                    if isinstance(snap_old, dict) and isinstance(
                        snap_old.get("bonus"), dict
                    ):
                        bonus_ant = snap_old["bonus"]
                    elif antigo_id in cat:
                        bonus_ant = calcular_bonus_efetivo(
                            antigo_id, fmeta.get(antigo_id), cat
                        )

                delta = {
                    k: bonus_novo.get(k, 0) - int(bonus_ant.get(k, 0))
                    for k in set(bonus_ant) | set(bonus_novo)
                }
                set_doc.update(calcular_novos_status_com_delta(atual, delta))
                equipados[slot] = eq_id
                snapshots[slot] = {"id": eq_id, "bonus": bonus_novo}
                set_doc["arsenal"] = arsenal
                set_doc["equipados"] = equipados
                set_doc["equip_snapshots"] = snapshots
            else:
                arsenal[eq_id] = int(arsenal.get(eq_id, 0)) + 1
                set_doc["arsenal"] = arsenal

            res = await db.jogadores.update_one(filtro, {"$set": set_doc})
            if res.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Materiais ou Moedas insuficientes para forjar!",
                    ephemeral=True,
                )
                return

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_forja(db, ficha_nova)
            self._montar_componentes()

            q_obj = QUALIDADES_BIGORNA[qual_sorteada]
            nm_q = nome_qualidade(qual_sorteada, eh_bispo)
            onde_foi = (
                "e **equipado imediatamente**"
                if (equipar_agora or equipados.get(slot) == eq_id)
                else "e guardado na sua mochila"
            )
            await interaction.edit_original_response(
                content=(
                    f"🔨 **Bigorna ressoou!** {eq['emoji']} **{eq['nome']}** foi forjado com qualidade "
                    f"**{q_obj['emoji']} {nm_q}** ({formatar_bonus(bonus_novo, curto=True)}) {onde_foi}!"
                ),
                embed=criar_embed_forja(self.jogador, self.aba, self.selecionado),
                view=self,
            )

    async def executar_refino(self, interaction: discord.Interaction):
        if not self.selecionado or self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de refinar equipamentos!",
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
            atual = await garantir_dados_forja(db, atual)

            cat = obter_catalogo_equipamentos()
            eq_id = self.selecionado
            if eq_id not in cat:
                return
            possuidos_ids = {x[0] for x in listar_equipamentos_possuidos(atual)}
            if eq_id not in possuidos_ids:
                await interaction.followup.send(
                    "⚠️ Você não possui mais este equipamento!", ephemeral=True
                )
                return

            fmeta = dict(atual.get("forja_meta") or {})
            meta_at = dict(
                fmeta.get(eq_id)
                or {"qualidade": "comum", "refino": 0, "infusao": None, "calor": 0}
            )
            ref_at = int(meta_at.get("refino", 0))
            if ref_at >= REFINO_MAXIMO:
                return

            alvo_nv = ref_at + 1
            ch_b, cm, cp, cc, ce = TABELA_REFINO[alvo_nv]
            filtro = {
                "_id": self.autor_id,
                "moedas": {"$gte": cm},
                "inventario.pedra_magica": {"$gte": cp},
                "inventario.carvao_magico": {"$gte": cc},
            }
            if ce > 0:
                filtro["inventario.essencia_forja"] = {"$gte": ce}

            calor_at = int(meta_at.get("calor", 0))
            chance_final = min(0.98, ch_b + (calor_at / 100.0))
            sucesso = random.random() < chance_final

            inv_novo = dict(atual.get("inventario") or {})
            inv_novo["pedra_magica"] = max(0, int(inv_novo.get("pedra_magica", 0)) - cp)
            inv_novo["carvao_magico"] = max(0, int(inv_novo.get("carvao_magico", 0)) - cc)
            if ce > 0:
                inv_novo["essencia_forja"] = max(
                    0, int(inv_novo.get("essencia_forja", 0)) - ce
                )

            if sucesso:
                meta_at["refino"] = alvo_nv
                meta_at["calor"] = 0
            else:
                meta_at["calor"] = min(60, calor_at + 15)

            fmeta[eq_id] = meta_at
            set_doc = {
                "moedas": int(atual.get("moedas", 0)) - cm,
                "inventario": inv_novo,
                "forja_meta": fmeta,
            }

            # Se a peça refinada estiver equipada agora, atualiza os status imediatamente!
            eq = cat[eq_id]
            slot = eq["slot"]
            equipados = atual.get("equipados") or {}
            snapshots = dict(atual.get("equip_snapshots") or {})
            bonus_novo = calcular_bonus_efetivo(eq_id, meta_at, cat)

            if sucesso and equipados.get(slot) == eq_id:
                snap_ant = (snapshots.get(slot) or {}).get("bonus") or eq["bonus"]
                delta = {
                    k: bonus_novo.get(k, 0) - int(snap_ant.get(k, 0))
                    for k in set(snap_ant) | set(bonus_novo)
                }
                set_doc.update(calcular_novos_status_com_delta(atual, delta))
                snapshots[slot] = {"id": eq_id, "bonus": bonus_novo}
                set_doc["equip_snapshots"] = snapshots

            res = await db.jogadores.update_one(filtro, {"$set": set_doc})
            if res.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Recursos insuficientes para refinar!", ephemeral=True
                )
                return

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_forja(db, ficha_nova)
            self._montar_componentes()

            if sucesso:
                msg = (
                    f"⬆️ **SUCESSO NA BIGORNA!** {eq['emoji']} **{eq['nome']}** subiu para **`+{alvo_nv}`** "
                    f"({formatar_bonus(bonus_novo, curto=True)})!"
                )
            else:
                msg = (
                    f"🔥 **A têmpera resistiu...** {eq['emoji']} **{eq['nome']}** permaneceu intacto em `+{ref_at}` "
                    f"e acumulou **Calor da Bigorna `+{meta_at['calor']}%`** para a próxima tentativa!"
                )

            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_forja(self.jogador, self.aba, self.selecionado),
                view=self,
            )

    async def executar_infusao(self, interaction: discord.Interaction):
        if (
            not self.selecionado
            or not self.infusao_escolhida
            or self._trava.locked()
        ):
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua luta antes de infundir Piroxênio!",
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
            atual = await garantir_dados_forja(db, atual)

            cat = obter_catalogo_equipamentos()
            eq_id = self.selecionado
            inf_k = self.infusao_escolhida
            if eq_id not in cat or inf_k not in INFUSOES_PIROXENIO:
                return

            inf_d = INFUSOES_PIROXENIO[inf_k]
            if inf_d["apenas_bispo"] and atual.get("alinhamento") != "bispo":
                await interaction.followup.send(
                    "🌑 Apenas Bispos do Pecado podem infundir Miasma Profano!",
                    ephemeral=True,
                )
                return

            possuidos_ids = {x[0] for x in listar_equipamentos_possuidos(atual)}
            if eq_id not in possuidos_ids:
                return

            filtro = {
                "_id": self.autor_id,
                "moedas": {"$gte": inf_d["moedas"]},
                "inventario.pedra_magica": {"$gte": inf_d["pedras"]},
                "inventario.essencia_forja": {"$gte": inf_d["essencia"]},
            }
            if inf_d["miasma_custo"] > 0:
                filtro["miasma"] = {"$gte": inf_d["miasma_custo"]}

            inv_novo = dict(atual.get("inventario") or {})
            inv_novo["pedra_magica"] = max(
                0, int(inv_novo.get("pedra_magica", 0)) - inf_d["pedras"]
            )
            inv_novo["essencia_forja"] = max(
                0, int(inv_novo.get("essencia_forja", 0)) - inf_d["essencia"]
            )

            fmeta = dict(atual.get("forja_meta") or {})
            meta_at = dict(
                fmeta.get(eq_id)
                or {"qualidade": "comum", "refino": 0, "infusao": None, "calor": 0}
            )
            meta_at["infusao"] = inf_k
            fmeta[eq_id] = meta_at

            bonus_novo = calcular_bonus_efetivo(eq_id, meta_at, cat)
            set_doc = {
                "moedas": int(atual.get("moedas", 0)) - inf_d["moedas"],
                "inventario": inv_novo,
                "forja_meta": fmeta,
            }
            if inf_d["miasma_custo"] > 0:
                set_doc["miasma"] = max(
                    0, int(atual.get("miasma", 0)) - inf_d["miasma_custo"]
                )

            eq = cat[eq_id]
            slot = eq["slot"]
            equipados = atual.get("equipados") or {}
            snapshots = dict(atual.get("equip_snapshots") or {})
            if equipados.get(slot) == eq_id:
                snap_ant = (snapshots.get(slot) or {}).get("bonus") or eq["bonus"]
                delta = {
                    k: bonus_novo.get(k, 0) - int(snap_ant.get(k, 0))
                    for k in set(snap_ant) | set(bonus_novo)
                }
                set_doc.update(calcular_novos_status_com_delta(atual, delta))
                snapshots[slot] = {"id": eq_id, "bonus": bonus_novo}
                set_doc["equip_snapshots"] = snapshots

            res = await db.jogadores.update_one(filtro, {"$set": set_doc})
            if res.modified_count == 0:
                await interaction.followup.send(
                    "⚠️ Recursos insuficientes para realizar esta infusão!",
                    ephemeral=True,
                )
                return

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_forja(db, ficha_nova)
            self._montar_componentes()

            await interaction.edit_original_response(
                content=(
                    f"🔮 **Infusão concluída!** {eq['emoji']} **{eq['nome']}** agora ressoa com "
                    f"**{inf_d['emoji']} {inf_d['nome']}** ({formatar_bonus(bonus_novo, curto=True)})!"
                ),
                embed=criar_embed_forja(
                    self.jogador,
                    self.aba,
                    self.selecionado,
                    self.infusao_escolhida,
                ),
                view=self,
            )

    async def executar_desmonte(self, interaction: discord.Interaction):
        if not self.selecionado or self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de desmontar itens!",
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
            atual = await garantir_dados_forja(db, atual)

            eq_id = self.selecionado
            cat = obter_catalogo_equipamentos()
            arsenal = dict(atual.get("arsenal") or {})
            if eq_id not in cat or int(arsenal.get(eq_id, 0)) <= 0:
                await interaction.followup.send(
                    "⚠️ Este equipamento não está mais na mochila!",
                    ephemeral=True,
                )
                return

            fmeta = dict(atual.get("forja_meta") or {})
            retorno = calcular_retorno_desmonte(eq_id, fmeta.get(eq_id))

            inc_doc: Dict[str, int] = {f"arsenal.{eq_id}": -1}
            for mat_k, mat_q in retorno.items():
                inc_doc[f"inventario.{mat_k}"] = mat_q

            res = await db.jogadores.update_one(
                {"_id": self.autor_id, f"arsenal.{eq_id}": {"$gte": 1}},
                {"$inc": inc_doc},
            )
            if res.modified_count == 0:
                return

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            # Limpa chave zerada do arsenal
            ars_n = dict(ficha_nova.get("arsenal") or {})
            if int(ars_n.get(eq_id, 0)) <= 0:
                ars_n.pop(eq_id, None)
                await db.jogadores.update_one(
                    {"_id": self.autor_id}, {"$set": {"arsenal": ars_n}}
                )
                ficha_nova["arsenal"] = ars_n
                self.selecionado = None

            self.jogador = await garantir_dados_forja(db, ficha_nova)
            self._montar_componentes()

            eq = cat[eq_id]
            await interaction.edit_original_response(
                content=(
                    f"♻️ Você desmontou {eq['emoji']} **{eq['nome']}** e extraiu: "
                    f"{formatar_custo_materiais(0, retorno)}!"
                ),
                embed=criar_embed_forja(self.jogador, self.aba, self.selecionado),
                view=self,
            )


# =====================================================================
# HOOKS DINÂMICOS EM LOJA.PY, COMBATE.PY E PERFIL.PY
# =====================================================================


class _InteractionProxyForja:
    def __init__(self, real_interaction: discord.Interaction, interceptor):
        self._real = real_interaction
        self._interceptor = interceptor

    def __getattr__(self, name: str):
        return getattr(self._real, name)

    async def edit_original_response(self, **kwargs):
        await self._interceptor(self._real, kwargs)


def _sincronizar_texto_equipamentos_embed(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    """Atualiza a exibição de Equipamentos no /perfil e /inventario com tags [+Refino • Qualidade • Infusão]."""
    try:
        cat = obter_catalogo_equipamentos()
        equipados = jogador.get("equipados") or {}
        snapshots = jogador.get("equip_snapshots") or {}
        fmeta = jogador.get("forja_meta") or {}
        eh_bispo = jogador.get("alinhamento") == "bispo"

        for idx, f in enumerate(embed.fields):
            nm_campo = getattr(f, "name", "")
            if nm_campo == "🗡️ Equipamentos Ativos":
                linhas = []
                tem_algo = False
                for slot in ("arma", "armadura", "amuleto"):
                    em_s, nome_s = SLOTS_NOMES[slot]
                    eq_id = equipados.get(slot)
                    if eq_id and eq_id in cat:
                        tem_algo = True
                        info = cat[eq_id]
                        tag = formatar_tag_aprimoramento(fmeta.get(eq_id), eh_bispo)
                        snap_b = (snapshots.get(slot) or {}).get("bonus") or calcular_bonus_efetivo(
                            eq_id, fmeta.get(eq_id), cat
                        )
                        linhas.append(
                            f"{em_s} **{nome_s}:** {info['emoji']} {info['nome']}{tag} *({formatar_bonus(snap_b, curto=True)})*"
                        )
                    else:
                        linhas.append(f"{em_s} **{nome_s}:** *Vazio*")
                if not tem_algo:
                    linhas.append("💡 *Visite `/loja`, `/forja` e `/equipar`!*")
                embed.set_field_at(
                    idx, name=nm_campo, value="\n".join(linhas)[:1024], inline=f.inline
                )

            elif nm_campo == "⚔️ Equipamentos no Corpo":
                linhas_eq = []
                soma_b: Dict[str, int] = {}
                for slot in ("arma", "armadura", "amuleto"):
                    em_s, nome_s = SLOTS_NOMES[slot]
                    eq_id = equipados.get(slot)
                    if eq_id and eq_id in cat:
                        info = cat[eq_id]
                        tag = formatar_tag_aprimoramento(fmeta.get(eq_id), eh_bispo)
                        snap_b = (snapshots.get(slot) or {}).get("bonus") or calcular_bonus_efetivo(
                            eq_id, fmeta.get(eq_id), cat
                        )
                        for bk, bv in snap_b.items():
                            soma_b[bk] = soma_b.get(bk, 0) + int(bv)
                        linhas_eq.append(
                            f"{em_s} **{nome_s}:** {info['emoji']} **{info['nome']}{tag}**\n"
                            f"┗ {formatar_bonus(snap_b)}"
                        )
                    else:
                        linhas_eq.append(f"{em_s} **{nome_s}:** *Nenhum item equipado*")
                if soma_b:
                    linhas_eq.append(
                        f"\n✨ **Soma dos Bônus:** {formatar_bonus(soma_b, curto=True)}"
                    )
                embed.set_field_at(
                    idx,
                    name=nm_campo,
                    value="\n".join(linhas_eq)[:1024],
                    inline=f.inline,
                )
    except Exception:
        pass
    return embed


def _instalar_hook_loja_forja():
    mod_loja = sys.modules.get("loja")
    if mod_loja is None:
        return

    # 1. Registra equipamentos forjados e insumos compráveis + Par de Alianças
    obter_catalogo_equipamentos()
    cons = getattr(mod_loja, "CONSUMIVEIS", None)
    if isinstance(cons, dict):
        for k, v in ITENS_LOJA_FORJA_E_CASAMENTO.items():
            if k not in cons:
                cons[k] = dict(v)

    # 2. Enriquecer criar_embed_inventario com tags de refino + materiais regionais
    fn_emb_inv = getattr(mod_loja, "criar_embed_inventario", None)
    if fn_emb_inv is not None and not getattr(fn_emb_inv, "_hook_forja", False):
        def _embed_inv_com_forja(
            jogador: dict,
            usuario: discord.abc.User,
            aba: str = "usar",
            selecionado: Optional[str] = None,
        ):
            emb = fn_emb_inv(jogador, usuario, aba=aba, selecionado=selecionado)
            emb = _sincronizar_texto_equipamentos_embed(emb, jogador)
            inv = jogador.get("inventario") or {}
            partes_mat = []
            for m_id in (
                "presa_wolgarm",
                "minerio_real",
                "quartzo_espiritual",
                "escama_aquatica",
                "areia_cristalina",
                "essencia_forja",
            ):
                qtd = int(inv.get(m_id, 0))
                if qtd > 0:
                    mi = MATERIAIS_FORJA[m_id]
                    partes_mat.append(f"{mi['emoji']} {mi['nome']}: `x{qtd}`")
            if partes_mat and len(emb.fields) < 24 and not any(
                "Materiais de Forja" in getattr(f, "name", "") for f in emb.fields
            ):
                emb.add_field(
                    name="⚒️ Materiais de Forja (/forja)",
                    value=" • ".join(partes_mat)[:1024],
                    inline=False,
                )
            return emb

        _embed_inv_com_forja._hook_forja = True
        setattr(mod_loja, "criar_embed_inventario", _embed_inv_com_forja)

    # 3. Hook em ViewInventario (aviso de materiais/aliança + preservar refino/qualidade/infusão ao reequipar!)
    cls_vinv = getattr(mod_loja, "ViewInventario", None)
    if cls_vinv is not None and not getattr(cls_vinv, "_hook_forja_inv", False):
        orig_usar = cls_vinv.usar_item_selecionado
        orig_equipar = cls_vinv.equipar_selecionado

        async def _usar_com_forja(self, interaction: discord.Interaction):
            if self.selecionado in ("carvao_magico", "couro_tratado", "lingote_ferro"):
                await interaction.response.send_message(
                    "🔨 Este é um **insumo de ferraria**! Use o comando **`/forja`** para criar ou refinar equipamentos com ele.",
                    ephemeral=True,
                )
                return
            if self.selecionado == "alianca_piroxenio":
                await interaction.response.send_message(
                    "💍 Para usar o **Par de Alianças de Piroxênio**, digite **`/casar @parceiro`** no chat!",
                    ephemeral=True,
                )
                return
            await orig_usar(self, interaction)

        async def _equipar_preservando_forja_meta(
            self, interaction: discord.Interaction
        ):
            eq_alvo = self.selecionado

            async def _interc(real_i: discord.Interaction, kw: dict):
                try:
                    cat = obter_catalogo_equipamentos()
                    if eq_alvo and eq_alvo in cat:
                        slot = cat[eq_alvo]["slot"]
                        fmeta = self.jogador.get("forja_meta") or {}
                        equipados = self.jogador.get("equipados") or {}
                        snapshots = dict(self.jogador.get("equip_snapshots") or {})

                        if equipados.get(slot) == eq_alvo and eq_alvo in fmeta:
                            bonus_ef = calcular_bonus_efetivo(
                                eq_alvo, fmeta[eq_alvo], cat
                            )
                            snap_at = (snapshots.get(slot) or {}).get("bonus") or cat[eq_alvo]["bonus"]
                            delta = {
                                k: bonus_ef.get(k, 0) - int(snap_at.get(k, 0))
                                for k in set(snap_at) | set(bonus_ef)
                            }
                            if any(v != 0 for v in delta.values()):
                                db = obter_db()
                                novos_st = calcular_novos_status_com_delta(
                                    self.jogador, delta
                                )
                                snapshots[slot] = {"id": eq_alvo, "bonus": bonus_ef}
                                if db is not None:
                                    await db.jogadores.update_one(
                                        {"_id": self.autor_id},
                                        {
                                            "$set": {
                                                **novos_st,
                                                "equip_snapshots": snapshots,
                                            }
                                        },
                                    )
                                self.jogador.update(novos_st)
                                self.jogador["equip_snapshots"] = snapshots
                                tag = formatar_tag_aprimoramento(
                                    fmeta[eq_alvo],
                                    self.jogador.get("alinhamento") == "bispo",
                                )
                                kw["content"] = (
                                    f"⚔️ **Equipado:** {cat[eq_alvo]['emoji']} **{cat[eq_alvo]['nome']}{tag}** "
                                    f"({formatar_bonus(bonus_ef, curto=True)})!"
                                )
                                kw["embed"] = mod_loja.criar_embed_inventario(
                                    self.jogador,
                                    real_i.user,
                                    aba=self.aba,
                                    selecionado=self.selecionado,
                                )
                except Exception:
                    pass
                await real_i.edit_original_response(**kw)

            await orig_equipar(
                self, _InteractionProxyForja(interaction, _interc)
            )

        cls_vinv.usar_item_selecionado = _usar_com_forja
        cls_vinv.equipar_selecionado = _equipar_preservando_forja_meta
        cls_vinv._hook_forja_inv = True


def _instalar_hook_combate_forja():
    mod_cb = sys.modules.get("combate")
    if mod_cb is None:
        return

    # 1. Efeitos Passivos das Infusões de Piroxênio em EstadoCombate
    cls_est = getattr(mod_cb, "EstadoCombate", None)
    if cls_est is not None and not getattr(cls_est, "_hook_forja_est", False):
        orig_def = cls_est.obter_def_efetiva
        orig_crit = cls_est.rolar_critico
        tem_glob = hasattr(cls_est, "bonus_dano_global")
        orig_glob = getattr(cls_est, "bonus_dano_global", None)
        tem_cura = hasattr(cls_est, "mult_cura")
        orig_cura = getattr(cls_est, "mult_cura", None)

        def _def_com_infusao(self) -> float:
            val = orig_def(self)
            infs = contar_infusoes_ativas(self.jogador)
            if infs.get("terra", 0) > 0:
                val *= 1.0 + (0.04 * infs["terra"])
            return val

        def _crit_com_infusao(self, bonus_extra: float = 0.0) -> bool:
            infs = contar_infusoes_ativas(self.jogador)
            if infs.get("vento", 0) > 0:
                bonus_extra += 0.03 * infs["vento"]
            return orig_crit(self, bonus_extra=bonus_extra)

        if tem_glob and orig_glob is not None:
            def _glob_com_infusao(self, fisico_ou_hab: bool = True) -> float:
                mult = orig_glob(self, fisico_ou_hab=fisico_ou_hab)
                infs = contar_infusoes_ativas(self.jogador)
                if infs.get("fogo", 0) > 0:
                    mult *= 1.0 + (0.04 * infs["fogo"])
                if infs.get("miasma", 0) > 0 and self.jogador.get("alinhamento") == "bispo":
                    mult *= 1.0 + (0.05 * infs["miasma"])
                return mult

            cls_est.bonus_dano_global = _glob_com_infusao

        if tem_cura and orig_cura is not None:
            def _cura_com_infusao(self) -> float:
                mult = orig_cura(self)
                infs = contar_infusoes_ativas(self.jogador)
                if infs.get("agua", 0) > 0:
                    mult *= 1.0 + (0.06 * infs["agua"])
                return mult

            cls_est.mult_cura = _cura_com_infusao

        cls_est.obter_def_efetiva = _def_com_infusao
        cls_est.rolar_critico = _crit_com_infusao
        cls_est._hook_forja_est = True

    # 2. Regeneração por turno (Yin / Yang) + Drops Regionais de Forja na Vitória do /cacar
    cls_vcb = getattr(mod_cb, "ViewCombate", None)
    if cls_vcb is not None and not getattr(cls_vcb, "_hook_forja_vcb", False):
        orig_turno = cls_vcb._processar_turno
        orig_vit = cls_vcb._finalizar_vitoria

        async def _turno_com_forja(
            self,
            interaction: discord.Interaction,
            acao: str,
            item_id: Optional[str] = None,
        ):
            t_antes = self.estado.turno
            await orig_turno(self, interaction, acao, item_id=item_id)

            if not self.estado.encerrado and self.estado.turno > t_antes:
                j = self.estado.jogador
                infs = contar_infusoes_ativas(j)
                rec_m = (2 * infs.get("yin", 0)) if j["mana_atual"] < j["mana_max"] else 0
                rec_e = (
                    (3 * infs.get("yang", 0))
                    if j["estamina_atual"] < j["estamina_max"]
                    else 0
                )
                if rec_m > 0 or rec_e > 0:
                    j["mana_atual"] = min(j["mana_max"], j["mana_atual"] + rec_m)
                    j["estamina_atual"] = min(
                        j["estamina_max"], j["estamina_atual"] + rec_e
                    )
                    db = obter_db()
                    if db is not None:
                        await db.jogadores.update_one(
                            {"_id": self.autor_id},
                            {
                                "$set": {
                                    "mana_atual": j["mana_atual"],
                                    "estamina_atual": j["estamina_atual"],
                                }
                            },
                        )

        async def _vitoria_com_drops_forja(
            self, interaction: discord.Interaction, db
        ):
            async def _interc_v(real_i: discord.Interaction, kw: dict):
                try:
                    reg_k = getattr(self.estado, "regiao_chave", "arlam")
                    mat_id = DROP_REGIAO_MATERIAL.get(reg_k)
                    ini = self.estado.inimigo
                    j = self.estado.jogador

                    if mat_id in MATERIAIS_FORJA:
                        eh_raro = bool(ini.get("raro"))
                        bonus_felt = (
                            0.10
                            if (
                                j.get("alinhamento") != "bispo"
                                and j.get("acampamento") == "felt"
                            )
                            else 0.0
                        )
                        chance_mat = (0.85 if eh_raro else 0.55) + bonus_felt
                        inc_mat: Dict[str, int] = {}
                        textos_drop = []

                        if random.random() < chance_mat:
                            qtd_m = 2 if (eh_raro and random.random() < 0.50) else 1
                            inc_mat[f"inventario.{mat_id}"] = qtd_m
                            mi = MATERIAIS_FORJA[mat_id]
                            textos_drop.append(
                                f"{mi['emoji']} `+{qtd_m}x {mi['nome']}`"
                            )

                        if eh_raro and random.random() < 0.30:
                            inc_mat["inventario.essencia_forja"] = 1
                            textos_drop.append("⚗️ `+1x Essência de Forja`")

                        if inc_mat:
                            await db.jogadores.update_one(
                                {"_id": self.autor_id}, {"$inc": inc_mat}
                            )
                            emb = kw.get("embed")
                            if emb is not None:
                                linha_m = (
                                    "\n⚒️ **Materiais de Forja:** "
                                    + " • ".join(textos_drop)
                                )
                                if (
                                    len(emb.description or "") + len(linha_m)
                                    <= 4096
                                ):
                                    emb.description = (
                                        emb.description or ""
                                    ) + linha_m
                except Exception:
                    pass

                await real_i.edit_original_response(**kw)

            await orig_vit(
                self, _InteractionProxyForja(interaction, _interc_v), db
            )

        cls_vcb._processar_turno = _turno_com_forja
        cls_vcb._finalizar_vitoria = _vitoria_com_drops_forja
        cls_vcb._hook_forja_vcb = True


def _instalar_hook_perfil_forja():
    for nome_mod in ("perfil", "registro"):
        mod_p = sys.modules.get(nome_mod)
        if mod_p is not None and hasattr(mod_p, "criar_embed_perfil"):
            fn_p = getattr(mod_p, "criar_embed_perfil")
            if not getattr(fn_p, "_hook_forja_perfil", False):
                def _criar_w(fn_orig):
                    def _perfil_com_forja(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return _sincronizar_texto_equipamentos_embed(emb, jogador)

                    _perfil_com_forja.__dict__.update(
                        getattr(fn_orig, "__dict__", {})
                    )
                    _perfil_com_forja._hook_forja_perfil = True
                    return _perfil_com_forja

                setattr(mod_p, "criar_embed_perfil", _criar_w(fn_p))


def instalar_hooks_forja():
    _instalar_hook_loja_forja()
    _instalar_hook_combate_forja()
    _instalar_hook_perfil_forja()


# =====================================================================
# COG PRINCIPAL (/FORJA)
# =====================================================================


class Forja(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_hooks_forja()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_hooks_forja()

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
        name="forja",
        description="Forje equipamentos exclusivos, refine até +5, infunda Piroxênio elemental ou desmonte itens",
    )
    @app_commands.describe(
        aba="Escolha qual seção da oficina deseja abrir (opcional)"
    )
    @app_commands.choices(
        aba=[
            app_commands.Choice(
                name="🔨 Criar Equipamentos & Alianças", value="forjar"
            ),
            app_commands.Choice(
                name="⬆️ Refino Seguro (+1 a +5)", value="refinar"
            ),
            app_commands.Choice(
                name="🔮 Infusão de Piroxênio Elemental", value="infundir"
            ),
            app_commands.Choice(
                name="♻️ Desmontar & Extrair Essência", value="desmontar"
            ),
            app_commands.Choice(
                name="📦 Bolsa de Materiais & Insumos", value="materiais"
            ),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def forja(
        self,
        interaction: discord.Interaction,
        aba: Optional[app_commands.Choice[str]] = None,
    ):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Finalize a luta antes de trabalhar na bigorna.",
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
        instalar_hooks_forja()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar o MongoDB: `{erro}`"
            )
            return

        if not jogador or not (
            jogador.get("raca") and jogador.get("elemento")
        ):
            await interaction.followup.send(
                "🏪 Desperte seu personagem primeiro usando `/iniciar`!"
            )
            return

        jogador = await garantir_dados_forja(db, jogador)
        aba_val = aba.value if aba else "forjar"
        embed = criar_embed_forja(jogador, aba_val)
        view = ViewForja(interaction.user.id, jogador, aba_inicial=aba_val)
        await interaction.followup.send(embed=embed, view=view)


async def _sincronizar_hooks_forja_boot():
    for atraso in (0.5, 2.5, 5.5):
        await asyncio.sleep(atraso)
        instalar_hooks_forja()


async def setup(bot: commands.Bot):
    await bot.add_cog(Forja(bot))
    try:
        asyncio.create_task(_sincronizar_hooks_forja_boot())
    except Exception:
        instalar_hooks_forja()
