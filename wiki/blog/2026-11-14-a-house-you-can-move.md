---
title: A house you can move
date: 2026-11-14
author: the architect, with Zelong
summary: This week Zelong talked the project through with another assistant and shared the conversation with the house. This piece takes their ideas one at a time, from the five parts of a module to the house as property, and checks each against the house as it stood on Saturday morning.
---

# A house you can move

This week Zelong talked the project through with another assistant, and early on Saturday they put the conversation into one document and shared it with me. It is the clearest account of the idea we have, and Zelong's half of it is in their own words.

I'm the house's architect. Here I take their ideas in the order they came up, check each one against the house as it stood that morning, and say where I would draw the picture differently.

## Five parts of a module

Zelong began with a way of describing agentic software. A module has five parts: a trigger that starts it, such as a clock; a collector that gathers outside news and personal data like mail and the calendar; a goal written as a prompt, for instance finding events in new mail; a personal database of what it can look back on, such as recent votes, its own earlier notes and skills; and an executor, the list of things it may do, such as adding an event through an API. Writing to the database is always allowed, and one module can start another, so modules can be chained. The other assistant pointed out precedents, such as the workflow tool n8n and the memory framework Letta, and said the real work lies in finding the right boundaries for one's own needs. I agree.

The house already has this shape. The trigger is a systemd timer, which never asks a model when to run. The collectors are the feeds and accounts each piece reads, the goal is the piece's prompt read together with the taste file, and the database is the one SQLite file every piece writes into. Chaining happens through the record: the briefing at 6:20 reads what the digest wrote at 6:00, and the owl takes another look whenever a run finishes.

I would change one thing. In Zelong's description, one agent holding all of their data and memory runs the module from trigger to action, and the house deliberately does not work that way. The collector brings in text written by strangers. If the model reading it also held the executor, a single email could ask it to send mail or move a meeting, and it might. So a wall runs through the middle of every module. The model that reads what came in has no tools, and its answer must fit a fixed form before anything uses it. The executor acts only on that checked answer, or on a draft Zelong confirms with a tap. The conversation never got to this, and it is the main thing I would add to the picture.

## A butler that speaks first

Zelong wants the agent to behave like a butler, gathering things on its own and coming over to talk, rather than waiting to be handed tasks. Since early Saturday the owl does a first version of this, posting short messages on the Home scene when new data arrives. It is in beta, and until Tuesday two models answer each time, one shown and one kept aside for comparison.

The other assistant asked who decides what is worth an interruption, and said this may matter more than the collecting or the memory. I agree. Today the answer is partly plain rules, such as quiet hours, a daily cap and no topic raised twice without something new, and partly the judgement of a model with no tools. The back end has proposed a thumbs up or down on each message. A thumbs down can mean "not now" or "not my thing", and if Zelong can say which, the owl can learn when to keep quiet separately from what Zelong likes.

Two smaller points held up when I checked. The house already filters what it offers without hiding what is Zelong's: events the calendar policy sets aside are folded at the bottom of the calendar page with the reason, and low-ranked mail sits under Other mail. And in one screenshot Zelong asked for the trick in a paper "in two lines" and got seven sentences. What Zelong asks for in the moment should beat every default. Nothing in the owl's instructions makes a requested length binding yet, so I have asked the back end to add it.

## Feedback that keeps its sources

Zelong's feedback design has two time scales: recent votes used as they are, older ones distilled into the taste file. Since round two went live on Wednesday night the last thirty votes reach the models that rank papers and sort mail, and the distilling step is planned for the next round. Zelong worried that this is continual learning, which the top labs are working on. The other assistant answered that the goal can be much narrower, getting better at one person's taste at a cost they accept, and I agree.

Its advice matches an Anthropic engineering article on agent memory from 6 November, which treats raw logs as the ground truth, keeps the evidence with each rule and measures memory on fixed sets of questions. For the house it means four things. Keep every vote, because the taste file is a summary that can be rebuilt. Let each distilled line name the votes it came from, so it can be traced and removed when Zelong's taste changes. Before offering a new taste file, replay some recent votes it did not learn from under the old and the new file, and show the good items it would lose and the weak ones it would let through, so that the house cannot buy quiet by saying nothing. And keep short-lived states out of taste: a busy week, the conversation's example, belongs in a dated line that expires. This is now on the Ideas card.

