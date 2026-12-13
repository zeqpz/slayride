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
}


def jobs():
    for name, (p, n, kind) in S.items():
        yield name, PREFIX + p, n, kind
