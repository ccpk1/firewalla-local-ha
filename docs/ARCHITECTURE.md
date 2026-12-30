# Firewalla Local architecture

## Purpose

This document defines the durable architecture contract for the Firewalla Local Home Assistant integration.

It describes how the repository is built, where responsibilities belong, and which constraints must remain true as the integration grows.

## Product naming

- GitHub repository name: `firewalla-local-ha`
- Home Assistant UI name: `Firewalla Local`
- Home Assistant integration domain: `firewalla_local`
- Home Assistant package path: `custom_components/firewalla_local/`

## Mission

The integration provides local runtime access to a Firewalla box from Home Assistant.

The architecture supports:

- QR-based pairing and credential establishment
- signed local REST communication over port `8833`
- coordinator-backed runtime polling
- rule-backed switches, appliance-monitoring entities, watched-device monitoring, watched-user daily-usage monitoring, and supporting services
- a future opt-in `device_tracker` surface for MAC-backed LAN hosts only
- diagnostics, reauthentication, and repair-ready user flows

The architecture does not support speculative fallback paths, duplicate runtime layers, or convenience abstractions that blur ownership boundaries.

It also does not support VPN, pseudo-host, or tunnel-only presence tracking for
Home Assistant `device_tracker` entities. Those records do not map cleanly to
Home Assistant home or away semantics and must not be forced into that model.

Watched-device binary sensors and `device_tracker` entities also use separate
configurable activity windows. Watched-device connectivity uses a shorter
online window, while `device_tracker` presence uses a separate away window in
general options.

## Quality references

Use these documents together:

- `docs/ARCHITECTURE.md`: structural contracts and ownership boundaries
- `docs/DEVELOPMENT_STANDARDS.md`: coding, typing, translation, and lifecycle rules
- `docs/QUALITY_REFERENCE.md`: compact mapping from quality expectations to repository evidence
- `docs/RULE_MODEL.md`: durable policy-rule interpretation, switch eligibility,
  and metadata contracts

## Lexicon standards

Use terms consistently across code, documentation, diagnostics, and review.

| Term | Meaning |
| --- | --- |
| Device | The physical Firewalla box represented in the Home Assistant device registry |
| Config entry | The Home Assistant configuration record for one paired Firewalla box |
| Domain | The Home Assistant integration domain `firewalla_local` only |
| Rule | A normalized Firewalla policy rule from runtime data |
| Item type / record type | A Firewalla data category such as a rule, tag, host, or network profile |
| Host | One Firewalla endpoint or client record from runtime data; never a Home Assistant device registry record |
| Host name | The primary user-facing Firewalla host label exposed by the integration as `host_name` |
| DNS hostname | The per-host DNS label exposed by Firewalla runtime data and normalized as `dns_hostname` |
| DNS domain | The segment-level search domain derived from DHCP configuration and normalized as `dns_domain` |
| DNS FQDN | The fully qualified local-domain value exposed by runtime data and normalized as `dns_fqdn` |
| DHCP name | The DHCP-origin hostname value exposed by runtime data and normalized as `dhcp_name` |
| User-facing identity | The app-visible person or device label the integration should prefer for entity names and attributes when Firewalla also exposes an internal backing group or tag |
| Host device type | The Firewalla host classification exposed by detect or feedback data and normalized as `host_device_type` |
| Rule template | The persisted matching contract used to find the intended live rule even if the live rule ID changes |
| Runtime snapshot | The coordinator-owned normalized in-memory view of the current Firewalla state |
| Registry | The manager-owned indexed runtime structure derived from the raw Firewalla payload |
| Scope metadata | Networks, hosts, tags, targets, and related applicability data that describe a rule but are not standalone entities |
| Entity | A Home Assistant platform object only |
| Device tracker | A Home Assistant `device_tracker` entity surface for one selected MAC-backed LAN host; never shorthand for the Firewalla box device or generic host inventory |
| Unique ID | The stable Home Assistant registry identifier supplied by the integration |
| Entity ID | The Home Assistant registry string generated and owned by Home Assistant |
| Identity anchor | The immutable value used to tie the config entry and device to the physical box |

Critical rule:

- never use `entity` to refer to a Firewalla rule, target, network, tag, or other normalized runtime record
- never use `domain` to describe a Firewalla item type, record type, or rule-specific behavior
- never use `device` for Firewalla endpoint inventory, naming fields, or selector behavior unless the code is explicitly referring to a Home Assistant device registry concept

### Vocabulary: `host`, with one exception

**`host` is the word for a Firewalla endpoint, on every surface** — machine and human
alike. There is no second register. A service field, an enum value, a published
discriminator, an entity attribute key **and its label**, a service description, and
an LLM tool description all say `host`.

This replaced an earlier two-register rule — "machine says `host`, human says
`device`" — which measurement did not support. Service-facing text already said `host`
**111 times against 26** for `device`, so the human register was never `device`; the
attribute labels were the outlier, and the rule was describing an intention rather
than the code. One word is both simpler and what the code was already doing.

**The one exception: where `device` means a Home Assistant device-registry concept.**
This is the critical rule above, not a carve-out from it:

- **`device_tracker`** — Home Assistant's own platform name. It is not ours, it is not
  translatable, and it must not be renamed. Our options text that talks about
  *device trackers* is naming an HA concept and stays.
- **the device registry** — entities that create device-registry entries, and the
  options a user picks to do so (*"Devices to expose as device trackers"*), are about
  Home Assistant devices.

Everything else that names a Firewalla endpoint is `host`. Measured support: all 15
device selector fields are `host_*`, every device-facing service name uses `host`
(`get_hosts`, `wake_host`, `set_host_membership`), no service is named `*device*`, and
service text says `host` four times for every `device`. A new field that departs from
this is the deviation, and must say what forced it.

