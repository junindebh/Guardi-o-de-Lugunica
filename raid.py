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

# Horário oficial de Brasília (UTC-3) para Sexta 00:00 até Domingo 23:59
FUSO_BRT = datetime.timezone(datetime.timedelta(hours=-3))

TURNOS_POR_INCURSAO = 4
COOLDOWN_INCURSAO_SEG = 300.0  # 5 minutos entre incursões (ou 2 Pedras para marchar já)
TIMEOUT_INCURSAO_SEG = 180.0
PONTOS_POR_NIVEL = 4

_incursoes_ativas: Dict[int, float] = {}
_cooldown_raid: Dict[int, float] = {}

RELIQUIAS_RAID = {
    "espada_hakugei": {
        "nome": "Lâmina de Osso de Hakugei",
        "emoji": "🐋",
        "slot": "arma",
        "nivel_min": 10,
        "preco": 3600,
        "pedras": 0,
        "alinhamento": "exclusivo_evento",
        "bonus": {"ataque": 18, "agilidade": 11, "hp_max": 45},
        "descricao": "Relíquia de Raid esculpida na presa da Baleia Branca; corta até através da névoa.",
    },
    "manto_oousagi": {
        "nome": "Pelagem Voraz do Grande Coelho",
        "emoji": "🐇",
        "slot": "armadura",
        "nivel_min": 20,
        "preco": 5200,
        "pedras": 0,
        "alinhamento": "exclusivo_evento",
        "bonus": {"hp_max": 155, "defesa": 18, "agilidade": 14, "estamina_max": 24},
        "descricao": "Relíquia de Raid tecida da calamidade alva; concede vitalidade e reflexos insaciáveis.",
    },
    "nucleo_kurohebi": {
        "nome": "Olho Cristalizado da Serpente Negra",
        "emoji": "🐍",
        "slot": "amuleto",
        "nivel_min": 30,
        "preco": 7400,
        "pedras": 0,
        "alinhamento": "exclusivo_evento",
        "bonus": {"ataque": 25, "espirito": 28, "mana_max": 65, "hp_max": 100},
        "descricao": "Relíquia de Raid pulsante com o veneno ancestral de Daphne; amplifica magia e letalidade.",
    },
}

CHEFES_RAID = [
    {
        "id": "baleia_branca",
        "nome": "Baleia Branca (Hakugei)",
        "titulo": "A Grande Mabesta da Névoa",
        "emoji": "🐋",
        "cor": 0x5DADE2,
        "hp_base": 12000,
        "guarnicao_base": 10000,
        "ataque_base": 36,
        "defesa_base": 16,
        "reliquia_id": "espada_hakugei",
        "mecanica_nome": "Névoa da Existência",
        "mecanica_desc": "Dispersa bônus temporários ou reduz o impacto de golpes diretos em 20% dos turnos.",
        "moedas_bau": 950,
        "pedras_bau": 6,
    },
    {
        "id": "grande_coelho",
        "nome": "O Grande Coelho (Oousagi)",
        "titulo": "A Maré Voraz Infinita",
        "emoji": "🐇",
        "cor": 0xE74C3C,
        "hp_base": 22000,
        "guarnicao_base": 18000,
        "ataque_base": 48,
        "defesa_base": 22,
        "reliquia_id": "manto_oousagi",
        "mecanica_nome": "Enxame Multiplicador",
        "mecanica_desc": "Ataca em bando voraz, desferindo mordidas duplas que ignoram parte da armadura.",
        "moedas_bau": 1550,
        "pedras_bau": 10,
    },
    {
        "id": "serpente_negra",
        "nome": "A Serpente Negra (Kurohebi)",
        "titulo": "A Praga Viva de Daphne",
        "emoji": "🐍",
        "cor": 0x8E44AD,
        "hp_base": 35000,
        "guarnicao_base": 28000,
        "ataque_base": 62,
        "defesa_base": 30,
        "reliquia_id": "nucleo_kurohebi",
        "mecanica_nome": "Terra Maldita",
        "mecanica_desc": "Corrói o campo de batalha com miasma venenoso ao final de cada turno.",
        "moedas_bau": 2400,
        "pedras_bau": 15,
    },
]

HABILIDADES_RACA_RAID = {
    "humano": {"nome": "Postura de Cavaleiro", "emoji": "🛡️", "custo": 20},
    "meio_elfo": {"nome": "Ressonância Espiritual", "emoji": "✨", "custo": 20},
    "oni": {"nome": "Chifre Desperto", "emoji": "👹", "custo": 25},
    "homem_fera": {"nome": "Investida Selvagem", "emoji": "🐾", "custo": 20},
}

