import asyncio
import os
import random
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
TIMEOUT_COMBATE = 180.0
COOLDOWN_DESCANSO = 35.0

_combates_ativos: Dict[int, float] = {}
_cooldown_descanso: Dict[int, float] = {}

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

ITENS_COMBATE = {
    "appa": {
        "nome": "Appa Fresco",
        "emoji": "🍎",
        "resumo": "Recupera 40% do HP Máx (mín. 45 HP)",
    },
    "agua_espiritual": {
        "nome": "Água Espiritual",
        "emoji": "💧",
        "resumo": "Recupera 45% da Mana Máx (mín. 30 Mana)",
    },
    "biscoito_viajante": {
        "nome": "Ração de Viagem",
        "emoji": "🥖",
        "resumo": "Recupera 60% da Estamina Máx (mín. 30 Estamina)",
    },
    "pedra_magica": {
        "nome": "Pedra Mágica Bruta",
        "emoji": "💎",
        "resumo": "Emergência: absorve +25% de Mana e Estamina",
    },
}

HABILIDADES_RACA = {
    "humano": {
        "nome": "Postura de Cavaleiro",
        "emoji": "🛡️",
        "custo": 20,
        "resumo": "Golpe tático + 35% de Defesa por 2 turnos",
    },
    "meio_elfo": {
        "nome": "Ressonância Espiritual",
        "emoji": "✨",
        "custo": 20,
        "resumo": "Ataque espiritual + recupera 28% da Mana Máx",
    },
    "oni": {
        "nome": "Chifre Desperto",
        "emoji": "👹",
        "custo": 25,
        "resumo": "Golpe brutal + 25% de Ataque por 2 turnos",
    },
    "homem_fera": {
        "nome": "Investida Selvagem",
        "emoji": "🐾",
        "custo": 20,
        "resumo": "Golpe veloz (+Crítico) e +35% Esquiva no turno",
    },
}

MAGIAS_ELEMENTO = {
    "fogo": {"nome": "Goa", "emoji": "🔥"},
    "agua": {"nome": "Huma", "emoji": "💧"},
    "vento": {"nome": "Fura", "emoji": "🌪️"},
    "terra": {"nome": "Dona", "emoji": "🪨"},
    "yin": {"nome": "Shamak", "emoji": "🌑"},
    "yang": {"nome": "Jiwald", "emoji": "☀️"},
}