**The vendor says `device` for a host, and we do not echo it.** Firewalla's flow rows
name the host `device`, `deviceIP` and `devicePort`, and its host tag names are
`deviceTags`. None of that survives into a published key, because in Home Assistant a
*device* is already a device-registry entry — a different concept — and a `host` that
is sometimes a `device` is the ambiguity this vocabulary exists to remove.

This is not a special case for one word. Translating the vendor's record keys into ours
is what the record layer does generally, and it is visible in the same row: `dstMac`
publishes as `destination_mac`, `pid` as `blocked_by_rule_id`, `type` as `block_type`,
`intf` as `network_id`, `country` as `region`. The keys kept verbatim are the ones that
are already exact and are not the host concept — `port`, `protocol`, `apid`, `category`,
`app`. `device` was the one vendor word that could not be kept, so it becomes `host`
everywhere it is published.

**A published *value* follows the same rule as a published key.** `destination_kind` is
`host` / `domain` / `ip` / `peer`; it was `host` / `domain` / `ip` / `device`, and that
fourth one was ours rather than the vendor's — it meant a destination named by a LAN
peer's id. `peer` is what the record layer already called it everywhere else
(`peer_id`, `local_peers`, `_serialize_local_peer`), so the value now matches the
vocabulary the code had already chosen, and no published value names a host as a
`device`.

Two published keys are still easy to misread once the prefix is gone, and are documented
at their source: `host_port` is a **port on** that host rather than a host, and `host_id`
is **not always a MAC** — a VPN peer's id is not one.

The separate rule for wire *values* is unchanged: where the box or its API uses a word in
input we must send, the wire's spelling stays (`target_type`'s `remotePort`, the `tag` /
`utag` / `intf` reference prefixes).

So the boundary is: **the vendor's record keys are read at the record layer and
published in our vocabulary**, and the reconciliation happens where the raw row is
normalized into a model, never in the published row.

Identity presentation rule:

- when Firewalla exposes both an app-visible user identity and a backing group or tag used only to model assignment, Home Assistant-facing surfaces must prefer the user-facing identity
- backing group names are implementation details unless the surface is explicitly diagnostic or inventory-oriented
- this rule applies to normalized rule applicability, watched-user associations, and host-backed entity attributes derived from group membership
- when normalized rule applicability uses an affiliated user identity in place of a backing group name, the accompanying applicability kind must also be `user` so label and kind stay aligned on Home Assistant-facing surfaces

Group and user collection rule:

- the runtime group collection mirrors the Firewalla app: it holds plain groups and user assignments together in **one collection**, because both are host tags at the protocol level
- every entry carries a kind discriminator of `group` or `user`; consumers must use it rather than inferring from the entry's name or id
- an entry is a `user` entry when its tag appears as some user record's `affiliatedTag` (equivalently, when the tag's `policy.userTags` is populated). Classification is by **linkage, never by name**
- a user entry's display name is the **user's** name. The backing tag's own name is an implementation detail and must never be rendered: it may be a bare UUID, or a stale legacy label left over from the period when a Firewalla user was modelled as a group
- a user entry also carries the affiliated user id, so a consumer can resolve the full user record without a second lookup
- counts are reported from the same classification that produced the collection: the group count counts `group` entries only, and user affiliations are legible through the user collection and user count rather than a second derived field. A separately computed affiliation count could only ever disagree through a defect, so it is deliberately not reported
- device-to-user association joins continue to use the backing tag id in `host.group_ids`; the kind discriminator does not change how membership is resolved on a host
- **`host.user_ids` is always empty on a real box.** It is built from the host-level `userTags` array, which Firewalla never populates: a device assigned to a user carries the user's affiliated backing tag in `host.tags` instead (measured on the dev box: 0 of 211 hosts have any `userTags`, while 32 are assigned to a user). Each user maps 1:1 to exactly one backing tag, so that tag id is the whole association. Any consumer resolving "which devices belong to this user" must go through the tag, never through `host.user_ids` alone

## Protocol baseline

The repository assumes the following protocol facts:

- first-time pairing begins from the Firewalla QR JSON payload
- provisioning uses the required cloud-assisted bootstrap sequence

  *(The full pairing protocol from QR through cloud login, rendezvous, group
  polling, and symmetric key decryption is documented in
  `docs/REVERSE_ENGINEERING_WORKFLOW.md#pairing-protocol-full-sequence`.)*

- local runtime communication uses encrypted HTTP POST requests to
  `http://{local_ip}:8833/v1/encipher/message/{gid}`
- local runtime credentials include `gid`, `eid`, `aid`, and the decrypted
  symmetric key
- key generation and signing require SPKI public PEM and PKCS#8 private PEM
  handling

Transport questions and mutation-surface questions are separate concerns. Unverified mutation details do not justify weakening the protocol boundary.

## Identity contract

The immutable Home Assistant identity anchor is the QR `license` value.

Rules:

- `license` is the primary device registry identity anchor
- `license` is the config-entry identity anchor
- `gid` is a connection parameter, not a device identifier
- IP addresses and hostnames must never be used as unique identifiers
- entity unique IDs must remain stable across IP changes, host changes, and re-pairing that preserves the same box identity

This rule keeps registry identity independent from mutable connection details.

### Scoped identity

A scope is a device, a group, or a user. Each has exactly one caller-facing
identity, and every surface must use it. The published `kind` is a machine value, so
per the register boundary it is `host` for a device.

| Scope | Published `kind` | Published identity |
| --- | --- | --- |
| device | `host` | the MAC |
| group | `group` | the group id |
| user | `user` | **the user id** |

