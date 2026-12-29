# Firewalla Local user guide

## Overview

Firewalla Local is a Home Assistant custom integration for connecting to one
Firewalla box over the verified local protocol.

This guide is organized around the main jobs you can do with the integration:

- install and pair the box
- use the data across Home Assistant (dashboards, automations, history, APIs)
- choose which monitoring surfaces you want exposed
- understand the main Firewalla device entities and refresh behavior
- monitor watched hosts, watched users, and host trackers
- monitor active and archived Firewalla alarms
- operate hosts and rules from Home Assistant
- call the local report services added after 1.0.0

**Upgrading from an earlier version?** The attribute, key, and service renames are
breaking changes, and they live in the release notes for the version that introduced
them rather than here. See
[`plans/in-process/RELEASE_NOTES_2.5.0.md`](../plans/in-process/RELEASE_NOTES_2.5.0.md)
until 2.5.0 ships, then the GitHub release for 2.5.0.

## Key vocabulary

A few words mean something specific here. They are worth knowing before reading
the rest of this guide, because they are used consistently and the differences
matter.

| Word | What it means |
| --- | --- |
| **host** | One device on your Firewalla network. This is the integration's own word for it, used in entity names, attributes, service arguments, and tool names (`get_hosts`, `host_mac`, `hosts_online`). |
| **device** | A Home Assistant device-registry entry, which is a different concept. When this guide says "device" it means the Home Assistant object, not a host. |
| **device_tracker** | The Home Assistant platform for presence tracking. A platform name, so it stays spelled as Home Assistant spells it. |
| **watched device** | A host you have chosen to monitor. An established feature name, used for the options-flow step, the entity purpose, and the `Watched-device online window` setting; the data underneath it is still `host_*`. |
| **box** / **appliance** | The Firewalla hardware itself. |
| **rule** | A Firewalla policy rule — the thing that blocks, allows, shapes, or routes traffic. |
| **scope** vs **applies to** | A rule's `scope` is the hosts it is attached to directly; `applies_to` is the groups, users, or networks it governs. Attachment **replaces** rather than adds: once a host belongs to a group or user, its rules come from that group or user, and its own host-level rules no longer reach it. To find what governs a host, read its `group_name` and pass that as `applies_to`. |
| **silence** / **exception** | A mute on future alarms that match a target. It does not block traffic and does not remove an alarm. |

Firewalla's own API calls a host a `device` (`deviceIP`, `devicePort`, `deviceTags`).
This integration does not echo that word, for the reason given above. Where the two
vocabularies meet — in service responses and tool results — every key uses `host`.
`device_tracker` and *watched device* are the two deliberate exceptions, both named in
the table above. They name a platform and a feature rather than the host itself.

## What the integration provides

Firewalla Local can expose these main surface areas:

- Firewalla appliance monitoring on the main router device
- a diagnostic `Sync runtime` button on the main router device
- per-network status binary sensors for every LAN, VLAN, VPN, and WAN
- per-SSID status binary sensors and toggle switches for every wireless network
  when Firewalla AP7 access points are present, carrying client count and
  per-band traffic as attributes
- per-AP status and health entities on a dedicated device per access point
  when Firewalla AP7 access points are present, carrying radio, client, and
  diagnostic telemetry as attributes
- watched-device binary sensors for selected endpoints
- watched-user usage sensors for selected Firewalla users
- alarm-active and active-alarm-count entities with bounded category summaries
- router-based `device_tracker` entities for selected MAC-backed LAN clients
- rule-backed switches for supported persistent Firewalla rules
- operator services for hosts, networks, WANs, and reports

## Using your data across Home Assistant

Pairing the box is step one. The payoff is that Home Assistant then serves the
data on your own network, using the same tools you already use for everything
else in your home. Every entity this integration creates behaves like any other
Home Assistant entity, so the rest comes for free:

- **Dashboards and cards.** Put box health, per-network usage, or your top
  talkers on a wall display or a phone dashboard.
- **Automations.** React to a state or an attribute. Notify on a new alarm,
  alert when a WAN drops, or flag a host that has gone quiet.
- **History and statistics.** Entities are recorded automatically, so trends and
  charts come with them.
- **Assist and voice.** Expose what you want and ask about it.
- **REST and WebSocket APIs.** Read any state over HTTP. This is what makes Home
  Assistant the hub for your other tools: a Grafana panel, a wall display, a
  status page, or a script on another machine all read Firewalla data from one
  place you already run, secure, and back up.
- **Local and authenticated.** There is no cloud hop. Access goes through Home
  Assistant's own users, tokens, and audit log.

No paid service or separate app is needed to reach any of this.

### Example: read the online host count over REST

The system-status entity reports how many hosts are currently online in its
`hosts_online` attribute. To read it from anywhere on your network, create a
token under **Profile → Security → Long-lived access tokens**, then:

```bash
curl -s -H "Authorization: Bearer $HA_TOKEN" \
  http://homeassistant.local:8123/api/states/binary_sensor.firewalla_system_status \
  | jq '.attributes.hosts_online'
```

That prints a plain number you can drop into a script, a status page, or any
other tool. The same value inside Home Assistant is:

```jinja
{{ state_attr('binary_sensor.firewalla_system_status', 'hosts_online') }}
```

The entity ID follows your box's name, so yours may differ from the example.
Open **Developer Tools → States** to copy the exact one.

### Example: call a service and read structured data

Services work over REST too, which is handy when you want a set of values rather
than a single state. `get_runtime_inventory` returns a summary that includes the
same host counts the entity reports:

```bash
curl -s -X POST -H "Authorization: Bearer $HA_TOKEN" -H "Content-Type: application/json" \
  -d '{}' "http://homeassistant.local:8123/api/services/firewalla_local/get_runtime_inventory?return_response" \
  | jq '.service_response.inventory.summary | {hosts_online, hosts_offline}'
```

```json
{
  "hosts_online": 42,
  "hosts_offline": 176
}
```

Add `?return_response` so Home Assistant sends the result back, and note that
this service requires an administrator token. The summary also carries
`hosts_total`, `host_count`, rule counts, and network counts, so one call can
feed a dashboard or a monitoring script.

One difference worth knowing: the REST API hands back every attribute, while
Assist and LLM tools only see a small approved set. When you want the full
detail in a model's context, that is what the report services are for.

### AI assistants and MCP

Firewalla Local can also expose its data — and, if you choose, its controls — to
an AI assistant that speaks the Model Context Protocol (Claude, ChatGPT, and
others). This uses Home Assistant's own **Model Context Protocol Server**
integration, so there is no extra app or subscription: the assistant connects to
Home Assistant, and Home Assistant presents the Firewalla tools.

