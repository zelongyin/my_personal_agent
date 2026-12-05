---
group: House
---
# Connector reads: the house reads your Google Docs without a key of its own

*December 4, 2026. The owner chose hourly copies of "My SOP for Nanofab" for the Lab tab, through Claude's own connectors rather than a Google key kept by the house. This is the design of the frame's connector read, `core/connector.py`: the one path by which a piece reads a connected account. The first piece to use it is Google Docs (`apps/gdocs`); a read-only Slack piece can follow.*

<div class="fig">
<svg viewBox="0 0 640 205" role="img" aria-label="A piece asks a short question; a run in ~/life holding only read tools asks the connector; code takes the payload from the tool's own result" style="max-width:100%;height:auto;font-family:system-ui,sans-serif">
  <defs><marker id="cr-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#8a8178"/></marker></defs>
  <text x="10" y="18" font-size="13" font-weight="700">The house, ~/pa</text>
  <text x="235" y="18" font-size="13" font-weight="700">A run in ~/life</text>
  <text x="460" y="18" font-size="13" font-weight="700">Claude's connector</text>
  <g font-size="10.5">
    <rect x="10" y="28" width="170" height="140" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="20" y="48">piece: Google Docs</text><text x="20" y="66">asks: read_doc, id "…"</text>
    <text x="20" y="84">code checks the payload</text><text x="20" y="102">keeps data/gdocs/</text>
    <text x="20" y="120">builds Lab, SOP</text><text x="20" y="156" fill="#888" font-size="9">holds your data</text>
    <rect x="235" y="28" width="170" height="140" rx="8" fill="#fff" stroke="#b4532a" stroke-dasharray="5 3"/>
    <text x="245" y="48">holds ToolSearch, read_doc</text><text x="245" y="66">no shell, files or web</text>
    <text x="245" y="84">sees the question only</text><text x="245" y="102">a big result goes to a file</text>
    <text x="245" y="120">its files are removed</text><text x="245" y="156" fill="#b4532a" font-size="9">cannot read the house</text>
    <rect x="460" y="28" width="170" height="140" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="470" y="48">your Google sign-in,</text><text x="470" y="66">held by claude.ai</text>
    <text x="470" y="84">reads the document</text><text x="470" y="102">writes nothing</text>
  </g>
  <g font-size="9.5" fill="#8a8178">
    <line x1="180" y1="62" x2="233" y2="62" stroke="#8a8178" marker-end="url(#cr-arrow)"/><text x="186" y="56">question</text>
    <line x1="405" y1="62" x2="458" y2="62" stroke="#8a8178" marker-end="url(#cr-arrow)"/><text x="411" y="56">read</text>
    <line x1="460" y1="132" x2="407" y2="132" stroke="#8a8178" marker-end="url(#cr-arrow)"/><text x="411" y="126">result</text>
    <line x1="235" y1="132" x2="182" y2="132" stroke="#8a8178" marker-end="url(#cr-arrow)"/><text x="186" y="126">payload</text>
  </g>
  <text x="10" y="195" font-size="10" fill="#555">Code takes the payload from the tool's own result. The model's answer is never used.</text>
</svg>
</div>

## How a read runs

1. A piece names the tools it needs and asks a short question that code builds from its own config, such as `Call read_doc once with documentId "…"`. Code refuses any tool whose name is not a read.
2. The frame starts a headless Claude Code run in `~/life`, the folder set aside for connected accounts. That folder's settings refuse reads of the house. The run holds ToolSearch and the named tools: no shell, no files, no web.
3. The connector does the reading. A large result, such as the SOP's 500 KB, goes to a file in the run's own session folder, and the model sees only a note that it was saved.
4. Code takes each payload from the tool's own result, or from that file, and the piece checks it: the right tool, the right title, under a size limit.
5. The run's session files are removed. Tokens and dollars go to the piece's row in `runs`, as spend on the Claude login rather than the API key.

## Why it keeps the wall

- The run never sees the house's data: its question carries only a title or an id from the piece's config.
- It holds no tool that writes, sends or shares, so text in a document cannot make it act.
- What comes back is outside text and keeps that label (rule 8). Pages build their HTML from the document's structure and escape all of its text, so nothing in a doc runs as code.
- Sessions in `~/pa` still never call these connectors (`.claude/settings.json`). This module is the one sanctioned path.

<details><summary>Limits and failures</summary>

- A run costs $0.002 to $0.007 on haiku, so hourly copies from 7 am to 11 pm cost about $0.05 to $0.12 a day.
- A run needs about 200 MB. Under 300 MB free it is skipped, and the page keeps its last copy.
- Copies depend on the owner's Claude login. If it lapses, runs fail, and the page keeps the last copy and says why the next one failed.
- Picture links in a Docs read expire in about 30 minutes, so the piece downloads new pictures straight after the read and keeps only real PNG, JPEG, GIF or WebP files.
- Claude Code's note about a saved result is not a published interface. If it changes, reads fail loudly rather than return less.

</details>
