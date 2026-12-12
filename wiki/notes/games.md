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

**Every deal can be solved.** The deal is not a shuffle of the colours, which would often be impossible.
It starts from the finished position and pours at random, one unit at a time, backwards; every position
reached that way can be poured back the way it came. A scramble that happens to undo itself is thrown away
and done again.

The model is a plain object with no DOM in it, loadable from Node, so `apps/games/tests` exercises the rules
directly: the pour rules, the run moving together, undo restoring the bottles exactly, and forty deals each
checked to be unsolved and to have a legal opening pour.

## The drawing

The bottles are CSS, not canvas: a glass cylinder is one gradient across the width for the light on its left
and the shade on its right, an inset ring for the thickness of the wall, a `::before` rim and a `::after`
glint down one side. Each unit of liquid carries the same left-to-right shading, the topmost one a curved
surface and the bottom one a rounded base, so a column of colour reads as liquid in a tube rather than as
stacked rectangles. A held bottle lifts and tilts.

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