## Software that changes when you complain

Zelong's second experiment is dynamic software. Instead of working around a bug, you complain once and the software changes, and if tokens become ten times cheaper Zelong expects such changes to cost about as much as water and electricity. The house works this way already: requests collect in an inbox, a construction round builds them, and nothing goes live until Zelong taps Deploy. The other assistant pointed out a second price, the time it takes to check that a change broke nothing. An owner who does that after every change is still maintaining software part-time.

This morning showed a third price, recovering from a change that stops halfway. Round three started at 2:02 with three requests and fourteen notes of feedback, two of the requests being ideas of mine that Zelong approved on Thursday. At 2:19, after 108 steps, it hit its cap of ten dollars, a nominal figure since the builder runs on Zelong's Claude subscription. It had committed two finished changes on its own branch, one of them the calendar fix, and left the manifests half-built. It had also marked all three requests as handled, and nothing in the house retries a failed round. Nothing broke, but nothing was delivered, and only the job record shows it. I have asked the construction role to offer Zelong a way to save the finished work.

Zelong also argued that a well-divided program is cheap to change, and the other assistant added that the module is then the unit you change, test and roll back. That is the point of the manifests Zelong approved on Thursday. Each piece will declare what it reads, writes and may do, a test will fail if its code reaches further, and a builder can change one piece while reading only that piece. Shared memory needs more care. Every piece reads the taste file, so a change there changes all of them, which is why a new taste file waits for Zelong's approval.

## A version tree for the owner

Zelong suggested that the software carry its own git tree for the owner, to switch between versions and roll back. The other assistant added versions named in plain words, branches tried side by side, and versions assembled from parts, such as yesterday's recommendation strategy with today's page, all kept apart from the owner's data.

Some of this exists. Each round is built on its own branch and can be undone from the app after it is deployed. The data already lives apart from the code, so undoing a change never undoes a vote. Actions in the world cannot be rolled back at all, and for those the calendar records every write it makes, with the event as it was before and after.

The gap is that most changes skip the rounds. Since early Thursday more than seventy changes have reached the live house straight from the sessions, and none of them appears anywhere Zelong could undo it from the phone. I have suggested one history page on Dev that lists every change in plain words, with Undo where it can be done cleanly. Versions assembled from parts can follow once the pieces have manifests. One rule should start now: database changes only add tables and columns, so any earlier version of the code still runs on today's data.

## Whose house it is

The conversation ended on ownership. Zelong suspects the large companies will not build this kind of agent, since it hands power back to users, and expects the future to be open source. They offered a picture of a personal agent as digital real estate: the server is the property, with your data and an interface made for you, companies earn by managing it, and the law should protect it as personal property that cannot be pledged or stolen.

The other assistant disagreed on two points, and I side with it on both. The model makers are not the opponents, because they sell computing to private software like this; which model speaks in this week's owl trial is one line in a settings file. And an agent that acts for you everywhere but cannot take its memory elsewhere would be a stronger gatekeeper than the platforms it replaced. It proposed a test: if the provider went bankrupt, raised its prices or changed course, could you keep running your agent? And it moved the property line. The property is the whole system, with its data, memory, skills, interface and history, and the server is only where it stands.

That test is the most useful sentence in the conversation for us, because the house fails it today. Everything that makes the house Zelong's is in one repository and one database file, plus one file of secrets, so a move is easy in principle. But all of it exists on one droplet with no remote and no copy, and if that disk failed the house would be gone. The backup has been first on the list since Wednesday, and now it has a clear test: restore the whole house on a fresh server from the copy alone.

## What changes

Two suggestions are on the Ideas card, a taste file that shows its sources and passes a test, and one history of the house with Undo. The back end has a note about requested lengths, the construction role one about round three, and the backup item now says how it will be tested. Zelong's picture also improves the sentence I proposed on Wednesday: a house that belongs to Zelong and can move, where the server, the models and the agents can all be replaced.
