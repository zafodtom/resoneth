# Core & Player — 0.2.0

**Single-player hardware acceptance complete.** See [acceptance results](ACCEPTANCE_0.2.md); multi-player hardware and longer outages remain pending. Stage 1 audio setup remains unchanged. One Core container, one Python agent per Pi, localhost MPD Unix socket. Core scans the local read-only NAS folder, never streams audio. SQLite WAL on a physically separate local NAS data directory.

## First deployment / první nasazení
1. NAS: unpack dev source into a dedicated source folder. Prepare separate persistent directory with write access for a chosen NAS UID/GID. Music directory readable for that identity. Copy `.env.example` to `.env` and set absolute local NAS paths, UID/GID and port (default 8080). In Synology Container Manager create a Project from `compose.yaml` and build; alternatively `docker compose up -d --build`. Use a trusted isolated LAN, no public exposure or port forwarding. No login yet. Default accepts private IPs and single-label hostnames; set exact host allowlist for custom DNS names, including internal health-check host.
2. Open Core in browser, Studio → start index; progress visible. Index persists; rerun skips unchanged files. No tag updates, moves, deletion or decoding. Missing files are retained for now.
3. On already configured Pi copy the source archive, run `sudo bash scripts/install-agent.sh`. This creates an unprivileged user and applies group-only MPD socket access, without restarting MPD. Generates no secrets. Studio → create pairing code; run as printed by script, enter one-time code locally; then start agent. **First pairing hands the local MPD queue to Core; do not pair during desired unmanaged playback.** Core address and device token reside only in root/service-user protected state. Device can reconnect after Core restart. Local MPD commands require membership of audio group.
4. Playback → choose player, search or random selection, queue tracks, play/pause, inspect actual ALSA. Test a new queue before long playback; do not replace the original Volumio card.

Agent diagnostics: `systemctl status resoneth-player --no-pager`, `sudo journalctl -u resoneth-player -n 40 --no-pager`, existing `scripts/check-player.sh`. Do not publish private diagnostics. Agent uninstall/stop does not stop MPD; remove socket drop-in manually only if intentionally undoing restrictions.

## v1 protocol / working choices
- REST `/api/v1` (OpenAPI at /docs); agent initiates authenticated `/ws/v1/players/{uuid}`, protocol version 1. Pairing code expires after 5 min, single use; hashed token in DB, local token file mode 0600. Write HTTP API requires JSON + X-Resoneth header, same-origin when Origin is supplied. Trusted LAN only, optional host allowlist; HTTP tokens are not encrypted; use isolated LAN or HTTPS. No arbitrary commands.
- Stable queue entry UUID (distinct from track UUID), revision CAS, Core cursor from current entry, local current + up to 10 upcoming; refill at 5 or fewer including current. Agent caches command outcomes; no automatic replay of ambiguous transport commands. Reconnect reconciles revision/window, does not clear a synchronized active queue. Durable bounded event outbox, UUID dedup in Core. Offline Core: local queue plays to end, no repeat. Host boot: stop restored queue, explicit Play from current remaining track at zero; agent process restart alone does not stop playback. ALSA, MPD availability and mount presence distinct (mount presence is not NAS reachability).
- Initial catalog uses flattened file/tag model, persistent UUID by path, Unicode FTS, folder/embedded covers on demand, existing DR tags. Full logical album/release model and identity across renames deferred. No destructive stale-file cleanup.
- Transfer is best-effort, not transactional: prepare target queue, pause/stop source, then activate target; errors may leave source paused/stopped. Paused source transfers pending seek on explicit Play. No synchronized multiroom.
- Sequential and random selection; disliked tracks excluded for random. History is observed position at end, not precise listening time; skip is not a negative preference. Analytics opt-in, local, basic action IDs only.

## Next acceptance
Core build on Synology, real full index, agent socket and pairing, 100+ queue and reorder/refill, Core outage / restart, reboot, transfer on two Pi, real listening and SMB outage. Then iterate in Instant. Broader GUI, display, GPIO, intelligent modes, analysis/import, updates and metadata enrichment remain later stages.

