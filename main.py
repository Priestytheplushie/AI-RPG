import random
import time
from rich.table import Table
from ui import console, clear_screen, typewriter, pause
from items import Fighter, SHOP_CATALOG, create_item, equip_or_store
from ai import (
    AIConfig,
    get_installed_models,
    ensure_ai_ready,
    test_connection,
    generate_opponent,
    ai_shop_purchase,
    generate_battle_intro,
    ai_reply_to_act,
    ai_generate_act,
    ai_reply_to_bread,
    ai_evaluate_barter,
    ai_propose_barter,
    ai_choose_move,
    generate_victory_narration,
)

ATTACK_LABELS = {
    "weapon_attack": "Weapon Attack",
    "punch": "Punch",
    "double_sweep": "Double-Sweep",
    "critical_strike": "Critical Strike",
}


def configure_ai(config: AIConfig):
    while True:
        clear_screen()
        console.print("[bold cyan]--- Configure AI ---[/]\n")
        console.print(
            f"1. Model:         [yellow]{config.model:<15}[/] [dim](Local Ollama model for rival & narrator)[/]"
        )
        console.print(
            f"2. Thinking Mode: [yellow]{('ON' if config.think else 'OFF'):<15}[/] [dim](ON = deeper tactics, slower; OFF = fast)[/]"
        )
        console.print(
            f"3. Narrator:      [yellow]{('ON' if config.narrator else 'OFF'):<15}[/] [dim](AI narration for battle intro & finale)[/]"
        )
        console.print(
            f"4. Text Speed:    [yellow]{config.text_speed:<15}[/] [dim](slow / normal / fast / fastest)[/]"
        )
        console.print(
            "5. Test Connection                [dim](Verify Ollama responds)[/]"
        )
        console.print("6. Back\n")

        choice = console.input("[yellow]> [/]").strip()

        if choice == "1":
            installed = get_installed_models()
            console.print()
            if installed:
                console.print("[dim]Installed Ollama models:[/]")
                for idx, name in enumerate(installed, 1):
                    console.print(f"  {idx}. {name}")
                raw = console.input("\nPick number or type model name: ").strip()
                if raw.isdigit() and 1 <= int(raw) <= len(installed):
                    config.model = installed[int(raw) - 1]
                elif raw:
                    config.model = raw
            else:
                console.print("[red]Could not list models (is Ollama running?).[/]")
                raw = console.input(
                    "Type model name manually (or Enter to cancel): "
                ).strip()
                if raw:
                    config.model = raw

        elif choice == "2":
            config.think = not config.think

        elif choice == "3":
            config.narrator = not config.narrator

        elif choice == "4":
            speeds = ["slow", "normal", "fast", "fastest"]
            config.text_speed = speeds[
                (speeds.index(config.text_speed) + 1) % len(speeds)
            ]

        elif choice == "5":
            with console.status(f"Pinging {config.model}..."):
                ok, msg = test_connection(config)
            if ok:
                console.print(f"[green]Connected![/] Reply: {msg}")
            else:
                console.print(f"[red]Failed:[/] {msg}")
            pause()

        elif choice == "6":
            return


def allocate_stats(player: Fighter):
    points = 3
    while points > 0:
        clear_screen()
        console.print("[bold cyan]--- Fighter Stats ---[/]\n")
        console.print(f"Name:     [green]{player.name}[/]")
        console.print(f"Max HP:   [white]{player.max_hp}[/]")
        console.print(f"Strength: [white]{player.strength}[/]")
        console.print(f"\nBonus Points Remaining: [yellow]{points}[/]\n")
        console.print("1. +10 Max HP")
        console.print("2. +2 Strength (boosts Punch & Double-Sweep)")

        choice = console.input("\n[yellow]> [/]").strip()
        if choice == "1":
            player.max_hp += 10
            player.hp = player.max_hp
            points -= 1
        elif choice == "2":
            player.strength += 2
            points -= 1


