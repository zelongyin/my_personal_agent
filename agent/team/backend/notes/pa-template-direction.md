---
name: pa-template-direction
description: Owner's 2026-11-10 decisions for making ~/pa a forkable "personal agent" template; what is done and what is next
metadata:
  type: project
---

On 2026-11-10 the owner agreed to plan a GitHub-publishable template: name stays "Zelong’s agent" but is config (`settings.yaml owner.agent_name`), MIT license at publication, **do not publish yet** (wants more ideas and lab-mate feedback first), onboarding = a `/setup` Claude Code skill interview, many doors (web app now, Claude during development, Slack/Telegram later; Tailscale is just the easy access path). Done: owner config + Jinja globals, `make doctor` (core/doctor.py), profile.example.md, CLAUDE.md, `.claude/skills/setup`. Plan with ordered next steps: `agent/PLAN_template_2026-11-10.md`.

**Why:** these are owner decisions, not derivable from code; the public repo must start from a fresh history (current history holds profile.md, email, tailnet host).
**How to apply:** when adding anything, keep it owner-neutral (read `settings().owner`), optional per furniture, and listed in `core/doctor.py NEEDS`. See [[pa-phase1-status-2026-11-09]].