Rules:

- **The caller-facing identity is not the protocol target.** The box keys flow data
  by a protocol pair (`host` / `tag`), and for a user that pair means the
  **affiliated backing tag**, not the user id. The affiliated tag is an
  implementation detail of how the box addresses a user; it is not who the user is.
- **A service reports the scope's identity as the target.** `target.id` is the
  device MAC, the group id, or the user id. A protocol target that differs from the
  identity is reported **separately and explicitly** as a resolution, never as the
  target.
- **`target.kind` uses the machine register** — `host`, `group`, `user`, `network`,
  `rule`, `alarm`, `silence`, `ssid`. The protocol's own word (`tag`) must not appear
  as a target kind, and neither must the human word `device`; one is an internal
  detail, the other is prose. This is the register boundary applied to `kind`.
  The set covers every object the integration publishes as a target, not only the
  report scopes: a control tool's result names a rule, an alarm, a silence or an
  SSID, and that is the same question. One vocabulary, so a reader who learns it
  from a report is not contradicted by a tool result.
- **Anything a service reports as an id, it must also accept as a selector.** A
  report that hands out an id its own resolver rejects is a defect, not a
  limitation. Where a protocol target is remapped (a user), the resolver accepts the
  identity, the human label, **and** the reported resolution, so a caller echoing
  a value from a previous response keeps working.
- **An association is not an identity.** Where the box models something as a
  backing object plus metadata (a user's affiliated tag, a host's watched state),
  the association is surfaced as an attribute describing a relationship, never
  promoted to the identity.
- **A network reports `kind: network` and carries its own type separately.** The
  box's `lan` / `vlan` / `vpn` / `wan` distinction is real information, so
  collapsing it into the kind loses it; it belongs on a `network_kind` field.
- **Where a coarse kind is lossy, publish the specific one beside it.** `kind`
  collapses the **eight known** vendor categories into four — `bond` and `bridge`
  both become LAN, `wireguard`/`amneziawg`/`openvpn` all become VPN, `phy` and
  `wlan` both become WAN — and an unlisted category falls back to the box's own
  `meta.type`. The collapse is deliberate and worth keeping: it is what lets a
  caller ask for a VPN without knowing the three ways a VPN can be built. But it
  was previously also the *only* thing published, so AmneziaWG and WireGuard were
  indistinguishable. `interface_category` carries the vendor's own category
  verbatim beside the kind, which recovers all three collapses in one field, at no
  cost to the coarse filter. Splitting the enum instead would have been the wrong
  move: it destroys the coarse filter, renames entities, and changes a published
  attribute value, all to gain what one additive field gives.

### Selecting a scope

Every service that takes a scope takes it the same way, and the shape is not a matter
of taste — it is what makes the mistakes impossible rather than merely detectable.

- **Typed pairs, never a kind plus free text.** A scope is selected by `host_mac` or
  `host_name`, `group_id` or `group_name`, `user_id` or `user_name`, `network_uuid`
  or `network_name`. An identifier field matches identifiers and a label field matches
  labels, which is the point: one free-text field cannot make that distinction, so it
  will match a group id against a user's *name* and return the wrong scope's data.
- **Exactly one, and nothing else.** None is an error and two is an error. Two fields
  of the *same* pair is also an error, because supplying both is an ambiguous request
  rather than a preference. One shared helper enforces it and one pair of translation
  keys reports it, so the caller reads one sentence wherever they meet it.
- **The wide scope is a flag, not an omission.** `all_hosts: true`. On the wire the
  wide scope *is* an empty selection, so a selector that gets dropped by mistake would
  silently widen a rule or a silence instead of failing. The flag means an accidental
  global change has no representation.
- **A user is addressed by its affiliated tag, and selected by either of its ids.** The
  tag collection holds groups and users together, and a user entry's `group_id` is its
  affiliated backing tag. A rule's user attachment is therefore written as a
  *group-prefixed* reference to that tag — not as the user id, and not under a `utag:`
  prefix. A group and a user are never interchangeable, so the substitution lives in
  one resolver rather than in each service. **A user selector accepts both ids**: the
  user id, because that is the identity every surface publishes, and the affiliated
  tag, because that is what the services which write it report back. A selector that
  accepts only one of the two is broken in one direction or the other.

These rules exist because they were broken twice, in opposite directions. A service
published a user by its affiliated tag and used the protocol vocabulary for its
target kind, making it the only surface to disagree with the watched-user entities
and `get_time_usage` about how a user is named. The correction then set the
kind to `device` — fixing the protocol leak and introducing a lexicon violation,
because the register boundary was not consulted. Both are recorded here so the next
change has a rule rather than a precedent. Consistency here is a correctness
property, not a style preference.

## Layered architecture

The integration is built as a small layered system with explicit ownership and concrete module homes.

### Directory layout

The runtime should converge on named directories with clear ownership:

- `custom_components/firewalla_local/api/`
	- `client.py`
	- `auth.py`
	- `crypto.py`
	- `exceptions.py`
	- `models.py` when protocol-only structures justify it
- `custom_components/firewalla_local/managers/`
	- `__init__.py`
	- `base_manager.py`
	- `integration_manager.py`
	- `host_manager.py`
	- `rule_manager.py`
	- additional manager files only when a separate orchestration boundary is justified
- `custom_components/firewalla_local/helpers/`
	- `entity_helpers.py`
	- `service_helpers.py`
	- `runtime_inventory.py` if inventory reporting remains a read-only helper over manager-owned registry data
	- additional Home Assistant-aware helper modules only when shared runtime glue clearly belongs outside a manager or platform file
