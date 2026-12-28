# 2.6.0 release fixes: no AP sensors on switches; diagnostics keep distinct IDs

Branch: `ccpk1/issue73-ap7-live-data` on `ccpk1/firewalla-local-ha`, from `main`.
Combined upstream import with `FIREWALLA_LOCAL_AP7_LIVE_DATA_COMPLETED.md`. Issue #73.

## Goal and scope

Two defects found after installing 2.6.0 on a live box (one AP7, model `fwap-F`, and two
Firewalla switches, model `fwsw-B`):

1. Switches are listed under `networkConfig.apc.assets` next to the AP, so they already had an
   "AP status" binary sensor before 2.6.0 (unchanged by this plan). 2.6.0 also gave each switch
   the AP-only entities: `Health`, `Clients`, `CPU usage`, `Free memory`, `Uptime`,
   `Latency to Firewalla`, `Uplink speed`. They never get values: the switches have no matching
   live entry under top-level `assets`, and they have no Wi-Fi clients. 14 dead entities.
2. Diagnostics: `helpers/init_payload_redaction.py` `_redact_key` replaces a MAC (and other
   sensitive patterns) in a dict key with the fixed string `**REDACTED**`. Every AP or switch is
   keyed by its MAC, so all of them collapse into one entry and only the last survives. A dump from a
   box with an AP and 2 switches shows one `apc.assets` entry (a switch) and one top-level `assets`
   entry (the AP). Values are also redacted to the same string, so `staInfo.assetUID` can't be tied
   to an AP in a dump either. Pre-existing upstream behaviour, but it hides exactly the data needed to
   debug AP7 features.

Out of scope: the switch "AP status" entity (keep as is), switch-specific features.

## Decisions