REGIOES = {
    "arlam": {
        "nome": "Floresta de Arlam",
        "emoji": "🌲",
        "nivel_min": 1,
        "nivel_max": 12,
        "cor": 0x2ECC71,
        "chance_pedra": 0.24,
        "inimigos": [
            {
                "id": "filhote_wolgarm",
                "nome": "Filhote de Wolgarm",
                "emoji": "🐺",
                "raro": False,
                "hp_mult": 0.92,
                "atq_mult": 0.92,
                "def_mult": 0.90,
            },
            {
                "id": "wolgarm",
                "nome": "Wolgarm",
                "emoji": "🐺",
                "raro": False,
                "hp_mult": 1.02,
                "atq_mult": 1.00,
                "def_mult": 1.00,
            },
            {
                "id": "cao_cacador",
                "nome": "Cão-Caçador Sombrio",
                "emoji": "🐕‍🦺",
                "raro": False,
                "hp_mult": 0.96,
                "atq_mult": 1.08,
                "def_mult": 0.95,
            },
            {
                "id": "wolgarm_xama",
                "nome": "Wolgarm Alfa Xamã",
                "emoji": "🔥",
                "raro": True,
                "hp_mult": 1.25,
                "atq_mult": 1.18,
                "def_mult": 1.12,
            },
        ],
    },
    "estrada": {
        "nome": "Estrada de Lugunica / Capital",
        "emoji": "🛤️",
        "nivel_min": 13,
        "nivel_max": 24,
        "cor": 0xE67E22,
        "chance_pedra": 0.30,
        "inimigos": [
            {
                "id": "bandido_estrada",
                "nome": "Saqueador da Estrada Real",
                "emoji": "🗡️",
                "raro": False,
                "hp_mult": 0.98,
                "atq_mult": 1.02,
                "def_mult": 0.95,
            },
            {
                "id": "mabesta_estrada",
                "nome": "Mabesta de Estrada",
                "emoji": "🐗",
                "raro": False,
                "hp_mult": 1.08,
                "atq_mult": 1.00,
                "def_mult": 1.05,
            },
            {
                "id": "cacador_mercenario",
                "nome": "Caçador Mercenário",
                "emoji": "🏹",
                "raro": False,
                "hp_mult": 0.95,
                "atq_mult": 1.10,
                "def_mult": 0.95,
            },
            {
                "id": "assassino_capital",
                "nome": "Assassino Furtivo dos Becos",
                "emoji": "🩸",
                "raro": True,
                "hp_mult": 1.22,
                "atq_mult": 1.22,
                "def_mult": 1.10,
            },
        ],
    },
    "santuario": {
        "nome": "Santuário",
        "emoji": "⛩️",
        "nivel_min": 25,
        "nivel_max": 44,
        "cor": 0x1ABC9C,
        "chance_pedra": 0.38,
        "inimigos": [
            {
                "id": "mabesta_pedra",
                "nome": "Mabesta de Pedra",
                "emoji": "🪨",
                "raro": False,
                "hp_mult": 1.12,
                "atq_mult": 0.96,
                "def_mult": 1.15,
            },
            {
                "id": "guardiao_nevoa",
                "nome": "Guardião de Névoa",
                "emoji": "🌫️",
                "raro": False,
                "hp_mult": 1.00,
                "atq_mult": 1.06,
                "def_mult": 1.00,
            },
            {
                "id": "espectro_provas",
                "nome": "Espectro das Provas",
                "emoji": "👻",
                "raro": False,
                "hp_mult": 0.96,
                "atq_mult": 1.12,
                "def_mult": 0.95,
            },
            {
                "id": "coelho_isolado",
                "nome": "Coelho Voraz desgarrado",
                "emoji": "🐇",
                "raro": True,
                "hp_mult": 1.25,
                "atq_mult": 1.25,
                "def_mult": 1.12,
            },
        ],
    },
    "pristella": {
        "nome": "Pristella",
        "emoji": "🌊",
        "nivel_min": 45,
        "nivel_max": 69,
        "cor": 0x3498DB,
        "chance_pedra": 0.46,
        "inimigos": [
            {
                "id": "criatura_canais",
                "nome": "Criatura dos Canais",
                "emoji": "🦎",
                "raro": False,
                "hp_mult": 1.05,
                "atq_mult": 1.04,
                "def_mult": 1.02,
            },
            {
                "id": "cacador_culto",
                "nome": "Fanático do Culto da Bruxa",
                "emoji": "🌑",
                "raro": False,
                "hp_mult": 0.98,
                "atq_mult": 1.14,
                "def_mult": 0.96,
            },
            {
                "id": "sentinela_comportas",
                "nome": "Sentinela das Comportas",
                "emoji": "🔱",
                "raro": False,
                "hp_mult": 1.10,
                "atq_mult": 1.02,
                "def_mult": 1.10,
            },
            {
                "id": "hidra_pristella",
                "nome": "Hidra Escamada de Pristella",
                "emoji": "🐉",
                "raro": True,
                "hp_mult": 1.30,
                "atq_mult": 1.24,
                "def_mult": 1.15,
            },
        ],
    },
    "augria": {
        "nome": "Dunas de Augria",
        "emoji": "🏜️",
        "nivel_min": 70,
        "nivel_max": 999,
        "cor": 0x9B59B6,
        "chance_pedra": 0.56,
        "inimigos": [
            {
                "id": "escorpiao_areias",
                "nome": "Escorpião das Areias",
                "emoji": "🦂",
                "raro": False,
                "hp_mult": 1.05,
                "atq_mult": 1.08,
                "def_mult": 1.08,
            },
            {
                "id": "espectro_tempestade",
                "nome": "Espectro da Tempestade",
                "emoji": "🌪️",
                "raro": False,
                "hp_mult": 1.00,
                "atq_mult": 1.15,
                "def_mult": 1.00,
            },
            {
                "id": "verme_areia",
                "nome": "Verme Abissal de Areia",
                "emoji": "🐛",
                "raro": False,
                "hp_mult": 1.18,
                "atq_mult": 1.04,
                "def_mult": 1.12,
            },
            {
                "id": "centauro_oiran",
                "nome": "Urso-Centauro Oiran",
                "emoji": "🔥",
                "raro": True,
                "hp_mult": 1.34,
                "atq_mult": 1.28,
                "def_mult": 1.18,
            },
        ],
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


def usuario_em_combate(user_id: int) -> bool:
    inicio = _combates_ativos.get(user_id)
    if inicio is None:
        return False
    if (time.monotonic() - inicio) >= TIMEOUT_COMBATE:
        _combates_ativos.pop(user_id, None)
        return False
    return True


def iniciar_sessao_combate(user_id: int):
    _combates_ativos[user_id] = time.monotonic()


def encerrar_sessao_combate(user_id: int):
    _combates_ativos.pop(user_id, None)


def regiao_recomendada_por_nivel(nivel: int) -> str:
    if nivel <= 12:
        return "arlam"
    if nivel <= 24:
        return "estrada"
    if nivel <= 44:
        return "santuario"
    if nivel <= 69:
        return "pristella"
    return "augria"


def barra_progresso(atual: int, maximo: int, blocos: int = 8) -> str:
    maximo = max(1, maximo)
    atual = max(0, min(atual, maximo))
    preenchidos = round((atual / maximo) * blocos)
    if atual > 0 and preenchidos == 0:
        preenchidos = 1
    return "▰" * preenchidos + "▱" * (blocos - preenchidos)


async def garantir_campos_rpg(db, jogador: dict) -> dict:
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

    try:
        from evangelho import garantir_dados_evangelho
        jogador = await garantir_dados_evangelho(db, jogador)
    except Exception:
        pass

    return jogador


def gerar_inimigo(
    regiao_chave: str,
    nivel_jogador: int,
    miasma: int = 0,
    rastrear_anomalias: bool = False,
) -> dict:
    regiao = REGIOES[regiao_chave]
    comuns = [m for m in regiao["inimigos"] if not m["raro"]]
    raros = [m for m in regiao["inimigos"] if m["raro"]]

    bonus_anomalia = 0.15 if rastrear_anomalias else 0.0
    chance_raro = min(0.45, min(0.30, 0.14 + (miasma * 0.01)) + bonus_anomalia)
    if raros and random.random() < chance_raro:
        molde = random.choice(raros)
    else:
        molde = random.choice(comuns)

    nv_min = regiao["nivel_min"]
    nv_max = regiao["nivel_max"]

    if nivel_jogador < nv_min:
        nv_inimigo = nv_min + (1 if molde["raro"] else 0)
    elif nivel_jogador > nv_max:
        nv_inimigo = nv_max + (1 if molde["raro"] else 0)
    else:
        variacao = random.choice([-1, 0, 0, 1, 1, 2])
        if molde["raro"]:
            variacao = max(1, variacao + 1)
        nv_inimigo = max(nv_min, min(nv_max, nivel_jogador + variacao))

    hp = max(35, round((52 + (nv_inimigo - 1) * 18) * molde["hp_mult"]))
    atq = max(8, round((11 + (nv_inimigo - 1) * 1.95) * molde["atq_mult"]))
    defesa = max(3, round((5 + (nv_inimigo - 1) * 1.05) * molde["def_mult"]))
    agi = max(6, round(8 + (nv_inimigo - 1) * 1.05))

    xp_base = round(24 + (nv_inimigo * 14) + ((nv_inimigo ** 1.18) * 3))
    moedas_base = round(14 + (nv_inimigo * 5.5) + random.randint(0, max(4, nv_inimigo)))

    if molde["raro"]:
        xp_base = round(xp_base * 1.35)
        moedas_base = round(moedas_base * 1.40)

    return {
        "id": molde["id"],
        "nome": molde["nome"],
        "emoji": molde["emoji"],
        "raro": molde["raro"],
        "nivel": nv_inimigo,
        "hp_max": hp,
        "hp_atual": hp,
        "ataque": atq,
        "defesa": defesa,
        "agilidade": agi,
        "xp": xp_base,
        "moedas": moedas_base,
    }


def calcular_custo_mana(nivel: int, jogador: Optional[dict] = None) -> int:
    base = min(40, 15 + (max(1, nivel) - 1) // 5)
    if jogador and jogador.get("alinhamento") != "bispo":
        prot = jogador.get("protecao_divina")
        if isinstance(prot, dict) and prot.get("id") == "artes_espirituais":
            reducao = 1 + (prot.get("nivel", 1) // 2)
            base = max(6, base - reducao)
    return base


class EstadoCombate:
    def __init__(
        self,
        usuario: discord.abc.User,
        jogador: dict,
        regiao_chave: str,
        inimigo: dict,
        risco_alto: bool = False,
    ):
        self.usuario = usuario
        self.jogador = jogador
        self.regiao_chave = regiao_chave
        self.regiao = REGIOES[regiao_chave]
        self.inimigo = inimigo
        self.risco_alto = risco_alto
        self.turno = 1
        self.encerrado = False

        # Rastreadores de missões (Evangelho / Od Laguna) e efeitos únicos
        self.usou_magia = False
        self.usou_habilidade = False
        self.usou_item = False
        self.reviveu_luta = False
        self.primeira_visao_disponivel = (
            self.protecao_id == "primeira_visao"
        )

        # Buffs e Debuffs temporários
        self.barreira_terra = False
        self.turnos_yang = 0
        self.turnos_cavaleiro = 0
        self.turnos_chifre = 0
        self.reflexo_selvagem = False
        self.turnos_shamak = 0

        memoria = jogador.get("memoria_morte") or {}
        self.memoria_ativa = memoria.get("alvo") == inimigo["id"]

        selo_raro = " ✨ **[MABESTA RARA]**" if inimigo["raro"] else ""
        self.logs: List[str] = [
            f"🌲 Você adentrou **{self.regiao['nome']}** e encontrou {inimigo['emoji']} **{inimigo['nome']}** (Nv. {inimigo['nivel']}){selo_raro}!"
        ]
        if self.memoria_ativa:
            if self.autoridade_bruxa == "satella":
                self.logs.append(
                    "🌑 **Memória das Sombras (Satella):** Você recorda esta morte! (`+25% Dano` e `+18% Esquiva`)"
                )
            else:
                self.logs.append(
                    "💀 **Memória da Morte:** Você lembra dos golpes deste inimigo! (`+15% Dano` e `+12% Esquiva`)"
                )

    @property
    def eh_bispo(self) -> bool:
        return self.jogador.get("alinhamento") == "bispo"

    @property
    def evangelho_desperto(self) -> bool:
        ev = self.jogador.get("evangelho") or {}
        return self.eh_bispo and bool(ev.get("desperto"))

    @property
    def autoridade_bruxa(self) -> Optional[str]:
        if not self.eh_bispo:
            return None
        aut = self.jogador.get("autoridade")
        if isinstance(aut, dict) and aut.get("nivel", 0) >= 1:
            return aut.get("bruxa") or self.jogador.get("bruxa")
        return None

    @property
    def autoridade_nivel(self) -> int:
        aut = self.jogador.get("autoridade")
        if self.eh_bispo and isinstance(aut, dict):
            return int(aut.get("nivel", 0))
        return 0

    @property
    def protecao_id(self) -> Optional[str]:
        if self.eh_bispo:
            return None
        prot = self.jogador.get("protecao_divina")
        if isinstance(prot, dict) and prot.get("nivel", 0) >= 1:
            return prot.get("id")
        return None

    @property
    def protecao_nivel(self) -> int:
        prot = self.jogador.get("protecao_divina")
        if not self.eh_bispo and isinstance(prot, dict):
            return int(prot.get("nivel", 0))
        return 0

    @property
    def custo_mana(self) -> int:
        return calcular_custo_mana(self.jogador.get("nivel", 1), self.jogador)

    @property
    def habilidade_info(self) -> dict:
        raca = self.jogador.get("raca", "humano")
        return HABILIDADES_RACA.get(raca, HABILIDADES_RACA["humano"])

    @property
    def magia_info(self) -> dict:
        elem = self.jogador.get("elemento", "fogo")
        return MAGIAS_ELEMENTO.get(elem, MAGIAS_ELEMENTO["fogo"])

    def registrar_log(self, texto: str):
        self.logs.append(texto)
        if len(self.logs) > 6:
            self.logs = self.logs[-6:]

    def bonus_dano_global(self, fisico_ou_hab: bool = True) -> float:
        mult = 1.0
        miasma = self.jogador.get("miasma", 0)

        if self.memoria_ativa:
            mult *= 1.25 if self.autoridade_bruxa == "satella" else 1.15

        aut_b = self.autoridade_bruxa
        aut_nv = self.autoridade_nivel
        if aut_b == "minerva":
            teto = 0.12 + (aut_nv * 0.03)
            mult *= 1.0 + min(teto, max(0.05, miasma * 0.02))
        elif aut_b == "satella":
            teto = 0.14 + (aut_nv * 0.04)
            mult *= 1.0 + min(teto, max(0.06, miasma * 0.025))

        p_id = self.protecao_id
        p_nv = self.protecao_nivel
        if p_id == "espadachim" and fisico_ou_hab:
            mult *= 1.0 + (0.10 + p_nv * 0.03)
        elif p_id == "sol_nascente":
            mult *= 1.0 + (0.06 + p_nv * 0.02)
        elif p_id == "primeira_visao" and self.turno == 1:
            mult *= 1.0 + (0.10 + p_nv * 0.03)

        return mult

    def obter_atq_efetivo(self) -> float:
        atq = float(self.jogador.get("ataque", 12))
        raca = self.jogador.get("raca", "humano")
        hp_atual = self.jogador.get("hp_atual", 100)
        hp_max = max(1, self.jogador.get("hp_max", 100))

        if raca == "oni" and (hp_atual / hp_max) < 0.50:
            atq *= 1.25
        if self.turnos_chifre > 0:
            atq *= 1.25
        if self.turnos_yang > 0:
            atq *= 1.20
        return atq * self.bonus_dano_global(fisico_ou_hab=True)

    def obter_def_efetiva(self) -> float:
        defesa = float(self.jogador.get("defesa", 10))
        if self.turnos_cavaleiro > 0:
            defesa *= 1.35
        if self.turnos_yang > 0:
            defesa *= 1.20
        if self.protecao_id == "sol_nascente":
            defesa *= 1.0 + (0.06 + self.protecao_nivel * 0.02)
        return defesa

    def rolar_critico(self, bonus_extra: float = 0.0) -> bool:
        agi = self.jogador.get("agilidade", 10)
        bonus_raca = 0.08 if self.jogador.get("raca") == "homem_fera" else 0.0
        bonus_poder = 0.0
        if self.autoridade_bruxa == "typhon":
            bonus_poder += 0.06 + (self.autoridade_nivel * 0.02)
        elif self.protecao_id == "espadachim":
            bonus_poder += 0.06 + (self.protecao_nivel * 0.01)

        chance = min(
            0.70, 0.06 + bonus_raca + (agi * 0.0045) + bonus_poder + bonus_extra
        )
        return random.random() < chance

    def mult_critico(self, base_mult: float = 1.60) -> float:
        if self.autoridade_bruxa == "typhon":
            return base_mult + (0.12 + self.autoridade_nivel * 0.04)
        return base_mult

    def mult_cura(self) -> float:
        if self.protecao_id == "agua_curativa":
            return 1.0 + (0.15 + self.protecao_nivel * 0.03)
        return 1.0

    def aplicar_pos_golpe_autoridade(self, dano_causado: int):
        if dano_causado <= 0 or self.inimigo["hp_atual"] < 0:
            return
        j = self.jogador
        aut_b = self.autoridade_bruxa
        nv = self.autoridade_nivel

        if aut_b == "sekhmet" and self.inimigo["hp_atual"] > 0:
            chance_mao = 0.22 + (nv * 0.04)
            if random.random() < chance_mao:
                dano_mao = max(2, round(dano_causado * (0.28 + nv * 0.06)))
                self.inimigo["hp_atual"] = max(0, self.inimigo["hp_atual"] - dano_mao)
                self.registrar_log(
                    f"🖐️ **Mão Invisível!** Uma força oculta esmagou o alvo com **+{dano_mao}** de dano!"
                )

        elif aut_b == "minerva":
            cura = max(3, round(j["hp_max"] * (0.03 + nv * 0.01)))
            real = min(j["hp_max"] - j["hp_atual"], cura)
            if real > 0:
                j["hp_atual"] += real
                self.registrar_log(
                    f"💢 *Fúria de Minerva:* Seu golpe restaurou **+{real} HP**!"
                )

        elif aut_b == "daphne":
            dreno_hp = max(2, round(dano_causado * (0.10 + nv * 0.03)))
            real_hp = min(j["hp_max"] - j["hp_atual"], dreno_hp)
            real_est = min(j["estamina_max"] - j["estamina_atual"], 3 + nv)
            j["hp_atual"] += real_hp
            j["estamina_atual"] += real_est
            if real_hp > 0 or real_est > 0:
                self.registrar_log(
                    f"🍽️ *Gula de Daphne:* Drenou **+{real_hp} HP** e **+{real_est} ⚡** da presa!"
                )


def criar_embed_combate(estado: EstadoCombate) -> discord.Embed:
    j = estado.jogador
    ini = estado.inimigo
    reg = estado.regiao

    titulo_raro = " ✨ [RARO]" if ini["raro"] else ""
    embed = discord.Embed(
        title=f"{reg['emoji']} {reg['nome']} — Turno {estado.turno}",
        description="\n".join(estado.logs),
        color=0xE74C3C if ini["raro"] else reg["cor"],
    )

    status_ini = []
    if estado.turnos_shamak > 0:
        status_ini.append(f"🌑 *Cego por Shamak ({estado.turnos_shamak}t)*")
    if estado.autoridade_bruxa == "carmilla":
        status_ini.append("🌹 *Cativado (Luxúria)*")
    extra_ini = ("\n" + " • ".join(status_ini)) if status_ini else ""

    embed.add_field(
        name=f"{ini['emoji']} {ini['nome']} (Nv. {ini['nivel']}){titulo_raro}",
        value=(
            f"❤️ `{barra_progresso(ini['hp_atual'], ini['hp_max'])}` "
            f"**{ini['hp_atual']}/{ini['hp_max']} HP**\n"
            f"`⚔️ ATQ {ini['ataque']} | 🛡️ DEF {ini['defesa']} | 💨 AGI {ini['agilidade']}`"
            f"{extra_ini}"
        ),
        inline=False,
    )

    efeitos_jog = []
    if estado.barreira_terra:
        efeitos_jog.append("🪨 *Barreira (-45% dano)*")
    if estado.turnos_yang > 0:
        efeitos_jog.append(f"☀️ *Jiwald ({estado.turnos_yang}t)*")
    if estado.turnos_cavaleiro > 0:
        efeitos_jog.append(f"🛡️ *Postura ({estado.turnos_cavaleiro}t)*")
    if estado.turnos_chifre > 0:
        efeitos_jog.append(f"👹 *Chifre ({estado.turnos_chifre}t)*")
    if estado.reflexo_selvagem:
        efeitos_jog.append("🐾 *Reflexo (+35% Esq)*")
    if (
        j.get("raca") == "oni"
        and j.get("hp_atual", 100) < (j.get("hp_max", 100) * 0.5)
    ):
        efeitos_jog.append("🩸 *Passiva Oni (+25% ATQ)*")
    if estado.evangelho_desperto:
        efeitos_jog.append("📖 *Evangelho*")
    if estado.autoridade_bruxa:
        efeitos_jog.append(f"🌑 *Autoridade Nv.{estado.autoridade_nivel}*")
    elif estado.protecao_id:
        efeitos_jog.append(f"✨ *Bênção Nv.{estado.protecao_nivel}*")
    if estado.memoria_ativa:
        efeitos_jog.append("💀 *Memória da Morte*")

    linha_efeitos = ("\n" + " • ".join(efeitos_jog)) if efeitos_jog else ""

    embed.add_field(
        name=f"⚔️ {j.get('nome', estado.usuario.display_name)} (Nv. {j.get('nivel', 1)})",
        value=(
            f"❤️ HP: `{barra_progresso(j['hp_atual'], j['hp_max'], 6)}` **{j['hp_atual']}/{j['hp_max']}**\n"
            f"💧 Mana: `{barra_progresso(j['mana_atual'], j['mana_max'], 6)}` **{j['mana_atual']}/{j['mana_max']}**\n"
            f"⚡ Estam.: `{barra_progresso(j['estamina_atual'], j['estamina_max'], 6)}` **{j['estamina_atual']}/{j['estamina_max']}**"
            f"{linha_efeitos}"
        ),
        inline=False,
    )

    mag = estado.magia_info
    hab = estado.habilidade_info
    embed.set_footer(
        text=(
            f"🔮 {mag['nome']}: {estado.custo_mana} Mana  |  "
            f"⚡ {hab['nome']}: {hab['custo']} Estamina  |  "
            "⚔️ Ataque recupera +8 Estamina"
        )
    )
    return embed


class ViewPosCombate(discord.ui.View):
    def __init__(
        self,
        autor_id: int,
        regiao_chave: str,
        pontos_livres: int = 0,
        precisa_curar: bool = False,
        atalho_poder: Optional[str] = None,
    ):
        super().__init__(timeout=180)
        self.autor_id = autor_id
        self.regiao_chave = regiao_chave
        self.atalho_poder = atalho_poder

        btn_cacar = discord.ui.Button(
            label="Caçar Novamente",
            emoji="⚔️",
            style=discord.ButtonStyle.primary,
            row=0,
        )
        btn_cacar.callback = self.cacar_novamente
        self.add_item(btn_cacar)

        if pontos_livres > 0:
            btn_pts = discord.ui.Button(
                label=f"Distribuir Pontos ({pontos_livres})",
                emoji="📈",
                style=discord.ButtonStyle.success,
                row=0,
            )
            btn_pts.callback = self.abrir_atributos
            self.add_item(btn_pts)

        if precisa_curar:
            btn_desc = discord.ui.Button(
                label="Descansar",
                emoji="🏕️",
                style=discord.ButtonStyle.secondary,
                row=0,
            )
            btn_desc.callback = self.descansar_rapido
            self.add_item(btn_desc)

        if atalho_poder == "evangelho":
            btn_ev = discord.ui.Button(
                label="Abrir Evangelho",
                emoji="📖",
                style=discord.ButtonStyle.danger,
                row=1,
            )
            btn_ev.callback = self.abrir_painel_poder
            self.add_item(btn_ev)
        elif atalho_poder == "bencao":
            btn_od = discord.ui.Button(
                label="Altar de Od Laguna",
                emoji="✨",
                style=discord.ButtonStyle.success,
                row=1,
            )
            btn_od.callback = self.abrir_painel_poder
            self.add_item(btn_od)

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Estes botões pertencem à caçada de outro jogador!",
                ephemeral=True,
            )
            return False
        return True

    async def cacar_novamente(self, interaction: discord.Interaction):
        if usuario_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você já está em um combate ativo!", ephemeral=True
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível.", ephemeral=True
            )
            return

        await interaction.response.defer()
        await interaction.edit_original_response(view=None)
        await iniciar_fluxo_cacada(
            interaction, db, self.regiao_chave, usar_followup=True
        )

    async def abrir_atributos(self, interaction: discord.Interaction):
        if usuario_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta atual antes de distribuir pontos!",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível.", ephemeral=True
            )
            return

        try:
            from atributos import montar_painel_atributos
            await interaction.response.defer()
            embed, view = await montar_painel_atributos(db, interaction.user)
            if embed is not None:
                await interaction.followup.send(embed=embed, view=view)
                return
        except Exception:
            pass

        await interaction.response.send_message(
            "📈 Use o comando `/atributos` para distribuir seus Pontos Livres!",
            ephemeral=True,
        )

    async def abrir_painel_poder(self, interaction: discord.Interaction):
        if usuario_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta atual primeiro!", ephemeral=True
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados indisponível.", ephemeral=True
            )
            return

        try:
            import evangelho as mod_ev
            await interaction.response.defer()
            jog = await db.jogadores.find_one({"_id": interaction.user.id})
            if not jog:
                return
            jog = await mod_ev.garantir_dados_evangelho(db, jog)
            if self.atalho_poder == "bencao" and jog.get("alinhamento") != "bispo":
                emb = mod_ev.criar_embed_bencao_cidadao(jog, interaction.user)
                vw = mod_ev.ViewBencaoCidadao(interaction.user.id, jog)
            elif jog.get("alinhamento") == "bispo":
                emb = mod_ev.criar_embed_evangelho_bispo(jog, interaction.user)
                vw = mod_ev.ViewEvangelhoBispo(interaction.user.id, jog)
            else:
                emb = mod_ev.criar_embed_evangelho_cidadao(jog, interaction.user)
                vw = mod_ev.ViewEvangelhoCidadao(interaction.user.id, jog)
            await interaction.followup.send(embed=emb, view=vw)
        except Exception:
            await interaction.response.send_message(
                "📖 Use `/evangelho` ou `/bencao` no chat para acessar!",
                ephemeral=True,
            )

    async def descansar_rapido(self, interaction: discord.Interaction):
        await executar_descanso(interaction, via_botao=True)