def run_shop(player: Fighter) -> bool:
    history = []

    while True:
        clear_screen()
        console.print("[bold cyan]Item Shop[/]")
        console.print(f"Coins left: [yellow]{player.coins}[/]\n")

        table = Table(show_header=True, header_style="bold magenta")
        table.add_column("#", width=3, justify="right")
        table.add_column("Item", style="green", width=16)
        table.add_column("Cost", style="yellow", width=6, justify="right")
        table.add_column("Details", style="white")

        for idx, item in enumerate(SHOP_CATALOG, 1):
            table.add_row(str(idx), item.name, f"{item.price}g", item.description)

        console.print(table)

        weapon_text = player.weapon.name if player.weapon else "None (Fists)"
        bag_text = (
            ", ".join(i.name for i in player.inventory) if player.inventory else "Empty"
        )
        console.print(f"\nEquipped Weapon: [cyan]{weapon_text}[/]")
        console.print(f"Backpack:        [dim]{bag_text}[/]")
        console.print("\n[bold]Buy Items:[/]")
        console.print(
            f"[1-{len(SHOP_CATALOG)}] Buy Item  [U] Undo Last  [D] Done  [Q] Quit"
        )

        choice = console.input("\n[yellow]> [/]").strip().lower()

        if choice == "q":
            return False
        if choice == "d":
            return True
        if choice == "u":
            if history:
                last_item = history.pop()
                if player.weapon is last_item:
                    player.weapon = None
                    for idx, inv_item in enumerate(player.inventory):
                        if inv_item.kind == "weapon":
                            player.weapon = player.inventory.pop(idx)
                            break
                elif last_item in player.inventory:
                    player.inventory.remove(last_item)
                player.coins += last_item.price
            continue

        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(SHOP_CATALOG):
                template = SHOP_CATALOG[idx]
                if player.coins >= template.price:
                    bought = create_item(template.id)
                    player.coins -= bought.price
                    equip_or_store(player, bought)
                    history.append(bought)
                else:
                    console.print("[red]Not enough coins![/]")
                    pause()


def _status_text(fighter: Fighter) -> str:
    tags = []
    if fighter.splinter_turns > 0:
        tags.append(f"Splinter({fighter.splinter_turns})")
    if fighter.bleed_turns > 0:
        tags.append(f"Bleed({fighter.bleed_turns})")
    if fighter.bread_turns > 0:
        tags.append(f"Bread({fighter.bread_turns})")
    if fighter.stunned_turns > 0:
        tags.append(f"Stunned({fighter.stunned_turns})")
    return ", ".join(tags)


def render_battle_hud(player: Fighter, rival: Fighter, turn: int):
    p_wep = (
        f"{player.weapon.name} ({player.weapon.damage} dmg, {player.weapon.durability}/{player.weapon.max_durability})"
        if player.weapon
        else "Unarmed"
    )
    if rival.weapon_revealed:
        r_wep = (
            f"{rival.weapon.name} ({rival.weapon.damage} dmg, {rival.weapon.durability}/{rival.weapon.max_durability})"
            if rival.weapon
            else "Unarmed"
        )
    else:
        r_wep = "???"

    console.print("[cyan]----------------------------------------[/]")
    console.print(f"[bold magenta]Turn {turn}[/]")
    p_line = f"[green]{player.name}:[/] {player.hp}/{player.max_hp} HP | STR {player.strength} | {p_wep} | Coins: {player.coins}"
    r_line = f"[red]{rival.name}:[/] {rival.hp}/{rival.max_hp} HP | STR {rival.strength} | {r_wep}"
    console.print(p_line)
    console.print(r_line)
    p_st = _status_text(player)
    r_st = _status_text(rival)
    if p_st or r_st:
        if p_st:
            console.print(f"[dim]{player.name} Status: {p_st}[/]")
        if r_st:
            console.print(f"[dim]{rival.name} Status: {r_st}[/]")
    console.print("[cyan]----------------------------------------[/]\n")


def tick_statuses(fighter: Fighter) -> list[tuple[str, str]]:
    events = []
    if fighter.splinter_turns > 0:
        fighter.hp = max(0, fighter.hp - 5)
        fighter.splinter_turns -= 1
        events.append((f"{fighter.name} takes 5 damage from splinters.", "yellow"))
    if fighter.bleed_turns > 0:
        fighter.hp = max(0, fighter.hp - 6)
        fighter.bleed_turns -= 1
        events.append((f"{fighter.name} bleeds for 6 damage.", "red"))
    if fighter.bread_turns > 0 and fighter.hp > 0:
        healed = min(8, fighter.max_hp - fighter.hp)
        fighter.hp += healed
        fighter.bread_turns -= 1
        events.append((f"{fighter.name} recovers {healed} HP from Bread.", "green"))
    if fighter.act_cooldown > 0:
        fighter.act_cooldown -= 1
    return events


