# AP7 live radio, health and client data (upstream issue ccpk1#73)

Branch: `feat/ap7-live-data` on `asucrews/firewalla-local-ha`. Fork only: no upstream PR (D4).
Release after approval: `2.5.5.2` (manifest version and tag must match; see Gotchas).

## Goal and scope

Fix the AP fields that are empty today and expose the live AP7 data that the runtime init
payload already carries. The coordinator fetches that payload on every refresh
(`coordinator.py:249`), so everything below updates at the configured update interval. No new
API calls, no writes.

In scope:
1. Fix: 6 GHz channel, transmit power, client count.
2. Live radio data per band: channel, width, transmit power, channel utilization, radio temperature.
3. AP health: health state, CPU, free memory, uptime, firmware version, uplink, latency to the box,
   mesh upstream values.
4. Per-SSID clients and traffic.
5. Watched devices: Wi-Fi attributes from `hosts[].staInfo` when `switchTopology` is missing.

Out of scope: any write or service, `switchTopology` removal (keep it as the first source),
changes to the existing AP status entity's `is_on` meaning (D2), upstream PR.

## Payload facts (from a 2.5.5 diagnostics dump, Gold Plus + one wired AP7)

All paths are under the runtime init payload.

- Configured AP (current source): `networkConfig.apc.assets.<asset_id>.sysConfig`
  - `channel`: `{"2g": "1", "5g": "36", "6g": "5"}` (strings).
  - `txPower`: `{"2g": 12, "5g": 16, "6g": 20}` (ints, an object, not a string).
- Live AP: top-level `assets.<id>`. Keys used: `aps`, `wifis`, `channelUtilization`, `healthy`,
  `healthySince`, `cpu`, `freeMem`, `sysUptime`, `ts`, `version`, `backhaulState`,
  `activeUplink`, `eths`, `latencyToController`, `upstreamRSSIs`, `upstreamRxRates`,
  `upstreamTxRates`, `mac`.
  - `aps.<intf>`: `{ssid, channel:int, band:"2g"|"5g"|"6g", width:int MHz, intf, txBytes, rxBytes,
    txPower:int}`. Several interfaces per band (one per SSID). Some have 0 bytes.
  - `wifis.<radio>`: `{band, temp:int °C}`.
  - `channelUtilization`: `{"2g": 67, "5g": 77, "6g": 100}`. Meaning (busy vs free) is not
    confirmed; see D5.
  - `healthy`: `"Healthy"` string. `healthySince`, `ts`: epoch seconds.
  - `cpu`: float percent (30.04). `freeMem`: fraction (0.4248 = 42.5 %). `sysUptime`: seconds.
  - `latencyToController`: float, ms (1.214).
  - `eths.<port>`: `{connected:bool, linkSpeed:int Mbps (absent when down), linkState, ...}`.
    Uplink speed = `linkSpeed` of the connected port. `activeUplink` is `"eth1.32"` (port plus
    VLAN), so match on the part before the dot when present.
  - `upstreamRSSIs` / `upstreamRxRates` / `upstreamTxRates`: lists, empty when wired.
- Wi-Fi clients: `hosts[].staInfo` on 51 of 180 hosts, all fresh (`ts` equals the payload time).
  - Keys used: `assetUID` (the AP), `band`, `channel:int`, `ssid`, `rssi:int dBm`, `snr:int dB`,
    `txRate:int Mbps`, `rxRate:int Mbps`, `intf`. `curTxRate`, `curRxRate`, `cap2g` are missing
    on some hosts: treat every key as optional.
  - The host's own MAC is `hosts[].mac`.
- `switchTopology` is absent from this payload. That is why `client_count` and the watched-device
  Wi-Fi attributes are empty today.

Unconfirmed (diagnostics redacts IDs, so these could not be checked in the dump):
- U1: that `staInfo.assetUID` equals the `networkConfig.apc.assets` key (the asset ID).
- U2: that the top-level `assets` key equals the `networkConfig.apc.assets` key.
Handle both with the matching rule in D8, and confirm live in V3.

## Decisions

1. D1 (user): sensors for clients (total and per band), channel utilization and radio
   temperature per band, AP health numbers (CPU, free memory, uptime, latency, uplink speed),
   and per-SSID clients and traffic. Everything else is an attribute on the existing AP status
   entity.
2. D2 (user): add a new AP Health binary sensor (`device_class: problem`, on when `healthy` is
   anything other than `"Healthy"`). The existing AP status entity keeps its current `is_on`.
