# wiki/ — the owner's pages

Owner content, versioned with the home. The `wiki` furniture (`apps/wiki/`) renders every file here into the private
site. The bottom bar has two buttons for it: **Lab** (recipes, beside the fridges), **Wiki** (knowledge documents: devices, more kinds later) and **Dev** (the
house's own writing and records: blog, notes, diary, history, team). Each sub-folder is a tab in its section; a tab appears
once its folder has a file. Which section a kind belongs to is `SECTION` in `apps/wiki/content.py`; pages live at
`<section>/<kind>/`.

| folder | section · tab | file | renders as |
|---|---|---|---|
| `recipes/` | Lab · Recipes | `<slug>.yaml` | a process recipe: step cards (what each step sets) + the full step × parameter grid |
| `devices/` | Wiki · Devices | `<slug>.md` + pictures | a device page in Markdown; the first `# heading` is its title; pictures beside it (`ats-flux-map.png`) are copied next to the page, so `<img src="ats-flux-map.png">` works; a `<figure class="fig">` gets a white backdrop and opens full size on a tap |
| `blog/` | Dev · Blog | `<YYYY-MM-DD>-<slug>.md` | an article: YAML frontmatter `title`, `date`, `author`, `summary`, then one `# H1` and `##` sections; the index lists newest first; the page links Notes the text mentions by title |
| `notes/` | Dev · Notes | `<slug>.md` | a Markdown page; the first `# heading` is its title. Notes are grouped into sub tabs by `notes/groups.yaml`, or by `group: <Name>` in a note's own frontmatter (a first block between `---` lines); unlisted notes go under Other. Code blocks get a Copy button, for prompt templates |
| `diary/` | Dev · Diary | `<YYYY-MM-DD>.md` | one entry a week, written Sunday night by `apps/diary` (nightly before 2026-11-24); the tab groups entries by week, older daily ones folded (edit or delete freely) |
| (database) | Dev · History | `briefings` table | the house's own records, read-only, in two sub tabs: Changes (every change from git, a two-week chart by role, one folded card per day, agents' bookkeeping hidden by default, Undo where clean) and Briefings (every morning briefing as an article with a Listen button) |
| (`agent/team/`) | Dev · Team | `<role>/{charter,memory,log}.md`, `notes/*.md` | read-only directory of the agents' memory: member cards, then per role Overview, Memory, Handoffs (newest first) and Notes (see `agent/team/README.md`) |

Private only: nothing here is copied into the public site. Edit by hand or by asking the agent; `make site` rebuilds.

## Recipe file

```yaml
title: Ox-gen etch                 # page title (what you call it)
summary: one line shown in the list
tool: Oxford Instruments ICP300 #1
recipe: S088 …                     # name as saved on the tool
revision: 7
tag: Edit-Ar-Cl2-O2
author: Linqs
saved: 2026-11-09 10:57
duration: 31m 15s                  # the tool's estimate
parameters:                        # grid rows, in the tool's order; alarm = the tolerance shown beside the name
  - {key: apc, name: APC, alarm: "± 1.00e-3 Torr"}
steps:                             # grid columns, in order
  - name: O2 descum
    time: 1 min                    # a timed step …
    # stabilise: {min: 5 s, max: 1 min}   # … or a stabilise phase
    set:                           # only what the step changes; anything missing is "Unchanged"
      apc: Pressure 20.0 mTorr               # a string …
      table_rf: {Power demand: 20.0 W, Tol time: 30.00 s}   # … or label → value pairs
      icp_amu: {Auto park: "", C1: 53.4 %}   # an empty value shows the label alone (a mode)
extras:                            # optional: things beside the steps (toolbox entries, pump-out)
  - {name: Pump out, note: …, set: {…}}
notes: |                           # optional Markdown
```
