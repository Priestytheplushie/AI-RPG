import json
from dataclasses import dataclass
import ollama
from items import Fighter, SHOP_CATALOG, create_item, equip_or_store


@dataclass
class AIConfig:
    model: str = "qwen3:4b"
    think: bool = False
    narrator: bool = True
    text_speed: str = "fast"


def get_installed_models() -> list[str]:
    try:
        response = ollama.list()
        models = getattr(response, "models", None)
        if models is None and isinstance(response, dict):
            models = response.get("models", [])
        names = []
        for m in models or []:
            name = getattr(m, "model", None) or (
                m.get("model") if isinstance(m, dict) else None
            )
            if name:
                names.append(name)
        return names
    except Exception:
        return []


def ensure_ai_ready(config: AIConfig) -> tuple[bool, str]:
    installed = get_installed_models()
    if not installed:
        return (
            False,
            "Cannot reach Ollama or no models are installed.\n"
            "Make sure Ollama is running and pull a model (e.g. 'ollama pull qwen3:4b').",
        )
    if config.model not in installed:
        return (
            False,
            f"Model '{config.model}' is not installed.\n"
            f"Run 'ollama pull {config.model}' or pick an installed model in Configure AI.",
        )
    return True, ""


def _chat(config: AIConfig, messages: list[dict], schema: dict | None = None) -> str:
    kwargs = {
        "model": config.model,
        "messages": messages,
        "think": config.think,
    }
    if schema is not None:
        kwargs["format"] = schema

    try:
        res = ollama.chat(**kwargs)
    except ollama.ResponseError as err:
        if "does not support thinking" in str(err).lower():
            kwargs.pop("think", None)
            res = ollama.chat(**kwargs)
        else:
            raise

    if hasattr(res, "message"):
        return res.message.content.strip()
    return res["message"]["content"].strip()


