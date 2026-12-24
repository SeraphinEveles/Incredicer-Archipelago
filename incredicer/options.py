from dataclasses import dataclass

from Options import Choice, DefaultOnToggle, OptionGroup, PerGameCommonOptions, Range, StartInventoryPool


class Goal(Choice):
    """
    What finishes your game.

    Diamond Dice: open the shop for Diamond Dice and buy the first one.
    Skill Tree: buy the part of the skill tree set by Skill Tree Goal Percent.
    Everything: buy the whole skill tree, every die, every helper hand and every upgrade.
    """
    display_name = "Goal"
    option_diamond_dice = 0
    option_skill_tree = 1
    option_everything = 2
    default = 1


class SkillTreeGoalPercent(Range):
    """How much of the skill tree must be bought. Only used by the Skill Tree goal."""
    display_name = "Skill Tree Goal Percent"
    range_start = 50
    range_end = 100
    default = 100


class ChecksPerNode(Range):
    """
    How many times each skill node can be bought. Every purchase is a check.
    Nodes that have fewer levels than this in the normal game keep their normal amount.

    1 = 272 checks, 2 = 466, 3 = 654, 5 = 1008, 25 = 1373 (every level in the game).

    The items always add up to the full effect of the tree. With 1, a single item gives all levels of an effect at once.
    """
    display_name = "Checks Per Node"
    range_start = 1
    range_end = 25
    default = 1


class UpgradeChecks(DefaultOnToggle):
    """
    Every purchase in the shop's upgrade tab is a check (140), and no longer upgrades anything by itself.
    The income upgrades and area increases are items instead.
    """
    display_name = "Upgrade Checks"


class ShopChecks(DefaultOnToggle):
    """
    Every die and helper hand you buy in the shop is a check (899), and no longer adds anything to the table.
    The dice and helper hands are items instead, and they appear on the table as you receive them.
    The same goes for unlocking dark matter. Until you receive that item, the skill tree is out of reach.

    You start with one Just Die. Buying more than 50 of anything needs its Max Limit or Helper Hand Limit items.

    When off, the shop works like in the normal game.
    """
    display_name = "Shop Checks"


class ProgressiveDicePool(DefaultOnToggle):
    """
    The shop starts out selling Just Dice only. The items that open it for the other dice arrive in order
    (Bronze, Silver, Gold, Emerald, Ruby, Diamond).
    When off, a die can go on sale long before you can afford it.
    """
    display_name = "Progressive Dice"


class SkillCostPercent(Range):
    """Price of skill nodes compared to the normal game. Lower is faster."""
    display_name = "Skill Cost Percent"
    range_start = 10
    range_end = 200
    default = 100


class MoneyMultiplier(Range):
    """Multiplies all money earned from rolling dice. Higher is faster."""
    display_name = "Money Multiplier"
    range_start = 1
    range_end = 10
    default = 1


@dataclass
class IncredicerOptions(PerGameCommonOptions):
    goal: Goal
    skill_tree_goal_percent: SkillTreeGoalPercent
    checks_per_node: ChecksPerNode
    upgrade_checks: UpgradeChecks
    shop_checks: ShopChecks
    progressive_dice: ProgressiveDicePool
    skill_cost_percent: SkillCostPercent
    money_multiplier: MoneyMultiplier
    start_inventory_from_pool: StartInventoryPool


option_groups = [
    OptionGroup("Checks", [ChecksPerNode, UpgradeChecks, ShopChecks]),
    OptionGroup("Items", [ProgressiveDicePool]),
    OptionGroup("Pacing", [SkillCostPercent, MoneyMultiplier]),
]