class MenuItensCombate(discord.ui.Select):
    def __init__(self, view_combate: "ViewCombate"):
        self.view_combate = view_combate
        inv = view_combate.estado.jogador.get("inventario", {})
        opcoes = []

        for item_id, info in ITENS_COMBATE.items():
            qtd = inv.get(item_id, 0)
            if qtd > 0:
                opcoes.append(
                    discord.SelectOption(
                        label=f"{info['nome']} (x{qtd})",
                        value=item_id,
                        emoji=info["emoji"],
                        description=info["resumo"],
                    )
                )

        super().__init__(
            placeholder="🎒 Escolha um suprimento para usar no turno...",
            min_values=1,
            max_values=1,
            options=opcoes,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        await self.view_combate.usar_item_combate(interaction, self.values[0])


class ViewItensCombate(discord.ui.View):
    def __init__(self, view_combate: "ViewCombate"):
        super().__init__(timeout=TIMEOUT_COMBATE)
        self.view_combate = view_combate
        self.add_item(MenuItensCombate(view_combate))

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.view_combate.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem está lutando pode mexer nesta mochila!",
                ephemeral=True,
            )
            return False
        return True

    async def on_timeout(self):
        encerrar_sessao_combate(self.view_combate.autor_id)

    @discord.ui.button(
        label="Voltar", emoji="↩️", style=discord.ButtonStyle.secondary, row=1
    )
    async def btn_voltar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self.stop()
        self.view_combate.atualizar_estado_botoes()
        embed = criar_embed_combate(self.view_combate.estado)
        await interaction.response.edit_message(
            embed=embed, view=self.view_combate
        )


