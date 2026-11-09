# tailscale serve — private window

Status: **not yet applied** (needs owner approval, BRIEF §11). Proposed commands:

```
sudo tailscale serve --bg --set-path / http://127.0.0.1:8080
sudo tailscale serve --bg --set-path /api http://127.0.0.1:8081
tailscale serve status
```

Result: `https://pa-node-1.tail36af8d.ts.net/` (private PWA) and `.../api/*`, HTTPS by Tailscale, tailnet only.
`tailscale serve` injects `Tailscale-User-Login`; `core/auth.py` requires it to equal `settings.owner_login`.

Verify after applying:
```
curl -sI https://pa-node-1.tail36af8d.ts.net/ | head -1          # from a tailnet device: 200
curl -s https://pa-node-1.tail36af8d.ts.net/api/health            # JSON with last run
curl -s -X POST https://pa-node-1.tail36af8d.ts.net/api/feedback  # from the owner's device: not 403
ss -tlnp | grep -v 127.0.0.1                                      # only sshd on 0.0.0.0
```
Undo: `sudo tailscale serve reset`.
