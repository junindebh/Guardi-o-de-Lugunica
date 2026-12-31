import asyncio
import os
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

PRECO_VENDA_PEDRA = 30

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

CONSUMIVEIS = {
    "appa": {
        "nome": "Appa Fresco",
        "emoji": "🍎",
        "preco": 25,
        "alinhamento": None,
        "uso_combate": True,
        "descricao": "Recupera **40% do HP Máx** (mín. 45 HP). Usável em `/cacar` e `/inventario`.",
        "resumo_menu": "25 Moedas • Cura 40% do HP Máx (mín. 45 HP)",
        "resumo_uso": "Recupera 40% do HP Máx (mín. 45 HP)",
    },
    "agua_espiritual": {
        "nome": "Água Espiritual",
        "emoji": "💧",
        "preco": 30,
        "alinhamento": None,
        "uso_combate": True,
        "descricao": "Recupera **45% da Mana Máx** (mín. 30 Mana). Usável em `/cacar` e `/inventario`.",
        "resumo_menu": "30 Moedas • Restaura 45% da Mana Máx (mín. 30)",
        "resumo_uso": "Recupera 45% da Mana Máx (mín. 30 Mana)",
    },
    "biscoito_viajante": {
        "nome": "Ração de Viagem",
        "emoji": "🥖",
        "preco": 22,
        "alinhamento": None,
        "uso_combate": True,
        "descricao": "Recupera **60% da Estamina Máx** (mín. 30 Estamina). Usável em `/cacar` e `/inventario`.",
        "resumo_menu": "22 Moedas • Restaura 60% da Estamina Máx (mín. 30)",
        "resumo_uso": "Recupera 60% da Estamina Máx (mín. 30 Estamina)",
    },
    "elixir_completo": {
        "nome": "Chá Revigorante da Mansão",
        "emoji": "🍵",
        "preco": 95,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": "*(Fora de luta)* Restaura todo o **HP, Mana e Estamina** instantaneamente.",
        "resumo_menu": "95 Moedas • Restaura HP, Mana e Estamina fora de luta",
        "resumo_uso": "Restaura todo o HP, Mana e Estamina",
    },
    "incenso_puro": {
        "nome": "Incenso de Od Laguna",
        "emoji": "🕯️",
        "preco": 120,
        "alinhamento": "cidadao",
        "uso_combate": False,
        "descricao": "*(Cidadão • Fora de luta)* Purifica **`-2 de Miasma`** acumulado na ficha.",
        "resumo_menu": "120 Moedas • Purifica -2 de Miasma da ficha",
        "resumo_uso": "Purifica -2 de Miasma acumulado",
    },
    "sangue_culto": {
        "nome": "Frasco de Miasma Condensado",
        "emoji": "🧪",
        "preco": 120,
        "alinhamento": "bispo",
        "uso_combate": False,
        "descricao": "*(Culto • Fora de luta)* Infunde **`+2 de Miasma`** para alimentar Autoridades.",
        "resumo_menu": "120 Moedas • Infunde +2 de Miasma para Autoridades",
        "resumo_uso": "Infunde +2 de Miasma na ficha",
    },
    "reset_atributos": {
        "nome": "Lágrima da Ressonância",
        "emoji": "🔄",
        "preco": 350,
        "alinhamento": None,
        "uso_combate": False,
        "descricao": "*(Fora de luta)* Reembolsa os pontos distribuídos em `/atributos` de volta para **Pontos Livres**.",
        "resumo_menu": "350 Moedas • Reseta pontos gastos em /atributos",
        "resumo_uso": "Devolve pontos gastos para Pontos Livres",
    },
}