def _take_item_by_name(fighter: Fighter, item_name: str):
    target = item_name.strip().lower()
    if not target:
        return None
    for idx, item in enumerate(fighter.inventory):
        if item.name.lower() == target:
            return fighter.inventory.pop(idx)
    if fighter.weapon and fighter.weapon.name.lower() == target:
        wep = fighter.weapon
        fighter.weapon = None
        return wep
    return None


def _has_item_named(fighter: Fighter, item_name: str) -> bool:
    target = item_name.strip().lower()
    if not target:
        return False
    if fighter.weapon and fighter.weapon.name.lower() == target:
        return True
    return any(i.name.lower() == target for i in fighter.inventory)


def _give_item(fighter: Fighter, item):
    if item.kind == "weapon":
        equip_or_store(fighter, item)
    else:
        fighter.inventory.append(item)


def handle_player_coins_barter(
    config: AIConfig, player: Fighter, rival: Fighter, history: list[str]
) -> str:
    console.print(f"\n[yellow]Coins: {player.coins}[/]")
    known_wep = (
        rival.weapon.name
        if (rival.weapon and rival.weapon_revealed)
        else "Unknown weapon"
    )
    console.print(
        f"[dim]{rival.name} has {known_wep} and {len(rival.inventory)} item(s) in bag.[/]"
    )
    offer = console.input("Your barter offer (or Enter to cancel): ").strip()
    if not offer:
        return ""

    with console.status(f"[dim]{rival.name} considers the offer...[/]"):
        result = ai_evaluate_barter(config, player, rival, offer, history)

    console.print(f"\n[bold red]{rival.name}:[/] {result['reply']}")

    if not result.get("accepted"):
        return f"{player.name} offered a trade, but {rival.name} turned it down."

    c_from_p = max(0, int(result.get("coins_from_player", 0)))
    c_from_r = max(0, int(result.get("coins_from_rival", 0)))
    p_item_name = str(result.get("player_gives_item", "")).strip()
    r_item_name = str(result.get("rival_gives_item", "")).strip()

    if c_from_p > player.coins or c_from_r > rival.coins:
        console.print("[red]The deal falls apart — not enough coins.[/]")
        return "A barter deal fell apart over missing coins."
    if p_item_name and not _has_item_named(player, p_item_name):
        console.print(f"[red]The deal falls apart — you don't have {p_item_name}.[/]")
        return "A barter deal fell apart over a missing item."
    if r_item_name and not _has_item_named(rival, r_item_name):
        console.print(
            f"[red]The deal falls apart — {rival.name} doesn't have {r_item_name}.[/]"
        )
        return "A barter deal fell apart over a missing item."

    player.coins = player.coins - c_from_p + c_from_r
    rival.coins = rival.coins - c_from_r + c_from_p

    if p_item_name:
        item = _take_item_by_name(player, p_item_name)
        if item:
            _give_item(rival, item)
    if r_item_name:
        item = _take_item_by_name(rival, r_item_name)
        if item:
            _give_item(player, item)
            rival.weapon_revealed = True

    if result.get("skip_rival_next_turn"):
        rival.stunned_turns += 1

    console.print("[green]Deal struck![/]")
    return f"{player.name} and {rival.name} struck a barter deal."


def handle_ai_coins_barter(
    config: AIConfig, player: Fighter, rival: Fighter, history: list[str]
) -> str:
    offer = ai_propose_barter(config, player, rival, history)
    console.print(f"\n[bold red]{rival.name}:[/] {offer['pitch']}")

    c_r = max(0, int(offer.get("coins_offered_by_rival", 0)))
    c_p = max(0, int(offer.get("coins_requested_from_player", 0)))
    r_item = str(offer.get("rival_offers_item", "")).strip()
    p_item = str(offer.get("rival_wants_item", "")).strip()
    skip_p = bool(offer.get("ask_player_skip_turn", False))

    console.print(
        f"[yellow]Terms:[/] {rival.name} offers {c_r} coins"
        + (f" + {r_item}" if r_item else "")
        + f" for your {c_p} coins"
        + (f" + {p_item}" if p_item else "")
        + (" + skip your next turn" if skip_p else "")
    )
    ans = console.input("Accept? [Y/N]: ").strip().lower()
    if ans != "y":
        return f"{rival.name} offered a trade, and {player.name} refused."

    if c_r > rival.coins or c_p > player.coins:
        console.print("[red]Deal impossible — not enough coins.[/]")
        return "A barter deal failed due to lack of coins."
    if r_item and not _has_item_named(rival, r_item):
        console.print(f"[red]Deal impossible — {rival.name} lacks {r_item}.[/]")
        return "A barter deal failed due to missing items."
    if p_item and not _has_item_named(player, p_item):
        console.print(f"[red]Deal impossible — you lack {p_item}.[/]")
        return "A barter deal failed due to missing items."

    rival.coins = rival.coins - c_r + c_p
    player.coins = player.coins - c_p + c_r

    if r_item:
        item = _take_item_by_name(rival, r_item)
        if item:
            _give_item(player, item)
            rival.weapon_revealed = True
    if p_item:
        item = _take_item_by_name(player, p_item)
        if item:
            _give_item(rival, item)
    if skip_p:
        player.stunned_turns += 1

    console.print("[green]Deal accepted![/]")
    return f"{player.name} accepted {rival.name}'s barter offer."