- `custom_components/firewalla_local/utils/`
	- pure utility modules such as duration parsing or other framework-independent helpers
- `custom_components/firewalla_local/`
	- `coordinator.py`
	- `entity.py`
	- `models.py`
	- platform files
	- flow files
	- diagnostics and service entry points

### Layer responsibilities

| Layer | Home Assistant imports | Owns state mutation | Owns protocol work | Responsibility |
| --- | --- | --- | --- | --- |
| `api/` | No | No | Yes | Crypto, auth, transport, request and response handling |
| coordinator | Yes | Config-entry writes only | No | Routing, refresh orchestration, availability handling, config-entry updates, and raw payload handoff |
| `managers/` | Yes | Yes | No | Rule matching, registry indexing, lifecycle reconciliation, command orchestration, optimistic updates |
| `helpers/` | Yes | No | No | Shared Home Assistant-aware lookup, registry, entity, and service helper functions |
| `utils/` | No | No | No | Pure framework-independent helper functions |
| entities and services | Yes | No | No | Presentation surfaces and user interaction entry points |
| models | No, unless explicitly HA-specific | No | No | Typed structures and normalized data models |

### Architectural rules

- `custom_components/firewalla_local/api/` is the only protocol boundary
- nothing in `api/` may import `homeassistant.*`
- the coordinator is primarily a router and refresh orchestrator, not a business-logic owner
- the coordinator may schedule refreshes, track availability, own config-entry writes, and hand raw or normalized refresh inputs to the manager layer
- config-entry writes belong to the coordinator because the coordinator owns the integration instance lifecycle and reload semantics
- `managers/` is the single source of truth for rule resolution and command orchestration
- at minimum the runtime should have:
	- `IntegrationManager` for config-entry-scoped lifecycle, Firewalla appliance device lifecycle, entity lifecycle, and shared orchestration concerns
	- `HostManager` for normalized endpoint-host inventory plus watched-device and MAC-backed device-tracker orchestration
	- `RuleManager` for rule resolution, registry indexing, command handling, optimistic updates, and read-model generation for rule-backed surfaces
	- `UserManager` for watched-user identity, usage shaping, total and unique fallback handling, and host-association joins
- `helpers/` contains Home Assistant-aware shared helper code only and must not become a second manager layer
- `utils/` contains pure functions only and must not import `homeassistant.*`
- entities must consume manager-owned resolved state and must not re-implement matching, filtering, or mutation payload construction
- services must delegate to manager methods and must not become a second business-logic path
- models should stay typed and lightweight rather than accumulating orchestration logic
- shared report code such as runtime inventory must not live as an unowned root module; it must belong either to the owning manager or to a clearly named helper module built around manager-owned data
- multi-instance behavior must be designed in from the start rather than retrofitted later

## Runtime boundary details

### API boundary

Files under `custom_components/firewalla_local/api/` own:

- key generation
- PEM serialization and signing
- HTTP transport
- request envelope construction
- protocol response parsing
- API exception taxonomy

The API layer returns typed integration-facing results and raises typed integration exceptions.

### Coordinator boundary

The coordinator owns:

- routing refresh outputs into the runtime layer
- runtime polling cadence
- refresh timing and availability transitions
- config-entry data and options updates
- update-listener and reload routing for entry-scoped configuration changes
- conversion of raw client responses into the current runtime snapshot input
- log-once unavailable and log-once recovery behavior

The coordinator does not own:

- rule-template matching
- entity selection logic
- service dispatch
- dynamic entity reconciliation
- optimistic command behavior

The coordinator is the runtime router between the API boundary and the manager-owned orchestration layer.

The coordinator is also the owner of config-entry writes because config-entry mutation is part of integration instance lifecycle management rather than rule-specific business logic.

### Manager boundary

Manager modules under `custom_components/firewalla_local/managers/` own:

- rule-template matching
- normalized registry construction and indexing
- lookup helpers for rule-backed surfaces
- write-path orchestration for enable, disable, pause, create, update, and delete operations
- optimistic in-memory state updates after successful commands
- reconciliation when options change or backing rules disappear
- shared lifecycle policy for add, update, remove, and orphan handling

At minimum:

- `IntegrationManager` owns shared integration concerns that cut across platforms or rule actions, including Firewalla appliance device lifecycle, entity lifecycle, startup or reload coordination, and other entry-scoped orchestration that should not live in the coordinator
- `HostManager` owns normalized endpoint-host inventory, watched-device lookup state, device-tracker lookup state, and host-scoped orchestration for watched-device, device-tracker, and host-derived summary surfaces
- `RuleManager` owns rule-specific behavior, including registry indexing, rule-template matching, runtime inventory inputs, and rule-command orchestration
- `UserManager` owns watched-user identity, usage shaping, selection lookups, host association joins, total and unique fallback handling, and user-scoped orchestration for the proven user-usage surface
- `WirelessManager` owns the AP7 wireless surface, including SSID profile and access-point normalization from the raw init payload, wireless read models, and the confirmed `networkConfig` write path for SSID pause/resume
- normalization owned by `api/` and manager-owned view shaping must preserve the distinction between raw backing group identity and the app-facing identity actually shown to Home Assistant users

Manager methods are the single write and mutation path for runtime behavior above the API layer.

Cross-manager rules:

- direct cross-manager writes are forbidden
- cross-manager orchestration must use explicit entry-scoped signaling or clearly defined coordinator-managed routing contracts when more than one manager reacts to the same transition
- direct read-only calls between managers are acceptable only when they do not create hidden mutation coupling
- managers must not reach into each other's private state or bypass the owning manager's public contract

### Helper boundary

