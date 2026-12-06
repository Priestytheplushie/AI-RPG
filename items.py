from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Item:
    id: str
    name: str
    price: int
    kind: str
    description: str
    damage: int = 0
    durability: int = 0
    max_durability: int = 0


@dataclass
class Fighter:
    name: str
    max_hp: int = 100
    hp: int = 100
    strength: int = 10
    coins: int = 100
    weapon: Optional[Item] = None
    inventory: list[Item] = field(default_factory=list)
    title: str = ""
    personality: str = ""
    opening_taunt: str = ""
    is_ai: bool = False
    splinter_turns: int = 0
    bleed_turns: int = 0
    bread_turns: int = 0
    stunned_turns: int = 0
    goodwill: int = 0
    act_cooldown: int = 0
    weapon_revealed: bool = False


SHOP_CATALOG = [
    Item(
        id="wooden_sword",
        name="Wooden Sword",
        price=15,
        kind="weapon",
        damage=14,
        durability=15,
        max_durability=15,
        description="14 dmg. 30% chance to Splinter (costs 1 extra dur, 5 dmg/turn x2).",
    ),
    Item(
        id="iron_sword",
        name="Iron Sword",
        price=45,
        kind="weapon",
        damage=30,
        durability=50,
        max_durability=50,
        description="30 dmg. Deals 1.5x (45 dmg) when HP is below 25%.",
    ),
    Item(
        id="iron_axe",
        name="Iron Axe",
        price=50,
        kind="weapon",
        damage=40,
        durability=50,
        max_durability=50,
        description="40 dmg, 60% accuracy, 100% Bleed (6 dmg/turn x3). Ends turn.",
    ),
    Item(
        id="healing_potion",
        name="Healing Potion",
        price=20,
        kind="consumable",
        description="Restores 25 HP instantly. Leaves an Empty Bottle.",
    ),
    Item(
        id="stamina_potion",
        name="Stamina Potion",
        price=25,
        kind="consumable",
        description="+1 Action this turn (free to drink). Leaves an Empty Bottle.",
    ),
    Item(
        id="empty_bottle",
        name="Empty Bottle",
        price=5,
        kind="consumable",
        description="Throw for 7 damage (100% hit), shatters on use.",
    ),
    Item(
        id="rope",
        name="Rope",
        price=20,
        kind="consumable",
        description="Tie enemy to skip 1 turn (if armed) or 2 turns (if unarmed).",
    ),
    Item(
        id="bread",
        name="Bread",
        price=15,
        kind="consumable",
        description="Eat to heal 8 HP/turn x3, or gift to enemy to persuade them.",
    ),
    Item(
        id="item_sack",
        name="Item Sack",
        price=35,
        kind="consumable",
        description="Grants 3 random items and disappears.",
    ),
    Item(
        id="whetstone",
        name="Whetstone",
        price=30,
        kind="consumable",
        description="Restores weapon durability & adds +5 dmg permanently. Ends turn.",
    ),
]

ITEM_MAP = {item.id: item for item in SHOP_CATALOG}


def create_item(item_id: str) -> Optional[Item]:
    template = ITEM_MAP.get(item_id)
    if not template:
        return None
    return Item(
        id=template.id,
        name=template.name,
        price=template.price,
        kind=template.kind,
        description=template.description,
        damage=template.damage,
        durability=template.durability,
        max_durability=template.max_durability,
    )


def equip_or_store(fighter: Fighter, item: Item) -> None:
    if item.kind == "weapon":
        if fighter.weapon is None:
            fighter.weapon = item
        elif item.damage > fighter.weapon.damage:
            fighter.inventory.append(fighter.weapon)
            fighter.weapon = item
        else:
            fighter.inventory.append(item)
    else:
        fighter.inventory.append(item)
