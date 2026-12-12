# Speaking to the owl

*December 7, 2026. The owner asked to speak to the owl as they do in Claude, where the words appear as they talk and the whole message is polished after. They picked option A: the phone's own recognizer, then one pass by Haiku with the house's own words.*

<div class="fig">
<svg viewBox="0 0 640 120" role="img" aria-label="Speak: the phone writes the words live; stop: Haiku fixes misheard names with your words; you check the box and tap Send" style="max-width:100%;height:auto;font-family:system-ui,sans-serif">
  <defs><marker id="v" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0l8 4-8 4z" fill="#8a5a2b"/></marker></defs>
  <g font-size="11">
    <rect x="6" y="30" width="140" height="56" rx="8" fill="#f3ede6"/><text x="76" y="52" text-anchor="middle" font-weight="700">🎤 You speak</text><text x="76" y="70" text-anchor="middle" fill="#666">words appear live</text>
    <rect x="170" y="30" width="140" height="56" rx="8" fill="#e8eef5"/><text x="240" y="52" text-anchor="middle" font-weight="700">The phone hears</text><text x="240" y="70" text-anchor="middle" fill="#666">Apple's recognizer</text>
    <rect x="334" y="30" width="150" height="56" rx="8" fill="#fbe3d6"/><text x="409" y="52" text-anchor="middle" font-weight="700">■ Stop: second pass</text><text x="409" y="70" text-anchor="middle" fill="#666">Haiku + your words</text>
    <rect x="508" y="30" width="126" height="56" rx="8" fill="#f3ede6"/><text x="571" y="52" text-anchor="middle" font-weight="700">You check it</text><text x="571" y="70" text-anchor="middle" fill="#666">tap Send</text>
    <path d="M146 58h22M310 58h22M484 58h22" stroke="#8a5a2b" fill="none" marker-end="url(#v)"/>
    <text x="409" y="104" text-anchor="middle" font-size="9.5" fill="#888">As heard puts the raw words back</text>
  </g>
</svg>
</div>

| Part | What it is |
|---|---|
| 🎤 button | In the owl's chat, a post's thread and the + New sheet; it shows only where the browser can listen |
| Live words | The browser's speech recognition, as the keyboard's own mic uses |
| Second pass | `POST /api/active/voice/clean`: Haiku fixes misheard names, lab tools, research terms and tickers, and adds punctuation |
| Your words | Code builds them each time from the record: people who wrote lately, the calendar's names and tools, the tickers, the taste file |
| As heard | One tap restores what the phone heard, when the pass got something wrong |

**Guard rails.** The pass has one tool, the one that returns the text. The outside words (senders, calendar titles) reach it only as data. If its answer is much longer or shorter than what was heard, code keeps the heard words. Nothing is sent until you tap Send. Each pass costs about $0.0003, recorded with the owl's calls (kind `voice`). No recording is kept.

**If 🎤 does not show**, the phone does not allow listening in the home-screen app; the keyboard's own mic still works. A hosted transcription of the whole recording (option B) can come later if names still go wrong.

## Asking for the microphone

Safari would start the recognizer, get no audio and time out saying "Nothing was heard" (owner, 2026-12-12),
because nothing had ever asked for the microphone: the recognizer does not prompt for it there. The button
now calls `getUserMedia` once before starting, which is what raises the prompt, and stops the track straight
away since only the permission was wanted. A refusal says where to allow it rather than failing silently.

No page can grant itself the microphone. The prompt is the browser's and the owner's, by design, and a site
that could skip it could listen without anyone knowing. Allowing it once for the site is what stops the
asking; on a phone that is aA, Website Settings, Microphone, Allow.

## Log

- 2026-12-07: built (option A).