Helper modules under `custom_components/firewalla_local/helpers/` own shared Home Assistant-aware support code such as:

- entity lookup helpers
- service-input normalization helpers
- shared `DeviceInfo` and registry helper logic when that logic does not belong in a manager
- read-only report helpers such as runtime inventory rendering, but only when the underlying data contract is owned by a manager

Helpers may depend on Home Assistant, but they must not become business-logic owners or alternate write paths.

### Utility boundary

Utility modules under `custom_components/firewalla_local/utils/` own pure framework-independent helpers such as:

- duration parsing
- value normalization helpers
- other reusable pure functions

Utilities must not import `homeassistant.*`.

### Entity and service boundary

Entities and services own:

- exposing manager-backed state to Home Assistant
- validating Home Assistant-facing inputs
- mapping failures into translation-ready Home Assistant exceptions
- attaching all surfaces to the correct device and config-entry scope

They do not own command construction, direct protocol calls, or duplicated rule-resolution logic.

## Presence and device-tracker contract

Device-tracker presence is a separate surface from watched-device monitoring.

Rules:

- watched-device connectivity remains a `binary_sensor` concern and continues to
	model bounded online or offline monitoring for selected hosts
- device-tracker presence must use a separate opt-in `device_tracker` platform
	rather than overloading watched-device binary sensors
- device-tracker selection must be stored independently from watched-device
	selection in config-entry options
- device-tracker entities must be limited to MAC-backed LAN hosts only
- pseudo-hosts such as `wg_peer:*` and VPN-related identities must never become
	`device_tracker` entities
- this exclusion is intentional design policy, not a deferred implementation
	phase, because those identities do not map honestly to Home Assistant home or
	away state
- device-tracker state should resolve to `home`, `not_home`, or unavailable
	only
- device-tracker entities must reuse the existing manager-owned host inventory
	and online-state contract rather than introducing a new polling path or a new
	transport read
- device-tracker entities must remain entry-scoped, opt-in, and stable under
	multi-instance loading just like watched-device entities
- each selected tracked client must create its own Home Assistant device
	record keyed to the tracked client's MAC address
- each tracked-client device must set `via_device_id` to the primary Firewalla
	router device for the owning config entry so the Home Assistant UI keeps the
	client devices grouped under the Firewalla integration
- the `device_tracker` entity must attach to the tracked-client device rather
	than remaining standalone or attempting to attach directly to the router
	device
- tracked-client device lifecycle must be manager-owned and explicit: create on
	selection, preserve while selected but temporarily missing, and remove device
	registry linkage when the client is no longer managed by the config entry

Implementation guidance:

- the first device-tracker slice should use `DeviceTrackerEntity` with
	`source_type=router`
- selection UX should mirror the watched-device options-flow pattern while
	remaining a separate options bucket
- missing device trackers should remain selectable as unavailable placeholders
	rather than being silently dropped from saved options
- client-device registry creation should be driven from one integration-owned
	helper or manager path so `identifiers`, `connections`, `via_device_id`, and
	removal behavior stay consistent across setup, reload, and deselection
- the `device_tracker` entity must declare that same manager-owned tracked-client
	`DeviceInfo`, including the MAC connection, because Core 2026.11 and later
	expect a `ScannerEntity` to provide it; older Core ignores the declaration
- tracker metadata may expose bounded host facts such as IP, network name,
	connection type, and last active time, plus matched Wi-Fi or wired topology
	(`is_wired`, AP/switch identifiers bounded to 128 UTF-8 bytes), but must not
	invent zone or GPS-like semantics
- automatic Wi-Fi (`wifi_client_trackers`) and wired (`wired_client_trackers`)
	trackers are independently opt-in (default `false`), hidden by integration
	default, use translation-owned `{host_name}` naming, never create new
	per-client devices (`DeviceInfo()` when unattached), and persist only
	`is_wired_auto` via `RestoreEntity` extra data

## Storage and state contract

Firewalla state is split into three tiers.

### Tier 1: Config entry

The config entry stores only durable connection material and user preferences.

#### `ConfigEntry.data`

Permitted durable connection material:

- `license`
- `gid`
- `eid`
- `aid`
- Firewalla local IP address
- decrypted symmetric key

#### `ConfigEntry.options`

Permitted user preferences:

- selected rule templates or equivalent durable selection inputs
- future user-controlled feature enablement and presentation preferences

Rules:

- `ConfigEntry.data` contains connection material only
- `ConfigEntry.options` contains user preferences only
- the integration must not persist live runtime payloads into the config entry
- the integration must not persist the full discovered rule list into the config entry

### Tier 2: Runtime data

`entry.runtime_data` contains live objects only.

Permitted runtime objects:

- API client
- coordinator
- manager and related runtime collaborators

Rules:

- runtime data is rebuilt during setup
- runtime data is never treated as durable storage

### Tier 3: In-memory runtime snapshot and registry

Live Firewalla state exists only in memory.

Rules:

- the coordinator owns the current runtime snapshot
- the manager owns the indexed registry derived from the current raw payload or normalized snapshot input
- the repository must not create custom storage files to cache live Firewalla state between reboots
- restart behavior is always fresh poll plus reconstruction of runtime objects

## Normalized registry pipeline

The integration must normalize the Firewalla init payload once per refresh path and expose a shared indexed registry for consumers.

The local init request always includes `includeInactiveHosts: true`, so the
runtime snapshot covers the full host inventory the Firewalla box knows about,
including devices that have not been online recently (what the Firewalla app
surfaces as "Show past devices"). Hosts that are present but inactive remain in
the inventory and are classified by the existing `stale` and activity-window
logic rather than being dropped from the snapshot.

Rules:

