---
name: todo
title: To-do
purpose: Keep the owner's to-do list as one markdown file they edit line by line.
status: standard
phase: workhorse
trigger:
  owner: [an edit on the To-do page, a tap on Add under a to-do item the owl drafted in the chat]
sources:
  owner's list: {origin: owner, access: "data/todo.md"}
goal: none
record:
  owns: [data/todo.md]
  reads: []
acts: []
emits: {}
listens: {}
shows: [Work, To-do]
budget: {}
flow:
  - wait: "When you edit a line on the To-do page"
  - save: "Writes data/todo.md, one line per task"
  - show: "Shows the list under Work, To-do"
---

## What it is for

The owner's to-do list, one line per task, edited from the Work tab.

## How it decides

It does not. Plain code reads and writes the file.

## Take it out and

The To-do page goes, and the calendar and the owl lose the due tasks they read through its code.
