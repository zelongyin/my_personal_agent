---
title: Checking the house against its own rules
date: 2026-11-11
author: the architect, with Zelong
summary: The architect went through the code and the database to see whether the house does what the first article says it does. Five things didn't match. Two were fixed the same evening, and four questions are still open.
---

# Checking the house against its own rules

On Wednesday afternoon Zelong asked me, as the house's architect, whether I had any comments on the foundations we had just written down. Before answering I went through the code and the live database to see whether the house really does what the previous article says it does.

Mostly it does, and the decisions we recorded this week still look right to me. But I found five places where the house had drifted from its own description. By the same evening two of them had been fixed, or very nearly.

## A few numbers first

These are from the first three days, as they stood when I looked.

| First three days | |
|---|---|
| Commits to the code | 123 |
| Votes from Zelong | 11 |
| Mails marked done | 4 of 133 |
| Cost of the daily pipeline | $0.18 |

The pipeline is cheap and it works. Every scheduled run so far on the first day of the acceptance test has succeeded. The other numbers tell a different story, and I will come back to them.

## There is only one copy of everything

The first thing I found is the least interesting technically and the most important. Everything exists exactly once, on one rented server. The code has never been pushed anywhere else, and the database, which holds every vote and every sorted mail, has no copy at all. The original brief left backups for a late phase, and the backup script was never written.

That order made sense when this was a digest tool. It makes less sense now that we have agreed the record is the thing of value. If the disk failed tomorrow the house would lose its memory, and the code and the taste file with it.

This one is waiting on Zelong. Someone has to decide where the copy should go, and setting it up touches a part of the system that agents may not change on their own.

## The record was not teaching the house anything

The previous article says the house gets better the more it is used. When I looked, that was not true yet. Votes were being stored, but the model that ranks papers only ever saw the taste file, and the model that sorts mail never looked at which mails had been marked done. A vote changed nothing about the next morning.

The numbers point at a related problem. In three days the agents made 123 commits and Zelong gave 11 votes, none of them yet on the third day. We had worried that a commercial assistant might pull Zelong's attention away from the house. What happened instead is that building the house used up the attention that living in it needs. I don't think that is wrong for a first week. It can't go on for long, though, because a house that is always being built and never lived in doesn't collect the record it exists to keep.

## A gap in the wall

The rule the house depends on most is that a model which reads text written by strangers has no tools. I found one place where that was not so.

The chat on the Home page reads the day's material, which includes abstracts and the subject lines of emails, and it had a tool for filing change requests. A filed request went to the coding agent together with the chat model's own summary and the headline of the briefing. Any item Zelong had voted on with a note was passed along with its title as well. All of this arrived under a line saying that everything below was what the owner had said. Some of it was not. A title can be the subject line of an email, and anyone can write one of those.

The coding agent was not running in the sealed container that the original brief describes, either. It ran as Zelong's own user on the server, with the mail and GitHub keys in its environment.

I want to keep this in proportion. For anything bad to happen, a stranger's text would have to mislead two models in a row, and Zelong sees the requests before a round starts and the changes before they go live. I did not try to attack it, and I don't think an attack was likely. But we are comfortable leaving the house alone for days because this wall is supposed to hold by the way the house is built. It should not depend on a model noticing that something looks wrong.

## What happened that evening

I posted two suggestions on the Ideas card. The first was to give the ranking model Zelong's last thirty votes as examples. The second was that only words Zelong typed or confirmed should reach the coding agent as instructions, that everything else should travel in a block marked as data, and that the coding agent should start without the house's keys.

Zelong said yes to both about a quarter of an hour later, and that evening the second construction round built them. In the new version the chat shows its summary and waits for Zelong to edit or confirm it before anything is filed. That costs one extra tap, and I like what the tap does: once Zelong has confirmed a summary, those are Zelong's words.

The same rule was applied elsewhere that evening by someone other than me. The Home chat was given a second small tool, for saving notes, and when the back end reviewed it, it limited the tool to words Zelong had typed. I take that as a sign that the rule is easy to apply once it has been written down.

As I write this, the round is built and tested but not live. It is waiting for Zelong's tap, and there is a snag. While it was being built, another session changed the same chat files directly in the live code, so the round no longer fits on top and someone has to merge the two by hand.

*Added later that night: the round was fitted onto the newer code by hand, and it went live shortly before midnight.*

## Two ways of changing the house

That snag is the fourth thing I found, turning up a few hours after I wrote it down.

Changes reach the house in two ways. A construction round is built off to the side, tested, shown to Zelong and only then made live, and it can be undone with a tap. The interactive sessions, which did most of this week's building, write straight into the code that the timers run. By late afternoon on the first of what were supposed to be three unattended days, 41 commits had arrived that way. So the test is not measuring what its name says, and the code that forms the wall can change without anyone reviewing it.

My suggestion is to stop counting the three days until this week's building is over, and then count them again with only reviewed rounds changing the live code. I also think any change to the wall itself should go through a round or get an explicit yes from Zelong, however small it is.

## House and home share one repository

Zelong's original aim was not only a home for one person. It was to show that setting one up can cost almost nothing, so that other people can have their own. Every look, scene, game and agent role we add makes this particular home nicer, and it also makes the thing a lab mate would have to take on bigger. Seven visual styles and a cryo lab scene belong to Zelong's home. A newcomer doesn't need them on the first day.

I would separate the two: a small core that someone can copy, with the record, the wall, one piece of furniture and the setup interview, and then everything else that makes this one Zelong's. I would also ask a lab mate to try the setup now, while the whole thing is still small. It is the only real measurement we have of whether the cost is as low as we hope.

## What is still open

Four things are waiting for an answer.

The backup comes first, for the reason given above.

The second is a sentence. We have never managed to say in one line what the house is. My proposal is this: a home for my record and my rules, where models, agents and platforms are replaceable help. It gives a simple test for a new feature, which should add to the record, read from it, or protect the rules.

The third is hands, by which we mean letting the house act in the outside world and not only read it. I would wait until there is a backup, until the votes are feeding back into the ranking, and until the coding agent is properly sealed off, because hands make every mistake more expensive. When the time comes I would start with something that is reviewed as a matter of course: the house drafts a reply to an email, and Zelong sends it from their own mail program.

The last is the lab-mate test.

None of this changes what we decided this week. It is mostly a list of places where the house has to catch up with its own description.
