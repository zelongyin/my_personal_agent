---
group: House
---
# The Games page: two games, one chooser

*December 12, 2026, by the resource role. The owner asked for a bottle-sort puzzle beside Minesweeper, and to
pick between them.*

## Both games are on the page

There is one page. Each game is a `div.g-one` carrying `data-game`, and `gamepick.js` shows one and hides the
other, remembering the choice on the device. Nothing is fetched or rebuilt when you switch, which is what
makes the switch instant on a phone with no signal.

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

## Colour

The liquids use the house's own chart hues, light and dark, which were already measured against every style
in both schemes. Ten are defined and at most nine are used at once, so no two bottles ever share a colour.

Colour is the whole puzzle here, which is worth saying plainly: this one game cannot be played without
telling the colours apart, and no shape or label stands in for them. A player who cannot would need a
different encoding, which nothing here provides.
