# Panels log (rework, 2026-12-22)

Game Information, the bonus menu, the replay and error cards, the three cards before the game, and one button family. The
reviewer: "game info tab, help pages, menus and other secondary screens shouldn't feel like an afterthought". The owner likes
things simple. Code: `frontend/panels.css`, `frontend/panels.js`, words in `frontend/rules.js`. Sheets are local
(`qa/shots/panels/`, not committed). Scores: reads in a second / fits the inked world / weight and timing / belongs here / no AI
tell, 2 each. A line marked (paper) was ruled out before it was built and has no score.

## 0. The art, and what it cost
$0.33 (six gpt-image-2.6 pictures, first takes, all used). The rest is cut from the two concept masters already paid for:
`tools/slayride/install_panels.py` rebuilds everything, `tools/slayride/ink_font.py` the heading face.

| Take | Score | Verdict |
|---|---|---|
| A the locked concepts' own masters, `g_book` / `g_menu`: torn, cross-hatched, busy | 6 | rich but restless under text; the owner asks for simpler shading every time |
| **B the calm masters of the same two ideas, `c_book` / `c_menu`: flat tones, bold line, empty paper** | **9** | same objects, readable; kept as the base |

Right half of the book = the left half mirrored (the master's right edge is under tabs), its page wiped of the drawings and one
spot moved. Other shapes come from dropping or repeating rows and columns of the picture's own middle; nothing is pulled. The frames
are nine-slice pictures whose rails join onto themselves.

Heading face "Slay Ink": the concept's red brush capitals (PAYS, SANTA'S SACKS) traced from one lettering sheet, 63 glyphs, 9 KB. A
word with a letter it does not have (accents, Cyrillic, Japanese) is set whole in Fredoka, never half and half.

## 1. Game Information - "Santa's ledger, everything is in here"
| Take: how the words sit | Score | Verdict |
|---|---|---|
| A one long column on the page, scrolled | (paper) | a web page in a book; the brief wants page breaks |
| B a fixed size, chapters running on behind one another | 7 | half-empty and split pages |
| **C six chapters, each opening on a left page and evened out over the two; the largest type that keeps a chapter to one opening** | **9** | kept: 6 openings at 1600x900, about 15 single pages on a phone, 32 in the 400x225 pop-out |

The copy is word for word (checked by script against the old page, normal and social wording: only the old mode table's column heads
and the internal symbol codes went; the four sacks gained their prize under each picture). The paytable is one ruled table, a
picture over every column, amounts under the multiples, one-width digits; it picks its columns from the page and the longest amount.

| Take: the page turn | Score | Verdict |
|---|---|---|
| A one stiff board on a hinge | 6 | a cover, not a page |
| B seven strips | 8 | the bend is right; 1,700 copied nodes on a paytable page |
| **C six strips hinged on one another: the free edge leads as it is picked up and drags as it whips over; the writing smears by speed, three faint copies trail the edge, the shade falls on both pages** | **9** | kept; 350 ms, a finger can hold it, a new press cuts in |

Opening: first take 6 (the pages lay over the cover, the tabs hung in the air beside it, the book faded in with the veil);
**second take: thrown down shut and smeared, the cover swings open as it lands, tabs slide out one after another - 9, kept**
(readable at 0.4 s). A plain fade or a sliding open book: (paper). Shut: the cover claps to and the book drops away.

## 2. The bonus menu - "five goods on hooks, this one is yours"
| Take: the layout | Score | Verdict |
|---|---|---|
| A two wide over three tall, as in the concept | 6 | on a 16:9 screen the tall posters come out square: Santa and Brutus lose their faces behind the lettering |
| **B the two special spins one over the other on the left, the three bonuses full height beside them** | **9** | every approved picture whole, 15 px words at 1600x900; kept |
| C concept order on upright phones (two wide, three tall under them) | 9 | kept there: the room is tall |

| Take: how it arrives | Score | Verdict |
|---|---|---|
| A the old sheet: cards rise in one by one | 5 | what it was: things fading in |
| B the stall drops, takes its weight, the landing sets every poster and tag swinging, each a beat after the last | 8 | right, but crisp at full speed |
| **C the same with a baked smear, up and down, only while it falls** | **9** | kept |

Under the pointer a poster lifts off the planks. GET / ACTIVATE, then CONFIRM in green on a lifted poster (4 s to answer, as before);
CONFIRM stamps it in red ink and the stall is hauled up. On: a green ON plate and TURN OFF. Out of reach: the picture pales, the
button says LOW BALANCE or LOWER THE BET. A mode the server does not offer is not hung. The smallest pop-out shows the words over
the picture while a poster is looked at or picked.

## 3. The replay and error cards - "a tag tied to this round"
**The gift tag, hung by its string, swinging in - 9, kept** (first take 7: type too small on a tall tag); lying down in a low
window. A page torn from the ledger: (paper), it reads as rules. Same fields and texts in all 15 languages; long words shrink the whole card, nothing is cut. The error is the same tag, short.

## 4. The three cards before the game
The prize range over the present's bow could not be read (4): **on a price tag under the present - 9, kept**. Titles in Slay Ink. The spinning halo of rays behind each icon is gone.

## 5. Buttons
Generated plates: (paper), busy at 20 px and wrong for every length. **An inked bed with uneven pen corners and a flat
key that goes down into it at once and settles in 160 ms - 9, kept**: red GET, brass ACTIVATE, green CONFIRM, cream TURN OFF.

## 6. Checks (tools/slayride/qa: panels_shots.py, panels_check.py, intro_cards.py)
- Every page at 1600x900, 1200x675, 1024x768, 800x450, 400x225, 768x1024, 390x844 and 844x390 (phone): nothing runs over. Bet of
  10,000,000,000.00 with prices to 5,000,000,000,000.00.
- Behaviour: focus stays inside, Escape and a press outside, three quick presses turn three pages, a dragged sheet follows and falls
  back, resizing while open, shut and reopened in mid air, one charge per confirmed poster, reduced motion. Bug found by it: the
  ON rim swallowed the press on TURN OFF.
- Cost: the first opening has no task over 50 ms (the layout is done a chapter at a time while the game idles, 5-15 ms each; it was
  one task of 285 ms). A turn runs at about the game's own frame rate; a paytable page costs ~40 ms to copy, spent before the sheet moves.
- 1.4 MB of pictures, none of it on the loading screen. Both backdrop blurs and 360 old style rules are gone.

## The three cards before the game: text cut off (found on Engine, front v8)

At 1200x675 the last line of the sacks card ran out under the snow, and on phones 384 px wide or less the FS card lost its last line. The pictures were too big for the cards: they are 35-40% of the width now, 27-33% on the narrowest phones.
`intro_cards.py` measured this before but never failed on it. It now covers 18 sizes (Engine's Screen menu and phones from 320 px), takes `--social`, and exits 1 when a line comes closer than 3 px to the snow.
