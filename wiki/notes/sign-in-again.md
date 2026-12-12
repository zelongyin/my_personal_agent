---
group: House
---
# When the Claude sign-in runs out: the commands to bring the house back

*December 8, 2026. The house's Claude Code sessions stop when the sign-in expires. These are the commands to run, in order, from your own machine. Nothing here is automatic: an agent cannot sign you in, so this is yours to run.*

## Do it right after you sign in, not hours later

The sessions are only recoverable for a while after the sign-in lapses. Restart the servers in the same sitting, or the windows go and you rebuild them by hand, which is the last section below.

To get ahead of it, run this now and then and note when the login ends:

```
claude auth status
```

## The steps

**1. Get onto the machine.**

```
ssh pa-node-1
```

**2. Sign in again.** Open the URL it prints in a browser, sign in, and paste the code back.

```
claude auth login
```

If it rejects the code, run the same command again. That happened last time and a second run took it.

**3. Attach to the session.**

```
tmux attach -t pa
```

**4. Restart the `~/pa` server.** In that window: `Ctrl+C`, then the up arrow, then Enter. Wait until it says:

```
Connected · my_personal_agent · main
```

**5. Do the same in the `life` window.** `Ctrl+b` then `w` to pick the window, then `Ctrl+C`, up arrow, Enter.

**6. Detach.** `Ctrl+b` then `d`.

**7. On your phone**, open each session and send it a message to bring it back.

## If a window disappears when you press Ctrl+C

Make a new one and start it by hand. `Ctrl+b` then `c` for a new window, then:

```
cd ~/pa          # or: cd ~/life
claude remote-control
```

## What this does not cover

This brings back the Claude Code sessions. It does not restart the house's own timers, which are systemd units and keep running whether or not anyone is signed in. If the hourly SOP copy or another connector job has also stopped, that is a different fault: those run as `pa-*.timer` and `systemctl list-timers` on the machine will show whether they are still firing.

## If the site will not load at all

A different fault, and the quicker one to rule out. If `pa-node-1.tail36af8d.ts.net` gives "This site can't be
reached", check Tailscale on the device you are browsing from before anything else. It dropped once on
2026-12-11 and reconnecting from the tray icon fixed it.

If reconnecting does not, the next suspect is Chrome's Secure DNS, under Settings, Privacy and security,
Security. It bypasses Tailscale's resolver, so `.ts.net` names stop resolving.

Do not test with the raw address `https://100.114.47.71`. It fails even when everything is fine, because
`tailscale serve` answers for the full name only, so it tells you nothing.

From the machine itself, `tailscale status`, `tailscale serve status` and a `curl` of the full URL say whether
this end is healthy. On 2026-12-11 all three were fine and the fault was entirely at the other end.