MAGIAS_RAID = {
    "fogo": {"nome": "Goa", "emoji": "🔥"},
    "agua": {"nome": "Huma", "emoji": "💧"},
    "vento": {"nome": "Fura", "emoji": "🌪️"},
    "terra": {"nome": "Dona", "emoji": "🪨"},
    "yin": {"nome": "Shamak", "emoji": "🌑"},
    "yang": {"nome": "Jiwald", "emoji": "☀️"},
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


def usuario_em_incursao_raid(user_id: int) -> bool:
    inicio = _incursoes_ativas.get(user_id)
    if inicio is None:
        return False
    if (time.monotonic() - inicio) >= TIMEOUT_INCURSAO_SEG:
        _incursoes_ativas.pop(user_id, None)
        return False
    return True


def _iniciar_trava_raid(user_id: int):
    _incursoes_ativas[user_id] = time.monotonic()


def _encerrar_trava_raid(user_id: int):
    _incursoes_ativas.pop(user_id, None)


def verificar_em_qualquer_combate(user_id: int) -> bool:
    if usuario_em_incursao_raid(user_id):
        return True
    try:
        import combate
        return combate.usuario_em_combate(user_id)
    except Exception:
        return False


def barra_progresso(atual: int, maximo: int, blocos: int = 10) -> str:
    maximo = max(1, maximo)
    atual = max(0, min(atual, maximo))
    cheios = round((atual / maximo) * blocos)
    if atual > 0 and cheios == 0:
        cheios = 1
    return "▰" * cheios + "▱" * (blocos - cheios)


def agora_brasilia() -> datetime.datetime:
    return datetime.datetime.now(FUSO_BRT)


def calcular_janela_fim_de_semana(
    dt_ref: Optional[datetime.datetime] = None,
) -> Tuple[bool, str, int, int]:
    """
    Retorna (eh_fim_de_semana, semana_id, prox_sexta_ts, fim_domingo_ts).
    Sexta (4), Sábado (5) e Domingo (6) em BRT compartilham o mesmo ISO (ano, semana).
    """
    dt = dt_ref or agora_brasilia()
    iso_ano, iso_sem, _ = dt.isocalendar()
    semana_id = f"{iso_ano}-S{iso_sem:02d}"
    wd = dt.weekday()  # 0=Seg .. 3=Qui, 4=Sex, 5=Sab, 6=Dom

    eh_fds = wd in (4, 5, 6)

    # Segunda-feira 00:00 desta semana ISO
    inicio_segunda = datetime.datetime(
        dt.year, dt.month, dt.day, 0, 0, 0, tzinfo=FUSO_BRT
    ) - datetime.timedelta(days=wd)
    sexta_desta_semana = inicio_segunda + datetime.timedelta(days=4)
    fim_domingo_desta_semana = (
        inicio_segunda + datetime.timedelta(days=7) - datetime.timedelta(seconds=1)
    )

    if eh_fds:
        prox_sexta = sexta_desta_semana + datetime.timedelta(days=7)
    else:
        prox_sexta = sexta_desta_semana

    return (
        eh_fds,
        semana_id,
        int(prox_sexta.timestamp()),
        int(fim_domingo_desta_semana.timestamp()),
    )


def raid_esta_aberta(
    raid_doc: Optional[dict], dt_ref: Optional[datetime.datetime] = None
) -> bool:
    eh_fds, _, _, _ = calcular_janela_fim_de_semana(dt_ref)
    if eh_fds:
        return True
    if raid_doc:
        forcada_ate = int(raid_doc.get("abertura_forcada_ate_ts", 0))
        agora_ts = int((dt_ref or agora_brasilia()).timestamp())
        if forcada_ate > agora_ts:
            return True
    return False


def _montar_dados_estagio(estagio_num: int) -> dict:
    idx = (max(1, estagio_num) - 1) % len(CHEFES_RAID)
    ciclo_extra = (max(1, estagio_num) - 1) // len(CHEFES_RAID)
    molde = CHEFES_RAID[idx]
    escala = 1.0 + (ciclo_extra * 0.45)

    hp_max = round(molde["hp_base"] * escala)
    guarnicao_max = round(molde["guarnicao_base"] * escala)
    sufixo_pesadelo = (
        f" [Pesadelo +{ciclo_extra}]" if ciclo_extra > 0 else ""
    )

    return {
        "estagio": estagio_num,
        "chefe_id": molde["id"],
        "chefe_nome": molde["nome"] + sufixo_pesadelo,
        "chefe_titulo": molde["titulo"],
        "chefe_emoji": molde["emoji"],
        "cor": molde["cor"],
        "reliquia_id": molde["reliquia_id"],
        "mecanica_nome": molde["mecanica_nome"],
        "mecanica_desc": molde["mecanica_desc"],
        "hp_max": hp_max,
        "hp_atual": hp_max,
        "guarnicao_max": guarnicao_max,
        "guarnicao_atual": guarnicao_max,
        "furia_miasma": 0,  # 0 a 30%
        "moedas_bau": round(molde["moedas_bau"] * (1.0 + ciclo_extra * 0.35)),
        "pedras_bau": round(molde["pedras_bau"] * (1.0 + ciclo_extra * 0.35)),
        "participantes_estagio": {},
    }


async def _distribuir_baus_estagio(
    db, raid_doc: dict, lado_vencedor: str, motivo_fim: str
) -> dict:
    """
    Credita baús pendentes para todos que participaram do estágio encerrado.
    lado_vencedor: "cidadao" (Mabesta Subjugada) ou "bispo" (Vanguarda Destruída / Sobreviveu Domingo).
    """
    part_est = raid_doc.get("participantes_estagio") or {}
    if not part_est:
        return {"vencedor": lado_vencedor, "premiados": 0}

    moedas_base = int(raid_doc.get("moedas_bau", 1000))
    pedras_base = int(raid_doc.get("pedras_bau", 6))
    reliquia_id = raid_doc.get("reliquia_id", "espada_hakugei")
    chefe_nome = raid_doc.get("chefe_nome", "Grande Mabesta")
    chefe_emoji = raid_doc.get("chefe_emoji", "🐋")
    estagio_num = int(raid_doc.get("estagio", 1))

    # Ordena por pontos no estágio para bônus MVP Top 3
    ranking_est = sorted(
        part_est.items(),
        key=lambda kv: int((kv[1] or {}).get("pontos", 0)),
        reverse=True,
    )
    mvp_ids = [kv[0] for kv in ranking_est[:3]]

    premiados = 0
    for uid_str, p_info in ranking_est:
        pts = int((p_info or {}).get("pontos", 0))
        if pts <= 0:
            continue
        try:
            uid_int = int(uid_str)
        except ValueError:
            continue

        alin_jog = (p_info or {}).get("alinhamento", "cidadao")
        venceu = alin_jog == lado_vencedor
        pos_mvp = (mvp_ids.index(uid_str) + 1) if uid_str in mvp_ids else 0

        fator_mvp = {1: 1.45, 2: 1.25, 3: 1.15}.get(pos_mvp, 1.0)
        fator_contrib = min(1.50, 0.85 + (pts / 1200.0))

        if venceu:
            moedas_p = round(moedas_base * fator_mvp * fator_contrib)
            pedras_p = max(3, round(pedras_base * fator_mvp))
            especiais = 2 + (1 if pos_mvp == 1 else 0)
            prestigio_p = 85 + (25 if pos_mvp > 0 else 0)
            chance_rel = min(
                1.0,
                0.35
                + (0.65 if pos_mvp == 1 else (0.25 if pos_mvp in (2, 3) else 0.0))
                + min(0.30, pts / 2500.0),
            )
            ganhou_rel = reliquia_id if (random.random() < chance_rel) else None
        else:
            # Recompensa de resistência / carnificina para quem lutou no lado oposto
            moedas_p = max(180, round(moedas_base * 0.42 * fator_contrib))
            pedras_p = max(2, round(pedras_base * 0.40))
            especiais = 1 if pts >= 350 else 0
            prestigio_p = 35
            ganhou_rel = (
                reliquia_id if (pos_mvp == 1 and random.random() < 0.25) else None
            )

        bau = {
            "semana_id": raid_doc.get("_id", ""),
            "estagio": estagio_num,
            "chefe_nome": chefe_nome,
            "chefe_emoji": chefe_emoji,
            "venceu": venceu,
            "motivo": motivo_fim,
            "pos_mvp": pos_mvp,
            "moedas": moedas_p,
            "pedras": pedras_p,
            "favores_od": especiais if alin_jog != "bispo" else 0,
            "fragmentos_fator": especiais if alin_jog == "bispo" else 0,
            "miasma_extra": 2 if (alin_jog == "bispo" and venceu) else 0,
            "prestigio": prestigio_p,
            "reliquia_id": ganhou_rel,
        }

        await db.jogadores.update_one(
            {"_id": uid_int},
            {"$push": {"baus_raid_pendentes": bau}},
        )
        premiados += 1

    # Impacta a Seleção Real / Integridade de Lugunica se acampamento.py estiver ativo
    try:
        import acampamento as mod_ac
        if lado_vencedor == "bispo":
            await mod_ac.adicionar_progresso_faccao(
                db, "culto", poder_add=90, cidade_add=60, delta_integridade=-4
            )
        else:
            est_glob = await mod_ac.obter_ou_iniciar_temporada(db)
            nova_int = min(100, int(est_glob.get("integridade_lugunica", 80)) + 4)
            await db.selecao_real.update_one(
                {"_id": "estado_global"},
                {"$set": {"integridade_lugunica": nova_int}},
            )
    except Exception:
        pass

    return {
        "estagio": estagio_num,
        "chefe_nome": chefe_nome,
        "chefe_emoji": chefe_emoji,
        "vencedor": lado_vencedor,
        "motivo": motivo_fim,
        "premiados": premiados,
    }


async def obter_ou_atualizar_raid_global(
    db, dt_ref: Optional[datetime.datetime] = None
) -> Tuple[dict, Optional[dict]]:
    """
    Retorna (raid_atual_doc, ultima_raid_anterior_doc).
    Se uma raid de semana anterior ficou aberta após Domingo 23:59, encerra-a com triunfo da Calamidade/Culto.
    """
    dt = dt_ref or agora_brasilia()
    agora_ts = int(dt.timestamp())
    _, semana_id, _, fim_domingo_ts = calcular_janela_fim_de_semana(dt)

    # Verifica se há alguma raid anterior não encerrada cujo domingo já passou
    cursor_ant = db.raids_globais.find(
        {"_id": {"$ne": semana_id}, "encerrada": False}
    )
    antigas_abertas = await cursor_ant.to_list(length=5)
    for ant in antigas_abertas:
        if agora_ts > int(ant.get("fim_domingo_ts", 0)) and agora_ts > int(
            ant.get("abertura_forcada_ate_ts", 0)
        ):
            res_fecho = await db.raids_globais.update_one(
                {"_id": ant["_id"], "encerrada": False},
                {"$set": {"encerrada": True}},
            )
            if res_fecho.modified_count > 0:
                await _distribuir_baus_estagio(
                    db,
                    ant,
                    lado_vencedor="bispo",
                    motivo_fim="A Grande Mabesta sobreviveu ao fim de semana e devastou a região!",
                )

    raid_atual = await db.raids_globais.find_one({"_id": semana_id})
    if not raid_atual:
        dados_est1 = _montar_dados_estagio(1)
        novo_doc = {
            "_id": semana_id,
            "criada_ts": agora_ts,
            "fim_domingo_ts": fim_domingo_ts,
            "abertura_forcada_ate_ts": 0,
            "encerrada": False,
            "historico_estagios": [],
            "participantes_totais": {},
            **dados_est1,
        }
        await db.raids_globais.update_one(
            {"_id": semana_id}, {"$setOnInsert": novo_doc}, upsert=True
        )
        raid_atual = (
            await db.raids_globais.find_one({"_id": semana_id}) or novo_doc
        )

    # Busca última raid anterior para exibir MVP na Vigília (Seg-Qui)
    cursor_hist = db.raids_globais.find({"_id": {"$ne": semana_id}})
    lista_hist = await cursor_hist.to_list(length=10)
    ultima_ant = None
    if lista_hist:
        lista_hist.sort(key=lambda d: int(d.get("criada_ts", 0)), reverse=True)
        ultima_ant = lista_hist[0]

    return raid_atual, ultima_ant


def aplicar_xp_personagem_raid(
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


# =====================================================================
# EMBEDS DO HUB DE RAID (/RAID) — VIGÍLIA (SEG-QUI) E ATIVA (SEX-DOM)
# =====================================================================


def _formatar_top_raid(
    participantes: dict, alinhamento_filtro: str, limite: int = 3
) -> str:
    filtrados = [
        (uid, d)
        for uid, d in (participantes or {}).items()
        if (d or {}).get("alinhamento") == alinhamento_filtro
        and int((d or {}).get("pontos", 0)) > 0
    ]
    filtrados.sort(key=lambda kv: int(kv[1].get("pontos", 0)), reverse=True)
    if not filtrados:
        return "*Nenhum combatente registrou incursão ainda.*"

    meds = ["🥇", "🥈", "🥉"]
    linhas = []
    for idx, (_, d) in enumerate(filtrados[:limite]):
        icone = meds[idx] if idx < 3 else f"`#{idx + 1}`"
        linhas.append(
            f"{icone} **{d.get('nome', 'Aventureiro')}** — `{d.get('pontos', 0)}` pts"
        )
    return "\n".join(linhas)


def criar_embed_vigilia_raid(
    jogador: dict,
    raid_atual: dict,
    ultima_raid: Optional[dict],
) -> discord.Embed:
    _, _, prox_sexta_ts, _ = calcular_janela_fim_de_semana()
    baus = jogador.get("baus_raid_pendentes") or []
    eh_bispo = jogador.get("alinhamento") == "bispo"

    papel_txt = (
        "🌑 **Seu Papel no Fim de Semana (Bispo do Pecado):**\n"
        "Como as Grandes Mabestas foram criadas por Daphne e servem ao terror do Culto, **você NÃO ajuda a matá-las**! "
        "Suas incursões emboscam a **Vanguarda Real de Subjugação** e **infundem Miasma** na besta para que ela destrua o exército do Reino!"
        if eh_bispo
        else "🛡️ **Seu Papel no Fim de Semana (Cidadão de Lugunica):**\n"
        "Una forças com todos os acampamentos do Reino para **subjugar as Três Grandes Mabestas** (*Baleia Branca, Grande Coelho e Serpente Negra*) "
        "e proteger a **Vanguarda Real** contra as sabotagens dos Bispos do Pecado!"
    )

    alerta_bau = (
        f"\n\n🎁 **VOCÊ TEM `{len(baus)}` BAÚ(S) DE RAID PRONTO(S) PARA RESGATE ABAIXO!**"
        if baus
        else ""
    )

    embed = discord.Embed(
        title="🌫️ Vigília das Calamidades — Raids de Fim de Semana",
        description=(
            "A névoa densa repousa sobre as fronteiras de Lugunica. As **Raids Globais das Grandes Mabestas** "
            "abrem exclusivamente de **Sexta-feira (00:00) até Domingo (23:59)** *(Horário de Brasília)*!\n\n"
            f"⏳ **Próxima Aparição:** <t:{prox_sexta_ts}:R> (<t:{prox_sexta_ts}:F>)\n\n"
            f"{papel_txt}"
            f"{alerta_bau}"
        ),
        color=0x5B2C6F if eh_bispo else 0x3498DB,
    )

    embed.add_field(
        name="🐉 As 3 Grandes Mabestas & Relíquias Exclusivas",
        value=(
            "1️⃣ 🐋 **Baleia Branca** $\\rightarrow$ *Lâmina de Osso de Hakugei* (`+18 ATQ | +11 AGI | +45 HP`)\n"
            "2️⃣ 🐇 **O Grande Coelho** $\\rightarrow$ *Pelagem Voraz de Oousagi* (`+155 HP | +18 DEF | +14 AGI`)\n"
            "3️⃣ 🐍 **A Serpente Negra** $\\rightarrow$ *Olho de Kurohebi* (`+25 ATQ | +28 ESP | +65 Mana`)"
        ),
        inline=False,
    )

    fonte_mvp = raid_atual if (raid_atual.get("participantes_totais")) else ultima_raid
    if fonte_mvp and fonte_mvp.get("participantes_totais"):
        pt = fonte_mvp["participantes_totais"]
        embed.add_field(
            name="🛡️ Destaques da Subjugação",
            value=_formatar_top_raid(pt, "cidadao", 3),
            inline=True,
        )
        embed.add_field(
            name="🌑 Destaques do Cataclismo",
            value=_formatar_top_raid(pt, "bispo", 3),
            inline=True,
        )

    embed.set_footer(
        text="Prepare seu nível, equipamentos e companheiro durante a semana para os espólios de sexta a domingo!"
    )
    return embed


def criar_embed_painel_raid_ativa(
    jogador: dict, raid_doc: dict
) -> discord.Embed:
    eh_bispo = jogador.get("alinhamento") == "bispo"
    uid_str = str(jogador["_id"])
    part_tot = (raid_doc.get("participantes_totais") or {}).get(uid_str) or {}
    part_est = (raid_doc.get("participantes_estagio") or {}).get(uid_str) or {}
    baus = jogador.get("baus_raid_pendentes") or []

    hp_at = max(0, int(raid_doc.get("hp_atual", 12000)))
    hp_mx = max(1, int(raid_doc.get("hp_max", 12000)))
    gu_at = max(0, int(raid_doc.get("guarnicao_atual", 10000)))
    gu_mx = max(1, int(raid_doc.get("guarnicao_max", 10000)))
    furia = int(raid_doc.get("furia_miasma", 0))
    estagio = int(raid_doc.get("estagio", 1))

    eh_fds, _, _, fim_dom_ts = calcular_janela_fim_de_semana()
    forcada_ate = int(raid_doc.get("abertura_forcada_ate_ts", 0))
    ts_fecho = fim_dom_ts if eh_fds else forcada_ate

    rel_id = raid_doc.get("reliquia_id", "espada_hakugei")
    rel_info = RELIQUIAS_RAID.get(rel_id, RELIQUIAS_RAID["espada_hakugei"])

    objetivo_txt = (
        "🌑 **Objetivo do Culto da Bruxa:** Ataque a **Vanguarda Real** até `0 HP` e infunda **Miasma** para curar e enfurecer a Mabesta!"
        if eh_bispo
        else "🛡️ **Objetivo de Lugunica:** Ataque a **Grande Mabesta** até `0 HP` e proteja a **Vanguarda Real** contra o Culto!"
    )

    alerta_bau = (
        f"\n🎁 **Você possui `{len(baus)}` Baú(s) de Raid pronto(s) para abrir!**"
        if baus
        else ""
    )

    embed = discord.Embed(
        title=f"{raid_doc['chefe_emoji']} RAID GLOBAL (Estágio {estagio}): {raid_doc['chefe_nome']}",
        description=(
            f"*{raid_doc['chefe_titulo']}* • ⏳ Encerra <t:{ts_fecho}:R>\n"
            f"⚠️ **{raid_doc['mecanica_nome']}:** {raid_doc['mecanica_desc']}\n\n"
            f"{objetivo_txt}"
            f"{alerta_bau}"
        ),
        color=raid_doc.get("cor", 0xE74C3C),
    )

    embed.add_field(
        name=f"{raid_doc['chefe_emoji']} Grande Mabesta (Alvo dos Cidadãos)",
        value=(
            f"❤️ `{barra_progresso(hp_at, hp_mx, 10)}` **{hp_at}/{hp_mx} HP**\n"
            f"🌑 **Fúria de Miasma:** `+{furia}% ATQ` *(Alimentada pelo Culto)*"
        ),
        inline=False,
    )

    embed.add_field(
        name="🛡️ Vanguarda Real de Subjugação (Alvo dos Bispos)",
        value=(
            f"🛡️ `{barra_progresso(gu_at, gu_mx, 10)}` **{gu_at}/{gu_mx} HP**\n"
            "*Se cair a 0 HP, o Culto da Bruxa e a Mabesta vencem este estágio!*"
        ),
        inline=False,
    )

    pt_all = raid_doc.get("participantes_totais") or {}
    embed.add_field(
        name="⚔️ Top Subjugação (Reino)",
        value=_formatar_top_raid(pt_all, "cidadao", 3),
        inline=True,
    )
    embed.add_field(
        name="🌑 Top Cataclismo (Culto)",
        value=_formatar_top_raid(pt_all, "bispo", 3),
        inline=True,
    )

    embed.add_field(
        name="🎖️ Sua Contribuição & Espólio em Disputa",
        value=(
            f"• **Seus Pontos neste Estágio:** `{part_est.get('pontos', 0)}` *(Total no FDS: `{part_tot.get('pontos', 0)}`)*\n"
            f"• **Baú Base do Estágio:** `~{raid_doc.get('moedas_bau', 950)} 🪙` + `{raid_doc.get('pedras_bau', 6)}x 💎` + `Favores/Fragmentos`\n"
            f"• **Relíquia Rara:** {rel_info['emoji']} **{rel_info['nome']}**"
        ),
        inline=False,
    )

    hist = raid_doc.get("historico_estagios") or []
    if hist:
        ult = hist[-1]
        venc_txt = (
            "🛡️ Subjugada por Lugunica"
            if ult.get("vencedor") == "cidadao"
            else "🌑 Massacre do Culto"
        )
        embed.set_footer(
            text=f"Estágio anterior ({ult.get('chefe_nome')}): {venc_txt} • Cooldown: 5 min por incursão"
        )
    else:
        embed.set_footer(
            text="Cada incursão dura até 4 turnos intensos e não consome suas moedas caso você caia!"
        )
    return embed


# =====================================================================
# MOTOR DE INCURSÃO DE RAID (4 TURNOS ASSIMÉTRICOS)
# =====================================================================


class EstadoIncursaoRaid:
    def __init__(
        self,
        usuario: discord.abc.User,
        jogador: dict,
        raid_doc: dict,
    ):
        self.usuario = usuario
        self.jogador = jogador
        self.raid_doc = raid_doc
        self.eh_bispo = jogador.get("alinhamento") == "bispo"
        self.estagio_inicial = int(raid_doc.get("estagio", 1))
        self.turno = 1
        self.encerrado = False

        # Status temporários da incursão (baseados na ficha real, sem penalizar o banco ao sair)
        self.hp_max = int(jogador.get("hp_max", 100))
        self.hp_atual = self.hp_max
        self.mana_max = int(jogador.get("mana_max", 50))
        self.mana_atual = self.mana_max
        self.est_max = int(jogador.get("estamina_max", 50))
        self.est_atual = self.est_max

        self.dano_acumulado = 0
        self.suporte_acumulado = 0
        self.pontos_acumulados = 0

        self.barreira_terra = False
        self.turnos_yang = 0
        self.turnos_def_tatica = 0
        self.turnos_chifre = 0
        self.reflexo_selvagem = False
        self.turnos_shamak = 0

        idx_c = (max(1, self.estagio_inicial) - 1) % len(CHEFES_RAID)
        self.molde_chefe = CHEFES_RAID[idx_c]

        if self.eh_bispo:
            self.logs: List[str] = [
                f"🌑 Você avançou pelas sombras para emboscar a **Vanguarda Real** e fortalecer {raid_doc['chefe_emoji']} **{raid_doc['chefe_nome']}**!"
            ]
        else:
            self.logs = [
                f"⚔️ Você avançou na linha de frente contra {raid_doc['chefe_emoji']} **{raid_doc['chefe_nome']}**!"
            ]

    @property
    def custo_mana(self) -> int:
        base = min(40, 15 + (max(1, int(self.jogador.get("nivel", 1))) - 1) // 5)
        prot = self.jogador.get("protecao_divina")
        if (
            not self.eh_bispo
            and isinstance(prot, dict)
            and prot.get("id") == "artes_espirituais"
        ):
            base = max(6, base - (1 + int(prot.get("nivel", 1)) // 2))
        return base

    @property
    def hab_info(self) -> dict:
        return HABILIDADES_RACA_RAID.get(
            self.jogador.get("raca", "humano"),
            HABILIDADES_RACA_RAID["humano"],
        )

    @property
    def mag_info(self) -> dict:
        return MAGIAS_RAID.get(
            self.jogador.get("elemento", "fogo"), MAGIAS_RAID["fogo"]
        )

    def registrar_log(self, txt: str):
        self.logs.append(txt)
        if len(self.logs) > 6:
            self.logs = self.logs[-6:]

    def _obter_atq(self) -> float:
        atq = float(self.jogador.get("ataque", 12))
        if self.jogador.get("raca") == "oni" and (self.hp_atual / max(1, self.hp_max)) < 0.50:
            atq *= 1.25
        if self.turnos_chifre > 0:
            atq *= 1.25
        if self.turnos_yang > 0:
            atq *= 1.20

        if self.eh_bispo:
            atq *= 1.10  # Bônus do Culto em incursão de calamidade
            aut = self.jogador.get("autoridade")
            if isinstance(aut, dict) and aut.get("bruxa") in ("minerva", "satella"):
                atq *= 1.15
        else:
            acamp = self.jogador.get("acampamento")
            if acamp == "crusch":
                atq *= 1.08
            elif acamp == "priscilla" and (self.hp_atual / max(1, self.hp_max)) >= 0.70:
                atq *= 1.12
            prot = self.jogador.get("protecao_divina")
            if isinstance(prot, dict) and prot.get("id") == "espadachim":
                atq *= 1.0 + (0.10 + int(prot.get("nivel", 1)) * 0.03)
        return atq

    def _obter_def(self) -> float:
        defesa = float(self.jogador.get("defesa", 10))
        if self.turnos_def_tatica > 0:
            defesa *= 1.40
        if self.turnos_yang > 0:
            defesa *= 1.20
        if not self.eh_bispo and self.jogador.get("acampamento") == "crusch":
            defesa *= 1.08
        return defesa

    def _rolar_crit(self, extra: float = 0.0) -> bool:
        agi = float(self.jogador.get("agilidade", 10))
        b_raca = 0.08 if self.jogador.get("raca") == "homem_fera" else 0.0
        b_extra = 0.0
        if self.eh_bispo:
            aut = self.jogador.get("autoridade")
            if isinstance(aut, dict) and aut.get("bruxa") == "typhon":
                b_extra += 0.08 + int(aut.get("nivel", 1)) * 0.02
        else:
            if self.jogador.get("acampamento") == "priscilla":
                b_extra += 0.08
        return random.random() < min(0.70, 0.06 + b_raca + (agi * 0.0045) + b_extra + extra)


def criar_embed_incursao_raid(estado: EstadoIncursaoRaid) -> discord.Embed:
    rd = estado.raid_doc
    hp_chefe = max(0, int(rd.get("hp_atual", 1)))
    mx_chefe = max(1, int(rd.get("hp_max", 1)))
    hp_guar = max(0, int(rd.get("guarnicao_atual", 1)))
    mx_guar = max(1, int(rd.get("guarnicao_max", 1)))
    furia = int(rd.get("furia_miasma", 0))

    titulo_frente = (
        f"🌑 Incursão do Culto — Turno {estado.turno}/{TURNOS_POR_INCURSAO}"
        if estado.eh_bispo
        else f"⚔️ Incursão de Subjugação — Turno {estado.turno}/{TURNOS_POR_INCURSAO}"
    )

    embed = discord.Embed(
        title=f"{rd['chefe_emoji']} {rd['chefe_nome']} • {titulo_frente}",
        description="\n".join(estado.logs),
        color=0x5B2C6F if estado.eh_bispo else rd.get("cor", 0x3498DB),
    )

    embed.add_field(
        name="🌐 Estado Global do Campo de Batalha",
        value=(
            f"{rd['chefe_emoji']} **Mabesta:** `{barra_progresso(hp_chefe, mx_chefe, 8)}` **{hp_chefe}/{mx_chefe}** *(🌑 Fúria `+{furia}%`)*\n"
            f"🛡️ **Vanguarda Real:** `{barra_progresso(hp_guar, mx_guar, 8)}` **{hp_guar}/{mx_guar}**"
        ),
        inline=False,
    )

    efeitos = []
    if estado.barreira_terra:
        efeitos.append("🪨 *Barreira*")
    if estado.turnos_def_tatica > 0:
        efeitos.append(f"🛡️ *Guarda ({estado.turnos_def_tatica}t)*")
    if estado.turnos_yang > 0:
        efeitos.append(f"☀️ *Jiwald ({estado.turnos_yang}t)*")
    if estado.turnos_chifre > 0:
        efeitos.append(f"👹 *Chifre ({estado.turnos_chifre}t)*")
    if estado.reflexo_selvagem:
        efeitos.append("🐾 *Reflexo*")
    linha_ef = ("\n" + " • ".join(efeitos)) if efeitos else ""

    embed.add_field(
        name=f"⚔️ {estado.jogador.get('nome', estado.usuario.display_name)} • Pontos na Incursão: `{estado.pontos_acumulados}`",
        value=(
            f"❤️ HP: `{barra_progresso(estado.hp_atual, estado.hp_max, 6)}` **{estado.hp_atual}/{estado.hp_max}**\n"
            f"💧 Mana: `{barra_progresso(estado.mana_atual, estado.mana_max, 6)}` **{estado.mana_atual}/{estado.mana_max}**\n"
            f"⚡ Estam.: `{barra_progresso(estado.est_atual, estado.est_max, 6)}` **{estado.est_atual}/{estado.est_max}**"
            f"{linha_ef}"
        ),
        inline=False,
    )

    acao_4 = (
        "🌑 Infundir Miasma (12 MP/12 ⚡)"
        if estado.eh_bispo
        else "🛡️ Proteger Vanguarda (12 MP/12 ⚡)"
    )
    embed.set_footer(
        text=(
            f"🔮 {estado.mag_info['nome']}: {estado.custo_mana} MP | "
            f"⚡ {estado.hab_info['nome']}: {estado.hab_info['custo']} ⚡ | "
            f"{acao_4}"
        )
    )
    return embed


# =====================================================================
# VIEWS DE RAID (PAINEL E COMBATE DE 4 TURNOS)
# =====================================================================


class ViewBaseAutorRaid(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 240):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem abriu este painel de Raid pode usar estes botões! Use `/raid`.",
                ephemeral=True,
            )
            return False
        return True


class ViewPainelRaid(ViewBaseAutorRaid):
    def __init__(
        self,
        autor_id: int,
        jogador: dict,
        raid_doc: dict,
        ultima_raid: Optional[dict],
        eh_admin: bool = False,
    ):
        super().__init__(autor_id)
        self.jogador = jogador
        self.raid_doc = raid_doc
        self.ultima_raid = ultima_raid
        self.eh_admin = eh_admin
        self._trava = asyncio.Lock()
        self._montar_botoes()

    def _montar_botoes(self):
        self.clear_items()
        aberta = raid_esta_aberta(self.raid_doc)
        eh_bispo = self.jogador.get("alinhamento") == "bispo"
        baus = self.jogador.get("baus_raid_pendentes") or []
        pedras = int((self.jogador.get("inventario") or {}).get("pedra_magica", 0))

        rest_cd = max(
            0.0,
            COOLDOWN_INCURSAO_SEG
            - (time.monotonic() - _cooldown_raid.get(self.autor_id, 0.0)),
        )

        if aberta:
            rotulo_luta = (
                "Emboscar Vanguarda (Culto)"
                if eh_bispo
                else "Atacar Grande Mabesta"
            )
            btn_lutar = discord.ui.Button(
                label=(
                    f"Aguarde {int(rest_cd)}s"
                    if rest_cd > 0
                    else rotulo_luta
                ),
                emoji="🌑" if eh_bispo else "⚔️",
                style=(
                    discord.ButtonStyle.danger
                    if eh_bispo
                    else discord.ButtonStyle.primary
                ),
                disabled=(rest_cd > 0),
                row=0,
            )
            btn_lutar.callback = self.iniciar_incursao
            self.add_item(btn_lutar)

            if rest_cd > 0:
                btn_forcar = discord.ui.Button(
                    label="Marchar Já (2 Pedras)",
                    emoji="💎",
                    style=discord.ButtonStyle.success,
                    disabled=(pedras < 2),
                    row=0,
                )
                btn_forcar.callback = self.forcar_marcha_pedras
                self.add_item(btn_forcar)

        if baus:
            btn_bau = discord.ui.Button(
                label=f"Abrir Baús de Raid ({len(baus)})",
                emoji="🎁",
                style=discord.ButtonStyle.success,
                row=0 if not aberta else 1,
            )
            btn_bau.callback = self.resgatar_baus
            self.add_item(btn_bau)

        btn_att = discord.ui.Button(
            label="Atualizar Campo",
            emoji="🔄",
            style=discord.ButtonStyle.secondary,
            row=1,
        )
        btn_att.callback = self.atualizar_painel
        self.add_item(btn_att)

        if self.eh_admin and not aberta:
            btn_adm = discord.ui.Button(
                label="Liberar Raid Extra (Admin • 2h)",
                emoji="🔓",
                style=discord.ButtonStyle.danger,
                row=1,
            )
            btn_adm.callback = self.admin_abrir_extra
            self.add_item(btn_adm)

    async def atualizar_painel(self, interaction: discord.Interaction):
        db = obter_db()
        if db is None:
            await interaction.response.defer()
            return
        await interaction.response.defer()
        atual = await db.jogadores.find_one({"_id": self.autor_id}) or self.jogador
        raid_doc, ult = await obter_ou_atualizar_raid_global(db)
        self.jogador = atual
        self.raid_doc = raid_doc
        self.ultima_raid = ult
        self._montar_botoes()

        emb = (
            criar_embed_painel_raid_ativa(atual, raid_doc)
            if raid_esta_aberta(raid_doc)
            else criar_embed_vigilia_raid(atual, raid_doc, ult)
        )
        await interaction.edit_original_response(
            content=None, embed=emb, view=self
        )

    async def admin_abrir_extra(self, interaction: discord.Interaction):
        perms = getattr(interaction.user, "guild_permissions", None)
        if not (perms and getattr(perms, "administrator", False)):
            await interaction.response.send_message(
                "⚠️ Apenas Administradores do servidor podem abrir uma Calamidade Extra fora de Sexta–Domingo!",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            return
        await interaction.response.defer()
        ate_ts = int(agora_brasilia().timestamp()) + 7200
        raid_doc, ult = await obter_ou_atualizar_raid_global(db)
        await db.raids_globais.update_one(
            {"_id": raid_doc["_id"]},
            {"$set": {"abertura_forcada_ate_ts": ate_ts, "encerrada": False}},
        )
        raid_doc["abertura_forcada_ate_ts"] = ate_ts
        raid_doc["encerrada"] = False
        self.raid_doc = raid_doc
        self.ultima_raid = ult
        self._montar_botoes()

        await interaction.edit_original_response(
            content="🔓 **Calamidade Extra aberta por 2 horas pelo Administrador!**",
            embed=criar_embed_painel_raid_ativa(self.jogador, raid_doc),
            view=self,
        )

    async def forcar_marcha_pedras(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_qualquer_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você já está em um combate ativo!", ephemeral=True
                )
                return
            db = obter_db()
            if db is None:
                return
            res = await db.jogadores.update_one(
                {"_id": self.autor_id, "inventario.pedra_magica": {"$gte": 2}},
                {"$inc": {"inventario.pedra_magica": -2}},
            )
            if res.modified_count == 0:
                await interaction.response.send_message(
                    "💎 Você precisa de `2x Pedras Mágicas` para zerar a espera!",
                    ephemeral=True,
                )
                return
            _cooldown_raid.pop(self.autor_id, None)

        await self.iniciar_incursao(interaction)

    async def iniciar_incursao(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_qualquer_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você já possui uma batalha ou incursão em andamento!",
                    ephemeral=True,
                )
                return

            rest = COOLDOWN_INCURSAO_SEG - (
                time.monotonic() - _cooldown_raid.get(self.autor_id, 0.0)
            )
            if rest > 0:
                await interaction.response.send_message(
                    f"⏳ Seu grupo está recompondo fôlego! Aguarde `{int(rest)}s` ou use `2 Pedras Mágicas`.",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                return

            await interaction.response.defer()
            raid_doc, ult = await obter_ou_atualizar_raid_global(db)
            if not raid_esta_aberta(raid_doc):
                self.raid_doc = raid_doc
                self.ultima_raid = ult
                self._montar_botoes()
                await interaction.edit_original_response(
                    content="🌫️ A janela da Raid de Fim de Semana se encerrou!",
                    embed=criar_embed_vigilia_raid(self.jogador, raid_doc, ult),
                    view=self,
                )
                return

            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return

            _iniciar_trava_raid(self.autor_id)
            _cooldown_raid[self.autor_id] = time.monotonic()

            estado_inc = EstadoIncursaoRaid(interaction.user, atual, raid_doc)
            view_inc = ViewIncursaoRaid(estado_inc)
            emb_inc = criar_embed_incursao_raid(estado_inc)
            await interaction.edit_original_response(
                content=None, embed=emb_inc, view=view_inc
            )
            view_inc.mensagem = interaction.message

    async def resgatar_baus(self, interaction: discord.Interaction):
        if self._trava.locked():
            await interaction.response.defer()
            return
        async with self._trava:
            if verificar_em_qualquer_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua luta antes de abrir os Baús de Raid!",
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
            baus = list(atual.get("baus_raid_pendentes") or [])
            if not baus:
                await interaction.followup.send(
                    "⚠️ Você não possui baús pendentes!", ephemeral=True
                )
                return

            tot_moedas = 0
            tot_pedras = 0
            tot_favores = 0
            tot_frags = 0
            tot_miasma = 0
            tot_prest = 0
            reliquias_ganhas: List[str] = []

            for b in baus:
                tot_moedas += int(b.get("moedas", 0))
                tot_pedras += int(b.get("pedras", 0))
                tot_favores += int(b.get("favores_od", 0))
                tot_frags += int(b.get("fragmentos_fator", 0))
                tot_miasma += int(b.get("miasma_extra", 0))
                tot_prest += int(b.get("prestigio", 0))
                if b.get("reliquia_id") in RELIQUIAS_RAID:
                    reliquias_ganhas.append(b["reliquia_id"])

            inc_doc: Dict[str, int] = {
                "moedas": tot_moedas,
                "inventario.pedra_magica": tot_pedras,
                "prestigio_temporada": tot_prest,
                "prestigio_total": tot_prest,
            }
            if tot_favores > 0:
                inc_doc["od_laguna.favores"] = tot_favores
            if tot_frags > 0:
                inc_doc["evangelho.fragmentos_fator"] = tot_frags
            if tot_miasma > 0:
                inc_doc["miasma"] = tot_miasma
            for r_id in reliquias_ganhas:
                inc_doc[f"arsenal.{r_id}"] = inc_doc.get(f"arsenal.{r_id}", 0) + 1

            res = await db.jogadores.update_one(
                {
                    "_id": self.autor_id,
                    "baus_raid_pendentes.0": {"$exists": True},
                },
                {
                    "$inc": inc_doc,
                    "$set": {"baus_raid_pendentes": []},
                },
            )
            if res.modified_count == 0:
                return

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id}) or atual
            raid_doc, ult = await obter_ou_atualizar_raid_global(db)
            self.jogador = ficha_nova
            self.raid_doc = raid_doc
            self.ultima_raid = ult
            self._montar_botoes()

            partes = [
                f"**`+{tot_moedas} 🪙`**",
                f"**`+{tot_pedras}x 💎 Pedras`**",
                f"**`+{tot_prest} Prestígio`**",
            ]
            if tot_favores > 0:
                partes.append(f"**`+{tot_favores} Favores de Od Laguna`**")
            if tot_frags > 0:
                partes.append(f"**`+{tot_frags} Fragmentos de Fator`**")
            if reliquias_ganhas:
                nomes_r = [
                    f"{RELIQUIAS_RAID[r]['emoji']} **{RELIQUIAS_RAID[r]['nome']}**"
                    for r in reliquias_ganhas
                ]
                partes.append("🌟 **RELÍQUIA:** " + ", ".join(nomes_r) + " *(veja em `/equipar`)*")

            emb = (
                criar_embed_painel_raid_ativa(ficha_nova, raid_doc)
                if raid_esta_aberta(raid_doc)
                else criar_embed_vigilia_raid(ficha_nova, raid_doc, ult)
            )
            await interaction.edit_original_response(
                content=f"🎁 **Você abriu `{len(baus)}` Baú(s) de Raid:** " + " • ".join(partes) + "!",
                embed=emb,
                view=self,
            )


class ViewIncursaoRaid(ViewBaseAutorRaid):
    def __init__(self, estado: EstadoIncursaoRaid):
        super().__init__(estado.usuario.id, timeout=TIMEOUT_INCURSAO_SEG)
        self.estado = estado
        self._trava = asyncio.Lock()
        self.mensagem: Optional[discord.Message] = None

        if estado.eh_bispo:
            self.btn_tatico.label = "Infundir Miasma"
            self.btn_tatico.emoji = "🌑"
        else:
            self.btn_tatico.label = "Proteger Vanguarda"
            self.btn_tatico.emoji = "🛡️"

        self._atualizar_botoes()

    async def on_timeout(self):
        if not self.estado.encerrado:
            self.estado.encerrado = True
            _encerrar_trava_raid(self.autor_id)
            if self.mensagem is not None:
                try:
                    await self.mensagem.edit(
                        content="⏳ **Incursão encerrada por tempo esgotado.** Toda contribuição já registrada nos turnos anteriores foi salva!",
                        view=None,
                    )
                except Exception:
                    pass

    def _atualizar_botoes(self):
        self.btn_magia.disabled = self.estado.mana_atual < self.estado.custo_mana
        self.btn_habilidade.disabled = (
            self.estado.est_atual < self.estado.hab_info["custo"]
        )
        self.btn_tatico.disabled = (
            self.estado.mana_atual < 12 or self.estado.est_atual < 12
        )

    @discord.ui.button(
        label="Ataque", emoji="⚔️", style=discord.ButtonStyle.danger, row=0
    )
    async def btn_ataque(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._executar_turno(interaction, "ataque")

    @discord.ui.button(
        label="Magia", emoji="🔮", style=discord.ButtonStyle.primary, row=0
    )
    async def btn_magia(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._executar_turno(interaction, "magia")

    @discord.ui.button(
        label="Habilidade", emoji="⚡", style=discord.ButtonStyle.success, row=0
    )
    async def btn_habilidade(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._executar_turno(interaction, "habilidade")

    @discord.ui.button(
        label="Tático", emoji="🛡️", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_tatico(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._executar_turno(interaction, "tatico")

    @discord.ui.button(
        label="Extrair", emoji="🏃", style=discord.ButtonStyle.secondary, row=0
    )
    async def btn_extrair(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await self._executar_turno(interaction, "extrair")

    async def _executar_turno(
        self, interaction: discord.Interaction, acao: str
    ):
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

            est = self.estado
            j = est.jogador
            _iniciar_trava_raid(self.autor_id)

            if acao == "magia" and est.mana_atual < est.custo_mana:
                await interaction.response.send_message(
                    f"💧 Mana insuficiente (`{est.custo_mana}` necessária)!",
                    ephemeral=True,
                )
                return
            if acao == "habilidade" and est.est_atual < est.hab_info["custo"]:
                await interaction.response.send_message(
                    f"⚡ Estamina insuficiente (`{est.hab_info['custo']}` necessária)!",
                    ephemeral=True,
                )
                return
            if acao == "tatico" and (est.mana_atual < 12 or est.est_atual < 12):
                await interaction.response.send_message(
                    "⚠️ Você precisa de `12 Mana` e `12 Estamina` para esta ação tática!",
                    ephemeral=True,
                )
                return

            await interaction.response.defer()

            if acao == "extrair":
                await self._concluir_incursao(
                    interaction, db, motivo="Você recuou estrategicamente levando os espólios obtidos!"
                )
                return

            def_alvo = float(est.molde_chefe["defesa_base"]) * (
                0.78 if est.turnos_shamak > 0 else 1.0
            )
            dano_turno = 0
            cura_suporte_global = 0
            delta_furia = 0

            # 1. AÇÃO DO JOGADOR
            if acao == "ataque":
                atq = est._obter_atq()
                crit = est._rolar_crit()
                mult = random.uniform(0.95, 1.12) * (1.65 if crit else 1.0)
                dano_turno = max(5, round((atq * 1.45 * mult) - (def_alvo * 0.30)))
                est.est_atual = min(est.est_max, est.est_atual + 10)
                est.mana_atual = min(est.mana_max, est.mana_atual + 4)
                alvo_txt = "na Vanguarda Real" if est.eh_bispo else f"em {est.raid_doc['chefe_nome']}"
                est.registrar_log(
                    f"⚔️ Seu ataque causou **{dano_turno}** de dano {alvo_txt}!{' 💥 **CRÍTICO!**' if crit else ''}"
                )

            elif acao == "magia":
                est.mana_atual = max(0, est.mana_atual - est.custo_mana)
                elem = j.get("elemento", "fogo")
                esp = float(j.get("espirito", 12))
                atq_b = float(j.get("ataque", 10))
                poder = ((esp * 1.45) + (atq_b * 0.50)) * (
                    1.15 if j.get("raca") == "meio_elfo" else 1.0
                )
                if not est.eh_bispo and j.get("acampamento") == "emilia":
                    poder *= 1.10
                elif est.eh_bispo:
                    poder *= 1.10

                var = random.uniform(0.95, 1.10)
                if elem == "fogo":
                    dano_turno = max(8, round((poder * 1.42 * var) - (def_alvo * 0.22)))
                    est.registrar_log(f"🔥 **Goa!** Explosão mágica de **{dano_turno}** de dano!")
                elif elem == "agua":
                    dano_turno = max(5, round((poder * 1.05 * var) - (def_alvo * 0.22)))
                    cura_p = max(18, round(est.hp_max * 0.24 + esp))
                    real_c = min(est.hp_max - est.hp_atual, cura_p)
                    est.hp_atual += real_c
                    est.registrar_log(
                        f"💧 **Huma!** Causou **{dano_turno}** de dano e restaurou **+{real_c} HP**!"
                    )
                elif elem == "vento":
                    crit = est._rolar_crit(0.18)
                    dano_turno = max(
                        8,
                        round((poder * 1.25 * var * (1.55 if crit else 1.0)) - (def_alvo * 0.10)),
                    )
                    est.registrar_log(
                        f"🌪️ **Fura!** Rajadas cortantes causaram **{dano_turno}** de dano!{' 💥' if crit else ''}"
                    )
                elif elem == "terra":
                    dano_turno = max(6, round((poder * 1.15 * var) - (def_alvo * 0.22)))
                    est.barreira_terra = True
                    est.registrar_log(
                        f"🪨 **Dona!** Causou **{dano_turno}** de dano e ergueu **Barreira (-45% dano)**!"
                    )
                elif elem == "yin":
                    dano_turno = max(6, round((poder * 1.12 * var) - (def_alvo * 0.18)))
                    est.turnos_shamak = 2
                    est.registrar_log(
                        f"🌑 **Shamak!** Causou **{dano_turno}** de dano e turvou o inimigo por **2 turnos**!"
                    )
                else:
                    dano_turno = max(8, round((poder * 1.22 * var) - (def_alvo * 0.18)))
                    est.turnos_yang = 3
                    est.registrar_log(
                        f"☀️ **Jiwald!** Feixe solar de **{dano_turno}** de dano e **+20% ATQ/DEF**!"
                    )

            elif acao == "habilidade":
                est.est_atual = max(0, est.est_atual - est.hab_info["custo"])
                raca = j.get("raca", "humano")
                atq = est._obter_atq()
                if raca == "humano":
                    dano_turno = max(7, round((atq * 1.55) - (def_alvo * 0.25)))
                    est.turnos_def_tatica = 2
                    est.registrar_log(
                        f"🛡️ **Postura de Cavaleiro!** Golpe de **{dano_turno}** de dano e **+40% DEF**!"
                    )
                elif raca == "meio_elfo":
                    esp = float(j.get("espirito", 16))
                    dano_turno = max(7, round(((esp + atq) * 1.05) - (def_alvo * 0.20)))
                    rec_m = min(est.mana_max - est.mana_atual, max(18, round(est.mana_max * 0.30)))
                    est.mana_atual += rec_m
                    est.registrar_log(
                        f"✨ **Ressonância!** Causou **{dano_turno}** de dano e recuperou **+{rec_m} Mana**!"
                    )
                elif raca == "oni":
                    est.turnos_chifre = 3
                    mult_o = 1.85 if est.hp_atual < (est.hp_max * 0.5) else 1.60
                    dano_turno = max(9, round((atq * mult_o) - (def_alvo * 0.25)))
                    est.registrar_log(
                        f"👹 **Chifre Desperto!** Impacto brutal de **{dano_turno}** de dano e **+25% ATQ**!"
                    )
                else:
                    crit = est._rolar_crit(0.30)
                    dano_turno = max(
                        8,
                        round((atq * 1.50 * (1.55 if crit else 1.0)) - (def_alvo * 0.22)),
                    )
                    est.reflexo_selvagem = True
                    est.registrar_log(
                        f"🐾 **Investida Selvagem!** Causou **{dano_turno}** de dano{' 💥' if crit else ''} e **+35% Esquiva**!"
                    )

            else:  # tatico (Proteger Vanguarda p/ Cidadão | Infundir Miasma p/ Bispo)
                est.mana_atual = max(0, est.mana_atual - 12)
                est.est_atual = max(0, est.est_atual - 12)
                esp = float(j.get("espirito", 12))
                atq = est._obter_atq()

                if est.eh_bispo:
                    dano_turno = max(6, round((atq * 0.85 + esp * 0.70) - (def_alvo * 0.20)))
                    cura_suporte_global = min(
                        450, max(35, round((esp * 2.2) + (int(j.get("miasma", 1)) * 8)))
                    )
                    delta_furia = 3
                    est.registrar_log(
                        f"🌑 **Ritual de Miasma!** Feriu a Vanguarda em **{dano_turno}**, curou a Mabesta em **+{cura_suporte_global} HP** e subiu sua Fúria!"
                    )
                else:
                    dano_turno = max(5, round((atq * 0.75 + esp * 0.60) - (def_alvo * 0.20)))
                    cura_suporte_global = min(
                        450, max(35, round((esp * 2.0) + (float(j.get("defesa", 10)) * 1.5)))
                    )
                    delta_furia = -3
                    est.turnos_def_tatica = 2
                    est.registrar_log(
                        f"🛡️ **Proteger Vanguarda!** Golpeou a Mabesta (**{dano_turno}**), restaurou **+{cura_suporte_global} HP** da Vanguarda e acalmou o Miasma!"
                    )

            # Ação extra de Mão Invisível (Sekhmet) ou Companheiro Ativo
            if est.eh_bispo:
                aut = j.get("autoridade")
                if isinstance(aut, dict) and aut.get("bruxa") == "sekhmet":
                    if random.random() < (0.24 + int(aut.get("nivel", 1)) * 0.04):
                        extra_mao = max(4, round(dano_turno * 0.35))
                        dano_turno += extra_mao
                        est.registrar_log(
                            f"🖐️ **Mão Invisível** esmagou as linhas reais com **+{extra_mao}** de dano!"
                        )

            try:
                import companheiro as mod_comp
                comp = mod_comp.obter_companheiro_ativo(j)
                if comp:
                    ic = mod_comp.obter_info_catalogo(comp)
                    nv_c = int(comp.get("nivel", 1))
                    dano_c = max(
                        4,
                        round(
                            (float(j.get("ataque", 12)) + float(j.get("espirito", 12)))
                            * ic["mult_poder"]
                            * (1.0 + (nv_c - 1) * 0.08)
                        ),
                    )
                    dano_turno += dano_c
                    est.registrar_log(
                        f"🤝 {ic['emoji']} **{mod_comp.nome_curto_comp(comp)}** auxiliou com **+{dano_c}** de impacto!"
                    )
            except Exception:
                pass

            # Mecânica especial da Grande Mabesta (afeta Cidadãos; ou Guardiões Reais afetam Bispos)
            chefe_id = est.molde_chefe["id"]
            if not est.eh_bispo and chefe_id == "baleia_branca" and random.random() < 0.20:
                dano_turno = max(4, round(dano_turno * 0.80))
                est.registrar_log("🌫️ *A Névoa da Baleia Branca amorteceu parte do seu impacto!*")

            pts_turno = dano_turno + round(cura_suporte_global * 0.85)
            est.dano_acumulado += dano_turno
            est.suporte_acumulado += cura_suporte_global
            est.pontos_acumulados += pts_turno

            # 2. ATUALIZAÇÃO ATÔMICA NO MONGODB DA RAID GLOBAL
            raid_id = est.raid_doc["_id"]
            atual_raid = await db.raids_globais.find_one({"_id": raid_id})
            if not atual_raid or int(atual_raid.get("estagio", 1)) != est.estagio_inicial:
                if atual_raid:
                    est.raid_doc = atual_raid
                await self._concluir_incursao(
                    interaction,
                    db,
                    motivo="⚡ Este estágio da Raid acabou de ser decidido por outros combatentes!",
                )
                return

            uid_s = str(self.autor_id)
            alin_s = "bispo" if est.eh_bispo else "cidadao"
            nome_s = j.get("nome", interaction.user.display_name)

            novo_furia = max(0, min(30, int(atual_raid.get("furia_miasma", 0)) + delta_furia))
            if est.eh_bispo:
                novo_hp_chefe = min(
                    int(atual_raid["hp_max"]),
                    int(atual_raid["hp_atual"]) + cura_suporte_global,
                )
                novo_hp_guar = max(0, int(atual_raid["guarnicao_atual"]) - dano_turno)
            else:
                novo_hp_chefe = max(0, int(atual_raid["hp_atual"]) - dano_turno)
                novo_hp_guar = min(
                    int(atual_raid["guarnicao_max"]),
                    int(atual_raid["guarnicao_atual"]) + cura_suporte_global,
                )

            await db.raids_globais.update_one(
                {"_id": raid_id, "estagio": est.estagio_inicial},
                {
                    "$set": {
                        "hp_atual": novo_hp_chefe,
                        "guarnicao_atual": novo_hp_guar,
                        "furia_miasma": novo_furia,
                        f"participantes_estagio.{uid_s}.nome": nome_s,
                        f"participantes_estagio.{uid_s}.alinhamento": alin_s,
                        f"participantes_totais.{uid_s}.nome": nome_s,
                        f"participantes_totais.{uid_s}.alinhamento": alin_s,
                    },
                    "$inc": {
                        f"participantes_estagio.{uid_s}.pontos": pts_turno,
                        f"participantes_totais.{uid_s}.pontos": pts_turno,
                    },
                },
            )

            raid_pos = await db.raids_globais.find_one({"_id": raid_id}) or atual_raid
            est.raid_doc = raid_pos

            # 3. VERIFICA SE O ESTÁGIO FOI DECIDIDO (HP CHEFE == 0 OU VANGUARDA == 0)
            if int(raid_pos.get("hp_atual", 1)) <= 0 or int(raid_pos.get("guarnicao_atual", 1)) <= 0:
                vencedor_est = (
                    "cidadao"
                    if int(raid_pos.get("hp_atual", 1)) <= 0
                    else "bispo"
                )
                motivo_est = (
                    f"🏆 {raid_pos['chefe_nome']} foi SUBJUGADA pelas forças de Lugunica!"
                    if vencedor_est == "cidadao"
                    else f"🌑 A Vanguarda Real sucumbiu perante o Culto da Bruxa e {raid_pos['chefe_nome']}!"
                )

                prox_dados = _montar_dados_estagio(est.estagio_inicial + 1)
                hist_novo = list(raid_pos.get("historico_estagios") or [])
                hist_novo.append(
                    {
                        "estagio": est.estagio_inicial,
                        "chefe_nome": raid_pos["chefe_nome"],
                        "vencedor": vencedor_est,
                    }
                )

                res_trans = await db.raids_globais.update_one(
                    {"_id": raid_id, "estagio": est.estagio_inicial},
                    {"$set": {**prox_dados, "historico_estagios": hist_novo}},
                )
                if res_trans.modified_count > 0:
                    await _distribuir_baus_estagio(
                        db, raid_pos, vencedor_est, motivo_est
                    )

                await self._concluir_incursao(
                    interaction,
                    db,
                    motivo=motivo_est + "\n🎁 **Baús do Estágio foram enviados para `/raid`!**",
                )
                return

            # 4. CONTRA-ATAQUE DA RAID (GRANDE MABESTA OU CAVALEIROS REAIS)
            furia_mult = (
                1.0
                if est.eh_bispo
                else (1.0 + int(raid_pos.get("furia_miasma", 0)) * 0.01)
            )
            nv_jog = int(j.get("nivel", 1))
            atq_raid = (
                float(est.molde_chefe["ataque_base"]) + (nv_jog * 1.65)
            ) * furia_mult

            precisao = 0.92 - (0.30 if est.turnos_shamak > 0 else 0.0)
            esq = min(
                0.75,
                0.05
                + (float(j.get("agilidade", 10)) * 0.0035)
                + (0.35 if est.reflexo_selvagem else 0.0),
            )
            est.reflexo_selvagem = False

            inimigo_label = (
                "⚔️ **Capitão da Vanguarda Real**"
                if est.eh_bispo
                else f"{raid_pos['chefe_emoji']} **{raid_pos['chefe_nome']}**"
            )

            if random.random() > precisao or random.random() < esq:
                est.registrar_log(f"💨 Você evitou o contra-ataque de {inimigo_label}!")
            else:
                golpes = (
                    2
                    if (not est.eh_bispo and chefe_id == "grande_coelho")
                    else 1
                )
                dano_recebido = 0
                for _ in range(golpes):
                    bruto = (atq_raid * (0.62 if golpes == 2 else 1.0) * random.uniform(0.90, 1.10)) - (
                        est._obter_def() * 0.40
                    )
                    dano_recebido += max(3, round(bruto))

                if est.barreira_terra:
                    dano_recebido = max(2, round(dano_recebido * 0.55))
                    est.barreira_terra = False

                est.hp_atual = max(0, est.hp_atual - dano_recebido)
                txt_duplo = " *(Enxame Duplo!)*" if golpes == 2 else ""
                est.registrar_log(
                    f"🩸 {inimigo_label} contra-atacou causando **{dano_recebido}** de dano!{txt_duplo}"
                )

            if not est.eh_bispo and chefe_id == "serpente_negra" and est.hp_atual > 0:
                veneno = max(4, round(est.hp_max * 0.07))
                est.hp_atual = max(0, est.hp_atual - veneno)
                est.registrar_log(f"🐍 *Veneno da Serpente Negra corroeu `-{veneno} HP`!*")

            if est.hp_atual <= 0:
                await self._concluir_incursao(
                    interaction,
                    db,
                    motivo="🛡️ Você foi forçado a recuar pelos ferimentos, mas garantiu toda a sua pontuação e saque!",
                )
                return

            if est.turno >= TURNOS_POR_INCURSAO:
                await self._concluir_incursao(
                    interaction,
                    db,
                    motivo=f"✅ Incursão de {TURNOS_POR_INCURSAO} turnos concluída com sucesso!",
                )
                return

            if est.turnos_shamak > 0:
                est.turnos_shamak -= 1
            if est.turnos_yang > 0:
                est.turnos_yang -= 1
            if est.turnos_def_tatica > 0:
                est.turnos_def_tatica -= 1
            if est.turnos_chifre > 0:
                est.turnos_chifre -= 1
            if j.get("raca") == "meio_elfo":
                est.mana_atual = min(est.mana_max, est.mana_atual + 5)

            est.turno += 1
            self._atualizar_botoes()
            await interaction.edit_original_response(
                embed=criar_embed_incursao_raid(est), view=self
            )

    async def _concluir_incursao(
        self, interaction: discord.Interaction, db, motivo: str
    ):
        self.estado.encerrado = True
        self.stop()
        _encerrar_trava_raid(self.autor_id)

        est = self.estado
        pts = est.pontos_acumulados
        atual = await db.jogadores.find_one({"_id": self.autor_id}) or est.jogador

        nv = int(atual.get("nivel", 1))
        moedas_g = round(45 + (nv * 5) + min(320, pts * 0.35)) if pts > 0 else 0
        xp_g = round(50 + (nv * 10) + min(350, pts * 0.30)) if pts > 0 else 0
        prest_g = min(45, max(8, pts // 18)) if pts > 0 else 0

        campos_xp, subiu = aplicar_xp_personagem_raid(atual, xp_g)
        if pts > 0:
            await db.jogadores.update_one(
                {"_id": self.autor_id},
                {
                    "$inc": {
                        "moedas": moedas_g,
                        "prestigio_temporada": prest_g,
                        "prestigio_total": prest_g,
                    },
                    "$set": campos_xp,
                },
            )
            try:
                import acampamento as mod_ac
                fk = mod_ac.obter_faccao_efetiva(atual)
                if fk:
                    await mod_ac.adicionar_progresso_faccao(
                        db, fk, poder_add=prest_g, xp_cofre_add=prest_g
                    )
            except Exception:
                pass

        ficha_fim = await db.jogadores.find_one({"_id": self.autor_id}) or atual
        raid_fim, ult_fim = await obter_ou_atualizar_raid_global(db)

        txt_up = f"\n🎉 **LEVEL UP! Alcançou o Nível {campos_xp['nivel']}!**" if subiu > 0 else ""
        resumo = (
            f"{motivo}\n"
            f"📊 **Pontos na Incursão:** `{pts}` • 🪙 **`+{moedas_g} Moedas`** • ✨ **`+{xp_g} XP`** • 🎖️ **`+{prest_g} Prestígio`**"
            f"{txt_up}"
        )

        eh_adm = bool(
            getattr(
                getattr(interaction.user, "guild_permissions", None),
                "administrator",
                False,
            )
        )
        emb = (
            criar_embed_painel_raid_ativa(ficha_fim, raid_fim)
            if raid_esta_aberta(raid_fim)
            else criar_embed_vigilia_raid(ficha_fim, raid_fim, ult_fim)
        )
        vw = ViewPainelRaid(
            self.autor_id, ficha_fim, raid_fim, ult_fim, eh_admin=eh_adm
        )
        await interaction.edit_original_response(
            content=resumo, embed=emb, view=vw
        )


# =====================================================================
# HOOKS EM LOJA.PY, COMBATE.PY E PERFIL.PY
# =====================================================================


def anexar_raid_no_embed_perfil(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    try:
        for f in embed.fields:
            if "Raids Globais" in getattr(f, "name", ""):
                return embed

        baus = len(jogador.get("baus_raid_pendentes") or [])
        eh_fds, _, prox_ts, _ = calcular_janela_fim_de_semana()
        status_fds = (
            "🟢 **ABERTA AGORA!** (`/raid`)"
            if eh_fds
            else f"⏳ Abre <t:{prox_ts}:R> *(Sex–Dom)*"
        )
        extra_b = f" • 🎁 `{baus}` Baú(s) pendente(s)!" if baus > 0 else ""

        if len(embed.fields) < 24:
            embed.add_field(
                name="🐉 Raids Globais (Fim de Semana)",
                value=f"{status_fds}{extra_b}",
                inline=False,
            )
    except Exception:
        pass
    return embed


def instalar_hooks_raid():
    # 1. Injeta Relíquias de Raid em loja.EQUIPAMENTOS
    mod_loja = sys.modules.get("loja")
    if mod_loja is not None and isinstance(
        getattr(mod_loja, "EQUIPAMENTOS", None), dict
    ):
        for r_id, r_dados in RELIQUIAS_RAID.items():
            if r_id not in mod_loja.EQUIPAMENTOS:
                mod_loja.EQUIPAMENTOS[r_id] = dict(r_dados)

    # 2. Integra trava de incursão em combate.usuario_em_combate
    mod_cb = sys.modules.get("combate")
    if mod_cb is not None and hasattr(mod_cb, "usuario_em_combate"):
        fn_cb = getattr(mod_cb, "usuario_em_combate")
        if not getattr(fn_cb, "_hook_raid_lock", False):
            def _criar_lock_wrapper(fn_orig):
                def _em_combate_com_raid(user_id: int) -> bool:
                    if usuario_em_incursao_raid(user_id):
                        return True
                    return fn_orig(user_id)

                _em_combate_com_raid.__dict__.update(
                    getattr(fn_orig, "__dict__", {})
                )
                _em_combate_com_raid._hook_raid_lock = True
                return _em_combate_com_raid

            setattr(mod_cb, "usuario_em_combate", _criar_lock_wrapper(fn_cb))

    # 3. Adiciona campo compacto no /perfil
    for nome_mod in ("perfil", "registro"):
        mod_p = sys.modules.get(nome_mod)
        if mod_p is not None and hasattr(mod_p, "criar_embed_perfil"):
            fn_p = getattr(mod_p, "criar_embed_perfil")
            if not getattr(fn_p, "_hook_raid_perfil", False):
                def _criar_p_wrapper(fn_orig):
                    def _perfil_com_raid(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return anexar_raid_no_embed_perfil(emb, jogador)

                    _perfil_com_raid.__dict__.update(
                        getattr(fn_orig, "__dict__", {})
                    )
                    _perfil_com_raid._hook_raid_perfil = True
                    return _perfil_com_raid

                setattr(mod_p, "criar_embed_perfil", _criar_p_wrapper(fn_p))


class Raid(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_hooks_raid()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_hooks_raid()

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
        name="raid",
        description="Enfrente as Grandes Mabestas (Cidadãos) ou sabote a Vanguarda Real (Bispos) de Sexta a Domingo",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def raid(self, interaction: discord.Interaction):
        if verificar_em_qualquer_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você já está em uma batalha ativa! Conclua-a antes de abrir o painel de Raid.",
                ephemeral=True,
            )
            return

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return

        await interaction.response.defer()
        instalar_hooks_raid()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
            raid_doc, ultima_raid = await obter_ou_atualizar_raid_global(db)
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar a Raid no MongoDB: `{erro}`"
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

        eh_adm = bool(
            getattr(
                getattr(interaction.user, "guild_permissions", None),
                "administrator",
                False,
            )
        )
        embed = (
            criar_embed_painel_raid_ativa(jogador, raid_doc)
            if raid_esta_aberta(raid_doc)
            else criar_embed_vigilia_raid(jogador, raid_doc, ultima_raid)
        )
        view = ViewPainelRaid(
            interaction.user.id,
            jogador,
            raid_doc,
            ultima_raid,
            eh_admin=eh_adm,
        )
        await interaction.followup.send(embed=embed, view=view)


async def _sincronizar_hooks_raid_boot():
    for atraso in (0.5, 2.5, 5.0):
        await asyncio.sleep(atraso)
        instalar_hooks_raid()


async def setup(bot: commands.Bot):
    await bot.add_cog(Raid(bot))
    try:
        asyncio.create_task(_sincronizar_hooks_raid_boot())
    except Exception:
        instalar_hooks_raid()
