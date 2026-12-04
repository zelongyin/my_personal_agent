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

## A number that was wrong, and is the fleet's to fix

Whistler reads 120.6 mK under a WARM chip. Its other plates are at 295 K and its vacuum can is at atmosphere, so the fridge is open to air and the 120.6 mK is a thermometer out of its calibrated range. Four of the five warm cryostats do this: BF4 at 101 K, LINQS_BF4 at 102 K, BFG1 at 98.9 K, Whistler at 120.6 mK, each beside room-temperature plates. A RuOx or Cernox sensor reads nonsense above its range, and the fleet API passes the nonsense through.

The page does not guess which channel is right, because that is the lab's judgement and not the house's. It names the channel instead: a warm fridge shows the sensor's own label under the number, so "120.6 mK / Still (cal)" is read as one thermometer rather than as a working dilution fridge. A fridge at base shows no label, because there the base reading is the fridge.

```
  Whistler  SB01              120.6 mK
                              Still (cal)      <- only when the phase is warm
  [ WARM ]                    just now
```

Three of those four also have no base history at all, which is why their tile carries no sparkline. Their 4 K chart is still there behind a tap. One stage's trace is never shown beside another stage's number.

## Colour and contrast

The page uses the house's own tokens, so the board follows whichever of the seven styles is on. The trace is a mix of the ink colour against the card, and the first mix chosen failed: 2.7 to 2.9 against the surface in light mode, under the 3:1 a meaningful graphic needs. Measured across all seven styles in both modes and raised until the worst case cleared; it now runs 4.3 to 7.8 for the trace and 4.7 to 11.9 for the dot and the opened-out line.

## What is not drawn

The API also serves per-fridge events, maintenance and uptime. None of it is on the page: a chart for each would be a dashboard, and the page's job is the two-second glance. The logbook needs a sign-in and is not read at all.
