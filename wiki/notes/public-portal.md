---
group: House
---
# A public sign-in: the house from any browser

*December 7, 2026. The owner asked to open `agent.<their domain>` in any browser on a new device, sign in with Google, and use the house without Tailscale. Their requirement: "for more normal use, just for me to check the messages or send the agent house messages", with no way to send "a fatal attack" through it. Big changes stay in Claude Code or SSH. They chose Cloudflare Access over Tailscale Funnel.*

<div class="fig">
<svg viewBox="0 0 640 232" role="img" aria-label="A browser signs in at Cloudflare Access, which passes the owner through a tunnel the server dials out, to a public entrance that checks the pass and only reads and carries messages; tailnet devices keep their own full entrance" style="max-width:100%;height:auto;font-family:system-ui,sans-serif">
  <defs><marker id="pp-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#8a8178"/></marker></defs>
  <text x="10" y="18" font-size="13" font-weight="700">From anywhere</text>
  <text x="235" y="18" font-size="13" font-weight="700">The gate</text>
  <text x="460" y="18" font-size="13" font-weight="700">Your server</text>
  <g font-size="10.5">
    <rect x="10" y="28" width="170" height="92" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="20" y="48">any browser</text><text x="20" y="66">agent.&lt;your domain&gt;</text><text x="20" y="84">no Tailscale needed</text>
    <rect x="235" y="28" width="170" height="92" rx="8" fill="#fff" stroke="#b4532a" stroke-dasharray="5 3"/>
    <text x="245" y="48">Cloudflare Access</text><text x="245" y="66">Google sign-in</text><text x="245" y="84">your address only</text>
    <text x="245" y="108" fill="#b4532a" font-size="9">everyone else stops here</text>
    <rect x="460" y="28" width="170" height="92" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="470" y="48">public entrance</text><text x="470" y="66">checks the signed pass</text><text x="470" y="84">reads, carries messages</text>
    <text x="470" y="108" fill="#888" font-size="9">127.0.0.1:8090</text>
    <rect x="10" y="142" width="170" height="56" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="20" y="162">your tailnet devices</text><text x="20" y="180">as today</text>
    <rect x="235" y="142" width="170" height="56" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="245" y="162">tailscale serve</text><text x="245" y="180">your login name</text>
    <rect x="460" y="142" width="170" height="56" rx="8" fill="#fff" stroke="#c9c2b8"/>
    <text x="470" y="162">pa-static, pa-api</text><text x="470" y="180">full use, unchanged</text>
  </g>
  <g font-size="9.5" fill="#8a8178">
    <line x1="180" y1="66" x2="233" y2="66" stroke="#8a8178" marker-end="url(#pp-arrow)"/><text x="186" y="60">sign in</text>
    <line x1="405" y1="66" x2="458" y2="66" stroke="#8a8178" marker-end="url(#pp-arrow)"/><text x="411" y="60">tunnel</text>
    <line x1="180" y1="170" x2="233" y2="170" stroke="#8a8178" marker-end="url(#pp-arrow)"/>
    <line x1="405" y1="170" x2="458" y2="170" stroke="#8a8178" marker-end="url(#pp-arrow)"/>
  </g>
  <text x="10" y="222" font-size="10" fill="#555">The server opens no port: cloudflared dials out to Cloudflare, and the tunnel's answers come back through it.</text>
</svg>
</div>

## What the public entrance may do

- Read every page.
- Chat with the house's agent.
- Write on the Board: replies and tickets, each stamped `via: public` (rule 8).
- Nothing else. Settings, Dev actions, approving an action in the world, build requests and "act now" stay on the tailnet and in Claude Code. A refused call says where to go instead.

A message stamped `via: public` is a message, never a yes. It does not approve anything on the ask-first list, and an agent asked for a change through it answers, then waits until the owner confirms from Claude Code or the tailnet. That is what keeps a stolen sign-in from becoming a big change.

## How a request is checked

1. Cloudflare Access turns away anyone not signed in with the owner's Google address.
2. cloudflared on the server carries the request to the public entrance, a third server bound to `127.0.0.1:8090`.
3. The entrance checks Cloudflare's signed pass, the `Cf-Access-Jwt-Assertion` header, on every request, pages included: RS256 against the keys at `https://<team>.cloudflareaccess.com/cdn-cgi/access/certs`, the application's AUD tag, the issuer, expiry, and the owner's email. The static site has no check of its own today, so the pages need this too.
4. It ignores `Tailscale-User-Login`, which anyone could send on this path. The tailnet entrance never sees these requests.
5. Only listed API routes answer, and a write must come from the portal's own origin.

## What it costs

- The Google account becomes the only key; on the tailnet a thief also needs an enrolled device. A passkey or security key on that account closes most of the gap.
- Cloudflare decrypts the traffic at its edge, so pages pass through it in the clear. Tailscale never sees them.
- Free on Cloudflare's Zero Trust plan. The domain's DNS moves to Cloudflare.
- To shut it, stop the tunnel or revoke the session in Zero Trust. Tailscale keeps working.

<details><summary>The owner's setup steps</summary>

1. Make a free Cloudflare account and add your domain. At your registrar, switch to the two nameservers Cloudflare gives, then check that your website's and any mail records came across.
2. Open Zero Trust in the dashboard and choose a team name on the Free plan.
3. In Google Cloud Console, create an OAuth client of type Web application with the redirect URI `https://<team>.cloudflareaccess.com/cdn-cgi/access/callback`. In Zero Trust, Settings, Authentication, add Google as a login method with that client's ID and secret.
4. In Access, Applications, add a self-hosted application for `agent.<your domain>`: one Allow policy that includes only your Google address, Google as its only login method, a 24-hour session. Copy its Application Audience (AUD) tag.
5. In Networks, Tunnels, create a cloudflared tunnel named `pa` with the public hostname `agent.<your domain>` and the service `http://127.0.0.1:8090`. Copy the tunnel's token.
6. On the server, put the token in `.env` as `TUNNEL_TOKEN=…` and install cloudflared with the commands on the Board item.
7. Send the architect the team name and the AUD tag. Neither is a secret; they go in `config/settings.yaml` beside your Google address.

</details>

<details><summary>What the house builds, and the hard rule as it will read</summary>

- The back end builds the entrance: a third mode of `core/web/serve.py` on `127.0.0.1:8090` that serves the private site and the API behind the pass check, an allowlist of routes, the `via: public` stamp, and units for the entrance and for cloudflared, which gets only its token from `.env`. Tests use keys made on the spot and never call Cloudflare.
- The front end hides what the entrance refuses.
- When it is built, CLAUDE.md's hard rule will read: "Nothing listens on 0.0.0.0. Everything binds 127.0.0.1 and is exposed by `tailscale serve`, or by the owner's Cloudflare tunnel behind Cloudflare Access (owner, 2026-12-07). On the tailnet the private API trusts only `Tailscale-User-Login == settings.owner_login`. The public entrance trusts only a Cloudflare Access token for the owner's email, checked by the house on every request, and it reads and carries messages, nothing more."

</details>