EQUIPAMENTOS = {
    # ===================== ARMAS =====================
    "adaga_arlam": {
        "nome": "Adaga de Aço de Arlam",
        "emoji": "🗡️",
        "slot": "arma",
        "nivel_min": 1,
        "preco": 120,
        "pedras": 0,
        "alinhamento": None,
        "bonus": {"ataque": 4, "agilidade": 2},
        "descricao": "Lâmina leve forjada para caçadores iniciantes nos arredores de Arlam.",
    },
    "cajado_menor": {
        "nome": "Báculo de Piroxênio Menor",
        "emoji": "🪄",
        "slot": "arma",
        "nivel_min": 1,
        "preco": 130,
        "pedras": 0,
        "alinhamento": None,
        "bonus": {"espirito": 4, "mana_max": 15},
        "descricao": "Canaliza mana elemental com menor esforço para o Portão mágico.",
    },
    "chicote_tatico": {
        "nome": "Chicote Tático de Kararagi",
        "emoji": "⛓️",
        "slot": "arma",
        "nivel_min": 12,
        "preco": 450,
        "pedras": 2,
        "alinhamento": None,
        "bonus": {"ataque": 9, "agilidade": 6, "estamina_max": 10},
        "descricao": "Arma versátil de alcance médio favorita de aventureiros ágeis.",
    },
    "mangual_oni": {
        "nome": "Mangual Estrela da Manhã",
        "emoji": "🔨",
        "slot": "arma",
        "nivel_min": 14,
        "preco": 520,
        "pedras": 2,
        "alinhamento": None,
        "bonus": {"ataque": 13, "defesa": 4},
        "descricao": "Esfera de ferro cravada em corrente pesada com poder destrutivo brutal.",
    },
    "tomo_arcano": {
        "nome": "Grimório Arcano de Roswaal",
        "emoji": "📘",
        "slot": "arma",
        "nivel_min": 15,
        "preco": 540,
        "pedras": 3,
        "alinhamento": None,
        "bonus": {"espirito": 12, "mana_max": 30, "ataque": 3},
        "descricao": "Tomo encantado que amplifica drasticamente magias ofensivas e curativas.",
    },
    "espada_guarda": {
        "nome": "Espada da Guarda Real",
        "emoji": "⚔️",
        "slot": "arma",
        "nivel_min": 25,
        "preco": 1350,
        "pedras": 5,
        "alinhamento": "cidadao",
        "bonus": {"ataque": 20, "defesa": 8, "agilidade": 6},
        "descricao": "Lâmina oficial empunhada pelos cavaleiros juramentados da Capital.",
    },
    "kukri_visceras": {
        "nome": "Kukri do Caçador de Vísceras",
        "emoji": "🩸",
        "slot": "arma",
        "nivel_min": 25,
        "preco": 1350,
        "pedras": 5,
        "alinhamento": "bispo",
        "bonus": {"ataque": 22, "agilidade": 10},
        "descricao": "Lâmina curva sombria negociada nos becos para golpes rápidos e letais.",
    },
    "cajado_santuario": {
        "nome": "Cetro Espiritual do Santuário",
        "emoji": "🔮",
        "slot": "arma",
        "nivel_min": 25,
        "preco": 1400,
        "pedras": 6,
        "alinhamento": None,
        "bonus": {"espirito": 21, "mana_max": 50, "agilidade": 5},
        "descricao": "Relíquia antiga em sintonia profunda com a mana densa da floresta.",
    },
    "lanca_pristella": {
        "nome": "Lança das Comportas de Pristella",
        "emoji": "🔱",
        "slot": "arma",
        "nivel_min": 45,
        "preco": 3200,
        "pedras": 10,
        "alinhamento": None,
        "bonus": {"ataque": 30, "espirito": 22, "agilidade": 12, "mana_max": 45},
        "descricao": "Arma híbrida forjada na cidade das águas para combates prolongados.",
    },
    "espada_draconica": {
        "nome": "Espada Dracônica de Lugunica",
        "emoji": "🔥",
        "slot": "arma",
        "nivel_min": 70,
        "preco": 7500,
        "pedras": 20,
        "alinhamento": None,
        "bonus": {"ataque": 46, "espirito": 32, "agilidade": 18, "defesa": 15},
        "descricao": "Obra-prima lendária digna dos heróis que desafiam as Dunas de Augria.",
    },
    # ===================== ARMADURAS =====================
    "agasalho_subaru": {
        "nome": "Agasalho de Outro Mundo",
        "emoji": "🧥",
        "slot": "armadura",
        "nivel_min": 1,
        "preco": 110,
        "pedras": 0,
        "alinhamento": None,
        "bonus": {"hp_max": 25, "defesa": 3, "estamina_max": 8},
        "descricao": "Tecido confortável e surpreendentemente resistente para o início da jornada.",
    },
    "traje_mansao": {
        "nome": "Traje de Combate da Mansão",
        "emoji": "🥋",
        "slot": "armadura",
        "nivel_min": 12,
        "preco": 480,
        "pedras": 2,
        "alinhamento": None,
        "bonus": {"hp_max": 60, "defesa": 8, "espirito": 5, "estamina_max": 12},
        "descricao": "Vestimenta reforçada com fios mágicos que não restringe os movimentos.",
    },
    "couraca_lugunica": {
        "nome": "Couraça de Cavaleiro Real",
        "emoji": "🛡️",
        "slot": "armadura",
        "nivel_min": 25,
        "preco": 1300,
        "pedras": 5,
        "alinhamento": "cidadao",
        "bonus": {"hp_max": 125, "defesa": 18, "estamina_max": 15},
        "descricao": "Armadura polida com o brasão do Reino do Dragão para máxima proteção.",
    },
    "manto_culto": {
        "nome": "Manto Negro do Culto da Bruxa",
        "emoji": "🌑",
        "slot": "armadura",
        "nivel_min": 25,
        "preco": 1300,
        "pedras": 5,
        "alinhamento": "bispo",
        "bonus": {"hp_max": 105, "defesa": 14, "espirito": 12, "mana_max": 30},
        "descricao": "Túnica oculta impregnada de miasma que protege o corpo e expande a mana.",
    },
    "armadura_hidra": {
        "nome": "Armadura de Escamas de Pristella",
        "emoji": "🌊",
        "slot": "armadura",
        "nivel_min": 45,
        "preco": 3100,
        "pedras": 10,
        "alinhamento": None,
        "bonus": {"hp_max": 230, "defesa": 30, "estamina_max": 25},
        "descricao": "Forjada com escamas de Mabestas aquáticas resistentes a impactos severos.",
    },
    "egide_augria": {
        "nome": "Égide do Sábio de Augria",
        "emoji": "🏜️",
        "slot": "armadura",
        "nivel_min": 70,
        "preco": 7200,
        "pedras": 18,
        "alinhamento": None,
        "bonus": {"hp_max": 420, "defesa": 52, "agilidade": 20, "estamina_max": 40},
        "descricao": "Relíquia defensiva ancestral capaz de suportar as tempestades de miasma.",
    },
    # ===================== AMULETOS =====================
    "piroxenio_bruto": {
        "nome": "Amuleto de Piroxênio Azul",
        "emoji": "💎",
        "slot": "amuleto",
        "nivel_min": 1,
        "preco": 140,
        "pedras": 0,
        "alinhamento": None,
        "bonus": {"mana_max": 20, "espirito": 4},
        "descricao": "Cristal polido que auxilia na circulação suave de mana pelo Portão.",
    },
    "insignia_patrasche": {
        "nome": "Insígnia de Dragão Terrestre",
        "emoji": "🐉",
        "slot": "amuleto",
        "nivel_min": 13,
        "preco": 500,
        "pedras": 2,
        "alinhamento": None,
        "bonus": {"agilidade": 8, "estamina_max": 20, "hp_max": 40},
        "descricao": "Talismã dos cavaleiros de raça Diana que eleva reflexos e fôlego.",
    },
    "cristal_espiritual": {
        "nome": "Cristal Piroxênio Verde",
        "emoji": "❄️",
        "slot": "amuleto",
        "nivel_min": 25,
        "preco": 1400,
        "pedras": 6,
        "alinhamento": None,
        "bonus": {"espirito": 16, "mana_max": 55, "defesa": 6},
        "descricao": "Jóia de pureza rara usada como receptáculo por espíritos protetores.",
    },
    "anel_santuario": {
        "nome": "Anel das Provas do Santuário",
        "emoji": "💍",
        "slot": "amuleto",
        "nivel_min": 45,
        "preco": 3300,
        "pedras": 12,
        "alinhamento": None,
        "bonus": {"ataque": 18, "espirito": 20, "hp_max": 110, "mana_max": 45},
        "descricao": "Artefato concedido àqueles que superaram o passado e o presente na tumba.",
    },
    "brasao_pleiades": {
        "nome": "Brasão da Torre de Pleiades",
        "emoji": "🌟",
        "slot": "amuleto",
        "nivel_min": 70,
        "preco": 7800,
        "pedras": 22,
        "alinhamento": None,
        "bonus": {
            "ataque": 32,
            "espirito": 36,
            "defesa": 22,
            "hp_max": 180,
            "mana_max": 85,
        },
        "descricao": "Símbolo supremo da torre do Sábio que eleva todos os limites do portador.",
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


def formatar_bonus(bonus: Dict[str, int], curto: bool = False) -> str:
    partes = []
    for campo, emoji, rotulo in ORDEM_BONUS:
        val = bonus.get(campo, 0)
        if val != 0:
            sinal = "+" if val > 0 else ""
            if curto:
                nome_c = rotulo.replace(" Máx", "")
                partes.append(f"{sinal}{val} {nome_c}")
            else:
                partes.append(f"{emoji} `{sinal}{val} {rotulo}`")
    return (" | ".join(partes)) if curto else (" • ".join(partes))


def formatar_custo(preco: int, pedras: int = 0, curto: bool = False) -> str:
    if pedras > 0:
        if curto:
            return f"{preco} Moedas + {pedras} Pedras"
        return f"`{preco} 🪙` + `{pedras} 💎`"
    return f"{preco} Moedas" if curto else f"`{preco} 🪙`"


async def garantir_dados_loja(db, jogador: dict) -> dict:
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

    if "inventario" not in jogador or not isinstance(jogador.get("inventario"), dict):
        sets["inventario"] = dict(KIT_INICIAL_ITENS)

    if "arsenal" not in jogador or not isinstance(jogador.get("arsenal"), dict):
        sets["arsenal"] = {}

    if "equipados" not in jogador or not isinstance(jogador.get("equipados"), dict):
        sets["equipados"] = {"arma": None, "armadura": None, "amuleto": None}

    if "equip_snapshots" not in jogador or not isinstance(
        jogador.get("equip_snapshots"), dict
    ):
        sets["equip_snapshots"] = {"arma": None, "armadura": None, "amuleto": None}

    if "mortes" not in jogador:
        sets["mortes"] = 0

    if "miasma" not in jogador:
        sets["miasma"] = 0

    if sets:
        await db.jogadores.update_one({"_id": jogador["_id"]}, {"$set": sets})
        jogador = {**jogador, **sets}

    return jogador


def anexar_equipamentos_no_embed_perfil(
    embed: discord.Embed, jogador: dict
) -> discord.Embed:
    try:
        for f in embed.fields:
            if "Equipamentos" in getattr(f, "name", ""):
                return embed

        equipados = jogador.get("equipados") or {}
        linhas = []
        tem_algo = False
        for slot in ("arma", "armadura", "amuleto"):
            em_s, nome_s = SLOTS_NOMES[slot]
            eq_id = equipados.get(slot)
            if eq_id and eq_id in EQUIPAMENTOS:
                tem_algo = True
                info = EQUIPAMENTOS[eq_id]
                linhas.append(
                    f"{em_s} **{nome_s}:** {info['emoji']} {info['nome']} *({formatar_bonus(info['bonus'], curto=True)})*"
                )
            else:
                linhas.append(f"{em_s} **{nome_s}:** *Vazio*")

        if not tem_algo:
            linhas.append("💡 *Visite `/loja` e `/inventario` para se equipar!*")

        if len(embed.fields) < 24:
            embed.add_field(
                name="🗡️ Equipamentos Ativos",
                value="\n".join(linhas),
                inline=False,
            )
    except Exception:
        pass
    return embed


def instalar_hook_perfil_loja():
    for nome_mod in ("perfil", "registro"):
        mod = sys.modules.get(nome_mod)
        if mod is not None and hasattr(mod, "criar_embed_perfil"):
            fn_atual = getattr(mod, "criar_embed_perfil")
            if not getattr(fn_atual, "_hook_loja", False):
                def _criar_wrapper(fn_orig):
                    def _perfil_com_loja(
                        jogador: dict, usuario_discord: discord.abc.User
                    ):
                        emb = fn_orig(jogador, usuario_discord)
                        return anexar_equipamentos_no_embed_perfil(emb, jogador)

                    _perfil_com_loja._hook_loja = True
                    _perfil_com_loja._hook_evangelho = getattr(
                        fn_orig, "_hook_evangelho", False
                    )
                    return _perfil_com_loja

                setattr(mod, "criar_embed_perfil", _criar_wrapper(fn_atual))


def filtrar_consumiveis_loja(alinhamento: str) -> List[str]:
    chaves = []
    for k, info in CONSUMIVEIS.items():
        if info["alinhamento"] in (None, alinhamento):
            chaves.append(k)
    return chaves


def filtrar_equipamentos_loja(slot: str, alinhamento: str) -> List[str]:
    chaves = []
    for k, info in EQUIPAMENTOS.items():
        if info["slot"] == slot and info["alinhamento"] in (None, alinhamento):
            chaves.append(k)
    return chaves


def calcular_novos_status_com_delta(
    jogador: dict, delta_bonus: Dict[str, int]
) -> dict:
    hp_max = max(20, jogador.get("hp_max", 100) + delta_bonus.get("hp_max", 0))
    mana_max = max(10, jogador.get("mana_max", 50) + delta_bonus.get("mana_max", 0))
    est_max = max(
        20, jogador.get("estamina_max", 50) + delta_bonus.get("estamina_max", 0)
    )

    atq = max(1, jogador.get("ataque", 10) + delta_bonus.get("ataque", 0))
    defesa = max(1, jogador.get("defesa", 10) + delta_bonus.get("defesa", 0))
    esp = max(1, jogador.get("espirito", 10) + delta_bonus.get("espirito", 0))
    agi = max(1, jogador.get("agilidade", 10) + delta_bonus.get("agilidade", 0))

    hp_atual = max(1, min(jogador.get("hp_atual", hp_max), hp_max))
    mana_atual = max(0, min(jogador.get("mana_atual", mana_max), mana_max))
    est_atual = max(0, min(jogador.get("estamina_atual", est_max), est_max))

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


def mult_cura_protecao(jogador: dict) -> float:
    if jogador.get("alinhamento") != "bispo":
        prot = jogador.get("protecao_divina")
        if isinstance(prot, dict) and prot.get("id") == "agua_curativa":
            nv = int(prot.get("nivel", 1))
            return 1.0 + (0.15 + nv * 0.03)
    return 1.0


# =====================================================================
# EMBEDS DA LOJA E DO INVENTÁRIO
# =====================================================================


def criar_embed_loja(
    jogador: dict,
    aba: str,
    item_selecionado: Optional[str] = None,
) -> discord.Embed:
    alin = jogador.get("alinhamento", "cidadao")
    eh_bispo = alin == "bispo"
    moedas = jogador.get("moedas", 0)
    inv = jogador.get("inventario") or {}
    pedras = inv.get("pedra_magica", 0)
    nivel = jogador.get("nivel", 1)
    arsenal = jogador.get("arsenal") or {}
    equipados = jogador.get("equipados") or {}

    titulo_base = (
        "🌑 Mercado Negro dos Becos"
        if eh_bispo
        else "🏪 Distrito Comercial de Lugunica"
    )
    subtitulo_mercador = (
        "*\"Silêncio nos becos... O Culto paga bem por Pedras Mágicas e oferece relíquias que a Guarda jamais permitiria.\"*"
        if eh_bispo
        else "*\"Olha o Appa fresquinho na barraca do Kadomon! Suprimentos e forja oficial do Reino à sua disposição!\"*"
    )
    cor = 0x71368A if eh_bispo else 0xE67E22

    cabecalho_carteira = (
        f"{subtitulo_mercador}\n\n"
        f"🪙 **Moedas:** `{moedas}` • 💎 **Pedras Mágicas:** `{pedras}` • 🏅 **Seu Nível:** `{nivel}`\n"
        "──────────────────────────\n"
    )

    if aba == "suprimentos":
        chaves = filtrar_consumiveis_loja(alin)
        linhas = []
        for k in chaves:
            c = CONSUMIVEIS[k]
            qtd_atual = inv.get(k, 0)
            sel = " 👈 *(Selecionado)*" if k == item_selecionado else ""
            linhas.append(
                f"{c['emoji']} **{c['nome']}** — `{c['preco']} 🪙` *(Mochila: `{qtd_atual}`)*{sel}\n"
                f"{c['descricao']}"
            )
        corpo = "\n\n".join(linhas)
        rodape = "Selecione um suprimento no menu abaixo para comprar 1x ou 5x."

    elif aba in ("arma", "armadura", "amuleto"):
        em_slot, nome_slot = SLOTS_NOMES[aba]
        titulo_base += f" — {em_slot} {nome_slot}s"
        chaves = filtrar_equipamentos_loja(aba, alin)
        linhas = []
        for k in chaves:
            eq = EQUIPAMENTOS[k]
            sel = " 👈 *(Selecionado)*" if k == item_selecionado else ""
            tags = []
            if equipados.get(aba) == k:
                tags.append("✅ Equipado")
            elif arsenal.get(k, 0) > 0:
                tags.append(f"🎒 Na Mochila x{arsenal[k]}")
            if nivel < eq["nivel_min"]:
                tags.append(f"🔒 Requer Nv.{eq['nivel_min']}")
            else:
                tags.append(f"Nv.{eq['nivel_min']}+")
            bloco_tags = " • ".join(tags)

            linhas.append(
                f"{eq['emoji']} **{eq['nome']}** — {formatar_custo(eq['preco'], eq['pedras'])} *({bloco_tags})*{sel}\n"
                f"{formatar_bonus(eq['bonus'])}\n"
                f"*{eq['descricao']}*"
            )
        corpo = "\n\n".join(linhas)
        rodape = "Dica: Use 'Comprar e Equipar' para já vestir o item imediatamente!"

    else:  # vender
        titulo_base += " — 💰 Compra de Espólios"
        linhas = [
            f"💎 **Pedra Mágica Bruta** *(Você tem: `{pedras}`)*\n"
            f"• Valor de venda: **`{PRECO_VENDA_PEDRA} 🪙` por unidade** "
            f"(Total disponível: `{pedras * PRECO_VENDA_PEDRA} 🪙`).\n"
            "*Use os botões rápidos abaixo para vender suas Pedras Mágicas sem risco de vender itens equipados!*"
        ]
        itens_arsenal = [
            (eq_id, qtd)
            for eq_id, qtd in arsenal.items()
            if qtd > 0 and eq_id in EQUIPAMENTOS
        ]
        if itens_arsenal:
            linhas.append("\n🎒 **Equipamentos Guardados na Mochila (Venda por 50% das Moedas):**")
            for eq_id, qtd in itens_arsenal:
                eq = EQUIPAMENTOS[eq_id]
                val_venda = max(10, eq["preco"] // 2)
                sel = " 👈 *(Selecionado)*" if eq_id == item_selecionado else ""
                linhas.append(
                    f"• {eq['emoji']} **{eq['nome']}** (`x{qtd}`) — Vende por **`{val_venda} 🪙`**{sel}"
                )
        else:
            linhas.append(
                "\n🎒 *Você não possui equipamentos extras desequipados na mochila para vender.*"
            )
        corpo = "\n".join(linhas)
        rodape = "Itens atualmente equipados no seu corpo ficam protegidos e não aparecem para venda."

    embed = discord.Embed(
        title=titulo_base,
        description=cabecalho_carteira + corpo,
        color=cor,
    )
    embed.set_footer(text=rodape)
    return embed


def somar_bonus_equipados(equipados: dict, snapshots: dict) -> Dict[str, int]:
    total: Dict[str, int] = {}
    for slot in ("arma", "armadura", "amuleto"):
        eq_id = equipados.get(slot)
        snap = snapshots.get(slot)
        bonus_fonte = None
        if isinstance(snap, dict) and isinstance(snap.get("bonus"), dict):
            bonus_fonte = snap["bonus"]
        elif eq_id in EQUIPAMENTOS:
            bonus_fonte = EQUIPAMENTOS[eq_id]["bonus"]

        if bonus_fonte:
            for k, v in bonus_fonte.items():
                total[k] = total.get(k, 0) + v
    return total


def criar_embed_inventario(
    jogador: dict,
    usuario: discord.abc.User,
    aba: str = "usar",
    selecionado: Optional[str] = None,
) -> discord.Embed:
    inv = jogador.get("inventario") or {}
    arsenal = jogador.get("arsenal") or {}
    equipados = jogador.get("equipados") or {}
    snapshots = jogador.get("equip_snapshots") or {}

    embed = discord.Embed(
        title=f"🎒 Inventário & Arsenal de {jogador.get('nome', usuario.display_name)}",
        description=(
            f"🏅 **Nível {jogador.get('nivel', 1)}** • "
            f"🪙 **Moedas:** `{jogador.get('moedas', 0)}` • "
            f"💎 **Pedras Mágicas:** `{inv.get('pedra_magica', 0)}` • "
            f"🌑 **Miasma:** `{jogador.get('miasma', 0)}`\n"
            f"❤️ **HP:** `{jogador.get('hp_atual', 100)}/{jogador.get('hp_max', 100)}` • "
            f"💧 **Mana:** `{jogador.get('mana_atual', 50)}/{jogador.get('mana_max', 50)}` • "
            f"⚡ **Estam.:** `{jogador.get('estamina_atual', 50)}/{jogador.get('estamina_max', 50)}`"
        ),
        color=0x3498DB if aba == "usar" else 0x2ECC71,
    )
    embed.set_thumbnail(url=usuario.display_avatar.url)

    linhas_eq = []
    for slot in ("arma", "armadura", "amuleto"):
        em_s, nome_s = SLOTS_NOMES[slot]
        eq_id = equipados.get(slot)
        if eq_id and eq_id in EQUIPAMENTOS:
            info = EQUIPAMENTOS[eq_id]
            linhas_eq.append(
                f"{em_s} **{nome_s}:** {info['emoji']} **{info['nome']}**\n"
                f"┗ {formatar_bonus(info['bonus'])}"
            )
        else:
            linhas_eq.append(f"{em_s} **{nome_s}:** *Nenhum item equipado*")

    bonus_total = somar_bonus_equipados(equipados, snapshots)
    if bonus_total:
        linhas_eq.append(f"\n✨ **Soma dos Bônus:** {formatar_bonus(bonus_total, curto=True)}")

    embed.add_field(
        name="⚔️ Equipamentos no Corpo",
        value="\n".join(linhas_eq),
        inline=False,
    )

    linhas_sup = []
    for k, info in CONSUMIVEIS.items():
        qtd = inv.get(k, 0)
        if qtd > 0:
            dest = " 👈" if (aba == "usar" and selecionado == k) else ""
            tag_luta = " *(Luta/Inv)*" if info["uso_combate"] else " *(Fora de luta)*"
            linhas_sup.append(f"• {info['emoji']} **{info['nome']}:** `x{qtd}`{tag_luta}{dest}")

    qtd_pedra = inv.get("pedra_magica", 0)
    if qtd_pedra > 0:
        dest_p = " 👈" if (aba == "usar" and selecionado == "pedra_magica") else ""
        linhas_sup.append(
            f"• 💎 **Pedra Mágica Bruta:** `x{qtd_pedra}` *(Venda, forja ou +25% Mana/Estam)*{dest_p}"
        )

    embed.add_field(
        name="🍎 Suprimentos & Materiais",
        value="\n".join(linhas_sup) if linhas_sup else "*Sua bolsa de suprimentos está vazia. Visite `/loja`!*",
        inline=False,
    )

    linhas_bag = []
    for eq_id, qtd in arsenal.items():
        if qtd > 0 and eq_id in EQUIPAMENTOS:
            eq = EQUIPAMENTOS[eq_id]
            dest = " 👈" if (aba == "equipar" and selecionado == eq_id) else ""
            req = (
                f" 🔒 `Nv.{eq['nivel_min']}`"
                if jogador.get("nivel", 1) < eq["nivel_min"]
                else f" `Nv.{eq['nivel_min']}+`"
            )
            linhas_bag.append(
                f"• {eq['emoji']} **{eq['nome']}** (`x{qtd}`){req}{dest} — *{formatar_bonus(eq['bonus'], curto=True)}*"
            )

    embed.add_field(
        name="🎒 Arsenal Guardado na Mochila",
        value="\n".join(linhas_bag)
        if linhas_bag
        else "*Nenhum equipamento reserva guardado na mochila.*",
        inline=False,
    )

    if aba == "usar":
        embed.set_footer(
            text="Aba: Usar Suprimentos • Selecione um consumível abaixo ou troque para a aba Equipar."
        )
    else:
        embed.set_footer(
            text="Aba: Equipar / Desequipar • Escolha uma peça da mochila para vestir ou remova um slot."
        )
    return embed


# =====================================================================
# VIEWS DA LOJA (/LOJA)
# =====================================================================


class ViewBaseAutor(discord.ui.View):
    def __init__(self, autor_id: int, timeout: float = 300):
        super().__init__(timeout=timeout)
        self.autor_id = autor_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.autor_id:
            await interaction.response.send_message(
                "⚠️ Apenas quem abriu este painel pode usar estes botões!",
                ephemeral=True,
            )
            return False
        return True


class MenuCompraLoja(discord.ui.Select):
    def __init__(self, view_loja: "ViewLoja"):
        self.view_loja = view_loja
        alin = view_loja.jogador.get("alinhamento", "cidadao")
        aba = view_loja.aba
        opcoes = []

        if aba == "suprimentos":
            for k in filtrar_consumiveis_loja(alin):
                c = CONSUMIVEIS[k]
                opcoes.append(
                    discord.SelectOption(
                        label=c["nome"],
                        value=k,
                        emoji=c["emoji"],
                        description=c["resumo_menu"],
                        default=(k == view_loja.selecionado),
                    )
                )
            placeholder = "🍎 Escolha um suprimento para comprar..."
        else:
            for k in filtrar_equipamentos_loja(aba, alin):
                eq = EQUIPAMENTOS[k]
                desc = f"Nv.{eq['nivel_min']} • {formatar_custo(eq['preco'], eq['pedras'], curto=True)} • {formatar_bonus(eq['bonus'], curto=True)}"
                if len(desc) > 100:
                    desc = desc[:97] + "..."
                opcoes.append(
                    discord.SelectOption(
                        label=eq["nome"],
                        value=k,
                        emoji=eq["emoji"],
                        description=desc,
                        default=(k == view_loja.selecionado),
                    )
                )
            placeholder = "⚔️ Escolha um equipamento para comprar..."

        super().__init__(
            placeholder=placeholder,
            min_values=1,
            max_values=1,
            options=opcoes,
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_loja.selecionado = self.values[0]
        self.view_loja._montar_componentes()
        embed = criar_embed_loja(
            self.view_loja.jogador,
            self.view_loja.aba,
            self.view_loja.selecionado,
        )
        await interaction.response.edit_message(embed=embed, view=self.view_loja)


class MenuVendaArsenal(discord.ui.Select):
    def __init__(self, view_loja: "ViewLoja", opcoes: List[discord.SelectOption]):
        self.view_loja = view_loja
        super().__init__(
            placeholder="🎒 Selecione um equipamento guardado para vender (50%)...",
            min_values=1,
            max_values=1,
            options=opcoes[:25],
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_loja.selecionado = self.values[0]
        self.view_loja._montar_componentes()
        embed = criar_embed_loja(
            self.view_loja.jogador,
            self.view_loja.aba,
            self.view_loja.selecionado,
        )
        await interaction.response.edit_message(embed=embed, view=self.view_loja)


class ViewLoja(ViewBaseAutor):
    def __init__(
        self, autor_id: int, jogador: dict, aba_inicial: str = "suprimentos"
    ):
        super().__init__(autor_id)
        self.jogador = jogador
        self.aba = aba_inicial
        self.selecionado: Optional[str] = None
        self._trava = asyncio.Lock()
        self._montar_componentes()

    def _montar_componentes(self):
        self.clear_items()

        abas = [
            ("suprimentos", "Suprimentos", "🍎"),
            ("arma", "Armas", "🗡️"),
            ("armadura", "Armaduras", "🛡️"),
            ("amuleto", "Amuletos", "💍"),
            ("vender", "Vender", "💰"),
        ]
        for chave_aba, rotulo, emoji in abas:
            estilo = (
                discord.ButtonStyle.primary
                if self.aba == chave_aba
                else discord.ButtonStyle.secondary
            )
            btn = discord.ui.Button(
                label=rotulo, emoji=emoji, style=estilo, row=0
            )
            btn.callback = self._criar_callback_aba(chave_aba)
            self.add_item(btn)

        if self.aba == "suprimentos":
            self.add_item(MenuCompraLoja(self))
            sem_sel = self.selecionado not in CONSUMIVEIS

            btn_c1 = discord.ui.Button(
                label="Comprar 1x",
                emoji="🛒",
                style=discord.ButtonStyle.success,
                disabled=sem_sel,
                row=2,
            )
            btn_c1.callback = self.comprar_suprimento_1x
            self.add_item(btn_c1)

            btn_c5 = discord.ui.Button(
                label="Comprar 5x",
                emoji="📦",
                style=discord.ButtonStyle.success,
                disabled=sem_sel,
                row=2,
            )
            btn_c5.callback = self.comprar_suprimento_5x
            self.add_item(btn_c5)

            btn_inv = discord.ui.Button(
                label="Abrir Inventário",
                emoji="🎒",
                style=discord.ButtonStyle.secondary,
                row=2,
            )
            btn_inv.callback = self.ir_para_inventario
            self.add_item(btn_inv)

        elif self.aba in ("arma", "armadura", "amuleto"):
            self.add_item(MenuCompraLoja(self))
            eq_valido = (
                self.selecionado in EQUIPAMENTOS
                and EQUIPAMENTOS[self.selecionado]["slot"] == self.aba
            )
            ja_equipado = (
                eq_valido
                and (self.jogador.get("equipados") or {}).get(self.aba)
                == self.selecionado
            )
            tem_nivel = (
                eq_valido
                and self.jogador.get("nivel", 1)
                >= EQUIPAMENTOS[self.selecionado]["nivel_min"]
            )

            btn_comp = discord.ui.Button(
                label="Comprar p/ Mochila",
                emoji="🛒",
                style=discord.ButtonStyle.primary,
                disabled=(not eq_valido),
                row=2,
            )
            btn_comp.callback = self.comprar_equipamento_mochila
            self.add_item(btn_comp)

            btn_ce = discord.ui.Button(
                label="Comprar e Equipar",
                emoji="⚡",
                style=discord.ButtonStyle.success,
                disabled=(not eq_valido or not tem_nivel or ja_equipado),
                row=2,
            )
            btn_ce.callback = self.comprar_e_equipar
            self.add_item(btn_ce)

            btn_inv = discord.ui.Button(
                label="Abrir Inventário",
                emoji="🎒",
                style=discord.ButtonStyle.secondary,
                row=2,
            )
            btn_inv.callback = self.ir_para_inventario
            self.add_item(btn_inv)

        else:  # vender
            inv = self.jogador.get("inventario") or {}
            pedras = inv.get("pedra_magica", 0)
            arsenal = self.jogador.get("arsenal") or {}

            opcoes_venda = []
            for eq_id, qtd in arsenal.items():
                if qtd > 0 and eq_id in EQUIPAMENTOS:
                    eq = EQUIPAMENTOS[eq_id]
                    val_v = max(10, eq["preco"] // 2)
                    opcoes_venda.append(
                        discord.SelectOption(
                            label=f"{eq['nome']} (x{qtd})",
                            value=eq_id,
                            emoji=eq["emoji"],
                            description=f"Vender 1 unidade por +{val_v} Moedas",
                            default=(eq_id == self.selecionado),
                        )
                    )

            if opcoes_venda:
                self.add_item(MenuVendaArsenal(self, opcoes_venda))

            linha_botoes = 2 if opcoes_venda else 1

            btn_p1 = discord.ui.Button(
                label=f"Vender 1 Pedra (+{PRECO_VENDA_PEDRA})",
                emoji="💎",
                style=discord.ButtonStyle.success,
                disabled=(pedras < 1),
                row=linha_botoes,
            )
            btn_p1.callback = self.vender_pedra_1x
            self.add_item(btn_p1)

            btn_p5 = discord.ui.Button(
                label=f"Vender 5 (+{PRECO_VENDA_PEDRA * 5})",
                emoji="💎",
                style=discord.ButtonStyle.success,
                disabled=(pedras < 5),
                row=linha_botoes,
            )
            btn_p5.callback = self.vender_pedra_5x
            self.add_item(btn_p5)

            btn_pt = discord.ui.Button(
                label="Vender Todas Pedras",
                emoji="💰",
                style=discord.ButtonStyle.primary,
                disabled=(pedras < 1),
                row=linha_botoes,
            )
            btn_pt.callback = self.vender_pedras_todas
            self.add_item(btn_pt)

            if opcoes_venda:
                eq_sel_ok = (
                    self.selecionado in EQUIPAMENTOS
                    and arsenal.get(self.selecionado, 0) > 0
                )
                btn_veq = discord.ui.Button(
                    label="Vender Equipamento",
                    emoji="🪙",
                    style=discord.ButtonStyle.danger,
                    disabled=(not eq_sel_ok),
                    row=3,
                )
                btn_veq.callback = self.vender_equipamento_selecionado
                self.add_item(btn_veq)

            btn_inv = discord.ui.Button(
                label="Abrir Inventário",
                emoji="🎒",
                style=discord.ButtonStyle.secondary,
                row=3 if opcoes_venda else linha_botoes,
            )
            btn_inv.callback = self.ir_para_inventario
            self.add_item(btn_inv)

    def _criar_callback_aba(self, nova_aba: str):
        async def _trocar(interaction: discord.Interaction):
            self.aba = nova_aba
            self.selecionado = None
            self._montar_componentes()
            embed = criar_embed_loja(self.jogador, self.aba, None)
            await interaction.response.edit_message(embed=embed, view=self)

        return _trocar

    async def ir_para_inventario(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Termine sua batalha antes de mexer no inventário fora de combate!",
                ephemeral=True,
            )
            return
        aba_inv = (
            "equipar" if self.aba in ("arma", "armadura", "amuleto") else "usar"
        )
        view_inv = ViewInventario(self.autor_id, self.jogador, aba_inicial=aba_inv)
        embed_inv = criar_embed_inventario(
            self.jogador, interaction.user, aba=aba_inv
        )
        await interaction.response.edit_message(
            content=None, embed=embed_inv, view=view_inv
        )

    async def comprar_suprimento_1x(self, interaction: discord.Interaction):
        await self._executar_compra_suprimento(interaction, 1)

    async def comprar_suprimento_5x(self, interaction: discord.Interaction):
        await self._executar_compra_suprimento(interaction, 5)

    async def _executar_compra_suprimento(
        self, interaction: discord.Interaction, qtd: int
    ):
        if not self.selecionado or self.selecionado not in CONSUMIVEIS:
            await interaction.response.defer()
            return
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você está em combate! Finalize a luta antes de fazer compras.",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            item_id = self.selecionado
            info = CONSUMIVEIS[item_id]
            custo_total = info["preco"] * qtd

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_loja(db, atual)

            if info["alinhamento"] and atual.get("alinhamento") != info["alinhamento"]:
                await interaction.followup.send(
                    "⚠️ Este item não está disponível para o seu Caminho atual!",
                    ephemeral=True,
                )
                return

            if atual.get("moedas", 0) < custo_total:
                await interaction.followup.send(
                    f"🪙 Moedas insuficientes! Você precisa de `{custo_total}` Moedas (possui `{atual.get('moedas', 0)}`).",
                    ephemeral=True,
                )
                return

            res = await db.jogadores.update_one(
                {"_id": self.autor_id, "moedas": {"$gte": custo_total}},
                {
                    "$inc": {
                        "moedas": -custo_total,
                        f"inventario.{item_id}": qtd,
                    }
                },
            )
            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
            if not ficha_nova:
                return
            self.jogador = await garantir_dados_loja(db, ficha_nova)
            self._montar_componentes()

            msg = (
                f"🛒 **Compra realizada:** `+{qtd}x` {info['emoji']} **{info['nome']}** por `{custo_total} 🪙`!"
                if res.modified_count > 0
                else "⚠️ Não foi possível concluir a compra. Saldo atualizado!"
            )
            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_loja(self.jogador, self.aba, self.selecionado),
                view=self,
            )

    async def comprar_equipamento_mochila(self, interaction: discord.Interaction):
        await self._executar_compra_equipamento(interaction, equipar_agora=False)

    async def comprar_e_equipar(self, interaction: discord.Interaction):
        await self._executar_compra_equipamento(interaction, equipar_agora=True)

    async def _executar_compra_equipamento(
        self, interaction: discord.Interaction, equipar_agora: bool
    ):
        if not self.selecionado or self.selecionado not in EQUIPAMENTOS:
            await interaction.response.defer()
            return
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você está em combate! Finalize a luta antes de comprar ou equipar itens.",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            eq_id = self.selecionado
            eq = EQUIPAMENTOS[eq_id]
            slot = eq["slot"]

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_loja(db, atual)

            if eq["alinhamento"] and atual.get("alinhamento") != eq["alinhamento"]:
                await interaction.followup.send(
                    "⚠️ Este equipamento não pertence ao seu Caminho atual!",
                    ephemeral=True,
                )
                return

            if equipar_agora and atual.get("nivel", 1) < eq["nivel_min"]:
                await interaction.followup.send(
                    f"🔒 Você precisa alcançar o **Nível {eq['nivel_min']}** para equipar este item!",
                    ephemeral=True,
                )
                return

            moedas_jog = atual.get("moedas", 0)
            pedras_jog = (atual.get("inventario") or {}).get("pedra_magica", 0)
            if moedas_jog < eq["preco"] or pedras_jog < eq["pedras"]:
                await interaction.followup.send(
                    f"⚠️ Recursos insuficientes! Custo: {formatar_custo(eq['preco'], eq['pedras'], curto=True)}.",
                    ephemeral=True,
                )
                return

            filtro = {"_id": self.autor_id, "moedas": {"$gte": eq["preco"]}}
            if eq["pedras"] > 0:
                filtro["inventario.pedra_magica"] = {"$gte": eq["pedras"]}

            if not equipar_agora:
                inc_doc = {
                    "moedas": -eq["preco"],
                    f"arsenal.{eq_id}": 1,
                }
                if eq["pedras"] > 0:
                    inc_doc["inventario.pedra_magica"] = -eq["pedras"]

                res = await db.jogadores.update_one(filtro, {"$inc": inc_doc})
                ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
                if not ficha_nova:
                    return
                self.jogador = await garantir_dados_loja(db, ficha_nova)
                self._montar_componentes()

                msg = (
                    f"🛒 **Adquirido:** {eq['emoji']} **{eq['nome']}** foi guardado na sua mochila (`/inventario`)!"
                    if res.modified_count > 0
                    else "⚠️ Não foi possível concluir a compra."
                )
                await interaction.edit_original_response(
                    content=msg,
                    embed=criar_embed_loja(self.jogador, self.aba, self.selecionado),
                    view=self,
                )
                return

            # Comprar e Equipar imediatamente
            equipados = dict(atual.get("equipados") or {})
            snapshots = dict(atual.get("equip_snapshots") or {})
            arsenal = dict(atual.get("arsenal") or {})

            antigo_id = equipados.get(slot)
            if antigo_id == eq_id:
                await interaction.followup.send(
                    "✅ Você já está com este item equipado!", ephemeral=True
                )
                return

            bonus_antigo = {}
            if antigo_id:
                arsenal[antigo_id] = arsenal.get(antigo_id, 0) + 1
                snap_old = snapshots.get(slot)
                if isinstance(snap_old, dict) and isinstance(snap_old.get("bonus"), dict):
                    bonus_antigo = snap_old["bonus"]
                elif antigo_id in EQUIPAMENTOS:
                    bonus_antigo = EQUIPAMENTOS[antigo_id]["bonus"]

            delta: Dict[str, int] = {}
            for k in set(bonus_antigo.keys()) | set(eq["bonus"].keys()):
                delta[k] = eq["bonus"].get(k, 0) - bonus_antigo.get(k, 0)

            novos_status = calcular_novos_status_com_delta(atual, delta)
            equipados[slot] = eq_id
            snapshots[slot] = {"id": eq_id, "bonus": dict(eq["bonus"])}

            inv_novo = dict(atual.get("inventario") or {})
            if eq["pedras"] > 0:
                inv_novo["pedra_magica"] = max(0, pedras_jog - eq["pedras"])

            set_doc = {
                **novos_status,
                "moedas": moedas_jog - eq["preco"],
                "inventario": inv_novo,
                "arsenal": arsenal,
                "equipados": equipados,
                "equip_snapshots": snapshots,
            }

            res = await db.jogadores.update_one(filtro, {"$set": set_doc})
            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
            if not ficha_nova:
                return
            self.jogador = await garantir_dados_loja(db, ficha_nova)
            self._montar_componentes()

            aviso_troca = (
                f" *(O item anterior foi guardado na mochila)*" if antigo_id else ""
            )
            msg = (
                f"⚡ **Comprado e Equipado:** {eq['emoji']} **{eq['nome']}**!{aviso_troca}"
                if res.modified_count > 0
                else "⚠️ Não foi possível concluir a transação."
            )
            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_loja(self.jogador, self.aba, self.selecionado),
                view=self,
            )

    async def vender_pedra_1x(self, interaction: discord.Interaction):
        await self._vender_pedras(interaction, 1)

    async def vender_pedra_5x(self, interaction: discord.Interaction):
        await self._vender_pedras(interaction, 5)

    async def vender_pedras_todas(self, interaction: discord.Interaction):
        await self._vender_pedras(interaction, -1)

    async def _vender_pedras(self, interaction: discord.Interaction, qtd: int):
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de negociar espólios!",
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
            atual = await garantir_dados_loja(db, atual)

            pedras_atuais = (atual.get("inventario") or {}).get("pedra_magica", 0)
            qtd_real = pedras_atuais if qtd == -1 else qtd
            if qtd_real <= 0 or pedras_atuais < qtd_real:
                await interaction.followup.send(
                    "⚠️ Você não possui essa quantidade de Pedras Mágicas!",
                    ephemeral=True,
                )
                return

            ganho_moedas = qtd_real * PRECO_VENDA_PEDRA
            res = await db.jogadores.update_one(
                {
                    "_id": self.autor_id,
                    "inventario.pedra_magica": {"$gte": qtd_real},
                },
                {
                    "$inc": {
                        "inventario.pedra_magica": -qtd_real,
                        "moedas": ganho_moedas,
                    }
                },
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
            if not ficha_nova:
                return
            self.jogador = await garantir_dados_loja(db, ficha_nova)
            self._montar_componentes()

            msg = (
                f"💰 Você vendeu **`{qtd_real}x` 💎 Pedra(s) Mágica(s)** por **`+{ganho_moedas} 🪙`**!"
                if res.modified_count > 0
                else "⚠️ Não foi possível vender as pedras."
            )
            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_loja(self.jogador, self.aba, self.selecionado),
                view=self,
            )

    async def vender_equipamento_selecionado(self, interaction: discord.Interaction):
        if not self.selecionado or self.selecionado not in EQUIPAMENTOS:
            await interaction.response.defer()
            return
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Finalize sua luta antes de vender equipamentos!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            eq_id = self.selecionado
            eq = EQUIPAMENTOS[eq_id]
            valor_venda = max(10, eq["preco"] // 2)

            await interaction.response.defer()
            res = await db.jogadores.update_one(
                {"_id": self.autor_id, f"arsenal.{eq_id}": {"$gte": 1}},
                {
                    "$inc": {
                        f"arsenal.{eq_id}": -1,
                        "moedas": valor_venda,
                    }
                },
            )
            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
            if not ficha_nova:
                return
            self.jogador = await garantir_dados_loja(db, ficha_nova)
            if (self.jogador.get("arsenal") or {}).get(eq_id, 0) <= 0:
                self.selecionado = None
            self._montar_componentes()

            msg = (
                f"🪙 Você vendeu {eq['emoji']} **{eq['nome']}** por **`+{valor_venda} Moedas`**!"
                if res.modified_count > 0
                else "⚠️ Você não possui mais este equipamento desequipado na mochila."
            )
            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_loja(self.jogador, self.aba, self.selecionado),
                view=self,
            )


# =====================================================================
# VIEWS DO INVENTÁRIO & EQUIPAR (/INVENTARIO E /EQUIPAR)
# =====================================================================


class MenuUsarSuprimento(discord.ui.Select):
    def __init__(self, view_inv: "ViewInventario", opcoes: List[discord.SelectOption]):
        self.view_inv = view_inv
        super().__init__(
            placeholder="🍎 Escolha um item da bolsa para usar...",
            min_values=1,
            max_values=1,
            options=opcoes[:25],
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_inv.selecionado = self.values[0]
        self.view_inv._montar_componentes()
        embed = criar_embed_inventario(
            self.view_inv.jogador,
            interaction.user,
            aba=self.view_inv.aba,
            selecionado=self.view_inv.selecionado,
        )
        await interaction.response.edit_message(embed=embed, view=self.view_inv)


class MenuEquiparArsenal(discord.ui.Select):
    def __init__(self, view_inv: "ViewInventario", opcoes: List[discord.SelectOption]):
        self.view_inv = view_inv
        super().__init__(
            placeholder="⚔️ Escolha um equipamento da mochila para vestir...",
            min_values=1,
            max_values=1,
            options=opcoes[:25],
            row=1,
        )

    async def callback(self, interaction: discord.Interaction):
        self.view_inv.selecionado = self.values[0]
        self.view_inv._montar_componentes()
        embed = criar_embed_inventario(
            self.view_inv.jogador,
            interaction.user,
            aba=self.view_inv.aba,
            selecionado=self.view_inv.selecionado,
        )
        await interaction.response.edit_message(embed=embed, view=self.view_inv)


class ViewInventario(ViewBaseAutor):
    def __init__(
        self, autor_id: int, jogador: dict, aba_inicial: str = "usar"
    ):
        super().__init__(autor_id)
        self.jogador = jogador
        self.aba = aba_inicial
        self.selecionado: Optional[str] = None
        self._trava = asyncio.Lock()
        self._montar_componentes()

    def _montar_componentes(self):
        self.clear_items()

        btn_aba_usar = discord.ui.Button(
            label="Usar Suprimento",
            emoji="🍎",
            style=(
                discord.ButtonStyle.primary
                if self.aba == "usar"
                else discord.ButtonStyle.secondary
            ),
            row=0,
        )
        btn_aba_usar.callback = self._ir_aba_usar
        self.add_item(btn_aba_usar)

        btn_aba_eq = discord.ui.Button(
            label="Equipar / Trocar",
            emoji="⚔️",
            style=(
                discord.ButtonStyle.primary
                if self.aba == "equipar"
                else discord.ButtonStyle.secondary
            ),
            row=0,
        )
        btn_aba_eq.callback = self._ir_aba_equipar
        self.add_item(btn_aba_eq)

        btn_loja = discord.ui.Button(
            label="Ir para Loja",
            emoji="🏪",
            style=discord.ButtonStyle.secondary,
            row=0,
        )
        btn_loja.callback = self.ir_para_loja
        self.add_item(btn_loja)

        if self.aba == "usar":
            inv = self.jogador.get("inventario") or {}
            opcoes_uso = []
            for k, info in CONSUMIVEIS.items():
                qtd = inv.get(k, 0)
                if qtd > 0:
                    opcoes_uso.append(
                        discord.SelectOption(
                            label=f"{info['nome']} (x{qtd})",
                            value=k,
                            emoji=info["emoji"],
                            description=info["resumo_uso"],
                            default=(k == self.selecionado),
                        )
                    )
            qtd_p = inv.get("pedra_magica", 0)
            if qtd_p > 0:
                opcoes_uso.append(
                    discord.SelectOption(
                        label=f"Pedra Mágica Bruta (x{qtd_p})",
                        value="pedra_magica",
                        emoji="💎",
                        description="Drena +25% de Mana e Estamina fora de combate",
                        default=(self.selecionado == "pedra_magica"),
                    )
                )

            if opcoes_uso:
                self.add_item(MenuUsarSuprimento(self, opcoes_uso))
                item_ok = self.selecionado is not None and inv.get(self.selecionado, 0) > 0
                btn_usar = discord.ui.Button(
                    label="Usar Item Selecionado",
                    emoji="✅",
                    style=discord.ButtonStyle.success,
                    disabled=(not item_ok),
                    row=2,
                )
                btn_usar.callback = self.usar_item_selecionado
                self.add_item(btn_usar)

        else:  # equipar
            arsenal = self.jogador.get("arsenal") or {}
            equipados = self.jogador.get("equipados") or {}
            nivel = self.jogador.get("nivel", 1)

            opcoes_eq = []
            for eq_id, qtd in arsenal.items():
                if qtd > 0 and eq_id in EQUIPAMENTOS:
                    eq = EQUIPAMENTOS[eq_id]
                    em_s, nome_s = SLOTS_NOMES[eq["slot"]]
                    desc = f"{nome_s} (Nv.{eq['nivel_min']}) • {formatar_bonus(eq['bonus'], curto=True)}"
                    if len(desc) > 100:
                        desc = desc[:97] + "..."
                    opcoes_eq.append(
                        discord.SelectOption(
                            label=f"{eq['nome']} (x{qtd})",
                            value=eq_id,
                            emoji=eq["emoji"],
                            description=desc,
                            default=(eq_id == self.selecionado),
                        )
                    )

            if opcoes_eq:
                self.add_item(MenuEquiparArsenal(self, opcoes_eq))

            linha_acoes = 2 if opcoes_eq else 1
            if opcoes_eq:
                pode_vestir = (
                    self.selecionado in EQUIPAMENTOS
                    and arsenal.get(self.selecionado, 0) > 0
                    and nivel >= EQUIPAMENTOS[self.selecionado]["nivel_min"]
                )
                btn_vestir = discord.ui.Button(
                    label="Equipar Selecionado",
                    emoji="✅",
                    style=discord.ButtonStyle.success,
                    disabled=(not pode_vestir),
                    row=linha_acoes,
                )
                btn_vestir.callback = self.equipar_selecionado
                self.add_item(btn_vestir)

            linha_deseq = linha_acoes + 1 if opcoes_eq else linha_acoes
            for slot in ("arma", "armadura", "amuleto"):
                em_s, nome_s = SLOTS_NOMES[slot]
                tem_no_slot = bool(equipados.get(slot))
                btn_rem = discord.ui.Button(
                    label=f"Tirar {nome_s}",
                    emoji=em_s,
                    style=discord.ButtonStyle.secondary,
                    disabled=(not tem_no_slot),
                    row=linha_deseq,
                )
                btn_rem.callback = self._criar_callback_desequipar(slot)
                self.add_item(btn_rem)

    async def _ir_aba_usar(self, interaction: discord.Interaction):
        self.aba = "usar"
        self.selecionado = None
        self._montar_componentes()
        embed = criar_embed_inventario(self.jogador, interaction.user, aba="usar")
        await interaction.response.edit_message(content=None, embed=embed, view=self)

    async def _ir_aba_equipar(self, interaction: discord.Interaction):
        self.aba = "equipar"
        self.selecionado = None
        self._montar_componentes()
        embed = criar_embed_inventario(
            self.jogador, interaction.user, aba="equipar"
        )
        await interaction.response.edit_message(content=None, embed=embed, view=self)

    async def ir_para_loja(self, interaction: discord.Interaction):
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Finalize sua luta antes de visitar a loja!", ephemeral=True
            )
            return
        aba_loja = "arma" if self.aba == "equipar" else "suprimentos"
        view_loja = ViewLoja(self.autor_id, self.jogador, aba_inicial=aba_loja)
        embed_loja = criar_embed_loja(self.jogador, aba_loja, None)
        await interaction.response.edit_message(
            content=None, embed=embed_loja, view=view_loja
        )

    async def usar_item_selecionado(self, interaction: discord.Interaction):
        if not self.selecionado:
            await interaction.response.defer()
            return
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Você está em combate! Use o botão `🎒 Itens` na janela da luta.",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            item_id = self.selecionado
            await interaction.response.defer()

            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_loja(db, atual)
            inv = dict(atual.get("inventario") or {})

            if inv.get(item_id, 0) <= 0:
                await interaction.followup.send(
                    "⚠️ Você não possui mais este item na mochila!",
                    ephemeral=True,
                )
                return

            hp_max = atual["hp_max"]
            hp_at = atual["hp_atual"]
            mana_max = atual["mana_max"]
            mana_at = atual["mana_atual"]
            est_max = atual["estamina_max"]
            est_at = atual["estamina_atual"]
            mult_c = mult_cura_protecao(atual)

            set_doc = {}
            msg_uso = ""

            if item_id == "appa":
                if hp_at >= hp_max:
                    await interaction.followup.send(
                        "❤️ Seu HP já está cheio!", ephemeral=True
                    )
                    return
                ganho = max(45, round(hp_max * 0.40 * mult_c))
                novo_hp = min(hp_max, hp_at + ganho)
                set_doc["hp_atual"] = novo_hp
                msg_uso = f"🍎 Você comeu um **Appa Fresco** e recuperou **`+{novo_hp - hp_at} HP`**!"

            elif item_id == "agua_espiritual":
                if mana_at >= mana_max:
                    await interaction.followup.send(
                        "💧 Sua Mana já está cheia!", ephemeral=True
                    )
                    return
                ganho = max(30, round(mana_max * 0.45 * mult_c))
                nova_m = min(mana_max, mana_at + ganho)
                set_doc["mana_atual"] = nova_m
                msg_uso = f"💧 Você bebeu **Água Espiritual** e recuperou **`+{nova_m - mana_at} Mana`**!"

            elif item_id == "biscoito_viajante":
                if est_at >= est_max:
                    await interaction.followup.send(
                        "⚡ Sua Estamina já está cheia!", ephemeral=True
                    )
                    return
                ganho = max(30, round(est_max * 0.60))
                nova_e = min(est_max, est_at + ganho)
                set_doc["estamina_atual"] = nova_e
                msg_uso = f"🥖 Você consumiu **Ração de Viagem** e recuperou **`+{nova_e - est_at} Estamina`**!"

            elif item_id == "pedra_magica":
                if mana_at >= mana_max and est_at >= est_max:
                    await interaction.followup.send(
                        "💎 Sua Mana e Estamina já estão no máximo!",
                        ephemeral=True,
                    )
                    return
                gm = max(15, round(mana_max * 0.25))
                ge = max(15, round(est_max * 0.25))
                nm = min(mana_max, mana_at + gm)
                ne = min(est_max, est_at + ge)
                set_doc["mana_atual"] = nm
                set_doc["estamina_atual"] = ne
                msg_uso = f"💎 Você absorveu uma **Pedra Mágica** (`+{nm - mana_at} Mana` e `+{ne - est_at} Estamina`)!"

            elif item_id == "elixir_completo":
                if hp_at >= hp_max and mana_at >= mana_max and est_at >= est_max:
                    await interaction.followup.send(
                        "🍵 Seu HP, Mana e Estamina já estão cheios!",
                        ephemeral=True,
                    )
                    return
                set_doc["hp_atual"] = hp_max
                set_doc["mana_atual"] = mana_max
                set_doc["estamina_atual"] = est_max
                msg_uso = "🍵 Você tomou o **Chá Revigorante da Mansão** e restaurou **HP, Mana e Estamina ao máximo**!"

            elif item_id == "incenso_puro":
                miasma_at = atual.get("miasma", 0)
                if miasma_at <= 0:
                    await interaction.followup.send(
                        "🕯️ Você não possui Miasma acumulado para purificar!",
                        ephemeral=True,
                    )
                    return
                novo_miasma = max(0, miasma_at - 2)
                set_doc["miasma"] = novo_miasma
                msg_uso = f"🕯️ O **Incenso de Od Laguna** purificou sua alma! Miasma: `{miasma_at}` → **`{novo_miasma}`**."

            elif item_id == "sangue_culto":
                miasma_at = atual.get("miasma", 0)
                novo_miasma = miasma_at + 2
                set_doc["miasma"] = novo_miasma
                msg_uso = f"🧪 Você absorveu o **Frasco de Miasma Condensado**! Miasma: `{miasma_at}` → **`{novo_miasma}`**."

            elif item_id == "reset_atributos":
                gastos = atual.get("pontos_gastos") or {}
                total_gasto = sum(int(v) for v in gastos.values())
                if total_gasto <= 0:
                    await interaction.followup.send(
                        "🔄 Você ainda não tem pontos distribuídos em `/atributos` para resetar!",
                        ephemeral=True,
                    )
                    return
                v_p = int(gastos.get("vitalidade", 0))
                e_p = int(gastos.get("espirito", 0))
                a_p = int(gastos.get("ataque", 0))
                d_p = int(gastos.get("defesa", 0))
                g_p = int(gastos.get("agilidade", 0))

                delta_reset = {
                    "hp_max": -(v_p * 12),
                    "mana_max": -(e_p * 8),
                    "estamina_max": -((v_p * 2) + (g_p * 4)),
                    "espirito": -(e_p * 2),
                    "ataque": -(a_p * 2),
                    "defesa": -(d_p * 2),
                    "agilidade": -(g_p * 2),
                }
                novos_st = calcular_novos_status_com_delta(atual, delta_reset)
                set_doc.update(novos_st)
                set_doc["pontos_livres"] = atual.get("pontos_livres", 0) + total_gasto
                set_doc["pontos_gastos"] = {
                    "vitalidade": 0,
                    "espirito": 0,
                    "ataque": 0,
                    "defesa": 0,
                    "agilidade": 0,
                }
                msg_uso = (
                    f"🔄 **Lágrima da Ressonância ativada!** **`+{total_gasto}` Pontos Livres** "
                    "foram devolvidos para você redistribuir em `/atributos`!"
                )
            else:
                return

            res = await db.jogadores.update_one(
                {"_id": self.autor_id, f"inventario.{item_id}": {"$gte": 1}},
                {
                    "$inc": {f"inventario.{item_id}": -1},
                    "$set": set_doc,
                },
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
            if not ficha_nova:
                return
            self.jogador = await garantir_dados_loja(db, ficha_nova)
            if (self.jogador.get("inventario") or {}).get(item_id, 0) <= 0:
                self.selecionado = None
            self._montar_componentes()

            await interaction.edit_original_response(
                content=msg_uso if res.modified_count > 0 else "⚠️ Item indisponível.",
                embed=criar_embed_inventario(
                    self.jogador,
                    interaction.user,
                    aba=self.aba,
                    selecionado=self.selecionado,
                ),
                view=self,
            )

    async def equipar_selecionado(self, interaction: discord.Interaction):
        if not self.selecionado or self.selecionado not in EQUIPAMENTOS:
            await interaction.response.defer()
            return
        if self._trava.locked():
            await interaction.response.defer()
            return

        async with self._trava:
            if verificar_em_combate(interaction.user.id):
                await interaction.response.send_message(
                    "⚔️ Termine sua batalha antes de trocar de equipamento!",
                    ephemeral=True,
                )
                return

            db = obter_db()
            if db is None:
                await interaction.response.send_message(
                    "❌ Banco de dados indisponível.", ephemeral=True
                )
                return

            eq_id = self.selecionado
            eq = EQUIPAMENTOS[eq_id]
            slot = eq["slot"]

            await interaction.response.defer()
            atual = await db.jogadores.find_one({"_id": self.autor_id})
            if not atual:
                return
            atual = await garantir_dados_loja(db, atual)

            arsenal = dict(atual.get("arsenal") or {})
            if arsenal.get(eq_id, 0) <= 0:
                await interaction.followup.send(
                    "⚠️ Este equipamento não está mais na sua mochila!",
                    ephemeral=True,
                )
                return

            if atual.get("nivel", 1) < eq["nivel_min"]:
                await interaction.followup.send(
                    f"🔒 Você precisa ser **Nível {eq['nivel_min']}** para equipar {eq['nome']}!",
                    ephemeral=True,
                )
                return

            equipados = dict(atual.get("equipados") or {})
            snapshots = dict(atual.get("equip_snapshots") or {})

            arsenal[eq_id] -= 1
            if arsenal[eq_id] <= 0:
                arsenal.pop(eq_id, None)

            antigo_id = equipados.get(slot)
            bonus_antigo = {}
            if antigo_id:
                arsenal[antigo_id] = arsenal.get(antigo_id, 0) + 1
                snap_old = snapshots.get(slot)
                if isinstance(snap_old, dict) and isinstance(snap_old.get("bonus"), dict):
                    bonus_antigo = snap_old["bonus"]
                elif antigo_id in EQUIPAMENTOS:
                    bonus_antigo = EQUIPAMENTOS[antigo_id]["bonus"]

            delta: Dict[str, int] = {}
            for k in set(bonus_antigo.keys()) | set(eq["bonus"].keys()):
                delta[k] = eq["bonus"].get(k, 0) - bonus_antigo.get(k, 0)

            novos_status = calcular_novos_status_com_delta(atual, delta)
            equipados[slot] = eq_id
            snapshots[slot] = {"id": eq_id, "bonus": dict(eq["bonus"])}

            res = await db.jogadores.update_one(
                {"_id": self.autor_id, f"arsenal.{eq_id}": {"$gte": 1}},
                {
                    "$set": {
                        **novos_status,
                        "arsenal": arsenal,
                        "equipados": equipados,
                        "equip_snapshots": snapshots,
                    }
                },
            )

            ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
            if not ficha_nova:
                return
            self.jogador = await garantir_dados_loja(db, ficha_nova)
            if (self.jogador.get("arsenal") or {}).get(eq_id, 0) <= 0:
                self.selecionado = None
            self._montar_componentes()

            msg = (
                f"⚔️ **Equipado:** {eq['emoji']} **{eq['nome']}** ({formatar_bonus(eq['bonus'], curto=True)})!"
                if res.modified_count > 0
                else "⚠️ Não foi possível equipar o item."
            )
            await interaction.edit_original_response(
                content=msg,
                embed=criar_embed_inventario(
                    self.jogador,
                    interaction.user,
                    aba=self.aba,
                    selecionado=self.selecionado,
                ),
                view=self,
            )

    def _criar_callback_desequipar(self, slot: str):
        async def _desequipar(interaction: discord.Interaction):
            if self._trava.locked():
                await interaction.response.defer()
                return

            async with self._trava:
                if verificar_em_combate(interaction.user.id):
                    await interaction.response.send_message(
                        "⚔️ Termine sua batalha antes de remover equipamentos!",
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
                atual = await garantir_dados_loja(db, atual)

                equipados = dict(atual.get("equipados") or {})
                snapshots = dict(atual.get("equip_snapshots") or {})
                arsenal = dict(atual.get("arsenal") or {})

                antigo_id = equipados.get(slot)
                if not antigo_id:
                    return

                bonus_antigo = {}
                snap_old = snapshots.get(slot)
                if isinstance(snap_old, dict) and isinstance(snap_old.get("bonus"), dict):
                    bonus_antigo = snap_old["bonus"]
                elif antigo_id in EQUIPAMENTOS:
                    bonus_antigo = EQUIPAMENTOS[antigo_id]["bonus"]

                delta = {k: -v for k, v in bonus_antigo.items()}
                novos_status = calcular_novos_status_com_delta(atual, delta)

                arsenal[antigo_id] = arsenal.get(antigo_id, 0) + 1
                equipados[slot] = None
                snapshots[slot] = None

                res = await db.jogadores.update_one(
                    {"_id": self.autor_id, f"equipados.{slot}": antigo_id},
                    {
                        "$set": {
                            **novos_status,
                            "arsenal": arsenal,
                            "equipados": equipados,
                            "equip_snapshots": snapshots,
                        }
                    },
                )

                ficha_nova = await db.jogadores.find_one({"_id": self.autor_id})
                if not ficha_nova:
                    return
                self.jogador = await garantir_dados_loja(db, ficha_nova)
                self._montar_componentes()

                nome_antigo = (
                    EQUIPAMENTOS[antigo_id]["nome"]
                    if antigo_id in EQUIPAMENTOS
                    else antigo_id
                )
                await interaction.edit_original_response(
                    content=(
                        f"🎒 **{nome_antigo}** foi removido e guardado na sua mochila."
                        if res.modified_count > 0
                        else None
                    ),
                    embed=criar_embed_inventario(
                        self.jogador,
                        interaction.user,
                        aba=self.aba,
                        selecionado=self.selecionado,
                    ),
                    view=self,
                )

        return _desequipar


# =====================================================================
# COG PRINCIPAL
# =====================================================================


class Loja(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        instalar_hook_perfil_loja()

    @commands.Cog.listener()
    async def on_ready(self):
        instalar_hook_perfil_loja()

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

    async def _carregar_ficha_valida(
        self, interaction: discord.Interaction
    ) -> Optional[dict]:
        if verificar_em_combate(interaction.user.id):
            await interaction.response.send_message(
                "⚔️ Você está em combate! Use o botão `🎒 Itens` na batalha ou finalize a luta primeiro.",
                ephemeral=True,
            )
            return None

        db = obter_db()
        if db is None:
            await interaction.response.send_message(
                "❌ Banco de dados não configurado. Verifique a variável `MONGO_URI` no Render.",
                ephemeral=True,
            )
            return None

        await interaction.response.defer()
        instalar_hook_perfil_loja()

        try:
            jogador = await db.jogadores.find_one({"_id": interaction.user.id})
        except Exception as erro:
            await interaction.followup.send(
                f"⚠️ Erro ao consultar o MongoDB: `{erro}`"
            )
            return None

        ficha_pronta = bool(
            jogador
            and (
                jogador.get("criacao_concluida")
                or (jogador.get("raca") and jogador.get("elemento"))
            )
        )
        if not ficha_pronta:
            await interaction.followup.send(
                "🏪 Você ainda não despertou em Lugunica! Use `/iniciar` para sair da loja de conveniência primeiro."
            )
            return None

        return await garantir_dados_loja(db, jogador)

    @app_commands.command(
        name="loja",
        description="Compre Appas, suprimentos, armas, armaduras ou venda suas Pedras Mágicas",
    )
    @app_commands.describe(categoria="Abra diretamente uma seção específica da loja (opcional)")
    @app_commands.choices(
        categoria=[
            app_commands.Choice(name="🍎 Suprimentos & Appas", value="suprimentos"),
            app_commands.Choice(name="🗡️ Armas", value="arma"),
            app_commands.Choice(name="🛡️ Armaduras & Trajes", value="armadura"),
            app_commands.Choice(name="💍 Amuletos & Piroxênios", value="amuleto"),
            app_commands.Choice(name="💰 Vender Pedras Mágicas & Espólios", value="vender"),
        ]
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def loja(
        self,
        interaction: discord.Interaction,
        categoria: Optional[app_commands.Choice[str]] = None,
    ):
        jogador = await self._carregar_ficha_valida(interaction)
        if jogador is None:
            return

        aba = categoria.value if categoria else "suprimentos"
        embed = criar_embed_loja(jogador, aba, None)
        view = ViewLoja(interaction.user.id, jogador, aba_inicial=aba)
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="inventario",
        description="Veja seus itens, use consumíveis fora de luta e gerencie seus equipamentos",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def inventario(self, interaction: discord.Interaction):
        jogador = await self._carregar_ficha_valida(interaction)
        if jogador is None:
            return

        embed = criar_embed_inventario(jogador, interaction.user, aba="usar")
        view = ViewInventario(interaction.user.id, jogador, aba_inicial="usar")
        await interaction.followup.send(embed=embed, view=view)

    @app_commands.command(
        name="equipar",
        description="Abra diretamente seu arsenal para equipar ou remover Armas, Armaduras e Amuletos",
    )
    @app_commands.checks.cooldown(1, 3.0, key=lambda i: i.user.id)
    async def equipar(self, interaction: discord.Interaction):
        jogador = await self._carregar_ficha_valida(interaction)
        if jogador is None:
            return

        embed = criar_embed_inventario(jogador, interaction.user, aba="equipar")
        view = ViewInventario(interaction.user.id, jogador, aba_inicial="equipar")
        await interaction.followup.send(embed=embed, view=view)


async def setup(bot: commands.Bot):
    await bot.add_cog(Loja(bot))