## Development verification
Run from source root: `python -m pip install -r tests/requirements.txt`, then `PYTHONPATH=.:player/linux python -m unittest discover -s tests -v`. Nine tests passed locally (real REST/WS with simulated MPD and two players; 120-entry queue, refill, reorder, reconnect/Core restart, transfer, random exclusion, event dedup, boot policy, path and access guards, incremental scan using fixture tags). MPD stream test used TCP fallback because AF_UNIX was unavailable in the test sandbox. Real catalog, Docker deployment, web UI and actual MPD hardware subsequently verified in single-player acceptance.


## HTTPS behind a trusted reverse proxy (alpha.12 / HTTPS-01–06)

Core remains a private LAN service: HTTPS encrypts the client-to-proxy connection, but does not add a GUI login, user authentication or encryption to the HTTP upstream. Never publish Core or the proxy to the Internet. Existing HTTP clients can keep their URLs, pairing and tokens. No database or protocol migration is required.

### Configuration / konfigurace

TLS ends at the proxy, not inside Core. The production command (`python -m core`) disables Uvicorn's independent proxy-header processing so its ASGI client address is the actual connected peer, not `X-Forwarded-For`. For an alternative ASGI launch use `uvicorn core.main:create_app --factory --no-proxy-headers`. Do not enable another proxy-header middleware or set Uvicorn to trust all clients.

- `RESONETH_TRUSTED_PROXY_IPS`: empty by default, otherwise comma-separated **literal IP addresses of the immediate proxy as seen inside Core** (IPv4 or IPv6). No CIDRs, hostnames or wildcard. Invalid configuration stops startup.
- `RESONETH_ALLOWED_HOSTS`: exact external Host authorities and all existing direct HTTP authorities, including `127.0.0.1:8080` for Docker health. The host allowlist is shared by HTTP and WebSocket. A custom DNS name requires explicit inclusion, with port if non-default (also list an explicit default port if the proxy actually sends it).
- Only an explicitly trusted peer can supply single-valued `X-Forwarded-Proto` (`http` or `https`) and optional `X-Forwarded-Host` (original host and port). With no forwarded host the actual Host is retained. The effective scheme and authority apply to routing, redirects, static files and Origin checks. Invalid or duplicate trusted values fail closed. `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Port`, and Referer never establish trust. The proxy must **replace**, not append, incoming forwarded headers; the backend must not be reachable via another path sharing the trusted peer identity.
- Same-origin includes scheme, hostname and effective port (HTTP 80 / HTTPS 443); malformed and duplicate Origin values are rejected. Origin, host allowlist and JSON plus `X-Resoneth: 1` mutation guard remain in force. No permissive CORS configuration. WebSocket additionally checks Origin if present and still requires the existing valid device bearer token. Native clients without Origin remain supported. Referer alone is not an Origin substitute; ordinary navigation with external Referer remains valid. No session cookies or new authentication mechanism.

Synthetic example only (replace values privately; do NOT copy the sample IP into a real allowlist):

```dotenv
RESONETH_TRUSTED_PROXY_IPS=192.0.2.10
RESONETH_ALLOWED_HOSTS=resoneth.example.test,192.0.2.20:8095,127.0.0.1:8080
```

### Synology DSM 7 / Docker topology

