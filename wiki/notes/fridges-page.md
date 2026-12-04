# Reading thirteen cryostats at a glance

*4 December 2026. Why the Lab's Fridges page looks the way it does, and the two charts that were wrong before they were right. The piece is `apps/fridges/`; the data is the lab's own open API at fleet.circuitqed.com.*

## The job each part does

The lab's own site is a single-page app with a tile per cryostat. That is the right shape at a desk and the wrong one on a phone: thirteen tiles do not fit, and the thing the owner wants in two seconds is "is anything wrong, and is anything drifting".

So the page is a list of **stat tiles**, one per fridge, which is the form for *a single current value plus a trend*. Each row carries five things and no more:

| Part | Job |
|---|---|
| Name and room | which fridge |
| Phase chip | state: base, cooling, warm — a word, never colour alone |
| Base temperature | the number that matters |
| 24-hour change | whether it is moving |
| Sparkline | how it moved |

Rows are ordered by what is wrong, not by name: alarms, then errors, then anything that stopped reporting, then furthest from base. A fleet that is entirely well reads as an alphabetical-ish list; a fleet with a problem puts it first.

Behind a tap: the same trace opened out, once for the mixing chamber and once for the 4 K stage, plus every other reading the API gives. **Two charts, not one with two scales.** A mixing chamber at 0.02 K and a 4 K plate on one pair of axes would invent a relationship that is not there, so they are small multiples on one axis each.

## The figure

```
  BF1   SB01                              22.1 mK      ← the value
  ┌─────┐   ╭╮  ╭──╮ ╭╮                             
  │BASE │ ╭─╯╰──╯  ╰─╯╰───╮╭──────●        -2.2 mK    ← the move
  └─────┘ ╯               ╰╯       ↑        just now  ← the age
   state      24 h of mixing chamber │
                                  now
```

One series, so no legend: the row names it. The trace is de-emphasised ink and the current value is an accent dot with a surface ring, so the eye lands on now and the history stays background.

## Two charts that were wrong first

**A noise mountain.** The Oxford Triton sits at 295 K and wobbles ±0.3 K. Autoscaling that to the full height of a sparkline drew an alarming mountain range out of a tenth of a percent. Any trace whose whole range is under 0.4% of its value is now drawn flat, because flat is what it is.

**A change in the wrong unit.** The change was formatted from its own size, so a fridge at 98 K that drifted 0.95 K read "+953.1 mK" beside a value of "98.2 K". The scale now follows whichever is larger, the reading or the move: "+0.8 K" there, "+1.1 mK" on a fridge at base, "-4.5 K" on one mid-cooldown.

Both were caught by looking at the rendered page, not by a test. Neither was a crash; both were the chart saying something untrue.

## Which stage the tile leads with

Whistler read 120.6 mK under a WARM chip. Its other plates were at 295 K and its vacuum can was at atmosphere, so the fridge was open to air and the 120.6 mK was a thermometer out of its calibrated range. Four of the five warm cryostats did this: BF4 at 101 K, LINQS_BF4 at 102 K, BFG1 at 98.9 K, Whistler at 120.6 mK, each beside room-temperature plates. A RuOx or Cernox sensor reads nonsense above its range and the fleet API passes the nonsense through.

The page first named the channel and left the number alone, on the grounds that choosing a stage is the lab's judgement. The owner made that judgement on 2026-12-04: a warm fridge leads with its **4 K flange**, because it tracks a cooldown the whole way down. The 50 K flange and a labelled base reading were both turned down.

So the tile's big number comes from the lead stage, which is the base thermometer at base and the 4 K flange when warm, falling back to 50 K and then to the base sensor if a warm fridge has no flange reading. When the lead is not the base, its own label sits under the number, because "295 K" alone would not say which plate.

```
  Whistler  SB01                   295 K
                                   4K plate     <- the lead stage, named
  [ WARM ]  ~~~~~~~~~~~~~~~~~~~=   -0.1 K · just now
            the 4 K trace, not the base one
```

The trace follows the number. A warm fridge's sparkline is its 4 K history, never its base history: one stage's trend beside another stage's reading is the chart telling a lie about the number next to it. The base reading has not gone anywhere, it is in the opened-out list with a note that it is out of range while warm, and both stages keep their own chart.

The yes covers warm fridges. Cooling and warming phases still lead with the base thermometer; changing that needs the owner.

## A cooldown crosses decades

Kiutra went 3.2 K up to 44 K and back down to 0.11 K in a day. Drawn on a linear axis, the 44 K end took the whole height and the entire recool lay flat along the floor, so the one chart whose fridge had actually done something was the one that looked like nothing happened.

Cryogenic data is read on a log axis for exactly this reason, so a trace spanning more than a decade is drawn on one, and the opened-out chart says "log" beside the 24 h. Today that is two traces out of twenty-three: Kiutra's base at 3.7 decades and LINQS_BF3's at 1.4. Everything else spans under a fifth of a decade, where linear is right and a log axis would only flatten real wobble. A trace that touches zero stays linear, since the log of zero is nowhere.

This is the third version of the same mistake: the scale deciding what the reader sees. First noise became a mountain, then an outlier became the whole axis.

## Colour and contrast

The page uses the house's own tokens, so the board follows whichever of the seven styles is on. The trace is a mix of the ink colour against the card, and the first mix chosen failed: 2.7 to 2.9 against the surface in light mode, under the 3:1 a meaningful graphic needs. Measured across all seven styles in both modes and raised until the worst case cleared; it now runs 4.3 to 7.8 for the trace and 4.7 to 11.9 for the dot and the opened-out line.

## What is not drawn

The API also serves per-fridge events, maintenance and uptime. None of it is on the page: a chart for each would be a dashboard, and the page's job is the two-second glance. The logbook needs a sign-in and is not read at all.
