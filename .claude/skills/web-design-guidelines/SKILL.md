---
name: web-design-guidelines
description: Review UI code for Web Interface Guidelines compliance. Use when asked to "review my UI", "check accessibility", "audit design", "review UX", or "check my site against best practices".
metadata:
  author: vercel
  version: "1.0.0"
  argument-hint: <file-or-pattern>
---

# Web Interface Guidelines

Review files for compliance with Web Interface Guidelines.

## How It Works

1. Read the pinned rules in `guidelines.md`, next to this file
2. Read the specified files (or prompt user for files/pattern)
3. Check against all rules in `guidelines.md`
4. Output findings in the terse `file:line` format

## Guidelines Source

`guidelines.md` is a pinned copy of `command.md` from
https://github.com/vercel-labs/web-interface-guidelines (commit recorded in `skills-lock.md`).
Do not fetch a newer copy at review time: upgrades are listed by `make update-check` and the owner decides.

## This project

- Pages are Jinja templates, one hand-written stylesheet and vanilla JS (`core/web/shell/`, `apps/*/pages/`).
  Rules written for React/Next (hydration, `nuqs`, `<Link>`, `onKeyDown` props) apply only in their plain-HTML sense.
- No external CDN (BRIEF): skip the `preconnect` rule; fonts, if any, are self-hosted files in `core/web/shell/`.
- Copy is sentence case (see the frontend-design skill), not Title Case.

## Usage

When a user provides a file or pattern argument:
1. Read `guidelines.md`
2. Read the specified files
3. Apply all rules from the guidelines
4. Output findings using the format specified in the guidelines

If no files specified, ask the user which files to review.