def _parse_json(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        cleaned = "\n".join(lines[1:-1] if lines[-1].startswith("```") else lines[1:])
    return json.loads(cleaned)


def _clean_line(text: str) -> str:
    s = str(text).strip()
    if len(s) >= 2 and (
        (s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")
    ):
        s = s[1:-1].strip()
    return s


def test_connection(config: AIConfig) -> tuple[bool, str]:
    try:
        reply = _chat(
            config,
            [{"role": "user", "content": "Reply with exactly: Ready for battle."}],
        )
        return True, reply
    except Exception as exc:
        return False, str(exc)


def generate_opponent(config: AIConfig, player_name: str) -> Fighter:
    schema = {
        "type": "object",
        "properties": {
            "name": {"type": "string"},
            "title": {"type": "string"},
            "personality": {"type": "string"},
            "opening_taunt": {"type": "string"},
            "hp_points": {"type": "integer"},
            "strength_points": {"type": "integer"},
        },
        "required": [
            "name",
            "title",
            "personality",
            "opening_taunt",
            "hp_points",
            "strength_points",
        ],
    }

    prompt = (
        f"You are creating a human rival duelist for a medieval fantasy arena RPG.\n"
        f"The player's name is '{player_name}'. Let their name subtly inspire your rival's "
        f"attitude, name, or opening taunt.\n"
        f"Rules:\n"
        f"- name: A grounded human fantasy name (1-2 words, no symbols).\n"
        f"- title: A short 2-4 word epithet (e.g. 'The Coin-Pinching Mercenary').\n"
        f"- personality: 1 short sentence describing how they fight and speak.\n"
        f"- opening_taunt: 1 punchy in-character sentence reacting to '{player_name}', without wrapping quotes.\n"
        f"- hp_points + strength_points MUST equal 3 (both >= 0)."
    )

    raw = _chat(config, [{"role": "user", "content": prompt}], schema=schema)
    data = _parse_json(raw)

    hp_pts = max(0, min(3, int(data["hp_points"])))
    str_pts = 3 - hp_pts

    return Fighter(
        name=str(data["name"]).strip()[:24],
        title=str(data["title"]).strip()[:40],
        personality=str(data["personality"]).strip(),
        opening_taunt=_clean_line(data["opening_taunt"]),
        max_hp=100 + (hp_pts * 10),
        hp=100 + (hp_pts * 10),
        strength=10 + (str_pts * 2),
        coins=100,
        is_ai=True,
    )


def ai_shop_purchase(config: AIConfig, rival: Fighter) -> None:
    catalog_lines = "\n".join(
        f"- id='{item.id}' | {item.name} | {item.price} coins | {item.description}"
        for item in SHOP_CATALOG
    )

    schema = {
        "type": "object",
        "properties": {
            "item_ids": {
                "type": "array",
                "items": {"type": "string"},
            }
        },
        "required": ["item_ids"],
    }

    prompt = (
        f"You are {rival.name} ({rival.title}). Personality: {rival.personality}\n"
        f"You have {rival.coins} coins to prepare for a 1v1 duel.\n"
        f"Any unspent coins stay in your pocket to barter mid-fight.\n"
        f"Shop items:\n{catalog_lines}\n\n"
        f"Return a JSON list of item_ids you want to buy within {rival.coins} coins. "
        f"Buying 1 weapon is usually smart."
    )

    raw = _chat(config, [{"role": "user", "content": prompt}], schema=schema)
    data = _parse_json(raw)

    for item_id in data.get("item_ids", []):
        item = create_item(item_id)
        if item and rival.coins >= item.price:
            rival.coins -= item.price
            equip_or_store(rival, item)


def generate_battle_intro(config: AIConfig, player: Fighter, rival: Fighter) -> str:
    if not config.narrator:
        return f"{player.name} steps onto the arena sand to face {rival.name}, {rival.title}."

    prompt = (
        f"You are an unbiased fantasy arena narrator.\n"
        f"Write a vivid, punchy 2-sentence entrance describing {player.name} facing off against "
        f"{rival.name} ({rival.title}).\n"
        f"Keep it strictly under 45 words, present tense, no dialogue."
    )

    return _clean_line(_chat(config, [{"role": "user", "content": prompt}]))


def _state_summary(player: Fighter, rival: Fighter, history: list[str]) -> str:
    p_weapon = (
        f"{player.weapon.name} ({player.weapon.damage} dmg)"
        if player.weapon
        else "Unarmed"
    )
    r_weapon = (
        f"{rival.weapon.name} (dmg {rival.weapon.damage}, dur {rival.weapon.durability}/{rival.weapon.max_durability})"
        if rival.weapon
        else "Unarmed"
    )
    r_bag = ", ".join(i.name for i in rival.inventory) if rival.inventory else "Empty"
    recent = "\n".join(history[-8:]) if history else "Battle just started."
    return (
        f"Your stats: HP {rival.hp}/{rival.max_hp}, STR {rival.strength}, Weapon: {r_weapon}, Coins: {rival.coins}, Backpack: [{r_bag}], Goodwill toward player: {rival.goodwill}\n"
        f"Opponent ({player.name}): HP {player.hp}/{player.max_hp}, STR {player.strength}, Weapon: {p_weapon}, Coins: {player.coins}\n"
        f"Recent log:\n{recent}"
    )


def ai_reply_to_act(
    config: AIConfig,
    player: Fighter,
    rival: Fighter,
    player_msg: str,
    history: list[str],
) -> str:
    schema = {
        "type": "object",
        "properties": {
            "reply": {"type": "string"},
            "goodwill_delta": {"type": "integer"},
        },
        "required": ["reply", "goodwill_delta"],
    }

    prompt = (
        f"You are {rival.name} ({rival.title}) in a 1v1 arena swordfight. Personality: {rival.personality}\n"
        f"Never break character, never surrender, and do not invent fake mechanics.\n"
        f"{_state_summary(player, rival, history)}\n\n"
        f"{player.name} says to you: {player_msg}\n"
        f"Reply directly in 1-2 short sentences without wrapping quotes. "
        f"Also output goodwill_delta (-1 if insulted/angry, 0 if neutral, +1 if genuinely charmed/persuaded)."
    )

    raw = _chat(config, [{"role": "user", "content": prompt}], schema=schema)
    data = _parse_json(raw)
    delta = max(-1, min(1, int(data.get("goodwill_delta", 0))))
    rival.goodwill += delta
    return _clean_line(data["reply"])


def ai_generate_act(
    config: AIConfig, player: Fighter, rival: Fighter, history: list[str]
) -> str:
    prompt = (
        f"You are {rival.name} ({rival.title}) in a 1v1 duel. Personality: {rival.personality}\n"
        f"{_state_summary(player, rival, history)}\n\n"
        f"You chose to speak to {player.name} before making your move (to taunt, bluff, intimidate, or mind-game them).\n"
        f"Say 1-2 short in-character sentences directly to {player.name}. Do not use wrapping quotes."
    )
    return _clean_line(_chat(config, [{"role": "user", "content": prompt}]))


def ai_reply_to_bread(
    config: AIConfig, player: Fighter, rival: Fighter, history: list[str]
) -> str:
    prompt = (
        f"You are {rival.name} ({rival.title}). Personality: {rival.personality}\n"
        f"Mid-duel, {player.name} just tossed you a fresh loaf of Bread (+10 HP) as a peace offering.\n"
        f"Reply in character in 1 short sentence without wrapping quotes."
    )
    return _clean_line(_chat(config, [{"role": "user", "content": prompt}]))


def ai_evaluate_barter(
    config: AIConfig,
    player: Fighter,
    rival: Fighter,
    offer_text: str,
    history: list[str],
) -> dict:
    p_items = ([f"Equipped: {player.weapon.name}"] if player.weapon else []) + [
        i.name for i in player.inventory
    ]
    r_items = ([f"Equipped: {rival.weapon.name}"] if rival.weapon else []) + [
        i.name for i in rival.inventory
    ]

    schema = {
        "type": "object",
        "properties": {
            "accepted": {"type": "boolean"},
            "reply": {"type": "string"},
            "coins_from_player": {"type": "integer"},
            "coins_from_rival": {"type": "integer"},
            "player_gives_item": {"type": "string"},
            "rival_gives_item": {"type": "string"},
            "skip_rival_next_turn": {"type": "boolean"},
        },
        "required": [
            "accepted",
            "reply",
            "coins_from_player",
            "coins_from_rival",
            "player_gives_item",
            "rival_gives_item",
            "skip_rival_next_turn",
        ],
    }

    prompt = (
        f"You are {rival.name} ({rival.title}). Personality: {rival.personality}\n"
        f"Goodwill toward {player.name}: {rival.goodwill} (higher means friendlier).\n"
        f"Your HP: {rival.hp}/{rival.max_hp} | Coins: {rival.coins} | Items: {r_items or ['None']}\n"
        f"{player.name} HP: {player.hp}/{player.max_hp} | Coins: {player.coins} | Items: {p_items or ['None']}\n\n"
        f"{player.name} proposes a barter deal: {offer_text}\n"
        f"Decide whether to accept. Only trade items that actually exist in the inventories above. "
        f"Use exact item names (without 'Equipped: '), or empty string '' if no item is traded. "
        f"Write reply without wrapping quotes."
    )

    raw = _chat(config, [{"role": "user", "content": prompt}], schema=schema)
    data = _parse_json(raw)
    data["reply"] = _clean_line(data.get("reply", ""))
    return data


def ai_propose_barter(
    config: AIConfig, player: Fighter, rival: Fighter, history: list[str]
) -> dict:
    p_items = ([player.weapon.name] if player.weapon else []) + [
        i.name for i in player.inventory
    ]
    r_items = ([rival.weapon.name] if rival.weapon else []) + [
        i.name for i in rival.inventory
    ]

    schema = {
        "type": "object",
        "properties": {
            "pitch": {"type": "string"},
            "coins_offered_by_rival": {"type": "integer"},
            "coins_requested_from_player": {"type": "integer"},
            "rival_offers_item": {"type": "string"},
            "rival_wants_item": {"type": "string"},
            "ask_player_skip_turn": {"type": "boolean"},
        },
        "required": [
            "pitch",
            "coins_offered_by_rival",
            "coins_requested_from_player",
            "rival_offers_item",
            "rival_wants_item",
            "ask_player_skip_turn",
        ],
    }

    prompt = (
        f"You are {rival.name} ({rival.title}). Personality: {rival.personality}\n"
        f"You chose to barter with your Coins ({rival.coins} coins) mid-duel.\n"
        f"Your items: {r_items or ['None']}\n"
        f"{player.name}'s Coins: {player.coins} | Items: {p_items or ['None']}\n"
        f"Propose a specific, realistic trade using only items/coins that actually exist. "
        f"Use exact item names or '' if none. Write pitch without wrapping quotes."
    )

    raw = _chat(config, [{"role": "user", "content": prompt}], schema=schema)
    data = _parse_json(raw)
    data["pitch"] = _clean_line(data.get("pitch", ""))
    return data


def ai_choose_move(
    config: AIConfig,
    player: Fighter,
    rival: Fighter,
    history: list[str],
    allow_barter: bool = True,
    allow_act: bool = True,
    allow_defend: bool = True,
    defended_last_turn: bool = False,
) -> str:
    allowed = ["punch", "double_sweep"]
    if rival.weapon and rival.weapon.durability > 0:
        allowed.insert(0, "weapon_attack")
        if rival.weapon.durability >= 2:
            allowed.append("critical_strike")

    seen_items = set()
    for item in rival.inventory:
        if item.id == "whetstone" and rival.weapon is None:
            continue
        if item.id not in seen_items:
            seen_items.add(item.id)
            allowed.append(f"item:{item.id}")

    if allow_defend:
        allowed.append("defend")
    if allow_barter and rival.coins >= 10:
        allowed.append("coins")
    if allow_act:
        allowed.append("act")

    attack_choices = ["weapon_attack", "punch", "double_sweep", "critical_strike"]
    schema = {
        "type": "object",
        "properties": {
            "move": {"type": "string", "enum": allowed},
            "defend_prediction": {"type": "string", "enum": attack_choices},
        },
        "required": ["move", "defend_prediction"],
    }

    defend_warning = (
        "WARNING: You defended last turn and dealt 0 damage. Attack or use an item now!\n"
        if defended_last_turn
        else ""
    )

    prompt = (
        f"You are {rival.name} ({rival.title}) in a simultaneous 1v1 duel.\n"
        f"Personality: {rival.personality}\n"
        f"GOAL: Win by reducing {player.name}'s HP to 0. Defending deals 0 damage and CANNOT win the fight.\n"
        f"Favor attacking or using items most turns. Only pick 'defend' occasionally when you strongly predict {player.name}'s exact attack.\n"
        f"{defend_warning}"
        f"{_state_summary(player, rival, history)}\n\n"
        f"Move guide:\n"
        f"- weapon_attack: Reliable weapon strike.\n"
        f"- punch: Reliable unarmed strike using Strength.\n"
        f"- double_sweep: Chance to hit twice and trip {player.name} (skips their next turn).\n"
        f"- critical_strike: 2x weapon damage, 50% hit chance, costs 2 durability.\n"
        f"- defend: Risky block (0 dmg taken ONLY if defend_prediction matches {player.name}'s attack; deals 0 damage).\n"
        f"- item:<id>: Use an item from your backpack.\n"
        f"- coins: Propose a trade.\n"
        f"- act: Speak/taunt/bluff before taking your combat move.\n"
        f"Pick one move from {allowed}. Set defend_prediction to which attack you expect {player.name} to use."
    )

    raw = _chat(config, [{"role": "user", "content": prompt}], schema=schema)
    data = _parse_json(raw)
    move = str(data.get("move", "punch"))
    if move not in allowed:
        move = "weapon_attack" if "weapon_attack" in allowed else "punch"

    if move == "defend":
        pred = str(data.get("defend_prediction", "weapon_attack"))
        if pred not in attack_choices:
            pred = "weapon_attack" if player.weapon else "punch"
        return f"defend:{pred}"

    return move


def generate_victory_narration(
    config: AIConfig, player: Fighter, rival: Fighter, winner_name: str
) -> str:
    if not config.narrator:
        return f"{winner_name} stands victorious in the arena!"

    prompt = (
        f"You are an unbiased fantasy arena narrator.\n"
        f"The duel between {player.name} and {rival.name} just ended. {winner_name} won!\n"
        f"Write 2 punchy sentences describing the final moment and outcome. Under 45 words."
    )
    return _clean_line(_chat(config, [{"role": "user", "content": prompt}]))