class ViewCombate(discord.ui.View):
    def __init__(self, estado: EstadoCombate):
        super().__init__(timeout=TIMEOUT_COMBATE)
        self.estado = estado
        self.autor_id = estado.usuario.id
        self._trava = asyncio.Lock()
        self.mensagem: Optional[discord.Message] = None
        self.atualizar_estado_botoes()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Esta batalha pertence a outro aventureiro! Use `/cacar` para iniciar a sua.",
                ephemeral=True,
            )
            return False
        return True

    async def on_timeout(self):
        if not self.estado.encerrado:
            self.estado.encerrado = True
            encerrar_sessao_combate(self.autor_id)
            if self.mensagem is not None:
                try:
                    await self.mensagem.edit(
                        content="⏳ **Combate encerrado por inatividade.** Seus status atuais foram mantidos no banco.",
                        view=None,
                    )
                except Exception:
                    pass

    def atualizar_estado_botoes(self):
        j = self.estado.jogador
        self.btn_magia.disabled = j.get("mana_atual", 0) < self.estado.custo_mana
        self.btn_habilidade.disabled = (
            j.get("estamina_atual", 0) < self.estado.habilidade_info["custo"]
        )

    @discord.ui.button(
        label="Ataque", emoji="⚔️", style=discord.ButtonStyle.danger, row=0
    )
    async def btn_ataque(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._processar_turno(interaction, "ataque")

    @discord.ui.button(
        label="Magia", emoji="🔮", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_magia(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._processar_turno(interaction, "magia")

    @discord.ui.button(
        label="Habilidade", emoji="⚡", style=discord.ButtonStyle.success, row=0
    )
    async def btn_habilidade(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._processar_turno(interaction, "habilidade")

    @discord.ui.button(
        label="Itens", emoji="🎒", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_itens(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if self._trava.locked() or self.estado.encerrado:
            await interaction.response.defer()
            return

        inv = self.estado.jogador.get("inventario", {})
        total_disponivel = sum(inv.get(k, 0) for k in ITENS_COMBATE)
        if total_disponivel <= 0:
            await interaction.response.send_message(
                "🎒 Sua mochila está sem suprimentos de batalha no momento!",
                ephemeral=True,
            )
            return

        await interaction.response.edit_message(view=ViewItensCombate(self))

    @discord.ui.button(
        label="Fugir", emoji="🏃", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_fugir(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._processar_turno(interaction, "fugir")

    async def usar_item_combate(
        self, interaction: discord.Interaction, item_id: str
    ):
        await self._processar_turno(interaction, "item", item_id=item_id)

    async def _processar_turno(
        self,
        interaction: discord.Interaction,
        acao: str,
        item_id: Optional[str] = None,
    ):
        if self._trava.locked() or self.estado.encerrado:
            await interaction.response.defer()
            return

        async with self._trava:
            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível no momento.", ephemeral=True
                )
                return

            j = self.estado.jogador
            ini = self.estado.inimigo
            iniciar_sessao_combate(self.autor_id)

            if acao == "magia" and j["mana_atual"] < self.estado.custo_mana:
                await interaction.response.send_message(
                    f"💧 Mana insuficiente! Você precisa de `{self.estado.custo_mana}` Mana.",
                    ephemeral=True,
                )
                return

            if (
                acao == "habilidade"
                and j["estamina_atual"] < self.estado.habilidade_info["custo"]
            ):
                await interaction.response.send_message(
                    f"⚡ Estamina insuficiente! Você precisa de `{self.estado.habilidade_info['custo']}` Estamina.",
                    ephemeral=True,
                )
                return

            await interaction.response.defer()

            # 1. AÇÃO DO JOGADOR
            if acao == "fugir":
                agi_jog = j.get("agilidade", 10)
                bonus_fuga = 0.12 if self.estado.turnos_shamak > 0 else 0.0
                if self.estado.protecao_id == "evasao_vento":
                    bonus_fuga += 0.15
                chance_fuga = max(
                    0.20,
                    min(
                        0.92,
                        0.48 + ((agi_jog - ini["agilidade"]) * 0.025) + bonus_fuga,
                    ),
                )
                if random.random() < chance_fuga:
                    self.estado.encerrado = True
                    self.stop()
                    encerrar_sessao_combate(self.autor_id)
                    await db.jogadores.update_one(
                        {"_id": self.autor_id},
                        {
                            "$set": {
                                "hp_atual": j["hp_atual"],
                                "mana_atual": j["mana_atual"],
                                "estamina_atual": j["estamina_atual"],
                            }
                        },
                    )
                    embed_fuga = discord.Embed(
                        title="🏃 Fuga Bem-Sucedida!",
                        description=(
                            f"Você recuou rapidamente e despistou {ini['emoji']} **{ini['nome']}**!\n\n"
                            f"❤️ HP: **{j['hp_atual']}/{j['hp_max']}** • "
                            f"💧 Mana: **{j['mana_atual']}/{j['mana_max']}** • "
                            f"⚡ Estamina: **{j['estamina_atual']}/{j['estamina_max']}**"
                        ),
                        color=0x95A5A6,
                    )
                    precisa_curar = (
                        j["hp_atual"] < j["hp_max"]
                        or j["mana_atual"] < j["mana_max"]
                        or j["estamina_atual"] < j["estamina_max"]
                    )
                    await interaction.edit_original_response(
                        embed=embed_fuga,
                        view=ViewPosCombate(
                            self.autor_id,
                            self.estado.regiao_chave,
                            j.get("pontos_livres", 0),
                            precisa_curar,
                        ),
                    )
                    return
                else:
                    self.estado.registrar_log(
                        f"🏃 Você tentou fugir, mas {ini['emoji']} **{ini['nome']}** bloqueou sua saída!"
                    )

            elif acao == "ataque":
                atq = self.estado.obter_atq_efetivo()
                def_ini = ini["defesa"] * (
                    0.75 if self.estado.turnos_shamak > 0 else 1.0
                )
                crit = self.estado.rolar_critico()
                fator_def = (
                    0.18
                    if (crit and self.estado.autoridade_bruxa == "typhon")
                    else 0.38
                )
                mult = random.uniform(0.92, 1.10) * (
                    self.estado.mult_critico(1.60) if crit else 1.0
                )
                dano = max(1, round((atq * mult) - (def_ini * fator_def)))
                ini["hp_atual"] = max(0, ini["hp_atual"] - dano)

                rec_est = min(j["estamina_max"] - j["estamina_atual"], 8)
                rec_mana = min(j["mana_max"] - j["mana_atual"], 3)
                j["estamina_atual"] += rec_est
                j["mana_atual"] += rec_mana

                txt_crit = " 💥 **CRÍTICO!**" if crit else ""
                self.estado.registrar_log(
                    f"⚔️ Você atacou causando **{dano}** de dano!{txt_crit} *(`+{rec_est}` ⚡)*"
                )
                self.estado.aplicar_pos_golpe_autoridade(dano)

            elif acao == "magia":
                self.estado.usou_magia = True
                custo = self.estado.custo_mana
                j["mana_atual"] = max(0, j["mana_atual"] - custo)

                elem = j.get("elemento", "fogo")
                esp = float(j.get("espirito", 12))
                atq_base = float(j.get("ataque", 10))
                poder_mag = ((esp * 1.35) + (atq_base * 0.45)) * self.estado.bonus_dano_global(
                    fisico_ou_hab=False
                )

                if j.get("raca") == "meio_elfo":
                    poder_mag *= 1.15
                if self.estado.turnos_yang > 0:
                    poder_mag *= 1.15
                if self.estado.protecao_id == "artes_espirituais":
                    poder_mag *= 1.0 + (0.10 + self.estado.protecao_nivel * 0.03)

                def_ini = ini["defesa"] * (
                    0.75 if self.estado.turnos_shamak > 0 else 1.0
                )
                variacao = random.uniform(0.95, 1.10)
                dano_mag = 0

                if elem == "fogo":
                    dano_mag = max(
                        2, round((poder_mag * 1.36 * variacao) - (def_ini * 0.24))
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_mag)
                    self.estado.registrar_log(
                        f"🔥 **Goa!** Chamas explosivas causaram **{dano_mag}** de dano mágico!"
                    )

                elif elem == "agua":
                    dano_mag = max(
                        1, round((poder_mag * 0.95 * variacao) - (def_ini * 0.25))
                    )
                    cura_bruta = ((j["hp_max"] * 0.20) + (esp * 1.25)) * self.estado.mult_cura()
                    cura = max(15, round(cura_bruta))
                    cura_real = min(j["hp_max"] - j["hp_atual"], cura)
                    j["hp_atual"] += cura_real
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_mag)
                    self.estado.registrar_log(
                        f"💧 **Huma!** Cristais d'água causaram **{dano_mag}** de dano e curaram **+{cura_real} HP**!"
                    )

                elif elem == "vento":
                    crit = self.estado.rolar_critico(bonus_extra=0.15)
                    mult_c = self.estado.mult_critico(1.50) if crit else 1.0
                    dano_mag = max(
                        2,
                        round(
                            (poder_mag * 1.20 * variacao * mult_c)
                            - (def_ini * 0.10)
                        ),
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_mag)
                    txt_c = " 💥 **CRÍTICO!**" if crit else ""
                    self.estado.registrar_log(
                        f"🌪️ **Fura!** Lâminas de ar perfuraram a defesa causando **{dano_mag}** de dano!{txt_c}"
                    )

                elif elem == "terra":
                    dano_mag = max(
                        1, round((poder_mag * 1.12 * variacao) - (def_ini * 0.25))
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_mag)
                    self.estado.barreira_terra = True
                    self.estado.registrar_log(
                        f"🪨 **Dona!** Estacas causaram **{dano_mag}** de dano e ergueram uma **Barreira (-45% dano)**!"
                    )

                elif elem == "yin":
                    dano_mag = max(
                        1, round((poder_mag * 1.06 * variacao) - (def_ini * 0.22))
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_mag)
                    self.estado.turnos_shamak = 2
                    self.estado.registrar_log(
                        f"🌑 **Shamak!** Névoa escura causou **{dano_mag}** de dano e cegou o inimigo por **2 turnos**!"
                    )

                else:  # yang
                    dano_mag = max(
                        2, round((poder_mag * 1.18 * variacao) - (def_ini * 0.22))
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_mag)
                    self.estado.turnos_yang = 3
                    self.estado.registrar_log(
                        f"☀️ **Jiwald!** Feixe de luz causou **{dano_mag}** de dano e ativou **+20% ATQ/DEF**!"
                    )

                self.estado.aplicar_pos_golpe_autoridade(dano_mag)

            elif acao == "habilidade":
                self.estado.usou_habilidade = True
                hab = self.estado.habilidade_info
                j["estamina_atual"] = max(0, j["estamina_atual"] - hab["custo"])
                raca = j.get("raca", "humano")
                atq = self.estado.obter_atq_efetivo()
                def_ini = ini["defesa"] * (
                    0.75 if self.estado.turnos_shamak > 0 else 1.0
                )
                dano_hab = 0

                if raca == "humano":
                    dano_hab = max(
                        2,
                        round(
                            (atq * 1.25 * random.uniform(0.95, 1.08))
                            - (def_ini * 0.32)
                        ),
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_hab)
                    self.estado.turnos_cavaleiro = 3
                    self.estado.registrar_log(
                        f"🛡️ **Postura de Cavaleiro!** Golpe tático de **{dano_hab}** de dano e **+35% DEF**!"
                    )

                elif raca == "meio_elfo":
                    esp = float(j.get("espirito", 16)) * self.estado.bonus_dano_global(
                        fisico_ou_hab=True
                    )
                    poder = (esp + atq) * 0.95
                    dano_hab = max(
                        2,
                        round(
                            (poder * random.uniform(0.95, 1.08))
                            - (def_ini * 0.25)
                        ),
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_hab)
                    rec_mana = max(18, round(j["mana_max"] * 0.28))
                    rec_real = min(j["mana_max"] - j["mana_atual"], rec_mana)
                    j["mana_atual"] += rec_real
                    self.estado.registrar_log(
                        f"✨ **Ressonância Espiritual!** Espíritos causaram **{dano_hab}** de dano e restauraram **+{rec_real} Mana**!"
                    )

                elif raca == "oni":
                    hp_baixo = j["hp_atual"] < (j["hp_max"] * 0.5)
                    mult_oni = 1.65 if hp_baixo else 1.45
                    self.estado.turnos_chifre = 3
                    dano_hab = max(
                        3,
                        round(
                            (atq * mult_oni * random.uniform(0.95, 1.10))
                            - (def_ini * 0.30)
                        ),
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_hab)
                    self.estado.registrar_log(
                        f"👹 **Chifre Desperto!** Golpe devastador de **{dano_hab}** de dano e **+25% ATQ**!"
                    )

                else:  # homem_fera
                    crit = self.estado.rolar_critico(bonus_extra=0.30)
                    mult_c = self.estado.mult_critico(1.55) if crit else 1.0
                    dano_hab = max(
                        2,
                        round(
                            (atq * 1.32 * mult_c * random.uniform(0.95, 1.08))
                            - (def_ini * 0.30)
                        ),
                    )
                    ini["hp_atual"] = max(0, ini["hp_atual"] - dano_hab)
                    self.estado.reflexo_selvagem = True
                    txt_c = " 💥 **CRÍTICO!**" if crit else ""
                    self.estado.registrar_log(
                        f"🐾 **Investida Selvagem!** Ataque duplo de **{dano_hab}** de dano{txt_c} e **+35% Esquiva**!"
                    )

                self.estado.aplicar_pos_golpe_autoridade(dano_hab)

            elif acao == "item" and item_id in ITENS_COMBATE:
                inv = j.setdefault("inventario", {})
                if inv.get(item_id, 0) <= 0:
                    await interaction.followup.send(
                        "⚠️ Você não possui mais este item!", ephemeral=True
                    )
                    self.atualizar_estado_botoes()
                    await interaction.edit_original_response(
                        embed=criar_embed_combate(self.estado), view=self
                    )
                    return

                self.estado.usou_item = True
                inv[item_id] -= 1
                info_item = ITENS_COMBATE[item_id]
                mult_c = self.estado.mult_cura()

                if item_id == "appa":
                    ganho = max(45, round(j["hp_max"] * 0.40 * mult_c))
                    real = min(j["hp_max"] - j["hp_atual"], ganho)
                    j["hp_atual"] += real
                    self.estado.registrar_log(
                        f"🍎 Você comeu um **{info_item['nome']}** e recuperou **+{real} HP**!"
                    )
                elif item_id == "agua_espiritual":
                    ganho = max(30, round(j["mana_max"] * 0.45 * mult_c))
                    real = min(j["mana_max"] - j["mana_atual"], ganho)
                    j["mana_atual"] += real
                    self.estado.registrar_log(
                        f"💧 Você bebeu **{info_item['nome']}** e recuperou **+{real} Mana**!"
                    )
                elif item_id == "biscoito_viajante":
                    ganho = max(30, round(j["estamina_max"] * 0.60))
                    real = min(j["estamina_max"] - j["estamina_atual"], ganho)
                    j["estamina_atual"] += real
                    self.estado.registrar_log(
                        f"🥖 Você consumiu **{info_item['nome']}** e recuperou **+{real} Estamina**!"
                    )
                elif item_id == "pedra_magica":
                    g_mana = max(15, round(j["mana_max"] * 0.25))
                    g_est = max(15, round(j["estamina_max"] * 0.25))
                    r_mana = min(j["mana_max"] - j["mana_atual"], g_mana)
                    r_est = min(j["estamina_max"] - j["estamina_atual"], g_est)
                    j["mana_atual"] += r_mana
                    j["estamina_atual"] += r_est
                    self.estado.registrar_log(
                        f"💎 Você drenou uma **Pedra Mágica** (`+{r_mana} Mana` e `+{r_est} Estamina`)!"
                    )

                await db.jogadores.update_one(
                    {"_id": self.autor_id},
                    {"$set": {f"inventario.{item_id}": inv[item_id]}},
                )

            # 2. VERIFICAR VITÓRIA
            if ini["hp_atual"] <= 0:
                await self._finalizar_vitoria(interaction, db)
                return

            # 3. TURNO DA MABESTA
            aut_b = self.estado.autoridade_bruxa
            aut_nv = self.estado.autoridade_nivel
            p_id = self.estado.protecao_id
            p_nv = self.estado.protecao_nivel

            chance_previsao = 0.0
            if self.estado.evangelho_desperto:
                chance_previsao = 0.12
                if aut_b == "echidna":
                    chance_previsao += 0.04 + (aut_nv * 0.01)

            chance_hesitacao_carmilla = (
                (0.10 + aut_nv * 0.02) if aut_b == "carmilla" else 0.0
            )

            precisao_ini = 0.92 - (0.35 if self.estado.turnos_shamak > 0 else 0.0)
            agi_jog = j.get("agilidade", 10)
            esq_base = (
                0.04
                + (0.06 if j.get("raca") == "homem_fera" else 0.0)
                + (agi_jog * 0.0035)
                + ((0.07 + p_nv * 0.02) if p_id == "evasao_vento" else 0.0)
            )
            bonus_mem_esq = (
                (0.18 if aut_b == "satella" else 0.12)
                if self.estado.memoria_ativa
                else 0.0
            )
            esq_total = min(
                0.80,
                min(0.45, esq_base)
                + bonus_mem_esq
                + (0.35 if self.estado.reflexo_selvagem else 0.0),
            )
            self.estado.reflexo_selvagem = False

            if self.estado.primeira_visao_disponivel:
                self.estado.primeira_visao_disponivel = False
                self.estado.registrar_log(
                    f"⚡ **Primeira Visão!** Você antecipou perfeitamente o 1º ataque de {ini['emoji']} **{ini['nome']}**!"
                )
            elif chance_hesitacao_carmilla > 0 and random.random() < chance_hesitacao_carmilla:
                self.estado.registrar_log(
                    f"🌹 Cativado pela **Noiva Sem Rosto**, {ini['emoji']} **{ini['nome']}** hesitou e perdeu o ataque!"
                )
            elif chance_previsao > 0 and random.random() < chance_previsao:
                self.estado.registrar_log(
                    f"📖 **Previsão do Evangelho!** Você leu o futuro nas páginas negras e anulou o golpe inimigo!"
                )
            elif random.random() > precisao_ini:
                self.estado.registrar_log(
                    f"🌑 Desorientado, {ini['emoji']} **{ini['nome']}** errou o ataque na névoa!"
                )
            elif random.random() < esq_total:
                self.estado.registrar_log(
                    f"💨 Você esquivou com agilidade do golpe de {ini['emoji']} **{ini['nome']}**!"
                )
            else:
                def_jog = self.estado.obter_def_efetiva()
                atq_ini = float(ini["ataque"])
                if aut_b == "carmilla":
                    atq_ini *= max(0.65, 1.0 - (0.08 + aut_nv * 0.02))

                dano_bruto = (atq_ini * random.uniform(0.90, 1.12)) - (
                    def_jog * 0.38
                )
                if aut_b == "echidna":
                    dano_bruto *= max(0.65, 1.0 - (0.08 + aut_nv * 0.02))
                elif p_id == "manipulacao_maju":
                    dano_bruto *= max(0.65, 1.0 - (0.08 + p_nv * 0.02))

                dano_ini = max(1, round(dano_bruto))
                txt_barreira = ""
                if self.estado.barreira_terra:
                    dano_ini = max(1, round(dano_ini * 0.55))
                    self.estado.barreira_terra = False
                    txt_barreira = " *(🪨 Barreira absorveu 45%!)*"

                j["hp_atual"] = max(0, j["hp_atual"] - dano_ini)
                self.estado.registrar_log(
                    f"🩸 {ini['emoji']} **{ini['nome']}** atacou causando **{dano_ini}** de dano!{txt_barreira}"
                )

            # 4. VERIFICAR DERROTA (COM FÊNIX / PANDORA ANTES DO RETORNO PELA MORTE)
            if j["hp_atual"] <= 0:
                if not self.estado.reviveu_luta:
                    if p_id == "fenix":
                        self.estado.reviveu_luta = True
                        hp_renascido = max(
                            15, round(j["hp_max"] * (0.25 + p_nv * 0.05))
                        )
                        j["hp_atual"] = hp_renascido
                        self.estado.registrar_log(
                            f"🔥 **Proteção Divina da Fênix!** Chamas douradas ergueram você com **{hp_renascido} HP**!"
                        )
                    elif aut_b == "pandora":
                        chance_pandora = min(0.95, 0.45 + aut_nv * 0.10)
                        if random.random() < chance_pandora:
                            self.estado.reviveu_luta = True
                            hp_reescrito = max(
                                15, round(j["hp_max"] * (0.20 + aut_nv * 0.03))
                            )
                            j["hp_atual"] = hp_reescrito
                            self.estado.registrar_log(
                                f"🕊️ **Vanglória de Pandora!** *\"Sua morte jamais ocorreu.\"* Fenômeno reescrito (**{hp_reescrito} HP**)!"
                            )

                if j["hp_atual"] <= 0:
                    await self._acionar_retorno_pela_morte(interaction, db)
                    return

            # 5. FIM DE TURNO (REGENERAÇÃO PASSIVA & CONTADORES)
            if j.get("raca") == "meio_elfo" and j["mana_atual"] < j["mana_max"]:
                regen_elfo = min(
                    j["mana_max"] - j["mana_atual"],
                    4 + (j.get("nivel", 1) // 5),
                )
                if regen_elfo > 0:
                    j["mana_atual"] += regen_elfo

            if aut_b == "echidna" and j["mana_atual"] < j["mana_max"]:
                regen_ech = min(j["mana_max"] - j["mana_atual"], 2 + aut_nv)
                j["mana_atual"] += regen_ech

            if p_id == "agua_curativa" and j["hp_atual"] < j["hp_max"]:
                regen_agua = max(
                    2, round(j["hp_max"] * (0.03 + p_nv * 0.01))
                )
                real_agua = min(j["hp_max"] - j["hp_atual"], regen_agua)
                if real_agua > 0:
                    j["hp_atual"] += real_agua

            if self.estado.turnos_shamak > 0:
                self.estado.turnos_shamak -= 1
            if self.estado.turnos_yang > 0:
                self.estado.turnos_yang -= 1
            if self.estado.turnos_cavaleiro > 0:
                self.estado.turnos_cavaleiro -= 1
            if self.estado.turnos_chifre > 0:
                self.estado.turnos_chifre -= 1

            self.estado.turno += 1

            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$set": {
                        "hp_atual": j["hp_atual"],
                        "mana_atual": j["mana_atual"],
                        "estamina_atual": j["estamina_atual"],
                    }
                },
            )

            self.atualizar_estado_botoes()
            embed = criar_embed_combate(self.estado)
            await interaction.edit_original_response(embed=embed, view=self)

    async def _finalizar_vitoria(self, interaction: discord.Interaction, db):
        self.estado.encerrado = True
        self.stop()
        encerrar_sessao_combate(self.autor_id)

        j = self.estado.jogador
        ini = self.estado.inimigo
        reg = self.estado.regiao

        mult_recompensa = 1.0
        notas_bonus = []
        if j.get("raca") == "humano":
            mult_recompensa += 0.10
            notas_bonus.append("👤 Versatilidade `+10%`")
        if self.estado.protecao_id == "sol_nascente":
            b_sol = 0.08 + (self.estado.protecao_nivel * 0.02)
            mult_recompensa += b_sol
            notas_bonus.append(f"☀️ Bênção do Sol `+{round(b_sol * 100)}%`")
        if self.estado.risco_alto:
            mult_recompensa += 0.25
            notas_bonus.append("⚠️ Área Perigosa `+25%`")

        xp_ganho = round(ini["xp"] * mult_recompensa)
        moedas_ganhas = round(ini["moedas"] * mult_recompensa)

        inv = j.setdefault("inventario", {})
        drops_texto = []

        bonus_pedra_maju = (
            0.12 if self.estado.protecao_id == "manipulacao_maju" else 0.0
        )
        chance_pedra = (
            reg["chance_pedra"]
            + (0.22 if ini["raro"] else 0.0)
            + bonus_pedra_maju
        )
        if random.random() < chance_pedra:
            qtd_pedra = 2 if (ini["raro"] and random.random() < 0.4) else 1
            inv["pedra_magica"] = inv.get("pedra_magica", 0) + qtd_pedra
            drops_texto.append(f"💎 **+{qtd_pedra}x Pedra Mágica Bruta**")

        if random.random() < 0.24:
            suprimento = random.choice(
                ["appa", "agua_espiritual", "biscoito_viajante"]
            )
            inv[suprimento] = inv.get(suprimento, 0) + 1
            info_s = ITENS_COMBATE[suprimento]
            drops_texto.append(f"{info_s['emoji']} **+1x {info_s['nome']}**")

        # Integração com Evangelho & Provações de Od Laguna
        ev_atualizado = None
        campo_missao = None
        nova_missao = None
        texto_missao = None
        atalho_poder = None

        try:
            import evangelho as mod_ev

            ev_atualizado, drop_ev_txt = mod_ev.processar_drop_evangelho_combate(
                j, ini
            )
            if drop_ev_txt:
                drops_texto.append(drop_ev_txt)
                atalho_poder = "evangelho"

            (
                campo_missao,
                nova_missao,
                texto_missao,
            ) = mod_ev.verificar_progresso_missao_combate(
                j,
                self.estado.regiao_chave,
                ini,
                self.estado.usou_magia,
                self.estado.usou_habilidade,
                self.estado.usou_item,
            )
            if nova_missao and nova_missao.get("progresso", 0) >= nova_missao.get(
                "meta", 1
            ):
                atalho_poder = (
                    "evangelho" if self.estado.eh_bispo else "bencao"
                )
        except Exception:
            pass

        nivel_atual = j.get("nivel", 1)
        xp_total = j.get("xp", 0) + xp_ganho
        moedas_total = j.get("moedas", 0) + moedas_ganhas

        niveis_subidos = 0
        while xp_total >= (nivel_atual * 100):
            xp_total -= nivel_atual * 100
            nivel_atual += 1
            niveis_subidos += 1

        pontos_ganhos = niveis_subidos * PONTOS_POR_NIVEL
        pontos_livres = j.get("pontos_livres", 0) + pontos_ganhos

        hp_max = j["hp_max"] + (niveis_subidos * 5)
        mana_max = j["mana_max"] + (niveis_subidos * 3)
        est_max = j["estamina_max"] + (niveis_subidos * 2)

        if niveis_subidos > 0:
            hp_atual = min(
                hp_max, j["hp_atual"] + max(20, (hp_max - j["hp_atual"]) // 2)
            )
            mana_atual = min(
                mana_max,
                j["mana_atual"] + max(15, (mana_max - j["mana_atual"]) // 2),
            )
            est_atual = min(
                est_max,
                j["estamina_atual"]
                + max(15, (est_max - j["estamina_atual"]) // 2),
            )
        else:
            hp_atual = j["hp_atual"]
            mana_atual = j["mana_atual"]
            est_atual = j["estamina_atual"]

        set_doc = {
            "nivel": nivel_atual,
            "xp": xp_total,
            "moedas": moedas_total,
            "pontos_livres": pontos_livres,
            "hp_max": hp_max,
            "hp_atual": hp_atual,
            "mana_max": mana_max,
            "mana_atual": mana_atual,
            "estamina_max": est_max,
            "estamina_atual": est_atual,
            "inventario": inv,
        }
        if ev_atualizado is not None:
            set_doc["evangelho"] = ev_atualizado
        if campo_missao and nova_missao is not None:
            set_doc[campo_missao] = nova_missao

        unset_doc = {}
        if self.estado.memoria_ativa:
            unset_doc["memoria_morte"] = ""

        operacao = {"$set": set_doc}
        if unset_doc:
            operacao["$unset"] = unset_doc

        await db.jogadores.update_one({"_id": self.autor_id}, operacao)

        bloco_bonus = f" *({' • '.join(notas_bonus)})*" if notas_bonus else ""
        bloco_drops = (
            "\n🎁 **Drops Obtidos:** " + " | ".join(drops_texto)
            if drops_texto
            else ""
        )
        bloco_missao = f"\n{texto_missao}" if texto_missao else ""
        bloco_levelup = (
            f"\n\n🎉 **LEVEL UP! Você alcançou o Nível {nivel_atual}!**\n"
            f"✨ Ganhou **`+{pontos_ganhos}` Pontos de Atributo** para distribuir!"
            if niveis_subidos > 0
            else ""
        )

        embed_vitoria = discord.Embed(
            title=f"🏆 Vitória em {reg['nome']}!",
            description=(
                f"Você derrotou {ini['emoji']} **{ini['nome']}** (Nv. {ini['nivel']}) em **{self.estado.turno}** turno(s)!\n\n"
                f"✨ **XP Ganho:** `+{xp_ganho}` (`{xp_total}/{nivel_atual * 100} XP`){bloco_bonus}\n"
                f"🪙 **Moedas:** `+{moedas_ganhas}` (Total: `{moedas_total}`)"
                f"{bloco_drops}"
                f"{bloco_missao}"
                f"{bloco_levelup}\n\n"
                f"❤️ HP: **{hp_atual}/{hp_max}** • "
                f"💧 Mana: **{mana_atual}/{mana_max}** • "
                f"⚡ Estamina: **{est_atual}/{est_max}**"
            ),
            color=0xF1C40F if niveis_subidos > 0 else 0x2ECC71,
        )

        precisa_curar = (
            hp_atual < hp_max or mana_atual < mana_max or est_atual < est_max
        )
        await interaction.edit_original_response(
            embed=embed_vitoria,
            view=ViewPosCombate(
                self.autor_id,
                self.estado.regiao_chave,
                pontos_livres,
                precisa_curar,
                atalho_poder=atalho_poder,
            ),
        )

    async def _acionar_retorno_pela_morte(
        self, interaction: discord.Interaction, db
    ):
        self.estado.encerrado = True
        self.stop()
        encerrar_sessao_combate(self.autor_id)

        j = self.estado.jogador
        ini = self.estado.inimigo

        moedas_atuais = j.get("moedas", 0)
        perda_moedas = round(moedas_atuais * 0.15)
        moedas_restantes = max(0, moedas_atuais - perda_moedas)

        mortes = j.get("mortes", 0) + 1
        miasma = j.get("miasma", 0) + 1

        memoria_doc = {
            "alvo": ini["id"],
            "nome": ini["nome"],
        }

        await db.jogadores.update_one(
            {"_id": self.autor_id},
            {
                "$set": {
                    "hp_atual": j["hp_max"],
                    "mana_atual": j["mana_max"],
                    "estamina_atual": j["estamina_max"],
                    "moedas": moedas_restantes,
                    "mortes": mortes,
                    "miasma": miasma,
                    "memoria_morte": memoria_doc,
                }
            },
        )

        bonus_mem_txt = (
            "**`+25% Dano`** e **`+18% Esquiva`** *(Autoridade da Inveja)*"
            if self.estado.autoridade_bruxa == "satella"
            else "**`+15% Dano`** e **`+12% Esquiva`**"
        )

        embed_morte = discord.Embed(
            title="🌑 Retorno através da Morte...",
            description=(
                f"Diante do golpe fatal de {ini['emoji']} **{ini['nome']}**, sua visão escurece...\n"
                "*Mãos sombrias envolvem seu coração e, num ofego gelado, você desperta de volta no último ponto seguro!*\n\n"
                f"❤️ **Corpo Restaurado:** HP, Mana e Estamina voltaram a **100%**.\n"
                f"🪙 **Moedas Perdidas:** `-{perda_moedas}` (Restante: `{moedas_restantes}`)\n"
                f"🌑 **Miasma da Bruxa:** `{miasma}` *(Total de Retornos: `{mortes}`)*\n"
                f"💀 **Memória da Morte Ativada:** Na próxima luta contra **{ini['nome']}**, você terá {bonus_mem_txt}!"
            ),
            color=0x71368A,
        )

        await interaction.edit_original_response(
            embed=embed_morte,
            view=ViewPosCombate(
                self.autor_id,
                self.estado.regiao_chave,
                j.get("pontos_livres", 0),
                precisa_curar=False,
            ),
        )


class ViewAvisoRisco(discord.ui.View):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        regiao_escolhida: str,
        regiao_segura: str,
    ):
        super().__init__(timeout=60)
        self.autor_id = autor_id
        self.jogador = jogador
        self.regiao_escolhida = regiao_escolhida
        self.regiao_segura = regiao_segura
        self._decidido = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem abriu esta caçada pode escolher!", ephemeral=True
            )
            return False
        return True

    async def on_timeout(self):
        if not self._decidido:
            encerrar_sessao_combate(self.autor_id)

    def _rastreio_ativo(self) -> bool:
        ev = self.jogador.get("evangelho") or {}
        return bool(
            self.jogador.get("alinhamento") == "bispo"
            and ev.get("desperto")
            and ev.get("rastrear_anomalias")
        )

    @discord.ui.button(
        label="Avançar Mesmo Assim (+25% XP/Moedas)",
        emoji="⚠️",
        style=discord.ButtonStyle.danger,
    )
    async def btn_arriscar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self._decidido = True
        self.stop()
        inimigo = gerar_inimigo(
            self.regiao_escolhida,
            self.jogador.get("nivel", 1),
            self.jogador.get("miasma", 0),
            rastrear_anomalias=self._rastreio_ativo(),
        )
        estado = EstadoCombate(
            interaction.user,
            self.jogador,
            self.regiao_escolhida,
            inimigo,
            risco_alto=True,
        )
        view = ViewCombate(estado)
        await interaction.response.edit_message(
            embed=criar_embed_combate(estado), view=view
        )
        view.mensagem = interaction.message

    @discord.ui.button(
        label="Ir para Região Recomendada",
        emoji="🌲",
        style=discord.ButtonStyle.success,
    )
    async def btn_segura(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        self._decidido = True
        self.stop()
        inimigo = gerar_inimigo(
            self.regiao_segura,
            self.jogador.get("nivel", 1),
            self.jogador.get("miasma", 0),
            rastrear_anomalias=self._rastreio_ativo(),
        )
        estado = EstadoCombate(
            interaction.user,
            self.jogador,
            self.regiao_segura,
            inimigo,
            risco_alto=False,
        )
        view = ViewCombate(estado)
        await interaction.response.edit_message(
            embed=criar_embed_combate(estado), view=view
        )
        view.mensagem = interaction.message


async def iniciar_fluxo_cacada(
    interaction: discord.Interaction,
    db,
    regiao_opcao: Optional[str],
    usar_followup: bool = True,
):
    jogador = await db.jogadores.find_one({"_id": interaction.user.id})
    ficha_pronta = bool(
        jogador
        and (
            jogador.get("criacao_concluida")
            or (jogador.get("raca") and jogador.get("elemento"))
        )
    )

    if not ficha_pronta:
        msg = "🏪 Você ainda não despertou sua ficha em Lugunica! Use `/iniciar` para sair da loja de conveniência primeiro."
        if usar_followup:
            await interaction.followup.send(msg)
        else:
            await interaction.response.send_message(msg)
        return

    jogador = await garantir_campos_rpg(db, jogador)

    if jogador.get("hp_atual", 0) <= 0:
        jogador["hp_atual"] = jogador["hp_max"]
        await db.jogadores.update_one(
            {"_id": interaction.user.id},
            {"$set": {"hp_atual": jogador["hp_max"]}},
        )

    nivel_jog = jogador.get("nivel", 1)
    regiao_segura = regiao_recomendada_por_nivel(nivel_jog)
    regiao_chave = regiao_opcao or regiao_segura
    reg_dados = REGIOES[regiao_chave]

    iniciar_sessao_combate(interaction.user.id)

    if nivel_jog < reg_dados["nivel_min"]:
        reg_rec = REGIOES[regiao_segura]
        faixa_txt = (
            f"Nv. {reg_dados['nivel_min']}+"
            if reg_dados["nivel_max"] > 200
            else f"Nv. {reg_dados['nivel_min']}–{reg_dados['nivel_max']}"
        )
        embed_aviso = discord.Embed(
            title=f"⚠️ Aviso de Risco Mortal: {reg_dados['emoji']} {reg_dados['nome']}",
            description=(
                f"Seu nível atual é **Nível {nivel_jog}**, mas **{reg_dados['nome']}** é recomendada para **{faixa_txt}**!\n\n"
                "• Se avançar e vencer, você recebe **`+25% de XP e Moedas`**.\n"
                "• Se cair em batalha, o **Retorno através da Morte** será ativado.\n\n"
                f"💡 *Região recomendada para seu nível:* {reg_rec['emoji']} **{reg_rec['nome']}**"
            ),
            color=0xE67E22,
        )
        view_aviso = ViewAvisoRisco(
            interaction.user.id, jogador, regiao_chave, regiao_segura
        )
        if usar_followup:
            await interaction.followup.send(embed=embed_aviso, view=view_aviso)
        else:
            await interaction.response.send_message(
                embed=embed_aviso, view=view_aviso
            )
        return

    ev = jogador.get("evangelho") or {}
    rastreio_on = bool(
        jogador.get("alinhamento") == "bispo"
        and ev.get("desperto")
        and ev.get("rastrear_anomalias")
    )

    inimigo = gerar_inimigo(
        regiao_chave,
        nivel_jog,
        jogador.get("miasma", 0),
        rastrear_anomalias=rastreio_on,
    )
    estado = EstadoCombate(
        interaction.user, jogador, regiao_chave, inimigo, risco_alto=False
    )
    view_combate = ViewCombate(estado)
    embed_combate = criar_embed_combate(estado)

    if usar_followup:
        msg_enviada = await interaction.followup.send(
            embed=embed_combate, view=view_combate, wait=True
        )
        view_combate.mensagem = msg_enviada
    else:
        await interaction.response.send_message(
            embed=embed_combate, view=view_combate
        )
        view_combate.mensagem = await interaction.original_response()


async def executar_descanso(
    interaction: discord.Interaction, via_botao: bool = False
):
    if usuario_em_combate(interaction.user.id):
        await interaction.response.send_message(
            "⚔️ Você não pode montar acampamento no meio de uma luta!",
            ephemeral=True,
        )
        return

    agora = time.monotonic()
    ultimo = _cooldown_descanso.get(interaction.user.id, 0.0)
    restante = COOLDOWN_DESCANSO - (agora - ultimo)
    if restante > 0:
        await interaction.response.send_message(
            f"🏕️ Você descansou há pouco tempo! Aguarde `{restante:.0f}s` para descansar novamente (ou use um Appa em combate).",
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
    jogador = await db.jogadores.find_one({"_id": interaction.user.id})
    if not jogador or not (
        jogador.get("criacao_concluida")
        or (jogador.get("raca") and jogador.get("elemento"))
    ):
        await interaction.followup.send(
            "🏪 Use `/iniciar` para despertar seu personagem em Lugunica primeiro!"
        )
        return

    jogador = await garantir_campos_rpg(db, jogador)
    _cooldown_descanso[interaction.user.id] = time.monotonic()

    await db.jogadores.update_one(
        {"_id": interaction.user.id},
        {
            "$set": {
                "hp_atual": jogador["hp_max"],
                "mana_atual": jogador["mana_max"],
                "estamina_atual": jogador["estamina_max"],
            }
        },
    )

    embed = discord.Embed(
        title="🏕️ Acampamento em Lugunica",
        description=(
            "Você parou em um abrigo seguro, estabilizou seu Portão mágico e recuperou o fôlego.\n\n"
            f"❤️ **HP:** `{jogador['hp_max']}/{jogador['hp_max']}`\n"
            f"💧 **Mana:** `{jogador['mana_max']}/{jogador['mana_max']}`\n"
            f"⚡ **Estamina:** `{jogador['estamina_max']}/{jogador['estamina_max']}`"
        ),
        color=0x2ECC71,
    )

    if via_botao:
        await interaction.followup.send(embed=embed)
    else:
        await interaction.followup.send(embed=embed)


class Combate(commands.Cog):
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
        name="cacar",
        description="Explore uma região de Lugunica e enfrente Mabestas por XP, Moedas e Drops",
    )
    @app_commands.describe(
        regiao="Escolha a região de caça (se deixar vazio, vai na recomendada para seu nível)"
    )
    @app_commands.choices(
        regiao=[
            app_commands.Choice(
                name="🌲 Floresta de Arlam (Nv. 1–12)", value="arlam"
            ),
            app_commands.Choice(
                name="🛤️ Estrada de Lugunica / Capital (Nv. 13–24)",
                value="estrada",
            ),
            app_commands.Choice(
                name="⛩️ Santuário (Nv. 25–44)", value="santuario"
            ),
            app_commands.Choice(
                name="🌊 Pristella (Nv. 45–69)", value="pristella"
            ),
            app_commands.Choice(
                name="🏜️ Dunas de Augria (Nv. 70+)", value="augria"
            ),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def cacar(
        self,
        interaction: discord.Interaction,
        regiao: Optional[app_commands.Choice[str]] = None,
    ):
        if usuario_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você já tem uma batalha em andamento! Finalize ou fuja dela antes de iniciar outra.",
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
        regiao_valor = regiao.value if regiao else None

        try:
            await iniciar_fluxo_cacada(
                interaction, db, regiao_valor, usar_followup=True
            )
        except Exception as erro:
            encerrar_sessao_combate(interaction.user.id)
            await interaction.followup.send(
                f"⚠️ Ocorreu um erro ao iniciar a caçada: `{erro}`"
            )

    @app_commands.command(
        name="descansar",
        description="Monte acampamento para restaurar HP, Mana e Estamina fora de combate",
    )
    @app_commands.checks.cooldown(1, 5.0, key=lambda i: i.user.id)
    async def descansar(self, interaction: discord.Interaction):
        await executar_descanso(interaction, via_botao=False)


async def setup(bot: commands.Bot):
    await bot.add_cog(Combate(bot))
