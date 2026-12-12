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

## Bottle sort

Bottles hold four units of colour. Tap one to pick it up, tap another to pour. A pour moves the whole run of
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

The dealer now fills the bottles the way the puzzle is meant to look — every colour's bottle full, the
colours jumbled between them, the spares empty — and then *searches* for a way through before handing it
over. `search()` walks the pours depth first, remembers every position it has stood in (the bottles sorted,
so two boards that differ only in which bottle is which count as one), and runs from a stack of its own
rather than by recursion, because a path can run hundreds of pours deep. A board it cannot solve within
40,000 positions is thrown away and another dealt. On this machine a Fiendish deal takes 2 ms and the worst
of three hundred took 49 ms.

The pours it found are kept on the game as `plan`. Nothing in the game uses them; the tests do, and they are
the real check: six deals at each of the four levels are solved by replaying their own plan, every pour
having to be legal and the board having to come out sorted. There is also a board with no way out, to see
the search say so rather than guess.

The model is a plain object with no DOM in it, loadable from Node, so `apps/games/tests` exercises all of
this directly, along with the pour rules, the run moving together and undo restoring the bottles exactly.

## The drawing

The bottles are CSS, not canvas, and they are drawn as cylinders rather than as coloured boxes (owner, 12
December: "make it like real 3D bottles"). What does the work is that every part is lit from the same place,
up and to the left:

- the glass is one gradient across its width — dark edge, bright band at a third across, soft shade to the
  right — with an inset ring for the thickness of the wall and a second inset for the rim light on the right;
- the mouth is an open ellipse, dark inside, with a bright near edge;
- a soft blurred highlight runs the length of the glass, over the liquid;
- each unit of liquid repeats the same across-the-width shading, so a band curves instead of lying flat,
  and carries a thin shadow where it meets the band below;
- the topmost band gets an elliptical surface that straddles the line, rising above it at the front and
  sitting below at the back, which is what tells the eye the bottle is round;
- the lowest band is rounded into the dish of the base, and each bottle casts a blurred ellipse of a shadow.

The liquid colour is set as `color`, not `background`, so each of those parts mixes its own shade from it
with `color-mix`. A held bottle lifts and tilts, and its shadow spreads.

The board's shape comes from how many bottles there are, not from how much room is left: up to six is one
row, up to ten is two, and more is three, which is what the hardest level looks like. `fit()` sets the bottle
width, the gap, the height and the board's own width as custom properties, so every row stays centred and a
wide screen gets the same shape as a phone instead of one long line. If the bottles would come out too thin
to tap, it takes another row, three at most, and they never go below 18px wide.

## Colour

The liquids use the house's own chart hues, light and dark, which were already measured against every style
in both schemes. Ten are defined and ten is Fiendish's count, so no two bottles ever share a colour.

Colour is the whole puzzle here, which is worth saying plainly: this one game cannot be played without
telling the colours apart, and no shape or label stands in for them. A player who cannot would need a
different encoding, which nothing here provides.
