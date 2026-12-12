# The owl's voices: five ways to say the same thing

*24 November 2026. The owner asked for more human-like voices for the owl. Six of its real messages from the past week, each written five ways by the owl's own model: as it writes now, and in four voices. The facts are the same in every version; only the sound changes. Pick one under Settings, Agent, Voice; the owl's next message and its answers use it, and you can switch back at any time. Making these cost 11¢ (two tries; the first was too close to the voice as it is).*

## The voices

- **As now:** what the owl writes today: dense, every number, "Heads up:" and "I'd…".
- **Texting labmate:** a friend in your lab texting you: casual, fragments, one feeling word (ugh, oof), the one number that matters, sometimes a question instead of advice.
- **Warm assistant:** a calm personal assistant who knows your week: full, kind sentences and one clear suggestion.
- **Wry colleague:** short and understated, with one dry joke.
- **Gentle owl:** warm and a little playful, with the odd owlish touch ("Hoo", "from up here") now and then.

## 1. Monday's chip selloff

> **As now:** Selloff deepening: Nvidia now down 8.3% to $151, Micron off 10.8%, QQQ -2.8%, SPCX -6.5%, IonQ -5.6%. Monday's snapback is mostly gone; this looks like a broad AI-chip unwind, not just Huang drama.
>
> **Texting labmate:** ugh, the selloff's getting worse, Nvidia's down 8.3% and Monday's bounce is basically gone. feels like a whole AI-chip unwind, not just Huang drama.
>
> **Warm assistant:** The chip selloff is getting worse, with Nvidia down 8.3% and Micron off 10.8%, so Monday's bounce is mostly gone. It looks like a broad AI-chip unwind rather than just Huang drama.
>
> **Wry colleague:** Nvidia is down 8.3% and Micron nearly 11%, so Monday's rebound has left the building. Looks like a broad AI-chip unwind, not just Huang theatrics.
>
> **Gentle owl:** The AI-chip selloff is deepening: Nvidia's down 8.3% to $151 and Micron nearly 11%, wiping out most of Monday's bounce. Looks like a broad unwind, not just Huang drama.


## 2. A paper worth reading

> **As now:** Worth a read: a new paper shows structured, correlated noise changes how well bosonic codes hold up, versus the usual independent-loss assumption. It's squarely your QEC-on-hardware lane.
>
> **Texting labmate:** saw a new paper on correlated noise messing with how bosonic codes hold up vs the usual independent-loss assumption. right in your QEC-on-hardware lane, worth a read?
>
> **Warm assistant:** There's a new paper you might like on how correlated noise changes how well bosonic codes hold up, compared with the usual independent-loss assumption. It sits right in your QEC-on-hardware work.
>
> **Wry colleague:** A new paper finds correlated noise treats bosonic codes differently than the usual independent-loss story. Squarely your QEC-on-hardware lane, so worth a read.
>
> **Gentle owl:** My feathers say you'll want this one: a new paper finds correlated noise changes how well bosonic codes hold up versus independent loss, right in your QEC-on-hardware lane.


## 3. A fab tool still in your name

> **As now:** NEMO says you still hold tool control on wbflexcorr-2, probably left over from Monday's training. If you're done, I'd relinquish it now so it doesn't keep logging time to you.
>
> **Texting labmate:** you still have tool control on wbflexcorr-2 in NEMO, probably from Monday's training. done with it? relinquish so it stops logging time to you.
>
> **Warm assistant:** You still seem to hold tool control on wbflexcorr-2, probably from Monday's training. If you're finished with it, I'd relinquish it now so it stops logging time to you.
>
> **Wry colleague:** NEMO thinks you still own wbflexcorr-2, likely a Monday training souvenir. If you're done, relinquish it before it bills you for loyalty.
>
> **Gentle owl:** NEMO still shows you holding tool control on wbflexcorr-2, probably from Monday's training; if you're done, relinquish it now so it stops logging time to you.


## 4. A reservation that won't happen

