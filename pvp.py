import asyncio
import os
import random
import sys
import time
from typing import Dict, List, Optional, Set, Tuple

import discord
from discord import app_commands
from discord.ext import commands
from motor.motor_asyncio import AsyncIOMotorClient

try:
    from database import db as _db_externo
except ImportError:
    _db_externo = None

_cliente_mongo: Optional[AsyncIOMotorClient] = None

GLORIA_INICIAL = 1000
GLORIA_MINIMA = 800
APOSTA_MAXIMA = 5000
TIMEOUT_CONVITE_SEG = 90.0
TIMEOUT_ARENA_SEG = 150.0
LIMITE_AFK_WO_SEG = 60.0
COOLDOWN_COLISEU_SOLO = 30.0

_sessoes_pvp_ativas: Dict[int, float] = {}
_cooldown_coliseu: Dict[int, float] = {}
_historico_anti_boost: Dict[Tuple[int, int], List[float]] = {}

RELIQUIAS_COLISEU = {
    "insignia_coliseu": {
        "nome": "Insígnia de Cristal do Coliseu",
        "emoji": "🏅",
        "slot": "amuleto",
        "nivel_min": 15,
        "preco": 4200,
        "pedras": 0,
        "alinhamento": "exclusivo_evento",
        "bonus": {"ataque": 15, "espirito": 15, "agilidade": 11, "hp_max": 65},
        "descricao": "Troféu oficial concedido aos gladiadores que alcançaram a Liga Cristal na Arena Real.",
    },
    "espada_campea_coliseu": {
        "nome": "Lâmina Suprema do Campeão Dracônico",
        "emoji": "👑",
        "slot": "arma",
        "nivel_min": 35,
        "preco": 8200,
        "pedras": 0,
        "alinhamento": "exclusivo_evento",
        "bonus": {"ataque": 36, "espirito": 28, "agilidade": 16, "defesa": 14},
        "descricao": "Arma lendária forjada para os soberanos invictos do Coliseu de Lugunica.",
    },
}

LIGAS_COLISEU = [
    {
        "id": "bronze",
        "nome": "Bronze",
        "emoji": "🥉",
        "gloria_min": 0,
        "cor": 0xCD7F32,
        "premio": None,
    },
    {
        "id": "prata",
        "nome": "Prata",
        "emoji": "🥈",
        "gloria_min": 1150,
        "cor": 0x95A5A6,
        "premio": {"moedas": 450, "pedras": 3, "especiais": 0, "reliquia": None},
    },
    {
        "id": "ouro",
        "nome": "Ouro",
        "emoji": "🥇",
        "gloria_min": 1350,
        "cor": 0xF1C40F,
        "premio": {"moedas": 950, "pedras": 6, "especiais": 1, "reliquia": None},
    },
    {
        "id": "cristal",
        "nome": "Cristal",
        "emoji": "💎",
        "gloria_min": 1600,
        "cor": 0x3498DB,
        "premio": {
            "moedas": 1800,
            "pedras": 10,
            "especiais": 1,
            "reliquia": "insignia_coliseu",
        },
    },
    {
        "id": "mestre",
        "nome": "Mestre Espadachim",
        "emoji": "⚔️",
        "gloria_min": 1900,
        "cor": 0x9B59B6,
        "premio": {"moedas": 3200, "pedras": 16, "especiais": 2, "reliquia": None},
    },
    {
        "id": "campeao",
        "nome": "Campeão Dracônico",
        "emoji": "🐉",
        "gloria_min": 2250,
        "cor": 0xE74C3C,
        "premio": {
            "moedas": 5500,
            "pedras": 25,
            "especiais": 3,
            "reliquia": "espada_campea_coliseu",
        },
    },
]

GLADIADORES_NPC = [
    {
        "nome": "Sombra de Julius Juukulius",
        "raca": "humano",
        "elemento": "yang",
        "alinhamento": "cidadao",
        "acampamento": "anastasia",
    },
    {
        "nome": "Sombra de Elsa Granhiert",
        "raca": "humano",
        "elemento": "yin",
        "alinhamento": "bispo",
        "bruxa": "carmilla",
    },
    {
        "nome": "Sombra de Wilhelm van Astrea",
        "raca": "humano",
        "elemento": "vento",
        "alinhamento": "cidadao",
        "acampamento": "crusch",
    },
    {
        "nome": "Sombra de Garfiel Tinsel",
        "raca": "homem_fera",
        "elemento": "terra",
        "alinhamento": "cidadao",
        "acampamento": "emilia",
    },
    {
        "nome": "Sombra de Ram Carmesim",
        "raca": "oni",
        "elemento": "vento",
        "alinhamento": "cidadao",
        "acampamento": "emilia",
    },
]

HABILIDADES_RACA_PVP = {
    "humano": {"nome": "Postura de Cavaleiro", "emoji": "🛡️", "custo": 20},
    "meio_elfo": {"nome": "Ressonância Espiritual", "emoji": "✨", "custo": 20},
    "oni": {"nome": "Chifre Desperto", "emoji": "👹", "custo": 25},
    "homem_fera": {"nome": "Investida Selvagem", "emoji": "🐾", "custo": 20},
}