- repeated per-platform parsing of the raw init payload is forbidden once a shared registry exists
- shared indexed lookups such as `rule_index` and resolved applicability metadata must be built centrally
- `runtime_inventory.py`, entities, services, and future platforms must consume shared normalized outputs instead of each performing their own ad hoc scans
- caching or lazy lookup is allowed only when it preserves correctness and remains subordinate to the current refresh cycle
- persisted rule-template matching must tolerate optional upstream field evolution without silently changing the intended user-selected rule identity

## Mutation ownership and optimistic updates

All rule mutations flow through the manager layer.

Rules:

- the manager is the only integration layer above `api/` that may orchestrate create, update, delete, enable, disable, or pause operations
- **a successful command must update in-memory runtime state**, so the next read agrees with it. This is required rather than optional: when it was optional, only the two managers whose entities needed it implemented it, and every other mutation forced a box poll to make a write visible
- **both views of an inventory are republished together** — a manager holding a derived index beside the coordinator snapshot must rebuild the index from the same tuple it publishes, or the two disagree. A host deletion once popped the host out of the index while the snapshot still carried it, so `get_host` returned nothing while `get_hosts` still listed it
- a derived count may be adjusted by the delta the operation implies rather than recomputed, because it is the box's own number and the next refresh is the authority
- the coordinator refresh remains the later source of truth
- optimistic state must remain in memory only
- if later polling disagrees with the optimistic state, the refreshed state wins and the discrepancy is treated as a runtime reconciliation concern

**A pre-write read may inform the report; it may never suppress the write.** A check against current state reads the cached snapshot, which can be a poll interval old. On a stale "already in state" it would skip the write and report success while the box is in the other state — `pause_rule` did exactly that, so a rule resumed on the box in that window looked already-paused and the user was told nothing needed doing. The call happens regardless, and these operations are idempotent, so the cost is one request.

**A write that cannot resolve its target re-reads before failing.** Resolution uses the snapshot, so a host that just joined or was just renamed is absent from the *view* rather than from the box. Raising `not_found` there is wrong: a miss is retried once after a refresh, costing a poll only in the case that would otherwise have failed.

## Config-entry scope contract

All runtime behavior is scoped to one config entry.

Rules:

- service calls must resolve one explicit target entry
- lifecycle reconciliation must mutate only the owning entry scope
- no service, manager, or helper may rely on first-loaded-entry behavior
- diagnostics, reload, unload, reauth, and repair paths must remain entry-scoped

Instance isolation rules:

- manager signaling, helper lookups, and cleanup paths must remain scoped to one config entry
- entity unique IDs must encode entry scope so future multi-instance cleanup remains deterministic
- config-entry lifecycle operations must never mutate another entry's device, entities, or runtime data

### LLM API scope

The LLM/MCP tool surface follows the same rule: **one `llm.API` per config entry**,
registered on setup and unregistered on unload, so every tool is permanently bound
to the box it was created for.

- each tool injects its own entry id into the backing service call, so a tool call
 cannot target another box and the model never passes an entry identifier
- the API id is `firewalla_local-<config entry id>`. The entry id is assigned by
 Home Assistant, never reissued, and unaffected by a rename or by a sibling
 entry, so the id cannot move; it is both the MCP URL and the value `mcp_server`
 stores to select an API
- the API *name* is the entry title, and the title is display only. It is kept
 unique among entries because Home Assistant namespaces merged tools by API name
 and would otherwise produce colliding tool names; identical titles are
 disambiguated with a short entry-id suffix
- the configured tool mode is per entry, so one box can be read-only while another
 permits control

Home Assistant exposes a registered LLM API through `mcp_server`, which serves it to
Assist and to any MCP client. Each entry therefore appears as its own selectable API
with its own URL; several can be merged, and Home Assistant then namespaces the tools
by entry title.

#### How guidance reaches a model

Three layers of text, each with one job, and no two of them say the same thing.

| Layer | Scope | Delivered by |
| --- | --- | --- |
| `SYSTEM_MODEL` | true across every tool | the API prompt, and `system_model` on `get_system_overview` |
| Family injection | true across one family | prepended to every description in that family |
| Description body | true of one tool only | that tool's own description |

Three layers rather than one because **no single channel reaches every client**:

- The **API prompt** is Assist's, and Home Assistant's MCP server serves it only
 through MCP's `prompts` primitive. A client must invoke that explicitly; the
 clients in common use send `tools/list` and nothing else. (The server does not
 populate `InitializeResult.instructions`, and the MCP client ignores the field
 anyway.)
- **`system_model`** arrives only if the agent has already called
 `get_system_overview`. An agent that goes straight to a write tool never sees it.
- A description's **family injection** arrives with `tools/list`, unconditionally.

So the tool descriptions are the only text every client is guaranteed to receive,
and the injection is how a rule is stated once and still reaches all of them. An
agent that lists tools and immediately calls `set_host_group` therefore knows the
membership warning, because it is in that description rather than only in a prompt
it was never sent.

Each family block opens with the same **orientation question** — whether the agent
can explain what a Firewalla host is and how a rule reaches one, and if not, that
`get_system_overview` returns the model defining it. It is phrased as a question the
model can answer about its own state rather than a request to be careful, names one
concrete remedy, and bounds itself to once per session, so it does not cause a call
before every read. The control and destructive variants bind it *before writing*,
since a wrong write against a live network costs more than a wrong read.

The division of labour, and the rule for deciding where a sentence belongs:

- **`SYSTEM_MODEL`** carries anything true of all 39 tools: the vocabulary, units
 and the `_at`/`_timestamp` pair, both result envelopes, `undo`, the rule-scope
 model, and the membership-deletes-rules warning.
