"""What the generator is asked for (Slay Ride, 2026-12-11: owner, "we need to redo every single sound effect to fit the
theme in slay ride"). Each entry: raw name -> (prompt, takes, kind). Every prompt is prefixed with PREFIX. The kind
drives the high-pass / low-pass / gate in analyze.py.

The theme: a grungy, adult Christmas - Santa's yard at the North Pole, his mean reindeer Brutus on a spiked collar,
whiskey, eggnog spiked from a flask, a stash jar, a lighter, crackers, glass baubles, a bong. Christmas sounds
(sleigh bells, jingles, a crackling fire, snow) with a dirty, comedic edge, never a clean family-Christmas sound.
No voices: an animal snort is the closest anything comes to one."""

PREFIX = 'Sound effect only, no voice, no music: '

S = {
    # ---- Christmas: bells, sleigh, snow, fire ----
    'sleigh_shake': ('a strap of old rusty brass sleigh bells shaken once hard, a jangly dirty jingle, close up, dry room', 8, 'foley'),
    'jingle_tap':   ('one small tarnished jingle bell flicked once with a finger, a short tinny jingle, close up, quiet room', 8, 'foley'),
    'hand_bell':    ('a big brass hand bell rung twice by a street charity collector, loud clanging ding ding, close up', 6, 'foley'),
    'sleigh_pass':  ('a sleigh with jingling bells rushing past fast on snow, a swoosh with bells, passing left to right', 6, 'texture'),
    'snow_crunch':  ('a heavy boot stomping once into deep crunchy snow, one step, close up', 8, 'noisy'),
    'snow_dump':    ('a big pile of wet snow sliding off a roof and landing with a heavy soft thump', 6, 'noisy'),
    'chimney':      ('a gust of wind and soot rushing down a brick chimney, a short dark whoosh', 6, 'texture'),
    'fire_whoomp':  ('a splash of liquor thrown on a fire bursting into flame with a big whoomp, then crackling', 8, 'whoosh'),
    'fire_crackle': ('a log fireplace crackling and popping hard for a moment, close up', 6, 'texture'),
    'ice_crack':    ('a thick sheet of ice cracking sharply and splitting, close up', 6, 'noisy'),
    # ---- Brutus the reindeer ----
    'hoof_stomp':   ('a reindeer hoof stomping hard once on packed icy ground, a heavy hard thud', 8, 'foley'),
    'snort':        ('an angry reindeer snorting once hard through its nose, a short gruff animal snort', 8, 'noisy'),
    'chain_rattle': ('a heavy steel chain leash yanked and rattling once, clanking links, close up', 8, 'foley'),
    'whip':         ('a leather sleigh whip cracking once, a sharp loud crack, outdoors', 8, 'foley'),
    # ---- the hooch, the nog, the stash ----
    'cork_pop':     ('a cork yanked out of a full whiskey bottle with a loud hollow pop', 8, 'foley'),
    'glug':         ('whiskey glugging out of a tilted bottle into a glass, three thick glugs, close up', 8, 'foley'),
    'bottle_set':   ('a heavy glass whiskey bottle slammed down on a wooden bar, one solid glassy clunk with a slosh inside', 8, 'foley'),
    'flask_pour':   ('a small metal hip flask cap unscrewed and liquor splashing into a mug, close up', 8, 'foley'),
    'mug_set':      ('a heavy ceramic mug full of eggnog thumped down on a wooden table, one dull thunk and a slosh', 8, 'foley'),
    'mug_clink':    ('two thick ceramic mugs clinked together hard in a toast, one heavy clink and a slosh', 8, 'foley'),
    'jar_lid':      ('a metal screw lid twisted off a glass mason jar, a gritty twist and a small seal pop', 8, 'foley'),
    'jar_set':      ('a heavy glass mason jar with a loose metal lid set down hard on a wooden table, one thick clunk, the lid rattling', 8, 'foley'),
    'lighter':      ('a chrome flip-top lighter clicked open, the flint wheel struck, and the flame catching with a soft fff', 8, 'foley'),
    'lighter_shut': ('a chrome flip-top lighter lid snapped shut, one crisp metal clack, close up', 8, 'foley'),
    'bong_bubble':  ('water bubbling hard and deep in a big glass bong as a long hit is pulled through it, gurgling bubbles', 8, 'texture'),
    # ---- crackers, baubles, presents, gold ----
    'cracker_snap': ('a Christmas cracker party favour pulled apart, the paper tearing and a sharp snap bang', 8, 'noisy'),
    'foil_crinkle': ('shiny gold foil wrapping crumpled in a fist once, crinkly, close up', 6, 'noisy'),
    'gift_rip':     ('wrapping paper ripped off a present in one quick tear, close up', 8, 'noisy'),
    'paper_drop':   ('a paper Christmas cracker tube tossed onto a wooden table, one light papery slap', 6, 'noisy'),
    'bauble_tink':  ('a glass Christmas tree bauble tapped once with a fingernail, a delicate glassy ting', 8, 'foley'),
    'bauble_smash': ('a glass Christmas tree bauble smashing on a stone floor, a bright shatter of thin glass', 8, 'noisy'),
    'coin_drop':    ('a single heavy gold coin dropped on a wooden table, ringing and spinning then settling', 8, 'foley'),
    'coins_pour':   ('a sack of gold coins poured out onto a heap of coins, a rich long jingling pour, settling', 6, 'foley'),
    'sack_drop':    ('a heavy burlap sack full of coins and toys dropped on a wooden floor, a thick jingling thud', 6, 'foley'),
    'stocking':     ('a lumpy Christmas stocking stuffed with presents dropped on the floor, a soft heavy thump', 6, 'foley'),
    'baggie':       ('a small plastic zip bag crinkled and tossed onto a table, one soft crinkly plop', 6, 'noisy'),
    # ---- the yard, the HUD ----
    'wood_knock':   ('a knuckle rapping once on a thick wooden toy block, one hollow wooden knock, close up', 8, 'foley'),
    'boot_heel':    ('a heavy boot heel stamping once on a wooden porch, one solid thump', 6, 'foley'),
    'record_scratch': ('a vinyl record scratched quickly back and forth once, a short comedic zip', 8, 'foley'),
    'gate_latch':   ('an iron gate latch clacking shut, one heavy metal clack, close up', 6, 'foley'),
    'tin_lid':      ('a tin cookie box lid pressed shut, one soft metallic pop, close up', 6, 'foley'),
    # ---- Santa's Sacks (2026-12-13): the coin Santa flicks, the coin landing in a sack, a sack swelling, the top-up ----
    'coin_flick':   ('a thumb flicking one heavy gold coin up into the air, a sharp metallic ping that rings and warbles as the coin spins', 8, 'foley'),
    'coin_sack':    ('one heavy gold coin dropped into a cloth sack half full of coins, a soft muffled clink and a rustle of cloth, close up', 8, 'foley'),
    'sack_stretch': ('a heavy burlap sack being stuffed fuller, the cloth and rope stretching and creaking with a muffled jingle of coins inside, short', 6, 'noisy'),
    'coins_stuff':  ('armfuls of gold coins shoved fast into a burlap sack, three quick heavy muffled jingling dumps with cloth rustling', 6, 'foley'),
    # ==== the rework (2026-12-22) ====
    # ---- the landings again: the 2026-12-11 ones all came out as one dull thud (docs/rework/log/sound.md); each asks for the
    # bright part of what it is made of
    'l_bottle':  ('a thick glass liquor bottle set down once on a stone counter, one bright glassy clink, close up, dry room', 5, 'foley'),
    'l_coin':    ('one big gold coin slapped flat onto a hard table and ringing, a bright metallic ping, close up, dry room', 5, 'foley'),
    'l_chain':   ('a short heavy steel chain dropped once in a heap on frozen ground, bright clanking links, close up', 5, 'foley'),
    'l_jar':     ('a glass mason jar with a loose tin lid put down on wood, a glassy knock and the tin lid rattling, close up', 5, 'foley'),
    'l_card':    ('a stiff cardboard tube slapped once on a table top, one crisp dry papery smack, close up', 5, 'noisy'),
    'l_fur':     ('a thick fur collar patted once with an open hand, one soft fluffy pat with a rustle of fur, close up', 5, 'noisy'),
    'l_mug':     ('a thick ceramic mug knocked down once on a bar top, one clear hard ceramic clack, close up, dry room', 5, 'foley'),
    'l_block':   ('two dry wooden toy blocks knocked together once, one bright hollow tok, close up, dry room', 5, 'foley'),
    'l_snow':    ('one footstep in very cold crisp snow, a squeaky crunch, close up', 5, 'noisy'),
    # ---- the worlds' transition kits: build, hit, settle, exit
    'blizzard':  ('a violent blizzard gust roaring up fast from nothing, howling wind and driven snow, rising', 5, 'texture'),
    'snow_bury': ('a small avalanche of heavy snow slamming down and burying a wooden shack, one huge soft whump and powder settling', 5, 'whoosh'),
    'snow_slide': ('a thick layer of snow sliding off a tin roof fast, a long rushing hiss ending in soft clumps falling', 5, 'texture'),
    'ice_creep': ('ice freezing fast across a window, creeping crackles and tiny splitting pings, getting denser, close up', 5, 'texture'),
    'ice_slam':  ('a massive block of ice slamming into place and cracking once, a deep hard crack with splinters of ice', 5, 'whoosh'),
    'icicles':   ('a row of big icicles snapping off and shattering on stone one after another, bright glassy ice', 5, 'noisy'),
    'chain_whip': ('heavy iron chains whipping fast through a steel ring, a rapid rising metal rattle, close up', 5, 'texture'),
    'iron_slam': ('a massive iron dungeon gate slamming shut once, a huge heavy metal clang with a short boom', 5, 'whoosh'),
    'chain_sway': ('heavy iron chains swinging slowly and creaking to rest, a few dull clanks', 5, 'texture'),
    'chains_drop': ('several heavy iron chains let go and crashing down in a heap on stone, a big clattering metal fall', 5, 'noisy'),
    'crate_creak': ('the lid of a huge old wooden chest creaking open slowly on rusty iron hinges, a long groaning creak', 5, 'texture'),
    'lid_slam':  ('the heavy lid of a big wooden treasure chest thrown open and banging back against a wall, one big wooden bang', 5, 'whoosh'),
    'coin_spill': ('a big heap of gold coins spilling out over a stone floor, a rushing jingling pour, then the last few coins spinning to rest', 5, 'foley'),
    'padlock':   ('a heavy wooden chest lid slammed shut and a big iron padlock snapped closed, a wooden boom then one metal click', 5, 'foley'),
    'hoops':     ('three iron barrel hoops hammered onto a wooden barrel, three quick loud metal clangs on wood', 5, 'foley'),
    'barrel_burst': ('a big wooden barrel full of thick eggnog bursting open, a deep wooden bang and a heavy wet splash', 5, 'whoosh'),
    'nog_pour':  ('very thick creamy eggnog pouring and glopping down over wood, heavy gloopy wet drips slowing down', 5, 'texture'),
    'nog_drain': ('thick liquid gurgling away down a big drain, a wet sucking gurgle ending in one glug', 5, 'texture'),
    # ---- Santa's acts (no words, no voice)
    'cigar_draw': ('a fat cigar being drawn on, dry tobacco crackling and glowing as the air is pulled through it, very close', 5, 'texture'),
    'ember_fly': ('a burning ember flicked through the air, a tiny fizzing whoosh passing by', 5, 'whoosh'),
    'ember_catch': ('a small flame catching on dry cloth with a quick soft fwoomp', 5, 'whoosh'),
    'rope_yank': ('a thick rope yanked hard once, the rope snapping tight with a zip and a creak, close up', 5, 'foley'),
    'chain_tug': ('a heavy gold chain leash tugged tight once, links snapping taut with one clink, close up', 5, 'foley'),
    'chain_crack': ('a long heavy chain swung and cracked like a whip, a swoosh of links and one sharp metal crack', 5, 'foley'),
    'coat_shake': ('a big man shaking snow off a heavy fur coat, two hard flaps of cloth and snow pattering down', 5, 'noisy'),
    'watch_lid': ('the metal lid of an old pocket watch clicked open and snapped shut, two tiny crisp metal clicks, very close', 5, 'foley'),
    'knuckles':  ('knuckles cracked, a quick run of four dry finger joint pops, very close, quiet room', 5, 'foley'),
    'belly_pat': ('a big round belly slapped twice with an open palm, two deep hollow pats on cloth', 5, 'foley'),
    'belly_rumble': ('a huge stomach rumbling low and shaking with a deep rolling jelly wobble, no voice, no speech', 4, 'texture'),
    'thumb_coin': ('a thick coin flicked off a thumbnail, a short sharp ping and its fast fluttering ring in the air, close up', 6, 'foley'),
    'coins_throw': ('two big handfuls of gold coins thrown up into the air and raining down, a bright scatter of coins', 5, 'foley'),
    'coin_shovel': ('a steel shovel shoved into a pile of gold coins and lifted, a gritty scrape and coins sliding off', 5, 'noisy'),
    # ---- Brutus (an animal, never a voice)
    'b_growl':   ('a big angry reindeer growling low in its throat, a rough animal rumble, close up', 5, 'texture'),
    'b_snort':   ('a big deer snorting hard through its nose twice, wet angry animal snorts, close up', 5, 'noisy'),
    'b_bite':    ('a big animal snapping its jaws shut on wood and crunching, one hard bite and splintering wood', 5, 'noisy'),
    'b_pull':    ('an animal straining against a steel chain, hooves scraping on ice and the chain creaking tight', 5, 'noisy'),
    'b_shake':   ('a big shaggy animal shaking its whole head and coat hard, fur and loose lips flapping, one collar bell jangling', 5, 'noisy'),
    'b_bellow':  ('an angry stag bellowing once, a hoarse loud rutting deer roar outdoors', 5, 'texture'),
    'b_buck':    ('a heavy hoofed animal bucking, four hard hoof stomps on frozen ground', 5, 'foley'),
    # ---- small things in the yard and the menus
    'gust':      ('one soft winter wind gust passing through a yard, airy, coming and going', 5, 'texture'),
    'bush':      ('a snowy pine bush brushed once, needles rustling and a little snow sifting down, close up', 5, 'noisy'),
    'snow_clump': ('a clump of snow dropping off a branch into deep snow, one soft muffled plop', 5, 'noisy'),
    'lantern':   ('an old iron lantern swinging on a rusty hook, two short thin squeaks', 5, 'foley'),
    'awning':    ('a canvas market stall awning flapping twice in the wind, two soft cloth snaps', 5, 'noisy'),
    'page_turn': ('one big stiff old parchment page turned in a heavy book, a crisp papery sweep, close up', 5, 'noisy'),
    'book_open': ('a huge old leather book opened, a leathery creak and a thick thump of pages', 5, 'foley'),
    'book_shut': ('a huge old leather book clapped shut, one heavy papery thud', 5, 'foley'),
    'poster':    ('a paper poster pulled off a nail on a wooden wall, a quick rip and a flutter of paper', 5, 'noisy'),
    'gift_tag':  ('a small cardboard gift tag on a string flicked with a finger, one tiny papery tick', 5, 'noisy'),
    # ---- the worlds' air: pieces of the ambience beds
    'a_wind':    ('steady cold winter wind over a quiet snowy yard at night, soft and low, no voices', 3, 'texture'),
    'a_howl':    ('a howling blizzard outside, long moaning gusts of wind and blown snow, no voices', 3, 'texture'),
    'a_candles': ('several candle flames fluttering in a draught, soft flutters very close, quiet', 3, 'texture'),
    'a_chain':   ('one heavy chain hanging in a dark yard creaking slowly in the wind, sparse, distant', 3, 'texture'),
    'a_crow':    ('one lone crow cawing twice far away across an empty winter field, distant echo', 4, 'texture'),
    'a_drip':    ('water dripping slowly in a stone cellar, single drops with a small echo, sparse', 3, 'foley'),
    'a_coins':   ('a few gold coins shifting and settling on a big heap of coins, sparse tiny clinks, quiet', 3, 'foley'),
    'a_lamp':    ('an old gas lamp hissing softly and steadily, close up, quiet', 3, 'texture'),
    'a_fire':    ('a big open fire burning steadily outdoors, low roar and pops, no voices', 3, 'texture'),
    'a_still':   ('a copper moonshine still bubbling steadily, thick slow bubbles inside a metal pot', 3, 'texture'),
}


def jobs():
    for name, (p, n, kind) in S.items():
        yield name, PREFIX + p, n, kind