def use_instant_item(
    config: AIConfig,
    user: Fighter,
    target: Fighter,
    item,
    history: list[str],
    bread_mode: str = "eat",
) -> tuple[list[tuple[str, str]], int, bool]:
    events = []
    bonus_actions = 0
    ends_turn = False

    if item.kind == "weapon":
        equip_or_store(user, item)
        if user.is_ai:
            user.weapon_revealed = True
        events.append((f"{user.name} equips {item.name}.", "cyan"))
        return events, bonus_actions, ends_turn

    if item.id == "healing_potion":
        healed = min(25, user.max_hp - user.hp)
        user.hp += healed
        user.inventory.append(create_item("empty_bottle"))
        events.append(
            (f"{user.name} drinks a Healing Potion and recovers {healed} HP.", "green")
        )

    elif item.id == "stamina_potion":
        bonus_actions += 1
        user.inventory.append(create_item("empty_bottle"))
        events.append(
            (
                f"{user.name} drinks a Stamina Potion and surges with energy (+1 Action)!",
                "cyan",
            )
        )

    elif item.id == "empty_bottle":
        target.hp = max(0, target.hp - 7)
        events.append(
            (
                f"{user.name} hurls an Empty Bottle at {target.name} for 7 damage!",
                "yellow",
            )
        )

    elif item.id == "rope":
        skip = 1 if target.weapon else 2
        target.stunned_turns += skip
        events.append(
            (
                f"{user.name} binds {target.name} with Rope (skips {skip} turn{'s' if skip > 1 else ''})!",
                "yellow",
            )
        )

    elif item.id == "bread":
        if bread_mode == "gift":
            healed = min(10, target.max_hp - target.hp)
            target.hp += healed
            target.goodwill += 2
            events.append(
                (f"{user.name} tosses Bread to {target.name} (+{healed} HP).", "green")
            )
            if target.is_ai:
                with console.status(f"[dim]{target.name} catches the Bread...[/]"):
                    reply = ai_reply_to_bread(config, user, target, history)
                console.print(f"[bold red]{target.name}:[/] {reply}")
        else:
            user.bread_turns = 3
            events.append((f"{user.name} eats Bread (8 HP/turn for 3 turns).", "green"))

    elif item.id == "item_sack":
        pool = [i.id for i in SHOP_CATALOG if i.id != "item_sack"]
        gained = []
        for _ in range(3):
            new_item = create_item(random.choice(pool))
            _give_item(user, new_item)
            gained.append(new_item.name)
        events.append(
            (
                f"{user.name} opens an Item Sack and pulls out: {', '.join(gained)}!",
                "cyan",
            )
        )

    elif item.id == "whetstone":
        if user.weapon:
            user.weapon.durability = user.weapon.max_durability
            user.weapon.damage += 5
            if user.is_ai:
                user.weapon_revealed = True
            events.append(
                (
                    f"{user.name} sharpens {user.weapon.name} (durability restored, +5 dmg)!",
                    "cyan",
                )
            )
        else:
            events.append((f"{user.name} fumbles a Whetstone with empty hands.", "dim"))
        ends_turn = True

    return events, bonus_actions, ends_turn


