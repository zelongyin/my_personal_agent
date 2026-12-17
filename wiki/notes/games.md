---
group: House
---
# The Games page: a shelf of games, each opened in a box

*December 12, 2026, by the resource role. The owner asked for a bottle-sort puzzle beside Minesweeper, a row
of icons to choose from, and each game to open over the page.*

## The shelf and the box

The page is a row of cards, one per game, each an icon and a name. Both games are already in the page, each a
`div.g-one` carrying `data-game`, hidden until chosen; nothing is fetched when you pick one, which is what
makes it open at once on a phone with no signal.

They open inside one `<dialog class="g-box">`, through `showModal()`. That is the whole reason for the dialog:
the browser's own modal takes the focus, swallows the page behind it and stops it scrolling, so a long drag
across a board cannot slide the page or swipe to the next tab. `gamepick.js` also sets `html.g-open`, which
pins the document, because iOS Safari will still rubber-band without it. The × sits in the top-right corner
of the box, small, and the content starts well below it, so a fat thumb reaching for it never lands on the
board. Escape and a tap on the backdrop close it too.

A board measures the width it is given, and inside a shut dialog it has none, so opening the box dispatches a
`resize` event and each game redraws at its real size.

Both games fit themselves to the box rather than to the window. For Minesweeper that is what the "Cells"
control means: **fit** sizes a cell to the smaller of what the box's width and its height allow, so all
thirty columns of an expert board are on the screen at once, and picking a number instead zooms in and lets
the board scroll. Fit is the default a new device gets (owner, 12 December: an expert board was showing ten
of its thirty columns).

Width is the whole game on a phone — thirty columns across 390 points is about 12 points a cell, and every
point of chrome comes straight off that — so the box keeps almost no side margin on a narrow screen and the
classic panel's padding is down to 3. The mines left, the face and the clock sit on their own row, laid out
as three columns with equal outer ones, so the face is in the middle where this game has always put it.

**Nothing slides.** Three things had to be true at once, and each was a separate leak.

- The grid takes `pan-x pan-y` only while the board is bigger than its box; once the whole board is on
  screen `layout()` marks it `fits` and the CSS turns touch-action off.
- The page underneath is pinned, not merely hidden: an iPhone rubber-bands straight through
  `overflow:hidden`, so opening the box fixes the body where it stood and closing it puts the page back.
- The box itself stops taking drags. `settle()` compares the content's height with the box's and sets
  `still` when they match, which turns the box's own scrolling and touch-action off, so a finger on the
  board cannot nudge the view a few points and let it spring back.

That last one only works if the game really does fit, so Minesweeper makes itself fit: after sizing the
board, `layout()` measures the box and, if the whole pane overruns it, takes the overflow off the board and
lays out again, up to three passes. Everything in the box that is not the game — the heading, the line
under it, the paragraph of help — is set small, because the board is sized from what is left over and a
short phone was spending eighty points of its board on them.

## Bottle sort

**The four levels.** Easy 5 colours, Normal 8, Hard 10, Fiendish 10 with five units to a bottle rather than
four. The ladder moved up a step on 17 December because the owner had outgrown the bottom of it; the old
three-colour level is gone. The top step cannot take an eleventh colour — there are ten, and they are
chosen for how far apart they are — so it goes deeper instead, which takes a Fiendish deal from about 43
pours to about 57 and costs 3 ms to deal.

Bottles hold four units of colour (five on Fiendish). Tap one to pick it up, tap another to pour. A pour moves the whole run of
one colour from the top, as much as fits, onto the same colour or into an empty bottle. Pouring a bottle that
is already one colour into an empty one is refused: it changes nothing and only wastes a move.

**Every deal can be solved, and the game has seen the way through.** This took two goes to get right, and
the first was wrong in a way worth writing down.

The first dealer started from the finished position and poured at random, one unit at a time, backwards, on
the reasoning that anything reached that way can be poured back. It cannot: a pour moves a whole run of one
colour onto its own colour or into an empty bottle, and moving single units ignores both halves of that
rule, so the positions it reached were not ones any pour could have produced. Measured against a solver
afterwards, **two deals in every sixty of Hard and Fiendish had no solution at all** — which is what the
owner hit on 12 December.