- **A family injection** carries what is true across that family *and absent from
 the model*. Read adds that a default result omits optional detail. Destructive
 adds that the family cannot be undone. **Control adds nothing beyond
 orientation**, because every control-wide rule it could carry is already in the
 model.
- **A description body** carries what is true of one tool: its arguments, its
 enums, its own failure modes.

A rule that applies to two tools rather than a whole family belongs in those two
bodies, not in a block repeated across twenty-five.

#### The injection is structural

Both base classes carry an `_injection` class attribute and prepend it in
`__init__`:

```python
class _FirewallaControlTool(llm.Tool):
    _injection: str = CONTROL_INJECTION
```

The destructive tools override it with `DESTRUCTIVE_INJECTION`. A tool therefore
cannot be added without a block: subclass the base and it inherits the family
injection, or override it deliberately. `test_every_tool_carries_its_family_injection`
enforces it in both directions — every tool starts with a block, every destructive
tool gets the destructive one, and no other tool does. The failure being guarded
against is not a wrong block but a **missing** one, which is how the description
prose once drifted a rename behind without anything failing.

Two rules for this layer:

- `llm_tools_common.py` must stay free of `homeassistant.helpers.llm` imports. The
 tool modules are guard-loaded for the Core 2026.10 LLM contract, but `SYSTEM_MODEL`
 is imported by `services.py` to serve on the overview, so this module has to stay
 importable outside that guard
- a description is written for a **machine consumer**: field → meaning, one fact per
 line, no justification clauses. Prose explaining why a rule exists costs tokens on
 every request and changes no behaviour. `test_every_identifier_in_a_description_resolves`
 keeps the prose honest about the payload it describes

## Entity architecture

Entities are derived views over manager-owned state.

Rules:

- all entities must attach to the license-anchored device
- entities must remain stable under live rule-ID churn when the same selected logical rule can be matched through the stored template contract
- groups, users, networks, tags, and targets may inform entity behavior but are not automatically entity types themselves
- rule-backed pause actions are service-driven unless a later architecture decision explicitly introduces a native entity control for them

Rule control model:

- persistent user-managed rules that support pause or resume must be treated as
	one shared control family unless evidence proves otherwise
- switch eligibility must be derived from shared control semantics rather than
	target type alone
- family-specific fields such as schedule, quota, disturb, QoS, app identity,
	and port-forward details are metadata surfaces layered on top of the shared
	control model, not separate control systems
- temporary rules remain a separate family defined by true expiry behavior, not
	by descriptive metadata alone
- the durable interpretation details live in `docs/RULE_MODEL.md`

SSID entity model (AP7):

- SSID profiles are a single global object in `networkConfig.apc.profile`, not
	duplicated per AP, so per-SSID entities attach to the Firewalla box device
	(the controller), mirroring the per-network entity pattern
- each SSID exposes a connectivity binary sensor (state = enabled, not paused)
	and a toggle switch that calls the confirmed `networkConfig` write path
- the SSID pause is a global SSID-level control across all AP7s; per-AP
	`pauseWifi` is a separate, deferred surface
- SSID entities are gated on AP7 presence (`networkConfig.apc.assets` non-empty)
	so non-AP7 users see nothing
- naming mirrors the network pattern: `{ssid_kind} {ssid_name} Status` for the
	sensor and `{ssid_kind} {ssid_name}` for the switch, with "SSID" as the kind
	prefix, via translation placeholders

AP device model (AP7):

- each AP7 access point in `networkConfig.apc.assets` becomes its own Home
	Assistant device, keyed by its MAC (`build_ap_device_identifier`), linked to
	the Firewalla box device via `via_device_id`
- device lifecycle is manager-owned: `async_reconcile_ap_devices` creates,
	updates, and prunes AP devices at setup, mirroring the tracked-client device
	pattern; the tracked-client and AP prune loops each skip the other family
- each AP7 device exposes a system-status binary sensor
	(`FirewallaAccessPointStatusBinarySensor`) carrying the AP telemetry snapshot
	(channel, LED, TX power, country, mesh mode, timezone, pause-WiFi/ACL state,
	client counts, radio temperature, CPU, memory, latency, uplink speed, boot
	time) and a Health binary sensor carrying the live health state; AP metrics
	stay attributes rather than per-metric entities
- the AP device name follows the Firewalla app (source of record); entity IDs
	are stable at creation and are not auto-regenerated on device renames — users
	regenerate them manually via the Home Assistant device management screen
- AP entities are gated on AP7 presence (`networkConfig.apc.assets` non-empty)
	so non-AP7 users see nothing

Switch-enabled rule policy:

- switch eligibility must be defined through one manager-owned logic path
- the same switch-candidate policy must drive live manager behavior, options-flow fallback behavior, and runtime inventory reporting
- only a subset of Firewalla rules should be switch-enabled because the
	integration is intentionally limited to rule shapes that behave like stable
	user-managed on or off controls
- the switch policy should be action and purpose driven, not target-type driven
- Firewalla-managed, temporary, auto-expiring, or otherwise non-persistent rule shapes must remain outside the switch surface
- review reasons and missing readable names are presentation hints and must not
	be used as the sole reason to treat a rule as non-controllable
- explicit purpose exclusions may narrow the exposed subset further even when a
	rule is technically controllable
- user-facing documentation may describe this as a supported subset, but the exact filtering logic remains an internal manager contract

Shared entity rules:

- `custom_components/firewalla_local/entity.py` is a required core file for the first multi-platform runtime buildout
- the shared base entity should provide typed coordinator and manager access, common `DeviceInfo`, and common availability behavior
- shared entity behavior should be centralized rather than repeated across platform files when the same availability or identity logic appears more than once