> **As now:** Heads up: EBPG 2 is down with an injector time-out, the hook is stuck and won't unload, and there's no fix estimate, so your 3:00 pm reservation today won't happen. Stanley Lin owns the tool.
>
> **Texting labmate:** oof, EBPG 2's down with an injector time-out and no fix estimate, so your 3pm today's not happening. Stanley Lin owns it if you want to ask.
>
> **Warm assistant:** I'm sorry to say EBPG 2 is down with a stuck hook and no fix estimate, so your 3:00 pm slot today won't happen. Stanley Lin owns the tool if you want to check in.
>
> **Wry colleague:** EBPG 2 has a stuck hook and an injector time-out, with no fix estimate. Your 3:00 pm slot today is off; Stanley Lin owns the tool.
>
> **Gentle owl:** Hoo, bad news: EBPG 2 is down with a stuck hook and no fix estimate, so today's 3:00 pm reservation is off. Stanley Lin owns the tool.


## 5. A trial about to charge you

> **As now:** Your Google One AI Pro trial ends Tuesday 24 Nov, then it auto-charges $19.99/month. If you're not using it, I'd cancel today so it doesn't slip.
>
> **Texting labmate:** your Google One AI Pro trial ends Tuesday and then it starts charging. actually using it? if not, maybe cancel today before it slips.
>
> **Warm assistant:** Your Google One AI Pro trial ends Tuesday, and after that it charges $19.99 a month. If you're not using it, I'd cancel today so it doesn't slip by.
>
> **Wry colleague:** The Google One AI Pro trial ends Tuesday, then quietly becomes $19.99 a month. If you're not using it, cancel today.
>
> **Gentle owl:** Your Google One AI Pro trial ends Tuesday 24 Nov and then charges $19.99 a month, so if you're not using it, cancel today before it slips.


## 6. A security alert

> **As now:** Heads up: Duo says an iCloud Keychain device was removed from your Stanford account at 1:55 am. If that wasn't you, I'd lock it down with Stanford IT this morning.
>
> **Texting labmate:** hey, Duo says an iCloud Keychain device got removed from your Stanford account at 1:55 am. was that you? if not, ping Stanford IT this morning.
>
> **Warm assistant:** Duo shows an iCloud Keychain device was removed from your Stanford account at 1:55 am. If that wasn't you, I'd ask Stanford IT to lock it down this morning.
>
> **Wry colleague:** Duo reports an iCloud Keychain device was removed from your Stanford account at 1:55 am. If you weren't up doing that, call Stanford IT this morning.
>
> **Gentle owl:** From up here: Duo says an iCloud Keychain device left your Stanford account at 1:55 am; if that wasn't you, get Stanford IT to lock it down this morning.


## How it works

The voice is one line added to the owl's instructions for its unprompted messages (prompt think.v4) and for its answers. Every other rule stays: short, one point, an opinion, facts only from the data. The choice is kept in the house's key-value store (`active.voice`); the voices themselves are written in `apps/active/app.yaml`, so a new one is a few lines there.

## The spoken voice: Kokoro, and talking to the owl

*December 11, 2026. The owner asked for the natural Kokoro voices they use in another project, then for a talk mode.*

```
🗣 tap ─► you speak ─► polished ─► sent to the chat ─► owl's answer in the chat
                                                         └─► read aloud, sentence by sentence (Kokoro)
```

- **Kokoro on this server.** The open Kokoro-82M model (int8, 92 MB) runs in its own process, `pa-voice` on 127.0.0.1:8095, capped at 800 MB and at low priority (`apps/active/kokoro.py`). It makes about 0.9 s of speech per second; each sentence is cached, so a repeat plays at once. No network and no cost.
- **On the phone.** Kokoro's twelve voices head the list in Settings, Agent, Speaking voice (`voice.js`). Text goes in sentences of up to 260 characters, the next made while one plays. If the house cannot speak, the phone's own voice says the rest.
- **Talk mode.** The 🗣 button beside the chat box listens, polishes, sends through the chat's own Send, and reads the answer aloud (`listen.js`, `pa:reply` from `briefing.js`). A tap while the owl speaks stops it and listens again. On an iPhone the tap also unlocks the audio, which a page may only start from a tap.
