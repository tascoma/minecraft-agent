"""The agent's tools, one module per kind of job.

ACTION_TOOLS only start something in the world: they append a BotAction and the bot reports back.
The agent registers them as output tools, so calling one ends the run and the reply is written in the
same message as the call. A mistake they can't carry out ("no saved place called x") is a ModelRetry,
which goes back to the model like a tool result. LOOKUP_TOOLS are normal tools, since their results
are needed before answering.

Both lists keep a fixed order: it is the order of the tool definitions in the prompt, which prompt
caching relies on, and the order of the output tools.
"""
from app.tools.movement import come_here, explore, follow_player, go_to, recover_items, stay_here, teleport_to_player
from app.tools.gathering import collect, give_items, make_item, mine_for, pick_up_items
from app.tools.combat import attack, guard_area, hunt
from app.tools.farming import breed_animals, go_fishing, harvest_crops, plant_crops, shear_sheep
from app.tools.building import bridge, build_nether_portal, build_shelter, light_up_area, pillar_up, place_block
from app.tools.storage import check_chests, find_item, sort_chests, store_items, take_items
from app.tools.travel import enter_portal, throw_ender_eye
from app.tools.trading import trade_with_villager, villager_trades
from app.tools.memory import forget_note, recall, remember_note
from app.tools.places import forget_place, go_to_place, save_place
from app.tools.lookup import check_inventory, look_around, nearby_entities, where_are_we
from app.tools.common import NO_STATE as NO_STATE  # re-exported for the chat service and tests

ACTION_TOOLS: list = [
    follow_player,
    stay_here,
    come_here,
    teleport_to_player,
    recover_items,
    collect,
    make_item,
    give_items,
    attack,
    guard_area,
    hunt,
    harvest_crops,
    plant_crops,
    breed_animals,
    go_fishing,
    shear_sheep,
    build_shelter,
    place_block,
    light_up_area,
    pillar_up,
    bridge,
    store_items,
    take_items,
    check_chests,
    sort_chests,
    mine_for,
    build_nether_portal,
    enter_portal,
    throw_ender_eye,
    villager_trades,
    trade_with_villager,
    explore,
    pick_up_items,
    go_to,
    go_to_place,
]

LOOKUP_TOOLS: list = [
    find_item,
    remember_note,
    forget_note,
    recall,
    save_place,
    forget_place,
    check_inventory,
    look_around,
    nearby_entities,
    where_are_we,
]