def resolve_attack(
    attacker: Fighter,
    defender: Fighter,
    attack_key: str,
    defender_prediction: str | None,
) -> list[tuple[str, str]]:
    events = []

    if attacker.is_ai and attack_key in ("weapon_attack", "critical_strike"):
        attacker.weapon_revealed = True
    if attacker.is_ai and attack_key == "double_sweep" and attacker.weapon:
        attacker.weapon_revealed = True

    if defender_prediction == attack_key:
        events.append(
            (
                f"{defender.name} reads {attacker.name}'s {ATTACK_LABELS[attack_key]} and parries it completely (0 damage)!",
                "bold yellow",
            )
        )
        return events

    hit_color = "red" if attacker.is_ai else "green"

    if attack_key == "punch":
        dmg = attacker.strength
        defender.hp = max(0, defender.hp - dmg)
        events.append(
            (f"{attacker.name} punches {defender.name} for {dmg} damage.", hit_color)
        )

    elif attack_key == "weapon_attack":
        wep = attacker.weapon
        if not wep or wep.durability <= 0:
            dmg = attacker.strength
            defender.hp = max(0, defender.hp - dmg)
            events.append(
                (f"{attacker.name} strikes unarmed for {dmg} damage.", hit_color)
            )
            return events

        dmg = wep.damage
        if wep.id == "iron_sword" and attacker.hp < (attacker.max_hp * 0.25):
            dmg = int(dmg * 1.5)

        if wep.id == "iron_axe":
            wep.durability = max(0, wep.durability - 1)
            if random.random() <= 0.60:
                defender.hp = max(0, defender.hp - dmg)
                defender.bleed_turns = 3
                events.append(
                    (
                        f"{attacker.name} cleaves {defender.name} with {wep.name} for {dmg} damage, inflicting Bleed!",
                        hit_color,
                    )
                )
            else:
                events.append(
                    (
                        f"{attacker.name} swings {wep.name} at {defender.name} — and misses!",
                        "dim",
                    )
                )
        else:
            wep.durability = max(0, wep.durability - 1)
            defender.hp = max(0, defender.hp - dmg)
            msg = f"{attacker.name} strikes {defender.name} with {wep.name} for {dmg} damage."
            if wep.id == "wooden_sword" and random.random() <= 0.30:
                wep.durability = max(0, wep.durability - 1)
                defender.splinter_turns = 2
                msg += " Splinters embed in the wound!"
            events.append((msg, hit_color))

        if wep.durability <= 0:
            events.append((f"{attacker.name}'s {wep.name} shatters!", "bold yellow"))
            attacker.weapon = None

    elif attack_key == "double_sweep":
        base = attacker.weapon.damage if attacker.weapon else attacker.strength
        hit_dmg = max(6, base // 2)
        if attacker.weapon:
            attacker.weapon.durability = max(0, attacker.weapon.durability - 1)
        defender.hp = max(0, defender.hp - hit_dmg)

        if random.random() <= 0.45 and defender.hp > 0:
            defender.hp = max(0, defender.hp - hit_dmg)
            defender.stunned_turns += 1
            events.append(
                (
                    f"{attacker.name} lands Double-Sweep twice on {defender.name} for {hit_dmg * 2} total damage and trips them!",
                    hit_color,
                )
            )
        else:
            events.append(
                (
                    f"{attacker.name} catches {defender.name} with a single sweep for {hit_dmg} damage.",
                    hit_color,
                )
            )

        if attacker.weapon and attacker.weapon.durability <= 0:
            events.append(
                (f"{attacker.name}'s {attacker.weapon.name} shatters!", "bold yellow")
            )
            attacker.weapon = None

    elif attack_key == "critical_strike":
        wep = attacker.weapon
        if not wep or wep.durability <= 0:
            events.append(
                (f"{attacker.name} swings wildly without a weapon and misses!", "dim")
            )
            return events

        wep.durability = max(0, wep.durability - 2)
        if random.random() <= 0.50:
            dmg = wep.damage * 2
            defender.hp = max(0, defender.hp - dmg)
            events.append(
                (
                    f"{attacker.name} lands a devastating Critical Strike with {wep.name} for {dmg} damage!",
                    f"bold {hit_color}",
                )
            )
        else:
            events.append(
                (
                    f"{attacker.name} winds up a Critical Strike with {wep.name} — and misses!",
                    "dim",
                )
            )

        if wep.durability <= 0:
            events.append((f"{attacker.name}'s {wep.name} shatters!", "bold yellow"))
            attacker.weapon = None

    return events


def pick_player_fight(player: Fighter) -> tuple[str | None, bool]:
    while True:
        console.print("\n[yellow]Choose Attack:[/]")
        if player.weapon and player.weapon.durability > 0:
            console.print(
                f"1. Weapon Attack ({player.weapon.name}: {player.weapon.damage} dmg)"
                + (" [red][Ends Turn][/]" if player.weapon.id == "iron_axe" else "")
            )
        else:
            console.print("[dim]1. Weapon Attack (No weapon equipped)[/]")

        console.print(f"2. Punch ({player.strength} dmg, 100% hit, 0 dur)")

        ds_base = player.weapon.damage if player.weapon else player.strength
        console.print(
            f"3. Double-Sweep ({max(6, ds_base // 2)} dmg, 45% double-hit & Trip)"
        )

        if player.weapon and player.weapon.durability >= 2:
            console.print(
                f"4. Critical Strike ({player.weapon.damage * 2} dmg, 50% hit, 2 dur)"
            )
        else:
            console.print("[dim]4. Critical Strike (Needs weapon with >= 2 dur)[/]")
        console.print("0. Back")

        sub = console.input("[yellow]> [/]").strip()
        if sub == "0":
            return None, False
        if sub == "1" and player.weapon and player.weapon.durability > 0:
            ends_turn = player.weapon.id == "iron_axe"
            return "weapon_attack", ends_turn
        if sub == "2":
            return "punch", False
        if sub == "3":
            return "double_sweep", False
        if sub == "4" and player.weapon and player.weapon.durability >= 2:
            return "critical_strike", False


def pick_player_defend() -> str | None:
    console.print("\n[yellow]Predict Rival's Attack:[/]")
    console.print("1. Weapon Attack")
    console.print("2. Punch")
    console.print("3. Double-Sweep")
    console.print("4. Critical Strike")
    console.print("0. Back")

    sub = console.input("[yellow]> [/]").strip()
    mapping = {
        "1": "weapon_attack",
        "2": "punch",
        "3": "double_sweep",
        "4": "critical_strike",
    }
    return mapping.get(sub)


def play_battle(config: AIConfig, player: Fighter, rival: Fighter):
    history = []
    turn = 1
    ai_consecutive_defends = 0

    while player.hp > 0 and rival.hp > 0:
        clear_screen()
        render_battle_hud(player, rival, turn)

        start_events = tick_statuses(player) + tick_statuses(rival)
        for text, style in start_events:
            console.print(f"[{style}]{text}[/]")
            history.append(text)
        if start_events:
            console.print()

        if player.hp <= 0 or rival.hp <= 0:
            break

        player_attacks = []
        player_prediction = None
        player_immediate_events = []

        if player.stunned_turns > 0:
            player.stunned_turns -= 1
            msg = f"{player.name} is stunned and can't act this turn!"
            console.print(f"[yellow]{msg}[/]\n")
            history.append(msg)
            pause()
        else:
            actions_left = 1
            while actions_left > 0 and player.hp > 0 and rival.hp > 0:
                if actions_left > 1:
                    console.print(f"[cyan]Actions left: {actions_left}[/]")
                console.print("[yellow]What will you do?[/]")
                console.print("1. Fight")
                console.print("2. Defend")
                console.print("3. Item / Coins")
                if player.act_cooldown == 0:
                    console.print("4. Act")
                else:
                    console.print(f"[dim]4. Act (Cooldown: {player.act_cooldown})[/]")

                choice = console.input("\n[yellow]> [/]").strip()

                if choice == "1":
                    atk, ends_turn = pick_player_fight(player)
                    if atk:
                        player_attacks.append(atk)
                        actions_left = 0 if ends_turn else actions_left - 1

                elif choice == "2":
                    pred = pick_player_defend()
                    if pred:
                        player_prediction = pred
                        actions_left -= 1

                elif choice == "3":
                    console.print("\n[yellow]Inventory:[/]")
                    for idx, it in enumerate(player.inventory, 1):
                        console.print(f"{idx}. {it.name} [dim]- {it.description}[/]")
                    coin_idx = len(player.inventory) + 1
                    if player.coins > 0:
                        console.print(
                            f"{coin_idx}. Coins ({player.coins}g) [dim]- Barter mid-fight[/]"
                        )
                    console.print("0. Back")

                    pick = console.input("[yellow]> [/]").strip()
                    if pick == "0":
                        continue
                    if pick.isdigit():
                        num = int(pick)
                        if player.coins > 0 and num == coin_idx:
                            barter_log = handle_player_coins_barter(
                                config, player, rival, history
                            )
                            if barter_log:
                                player_immediate_events.append((barter_log, "cyan"))
                                history.append(barter_log)
                                actions_left -= 1
                        elif 1 <= num <= len(player.inventory):
                            chosen_item = player.inventory[num - 1]
                            if chosen_item.id == "whetstone" and not player.weapon:
                                console.print(
                                    "[red]You have no weapon equipped to sharpen![/]"
                                )
                                continue
                            bread_mode = "eat"
                            if chosen_item.id == "bread":
                                console.print(
                                    "1. Eat Bread (+8 HP/turn x3)  2. Gift to Rival (+10 HP & Persuade)"
                                )
                                b_pick = console.input("[yellow]> [/]").strip()
                                bread_mode = "gift" if b_pick == "2" else "eat"
                            player.inventory.pop(num - 1)
                            evs, bonus, ends_turn = use_instant_item(
                                config,
                                player,
                                rival,
                                chosen_item,
                                history,
                                bread_mode=bread_mode,
                            )
                            for text, style in evs:
                                console.print(f"[{style}]{text}[/]")
                                player_immediate_events.append((text, style))
                                history.append(text)
                            actions_left += bonus
                            if chosen_item.id != "stamina_potion":
                                actions_left = 0 if ends_turn else actions_left - 1

                elif choice == "4" and player.act_cooldown == 0:
                    player_msg = console.input(
                        f"\n[bold green]{player.name}:[/] "
                    ).strip()
                    if player_msg:
                        with console.status(f"[dim]{rival.name} reacts...[/]"):
                            reply = ai_reply_to_act(
                                config, player, rival, player_msg, history
                            )
                        player.act_cooldown = 2
                        history.append(f"{player.name}: {player_msg}")
                        history.append(f"{rival.name}: {reply}")
                        console.print(f"[bold red]{rival.name}:[/] {reply}\n")

        if player.hp <= 0 or rival.hp <= 0:
            break

        ai_attacks = []
        ai_prediction = None
        ai_events = []

        if rival.stunned_turns > 0:
            rival.stunned_turns -= 1
            ai_consecutive_defends = 0
            ai_events.append((f"{rival.name} is stunned and can't move!", "yellow"))
        else:
            ai_actions = 1
            used_barter = False
            while ai_actions > 0 and rival.hp > 0 and player.hp > 0:
                try:
                    with console.status(f"[dim]{rival.name} is making a move...[/]"):
                        move = ai_choose_move(
                            config,
                            player,
                            rival,
                            history,
                            allow_barter=not used_barter,
                            allow_act=(rival.act_cooldown == 0),
                            allow_defend=(
                                ai_consecutive_defends < 2 and ai_prediction is None
                            ),
                            defended_last_turn=(ai_consecutive_defends > 0),
                        )
                except Exception as err:
                    console.print(f"[bold red]AI Error during turn:[/] {err}")
                    pause()
                    return

                if move == "act":
                    rival.act_cooldown = 2
                    try:
                        with console.status(f"[dim]{rival.name} speaks...[/]"):
                            line = ai_generate_act(config, player, rival, history)
                    except Exception as err:
                        console.print(f"[bold red]AI Error during Act:[/] {err}")
                        pause()
                        return
                    console.print(f"\n[bold red]{rival.name}:[/] {line}")
                    resp = console.input(f"[bold green]{player.name}:[/] ").strip()
                    history.append(f"{rival.name}: {line}")
                    if resp:
                        history.append(f"{player.name}: {resp}")
                    continue

                if move in (
                    "weapon_attack",
                    "punch",
                    "double_sweep",
                    "critical_strike",
                ):
                    ends_turn = (
                        move == "weapon_attack"
                        and rival.weapon
                        and rival.weapon.id == "iron_axe"
                    )
                    ai_attacks.append(move)
                    ai_actions = 0 if ends_turn else ai_actions - 1

                elif move.startswith("defend:"):
                    ai_prediction = move.split(":", 1)[1]
                    ai_actions -= 1

                elif move == "coins":
                    used_barter = True
                    barter_ev = handle_ai_coins_barter(config, player, rival, history)
                    ai_events.append((barter_ev, "cyan"))
                    ai_actions -= 1

                elif move.startswith("item:"):
                    item_id = move.split(":", 1)[1]
                    idx = next(
                        (i for i, it in enumerate(rival.inventory) if it.id == item_id),
                        None,
                    )
                    if idx is not None:
                        it = rival.inventory.pop(idx)
                        evs, bonus, ends_turn = use_instant_item(
                            config, rival, player, it, history
                        )
                        ai_events.extend(evs)
                        ai_actions += bonus
                        if it.id != "stamina_potion":
                            ai_actions = 0 if ends_turn else ai_actions - 1
                    else:
                        ai_actions -= 1

            if ai_prediction and not ai_attacks:
                ai_consecutive_defends += 1
            else:
                ai_consecutive_defends = 0

        console.print()
        turn_lines = []

        for text, style in ai_events:
            turn_lines.append((text, style))

        for atk in player_attacks:
            if player.hp <= 0 or rival.hp <= 0:
                break
            turn_lines.extend(resolve_attack(player, rival, atk, ai_prediction))

        for atk in ai_attacks:
            if player.hp <= 0 or rival.hp <= 0:
                break
            turn_lines.extend(resolve_attack(rival, player, atk, player_prediction))

        if player_prediction and not ai_attacks:
            turn_lines.append(
                (
                    f"{player.name} braces for a {ATTACK_LABELS[player_prediction]}, but {rival.name} doesn't attack.",
                    "dim",
                )
            )
        if ai_prediction and not player_attacks:
            turn_lines.append(
                (
                    f"{rival.name} raises a guard, expecting an attack that never came.",
                    "dim",
                )
            )

        for text, style in turn_lines:
            console.print(f"[{style}]{text}[/]")
            history.append(text)
            time.sleep(0.2)

        for text, _ in player_immediate_events:
            if text not in history:
                history.append(text)

        turn += 1
        pause()

    clear_screen()
    winner = (
        player.name
        if rival.hp <= 0 and player.hp > 0
        else (rival.name if player.hp <= 0 and rival.hp > 0 else "No one (Double KO)")
    )
    render_battle_hud(player, rival, turn)
    console.print(f"\n[bold yellow]WINNER: {winner}![/]\n")
    try:
        with console.status("[dim]Generating finale...[/]"):
            finale = generate_victory_narration(config, player, rival, winner)
        typewriter(finale, speed=config.text_speed, style="italic white")
    except Exception as err:
        console.print(f"[red]Finale narrator error: {err}[/]")
    pause("Press Enter to return to Main Menu...")


def play_intro_flow(config: AIConfig):
    ready, err_msg = ensure_ai_ready(config)
    if not ready:
        clear_screen()
        console.print(f"[bold red]AI Not Ready[/]\n\n[red]{err_msg}[/]")
        pause()
        return

    clear_screen()
    console.print("[bold yellow]Welcome to the AI Arena![/]\n")

    while True:
        name = console.input("Enter your name: ").strip()
        if 1 <= len(name) <= 16:
            break
        console.print("[red]Please enter between 1 and 16 characters.[/]\n")

    player = Fighter(name=name)

    clear_screen()
    try:
        with console.status("[cyan]Generating AI Opponent...[/]"):
            rival = generate_opponent(config, player.name)
    except Exception as err:
        console.print(f"[bold red]Failed to generate opponent:[/] {err}")
        pause()
        return

    allocate_stats(player)

    if not run_shop(player):
        return

    clear_screen()
    try:
        with console.status(
            f"[cyan]{rival.name} is gearing up & setting the stage...[/]"
        ):
            ai_shop_purchase(config, rival)
            intro_text = generate_battle_intro(config, player, rival)
    except Exception as err:
        console.print(f"[bold red]AI failed during battle setup:[/] {err}")
        pause()
        return

    clear_screen()
    console.print(
        f"[bold green]{player.name}[/] vs [bold red]{rival.name}[/] [dim]({rival.title})[/]\n"
    )
    typewriter(intro_text, speed=config.text_speed, style="italic white")
    console.print()
    console.print(f"[bold red]{rival.name}:[/] {rival.opening_taunt}")
    pause("Press Enter to begin the duel!")

    play_battle(config, player, rival)


def main_menu():
    config = AIConfig()
    installed = get_installed_models()
    if installed and config.model not in installed:
        config.model = installed[0]

    while True:
        clear_screen()
        console.print("[bold cyan]AI RPG[/]")
        console.print("[dim]A proof of concept[/]\n")
        console.print("1. - Play Game -")
        console.print("2. - Configure AI -")
        console.print("3. - Quit -\n")

        choice = console.input("[yellow]> [/]").strip()
        if choice == "1":
            play_intro_flow(config)
        elif choice == "2":
            configure_ai(config)
        elif choice == "3":
            clear_screen()
            break


if __name__ == "__main__":
    main_menu()