3. D3 (user): watched devices use `staInfo` when `switchTopology` has no entry for that MAC, and
   gain `wifi_snr`, `wifi_tx_rate`, `wifi_rx_rate`, `wifi_channel`. `switchTopology` stays the
   first source when it exists.
4. D4 (user): fork only. Release `2.5.5.2` on the fork for Marketplace. No upstream PR.
5. D5 (planner): channel utilization is exposed as the raw number with unit `%` and the name
   "Channel utilization". The docs say the busy/free meaning is unconfirmed. No inversion.
6. D6 (planner): uptime is a `timestamp` sensor (boot time = `ts - sysUptime`), not a growing
   number, so it doesn't write a new state on every refresh. Round to the minute so small clock
   jitter doesn't change it.
7. D7 (planner): per-band sensors are created only for bands present for that AP (a band in
   `wifis` or `channelUtilization`), so a 2-band AP doesn't get dead 6 GHz entities.
8. D8 (planner): AP matching. Normalize MACs with `homeassistant.helpers.device_registry.format_mac`.
   A live asset or a `staInfo` belongs to an AP when its key (or `assetUID`) matches the AP's
   asset ID, or its `mac` matches the asset ID. Never guess by position.
9. D9 (planner): entity categories and defaults.
   - Enabled, no category: clients total, channel utilization ×bands, AP Health.
   - Enabled, diagnostic: radio temperature ×bands, CPU, free memory, uptime, latency, uplink speed.
   - Disabled by default: clients per band (×bands), per-SSID clients, per-SSID upload/download.
10. D10 (planner): per-SSID sensors belong to the router (primary) device, like the SSID binary
    sensors, and are created only when the existing SSID-entities option is on
    (`get_enabled_ssid_entities`). Key them by SSID profile UUID; match `aps.<intf>.ssid` and
    `staInfo.ssid` to the profile's SSID name. Traffic sums `txBytes`/`rxBytes` over every
    matching interface on every AP. `state_class: total_increasing`, unit bytes,
    `device_class: data_size`. AP reboots reset the counters, which `total_increasing` handles.
11. D11 (planner): transmit power. The `tx_power` attribute keeps the string when the payload sends
    a string (old firmware). New attributes `tx_power_2g`, `tx_power_5g`, `tx_power_6g` (int dBm)
    come from the `sysConfig.txPower` object. Add `channel_6g` next to the existing ones.

12. D12 (planner, after CP2 stop): entity registry cleanup. `__init__.py` runs
    `async_reconcile_ap_entities` and `async_reconcile_ssid_entities` on every setup, and today they
    delete any `_ap_` / `_ssid_` entity that isn't the one known unique ID, which would delete every
    new sensor on restart. In scope: `managers/integration_manager.py`. Rule: keep an entity whose
    unique ID was built (via `build_entity_unique_id`) from an object ID starting with
    `ap_<asset_id>_` for a current AP, or `ssid_<profile_uuid>` (followed by `_` or the suffix) for a
    current SSID profile; remove the rest as today. Build the prefixes with the same helper as the
    entities so they can't drift. A band that disappears from an AP leaves its sensor unavailable
    (not removed); that is accepted. Tests: new AP/SSID sensors survive a reconcile; entities of a
    removed AP/SSID are still removed; the existing reconcile tests still pass.
13. D13 (planner, after CP2 stop): per-SSID traffic direction is unconfirmed. In the payload,
    `rxBytes` is much larger than `txBytes` on busy interfaces, which doesn't fit the usual
    "clients download more" pattern, so don't map to upload/download. Name the sensors from the
    AP's side: `<SSID> transmitted` = sum of `txBytes`, `<SSID> received` = sum of `rxBytes`.
    Unique ID keys `tx_bytes` / `rx_bytes`. The user guide says these are the AP's counters.
14. D14 (planner, after CP2 stop): the AP `Clients` (total) sensor is available whenever the AP is
    present (like the AP status entity), because the count can come from `switchTopology` without
    live data; its value is None when no count is known. Per-band clients need `staInfo` and follow
    the same rule (available with the AP, None without a count). The other live sensors stay
    unavailable when live data for the AP is missing.

## Allowed visible changes