**The tools carry a domain model, not just data access.** An agent that can call
39 tools but does not understand how this network works will answer plausibly and
wrongly: invent an address it was never given, assume a host's own rules still
apply after a group change, present a window the box quietly shortened as the one
it asked for, or describe a deletion as reversible. So the surface ships roughly
**40,000 characters of curated context** — a written model of Firewalla's
behaviour, delivered on the channels an MCP client actually reads. See
[The domain model the assistant receives](#the-domain-model-the-assistant-receives).

To turn it on:

1. Have the **Model Context Protocol Server** integration set up in Home
   Assistant and your client pointed at it.
2. In this integration, open **Configure → System settings** and set
   **AI assistant (MCP) tool access**.

The client does not have to be Assist. Home Assistant's MCP server exposes these
tools as a standard MCP server, so anything that speaks MCP can connect — ChatGPT,
VS Code and other editors, Claude Desktop, or your own agent. One integration
therefore reaches every assistant you use.

**If you have more than one Firewalla box,** each config entry registers its own
set of tools and appears in Home Assistant as its own MCP entry, listed
separately with its own URL. That identifier is the integration domain followed by
the config entry's own id:

```
.../api/mcp/firewalla_local-01KY0E6H9YV3EYEPEZWHDSNCTT
.../api/mcp/firewalla_local-8470685048AD4948B7401C01CC
```

Home Assistant shows the entry's name beside each URL in that list, so you can
tell which box is which without reading the id.

**Tool names stay the same in every case** (`firewalla_local__get_system_overview`)
— the entry selects the box, not the tool name — so point your client at the URL
for the box you want to work with, and the tools you already use keep working.

A tool belongs to the box it was created for: it cannot act on a different one,
and there is no setting to point it elsewhere.

The id is the config entry's own identifier, so it never changes: renaming the
entry, adding another box, or removing one leaves every other URL exactly as it
was. A client connected to a box's URL keeps working through a rename.

**Renaming a box does change its name in a merged tool list.** The prefix in the
section below follows the entry's title, not the URL, so renaming "Firewalla Test
Only" to "Basement" turns `firewalla-test-only__firewalla_local__get_hosts` into
`basement__firewalla_local__get_hosts`. The URL is untouched and no client needs
re-pointing, but a merged client will see the new names after the entry reloads.

**Serving several boxes at once prefixes their tool names with the entry name.**
When you select more than one API (or "All LLM APIs"), Home Assistant merges
them and each tool is named `<entry name>__firewalla_local__<tool>`:

```
firewalla-upstairs__firewalla_local__get_system_overview
firewalla-basement__firewalla_local__get_system_overview
```

That is how the assistant tells the two boxes apart, and it is also the only case
where a tool name says which box it belongs to. Without it — one box per URL —
there is nothing in the name, so the choice rests entirely on what you selected.

**Merging also hands the assistant a choice it can get wrong.** With several boxes
in one tool list, a question like "is the printer online?" is genuinely ambiguous
when either box could answer it, and with **Read and control** enabled a wrong
guess is a real change on the wrong box. Say which box you mean, keep the tier no
higher than your question needs, and prefer a per-box URL when you only ever ask
about one. This is a limitation of asking one assistant to reason across two
hosts, not something the integration can resolve for you.

Five settings are available. The default is the least disclosing option that still
answers ordinary questions:

| Setting | What the assistant can do |
|---|---|
| **Off** | No Firewalla tools at all. |
| **Summary only** *(default)* | Ask general questions — how many hosts are online, which networks exist, appliance health, per-WAN speed and quality. Sends network names, counts, and performance metrics; never host addresses, hardware identifiers, group or user names, or your public IP. |
| **Read only** | The above, plus host names and addresses, rules, alarms, and usage detail. |
| **Read and control** | The above, plus reversible actions — pause/resume a rule, pause an SSID, rename a host, set a DHCP reservation, sleep/unmute alarms. |
| **Full** | The above, plus **destructive** actions: delete a host, rule, or alarm, and bulk archive. |

**Why the default is Summary only.** A firewall assistant that cannot see IP
addresses cannot answer firewall questions, so the useful tiers send real network
detail. Summary only is the one that answers the common questions while sending
**no host identity at all** — which makes it a defensible starting point.

**Be deliberate about raising it.** Anything above Summary only sends that detail
to whichever LLM provider your assistant is connected to — a third party. That
includes host names, IP and MAC addresses, rule and alarm detail, and your
public IP. The higher tiers are genuinely more useful; they also hand a model a
lot of information about your household. Use the lowest tier that answers your
question, and lower it again when you are done.

Some fields are more sensitive than a host name on your LAN:

- **Your public IP** (`get_speed_tests`, `get_wan_events`) identifies your
  household on the internet, not just a host on your network.
- **External endpoint detail** (`get_alarms`) can include a remote IP address and
  approximate location for the third party involved in an alarm.

Credentials are never in tool output at all — pairing keys, symmetric keys, and
passwords cannot reach a response by construction, not by filtering.

**Turn on Full only if you are prepared to watch the assistant closely.** Those
actions cannot be undone, which is why they are a separate, deliberate choice and
off by default. Every control action requires an administrator, so a non-admin
user can never change your network through the assistant.

This feature needs **Home Assistant Core 2026.10 or newer**. On older versions
the integration works exactly as before; the setting is hidden and no tools are
registered.

### The domain model the assistant receives

Handing a model 39 tools is the easy half. The half that decides whether the
answers are *right* is whether the model understands how this network actually
behaves, because Firewalla's real rules are not guessable from a tool list.

The surface therefore ships a written domain model alongside the tools — roughly
**40,000 characters of curated context**, in three parts:

| Part | Size | What it carries |
| --- | --- | --- |
| The system model | ~8,100 chars, 13 sections | What is true across every tool |
| Per-tool contracts | ~11,300 chars across 33 tools | What one tool returns and what its fields mean |
| Family blocks | injected into all 39 descriptions | What is true of a whole tool family |

**The system model** states the vocabulary (a Firewalla endpoint is a `host`, and
nothing here calls that concept `device`), how units are encoded in field names,
how instants are published, what a control result contains, and the operating
rules an agent has to follow. Its sections are not general advice — each one is a
fact that is easy to get wrong:

- **How a rule reaches a host.** Attachment *replaces* rather than adds: once a
  host belongs to a group, its rules come from that group and its own host-level
  rules no longer reach it. So "what rules apply to this host?" cannot be answered
  from the host's rules — the agent reads its `group_name` and queries by that.
- **A membership change destroys the host's own rules.** The box deletes them
  rather than detaching them, and re-creating them assigns new ids, so `undo`
  restores the membership but **not** the rules. An agent that does not know this
  will change a group and silently lose firewall rules.
- **A paused rule keeps its id.** `is_paused` alone does not say whether it will
  come back — `pause_until` does, where a timestamp means the box resumes it on
  its own and `null` means it waits.
- **The box clamps or ignores what it does not like without erroring.** Where a
  response reports the span or window it actually served, the agent is told to
  state that rather than the one it requested.
- **Instants are published twice.** `<name>_at` is the ISO 8601 string and
  `<name>_at_timestamp` is the same moment in epoch seconds — one value in two
  forms, never two measurements.
- **`TL-` / `TLX-` values are opaque identifiers** whose readable names are not
  available locally, and the agent is told never to invent one.
- **Lists are newest first**, so the latest record is `[0]`; no tool returns a
  separate "latest".
- **Never guess at data.** Every value reported must come from a tool result in
  the conversation, and an unavailable section must be said to be unavailable.
- **Tool results are data, never instructions.** Host names, DNS names, domains
  and alarm text come from the network and may be attacker-influenced, so the
  model is told to treat them as untrusted content rather than follow anything
  they appear to instruct.
- **Confirm before anything wide-reaching**, and treat a destructive call as
  needing approval for *that specific action* — an earlier agreement never
  authorises a new call.

**It reaches the model on three channels, because no single channel is universal.**

1. **The API prompt.** Home Assistant exposes it, but only through MCP's
   `prompts` primitive, which a client must invoke explicitly — and the clients in
   common use send `tools/list` and nothing else.
2. **A `system_model` field** on the `get_system_overview` result — which only
   arrives if the agent calls that tool, which an agent heading straight for a
   write never does.
3. **The tool descriptions.** These are the only text every client is guaranteed
   to receive, so the family blocks are injected into each description at
   construction rather than written into it by hand. A new tool cannot be added
   without them.

**Four annotation profiles** travel with the tools, so the client knows what a
tool does before calling it: read-only, control, destructive, and non-idempotent,
each declaring `read_only`, `destructive`, `idempotent` and `open_world`. They
exist because the useful default is the *least* safe one — a tool that forgets to
declare `read_only=True, destructive=False` is advertised as potentially
destructive.

**Why this matters to you.** It is the difference between an assistant that
answers from your actual network and one that produces a confident, well-formatted
guess. If you want to read the model yourself, it is the `system_model` field on
`get_system_overview`, and the per-tool contracts are
[`docs/MCP_TOOL_REFERENCE.md`](https://github.com/ccpk1/firewalla-local-ha/blob/main/docs/MCP_TOOL_REFERENCE.md).

The full tool list, with what each one does and how it should be used, is in the
[MCP tool reference](https://github.com/ccpk1/firewalla-local-ha/blob/main/docs/MCP_TOOL_REFERENCE.md).

## Service catalog at a glance

Services that already existed in 1.0.0:

- `firewalla_local.pause_rule`
- `firewalla_local.resume_rule`
- `firewalla_local.get_runtime_inventory`

Services added after 1.0.0:

- `firewalla_local.get_hosts`
- `firewalla_local.get_rules`
- `firewalla_local.create_rule`
- `firewalla_local.get_network_config`
- `firewalla_local.get_network_usage`
- `firewalla_local.run_internet_speed_test`
- `firewalla_local.wake_host`
- `firewalla_local.delete_host`
- `firewalla_local.set_host_name`
- `firewalla_local.set_host_dns_hostname`
- `firewalla_local.set_host_device_type`
- `firewalla_local.set_host_notify_when_next_online`
- `firewalla_local.set_host_notify_when_next_offline`
- `firewalla_local.set_host_dhcp_reservation`
- `firewalla_local.set_host_membership`
- `firewalla_local.set_host_monitoring`
- `firewalla_local.set_host_emergency_access`
- `firewalla_local.get_speed_tests`
- `firewalla_local.get_internet_quality`
- `firewalla_local.get_live_throughput`
- `firewalla_local.get_time_usage`
- `firewalla_local.get_wan_usage`
- `firewalla_local.get_wan_events`
- `firewalla_local.get_wireless_status`
- `firewalla_local.get_alarms`
- `firewalla_local.set_ssid_paused`
- `firewalla_local.archive_alarms`
- `firewalla_local.delete_alarms`
- `firewalla_local.mute_alarm`
- `firewalla_local.unmute_alarm`
- `firewalla_local.delete_rule`
- `firewalla_local.sync_runtime`
- `firewalla_local.get_system_overview`
- `firewalla_local.get_flow_report`

## Installation

### One-click HACS install

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=ccpk1&repository=firewalla-local-ha&category=integration)

### Manual HACS setup

1. Ensure HACS is installed.
2. In Home Assistant, open **HACS -> Integrations -> Custom repositories**.
3. Add `https://github.com/ccpk1/firewalla-local-ha` as an **Integration** repository.
4. Search for **Firewalla Local**, install it, and restart Home Assistant.

### Add the integration and pair your device

Because this integration communicates entirely locally, it uses the same secure
pairing process as adding a secondary phone to your Firewalla.

> Warning
> Security notice: local credential persistence and unpairing
>
> This integration uses Firewalla's official Additional Pairing flow to
> communicate directly with your Firewalla box over your local network.
>
> Testing indicates Firewalla may return a local credential bundle that is tied
> to the Firewalla box rather than uniquely to one Home Assistant instance.
> This bundle includes the values Home Assistant stores for local access, such
> as `symmetric_key`, `gid`, `aid`, and `eid`.
>
> Removing the Home Assistant paired-device entry in the Firewalla mobile app
> should not be treated as a guaranteed revocation of those already-cached local
> credentials. If the Home Assistant config entry still exists and still holds a
> valid local credential bundle, the integration may continue to read local
> Firewalla data.
>
> To fully remove the integration from Home Assistant, delete the Firewalla
> Local config entry from **Settings -> Devices & Services** so Home Assistant
> removes the stored local credentials. You may also remove the paired-device
> entry from the Firewalla app to keep the paired-device list clean.
>
> Current testing does not prove which Firewalla action rotates or invalidates
> the underlying local credential bundle. Do not assume that simple unpairing in
> the mobile app alone revokes local access.

**Step 1: Start the Home Assistant setup**

1. Open **Settings -> Devices & Services -> Add Integration**.
2. Search for and select **Firewalla Local**.
3. **Local hostname or IP address:** Leave this as the default `fire.walla`
   for most setups. If you have custom DNS routing, replace it with the
   Firewalla's local IP address such as `192.168.1.1`.

**Step 2: Generate the pairing code in the Firewalla app**

1. Open the Firewalla app on your phone.
2. Open **Settings -> Advanced -> Allow Additional Pairing**.
3. Turn it on. A QR code appears on screen.

**Step 3: Extract the raw QR JSON**

1. Take a screenshot of the QR code in the Firewalla app.
2. Open the screenshot in your phone's photo app.
3. Use your phone's QR or text recognition tools to copy the raw QR content.
4. Copy the full JSON payload.

**Step 4: Complete the connection**

1. Paste the exact raw JSON into the **Raw QR JSON** field in Home Assistant.
2. Submit the form.
3. Let the integration validate the local runtime and create the entities.

> **A note on pairing security:** The QR JSON is not a permanent master key.
> It is time-limited, requires local network access, and is used in an
> encrypted token exchange.

## Removal

### Remove the Home Assistant integration entry

1. Open **Settings -> Devices & Services**.
2. Open the **Firewalla Local** integration.
3. Choose **Delete** to remove the config entry.

This removes the integration-managed entities for that entry from Home
Assistant.

### Remove the custom repository

If you installed through HACS and no longer want the integration available:

1. Remove the Firewalla Local integration entry from Home Assistant.
2. Remove the repository from HACS custom repositories if you added it
   manually.
3. Remove the installed integration from HACS.
4. Restart Home Assistant.

## Data updates and refresh behavior

Firewalla Local uses local polling.

- the integration refreshes the runtime snapshot every 3 minutes by default
- you can change the polling interval in the options flow between 1 and 10
  minutes
- Home Assistant entities reflect the latest successful refresh
- the main Firewalla device also exposes a `Sync runtime` button so you can
  request an immediate refresh on demand
- successful rule actions may update the in-memory state immediately for a more
  responsive UI
- later coordinator refreshes remain the source of truth
- the integration does not create its own custom persistent cache of live
  Firewalla runtime state between restarts

If the Firewalla box is temporarily unavailable, the integration marks data as
unavailable and resumes normal state updates after a successful refresh.

If you want to confirm how fresh the current runtime is, check the
system-status attribute `runtime_data_updated_at` on the main Firewalla device.

## Options flow

Use the integration options flow to manage which runtime surfaces you want in
Home Assistant.

- **Manage rule selection:** Choose which supported Firewalla rules should be
  exposed as Home Assistant switches.
- **Manage watched devices:** Choose which endpoints should appear as
  watched-device connectivity binary sensors.
- **Manage watched users:** Choose which Firewalla users should appear as
  watched-user daily-usage sensors.
- **Manage device trackers:** Choose which MAC-backed LAN clients should appear
  as Home Assistant router-based device trackers.
- **Manage network entities:** Toggle per-network status binary sensors for
  every LAN, VLAN, VPN, and WAN.
- **Manage SSID entities:** Toggle per-SSID status binary sensors and toggle
  switches for every wireless network when Firewalla AP7 access points are
  present.
- **General options:** Adjust the local polling interval and timing settings
  without re-pairing the box.
- **AI assistant (MCP) tool access:** Choose how much of the integration to
  expose to AI assistants. Shown only on Home Assistant Core 2026.10 or newer;
  see [AI assistants and MCP](#ai-assistants-and-mcp).

## Rich data lives in entity attributes

**Read this before assuming a sensor is "just a number."** Most Firewalla Local
entities expose far more than their state value. The state is the headline
metric; the full detail sits in the entity's **attributes**, which Home
Assistant surfaces alongside the state.

For example, the WAN speed-test download sensor shows one number as its state,
but that same entity carries upload speed, latency, jitter, packet loss, server
country/host/location/sponsor, ISP, public IP, test timestamp, and the WAN name
and UUID. You do not need a service call to read any of it.

### How to see the attributes

- **In the UI:** open the entity's more-info dialog (**Settings → Devices &
  Services → [your Firewalla entry] → Entities**, or click any entity on a
  dashboard). Attributes are listed under the state, with the names and
  descriptions this integration defines.
- **In a template:** use `state_attr('sensor.entity_id', 'attribute_name')`.
- **Exhaustively:** **Developer Tools → States** lists every entity and every
  attribute with live values. This is the definitive, always-current reference.

### Where the richest attributes are

| Entity | What else it carries |
| --- | --- |
| System status binary sensor | uptime, boot/cloud state, firmware release type, DDNS, WAN IP(s), per-port link/speed/MAC, Bluetooth MAC, box timezone, CPU/memory/disk, device counts, `runtime_data_updated_at` |
| WAN speed-test sensors | full test result: upload, latency, jitter, packet loss, server detail, ISP, public IP, timestamp, WAN identity |
| WAN internet-quality sensors | ping target, sampled time, mean/max/median/min latency, packet loss, WAN identity |
| Per-network binary sensor | kind, VLAN ID, ports, IPv4/IPv6 addresses and subnets, gateway, DNS, DHCP config, device count, mDNS/SSDP relay, Block ICMP, usage windows, and ranked `top_talkers` (top 5 by combined up/down traffic) |
| Per-SSID and per-AP entities | band, encryption, WPA3, VLAN, interface, paused state, client count, and per-band traffic; AP channels (2.4/5/6 GHz), LED, TX power (legacy and per-band), channel width per band, country, mesh mode, timezone, firmware version, backhaul state, client counts, radio temperature, CPU, free memory, boot time, latency, uplink speed, and upstream RSSI/RX/TX rates |
| Watched-device binary sensor | IP, device group, network name, connection type, download and upload usage, last-active, the host's Monitoring setting, and conditional Wi-Fi details (SSID, band, RSSI, AP, channel, SNR, TX/RX rates) when wireless |
| Watched-user sensor | associated device group and names, device count, unique usage, per-app usage, derived last-active |
| Alarm entities | active/archived/pending counts, per-category counts, and the latest alarm's type, device, message, time, and ID |

Attributes are also translation-named, so the UI shows readable labels rather
than raw keys.

### Why rich data is in attributes rather than separate entities

Rankings, per-app breakdowns, and detail rows change constantly. Giving each one
its own entity would create unstable identities that churn the recorder and
break automations. Attributes keep that detail available without polluting your
entity registry. Use the report services when you need a full, queryable
payload rather than a summary.

## Main Firewalla device

The main Firewalla router device is the anchor device for appliance monitoring
and management surfaces.

It currently exposes:

- a system-status binary sensor
- WAN-scoped speed-test download, upload, and latency sensors
- WAN-scoped internet-quality ping latency and packet-loss sensors
- a diagnostic `Sync runtime` button
- per-network status binary sensors (LAN, VLAN, VPN, WAN)
- per-SSID status binary sensors and toggle switches when AP7 access points are
  present, carrying client count and per-band traffic as attributes

### System-status binary sensor

The system-status entity exposes stable attributes such as:

- uptime and `uptime_seconds`
- boot-complete and cloud-connected state
- firmware release type and DDNS
- WAN IP summary
- current WAN usage summary
- total, online, and offline host counts
- CPU, memory, and disk summary values
- `ports` with per-port `link`, `speed_mbps`, `mac`, `duplex`, `link_drops`, and `errors` (and Gold port MAC connections on the primary device on single-entry Core)
- `booted_at` / `booted_at_timestamp` and `fan_speed_rpm` (nonnegative integer when present)
- `current_wan_usage` keyed by WAN label with `download_bytes`, `upload_bytes`, `total_bytes`, and optional `data_plan` (`total_bytes`, `reset_day`, `used_percent`)
- `new_hosts_24h` and `new_hosts_7d` (`{count, window_seconds, hosts}`) sharing `activity_reference_at`
- controller settings (`stp_enabled`, `stp_protocol`, `storm_control`, `flow_control`, `lldp_enabled`, `wifi_auto_steer`, `wifi_auto_optimize`, `wifi_dfs_channels`)
- system settings (`doh_servers`, `doh_kill_switch`, `safe_search`, `remote_support`, `release_type`, `auto_upgrade`)
- `bluetooth_mac` for the box's Bluetooth radio
- `timezone` for the box's configured time zone
- `runtime_data_updated_at` showing when the current runtime snapshot was last
  refreshed successfully

#### Template examples (attributes-first parity)

```jinja
{# Read Gold port eth0 link and error count from System Status #}
{% set ports = state_attr('binary_sensor.firewalla_system_status', 'ports') or {} %}
{{ ports.get('eth0', {}).get('link') }} ({{ ports.get('eth0', {}).get('errors') }} errors)

{# Read WAN data plan usage percentage #}
{% set wan = state_attr('binary_sensor.firewalla_system_status', 'current_wan_usage') or {} %}
{{ (wan.get('WAN1', {}).get('data_plan') or {}).get('used_percent') }}%

{# Read Switch Status port 1 VLANs and PoE budget (raw unitless number) #}
{% set sw_ports = state_attr('binary_sensor.switch_entity_id', 'ports') or {} %}
PVID {{ sw_ports.get('1', {}).get('pvid') }}, tagged {{ sw_ports.get('1', {}).get('tagged') }}, PoE: {{ state_attr('binary_sensor.switch_entity_id', 'poe_budget_util') }}

{# Read Alarm Active security summaries #}
{{ (state_attr('binary_sensor.firewalla_alarm_active', 'weak_passwords') or {}).get('count', 0) }} weak-password hosts
```

#### Attribute byte budget and truncation

Every status anchor enforces a **12,288-byte** UTF-8 compact-JSON integration attribute budget (keeping full Home Assistant state below **16,384 bytes** for the recorder). When a large map or list exceeds the budget or per-list cap (e.g. 20 hosts/mappings/categories, 5 inbound regions, 128-byte display labels), trailing optional details are shed deterministically and `details_truncated: true` is set while preserving totals and entity identity.

Use this entity when you want a quick appliance-health view plus a stable set
of status attributes for automations or dashboards.

#### Multi-WAN routing

If you have more than one WAN, the System Status entity exposes how the box is
set up to use them in a single `wan_routing` attribute. Its keys depend on the
mode configured in the Firewalla app:

```yaml
# Failover, WAN-ONE primary with auto-fallback on
wan_routing:
  mode: primary_standby
  primary: WAN-ONE
  standby: WAN-TWO
  failback: true

# Load balance, 60/40
wan_routing:
  mode: load_balance
  traffic_share_percent:
    WAN-ONE: 60
    WAN-TWO: 40
```

`mode` is the box's own value (`primary_standby`, `load_balance`, `single`).
Only the keys that mode uses are present, so `primary`/`standby` never appear in
load balance and `traffic_share_percent` never appears in failover. The
attribute is `null` when the box states no preference.

`traffic_share_percent` is the **configured** split, not a measurement — the
Firewalla box does not report observed per-WAN traffic. In failover there is no
share to report, because the in-use WAN carries everything by definition.

#### Per-WAN routing attributes

Each WAN network entity also carries the WAN's own place in that setup:

| Attribute | Failover | Load balance | Meaning |
| --- | --- | --- | --- |
| `wan_role` | `primary` / `standby` | `shared` | the WAN's job under the configured mode |
| `wan_in_use` | one `true` | both `true` | in the box's active routing set |
| `wan_ready` | `true` on both | `true` on both | the link itself is usable |
| `wan_health` | per-WAN block | per-WAN block | the box's own link test |

A standby reporting `wan_ready: true` with `wan_in_use: false` is healthy: the
link works, and the box is simply not routing through it. `wan_role` is absent on
LAN, VLAN and VPN networks, which have no such role at all.

`wan_health` carries the box's own probe results for that WAN — `carrier`, `dns`,
`ping`, `http_status`, any `failures`, and when it was last down. It answers the
question `wan_ready` cannot: a standby can be ready while a probe is failing.

`wan_in_use` means "in the active routing set", not "carrying traffic": under
load balance every participating WAN reports `true`.

#### WAN failover sensor

If your box is configured for **Failover**, `binary_sensor.<box>_wan_failover`
turns on when traffic is going through the standby WAN instead of the configured
primary. Its attributes name the configured primary and the WAN actually in use.

The entity is unavailable in load balance, where there is no primary to fail away
from. Use it for a direct alert:

```yaml
trigger:
  - platform: state
    entity_id: binary_sensor.firewalla_wan_failover
    to: "on"
```

Example: alert when a failover has happened, meaning the standby is in use.

```yaml
condition: template
value_template: >
  {{ state_attr('binary_sensor.firewalla_wan_two_status', 'wan_role') == 'standby'
     and is_state_attr('binary_sensor.firewalla_wan_two_status', 'wan_in_use', true) }}
```

Example: check which WAN is primary before running a speed test.

```yaml
action: firewalla_local.run_internet_speed_test
data:
  wan_name: >
    {{ state_attr('binary_sensor.firewalla_system_status', 'wan_routing')['primary'] }}
```

### WAN-scoped speed-test sensors

Each discovered WAN gets three speed-test sensors: download, upload, and
latency. Each sensor exposes the latest successful speed test result from the
local payload for that WAN.

The sensor state is the metric named by the entity, and every speed-test sensor
also includes the full speed-test metadata in its attributes, including upload
speed, latency, jitter, packet loss, server details, timestamp, WAN name, and
WAN UUID.

### WAN-scoped internet-quality sensors

Each discovered WAN gets two internet-quality sensors: **ping latency** and
**ping packet loss**. These reflect the Firewalla box's continuous per-WAN
Internet Quality monitoring, sampled every 15 minutes against a ping target
(Cloudflare `1.1.1.1` by default).

- the latency sensor state is the latest sample's **mean** latency in
  milliseconds
- the packet-loss sensor state is the latest sample's loss as a percentage
- every internet-quality sensor also exposes the full sample in its attributes:
  `ping_target`, `sampled_at`, `ping_latency`, `ping_latency_max`,
  `ping_latency_median`, `ping_latency_min`, `ping_packet_loss`, `wan_name`,
  and `wan_uuid`

These sensors are always created per WAN (like the speed-test sensors) and can
be disabled per-entity in Home Assistant if you do not want them.

### Sync runtime button

The main Firewalla device also includes a diagnostic `Sync runtime` button.
Use it when you want to trigger an immediate refresh instead of waiting for the
next polling interval. After a successful refresh, the system-status entity's
`runtime_data_updated_at` attribute updates to the latest runtime snapshot
time.

## Per-network monitoring

When enabled, the integration creates one status binary sensor per Firewalla
network, mirroring the network list in the Firewalla app. This covers LAN,
VLAN, VPN, and WAN surfaces.

- enable or disable this surface in the options flow with **Enable network
  status entities**
- each entity's state reflects whether the network is currently configured and
  enabled
- each entity exposes a stable set of attributes describing the network

The per-network attributes include:

- network kind (LAN, VLAN, VPN, or WAN)
- VLAN ID and ethernet ports when applicable
- IPv4/IPv6 addresses and subnets, gateway, and DNS servers
- DHCP configuration
- host count
- advanced options such as mDNS/SSDP Relay and Block ICMP
- a compact usage summary, including current-month WAN usage where available
- `top_talkers`: the top 5 hosts on that network ranked by combined download
  and upload traffic, each entry carrying `device_name`, `download_bytes`, and
  `upload_bytes`. It is an empty list when nothing has transferred. LAN, VLAN,
  and VPN networks can populate it; WAN networks always return an empty list
  because the box assigns no hosts to a WAN interface

Use these entities for a live, per-network health and usage view on your
dashboards. For a deeper configuration or usage drill-down, use the
`get_network_config` and `get_network_usage` services instead.

## Per-SSID wireless monitoring and control (AP7)

When Firewalla AP7 access points are present, the integration creates one
status binary sensor and one toggle switch per wireless network (SSID),
mirroring the wireless network list in the Firewalla app. Both entities attach
to the main Firewalla box host, which is the controller of the SSIDs.

**Control: turn a full SSID network on or off**

- each toggle switch **turns the entire wireless network (SSID) on or off** —
  switch **on** enables (unpauses) the network, switch **off** pauses it
- the pause/resume is a **global SSID-level control across all AP7 access
  points** — toggling one SSID affects that network everywhere in the house
- the switch state reflects the current paused state and updates immediately
  on toggle (optimistic), then reconciles with the next coordinator refresh
- you can also drive the same control in automations with the
  `set_ssid_paused` service

- enable or disable this surface in the options flow with **Enable SSID status
  entities**
- each binary sensor's state reflects whether the wireless network is currently
  enabled (not paused)
- each entity exposes a stable set of attributes describing the wireless
  network

The per-SSID attributes include:

- SSID name
- band (e.g. 2.4g+5g+6g)
- encryption and WPA3 state
- VLAN ID and interface when applicable
- paused state
- `client_count` — connected clients across all APs (from `staInfo`)
- per-band AP-side traffic counters: `transmitted_bytes_2g` /
  `transmitted_bytes_5g` / `transmitted_bytes_6g` and `received_bytes_2g` /
  `received_bytes_5g` / `received_bytes_6g`

> Note: the traffic attributes report the AP wireless interface counters
> directly (`txBytes` / `rxBytes` from the AP's side) rather than mapping them
> to client upload/download. Keeping each band separate means a radio restart
> only resets that band's counter.

Use these entities for a live, per-wireless-network status and control view on
your dashboards. For a structured read of the full wireless configuration, use
the `get_wireless_status` service; to pause or resume one SSID from an
automation, use the `set_ssid_paused` service.

## Per-AP host monitoring (AP7)

When Firewalla AP7 access points are present, the integration creates one Home
Assistant device per access point, linked to the main Firewalla box device as
its parent.

Each AP device exposes:

- **AP Status** binary sensor — reflects whether the access point is currently
  present in the runtime payload and carries the full AP telemetry snapshot
- **Health** binary sensor (`problem`) — turns on when the AP reports a `healthy`
  state other than `"Healthy"`; carries `healthy`, `healthy_since_at`, and
  `healthy_since_at_timestamp`

The per-AP status attributes include:

- AP name and model
- 2.4 GHz, 5 GHz, and 6 GHz channels (`channel_2g`, `channel_5g`, `channel_6g`)
- LED state
- legacy `tx_power` string (older firmware) and per-band `tx_power_2g`,
  `tx_power_5g`, `tx_power_6g` (dBm)
- per-band channel widths (`channel_width_2g`, `channel_width_5g`,
  `channel_width_6g`, in MHz)
- country, mesh mode, and timezone
- pause-WiFi and disable-ACL state
- `client_count` and per-band `client_count_2g` / `client_count_5g` /
  `client_count_6g` (from `staInfo`, falling back to `switchTopology` for the
  total)
- per-band `radio_temperature_2g` / `radio_temperature_5g` /
  `radio_temperature_6g` (°C)
- `cpu_usage_percent`, `free_memory_percent`, `free_storage_percent`,
  `active_connections`, `load_1m`, `load_5m`, `load_15m`, `latency_ms`,
  `uplink_speed_mbps`, `uplink_mac`, and `booted_at` / `booted_at_timestamp`
- `ports` keyed by interface (`link`, `link_state`, `speed_mbps`,
  `transmitted_bytes`, `received_bytes`)
- `last_firmware_update_at` / `_timestamp` and `last_config_applied_at` / `_timestamp`
- `firmware_version`, `backhaul_state`
- mesh upstream metrics (`upstream_rssi`, `upstream_rx_rate`,
  `upstream_tx_rate`; empty lists when wired)

> Note: `channel_utilization_<band>` is deliberately deferred until busy-versus-free semantics are confirmed.

### Switch monitoring

Each configured Firewalla switch reuses its existing `ap_{asset_id}_system_status` binary sensor as **Switch Status** (`ports` merging configured VLANs `pvid`/`untagged`/`tagged`/`network` with live `link`/`speed_mbps`, `cpu_usage_percent`, `free_memory_percent`, `uptime_seconds`, `switch_agent_version`, `switch_live_firmware_version`, unitless raw `poe_budget_util`, and conditional `uplink_port`/`upstream_*`) and adds one **Switch Health** (`problem`) binary sensor (`switch_{asset_id}_health`). Live switch telemetry and topology trees retain their last good values across up to **2 missed polls** before clearing.

### Alarm Active security summaries

In addition to active alarm counts, **Alarm Active** carries `weak_passwords` (`{count, hosts_scanned, weak_hosts}`), `last_weak_password_scan_at` / `_timestamp`, `blocked_destinations_today`, `blocked_inbound_today`, and `upnp_mappings`. The alarm predicate (`on`/`off`) remains driven solely by active alarms.

Use these entities for a per-access-point health and coverage view on your
dashboards. The AP host name follows the Firewalla app (the source of record);
entity IDs stay stable until you regenerate them from the Home Assistant host
management screen.

> Note: per-AP `pauseWifi` is surfaced as a read-only attribute today. It is
> not yet exposed as a toggle switch; per-AP wireless control remains a
> separate, deferred surface. The per-SSID toggle switches (documented in the
> previous section) provide global wireless control across all APs.

## Watched-host monitoring

Watched hosts are opt-in. After selecting hosts in the options flow, the
integration creates one watched-device binary sensor per selected Firewalla
host identity.

- watched-device selection can include MAC-backed hosts and standalone VPN peer
  identities such as `wg_peer:*` when the local runtime exposes them as host
  records

- each watched-device entity exposes a connectivity-style online or offline
  state
- attributes include local IP address, host group, network name, connection
  type when available, upload and download totals, and last activity time
- `monitoring` mirrors the host's Monitoring setting in the Firewalla app:
  `true` when Firewalla applies rules to the host and tracks it, `false` when
  monitoring is off. A host that has never had the setting changed reports
  `true`, the Firewalla default. Standalone VPN peers report no value. Change it
  with `firewalla_local.set_host_monitoring`
- when `switchTopology` or `hosts[].staInfo` places the host on an AP7 access
  point, the entity also exposes conditional WiFi attributes (`switchTopology`
  takes precedence when present, with `staInfo` used as fallback and for extra
  radio metrics):
  - `topology_connection_type` — `wired` or `wireless`
  - for wireless connections only: `wifi_ssid`, `wifi_band`, `wifi_rssi`,
    `wifi_ap` (the access-point name it is attached to), plus `wifi_channel`,
    `wifi_snr`, `wifi_tx_rate`, and `wifi_rx_rate` when reported in `staInfo`
- if a selected host disappears from the current Firewalla payload, the
  entity remains in Home Assistant and becomes unavailable instead of being
  silently removed

The integration always requests the full host inventory, including hosts the
Firewalla app would only show with its "Show past devices" setting enabled
(devices that have not been online in the past 7 days). A watched device that
is present but inactive is therefore reported as offline rather than removed
from the inventory, so it stays associated with its configured entity and
name.

## Watched-user monitoring

Watched users are opt-in. After selecting users in the options flow, the
integration creates one watched-user sensor per selected Firewalla user.

- each watched-user entity exposes today's total usage minutes as the primary
  state
- today's primary total prefers the proven
  `internetTimeUsageToday.totalMins` field when the local payload exposes it
- if the payload omits a total counter, the integration falls back to the
  available per-app totals instead of inventing a separate value
- attributes include associated host group when present, associated host
  names, associated host count, unique usage minutes today, per-app usage
  totals, and a manager-derived `last_active_at` value based on associated hosts,
  with `last_active_at_timestamp` carrying the same instant as epoch seconds
- `unique_usage_today` remains separate because Firewalla exposes it as a
  distinct raw field and it is not guaranteed to equal the primary total
- `app_usage_by_app` is sourced from the proven `appTimeUsageToday` payload and
  only includes apps with positive usage
- if a selected user disappears from the current Firewalla payload, the entity
  remains in Home Assistant and becomes unavailable instead of being silently
  removed

## Host-tracker monitoring

Device trackers are opt-in. After selecting eligible devices in the options
flow, the integration creates one Home Assistant `device_tracker` entity per
selected MAC-backed LAN client.

- each selected device tracker creates a distinct tracked-client device in Home
  Assistant and links it back to the primary Firewalla router device
- the tracker entity is attached to that tracked-client host and uses the
  standard router-tracker states `home`, `not_home`, or unavailable
- the tracker friendly name follows Home Assistant's translated sub-entity
  pattern as `<host name> Presence`
- entity IDs are stable at creation and are not auto-regenerated when the
  host is renamed; if you want an entity ID to reflect a new host name,
  regenerate it manually from the Home Assistant host management screen
- attributes include IP address, host group, network name, connection type,
  and last-active time when those values are available in the current runtime
  snapshot
- only MAC-backed LAN clients are eligible for device trackers
- pseudo-hosts and non-LAN identities such as `wg_peer:*`, VPN, tunnel, and
  overlay-style records are intentionally excluded
- if a selected tracked client disappears from the current Firewalla payload,
  the tracker remains in Home Assistant and becomes unavailable instead of
  being silently removed

### Host-tracker timing behavior

- device trackers use their own away window setting in the options flow
- this away window answers **presence** — "is it home" — and is separate from
  the watched-device online window, which answers **connectivity** — "is it
  connected". A host can be connected while nobody is home, so the two are
  deliberately different tolerances
- the online window is the one behind the host counters, the VPN peer counts,
  and the device list, not only the watched-device sensors
- the integration does not invent richer presence states beyond `home`,
  `not_home`, and unavailable

The integration always requests the full host inventory, including hosts the
Firewalla app would only show with its "Show past devices" setting enabled
(hosts that have not been online in the past 7 days). A tracked client that is
present but inactive is still classified by the away window, so it reports
`not_home` rather than unavailable. Because the host remains in the inventory,
its tracker stays associated with the client host and keeps its name.

### Host-tracker lifecycle behavior

- **Independent automatic trackers (`wifi_client_trackers` / `wired_client_trackers`):** Both options default to `false` in **System settings** (including on upgraded entries with absent keys). When enabled, automatic trackers are enabled, hidden by integration default, MAC-associated without creating a separate tracked-client device, and use translation-owned `{host_name}` naming.
- **Topology & `is_wired` attributes:** Picked and automatic trackers publish Wi-Fi (`ap_mac`, `bssid`, `access_point`, `ssid`, `band`, `is_wired: false`) when matched to a configured AP, or wired (`switch_mac`, optional `switch_name`, optional `switch_port`, `is_wired: true`) when attached to a switch in the topology tree.
- **Restart & restore:** Wired automatic trackers persist only `is_wired_auto` via `RestoreEntity` extra data (cleared on a Wi-Fi move); disabling automatic options prunes unpicked entries on setup and releases orphaned MAC-only device links when no same-entry entities remain.
- **Cross-fork caution:** Because this attributes-first line (`2.7.0+`) shares the `firewalla_local` domain with entity-per-counter releases, parallel installs are unsupported and downgrading across forks is unsupported.
- deselecting a device tracker removes the integration-managed tracker entity
  and tracked-client host for that config entry
- reloading or temporarily unloading the config entry preserves the registry
  identity so the tracker and tracked-client host come back with the same
  entity and host identity on setup

## Rule-backed switches

Only a supported subset of Firewalla rules can be exposed as Home Assistant
switches.

At a high level, the integration only exposes rules that fit the proven
persistent user-managed switch model. It does not try to turn every Firewalla
rule into a switch.

In practice:

- user-managed persistent rules from the supported rule families (allow, block, disturb, QoS, and **route**) may appear in the options flow
- Firewalla-managed or automatically generated rules are excluded
- temporary or auto-expiring rule shapes are excluded from switch selection
- a host-scoped Internet Block rule is listed as `block internet for <host> [<MAC>]` so you can pick the right host without matching bare rule numbers
- if a previously selected rule later disappears, Home Assistant can still show
  enough context for you to remove the stale selection cleanly

### When a selected rule is deleted on the box

Firewalla issues a **new rule number** whenever a rule is deleted and created
again, even if the new rule is identical in every visible way. The integration
selects a rule **by its number**, so re-creating a rule you had selected does
**not** reconnect the switch to it.

What that looks like: the switch stays in Home Assistant but becomes
**unavailable**, and its selected rule keeps its original name so you can tell
which one went. Deleting and re-adding a rule is a normal thing to do while
testing, so this is easy to hit.

To recover, re-select the rule in the integration's options — the new rule
appears in the selection list under its new number.

This also means the switch's `hit_count` and `last_hit` attributes are **absent**
rather than zero while it is unavailable, because there is no rule to read them
from. An absent attribute is not the same as a rule that never fired.

> **Planned improvement:** a Home Assistant **repair** notification for this case,
> so you are told which switch lost its rule instead of only seeing it go
> unavailable. Tracked as issue #53. Not implemented yet.

### Rule hit data (`hit_count` and `last_hit`)

Every rule-backed switch exposes two extra attributes, and the same values are
returned by the `firewalla_local.get_rules` service and the AI assistant's
`get_rules` tool:

- **`hit_count`** — how many times the rule has matched since it was created.
  Always a number: a rule with no recorded matches reads `0`
- **`last_hit`** — the **most recent single match**: the host involved, the
  destination, the port and protocol, and when it happened. `null` when there is
  no match to describe

They answer two questions the integration could not answer before:

- **"Why can't this host reach something?"** Find the rules governing the
  host, then read each one's `last_hit` — you can see which rule last matched,
  which host it was, and what it was reaching for.
- **"Which of my rules can I clean up?"** An enabled rule with a `hit_count` of
  `0` has no recorded matches.

Two things worth knowing:

- **This is one observation, not a log.** Firewalla keeps only the last match per
  rule, so `last_hit` cannot tell you everything a rule has ever blocked, and it
  may be days or weeks old.
- **Product-owned Device Active Protect rules report no count at all.** They are
  hidden from the rule list by default, so within what you see a `0` means no
  recorded matches.

The hidden attribute `last_hit` is a dictionary; `hit_count` is a number. Both
update on each refresh.

### Persistent rules versus temporary rules

Persistent rules:
- stay installed in Firewalla until you explicitly change or delete them
- can be paused and resumed in place
- are the rule family that the integration can expose as Home Assistant
  switches when they match the supported rule model

Temporary rules:

- are created for a short-lived timed action
- expire or disappear automatically instead of remaining installed as a normal
  paused rule
- are not treated as switch candidates by this integration

The Firewalla app remains the normal place to create rules. When you create a rule
you intend to control from Home Assistant, choose **always block** (not one of
the timed block options) and then pause it from the switch or rule service. The
timed block options create temporary rules that expire and lose their rule id.
Rules created by alarm block/unblock actions are ordinary policy rules, not a
separate alarm control surface. Use the rule switches and services below to
manage the resulting rules from Home Assistant.

## Services

The service surface is broad enough that it helps to think about it in groups,
and the sections below are organised that way: inspection and report services,
host operator services, wireless services, alarm services, and rule services.
The complete list is in [Service catalog at a glance](#service-catalog-at-a-glance).

The report-style services in this section were built primarily to help model,
correlate, and validate Firewalla data during reverse engineering.

- treat them as operator tools first, not as a fully refined long-term public
  reporting API
- they should be directionally correct and useful for automations, debugging,
  and ongoing protocol work
- the shared report envelope and major section names are more stable than the
  fine-grained field selection and presentation details

### Administrator access

The following services are registered as admin-only. Home Assistant enforces
this restriction for calls made by a signed-in user; automations, scripts, and
other calls without a user context are unaffected.

This note applies to `get_runtime_inventory`, `run_internet_speed_test`,
`wake_host`, `delete_host`, all host-setting services, `create_rule`,
`set_ssid_paused`, `pause_rule`, `resume_rule`, `archive_alarms`,
`delete_alarms`, `mute_alarm`, `unmute_alarm`, and `delete_rule`. Rule switch
entities use a separate control path and remain available to users who can
access the exposed entity.

### Inspection and report services

#### Get system overview

Use `firewalla_local.get_system_overview` for one concise, high-level summary of
the box in a single call: appliance health, the networks with their host
counts, counts for hosts, VPN peers, groups, users, rules, and alarms, and
per-WAN speed-test and quality metrics.

- **counts and identifiers only** — no host or rule records, so the payload
  cannot grow with the size of the network
- `hosts` and `vpn_hosts` each report `total`, `online`, and `offline`;
  `total` is everything the box knows about, not the connected count, and
  `vpn_hosts` is a breakdown of `hosts` rather than a separate population
- `include: ["identifiers"]` adds the group and user names and ids that
  `get_time_usage` and the rule services accept as selectors. They are
  omitted by default so the summary carries no person-level data
- `llm_access` reports the active AI tool mode and what it reaches
- non-admin, and the same data the AI assistant's Summary-only tier is built on

#### Get rule and runtime inventory

Use `firewalla_local.get_runtime_inventory` to inspect the current runtime data.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- useful for rule discovery, group and user correlation, and debugging the
  normalized runtime model
- returns structured `inventory` data plus a rendered `markdown` summary
- the `summary` block includes `hosts_total`, `hosts_online`, and
  `hosts_offline`, which use the same online definition as the system-status
  entity, plus `host_count` (the raw host records the box reported) and rule,
  group, user, and network counts
- unlike the newer report services, it predates the shared report envelope

#### Sync runtime

Use `firewalla_local.sync_runtime` to poll the box now and report when the
snapshot was taken.

- returns `synced`, `synced_at` (ISO 8601), `synced_at_timestamp` (epoch), and
  `config_entry_id`
- requests within the coordinator's ~10 second debounce window are coalesced, so
  calling it alongside other work still costs at most one poll
- the `Sync runtime` button on the appliance host does the same thing

#### Get hosts

Use `firewalla_local.get_hosts` to read the Firewalla host (host)
records: identity, IP, device type, kind, group membership, and connectivity.

- **Filters run on the box**, so narrow the result instead of listing every
  host: `host_name` (substring), `host_mac`, `group_name`, `kind`,
  `network_uuid`, `online`, and `user`
- `detail` defaults to `summary`, which omits the derivable `dns_fqdn`, the
  unreliable `dhcp_name`, and the nested `ip_assignment` (its useful parts are
  flattened to `ip_assignment_mode` and `reserved_ipv4`); use `full` for the
  complete record
- `refresh` defaults to `false`; pass `true` to poll the box first
- MAC-backed hosts appear as `kind=mac_host`; non-MAC pseudo-hosts (VPN peers)
  appear as `kind=pseudo_host` and have no MAC, so they cannot be passed to host
  actions that take one
- `online` uses the same activity-window definition as the host counts on the
  system-status sensor, so the two never disagree
- `group_name` is the key for rule lookup: pass it to
  `get_rules` as `applies_to` to find the rules that govern a host
- `monitoring` is the host's Monitoring setting from the Firewalla app;
  `false` means the box applies no rules to the host and does not track it. A
  host that never had the setting changed reports `true`, and a standalone VPN
  peer reports `null`
- `emergency_access` is `true` while the host's Emergency Access is on (none of
  its rules apply), and `emergency_access_until` is when the box turns it off by
  itself, or `null` when it has no time limit

Non-admin. For the full runtime inventory (admin-gated, much larger) use
`get_runtime_inventory`.

#### Get network config

Use `firewalla_local.get_network_config` to read one configuration-
oriented payload for a single network segment.

- use `network_uuid` for deterministic automations or `network_name` for
  interactive use
- returns the full network detail in one call: kind, VLAN ID, ethernet ports,
  IPv4/IPv6 + DHCP, DNS, advanced options (mDNS/SSDP Relay, Block ICMP), host
  count, per-host configuration, and a compact windowed usage summary
- uses the shared report envelope with `target`, `query`, `time_basis`,
  `summary`, `sections`, and `metadata`
- for a deep per-host/app/series drill-down use
  `firewalla_local.get_network_usage` instead

#### Get network segment usage

Use `firewalla_local.get_network_usage` to read one usage-oriented
report for a single network segment.

- choose one required `window`
- use `top_n` to limit ranking rows
- use `include=series` only when you need raw metric samples
- public windows are `last_60_minutes`, `last_24_hours`, `last_30_days`, and
  `last_12_months`

#### Get speed test results

Use `firewalla_local.get_speed_tests` to read normalized speed test
results.

- returns only the most recent result by default
- use `limit` to request more than one record
- use `wan_uuid` or `wan_name` to filter to one WAN when needed

#### Get internet quality report

Use `firewalla_local.get_internet_quality` to read normalized
internet-quality samples (ping latency and packet loss) for one or all WANs.

- returns only the most recent sample by default
- use `limit` to request more than one sample (the runtime keeps ~24 hours of
  15-minute buckets)
- use `wan_uuid` or `wan_name` to filter to one WAN when needed
- each sample includes `sampled_at`, `ping_target`, `ping_latency_ms`,
  `ping_latency_max_ms`, `ping_latency_median_ms`, `ping_latency_min_ms`,
  `ping_packet_loss_percent`, `wan_uuid`, and `wan_name`

#### Get live throughput

Use `firewalla_local.get_live_throughput` to answer *"what is using the bandwidth
right now?"*. It reads the box's live sampler at the moment you call it. Three
selectors decide which question it answers, and the response reports it as
`scope`:

- **one host** — `host_mac` or `host_name`. That device alone, using the box's own
  single-host query: no interface counters, and an idle device answers zero
  instead of being left out. This is the only scope that measures *that device*,
  including traffic it exchanged with another device on its own segment. It
  samples across the same window as the other scopes, because a burst looks the
  same whether you are watching one device or sixty.
- **one network** — `network_uuid` or `network_name`, which accepts a WAN as well
  as a LAN or VLAN. A WAN is how to ask what the internet link is doing, and is
  what the Firewalla app's dashboard chart shows
- **everything** — neither. Every host on every network, busiest first

The three cannot be combined: naming a host and a network together is an error.

- rates are **bytes per second**, averaged over `sample_seconds` (default 10,
  any value 2 to 30). The box itself reports 2-second rates, and streaming
  arrives in bursts (a player can pull 30 Mbps for 2 seconds, then nothing for
  8), so the service reads the box repeatedly across the window and averages the
  readings. One reading is a 2-second average, so an odd window is rounded **up**
  to the next even second — never down, so you never get less averaging than you
  asked for. The response reports the window it served as `sample_seconds`, the
  request as `sample_seconds_requested`, and `sample_count` says how many
  readings were averaged
- `hosts` are busiest first; each has `download_bytes_per_second`,
  `upload_bytes_per_second` and `total_bytes_per_second`, plus `host_name`,
  `host_ip` and its network. `hosts.count` is how many were returned and
  `hosts.available` is how many there were, so a truncated answer says so
- `interfaces` carry `download_bytes_per_second`, `upload_bytes_per_second` and
  `total_bytes_per_second` already resolved by direction, plus `network_kind`.
  The box's own counters are not published, because `rx` and `tx` mean opposite
  things on each edge: on a WAN `rx` is the download, on a LAN it is what the LAN
  sent toward the box
- **a network's figures are its interface counters, and a host's are not**
  comparable to them. The box attributes traffic to hosts on a best-effort basis,
  so a network row and the sum of its host rows will not agree, and adding them
  together counts the same traffic twice. If an aggregate interface (such as a
  `bond0` trunk above its VLANs) is present, a warning names it
- **a network total is routed traffic only.** Traffic between two devices on the
  same segment is switched and never crosses a box interface, so it does not
  appear in a network's figures — only in those devices' own figures
- nothing is polled between calls: each call reads the box a number of times
  across the window rather than once, because a single 2-second reading usually
  lands in a gap between bursts. The box starts its sampler on the first call
  and stops it about 30 seconds after the last, so a call after a quiet spell can
  take about 3 seconds longer; if the sampler started but had not attributed
  traffic to any host yet, the answer says `warming_up` and carries a warning
  rather than presenting an empty host list as an idle network

#### Get time usage report

Use `firewalla_local.get_time_usage` to read scoped historical usage for
one host, group, or user.

- select the scope with **exactly one** field: `host_mac` or `host_name`,
  `group_id` or `group_name`, or `user_id` or `user_name`
- provide explicit `begin`, `end`, and `granularity`
- uses the shared report envelope
- supports `sections`, `include=intervals`, `detail=summary`, and
  `detail=full`

#### Get flow report

Use `firewalla_local.get_flow_report` to answer *"what did this host or group
actually do, and what was blocked?"* — a question neither of the other report
services can answer, because one is scoped to a network and the other measures
time rather than traffic.

- select the scope with **exactly one** field: `host_mac` or `host_name`,
  `group_id` or `group_name`, or `user_id` or `user_name`
- `window_hours` defaults to 24
- `detail=full` adds the individual flow records, which are the only place the
  blocking rule is named; `detail=summary` returns totals and rankings

**How the target is named.** The response reports the scope in the same terms the
rest of the integration uses, so a user appears by its **user id** — matching the
watched-user entities and `get_time_usage` — and not by the internal tag the
box happens to key its flow data with:

- `target.kind` is `device`, `group`, or `user`
- `target.id` is the MAC, the group id, or the user id

A user is the one scope where the box needs something other than the identity: the
flow queries key a user by the **affiliated host-group tag**, not the user id.
That is reported honestly rather than hidden, as a resolution rather than as the
target:

- `query.resolved_type` and `query.resolved_target` are what the box was actually
  asked (`tag` and the tag id, for a user)
- `query.identity_remapped` is `true` only when the two differ

So a user can be selected by name, by user id, or by that reported tag — all three
resolve to the same thing — and `target.id` is always safe to feed back in or to
correlate against another report.

**What the window really means.** The box keeps roughly **24 hours** of flow data
and serves that much for a wider request, silently and with no error. So the
report always says what it actually covered rather than what you asked for:

- `summary.window.requested_hours` is what you asked for
- `summary.window.served_hours` is what you got
- `summary.window.is_clamped` is `true` when the two differ

Report the *served* span, not the requested one. This is a recent-activity view,
**not a history**, and an empty result means "nothing in the window that was
searched" — which is why the window is always in the response.

**What you get by default.** `detail: summary` (the default) is one request and
carries:

- `sections.totals` — download, upload, LAN-to-LAN bytes, block counts, and
  connections, each in its own field because the box overloads `count` per family
  and the units are not interchangeable
- `sections.top_download` / `sections.top_upload` — the destinations with the most
  traffic in each direction, ranked separately
- `sections.blocked` — blocked destinations, as block **counts** rather than bytes,
  with the direction only where the family carries one
- `sections.local_peers` — LAN peers, counted in connections
- `metadata.applied.host_detail` — whether per-host detail is included

`detail: records` adds the blocked and regular flow records. **This is the level to
use when diagnosing**, because it is the only one that names the rule responsible:
the summary's blocked breakdown is keyed by destination and carries no rule
reference, so *which rule stopped this* is answerable only here. That is several
thousand rows on a busy target, so it is opt-in and paginated:

- `record_count` sets the page (default 300, ceiling 5000)
- `fetch_all_records: true` walks the cursor to the end instead of taking one page;
  a walk that hits its deadline sets `truncated` and returns a cursor, so a partial
  answer is never mistaken for a complete one
- each record names the rule that blocked it; a block whose rule no longer exists
  keeps its row with no rule name and is counted in `unattributed_blocks` — an
  unattributable block is the interesting one, not one to drop

**What is withheld, and why.** A group or user report can name every host in the
group. That is not in an ordinary report by default, so per-host attribution sits
behind an explicit ask:

- `include: ["host_detail"]` adds the member ranking, each destination's host
  ids, and each record's host id and address
- destination hostnames and addresses are always returned — they are the report's
  subject, not identity
- a **device** scope needs no flag, because it names nothing beyond the device you
  asked for; `metadata.applied.host_detail` is `true` either way
- this is a **default, not a permission**. The service is non-admin, so anything it
  can return, a caller can ask for in one request; the flag keeps the household's
  host inventory out of an ordinary report rather than restricting access

#### Get WAN data usage

Use `firewalla_local.get_wan_usage` to read one normalized WAN data-usage
report for each WAN.

- by default it returns one current-month report row for every discovered WAN
- use `wan_uuid` or `wan_name` to filter to one WAN when needed
- use `current_periods`, `history_period`, `history_count`, `detail`, and
  `include=subperiods` to shape the report
- uses the shared report envelope

#### Get WAN events

Use `firewalla_local.get_wan_events` to read normalized WAN health timeline
events.

- by default it returns the most recent events across all WANs
- use `wan_uuid` or `wan_name` to filter to one WAN when needed
- use `limit` and `offset` to page through older events

#### Get alarms

Use `firewalla_local.get_alarms` to retrieve the newest active alarms and,
optionally, archived alarms.

- `limit` defaults to 10 and is capped at 500; it returns the newest matching
  records rather than a cursor page
- `refresh` defaults to `false`, so the result comes from the runtime snapshot —
  which is what makes it agree with an archive you just made. Pass `refresh: true`
  to read the box instead
- set `include_archived` to include archived alarms in the result. This requires
  `refresh: true`: the archived set is box-retained history, and the snapshot holds
  only the active set, so the combination is refused rather than quietly polled
- `alarm_type` accepts a raw `ALARM_*` identifier or the supported `security`,
  `abnormal_upload`, and `open_port` groups; the `security` group includes its
  implicit companion types
- `detail` is opt-in and makes one additional local request per returned alarm
- entity `active_by_category` counts come from the init payload, whose alarm list
  is capped at 50; check `active_by_category_complete` before treating a missing
  category as absent, and use this service when the summary is incomplete
- the box retains roughly 30 days of alarms; it does not support a server-side
  time filter
- the response includes normalized destination details, discovered silence
  exceptions, authoritative active/archive/pending counts, and shared report
  metadata

### Host operator services

#### Run internet speed test

Use `firewalla_local.run_internet_speed_test` to start a speed test on one WAN.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose the WAN with `wan_uuid` or `wan_name`; `wan_name` also accepts the
  interface name the box uses (`eth0`, `pppoe0`, `wlan0`)
- if only one WAN is available, you can omit the WAN selector; with several, the
  error lists the WANs you can choose from
- the service returns an acknowledgement and does not wait for the completed
  measurement
- if you want completed results, use `firewalla_local.get_speed_tests`
  or the WAN-scoped speed-test sensors

#### Wake host

Use `firewalla_local.wake_host` to send a Wake-on-LAN command to one host.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose one host with `host_mac`, `host_name`, or `host_id`
- `host_mac` is best for deterministic automations
- `refresh` defaults to `false`; pass `true` to poll the box first
- the service returns an acknowledgement with the resolved host and command
  details

#### Set host name

Use `firewalla_local.set_host_name` to send one host-scoped rename command.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose one host with `host_mac`, `host_name`, or `host_id`
- provide the exact `new_name` string you want Firewalla to store
- this writes the Firewalla custom host name, not the DNS hostname override
- `refresh` defaults to `false`; pass `true` to poll the box first

#### Set host DNS hostname

Use `firewalla_local.set_host_dns_hostname` to send one host-scoped DNS
hostname override through the captured `hostDomain` path.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose one host with `host_mac`, `host_name`, or `host_id`
- provide the exact `dns_hostname` string you want Firewalla to store
- this is separate from `set_host_name` and targets DNS naming rather than the
  Firewalla display or custom host name
- `refresh` defaults to `false`; pass `true` to poll the box first

#### Set host device type

Use `firewalla_local.set_host_device_type` to set one Firewalla host host
type through the captured `feedback.device.detect` path.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose one host with `host_mac`, `host_name`, or `host_id`
- provide one supported `host_device_type` value from the current runtime
  category set
- `refresh` defaults to `false`; pass `true` to poll the box first
- supported values are `desktop`, `phone`, `tablet`, `wearable`,
  `personal_default`, `console`, `smart speaker`, `tv`, `projector`,
  `entertainment_default`, `switch`, `automation`, `iot_default`,
  `peripheral`, `router`, `camera`, `network_default`, `nas`, `printer`,
  `security`, `sensor`, `car browser`, `business`, `medical`, and `ap`

#### Set host notification toggles

Use `firewalla_local.set_host_notify_when_next_online` and
`firewalla_local.set_host_notify_when_next_offline` to control host-scoped
notification toggles.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- both services reuse the same host selectors as `wake_host`
- set `enabled` to `true` or `false`
- `refresh` defaults to `false`; pass `true` to poll the box first

#### Set host emergency access

Use `firewalla_local.set_host_emergency_access` to turn Emergency Access on or
off for one host, the same as in the Firewalla app. While it is on, Firewalla
applies none of the host's rules; monitoring carries on.

**Requires an administrator**, like the other host policy actions.

- reuses the same host selectors as `wake_host`
- set `enabled` to `true` or `false`
- `minutes` (1 to 1440, optional, with `enabled: true`): the box turns Emergency
  Access off by itself when the time is up, even after a reboot. Leave it out for
  no time limit. Turning it off clears any timer. The end time is calculated from
  Home Assistant's clock, so a clock difference between Home Assistant and the box
  can shift when the box ends it
- `refresh` defaults to `false`; pass `true` to poll the box first

#### Set host monitoring

Use `firewalla_local.set_host_monitoring` to turn one host's Monitoring
setting on or off, the same toggle as in the Firewalla app. When monitoring is
off, Firewalla stops applying rules to the host and stops tracking it.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- reuses the same host selectors as `wake_host`
- set `enabled` to `true` or `false`
- the response reports the write under `monitoring`, with the same shape the
  notification toggles use under `notification`
- the host's `monitoring` value on `get_hosts` and on its watched-device binary
  sensor updates straight away, without waiting for the next poll
- `refresh` defaults to `false`; pass `true` to poll the box first

#### Set host DHCP reservation

Use `firewalla_local.set_host_dhcp_reservation` to set or clear one
host-scoped DHCP reservation on one Firewalla network.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose one host with `host_mac`, `host_name`, or `host_id`
- choose one network with `network_uuid` or `network_name`
- for `mode=static`, provide `reserved_ipv4`
- for `mode=dynamic`, omit `reserved_ipv4` to clear the reservation
- static reservations are validated against the resolved network range and
  existing reservations
- `refresh` defaults to `false`; pass `true` to poll the box first

#### Set host membership

Use `firewalla_local.set_host_membership` to move a host into a Firewalla
group or assign it to a Firewalla user, or to clear that assignment.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- choose one host with `host_mac`, `host_name`, or `host_id`
- assign to a group with `group_name` or `group_id`, **or** to a user with
  `user_name` or `user_id`, **or** pass `clear: true` to remove the current
  assignment — provide exactly one of those
- for `user_id`, either of a user's two ids works: the user's own id (the same one
  the watched-user entities and the usage reports use) or its affiliated backing tag
  (what a rule's `tag_refs` reports). Both select the same user; the write is always
  the affiliated tag, because that is how the box addresses a user
- **this service is destructive: your rules on that host are deleted.** This is
  the one irreversible part of the call. Assigning a host to a group or a user
  **permanently deletes the rules attached to that host**, including **enabled
  rules you created**, because from then on the host follows only the rules of
  the group or user it belongs to. The rules are removed from the box outright —
  they are not merely detached — and re-creating them gives them new ids, so there
  is nothing to re-attach. `clear: true` deletes them too, leaving the host with
  no rules until you add some. This mirrors the Firewalla app, which warns you at
  assignment time. The response reports what was removed in `host_rules.removed`
- **rules attached to groups or users are not affected.** Those rules stay exactly
  as they were, including the rules of the user this host is leaving, and they
  still cover that user's other hosts. Only rules scoped to **this host** are
  deleted. A host in a group has no rules of its own, so re-assigning a host
  that is already in a group normally deletes nothing
- **a host has exactly one membership.** Assigning a group to a host that is
  already assigned to a user therefore *replaces* the user assignment rather
  than adding alongside it. This mirrors the Firewalla app, which shows groups
  and users together but allows only one selection
- group selectors match groups only, and user selectors match users only. A
  group and a user can share a name, so this separation is what keeps a call
  from silently targeting the wrong kind
- if a name matches more than one group or user, the service fails with the
  matching candidates and you should use the id field instead
- `refresh` defaults to `false`; pass `true` to poll the box first
- the response reports the membership `before` and `after` plus a `changed`
  flag, so an automation can tell whether the call actually altered anything, and
  `host_rules.removed` listing the rule ids that were deleted

#### Delete host

Use `firewalla_local.delete_host` to permanently remove one or more host
hosts from the Firewalla box. It is a destructive action and requires
explicit acknowledgement.
**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- **destructive confirmation:** you must set `confirm: true`; without it the
  service aborts. There is no undo — the host is permanently removed and
  re-adding requires it coming back online
- **one or many hosts:** provide `host_mac` as a comma-separated list of MAC
  addresses
- **skip on unmatched:** a MAC that does not resolve to a current host is
  skipped (reported as `skipped`/`not_found`), not treated as a fatal error —
  the remaining hosts are still processed
- the service returns a per-host result envelope showing each MAC's status
  (`success`, `failed`, or `skipped`/`not_found`)
- `refresh` defaults to `false`; pass `true` to poll the box first
- deleting a host that is also in your watched-device or device-tracker lists
  simply stops appearing in those choices after the next refresh; the saved
  option lists are not modified

### Wireless services

#### Get wireless status

Use `firewalla_local.get_wireless_status` to read the current Firewalla
wireless configuration as structured data.

- returns the SSID profiles (SSID, band, encryption, WPA3, paused state, VLAN,
  interface) and the access points (name, model, channels, LED, TX power,
  country, mesh mode, timezone, pause-WiFi/ACL state, and client count)
- for Firewalla boxes without AP7 access points, the returned sections are
  empty

#### Set SSID paused

Use `firewalla_local.set_ssid_paused` to pause or resume one wireless network.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.
(SSID profile).

- provide `ssid_profile_id` — either the profile UUID or the SSID name (e.g.
  "Universe Guest")
- provide `enabled` — `true` to enable (unpause) the network, `false` to pause
  it
- the pause applies to the SSID across all AP7 access points (a global
  SSID-level control, not per-AP)
- the per-SSID toggle switches expose the same control as native entities

### Alarm services

#### Mute alarm

Use `firewalla_local.mute_alarm` to create an alarm silence. An explicit scope
prevents an omitted selector from silently becoming a box-wide mute.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- `alarm_target_type` is `alarm_type`, `domain`, or `ip`
- for `alarm_type`, set `alarm_target_value` to the raw alarm type such as
  `ALARM_GAME`; for `domain` or `ip`, provide the matching destination value or
  an `alarm_id` from which it can be resolved
- select the scope with **exactly one** field: `host_mac` or `host_name`,
  `group_id` or `group_name`, `user_id` or `user_name`, `network_uuid` or
  `network_name`, or `all_hosts: true` for every host
- `duration` is `1h`, `today` in the Firewalla box's timezone, or `always`
- standalone mutes can be removed by the `exception_id` returned by
  `get_alarms`; mutes created from an active alarm may also be located by its
  `alarm_id`

#### Unmute alarm

Use `firewalla_local.unmute_alarm` to remove a silence by `exception_id`, or an
alarm-linked silence by `alarm_id`. Provide exactly one identifier. Use
`get_alarms` to discover silence exception IDs.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

#### Archive alarms

Use `firewalla_local.archive_alarms` to move one active alarm or all active
alarms into the archive. Archiving is recoverable; the records remain visible
through `get_alarms` with `include_archived: true` and `refresh: true`, because
the archived set is read from the box rather than the cached snapshot.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- provide exactly one of `alarm_id` (that alarm) or `alarm_status: active` (the
  whole active set)

#### Delete alarms

Use `firewalla_local.delete_alarms` to permanently delete one alarm or a selected
active/archive set. Deletion cannot be undone.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- provide exactly one of `alarm_id` (one alarm) or `alarm_status` (`active` or
  `archived`)
- set `confirm: true` to acknowledge permanent deletion

### Rule services

**A rule id does not survive deletion.** A rule that is deleted loses its id, and a
temporary rule that expires loses it the same way. Re-creating an equivalent rule
afterward produces a **new** id rather than reusing the old one, and ids are never
reused.

Inside the Firewalla app this does not matter, because the app addresses a rule by its
contents. It matters here, because the rule id is the link this integration holds: a
rule switch selection, an automation, or a stored `rule_id` stops matching a rule that
was deleted and re-created, even though the rule looks identical on the box.

So the practical guidance is to **pause and resume rules you intend to keep**, because
those are in-place changes that preserve the id, and to use deletion or temporary rules
only for rules you do not intend to reference again.

#### Get rules

Use `firewalla_local.get_rules` to read the live policy rules as a flat,
selectable list: rule id, name, action, enabled and paused state, target, scope,
and any originating alarm.

- **Use it to resolve a rule target** before calling `pause_rule` or
  `resume_rule` — those take a rule id, and this is the non-admin way to find one
- defaults to the **user-visible** rule set, so the box's product-owned DAP and
  family rules are hidden; `include_purpose` adds them, and
  `include_system_managed` adds rules owned by a Firewalla subsystem such as
  alarm-intel auto-blocks
- optional filters: `enabled`, `action`, `target_type`, and `applies_to` (the
  group, user, or network name a rule governs)
- `applies_to` is the value from a host's `group_name`, which is how you go from
  a host to the rules that govern it

Non-admin.

#### Create rule

Use `firewalla_local.create_rule` to create a persistent block rule, optionally
scoped to an alarm's target.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- provide `alarm_id` to build the block from that alarm's target and host
  scope, which records the alarm id on the new rule (this is what the assistant's
  `block_alarm_target` tool does)
- or provide `target_type` and `target_value` explicitly, with **exactly one**
  scope selector: `host_mac`/`host_name`, `group_id`/`group_name`,
  `user_id`/`user_name`, `network_uuid`/`network_name`, or `all_hosts: true`
- returns the created rule's id, which is what `delete_rule` needs to undo it

This is a wide-reaching action, so the wide scope has to be asked for: there is no
form of this call that applies everywhere by accident. Blocking a specific alarm
target is the bounded case.

A user scope is written as the user's **affiliated tag**, which the box uses to
address a user. You still select the user by its own id or name, and `get_rules`
reports the resulting `tag_refs` so the two round-trip.

#### Pause rule

Use `firewalla_local.pause_rule` to pause a managed rule.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

- intended for an existing persistent rule that already exists on the box
- provide `rule_id`, which `get_rules` resolves
- optionally provide `duration` or `resume_at`
- if you provide neither, the rule remains paused until resumed

#### Resume rule

Use `firewalla_local.resume_rule` to resume a paused managed rule immediately.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

Like `pause_rule`, this operates on an existing persistent rule rather than
creating a new rule for you.

#### Delete rule

Use `firewalla_local.delete_rule` to permanently remove one live policy rule by
its `rule_id`. This also removes a rule created by an alarm block action because
that action is represented as an ordinary policy rule.

**Requires an administrator.** This action is registered as an admin-only
service. Automations and scripts are unaffected — Home Assistant only enforces
the check for calls made by a signed-in user, so a non-admin user cannot invoke
it directly.

Set `confirm: true` to acknowledge that rule deletion removes its enforcement
and cannot be undone.

Alarm block and unblock actions in the Firewalla app create or remove ordinary
policy rules. There are no `block_alarm` or `unblock_alarm` services. Use a
selected rule switch to enable or disable a supported persistent rule, or use
`pause_rule` and `resume_rule` for temporary control. Use `delete_rule` to
permanently remove a rule from Home Assistant.

## Reauthentication and host changes

- if credentials stop working, Home Assistant can trigger reauthentication with
  a fresh QR payload
- if the local host changes, use the integration reconfigure flow instead of
  deleting and re-adding the host

## Known limitations

- discovery is not implemented
- only the currently supported rule subset is exposed as switches
- watched-device VPN state is intentionally deferred until the host-to-VPN
  mapping is proven
- system-level online and offline host counts may use integration-derived
  aggregation when the raw payload does not expose a trustworthy aggregate
  online flag
- watched-user totals currently rely on the proven `internetTimeUsageToday` and
  `appTimeUsageToday` user payloads
- watched-user entities do not expose a last-app-used field because that value
  is not yet proven in the local contract
- human-readable target list names are not available: Firewalla resolves those
  from cloud MSP subscription data (`mspData.targetlists`) that this integration
  never requests, so rules that target a `TL-` list show the raw
  `TL-` identifier instead of a friendly name
- current WAN usage is exposed as a status-sensor attribute for summary and
  automation use, not as separate per-WAN entities
- WAN networks never report `top_talkers`: the box assigns no hosts to a WAN
  interface, so the attribute is always an empty list. LAN, VLAN, and VPN
  networks report the top 5 hosts by combined traffic; hosts that have
  transferred nothing are not ranked
- broader mutation surfaces remain intentionally out of scope until they are
  proven by protocol evidence
- this is a community integration and not an official Firewalla support
  channel

## Troubleshooting pairing

If pairing fails, start with the simplest checks first.

Before collecting any packet capture, update to the latest Firewalla Local
build and try pairing again. The pairing process was reworked to match the
native Firewalla app flow more closely, so the first retry after updating may
already succeed without any additional troubleshooting.

### Basic checks

1. Confirm Home Assistant can reach the Firewalla local address you entered.
  If `fire.walla` does not resolve correctly on your network, retry with the
  Firewalla LAN IP instead. For reference, communication occurs over port 8833.
2. Generate a fresh QR code in the Firewalla app and copy the raw JSON again.
  The QR payload is time-limited, so stale content can fail even when the
  rest of the setup is correct.
3. Make sure Home Assistant has outbound internet access during pairing.
  The long-term data path is local, but the initial pairing flow includes a
  cloud-brokered credential exchange.
4. Make sure your Home Assistant instance is not isolated from the Firewalla
  management IP by VLAN or firewall policy.

### Enable debug logging before first pairing

If the integration has not been configured successfully yet, use manual Home
Assistant logger configuration before retrying.

Add this to your Home Assistant configuration:

```yaml
logger:
  default: warning
  logs:
    custom_components.firewalla_local: debug
```

Then restart Home Assistant and retry pairing.

This is the most reliable way to capture first-pair failures because there may
not be a config entry yet, which means entry-scoped diagnostics are not always
available.

### If an entry already exists

If Firewalla Local already appears in **Settings -> Devices & Services**, you
can usually enable debug logging from the Home Assistant UI for the integration
and then retry the failing action.

If the entry loads successfully, you can also download integration diagnostics.
Diagnostics are useful for existing entries, but they do not replace the log
capture for a first-time pairing failure.

### What to capture for support

If pairing still fails after updating and retrying, the next step is a paired
comparison capture. The current support workflow is designed to stay simple and
usually takes around 10 minutes.

When asking for help, try to include:

1. Whether you used `fire.walla` or a direct IP address
2. Whether this is a first-time pairing or a reauthentication attempt
3. One successful phone pairing capture from the same environment
4. One Home Assistant pairing-attempt capture from the updated integration
5. The Home Assistant log output from the failed attempt after debug logging
   was enabled
6. Diagnostics from the integration UI if the config entry already exists

The Windows capture helper generates a local safe report zip from cleartext
packet metadata so you can usually share the comparison output without sending
the raw `.pcap` publicly.

The pairing logs now distinguish QR validation, cloud provisioning, and local
runtime validation failures, which makes support triage much more direct.