1. D1 (user): fix both in one release, `2.6.0` (combined with the fork's 2.6.0 changes).
2. D2 (planner): an asset gets the 2.6.0 AP-only entities (`Health` binary sensor and every AP sensor
   in `sensor.py`) only when it is an access point. Rule, in one helper on
   `FirewallaAccessPoint` (e.g. `is_access_point`): model starts with `fwap` → yes; model starts with
   `fwsw` → no; model missing or anything else → yes only if live data matched it
   (`get_access_point_live(asset_id) is not None`). Not by name.
3. D3 (planner): the AP reconcile (`async_reconcile_ap_entities`) keeps the full `ap_<asset_id>_`
   prefix only for assets that pass D2. For the other assets it keeps only the existing
   `ap_<asset_id>_system_status` binary sensor, so the 14 dead switch entities are removed from the
   registry on the next setup. Existing AP behaviour unchanged.
4. D4 (user + planner): diagnostics redaction keeps distinct identities. Within one redaction call
   (one diagnostics download), each distinct sensitive match gets its own numbered placeholder, and the
   same original always maps to the same placeholder wherever it appears (keys and values). Format:
   `**REDACTED_<KIND>_<n>**` with KIND in `MAC`, `IP`, `EMAIL`, `DOMAIN`, `JWT`, and plain
   `**REDACTED**` kept for whole-value redaction of sensitive keys (`_SENSITIVE_KEYS` etc.), except:
   when a sensitive key's value is a MAC-shaped string, use the MAC token so `assetUID`, `mac`,
   `bssid` tie together. Normalize MACs before mapping (case, `-` vs `:`) so the same device gets one
   token. No hashing, no originals in the output, numbering by first appearance (deterministic for
   the same payload order). Keys are therefore never merged.
5. D5 (planner): version `2.6.0` in `manifest.json` and `pyproject.toml` (release tests need plain
   semver and a match).

## Allowed visible changes

- Removed: on each switch device, `Health`, `Clients`, `CPU usage`, `Free memory`, `Uptime`,
  `Latency to Firewalla`, `Uplink speed` (and any per-band AP sensors if a switch ever had live data
  — it doesn't here). Nothing removed from AP devices.
- Diagnostics download: placeholders change from `**REDACTED**` to numbered tokens per D4; more
  entries appear (no longer merged). No new original data exposed.
- Nothing else: no change to AP entities, SSID entities, watched devices, unique IDs, names,
  services, config flow.

## Verification

- V1: `python -m ruff check .`, `python -m ruff format --check .`,
  `python -m mypy custom_components/firewalla_local`, full `pytest tests/ -q`.
  All pass, no failures (release tests included, after the version bump).
- V2 tests (synthetic data only): AP + 2 switches (`fwap-F`, `fwsw-B`, `fwsw-B`) creates AP-only
  entities for the AP only; a model-less asset with live data gets them, without live data doesn't;
  reconcile removes pre-existing switch AP-only entities and keeps the switch `system_status` and every
  AP entity; redaction of a payload with 3 MAC-keyed assets keeps 3 distinct keys; the same MAC in a
  key, `assetUID` and `mac` maps to one token; upper/lower case and `-`/`:` forms map to one token;
  output contains no original MAC/IP/email; existing redaction tests updated only where they assert the
  old literal placeholder.
- V3 (live, user, after 2.6.0 install): the 14 switch entities are gone; AP entities unchanged;
  a new diagnostics download shows 3 entries under `networkConfig.apc.assets`.

## Tasks in order

T1. Switches. `managers/wireless_manager.py` (D2 helper), `sensor.py` and `binary_sensor.py` (only
    create AP-only entities when D2 passes), `managers/integration_manager.py` (D3), tests. One commit.
T2. Diagnostics redaction. `helpers/init_payload_redaction.py` (D4), `diagnostics.py` only if the
    call site needs a fresh token map per download, tests. One commit.
T3. Version `2.6.0` in `custom_components/firewalla_local/manifest.json` and `pyproject.toml`. One commit.
— CP1: T1–T3. Stop and report.
T4 (coordinator, after CP1 approval): merge the grouped PR, tag `2.6.0`, publish the release
    with `firewalla_local.zip`.

## Checkpoints

- CP1: diff, V1 output, V2 test names, list of entities created per asset kind, a sample of redacted
  output from a synthetic 3-asset payload.

## Gotchas

- The redaction helpers are module-level functions; a token map must be per call, not a module
  global (two downloads must not share state across config entries, and nothing may leak between
  calls). Thread it through or use a small class.
- `_redact_key` and `_redact_scalar` share regexes; switch from `.sub(_REDACTED, ...)` to a callable
  replacement for the tokenized kinds.
- `redact_scalar` is public and reused by the normalized-snapshot redaction; keep its signature
  working for existing callers (a default fresh map is fine).
- Tests and fixtures: synthetic only; the repo is public.

## Review log

- CP1 (cb2ae42, e7b4800, c6e90f2, 5a13dfc, a109ad1), Dec 22. Pre-review (Sonnet) r1 FIXES NEEDED:
  public `redact_scalar` numbered every value `_1` per call → 5a13dfc (plain `**REDACTED**` without a
  context). Review (Opus, Codex out of credits) r1 CHANGES REQUIRED: new `_MAC_RE` leaked `mac:<MAC>`,
  `br0:<MAC>`, `<MAC>:1` etc.; reviewer's `[0-9a-f]` guards would match inside `mac:`, so the planner
  chose `(?<![0-9a-z])`/`(?![0-9a-z])` → a109ad1. Pre-review r2 PASS (2218 inputs, 0 regressions vs
  2.6.0). Review r2 APPROVED (29,500 inputs, 0 regressions).
- Follow-ups: IPs under sensitive keys stay plain `**REDACTED**` (others numbered); a model-less asset
  without live data at setup gets no AP-only entities until a reload; a MAC glued to letters/digits
  (`mac<MAC>`) is not redacted (same as 2.6.0).
- Upstream preparation (2026-12-28): imported unchanged into the grouped #73 PR; no upstream
  behaviour change beyond the planned fixes.

## Done