Unique ID structure rules:

- entity unique IDs must include the integration instance identifier, the immutable object identifier, and a suffix describing the entity surface
- the device identity remains license-anchored even when entity unique IDs include `config_entry.entry_id` for multi-instance isolation
- the suffix must remain stable so registry cleanup and targeted removal logic can classify owned entities reliably

Entity metadata rules:

- entity attributes should expose a concise `purpose` or equivalent metadata field when it materially helps users understand what the entity controls or represents
- purpose metadata must clarify the intended scope of the entity without leaking internal implementation detail or sensitive payload fields
- metadata should be manager-derived and consistent across platforms rather than improvised independently by each entity class
- metadata should be exposed as optional grouped rule details such as schedule,
  expiry, quota, app identity, disturb shaping, QoS, and port-forward context
  when those fields exist on the normalized or raw rule surface

Parallel update rules:

- coordinator-based platforms should explicitly declare `PARALLEL_UPDATES = 0` when entities do not poll independently
- platform concurrency policy must be explicit rather than left to defaults
- if a future platform performs direct device operations outside the coordinator model, its parallel update limit must be justified by the protocol or device behavior

## Naming contract

The repository uses translation-owned naming.

Rules:

- the integration supplies stable unique IDs anchored to immutable identifiers
- Home Assistant owns the final `entity_id`
- user-facing names must come from translation keys, not Python-side `_attr_name` strings or forced suggested object IDs
- mutable labels such as rule names, watched users, and watched devices must flow through `_attr_translation_placeholders`
- entities with mutable labels must refresh `_attr_translation_placeholders` during coordinator updates and invalidate the cached `name` before writing state
- unique IDs must remain stable and name-independent so app-side renames never create duplicate entities or replace entity identity
- normalized host identity must keep human-facing naming separate from DNS-facing naming
- the normalized host contract is `host_name`, `dns_hostname`, `dns_domain`, `dns_fqdn`, `dhcp_name`, and `host_device_type`
- compatibility aliases such as duplicate `display_name` or `fallback_name` fields must not be reintroduced once a normalized host contract exists

### Reuse before invention

New work must follow the field names, identity vocabulary, and result shapes that
already exist for the same concept. Introducing a second name for one thing, or one
name for two things, is a defect even when the new code is internally consistent.

Before adding a field, an identity, or a service parameter, find the existing
pattern and match it:

- **A name is a contract.** Reuse the established term. `user_id` is a user id
  everywhere; it must not become `uid`, `target_id`, or an affiliated tag in one
  surface.
- **Units live in the name.** A field carrying bytes is not `count`; a field
  carrying a block count is not `bytes`. The box overloads `count` per family, so a
  generic name is how two incompatible measurements become interchangeable.
- **One concept, one shape.** If two services answer a related question, their
  envelopes, target blocks, and vocabulary must agree. The shared `_serialize_report_*`
  helpers exist so this is the path of least resistance.
- **Identity is cross-service.** A consumer must be able to correlate two reports
  about the same device, group, or user without a mapping table.

### Deviations must be justified

A deviation from an existing name, identity, or shape is allowed only when it is
**necessary**, and it must be recorded in three places:

1. **The plan** — what is different, and the measurement or wire evidence that
   forces it.
2. **The code** — a comment at the point of deviation stating why the established
   pattern could not be used, so the next reader does not "fix" it back.
3. **The user-facing docs** — if a caller can observe the difference.

A deviation with no backing detail is not a design decision; it is drift. "It
seemed clearer" is not a justification. "The endpoint rejects the user id and
returns zero rows while the affiliated tag returns 578, measured on 10 users" is.

Where a name is genuinely new because the concept is new, say so explicitly rather
than leaving a reader to infer whether it is a mistake.

## Translation and error contract

User-facing runtime behavior must be translation-ready.

Rules:

- config-flow, reauth, repair, and service failures must map to specific translation keys by failure class
- diagnostics and logs must remain useful without exposing secrets
- exception taxonomy must remain structured from the API layer through the Home Assistant layer

## Security and diagnostics contract

Rules:

- QR payloads and durable connection material are sensitive inputs
- diagnostics must redact secrets, tokens, identifiers, and host-sensitive values
- logs must never expose decrypted payloads, PEM material, signatures, or symmetric-key material
- troubleshooting output should focus on failure class, endpoint behavior, and status shape rather than sensitive values
- init diagnostics redact `switchTopology` and `switchInfo` via a strict allowlist (masking node names, addresses, `deviceName`, `wgPubKey`, LLDP identity/description, hashes, and error text) and omit sensitive source branches (`weakPasswordScanResult`, `scan.upnp`, `dataUsagePlan`, `recentBlockStatsAggr`, `dailyInboundBlockStats`)
- status anchors enforce a 12,288-byte compact-JSON integration attribute budget (keeping full HA state below 16,384 bytes for the recorder), shedding trailing details deterministically with `details_truncated: true`

## Structural evolution rules

- add a shared base entity only when at least two platforms need the same abstraction
- introduce `managers/` as the durable home for orchestration logic rather than keeping that logic in entities, services, or the coordinator
- introduce `helpers/` for shared Home Assistant-aware support code, not for business orchestration
- introduce `utils/` for pure reusable functions, not Home Assistant glue
- keep root-level modules limited to true integration entry points and shared core modules; move specialized reporting or orchestration support under the owning manager or helper directory
- do not collapse the `api/` package back into a monolith
- do not introduce compatibility wrappers or duplicate runtime paths for convenience
- keep the repository minimal by default, but never at the expense of clear ownership boundaries