MAGIAS_PVP = {
    "fogo": {"nome": "Goa", "emoji": "🔥"},
    "agua": {"nome": "Huma", "emoji": "💧"},
    "vento": {"nome": "Fura", "emoji": "🌪️"},
    "terra": {"nome": "Dona", "emoji": "🪨"},
    "yin": {"nome": "Shamak", "emoji": "🌑"},
    "yang": {"nome": "Jiwald", "emoji": "☀️"},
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


def usuario_em_pvp(user_id: int) -> bool:
    ts = _sessoes_pvp_ativas.get(user_id)
    if ts is None:
        return False
    if (time.monotonic() - ts) >= (TIMEOUT_ARENA_SEG + 15.0):
        _sessoes_pvp_ativas.pop(user_id, None)
        return False
    return True


def _travar_jogadores_pvp(uids: List[int]):
    agora = time.monotonic()
    for u in uids:
        if u > 0:
            _sessoes_pvp_ativas[u] = agora


def _destravar_jogadores_pvp(uids: List[int]):
    for u in uids:
        _sessoes_pvp_ativas.pop(u, None)


def verificar_em_qualquer_combate(user_id: int) -> bool:
    if usuario_em_pvp(user_id):
        return True
    try:
        import combate
        return combate.usuario_em_combate(user_id)
    except Exception:
        return False


def barra_curta(atual: int, maximo: int, blocos: int = 6) -> str:
    maximo = max(1, maximo)
    atual = max(0, min(atual, maximo))
    cheios = round((atual / maximo) * blocos)
    if atual > 0 and cheios == 0:
        cheios = 1
    return "▰" * cheios + "▱" * (blocos - cheios)


def obter_liga_por_gloria(gloria: int) -> dict:
    atual = LIGAS_COLISEU[0]
    for lg in LIGAS_COLISEU:
        if gloria >= lg["gloria_min"]:
            atual = lg
    return atual


def obter_proxima_liga(gloria: int) -> Optional[dict]:
    for lg in LIGAS_COLISEU:
        if gloria < lg["gloria_min"]:
            return lg
    return None


async def garantir_dados_coliseu(db, jogador: dict) -> dict:
    col = jogador.get("coliseu")
    if not isinstance(col, dict):
        col = {
            "gloria": GLORIA_INICIAL,
            "vitorias": 0,
            "derrotas": 0,
            "streak": 0,
            "melhor_streak": 0,
            "vitorias_x1": 0,
            "vitorias_2v2": 0,
            "vitorias_arena": 0,
            "premios_resgatados": [],
        }
        await db.jogadores.update_one(
            {"_id": jogador["_id"]}, {"$set": {"coliseu": col}}
        )
        jogador = {**jogador, "coliseu": col}
    return jogador


def calcular_delta_elo(gloria_vencedor: float, gloria_perdedor: float) -> Tuple[int, int]:
    esperado = 1.0 / (1.0 + (10.0 ** ((gloria_perdedor - gloria_vencedor) / 400.0)))
    ganho = max(10, min(42, round(32 * (1.0 - esperado))))
    perda = max(8, min(32, round(ganho * 0.78)))
    return ganho, perda


def pode_pontuar_gloria_par(vencedor_id: int, perdedor_id: int) -> bool:
    if perdedor_id <= 0:
        return True
    agora = time.monotonic()
    chave = (vencedor_id, perdedor_id)
    lista = [t for t in _historico_anti_boost.get(chave, []) if (agora - t) < 3600.0]
    if len(lista) >= 3:
        _historico_anti_boost[chave] = lista
        return False
    lista.append(agora)
    _historico_anti_boost[chave] = lista
    return True


# =====================================================================
# LUTADOR E MOTOR UNIFICADO DE ARENA (X1, 2x2 E COLISEU SOLO)
# =====================================================================


class LutadorArena:
    def __init__(
        self,
        doc: dict,
        equipe: str,
        eh_ia: bool = False,
    ):
        self.uid: int = int(doc.get("_id", -1))
        self.nome: str = str(doc.get("nome", "Gladiador"))
        self.equipe: str = equipe  # "azul" ou "vermelha"
        self.eh_ia: bool = eh_ia

        self.raca: str = doc.get("raca", "humano")
        self.elemento: str = doc.get("elemento", "fogo")
        self.alinhamento: str = doc.get("alinhamento", "cidadao")
        self.bruxa: Optional[str] = doc.get("bruxa")
        self.acampamento: Optional[str] = (
            "culto" if self.alinhamento == "bispo" else doc.get("acampamento")
        )
        self.nivel: int = max(1, int(doc.get("nivel", 1)))
        self.miasma: int = int(doc.get("miasma", 0))
        self.gloria: int = int((doc.get("coliseu") or {}).get("gloria", GLORIA_INICIAL))

        # Escala de Arena para lutas de 4 a 7 turnos sem hit-kill no Turno 1
        hp_base_doc = max(80, int(doc.get("hp_max", 100)))
        self.hp_max: int = round(hp_base_doc * 1.42) + 30
        self.hp_atual: int = self.hp_max

        self.mana_max: int = max(40, int(doc.get("mana_max", 60)))
        self.mana_atual: int = self.mana_max

        self.est_max: int = max(45, int(doc.get("estamina_max", 50)))
        self.est_atual: int = self.est_max

        self.ataque: float = max(8.0, float(doc.get("ataque", 12)))
        self.defesa: float = max(6.0, float(doc.get("defesa", 10)))
        self.espirito: float = max(8.0, float(doc.get("espirito", 12)))
        self.agilidade: float = max(8.0, float(doc.get("agilidade", 12)))

        self.autoridade: Optional[dict] = (
            doc.get("autoridade")
            if self.alinhamento == "bispo" and isinstance(doc.get("autoridade"), dict)
            else None
        )
        self.protecao: Optional[dict] = (
            doc.get("protecao_divina")
            if self.alinhamento != "bispo" and isinstance(doc.get("protecao_divina"), dict)
            else None
        )

        self.companheiro: Optional[dict] = None
        try:
            import companheiro as mod_comp
            self.companheiro = mod_comp.obter_companheiro_ativo(doc)
        except Exception:
            pass

        # Estados temporários de batalha
        self.guarda_ativa = False
        self.barreira_terra = False
        self.turnos_yang = 0
        self.turnos_cavaleiro = 0
        self.turnos_chifre = 0
        self.reflexo_selvagem = False
        self.turnos_shamak = 0
        self.reviveu_arena = False
        self.primeira_visao_ok = bool(
            self.protecao and self.protecao.get("id") == "primeira_visao"
        )

    @property
    def vivo(self) -> bool:
        return self.hp_atual > 0

    @property
    def custo_mana(self) -> int:
        base = min(38, 15 + (self.nivel - 1) // 5)
        if self.protecao and self.protecao.get("id") == "artes_espirituais":
            base = max(6, base - (1 + int(self.protecao.get("nivel", 1)) // 2))
        return base

    @property
    def hab_info(self) -> dict:
        return HABILIDADES_RACA_PVP.get(self.raca, HABILIDADES_RACA_PVP["humano"])

    @property
    def mag_info(self) -> dict:
        return MAGIAS_PVP.get(self.elemento, MAGIAS_PVP["fogo"])

    @property
    def aut_bruxa(self) -> Optional[str]:
        if self.autoridade and int(self.autoridade.get("nivel", 0)) >= 1:
            return self.autoridade.get("bruxa") or self.bruxa
        return None

    @property
    def aut_nv(self) -> int:
        return int(self.autoridade.get("nivel", 0)) if self.autoridade else 0

    @property
    def prot_id(self) -> Optional[str]:
        if self.protecao and int(self.protecao.get("nivel", 0)) >= 1:
            return self.protecao.get("id")
        return None

    @property
    def prot_nv(self) -> int:
        return int(self.protecao.get("nivel", 0)) if self.protecao else 0

    def obter_atq_efetivo(self) -> float:
        atq = self.ataque
        if self.raca == "oni" and (self.hp_atual / max(1, self.hp_max)) < 0.50:
            atq *= 1.25
        if self.turnos_chifre > 0:
            atq *= 1.25
        if self.turnos_yang > 0:
            atq *= 1.20
        if self.acampamento == "crusch":
            atq *= 1.07
        elif self.acampamento == "priscilla" and (self.hp_atual / max(1, self.hp_max)) >= 0.70:
            atq *= 1.12
        elif self.acampamento == "culto":
            atq *= 1.08

        if self.aut_bruxa in ("minerva", "satella"):
            atq *= 1.10 + min(0.10, self.miasma * 0.015)
        if self.prot_id == "espadachim":
            atq *= 1.10 + (self.prot_nv * 0.025)
        elif self.prot_id == "sol_nascente":
            atq *= 1.06 + (self.prot_nv * 0.02)
        return atq

    def obter_def_efetiva(self) -> float:
        d = self.defesa
        if self.turnos_cavaleiro > 0:
            d *= 1.35
        if self.turnos_yang > 0:
            d *= 1.20
        if self.acampamento == "crusch":
            d *= 1.07
        if self.prot_id == "sol_nascente":
            d *= 1.06 + (self.prot_nv * 0.02)
        return d

    def rolar_critico(self, extra: float = 0.0) -> bool:
        b = 0.08 if self.raca == "homem_fera" else 0.0
        if self.acampamento == "priscilla":
            b += 0.07
        if self.aut_bruxa == "typhon":
            b += 0.06 + (self.aut_nv * 0.02)
        elif self.prot_id == "espadachim":
            b += 0.06 + (self.prot_nv * 0.01)
        chance = min(0.68, 0.06 + b + (self.agilidade * 0.004) + extra)
        return random.random() < chance

    def mult_crit(self, base: float = 1.55) -> float:
        if self.aut_bruxa == "typhon":
            return base + 0.12 + (self.aut_nv * 0.03)
        return base


class EstadoArenaPvP:
    def __init__(
        self,
        modo: str,  # "x1", "2v2", "coliseu_solo"
        equipe_azul: List[LutadorArena],
        equipe_vermelha: List[LutadorArena],
        aposta: int = 0,
    ):
        self.modo = modo
        self.equipe_azul = equipe_azul
        self.equipe_vermelha = equipe_vermelha
        self.todos = equipe_azul + equipe_vermelha
        self.aposta = aposta
        self.rodada = 1
        self.encerrado = False
        self.indice_foco_alvo: int = 0  # Índice dentro dos vivos da equipe oposta

        # Monta fila alternada entre equipes ordenada por Agilidade
        az_ord = sorted(equipe_azul, key=lambda x: x.agilidade, reverse=True)
        vm_ord = sorted(equipe_vermelha, key=lambda x: x.agilidade, reverse=True)
        az_primeiro = az_ord[0].agilidade >= vm_ord[0].agilidade

        self.ordem_turnos: List[LutadorArena] = []
        pares = max(len(az_ord), len(vm_ord))
        for i in range(pares):
            if az_primeiro:
                if i < len(az_ord):
                    self.ordem_turnos.append(az_ord[i])
                if i < len(vm_ord):
                    self.ordem_turnos.append(vm_ord[i])
            else:
                if i < len(vm_ord):
                    self.ordem_turnos.append(vm_ord[i])
                if i < len(az_ord):
                    self.ordem_turnos.append(az_ord[i])

        self.ptr_turno: int = 0
        self.inicio_turno_ts: float = time.monotonic()

        titulo_m = {
            "x1": "⚔️ Duelo X1 iniciado na Arena de Lugunica!",
            "2v2": "⚔️ Batalha em Dupla 2x2 iniciada na Arena de Lugunica!",
            "coliseu_solo": "🏟️ Combate Oficial iniciado no Coliseu de Lugunica!",
        }[modo]
        self.logs: List[str] = [titulo_m]

    @property
    def lutador_atual(self) -> LutadorArena:
        for _ in range(len(self.ordem_turnos)):
            cand = self.ordem_turnos[self.ptr_turno % len(self.ordem_turnos)]
            if cand.vivo:
                return cand
            self.ptr_turno = (self.ptr_turno + 1) % len(self.ordem_turnos)
        return self.ordem_turnos[0]

    def aliados_vivos(self, lutador: LutadorArena) -> List[LutadorArena]:
        time_l = (
            self.equipe_azul if lutador.equipe == "azul" else self.equipe_vermelha
        )
        return [x for x in time_l if x.vivo]

    def inimigos_vivos(self, lutador: LutadorArena) -> List[LutadorArena]:
        time_op = (
            self.equipe_vermelha if lutador.equipe == "azul" else self.equipe_azul
        )
        return [x for x in time_op if x.vivo]

    def obter_alvo_atual(self, atacante: LutadorArena) -> Optional[LutadorArena]:
        vivos = self.inimigos_vivos(atacante)
        if not vivos:
            return None
        return vivos[self.indice_foco_alvo % len(vivos)]

    def equipe_vencedora(self) -> Optional[str]:
        az_vivos = any(x.vivo for x in self.equipe_azul)
        vm_vivos = any(x.vivo for x in self.equipe_vermelha)
        if az_vivos and not vm_vivos:
            return "azul"
        if vm_vivos and not az_vivos:
            return "vermelha"
        return None

    def registrar_log(self, txt: str):
        self.logs.append(txt)
        if len(self.logs) > 6:
            self.logs = self.logs[-6:]

    def avancar_proximo_turno(self):
        atual = self.lutador_atual
        # Regenerações e contadores do lutador que acabou de agir
        if atual.vivo:
            if atual.raca == "meio_elfo":
                atual.mana_atual = min(atual.mana_max, atual.mana_atual + 5)
            if atual.acampamento == "emilia":
                atual.mana_atual = min(atual.mana_max, atual.mana_atual + 3)
            if atual.aut_bruxa == "echidna":
                atual.mana_atual = min(atual.mana_max, atual.mana_atual + 3 + atual.aut_nv)
            if atual.prot_id == "agua_curativa":
                cura_p = max(3, round(atual.hp_max * 0.03))
                atual.hp_atual = min(atual.hp_max, atual.hp_atual + cura_p)

            if atual.turnos_shamak > 0:
                atual.turnos_shamak -= 1
            if atual.turnos_yang > 0:
                atual.turnos_yang -= 1
            if atual.turnos_cavaleiro > 0:
                atual.turnos_cavaleiro -= 1
            if atual.turnos_chifre > 0:
                atual.turnos_chifre -= 1

        for _ in range(len(self.ordem_turnos)):
            self.ptr_turno = (self.ptr_turno + 1) % len(self.ordem_turnos)
            if self.ptr_turno == 0:
                self.rodada += 1
            prox = self.ordem_turnos[self.ptr_turno]
            if prox.vivo:
                # Ao chegar a sua vez novamente, a postura de Guarda do turno anterior expira
                prox.guarda_ativa = False
                break

        self.indice_foco_alvo = 0
        self.inicio_turno_ts = time.monotonic()


def resolver_acao_arena(
    estado: EstadoArenaPvP,
    ator: LutadorArena,
    acao: str,
    alvo: Optional[LutadorArena] = None,
) -> None:
    alvo = alvo or estado.obter_alvo_atual(ator)
    if not alvo or not ator.vivo:
        return

    if acao == "guarda":
        ator.guarda_ativa = True
        rec_e = min(ator.est_max - ator.est_atual, 18)
        rec_m = min(ator.mana_max - ator.mana_atual, 14)
        ator.est_atual += rec_e
        ator.mana_atual += rec_m
        estado.registrar_log(
            f"🛡️ **{ator.nome}** assumiu postura defensiva (`-45% dano`, `+{rec_e} ⚡`, `+{rec_m} MP`)!"
        )
        return

    dano_bruto = 0
    ignorar_def = 0.42
    eh_ataque_ofensivo = True

    if acao == "ataque":
        atq = ator.obter_atq_efetivo()
        crit = ator.rolar_critico()
        if crit and ator.aut_bruxa == "typhon":
            ignorar_def = 0.20
        mult = random.uniform(0.93, 1.09) * (ator.mult_crit() if crit else 1.0)
        dano_bruto = round(atq * 1.52 * mult)
        ator.est_atual = min(ator.est_max, ator.est_atual + 10)
        ator.mana_atual = min(ator.mana_max, ator.mana_atual + 4)
        rotulo_golpe = f"⚔️ **{ator.nome}** atacou **{alvo.nome}**{' 💥 **CRÍTICO!**' if crit else ''}"

    elif acao == "magia":
        ator.mana_atual = max(0, ator.mana_atual - ator.custo_mana)
        elem = ator.elemento
        poder = ((ator.espirito * 1.42) + (ator.ataque * 0.48)) * (
            1.15 if ator.raca == "meio_elfo" else 1.0
        )
        if ator.acampamento == "emilia":
            poder *= 1.09
        elif ator.acampamento == "culto":
            poder *= 1.08
        if ator.prot_id == "artes_espirituais":
            poder *= 1.10 + (ator.prot_nv * 0.025)

        var = random.uniform(0.95, 1.08)
        ignorar_def = 0.28

        if elem == "fogo":
            dano_bruto = round(poder * 1.35 * var)
            rotulo_golpe = f"🔥 **{ator.nome}** lançou **Goa** em **{alvo.nome}**"
        elif elem == "agua":
            dano_bruto = round(poder * 0.96 * var)
            mult_c = 1.18 if ator.prot_id == "agua_curativa" else 1.0
            cura = max(16, round((ator.hp_max * 0.18 + ator.espirito * 0.95) * mult_c))
            real_self = min(ator.hp_max - ator.hp_atual, cura)
            ator.hp_atual += real_self
            txt_parceiro = ""
            for p in estado.aliados_vivos(ator):
                if p.uid != ator.uid and p.hp_atual < p.hp_max:
                    real_p = min(p.hp_max - p.hp_atual, round(cura * 0.65))
                    if real_p > 0:
                        p.hp_atual += real_p
                        txt_parceiro = f" e `+{real_p} HP` em **{p.nome}**"
            rotulo_golpe = f"💧 **{ator.nome}** usou **Huma** (`+{real_self} HP`{txt_parceiro}) contra **{alvo.nome}**"
        elif elem == "vento":
            crit = ator.rolar_critico(0.16)
            ignorar_def = 0.12
            dano_bruto = round(poder * 1.18 * var * (ator.mult_crit(1.48) if crit else 1.0))
            rotulo_golpe = f"🌪️ **{ator.nome}** disparou **Fura** em **{alvo.nome}**{' 💥' if crit else ''}"
        elif elem == "terra":
            dano_bruto = round(poder * 1.10 * var)
            for p in estado.aliados_vivos(ator):
                p.barreira_terra = True
            rotulo_golpe = f"🪨 **{ator.nome}** ergueu **Dona** (`Barreira` ativa) contra **{alvo.nome}**"
        elif elem == "yin":
            dano_bruto = round(poder * 1.06 * var)
            alvo.turnos_shamak = 2
            rotulo_golpe = f"🌑 **{ator.nome}** envolveu **{alvo.nome}** em **Shamak** (2t)"
        else:  # yang
            dano_bruto = round(poder * 1.16 * var)
            for p in estado.aliados_vivos(ator):
                p.turnos_yang = 3
            rotulo_golpe = f"☀️ **{ator.nome}** disparou **Jiwald** (`+20% ATQ/DEF`) em **{alvo.nome}**"

    else:  # habilidade
        ator.est_atual = max(0, ator.est_atual - ator.hab_info["custo"])
        atq = ator.obter_atq_efetivo()
        ignorar_def = 0.34

        if ator.raca == "humano":
            dano_bruto = round(atq * 1.55 * random.uniform(0.95, 1.07))
            ator.turnos_cavaleiro = 3
            rotulo_golpe = f"🛡️ **{ator.nome}** usou **Postura de Cavaleiro** (`+35% DEF`) em **{alvo.nome}**"
        elif ator.raca == "meio_elfo":
            dano_bruto = round(((ator.espirito + atq) * 1.02) * random.uniform(0.95, 1.07))
            rec_m = min(ator.mana_max - ator.mana_atual, max(16, round(ator.mana_max * 0.28)))
            ator.mana_atual += rec_m
            rotulo_golpe = f"✨ **{ator.nome}** usou **Ressonância** (`+{rec_m} MP`) em **{alvo.nome}**"
        elif ator.raca == "oni":
            ator.turnos_chifre = 3
            mult_o = 1.82 if ator.hp_atual < (ator.hp_max * 0.5) else 1.58
            dano_bruto = round(atq * mult_o * random.uniform(0.95, 1.08))
            rotulo_golpe = f"👹 **{ator.nome}** ativou **Chifre Desperto** contra **{alvo.nome}**"
        else:
            crit = ator.rolar_critico(0.28)
            dano_bruto = round(
                atq * 1.46 * (ator.mult_crit(1.50) if crit else 1.0) * random.uniform(0.95, 1.07)
            )
            ator.reflexo_selvagem = True
            rotulo_golpe = f"🐾 **{ator.nome}** usou **Investida Selvagem**{' 💥' if crit else ''} em **{alvo.nome}**"

    # Resolução de Precisão / Esquiva / Reduções do Alvo
    if eh_ataque_ofensivo:
        if alvo.primeira_visao_ok:
            alvo.primeira_visao_ok = False
            estado.registrar_log(
                f"⚡ **Primeira Visão!** **{alvo.nome}** antecipou e desviou do golpe de **{ator.nome}**!"
            )
            return

        if alvo.aut_bruxa == "carmilla" and random.random() < (0.09 + alvo.aut_nv * 0.02):
            estado.registrar_log(
                f"🌹 Cativado pela **Noiva Sem Rosto**, **{ator.nome}** hesitou diante de **{alvo.nome}**!"
            )
            return

        precisao = 0.94 - (0.34 if ator.turnos_shamak > 0 else 0.0)
        esq_alvo = min(
            0.72,
            0.04
            + (0.06 if alvo.raca == "homem_fera" else 0.0)
            + (0.06 if alvo.acampamento == "felt" else 0.0)
            + ((0.06 + alvo.prot_nv * 0.02) if alvo.prot_id == "evasao_vento" else 0.0)
            + (alvo.agilidade * 0.003)
            + (0.35 if alvo.reflexo_selvagem else 0.0),
        )
        alvo.reflexo_selvagem = False

        if random.random() > precisao:
            estado.registrar_log(f"🌑 **{ator.nome}** errou o ataque na névoa de Shamak!")
            return
        if random.random() < esq_alvo:
            estado.registrar_log(f"💨 **{alvo.nome}** esquivou do golpe de **{ator.nome}**!")
            return

        def_alvo = alvo.obter_def_efetiva() * (0.80 if alvo.turnos_shamak > 0 else 1.0)
        dano_final = max(6, round(dano_bruto - (def_alvo * ignorar_def)))

        if alvo.aut_bruxa == "echidna":
            dano_final = max(5, round(dano_final * (1.0 - (0.08 + alvo.aut_nv * 0.02))))
        if alvo.guarda_ativa:
            dano_final = max(4, round(dano_final * 0.55))
        if alvo.barreira_terra:
            dano_final = max(4, round(dano_final * 0.55))
            alvo.barreira_terra = False

        alvo.hp_atual = max(0, alvo.hp_atual - dano_final)
        estado.registrar_log(f"{rotulo_golpe} causando **{dano_final}** de dano!")

        # Efeitos pós-golpe (Sekhmet / Minerva / Daphne / Companheiro)
        if ator.aut_bruxa == "sekhmet" and alvo.vivo:
            if random.random() < (0.22 + ator.aut_nv * 0.04):
                extra_m = max(4, round(dano_final * 0.32))
                alvo.hp_atual = max(0, alvo.hp_atual - extra_m)
                estado.registrar_log(f"🖐️ **Mão Invisível** de **{ator.nome}** causou **+{extra_m}**!")
        elif ator.aut_bruxa == "minerva":
            c_min = min(ator.hp_max - ator.hp_atual, max(4, round(ator.hp_max * 0.04)))
            if c_min > 0:
                ator.hp_atual += c_min
        elif ator.aut_bruxa == "daphne":
            c_dap = min(ator.hp_max - ator.hp_atual, max(4, round(dano_final * 0.14)))
            ator.hp_atual += c_dap
            ator.est_atual = min(ator.est_max, ator.est_atual + 4)

        if ator.companheiro and alvo.vivo:
            try:
                import companheiro as mod_comp
                ic = mod_comp.obter_info_catalogo(ator.companheiro)
                d_comp = max(
                    4,
                    round(
                        ((ator.ataque + ator.espirito) * 0.32)
                        * ic["mult_poder"]
                        * (1.0 + (int(ator.companheiro.get("nivel", 1)) - 1) * 0.06)
                    ),
                )
                alvo.hp_atual = max(0, alvo.hp_atual - d_comp)
                estado.registrar_log(
                    f"🤝 {ic['emoji']} **{mod_comp.nome_curto_comp(ator.companheiro)}** ajudou **{ator.nome}** com **+{d_comp}**!"
                )
            except Exception:
                pass

        # Verifica Fênix / Pandora ao chegar a 0 HP
        if alvo.hp_atual <= 0 and not alvo.reviveu_arena:
            if alvo.prot_id == "fenix":
                alvo.reviveu_arena = True
                alvo.hp_atual = max(18, round(alvo.hp_max * 0.24))
                estado.registrar_log(
                    f"🔥 **Bênção da Fênix!** **{alvo.nome}** renasceu com **{alvo.hp_atual} HP**!"
                )
            elif alvo.aut_bruxa == "pandora" and random.random() < min(
                0.75, 0.35 + alvo.aut_nv * 0.07
            ):
                alvo.reviveu_arena = True
                alvo.hp_atual = max(18, round(alvo.hp_max * 0.20))
                estado.registrar_log(
                    f"🕊️ **Vanglória!** **{alvo.nome}** reescreveu sua queda (**{alvo.hp_atual} HP**)!"
                )

        if alvo.hp_atual <= 0:
            estado.registrar_log(f"💀 **{alvo.nome}** foi nocauteado(a) na Arena!")


def escolher_acao_ia(ia: LutadorArena) -> str:
    if ia.hp_atual < (ia.hp_max * 0.35) and ia.elemento == "agua" and ia.mana_atual >= ia.custo_mana:
        return "magia"
    if ia.mana_atual >= ia.custo_mana and random.random() < 0.45:
        return "magia"
    if ia.est_atual >= ia.hab_info["custo"] and random.random() < 0.48:
        return "habilidade"
    if ia.est_atual < 10 and ia.mana_atual < 12 and random.random() < 0.35:
        return "guarda"
    return "ataque"


def _formatar_lutador_embed(l: LutadorArena, eh_vez: bool, eh_alvo: bool) -> str:
    em_r = RACAS_EMOJIS.get(l.raca, "👤")
    if not l.vivo:
        return f"💀 ~~**{l.nome}**~~ *(Nocauteado)*"

    tags = []
    if eh_vez:
        tags.append("🎯 **SUA VEZ**")
    if eh_alvo:
        tags.append(" Crosshair **ALVO**".replace(" Crosshair", "🎯"))
    if l.guarda_ativa:
        tags.append("🛡️ *Guarda*")
    if l.barreira_terra:
        tags.append("🪨 *Barreira*")
    if l.turnos_yang > 0:
        tags.append("☀️ *Jiwald*")
    if l.turnos_shamak > 0:
        tags.append("🌑 *Cego*")
    sufixo = (" • " + " ".join(tags)) if tags else ""

    return (
        f"{em_r} **{l.nome}** (Nv.{l.nivel}){sufixo}\n"
        f"❤️ `{barra_curta(l.hp_atual, l.hp_max, 6)}` **{l.hp_atual}/{l.hp_max}** | "
        f"💧 `{l.mana_atual}` | ⚡ `{l.est_atual}`"
    )


def criar_embed_arena_pvp(estado: EstadoArenaPvP) -> discord.Embed:
    atual = estado.lutador_atual
    alvo = estado.obter_alvo_atual(atual)

    titulos = {
        "x1": f"⚔️ Arena X1 de Lugunica — Rodada {estado.rodada}",
        "2v2": f"⚔️ Arena 2x2 de Lugunica — Rodada {estado.rodada}",
        "coliseu_solo": f"🏟️ Coliseu Ranqueado — Rodada {estado.rodada}",
    }
    aposta_txt = (
        f"\n🪙 **Pote Total da Aposta:** `{estado.aposta * len(estado.todos)} Moedas`"
        if estado.aposta > 0
        else ""
    )

    embed = discord.Embed(
        title=titulos.get(estado.modo, "⚔️ Arena de Lugunica"),
        description="\n".join(estado.logs) + aposta_txt,
        color=0x3498DB if atual.equipe == "azul" else 0xE74C3C,
    )

    bloco_azul = "\n\n".join(
        _formatar_lutador_embed(l, l.uid == atual.uid, bool(alvo and l.uid == alvo.uid))
        for l in estado.equipe_azul
    )
    bloco_verm = "\n\n".join(
        _formatar_lutador_embed(l, l.uid == atual.uid, bool(alvo and l.uid == alvo.uid))
        for l in estado.equipe_vermelha
    )

    embed.add_field(name="🔵 Equipe Azul", value=bloco_azul, inline=False)
    embed.add_field(name="🔴 Equipe Vermelha", value=bloco_verm, inline=False)

    embed.set_footer(
        text=(
            f"Vez de {atual.nome} • 🔮 {atual.mag_info['nome']}: {atual.custo_mana} MP | "
            f"⚡ {atual.hab_info['nome']}: {atual.hab_info['custo']} ⚡ | 🛡️ Guarda: +18 ⚡/+14 MP"
        )
    )
    return embed


# =====================================================================
# FINALIZAÇÃO, PREMIAÇÃO DE ELO/APOSTAS E VIEWS DE ARENA / CONVITES
# =====================================================================


async def finalizar_partida_pvp(
    db,
    estado: EstadoArenaPvP,
    equipe_vencedora: str,
    motivo_extra: str = "",
) -> discord.Embed:
    vencedores = (
        estado.equipe_azul
        if equipe_vencedora == "azul"
        else estado.equipe_vermelha
    )
    perdedores = (
        estado.equipe_vermelha
        if equipe_vencedora == "azul"
        else estado.equipe_azul
    )

    media_elo_venc = sum(x.gloria for x in vencedores) / max(1, len(vencedores))
    media_elo_perd = sum(x.gloria for x in perdedores) / max(1, len(perdedores))
    ganho_elo_base, perda_elo_base = calcular_delta_elo(
        media_elo_venc, media_elo_perd
    )

    # Anti-boost entre jogadores humanos repetidos (>3x na mesma hora)
    humanos_perd = [p.uid for p in perdedores if not p.eh_ia and p.uid > 0]
    pontua_elo = True
    for v in vencedores:
        if not v.eh_ia and humanos_perd:
            if not pode_pontuar_gloria_par(v.uid, humanos_perd[0]):
                pontua_elo = False

    ganho_elo = ganho_elo_base if pontua_elo else 0
    perda_elo = perda_elo_base if pontua_elo else 0
    prest_vitoria = (16 if estado.modo == "2v2" else 12) if pontua_elo else 0

    campo_modo_vit = {
        "x1": "coliseu.vitorias_x1",
        "2v2": "coliseu.vitorias_2v2",
        "coliseu_solo": "coliseu.vitorias_arena",
    }[estado.modo]

    linhas_resumo = []

    for v in vencedores:
        if v.eh_ia or v.uid <= 0:
            linhas_resumo.append(f"🏆 **{v.nome}** venceu o combate!")
            continue

        doc_v = await db.jogadores.find_one({"_id": v.uid})
        if not doc_v:
            continue
        doc_v = await garantir_dados_coliseu(db, doc_v)
        col_v = doc_v.get("coliseu") or {}

        nova_gloria = int(col_v.get("gloria", GLORIA_INICIAL)) + ganho_elo
        novo_streak = int(col_v.get("streak", 0)) + 1
        melhor_st = max(int(col_v.get("melhor_streak", 0)), novo_streak)

        ganho_moedas_liquido = estado.aposta
        devolucao_total_aposta = estado.aposta * 2
        recompensa_coliseu = (
            (35 + v.nivel * 3) if estado.modo == "coliseu_solo" else 0
        )

        inc_v: Dict[str, int] = {
            "coliseu.vitorias": 1,
            campo_modo_vit: 1,
        }
        if devolucao_total_aposta + recompensa_coliseu > 0:
            inc_v["moedas"] = devolucao_total_aposta + recompensa_coliseu
        if prest_vitoria > 0:
            inc_v["prestigio_temporada"] = prest_vitoria
            inc_v["prestigio_total"] = prest_vitoria

        await db.jogadores.update_one(
            {"_id": v.uid},
            {
                "$inc": inc_v,
                "$set": {
                    "coliseu.gloria": nova_gloria,
                    "coliseu.streak": novo_streak,
                    "coliseu.melhor_streak": melhor_st,
                },
            },
        )

        if prest_vitoria > 0:
            try:
                import acampamento as mod_ac
                fk = mod_ac.obter_faccao_efetiva(doc_v)
                if fk:
                    await mod_ac.adicionar_progresso_faccao(
                        db, fk, poder_add=prest_vitoria, xp_cofre_add=prest_vitoria
                    )
            except Exception:
                pass

        lg = obter_liga_por_gloria(nova_gloria)
        extras_v = [f"**`+{ganho_elo} Glória`** ({lg['emoji']} `{nova_gloria}`)"]
        if estado.aposta > 0:
            extras_v.append(f"**`+{ganho_moedas_liquido} 🪙` líquidos**")
        if recompensa_coliseu > 0:
            extras_v.append(f"**`+{recompensa_coliseu} 🪙`**")
        if prest_vitoria > 0:
            extras_v.append(f"`+{prest_vitoria} Prestígio`")
        linhas_resumo.append(f"🏆 **{v.nome}:** " + " • ".join(extras_v))

    for p in perdedores:
        if p.eh_ia or p.uid <= 0:
            linhas_resumo.append(f"💀 **{p.nome}** foi derrotado(a).")
            continue

        doc_p = await db.jogadores.find_one({"_id": p.uid})
        if not doc_p:
            continue
        doc_p = await garantir_dados_coliseu(db, doc_p)
        col_p = doc_p.get("coliseu") or {}
        nova_gloria_p = max(
            GLORIA_MINIMA,
            int(col_p.get("gloria", GLORIA_INICIAL)) - perda_elo,
        )

        await db.jogadores.update_one(
            {"_id": p.uid},
            {
                "$inc": {"coliseu.derrotas": 1},
                "$set": {
                    "coliseu.gloria": nova_gloria_p,
                    "coliseu.streak": 0,
                },
            },
        )
        txt_ap = f" • `-{estado.aposta} 🪙`" if estado.aposta > 0 else ""
        linhas_resumo.append(
            f"💀 **{p.nome}:** `-{perda_elo} Glória` (`{nova_gloria_p}`){txt_ap}"
        )

    aviso_boost = (
        "\n*(ℹ️ Limite de 3 partidas valendo Glória por hora contra o mesmo oponente atingido.)*"
        if not pontua_elo
        else ""
    )
    nomes_venc = " & ".join(v.nome for v in vencedores)
    cor_fim = 0x2ECC71 if equipe_vencedora == "azul" else 0xE74C3C

    embed_fim = discord.Embed(
        title=f"🏆 Vitória de {nomes_venc}!",
        description=(
            (f"{motivo_extra}\n\n" if motivo_extra else "")
            + "\n".join(estado.logs[-3:])
            + "\n\n**📊 Resultado Oficial do Coliseu:**\n"
            + "\n".join(linhas_resumo)
            + aviso_boost
        ),
        color=cor_fim,
    )
    embed_fim.set_footer(
        text="Seus status fora da Arena permanecem intactos • Confira seu rank em /coliseu!"
    )
    return embed_fim


class ViewArenaPvP(discord.ui.View):
    def __init__(self, estado: EstadoArenaPvP):
        super().__init__(timeout=TIMEOUT_ARENA_SEG)
        self.estado = estado
        self._trava = asyncio.Lock()
        self.mensagem: Optional[discord.Message] = None
        self._uids_humanos = [
            x.uid for x in estado.todos if not x.eh_ia and x.uid > 0
        ]
        self._montar_componentes()

    def _montar_componentes(self):
        self.clear_items()
        atual = self.estado.lutador_atual

        b_atq = discord.ui.Button(
            label="Ataque", emoji="⚔️", style=discord.ButtonStyle.danger, row=0
        )
        b_atq.callback = self._cb_acao("ataque")
        self.add_item(b_atq)

        b_mag = discord.ui.Button(
            label="Magia",
            emoji="🔮",
            style=discord.ButtonStyle.primary,
            disabled=(atual.mana_atual < atual.custo_mana),
            row=0,
        )
        b_mag.callback = self._cb_acao("magia")
        self.add_item(b_mag)

        b_hab = discord.ui.Button(
            label="Habilidade",
            emoji="⚡",
            style=discord.ButtonStyle.success,
            disabled=(atual.est_atual < atual.hab_info["custo"]),
            row=0,
        )
        b_hab.callback = self._cb_acao("habilidade")
        self.add_item(b_hab)

        b_grd = discord.ui.Button(
            label="Guarda",
            emoji="🛡️",
            style=discord.ButtonStyle.secondary,
            row=0,
        )
        b_grd.callback = self._cb_acao("guarda")
        self.add_item(b_grd)

        b_rend = discord.ui.Button(
            label="Render-se",
            emoji="🏳️",
            style=discord.ButtonStyle.secondary,
            row=0,
        )
        b_rend.callback = self.render_se
        self.add_item(b_rend)

        inimigos = self.estado.inimigos_vivos(atual)
        if len(inimigos) > 1:
            alvo_at = self.estado.obter_alvo_atual(atual)
            nome_alvo = alvo_at.nome[:22] if alvo_at else "Rival"
            b_alvo = discord.ui.Button(
                label=f"Alvo: {nome_alvo} (Trocar)",
                emoji="🎯",
                style=discord.ButtonStyle.primary,
                row=1,
            )
            b_alvo.callback = self.trocar_alvo
            self.add_item(b_alvo)

        if self.estado.modo in ("x1", "2v2"):
            b_wo = discord.ui.Button(
                label="Cobrar W.O. (60s AFK)",
                emoji="⏱️",
                style=discord.ButtonStyle.secondary,
                row=1,
            )
            b_wo.callback = self.cobrar_wo
            self.add_item(b_wo)

    def _cb_acao(self, nome_acao: str):
        async def _exec(interaction: discord.Interaction):
            await self._processar_clique(interaction, nome_acao)

        return _exec

    async def on_timeout(self):
        if self.estado.encerrado:
            return
        async with self._trava:
            if self.estado.encerrado:
                return
            self.estado.encerrado = True
            _destravar_jogadores_pvp(self._uids_humanos)

            db = obter_db()
            atual = self.estado.lutador_atual
            eq_venc = "vermelha" if atual.equipe == "azul" else "azul"
            if db is not None:
                try:
                    emb_fim = await finalizar_partida_pvp(
                        db,
                        self.estado,
                        eq_venc,
                        motivo_extra=f"⏱️ **Tempo esgotado no turno de {atual.nome}!** Vitória declarada por W.O.",
                    )
                    if self.mensagem is not None:
                        await self.mensagem.edit(embed=emb_fim, view=None)
                    return
                except Exception:
                    pass

    async def trocar_alvo(self, interaction: discord.Interaction):
        atual = self.estado.lutador_atual
        if interaction.user.id != atual.uid:
            await interaction.response.send_message(
                f"⚠️ Agora é o turno de **{atual.nome}**!", ephemeral=True
            )
            return
        self.estado.indice_foco_alvo += 1
        self._montar_componentes()
        await interaction.response.edit_message(
            embed=criar_embed_arena_pvp(self.estado), view=self
        )

    async def cobrar_wo(self, interaction: discord.Interaction):
        if interaction.user.id not in self._uids_humanos:
            await interaction.response.send_message(
                "⚠️ Apenas participantes desta luta podem reivindicar W.O.!",
                ephemeral=True,
            )
            return

        atual = self.estado.lutador_atual
        decorrido = time.monotonic() - self.estado.inicio_turno_ts
        if decorrido < LIMITE_AFK_WO_SEG:
            faltam = int(LIMITE_AFK_WO_SEG - decorrido)
            await interaction.response.send_message(
                f"⏳ **{atual.nome}** ainda tem `{faltam}s` para jogar antes do W.O.!",
                ephemeral=True,
            )
            return

        meu_lutador = next(
            (x for x in self.estado.todos if x.uid == interaction.user.id), None
        )
        if not meu_lutador or meu_lutador.equipe == atual.equipe:
            await interaction.response.send_message(
                "⚠️ É a sua própria equipe que está demorando para jogar!",
                ephemeral=True,
            )
            return

        async with self._trava:
            if self.estado.encerrado:
                await interaction.response.defer()
                return
            db = obter_db()
            if db is None:
                return
            await interaction.response.defer()
            self.estado.encerrado = True
            self.stop()
            _destravar_jogadores_pvp(self._uids_humanos)

            emb_fim = await finalizar_partida_pvp(
                db,
                self.estado,
                meu_lutador.equipe,
                motivo_extra=f"⏱️ **Vitória por W.O.!** **{atual.nome}** ficou inativo por mais de 60 segundos.",
            )
            await interaction.edit_original_response(embed=emb_fim, view=None)

    async def render_se(self, interaction: discord.Interaction):
        meu_lutador = next(
            (x for x in self.estado.todos if x.uid == interaction.user.id), None
        )
        if not meu_lutador:
            await interaction.response.send_message(
                "⚠️ Você não faz parte deste duelo!", ephemeral=True
            )
            return

        async with self._trava:
            if self.estado.encerrado:
                await interaction.response.defer()
                return
            db = obter_db()
            if db is None:
                return
            await interaction.response.defer()
            self.estado.encerrado = True
            self.stop()
            _destravar_jogadores_pvp(self._uids_humanos)

            eq_venc = "vermelha" if meu_lutador.equipe == "azul" else "azul"
            emb_fim = await finalizar_partida_pvp(
                db,
                self.estado,
                eq_venc,
                motivo_extra=f"🏳️ **{meu_lutador.nome}** declarou rendição na Arena!",
            )
            await interaction.edit_original_response(embed=emb_fim, view=None)

    async def _processar_clique(
        self, interaction: discord.Interaction, acao: str
    ):
        atual = self.estado.lutador_atual
        if interaction.user.id != atual.uid:
            await interaction.response.send_message(
                f"⚠️ Aguarde sua vez! Agora é o turno de **{atual.nome}**.",
                ephemeral=True,
            )
            return

        if self._trava.locked() or self.estado.encerrado:
            await interaction.response.defer()
            return

        async with self._trava:
            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            if acao == "magia" and atual.mana_atual < atual.custo_mana:
                await interaction.response.send_message(
                    "💧 Mana insuficiente!", ephemeral=True
                )
                return
            if acao == "habilidade" and atual.est_atual < atual.hab_info["custo"]:
                await interaction.response.send_message(
                    "⚡ Estamina insuficiente!", ephemeral=True
                )
                return

            await interaction.response.defer()
            _travar_jogadores_pvp(self._uids_humanos)

            resolver_acao_arena(self.estado, atual, acao)

            vencedor = self.estado.equipe_vencedora()
            if vencedor:
                self.estado.encerrado = True
                self.stop()
                _destravar_jogadores_pvp(self._uids_humanos)
                emb_fim = await finalizar_partida_pvp(db, self.estado, vencedor)
                await interaction.edit_original_response(
                    embed=emb_fim, view=None
                )
                return

            self.estado.avancar_proximo_turno()

            # Se o próximo turno for de uma IA (no Coliseu Solo), resolve imediatamente!
            while not self.estado.encerrado and self.estado.lutador_atual.eh_ia:
                ia_at = self.estado.lutador_atual
                acao_ia = escolher_acao_ia(ia_at)
                resolver_acao_arena(self.estado, ia_at, acao_ia)
                vencedor = self.estado.equipe_vencedora()
                if vencedor:
                    self.estado.encerrado = True
                    self.stop()
                    _destravar_jogadores_pvp(self._uids_humanos)
                    emb_fim = await finalizar_partida_pvp(
                        db, self.estado, vencedor
                    )
                    await interaction.edit_original_response(
                        embed=emb_fim, view=None
                    )
                    return
                self.estado.avancar_proximo_turno()

            self._montar_componentes()
            await interaction.edit_original_response(
                embed=criar_embed_arena_pvp(self.estado), view=self
            )


async def _reter_aposta_atomica(db, uids: List[int], aposta: int) -> bool:
    if aposta <= 0:
        return True
    retidos: List[int] = []
    for uid in uids:
        res = await db.jogadores.update_one(
            {"_id": uid, "moedas": {"$gte": aposta}},
            {"$inc": {"moedas": -aposta}},
        )
        if res.modified_count == 0:
            for r_uid in retidos:
                await db.jogadores.update_one(
                    {"_id": r_uid}, {"$inc": {"moedas": aposta}}
                )
            return False
        retidos.append(uid)
    return True


class ViewConviteX1(discord.ui.View):
    def __init__(
        self,
        desafiante: discord.abc.User,
        oponente: discord.abc.User,
        aposta: int,
    ):
        super().__init__(timeout=TIMEOUT_CONVITE_SEG)
        self.desafiante = desafiante
        self.oponente = oponente
        self.aposta = aposta
        self._resolvido = False
        self._trava = asyncio.Lock()
        self.mensagem: Optional[discord.Message] = None

    async def on_timeout(self):
        if not self._resolvido and self.mensagem is not None:
            self._resolvido = True
            try:
                await self.mensagem.edit(
                    content="⏳ **Desafio X1 expirado por falta de resposta.**",
                    view=None,
                )
            except Exception:
                pass

    @discord.ui.button(
        label="Aceitar Duelo X1",
        emoji="⚔️",
        style=discord.ButtonStyle.success,
    )
    async def aceitar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if interaction.user.id != self.oponente.id:
            await interaction.response.send_message(
                f"⚠️ Apenas **{self.oponente.display_name}** pode aceitar este desafio!",
                ephemeral=True,
            )
            return

        if self._trava.locked() or self._resolvido:
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_qualquer_combate(
                self.desafiante.id
            ) or verificar_em_qualquer_combate(self.oponente.id):
                await interaction.response.send_message(
                    "⚔️ Um dos duelistas entrou em outra batalha! Finalizem-na antes de duelar.",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            d1 = await db.jogadores.find_one({"_id": self.desafiante.id})
            d2 = await db.jogadores.find_one({"_id": self.oponente.id})
            if not d1 or not d2:
                return

            d1 = await garantir_dados_coliseu(db, d1)
            d2 = await garantir_dados_coliseu(db, d2)

            uids = [self.desafiante.id, self.oponente.id]
            if not await _reter_aposta_atomica(db, uids, self.aposta):
                self._resolvido = True
                self.stop()
                await interaction.edit_original_response(
                    content="⚠️ **Duelo cancelado:** Um dos jogadores não possui mais as Moedas suficientes da aposta!",
                    view=None,
                )
                return

            self._resolvido = True
            self.stop()
            _travar_jogadores_pvp(uids)

            l1 = LutadorArena(d1, equipe="azul", eh_ia=False)
            l2 = LutadorArena(d2, equipe="vermelha", eh_ia=False)
            estado = EstadoArenaPvP("x1", [l1], [l2], aposta=self.aposta)
            view_pvp = ViewArenaPvP(estado)
            await interaction.edit_original_response(
                content=None,
                embed=criar_embed_arena_pvp(estado),
                view=view_pvp,
            )
            view_pvp.mensagem = interaction.message

    @discord.ui.button(
        label="Recusar / Cancelar",
        emoji="🏳️",
        style=discord.ButtonStyle.secondary,
    )
    async def recusar(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if interaction.user.id not in (self.desafiante.id, self.oponente.id):
            await interaction.response.send_message(
                "⚠️ Você não faz parte deste desafio!", ephemeral=True
            )
            return
        self._resolvido = True
        self.stop()
        quem = interaction.user.display_name
        await interaction.response.edit_message(
            content=f"🏳️ **Desafio X1 encerrado por {quem}.**", view=None
        )


def criar_embed_lobby_2v2(
    jogadores_u: List[discord.abc.User],
    prontos: Set[int],
    aposta: int,
) -> discord.Embed:
    u1, u2, u3, u4 = jogadores_u
    st = lambda u: "✅ *Pronto*" if u.id in prontos else "⏳ *Aguardando...*"
    ap_txt = (
        f"🪙 **Aposta por Jogador:** `{aposta} Moedas` *(Pote Total: `{aposta * 4} 🪙`)*"
        if aposta > 0
        else "🏅 **Partida Valendo Glória no Coliseu** *(Sem aposta em moedas)*"
    )

    embed = discord.Embed(
        title="⚔️ Convocação de Arena 2x2 — Duelo de Duplas!",
        description=(
            f"{ap_txt}\n\n"
            f"🔵 **Equipe Azul**\n"
            f"• **{u1.display_name}** — {st(u1)}\n"
            f"• **{u2.display_name}** — {st(u2)}\n\n"
            f"🔴 **Equipe Vermelha**\n"
            f"• **{u3.display_name}** — {st(u3)}\n"
            f"• **{u4.display_name}** — {st(u4)}"
        ),
        color=0x5865F2,
    )
    embed.set_footer(
        text=f"Confirmados: {len(prontos)}/4 • A luta começa assim que os 4 aceitarem!"
    )
    return embed


class ViewConvite2v2(discord.ui.View):
    def __init__(
        self,
        usuarios: List[discord.abc.User],  # [azul1, azul2, verm1, verm2]
        aposta: int,
    ):
        super().__init__(timeout=TIMEOUT_CONVITE_SEG)
        self.usuarios = usuarios
        self.uids = [u.id for u in usuarios]
        self.aposta = aposta
        self.prontos: Set[int] = {usuarios[0].id}
        self._resolvido = False
        self._trava = asyncio.Lock()
        self.mensagem: Optional[discord.Message] = None

    async def on_timeout(self):
        if not self._resolvido and self.mensagem is not None:
            self._resolvido = True
            try:
                await self.mensagem.edit(
                    content="⏳ **Lobby 2x2 expirado porque nem todos confirmaram a tempo.**",
                    view=None,
                )
            except Exception:
                pass

    @discord.ui.button(
        label="Aceitar Luta 2x2",
        emoji="✅",
        style=discord.ButtonStyle.success,
    )
    async def aceitar_2v2(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if interaction.user.id not in self.uids:
            await interaction.response.send_message(
                "⚠️ Você não foi convocado para esta partida 2x2!",
                ephemeral=True,
            )
            return

        if interaction.user.id in self.prontos:
            await interaction.response.send_message(
                "✅ Você já confirmou presença! Aguardando os demais jogadores.",
                ephemeral=True,
            )
            return

        if self._trava.locked() or self._resolvido:
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_qualquer_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você está em outro combate ativo! Termine-o antes de confirmar.",
                    ephemeral=True,
                )
                return

            self.prontos.add(interaction.user.id)

            if len(self.prontos) < 4:
                await interaction.response.edit_message(
                    embed=criar_embed_lobby_2v2(
                        self.usuarios, self.prontos, self.aposta
                    ),
                    view=self,
                )
                return

            # Todos os 4 aceitaram! Verifica travas e fichas
            for u_id in self.uids:
                if verificar_em_qualquer_combate(u_id):
                    self.prontos.discard(u_id)
                    await interaction.response.edit_message(
                        content="⚠️ Um dos 4 jogadores entrou em outra luta enquanto aguardava!",
                        embed=criar_embed_lobby_2v2(
                            self.usuarios, self.prontos, self.aposta
                        ),
                        view=self,
                    )
                    return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            docs = []
            for u_id in self.uids:
                d = await db.jogadores.find_one({"_id": u_id})
                if not d:
                    return
                d = await garantir_dados_coliseu(db, d)
                docs.append(d)

            if not await _reter_aposta_atomica(db, self.uids, self.aposta):
                self._resolvido = True
                self.stop()
                await interaction.edit_original_response(
                    content="⚠️ **Duelo 2x2 cancelado:** Um dos 4 participantes gastou as Moedas da aposta antes do início!",
                    view=None,
                )
                return

            self._resolvido = True
            self.stop()
            _travar_jogadores_pvp(self.uids)

            az = [
                LutadorArena(docs[0], "azul", False),
                LutadorArena(docs[1], "azul", False),
            ]
            vm = [
                LutadorArena(docs[2], "vermelha", False),
                LutadorArena(docs[3], "vermelha", False),
            ]
            estado = EstadoArenaPvP("2v2", az, vm, aposta=self.aposta)
            view_pvp = ViewArenaPvP(estado)
            await interaction.edit_original_response(
                content=None,
                embed=criar_embed_arena_pvp(estado),
                view=view_pvp,
            )
            view_pvp.mensagem = interaction.message

    @discord.ui.button(
        label="Recusar / Cancelar",
        emoji="❌",
        style=discord.ButtonStyle.secondary,
    )
    async def cancelar_2v2(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        if interaction.user.id not in self.uids:
            await interaction.response.send_message(
                "⚠️ Apenas os 4 convocados podem cancelar este lobby!",
                ephemeral=True,
            )
            return
        self._resolvido = True
        self.stop()
        await interaction.response.edit_message(
            content=f"❌ **Lobby 2x2 cancelado por {interaction.user.display_name}.**",
            view=None,
        )


# =====================================================================
# PAINEL DO COLISEU (/COLISEU): ARENA SOLO, RANKING PVP & RECOMPENSAS
# =====================================================================


async def gerar_oponente_coliseu_solo(db, jogador: dict) -> LutadorArena:
    """
    Busca a ficha real de outro jogador do servidor próxima ao seu nível/Glória
    (controlada pela IA como Sombra da Arena) ou gera um Gladiador Oficial de Lugunica!
    """
    meu_id = jogador["_id"]
    meu_nv = max(1, int(jogador.get("nivel", 1)))
    minha_gloria = int((jogador.get("coliseu") or {}).get("gloria", GLORIA_INICIAL))

    cursor = db.jogadores.find(
        {"_id": {"$ne": meu_id}, "raca": {"$exists": True}}
    )
    candidatos = await cursor.to_list(length=60)

    if candidatos and random.random() < 0.70:
        candidatos.sort(
            key=lambda d: abs(int(d.get("nivel", 1)) - meu_nv)
            + (
                abs(
                    int((d.get("coliseu") or {}).get("gloria", GLORIA_INICIAL))
                    - minha_gloria
                )
                // 40
            )
        )
        escolhido = dict(random.choice(candidatos[: min(5, len(candidatos))]))
        # Balanceia levemente caso o servidor tenha diferença gigante de nível
        nv_op = int(escolhido.get("nivel", 1))
        if abs(nv_op - meu_nv) > 6:
            fator = meu_nv / max(1, nv_op)
            for c_st in ("hp_max", "ataque", "defesa", "espirito", "agilidade"):
                escolhido[c_st] = max(
                    10, round(float(escolhido.get(c_st, 15)) * (0.35 + 0.65 * fator))
                )
            escolhido["nivel"] = meu_nv
        escolhido["_id"] = -999
        escolhido["nome"] = f"Sombra de {escolhido.get('nome', 'Aventureiro')}"
        return LutadorArena(escolhido, equipe="vermelha", eh_ia=True)

    molde = random.choice(GLADIADORES_NPC)
    escala_elo = max(0.88, min(1.25, minha_gloria / 1050.0))
    doc_npc = {
        "_id": -999,
        "nome": molde["nome"],
        "raca": molde["raca"],
        "elemento": molde["elemento"],
        "alinhamento": molde["alinhamento"],
        "acampamento": molde.get("acampamento"),
        "bruxa": molde.get("bruxa"),
        "nivel": meu_nv,
        "hp_max": round(float(jogador.get("hp_max", 100)) * 0.96 * escala_elo),
        "mana_max": max(50, int(jogador.get("mana_max", 60))),
        "estamina_max": max(50, int(jogador.get("estamina_max", 50))),
        "ataque": round(float(jogador.get("ataque", 12)) * 0.95 * escala_elo),
        "defesa": round(float(jogador.get("defesa", 10)) * 0.95 * escala_elo),
        "espirito": round(float(jogador.get("espirito", 12)) * 0.95 * escala_elo),
        "agilidade": round(float(jogador.get("agilidade", 12)) * 0.95),
        "coliseu": {"gloria": minha_gloria},
    }
    return LutadorArena(doc_npc, equipe="vermelha", eh_ia=True)


def criar_embed_coliseu(
    aba: str,
    jogador: dict,
    usuario: discord.abc.User,
    todos_jogadores: List[dict],
) -> discord.Embed:
    col = jogador.get("coliseu") or {}
    gloria = int(col.get("gloria", GLORIA_INICIAL))
    liga = obter_liga_por_gloria(gloria)
    prox = obter_proxima_liga(gloria)

    if aba == "arena":
        vit = int(col.get("vitorias", 0))
        der = int(col.get("derrotas", 0))
        total = vit + der
        taxa = f"{round((vit / total) * 100)}%" if total > 0 else "0%"
        prox_txt = (
            f"Próxima Liga: {prox['emoji']} **{prox['nome']}** (`{prox['gloria_min']} Glória`)"
            if prox
            else "🌟 **VOCÊ ESTÁ NA LIGA MÁXIMA DO COLISEU!**"
        )

        embed = discord.Embed(
            title="🏟️ Coliseu Real de Lugunica — Arena de Gladiadores",
            description=(
                "*Onde cavaleiros, mercenários e cultistas testam sua força perante todo o Reino!*\n\n"
                f"{liga['emoji']} **Sua Liga Atual:** **{liga['nome']}** — **`{gloria} Glória`**\n"
                f"📈 *{prox_txt}*"
            ),
            color=liga["cor"],
        )
        embed.set_thumbnail(url=usuario.display_avatar.url)

        embed.add_field(
            name="📊 Seu Cartel Oficial de Combate",
            value=(
                f"• 🏆 **Vitórias:** `{vit}` | 💀 **Derrotas:** `{der}` *(Aproveitamento: `{taxa}`)*\n"
                f"• 🔥 **Sequência Atual:** `{col.get('streak', 0)}` *(Recorde: `{col.get('melhor_streak', 0)}`)*\n"
                f"• ⚔️ **X1:** `{col.get('vitorias_x1', 0)}` | 👥 **Duplas 2x2:** `{col.get('vitorias_2v2', 0)}` | 🏟️ **Arena Solo:** `{col.get('vitorias_arena', 0)}`"
            ),
            inline=False,
        )

        embed.add_field(
            name="⚔️ Modos de Duelo Disponíveis",
            value=(
                "• **Botão Abaixo (`Lutar no Coliseu`):** Enfrenta imediatamente a *Sombra Tática* de um jogador real do servidor (ou Gladiador Lendário) valendo **Glória e Moedas**!\n"
                "• **`/duelo @oponente [aposta]`:** Chame alguém online para um **X1 ao vivo**!\n"
                "• **`/duelo2v2 @aliado @rival1 @rival2 [aposta]`:** Forme dupla para uma **Batalha 2x2 ao vivo**!"
            ),
            inline=False,
        )
        embed.set_footer(text="Duelos na Arena não consomem seu HP permanente nem acionam penalidade de morte.")
        return embed

    if aba == "ranking":
        ordenados = sorted(
            todos_jogadores,
            key=lambda d: (
                int((d.get("coliseu") or {}).get("gloria", GLORIA_INICIAL)),
                int((d.get("coliseu") or {}).get("vitorias", 0)),
                int(d.get("nivel", 1)),
            ),
            reverse=True,
        )
        meds = ["🥇", "🥈", "🥉"]
        linhas = []
        minha_pos = None

        for idx, d in enumerate(ordenados, start=1):
            if d.get("_id") == jogador["_id"]:
                minha_pos = idx
            if idx <= 10:
                c_d = d.get("coliseu") or {}
                g_d = int(c_d.get("gloria", GLORIA_INICIAL))
                v_d = int(c_d.get("vitorias", 0))
                l_d = int(c_d.get("derrotas", 0))
                lg_d = obter_liga_por_gloria(g_d)
                em_r = RACAS_EMOJIS.get(d.get("raca", ""), "👤")
                icone = meds[idx - 1] if idx <= 3 else f"`#{idx:02d}`"
                eu_txt = " **(Você)**" if d.get("_id") == jogador["_id"] else ""
                linhas.append(
                    f"{icone} {lg_d['emoji']} {em_r} **{d.get('nome', 'Gladiador')}**{eu_txt} — "
                    f"**`{g_d} Glória`** *(`{v_d}V / {l_d}D`)*"
                )

        embed = discord.Embed(
            title="🏆 Ranking Oficial do Coliseu de Lugunica",
            description="\n".join(linhas)
            if linhas
            else "*Nenhum gladiador registrado ainda.*",
            color=0xF1C40F,
        )
        if minha_pos:
            embed.set_footer(
                text=f"Sua posição no Coliseu: #{minha_pos} de {len(ordenados)} gladiadores."
            )
        return embed

    # aba == "premios"
    resgatados = set(col.get("premios_resgatados") or [])
    eh_bispo = jogador.get("alinhamento") == "bispo"
    nome_esp = "Frag. de Fator" if eh_bispo else "Favor(es) de Od"
    linhas_p = []

    for lg in LIGAS_COLISEU:
        pr = lg["premio"]
        if not pr:
            continue
        alcancou = gloria >= lg["gloria_min"]
        ja_pegou = lg["id"] in resgatados

        if ja_pegou:
            status = "✅ *Resgatado*"
        elif alcancou:
            status = "🎁 **DISPONÍVEL PARA RESGATE!**"
        else:
            status = f"🔒 *Requer `{lg['gloria_min']}` Glória*"

        itens_txt = [f"`+{pr['moedas']} 🪙`", f"`+{pr['pedras']}x 💎`"]
        if pr["especiais"] > 0:
            itens_txt.append(f"`+{pr['especiais']} {nome_esp}`")
        if pr["reliquia"] and pr["reliquia"] in RELIQUIAS_COLISEU:
            r_obj = RELIQUIAS_COLISEU[pr["reliquia"]]
            itens_txt.append(f"{r_obj['emoji']} **{r_obj['nome']}**")

        linhas_p.append(
            f"{lg['emoji']} **Liga {lg['nome']} (`{lg['gloria_min']}+ Glória`)** — {status}\n"
            f"┗ {' • '.join(itens_txt)}"
        )

    embed = discord.Embed(
        title="🎖️ Recompensas de Promoção do Coliseu",
        description=(
            f"Sua Glória Atual: {liga['emoji']} **`{gloria} Glória`**\n"
            "Alcance novas ligas em `/coliseu`, `/duelo` ou `/duelo2v2` para desbloquear baús únicos e Relíquias:\n\n"
            + "\n\n".join(linhas_p)
        ),
        color=liga["cor"],
    )
    embed.set_footer(text="Cada marco de Liga pode ser resgatado uma única vez por personagem.")
    return embed


class ViewColiseu(discord.ui.View):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        todos_jogadores: List[dict],
        aba_inicial: str = "arena",
    ):
        super().__init__(timeout=300)
        self.autor_id = autor_id
        self.jogador = jogador
        self.todos_jogadores = todos_jogadores
        self.aba = aba_inicial
        self._trava = asyncio.Lock()
        self._montar_botoes()

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem abriu este painel do Coliseu pode usar estes botões! Use `/coliseu`.",
                ephemeral=True,
            )
            return False
        return True

    def _tem_premio_disponivel(self) -> bool:
        col = self.jogador.get("coliseu") or {}
        gloria = int(col.get("gloria", GLORIA_INICIAL))
        resg = set(col.get("premios_resgatados") or [])
        for lg in LIGAS_COLISEU:
            if lg["premio"] and gloria >= lg["gloria_min"] and lg["id"] not in resg:
                return True
        return False

    def _montar_botoes(self):
        self.clear_items()

        abas = [
            ("arena", "Arena", "🏟️"),
            ("ranking", "Ranking PvP", "🏆"),
            ("premios", "Prêmios de Liga", "🎖️"),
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

        btn_lutar = discord.ui.Button(
            label="Lutar no Coliseu (Ranqueado)",
            emoji="⚔️",
            style=discord.ButtonStyle.danger,
            row=1,
        )
        btn_lutar.callback = self.iniciar_luta_solo
        self.add_item(btn_lutar)

        if self._tem_premio_disponivel():
            btn_resg = discord.ui.Button(
                label="Resgatar Prêmios de Liga!",
                emoji="🎁",
                style=discord.ButtonStyle.success,
                row=1,
            )
            btn_resg.callback = self.resgatar_premios_liga
            self.add_item(btn_resg)

    def _cb_aba(self, nova_aba: str):
        async def _trocar(interaction: discord.Interaction):
            self.aba = nova_aba
            db = obter_db()
            if db is not None:
                await interaction.response.defer()
                atual = await db.jogadores.find_one({"_id": self.autor_id})
                if atual:
                    self.jogador = await garantir_dados_coliseu(db, atual)
                cursor = db.jogadores.find({"raca": {"$exists": True}})
                self.todos_jogadores = await cursor.to_list(length=500)
                self._montar_botoes()
                await interaction.edit_original_response(
                    content=None,
                    embed=criar_embed_coliseu(
                        self.aba, self.jogador, interaction.user, self.todos_jogadores
                    ),
                    view=self,
                )
            else:
                self._montar_botoes()
                await interaction.response.edit_message(
                    content=None,
                    embed=criar_embed_coliseu(
                        self.aba, self.jogador, interaction.user, self.todos_jogadores
                    ),
                    view=self,
                )

        return _trocar

    async def iniciar_luta_solo(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_qualquer_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você já está em uma batalha ativa!", ephemeral=True
                )
                return

            rest = COOLDOWN_COLISEU_SOLO - (
                time.monotonic() - _cooldown_coliseu.get(self.autor_id, 0.0)
            )
            if rest > 0:
                await interaction.response.send_message(
                    f"⏳ Os portões da Arena abrem para sua próxima luta em `{int(rest)}s`!",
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
            atual = await garantir_dados_coliseu(db, atual)

            _cooldown_coliseu[self.autor_id] = time.monotonic()
            _travar_jogadores_pvp([self.autor_id])

            eu_lutador = LutadorArena(atual, equipe="azul", eh_ia=False)
            op_lutador = await gerar_oponente_coliseu_solo(db, atual)

            estado = EstadoArenaPvP(
                "coliseu_solo", [eu_lutador], [op_lutador], aposta=0
            )
            # Se a IA tiver mais Agilidade, ela executa a abertura no Turno 1!
            if estado.lutador_atual.eh_ia:
                acao_abertura = escolher_acao_ia(op_lutador)
                resolver_acao_arena(estado, op_lutador, acao_abertura)
                estado.avancar_proximo_turno()

            view_pvp = ViewArenaPvP(estado)
            await interaction.edit_original_response(
                content=None,
                embed=criar_embed_arena_pvp(estado),
                view=view_pvp,
            )
            view_pvp.mensagem = interaction.message

    async def resgatar_premios_liga(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_qualquer_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de resgatar prêmios!",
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
            atual = await garantir_dados_coliseu(db, atual)
            col = dict(atual.get("coliseu") or {})
            gloria = int(col.get("gloria", GLORIA_INICIAL))
            resgatados = list(col.get("premios_resgatados") or [])

            novos_ids = []
            tot_moedas = 0
            tot_pedras = 0
            tot_esp = 0
            rels: List[str] = []

            for lg in LIGAS_COLISEU:
                pr = lg["premio"]
                if pr and gloria >= lg["gloria_min"] and lg["id"] not in resgatados:
                    novos_ids.append(lg["id"])
                    tot_moedas += pr["moedas"]
                    tot_pedras += pr["pedras"]
                    tot_esp += pr["especiais"]
                    if pr["reliquia"]:
                        rels.append(pr["reliquia"])

            if not novos_ids:
                await interaction.followup.send(
                    "⚠️ Nenhum prêmio novo disponível no momento!",
                    ephemeral=True,
                )
                return

            eh_bispo = atual.get("alinhamento") == "bispo"
            inc_doc: Dict[str, int] = {
                "moedas": tot_moedas,
                "inventario.pedra_magica": tot_pedras,
            }
            if tot_esp > 0:
                if eh_bispo:
                    inc_doc["evangelho.fragmentos_fator"] = tot_esp
                else:
                    inc_doc["od_laguna.favores"] = tot_esp
            for r_id in rels:
                inc_doc[f"arsenal.{r_id}"] = inc_doc.get(f"arsenal.{r_id}", 0) + 1

            nova_lista_resg = resgatados + novos_ids
            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$inc": inc_doc,
                    "$set": {"coliseu.premios_resgatados": nova_lista_resg},
                },
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            self.jogador = await garantir_dados_coliseu(db, ficha_nova)
            cursor = db.jogadores.find({"raca": {"$exists": True}})
            self.todos_jogadores = await cursor.to_list(length=500)
            self._montar_botoes()

            partes = [f"**`+{tot_moedas} 🪙`**", f"**`+{tot_pedras}x 💎 Pedras`**"]
            if tot_esp > 0:
                partes.append(
                    f"**`+{tot_esp} {'Fragmento(s)' if eh_bispo else 'Favor(es)'}`**"
                )
            if rels:
                nomes_r = [
                    f"{RELIQUIAS_COLISEU[r]['emoji']} **{RELIQUIAS_COLISEU[r]['nome']}**"
                    for r in rels
                ]
                partes.append("🌟 **TROFÉU:** " + ", ".join(nomes_r) + " *(veja em `/equipar`)*")

            await interaction.edit_original_response(
                content="🎁 **Recompensas do Coliseu Resgatadas:** " + " • ".join(partes) + "!",
                embed=criar_embed_coliseu(
                    self.aba, self.jogador, interaction.user, self.todos_jogadores
                ),
                view=self,
            )


# =====================================================================
# HOOKS EM LOJA.PY, COMBATE.PY E PERFIL.PY
# =====================================================================


def anexar_coliseu_no_embed_perfil(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    try:
        for f in embed.fields:
            if "Coliseu de Lugunica" in getattr(f, "name", ""):
                return embed

        col = jogador.get("coliseu") or {}
        gloria = int(col.get("gloria", GLORIA_INICIAL))
        vit = int(col.get("vitorias", 0))
        der = int(col.get("derrotas", 0))
        lg = obter_liga_por_gloria(gloria)

        if len(embed.fields) < 24:
            embed.add_field(
                name="🏟️ Coliseu de Lugunica (PvP)",
                value=(
                    f"{lg['emoji']} **Liga {lg['nome']}** (`{gloria} Glória`) • "
                    f"Cartel: **`{vit}V / {der}D`** *(X1: `{col.get('vitorias_x1', 0)}` | 2x2: `{col.get('vitorias_2v2', 0)}`)*"
                ),
                inline=False,
            )
    except Exception:
        pass
    return embed


def instalar_hooks_pvp():
    # 1. Injeta Troféus do Coliseu em loja.EQUIPAMENTOS
    mod_loja = sys.modules.get("loja")
    if mod_loja is not None and isinstance(
        getattr(mod_loja, "EQUIPAMENTOS", None), dict
    ):
        for r_id, r_dados in RELIQUIAS_COLISEU.items():
            if r_id not in mod_loja.EQUIPAMENTOS:
                mod_loja.EQUIPAMENTOS[r_id] = dict(r_dados)

    # 2. Integra trava de PvP em combate.usuario_em_combate
    mod_cb = sys.modules.get("combate")
    if mod_cb is not None and hasattr(mod_cb, "usuario_em_combate"):
        fn_cb = getattr(mod_cb, "usuario_em_combate")
        if not getattr(fn_cb, "_hook_pvp_lock", False):
            def _criar_lock_pvp(fn_orig):
                def _em_combate_com_pvp(user_id: int) -> bool:
                    if usuario_em_pvp(user_id):
                        return True
                    return fn_orig(user_id)

                _em_combate_com_pvp.__dict__.update(
                    getattr(fn_orig, "__dict__", {})
                )
                _em_combate_com_pvp._hook_pvp_lock = True
                return _em_combate_com_pvp

            setattr(mod_cb, "usuario_em_combate", _criar_lock_pvp(fn_cb))

    # 3. Adiciona campo do Coliseu no /perfil
    for nome_mod in ("perfil", "registro"):
        mod_p = sys.modules.get(nome_mod)
        if mod_p is not None and hasattr(mod_p, "criar_embed_perfil"):
            fn_p = getattr(mod_p, "criar_embed_perfil")
            if not getattr(fn_p, "_hook_pvp_perfil", False):
                def _criar_p_pvp(fn_orig):
                    def _perfil_com_pvp(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return anexar_coliseu_no_embed_perfil(emb, jogador)

                    _perfil_com_pvp.__dict__.update(
                        getattr(fn_orig, "__dict__", {})
                    )
                    _perfil_com_pvp._hook_pvp_perfil = True
                    return _perfil_com_pvp

                setattr(mod_p, "criar_embed_perfil", _criar_p_pvp(fn_p))


# =====================================================================
# COG PRINCIPAL (/DUELO, /DUELO2V2 E /COLISEU)
# =====================================================================


class PvP(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_hooks_pvp()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_hooks_pvp()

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
        name="duelo",
        description="Desafie outro jogador para um duelo X1 ao vivo na Arena de Lugunica",
    )
    @app_commands.describe(
        oponente="Jogador que você deseja chamar para o X1",
        aposta="Aposta opcional em Moedas (0 a 5000)",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def duelo(
        self,
        interaction: discord.Interaction,
        oponente: discord.Member,
        aposta: app_commands.Range[int, 0, APOSTA_MAXIMA] = 0,
    ):
        if oponente.bot or oponente.id == interaction.user.id:
            await interaction.response.send_message(
                "⚠️ Escolha outro jogador real do servidor para desafiar no X1!",
                ephemeral=True,
            )
            return

        if verificar_em_qualquer_combate(
            interaction.user.id
        ) or verificar_em_qualquer_combate(oponente.id):
            await interaction.response.send_message(
                "⚔️ Você ou o jogador desafiado já está em uma batalha ativa!",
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
        instalar_hooks_pvp()

        d1 = await db.jogadores.find_one({"_id": interaction.user.id})
        d2 = await db.jogadores.find_one({"_id": oponente.id})

        if not d1 or not (d1.get("raca") and d1.get("elemento")):
            await interaction.followup.send(
                "🏪 Desperte seu personagem primeiro usando `/iniciar`!"
            )
            return
        if not d2 or not (d2.get("raca") and d2.get("elemento")):
            await interaction.followup.send(
                f"🏪 **{oponente.display_name}** ainda não despertou sua ficha em Lugunica (`/iniciar`)!"
            )
            return

        if aposta > 0:
            if int(d1.get("moedas", 0)) < aposta:
                await interaction.followup.send(
                    f"🪙 Você não possui `{aposta} Moedas` para apostar!",
                    ephemeral=True,
                )
                return
            if int(d2.get("moedas", 0)) < aposta:
                await interaction.followup.send(
                    f"🪙 **{oponente.display_name}** não possui `{aposta} Moedas` suficientes para essa aposta!"
                )
                return

        ap_txt = (
            f"🪙 **Aposta:** `{aposta} Moedas` cada *(Pote: `{aposta * 2} 🪙`)*"
            if aposta > 0
            else "🏅 **Valendo Glória no Ranking do Coliseu** *(Sem aposta em moedas)*"
        )
        embed = discord.Embed(
            title="⚔️ Desafio X1 na Arena de Lugunica!",
            description=(
                f"**{interaction.user.display_name}** (Nv.{d1.get('nivel', 1)}) chamou "
                f"**{oponente.display_name}** (Nv.{d2.get('nivel', 1)}) para um duelo **1 vs 1**!\n\n"
                f"{ap_txt}\n"
                "⏳ *O desafiado tem 90 segundos para aceitar abaixo.*"
            ),
            color=0xE67E22,
        )
        view = ViewConviteX1(interaction.user, oponente, aposta)
        msg = await interaction.followup.send(
            content=f"{oponente.mention}, você foi desafiado(a) para um **X1**!",
            embed=embed,
            view=view,
            wait=True,
        )
        view.mensagem = msg

    @app_commands.command(
        name="duelo2v2",
        description="Forme uma dupla e desafie outros 2 jogadores para uma batalha 2x2 na Arena",
    )
    @app_commands.describe(
        aliado="Seu parceiro(a) de dupla (Equipe Azul)",
        rival1="Primeiro oponente da dupla rival (Equipe Vermelha)",
        rival2="Segundo oponente da dupla rival (Equipe Vermelha)",
        aposta="Aposta opcional em Moedas por jogador (0 a 5000)",
    )
    @app_commands.checks.cooldown(1, 4.0, key=lambda i: i.user.id)
    async def duelo2v2(
        self,
        interaction: discord.Interaction,
        aliado: discord.Member,
        rival1: discord.Member,
        rival2: discord.Member,
        aposta: app_commands.Range[int, 0, APOSTA_MAXIMA] = 0,
    ):
        usuarios = [interaction.user, aliado, rival1, rival2]
        if any(u.bot for u in usuarios) or len({u.id for u in usuarios}) < 4:
            await interaction.response.send_message(
                "⚠️ O duelo **2x2** exige **4 jogadores reais e diferentes** (você, 1 aliado e 2 rivais)!",
                ephemeral=True,
            )
            return

        for u in usuarios:
            if verificar_em_qualquer_combate(u.id):
                await interaction.response.send_message(
                    f"⚔️ **{u.display_name}** já está em uma batalha ativa no momento!",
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
        instalar_hooks_pvp()

        for u in usuarios:
            d = await db.jogadores.find_one({"_id": u.id})
            if not d or not (d.get("raca") and d.get("elemento")):
                await interaction.followup.send(
                    f"🏪 **{u.display_name}** ainda não despertou sua ficha em Lugunica (`/iniciar`)!"
                )
                return
            if aposta > 0 and int(d.get("moedas", 0)) < aposta:
                await interaction.followup.send(
                    f"🪙 **{u.display_name}** não possui `{aposta} Moedas` para cobrir a aposta do 2x2!"
                )
                return

        view = ViewConvite2v2(usuarios, aposta)
        embed = criar_embed_lobby_2v2(usuarios, view.prontos, aposta)
        mencoes = f"{aliado.mention} {rival1.mention} {rival2.mention}"
        msg = await interaction.followup.send(
            content=f"⚔️ {mencoes} — **{interaction.user.display_name}** abriu uma **Arena 2x2**! Confirmem abaixo:",
            embed=embed,
            view=view,
            wait=True,
        )
        view.mensagem = msg

    @app_commands.command(
        name="coliseu",
        description="Entre no Coliseu de Lugunica, lute partidas ranqueadas, veja o Top PvP e resgate troféus",
    )
    @app_commands.describe(
        aba="Escolha qual seção do Coliseu deseja abrir (opcional)"
    )
    @app_commands.choices(
        aba=[
            app_commands.Choice(
                name="🏟️ Arena & Meu Cartel PvP", value="arena"
            ),
            app_commands.Choice(
                name="🏆 Ranking dos Gladiadores (Glória)", value="ranking"
            ),
            app_commands.Choice(
                name="🎖️ Prêmios & Relíquias de Liga", value="premios"
            ),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def coliseu(
        self,
        interaction: discord.Interaction,
        aba: Optional[app_commands.Choice[str]] = None,
    ):
        if verificar_em_qualquer_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em uma batalha ativa! Finalize-a antes de entrar no Coliseu.",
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
        instalar_hooks_pvp()

        jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        if not jogador or not (jogador.get("raca") and jogador.get("elemento")):
            await interaction.followup.send(
                "🏪 Desperte seu personagem primeiro usando `/iniciar`!"
            )
            return

        jogador = await garantir_dados_coliseu(db, jogador)
        cursor = db.jogadores.find({"raca": {"$exists": True}})
        todos_jogs = await cursor.to_list(length=500)

        aba_val = aba.value if aba else "arena"
        embed = criar_embed_coliseu(
            aba_val, jogador, interaction.user, todos_jogs
        )
        view = ViewColiseu(
            interaction.user.id, jogador, todos_jogs, aba_inicial=aba_val
        )
        await interaction.followup.send(embed=embed, view=view)


async def _sincronizar_hooks_pvp_boot():
    for atraso in (0.5, 2.5, 5.0):
        await asyncio.sleep(atraso)
        instalar_hooks_pvp()


async def setup(bot: commands.Bot):
    await bot.add_cog(PvP(bot))
    try:
        asyncio.create_task(_sincronizar_hooks_pvp_boot())
    except Exception:
        instalar_hooks_pvp()