The dealer now fills the bottles and then *searches* for a way through before handing the deal over. `search()` walks the pours depth first, remembers every position it has stood in (the bottles sorted,
so two boards that differ only in which bottle is which count as one), and runs from a stack of its own
rather than by recursion, because a path can run hundreds of pours deep. A board it cannot solve within
40,000 positions is thrown away and another dealt. On this machine a Fiendish deal takes 2 ms and the worst
of three hundred took 49 ms.

**The room is dealt out as well as the colour** (owner, 17 December: not always two empty bottles). There
is as much room as ever, `spare x depth` units of it, but between one and `spare` bottles start completely
empty and whatever is left over is scattered a unit at a time over the others, never enough to empty one;
then the bottles are shuffled, so the empty ones are not always last. About half of all deals come out as
the classic two-empty shape and the rest open with one empty bottle and two to four part-full ones. Only
the look and the difficulty move: the search still has to solve the shape before it is handed over, and a
shape it cannot solve is thrown away like any other. If the scatter cannot fit (it always can at the
present sizes), the dealer falls back to the classic shape rather than deal a board with a colour missing.

The pours it found are kept on the game as `plan`. Nothing in the game uses them; the tests do, and they are
the real check: six deals at each of the four levels are solved by replaying their own plan, every pour
having to be legal and the board having to come out sorted. There is also a board with no way out, to see
the search say so rather than guess.

The model is a plain object with no DOM in it, loadable from Node, so `apps/games/tests` exercises all of
this directly, along with the pour rules, the run moving together and undo restoring the bottles exactly.

## The drawing

Each bottle is one small SVG on a fixed 44 x 112 grid: a lipped neck, shoulders, a straight body and a
dished base, taken from the shape the owner sent on 12 December. The silhouette is one path, used three
times — as the clip for the liquid, as a thick pale stroke (the sticker outline) and as a thin dark one
(the ink line) — so the outline always follows the glass exactly and the liquid never leaks past it. A
single `<clipPath>` is shared by every bottle on the board, since they all draw on the same grid.

The liquid stops below the shoulder, as in every game of this kind: the neck stays clear however full the
bottle is. Each band is a flat rectangle of its colour, the topmost one wearing a lighter ellipse where it
meets the air, and a soft highlight runs down the left of the glass over everything.

**Two units of one colour are drawn as one block.** They are one body of liquid, and a line between them
read as a boundary that was not there (owner, 12 December). `runs()` groups the bottle into stretches of
one colour before drawing, which is also what the eye needs when deciding whether a pour is worth making.

A bottle keeps its proportions, so the board is fitted to the shorter of the width and the height it has,
and the board itself is held to one row's width — its own padding included, or the last bottle of each row
wraps and the rows come out short. Up to six bottles is one row, up to ten is two, more is three.

## Colour

Ten colours, and they are chosen for distance from each other rather than from the house palette, because
colour is the whole puzzle here. The old set was measured with the dataviz skill's validator across every
pair, not only neighbours, and it was bad: the closest two, a burnt orange and a red, were **5.1 apart** in
OKLab, and three of the ten were greens. That is what the owner could not tell apart.

The set now runs red, orange, gold, green, jade, cyan, blue, indigo, magenta, pink — ten hue families round
the wheel, each given a lightness that pushes it away from its neighbours, so the three in the green-to-cyan
stretch come out as a dark green, a mid jade and a pale cyan. The closest pair is **17.2 apart** on a light
page and **15.9** on a dark one, both above the validator's floor of 15. `COLOURS` is ordered so the easy
levels take the most separated ones first.

What the validator still fails is colour blindness, and it cannot be fixed by choosing better colours: with
ten colours on the board, red and green land 2 apart for a deuteranope whatever else is done. Worth saying
plainly: this one game cannot be played without telling the colours apart, and no shape or label stands in
for them. A player who cannot would need a different encoding, which nothing here provides.