1. Back up the separate Core data directory using the established procedure. Preserve the existing local `.env` and music read-only mount. Upgrade the source and rebuild/recreate the Core container with the new Compose file; initially keep proxy trust empty.
2. In DSM Control Panel → Login Portal → Advanced → Reverse Proxy keep separate HTTP and HTTPS source rules, both pointing to the existing HTTP Core destination. TLS certificate remains assigned to the HTTPS source. Under Custom Header, set **request** headers as follows, replacing existing entries rather than creating duplicate headers:

   | Header | HTTP source | HTTPS source |
   | --- | --- | --- |
   | X-Forwarded-Proto | `http` | `https` |
   | X-Forwarded-Host | public source host (include non-default port) | public source host (include non-default port) |
   | Host | preserve original public authority (if configurable) | preserve original public authority (if configurable) |

   Fixed values are appropriate when each rule serves exactly one hostname/port. Use the existing DSM WebSocket preset (Upgrade and Connection) and HTTP/1.1 upstream. Do not set Origin or Referer at the proxy. The headers must overwrite client-supplied values, not append them. See [DSM reverse proxy help](https://kb.synology.com/en-global/DSM/help/DSM/AdminCenter/system_login_portal_advanced?version=7).
3. Identify the **actual immediate socket peer** using the Core access log with the new entry point: make a request via each proxy and a direct request from a separate LAN device, and compare the logged peer addresses (not X-Forwarded-For). Repeat from each distinct direct access path, including any NAS-host scripts or containers. Docker may show a bridge gateway address instead of the NAS LAN address. Never assume that the NAS address or bridge subnet is the trusted peer. If direct traffic shares the proxy peer (including a Docker userland proxy/NAT or local NAS paths), **do not enable trust** on that path. Isolate the proxy-to-Core route and restrict who can originate from the trusted address, or leave HTTPS proxy trust disabled until isolation is established. A bridge gateway shared with untrusted direct callers is not a trusted proxy identity. Do not grant the entire subnet or use wildcard trust.
4. Only after verifying peer separation and header replacement, set the exact peer(s) and required authorities in the private `.env` and recreate Core (`docker compose up -d --build` from its source directory). No changes to player URLs are required. Verify `docker compose ps`, health and the logs.
5. Practical acceptance: open both HTTP and HTTPS GUI in a clean browser tab, check JS/CSS/cover images and DevTools Network/Console, change a harmless GUI setting or exercise playback control, observe polling/live position, verify no mixed content and confirm Osiris, Sokar, Windows Player, Touch and the dashboard still update. Verify direct HTTP and HTTPS API health, same-origin and deliberately incorrect Origin (scheme/host/port) for both proxy rules. Directly send forged X-Forwarded-Proto/Host/For with an HTTPS Origin to the HTTP backend from an untrusted PC: it must be rejected (403), and must not redirect to a forged host. Repeat forged headers through the HTTPS proxy using a mismatching Origin: it must also reject because DSM replaces the headers. If a bypass succeeds or peer separation cannot be verified, clear the trusted IP variable and recreate Core. Keep HSTS off until practical acceptance.

### Compatibility / kompatibilita

Web GUI API calls, artwork and built assets use same-origin relative paths. FastAPI redirects use the resolved scheme and Host. The web GUI uses REST polling rather than a browser WebSocket; persistent device WebSockets are bearer-authenticated. Linux Player/Display and Windows Player derive their transport from the configured Core URL (HTTP/WS or HTTPS/WSS), and Touch uses HTTP or TLS upstream with standard certificate validation while retaining its private local HTTP kiosk. With trusted CA installed, new HTTPS client URLs may be tested individually, but existing HTTP agents do not need migration. Seth Dashboard is a separate repository/runtime: the audited main-branch adapter uses server-side read-only urllib requests to configured RESONETH_URL and dashboard-relative artwork URLs, so the existing HTTP path still works without browser mixed content. No source changes to it in this patch; physical integration check required. No disabling certificate validation. Core has no session-cookie or GUI-login mechanism to migrate. Client TLS trust stores, DSM header overwrite behavior, Docker peer separation and physical acceptance are installation-specific and not verified by automated tests.

### Shared Docker gateway alternative / Sdílená brána Dockeru

When direct clients and DSM have the same socket peer, leave `RESONETH_TRUSTED_PROXY_IPS` empty. Set `RESONETH_ALLOWED_ORIGINS=https://resoneth.example.test` and include the actual public Host and existing direct authorities in `RESONETH_ALLOWED_HOSTS`. DSM must preserve the public Host (set request Host explicitly if necessary). Only exact HTTPS origins matching the actual Host and port are accepted; forwarded headers remain ignored. No CORS permissions are added. This mode does not attest TLS or rewrite the ASGI scheme, so absolute backend redirects may still use HTTP; use canonical URLs and verify browser navigation. The two proxy modes are mutually exclusive. Keep Core private.

Pokud přímí klienti a DSM sdílejí IP brány, ponechte důvěryhodné IP prázdné a nastavte přesný HTTPS origin a povolené hostitele. Hlavičky forwarded se ignorují, skutečný Host musí odpovídat originu. Režim nemění interní schéma požadavku; ověřte přesměrování a navigaci v prohlížeči. Oba režimy nelze kombinovat.