Per AP device (`<ap>` = the AP's device; `<b>` = each present band, from 2g, 5g, 6g):
- New sensors: `Clients`; `Clients <band>` ×b (disabled); `Channel utilization <band>` ×b;
  `Radio temperature <band>` ×b; `CPU usage`; `Free memory`; `Uptime`; `Latency to Firewalla`;
  `Uplink speed`.
- New binary sensor: `Health` (problem).
- AP status entity, new attributes only: `channel_6g`, `tx_power_2g/5g/6g`,
  `channel_width_2g/5g/6g`, `firmware_version`, `backhaul_state`, `healthy_since`,
  `healthy_since_timestamp` (epoch pair, repo convention in `utils/values.py`; added after CP1),
  `upstream_rssi`, `upstream_rx_rate`, `upstream_tx_rate`. Existing attribute changes: `client_count`
  now filled from `staInfo` when `switchTopology` is absent. No attribute removed or renamed.

Per SSID profile (router device, only with SSID entities on, all disabled by default):
- `<SSID> clients`, `<SSID> transmitted`, `<SSID> received` (D13).

Watched device entities, new attributes only: `wifi_snr`, `wifi_tx_rate`, `wifi_rx_rate`,
`wifi_channel`. `topology_connection_type` is set to `wireless` when the `staInfo` fallback is used
(same value `switchTopology` gives; accepted at CP2). Existing `wifi_ssid`, `wifi_band`, `wifi_rssi`, `wifi_ap` now filled from `staInfo`
when `switchTopology` has nothing for that host.

Not allowed: any change to existing unique IDs, entity names, `is_on` logic, services, API calls,
diagnostics redaction behaviour (except adding new paths to redact), or the config flow.

## Verification

- V1 (each checkpoint): `python -m ruff check .`, `python -m ruff format --check .`,
  `python -m mypy custom_components/firewalla_local`, `python -m pytest tests/ -q`. All pass.
  Report what ran.
- V2 (tests): fixtures built from the payload facts above (synthetic values, no real names, MACs,
  SSIDs or IPs). Cover: 3-band and 2-band AP; `txPower` object and string; `staInfo` with missing
  optional keys; host with both `switchTopology` and `staInfo` (topology wins); `assetUID` matching
  by key and by `mac`; unknown or malformed values give `None`, never an exception; per-SSID sums
  across 2 APs; no APs gives no new entities.
- V3 (live, user, after install): AP Clients sensor is non-zero and close to the client count in the
  Firewalla app (confirms U1); radio temperature and utilization have values (confirms U2);
  a known Wi-Fi watched device shows `wifi_rssi` and `wifi_snr`; the log has no new
  `firewalla_local` errors after 2 refreshes.
- V4 (live, user): open the Firewalla app's AP page, compare one band's channel utilization, and
  record which meaning it has. Update the docs note (D5) in a follow-up if it is clear.

## Tasks in order

T1. Parsing (no new entities). `managers/wireless_manager.py`, `models.py`.
  - Add `channel_6g` and `tx_power_by_band: dict[str, int]` to `FirewallaAccessPoint` and
    `FirewallaAccessPointStatus`; parse `txPower` object (D11).
  - Add a live view per AP (new slotted class or dataclass next to `FirewallaAccessPoint`):
    per-band channel, width, tx power (from `aps`), utilization, temperature; health string,
    healthy_since, cpu, free memory percent, boot time (D6), firmware, backhaul state, uplink speed,
    latency, upstream lists. Parse in `handle_refresh`, cached like `_access_points`. Match per D8.
  - Add a `staInfo` reader: per-host Wi-Fi connection (mac, ap asset ID, ssid, band, channel, rssi,
    snr, tx_rate, rx_rate). Client counts per AP total and per band; clients per SSID name; traffic
    per SSID name.
  - `_build_ap_client_counts`: use `switchTopology` when present, else `staInfo`.
  - Tests in `tests/components/firewalla_local/` (extend the existing wireless/model tests).
  - Commit: one.
T2. AP status attributes. `binary_sensor.py`, `const.py`, `translations/en.json`.
  - New attributes per "Allowed visible changes", with translation entries for each attribute.
  - Commit: one.
— CP1: T1 + T2. Stop and report.
T3. AP sensors and Health binary sensor. `sensor.py`, `binary_sensor.py`, `const.py`,
    `translations/en.json`, `icons.json` if the scaffold uses it for sensors.
  - Follow the existing sensor class pattern (unique ID via
    `integration_manager.build_entity_unique_id(object_id=f"ap_{asset_id}_<key>", ...)`,
    translation keys, AP `device_info` exactly like `FirewallaAccessPointStatusBinarySensor`).
  - Unavailable when the AP or its live data is missing, `None` for a missing single value.
  - Categories and defaults per D9; bands per D7.
  - CP1 review carry-overs (do these first, same commit):
    - `_build_ap_client_counts` and `get_ap_band_client_count`: when `staInfo` exists but no
      `assetUID` matched any AP (`self._sta_client_counts_by_ap` empty), return no counts (None),
      not 0, so an unmatched U1 can't record a false 0. Keep 0 for APs once at least one match exists.
      Add a test: `staInfo` whose `assetUID` matches nothing gives `client_count` None.
    - Delete the dead `_parse_access_points` in `wireless_manager.py`.
    - Add `healthy_since_timestamp` (epoch) next to `healthy_since` on the AP status entity,
      with its translation entry.
  - Commit: one.
T4. Per-SSID sensors. `sensor.py`, `const.py`, `translations/en.json`. Per D10 and D13. Commit: one.
    (T3 also edits `managers/integration_manager.py` for the AP reconcile, T4 for the SSID reconcile, per D12.)
T5. Watched-device Wi-Fi fallback. `binary_sensor.py` (`_get_topology_connection` area),
    `const.py`, `translations/en.json`. Per D3. Commit: one.
T6. Docs and quality. `docs/USER_GUIDE.md` (new entities and attributes, the D5 note),
    `quality_scale.yaml` only if a rule's status really changes, diagnostics redaction: confirm
    `staInfo` MACs, `bssid`, `ssid` are redacted, add paths if not (with a test). Commit: one.
— CP2: T3–T6. Stop and report.
T7 (after CP2 approval, coordinator with user OK). Bump `manifest.json` to `2.5.5.2`, merge to
    `main`, tag `2.5.5.2`, build and attach `firewalla_local.zip` (Actions are off on the fork).

## Checkpoints

- CP1 (after T2): diff, V1 output, test list for V2 items covered so far. Reviewer checks parsing
  against the payload facts and that nothing visible changed except new or newly filled AP
  status attributes.
- CP2 (after T6): diff, V1 output, full V2 list, entity list per AP (name, unique ID suffix,
  category, enabled default, unit, device class, state class). Reviewer checks against
  "Allowed visible changes" and D9.

## Gotchas

- Treat every payload value as optional and type-check it (`isinstance`), like the existing parser.
  `bool` is an `int` in Python: exclude it where an int is expected.
- `freeMem` is a fraction; multiply by 100. `cpu` is already a percent.
- `activeUplink` can carry a VLAN suffix (`eth1.32`).
- Several `aps` interfaces share a band; channel, width and tx power per band come from the first
  interface of that band with non-zero traffic, else the first one. Utilization is per band already.
- Sensor values must not change type between refreshes (int vs float); pick one per sensor.
- Don't log raw `staInfo` or asset data (MACs, SSIDs).
- Tests and fixtures: synthetic data only. This fork is public.
- Release: the release workflow refuses a tag that differs from `manifest.json`; Actions don't run on
  this fork, so the zip is built and attached by hand (same layout as `.github/workflows/release.yaml`:
  files at the archive root).
- Upstream may later ship its own fix for #73; when syncing, expect conflicts in
  `wireless_manager.py`.

## Review log

- CP1 (597e8a1, 189c5bb): pre-review Sonnet PASS; review by Opus (Codex out of credits) APPROVED
  Dec 22. Decisions: upstream lists stay `[]` when wired (None = data missing). Notes kept as
  follow-ups: duplicate host MAC dedupe, stale `staInfo.ts`, `_as_number_tuple` alignment.
- Known: 2 `test_release_packaging.py` failures since the fork's 2.5.5.1 bump (pyproject 2.5.5;
  4-part version is not plain semver). T7 must pick a plain semver fork version and bump
  `pyproject.toml` to match (user decision pending).

- CP2 (e9db4f0, 0780a43, a90c65c, 11be917): pre-review Sonnet PASS; review by Opus (Codex out of
  credits) APPROVED Dec 22. Follow-ups (non-blocking):
  - F1: per-SSID traffic sums across APs/interfaces; a partial counter reset (one AP reboots) is
    read by `total_increasing` as a meter reset and over-counts long-term statistics. Fix: per
    (AP, interface) running total that only adds increases, or per-AP SSID traffic sensors. Only
    matters with 2+ APs (this install has one).
  - F2: `icons.json` uses `mdi:upload`/`mdi:download` for transmitted/received; use neutral icons (D13).
  - F3: per-band and per-SSID client counts are 0 (not None) when live data exists but no host has
    `staInfo` at all; same as the approved total. Only matters on firmware without `staInfo`.
  - F4: two SSID profiles with the same SSID name share totals (matched by name).
  - F5 (from CP1): duplicate host MAC dedupe, stale `staInfo.ts`, `_as_number_tuple` alignment.

## Done

(filled in at wrap-up)
