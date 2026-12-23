# Changelog – XIQ Cloud Agent

Special agent for ExtremeCloud IQ (XIQ) for Checkmk. Newest version first.
Package name: `xiq_cloud_agent`

## 0.4.8 – 2026-12-23 (Checkmk 2.5.0 or newer)

### Security
- The XIQ password is no longer passed as plain text on the command line
  (`Secret.unsafe()`). The server-side call hands the secret to Checkmk, which
  passes a password store reference (`--password-id`); the agent resolves it with
  `cmk.password_store.v1_unstable`. The password no longer shows up in the
  process list. `--password` remains for manual debugging only. No rule changes
  needed, the update is installed over the old version.

## 0.4.7 – 2026-12-23 (Checkmk 2.5.0 or newer)

### New
- Piggyback hosts for switches (option *Piggyback hosts for switches*) now carry
  the same XIQ host labels as the APs: `xIq/device_type` (`switch`), `xIq/model`,
  `xIq/location` and `xIq/connectivity`. Only `libexec/agent_xiq` changed; no rule
  changes needed.

## 0.4.6 – 2026-12-14 (Checkmk 2.5.0 or newer)

### New
- Option **Piggyback hosts for switches** (`--switch-piggyback`) in the rule
  "ExtremeCloudIQ (XIQ) - Special Agent", off by default. A piggyback host entry
  is created for every connected switch if
  - the XIQ device function is `SWITCH`,
  - the host name resolves in DNS to the address reported by XIQ, and
  - the name starts with `sw-` or `sw_` (case-insensitive).

  This lets a Dynamic Host Configuration (DCD) connection create the missing
  switches, e.g. as SNMP hosts. The entry only announces the host, no service
  is added to existing hosts.
- The switch name pattern is the regular expression `_SWITCH_NAME` in
  `libexec/agent_xiq`. Edit it there for other naming schemes; a package
  update overwrites the file again.
- Inventory UI definition: the table *Extreme > AP BSSIDs* has its own view and
  search view.
- Man pages for all checks and inventory plug-ins, new pages for the
  *XIQ BSSID* and *XIQ API Usage* checks.

### Changed
- Help text of the switch option describes the name pattern and where to
  change it.
- Graphing and server-side call updates.
- Repository: the duplicate `source/` folder was removed, the plug-in files
  are in `cmk25/`.

## 0.4.5 – 2026-12-03 (Checkmk 2.5.0 or newer)

### New
- Disconnected APs are reported (option *Monitor disconnected APs for (days)*).
- Account quota is read from `/account/home`.

### Fixed
- AP status rule parameters are applied.
- A missing rate limit header now results in UNKNOWN.
- Graphing import on Checkmk 2.5.

## 0.4.4 – 2026-11-09

### Fixed
- Radio information: limit 50 and paging via `total_pages`; probe without the
  invalid `views` parameter.
- API usage service.

## 0.4.3 – 2026-11-09

### New
- API usage per agent run (service *XIQ API Usage*).
- Structured `RateLimit` header is parsed.

## 0.4.2 – 2026-06-25

### Fixed
- HTTP 401/4xx errors.

## 0.4.1 – 2026-02-10 (Checkmk 2.3 / 2.4)

- Token cache (1 h), new login on 401.
- Backoff on 429 (rate limit).
- Device fetch (`/devices`, FULL) with paging.
- Radio information per AP with robust fallbacks.
- Piggyback only for APs managed by XIQ (`device_function == AP` and
  `managed_by == XIQ`).
- Inventory and neighbors on the main host.
