# Firewalla Local host-scoped rule label (issue #75)

## Initiative snapshot

- Initiative: Host-scoped rule label for device Internet Block rules
- Issue: <https://github.com/ccpk1/firewalla-local-ha/issues/75>
- Status: Completed — 2026-12-28
- Branch: `ccpk1/issue75-host-rule-label`
- Change size: one production file, several test files, documentation/comments

## Completion summary

- Host-scoped Internet Block rules (`target: TAG`, `type: mac`, no `tag`, host
  MACs in `scope`) now resolve their readable name through the host inventory as
  `<host_name> [<MAC>]`, falling back to the MAC alone for an unknown host or a
  host named after its own MAC.
- The fix lives in `FirewallaApiClient._resolve_target_name` via a new
  `_resolve_host_scope_name` helper; host lookup keys and scope entries are both
  normalized with `normalize_mac_address`.
- `applies_to` / `applies_to_kind` remain tag-backed group/user/network scope;
  `scope` keeps the host MACs, and `target` stays `null` for `TAG`-scoped rules.
- Config-flow options, switch names, `get_rules`, runtime inventory, and
  diagnostics all pick up the label from the single normalization change.
- Docs updated with host-scoped naming and the durable-rule guidance (create an
  **always block** and pause it; timed app blocks are temporary rules that lose
  their rule id).
- Confirmed against the dev box: rule `813` now lists as
  `[813] block internet for Wopet [A0:9F:10:68:0D:3C] (enabled)`.

## Validation record

- `python -m ruff check .` passed
- `python -m ruff format .` applied
- `python -m mypy custom_components/firewalla_local` passed (50 source files)
- `python -m pytest tests/ -q` passed (947 tests)

## Problem

A host-scoped "Internet Block" rule created for a single host in the Firewalla
app is a third rule shape the model does not name today:

```json
{"pid":"813","action":"block","target":"TAG","type":"mac",
 "scope":["A0:9F:10:68:0D:3C"],"dnsmasq_only":true,"disabled":"0"}
```

- `target: "TAG"` with `type: "mac"` sets `is_tag_scoped`, but there is **no
  `tag` key**. The host is carried in `scope` as a MAC.
- `api/client.py` `_resolve_target_name` resolves `TAG` only through `tag`, so
  `target_name` is `None`.
- `api/client.py` `_resolve_rule_applicability` also reads only `tag`, so
  `applies_to` is empty.
- `models.py` `format_policy_rule_name` sees `is_tag_scoped` with nothing to
  name and returns bare `block internet`.

Evidence from the dev box (`192.168.200.129`, 2026-12-27):

| Item | Current | After fix |
| --- | --- | --- |
| Host | `name: "Wopet"`, `mac: "A0:9F:10:68:0D:3C"` | same |
| `target_name` | `None` | `Wopet [A0:9F:10:68:0D:3C]` |
| `scope` | `("A0:9F:10:68:0D:3C",)` | unchanged |
| Options label | `[813] block internet (enabled)` | `[813] block internet for Wopet [A0:9F:10:68:0D:3C] (enabled)` |

Group/user rules are unaffected and already read correctly:

- `[430] block internet for NET_INFRASTRUCTURE (enabled)` (group, `tag:56`)
- `[488] block internet for SHARED_GAMING (enabled)` (user, `tag:71`)

The rule already passes switch-candidate filtering; it appears in "Edit exposed
rules" and is only unreadable there. The MAC is already normalized and
published in `scope`; the gap is presentation only.

## Decisions (locked)

1. **Resolve host scope into `target_name`, leave `applies_to` alone.**
   `scope` holds host MACs and `applies_to` + `applies_to_kind` + `tag_refs`
   hold tag-backed group/user/network scope. This is the documented contract in
   `docs/ARCHITECTURE.md`, `services.py` `_serialize_rule_summary`, and the
   `get_rules` tool description ("A host is never listed here: its rules are in
   `scope`"). Do not promote host scope into `applies_to`.
2. **Label format: `{host_name} [{MAC}]`.**
   - Bare host name in the prose, matching `for Quarantine` / `for SHARED_GAMING`
     so no `host` word is added to the label. The kind stays in `scope` /
     `applies_to_kind`.
   - Append the MAC in brackets using the existing `name [identifier]` rule
     convention (`models.py` `format_policy_rule_name` target display).
   - Unknown MAC or host name equal to the MAC: render the MAC alone.
   - Multiple scope MACs: join with `, `.
3. **Fix it in normalization.** One `_resolve_target_name` change propagates to
   every surface that calls `format_policy_rule_name` / `format_policy_rule_label`:
   config-flow options, switch entity name and state attributes, `get_rules`,
   runtime inventory, flow-manager rule names, and diagnostics. No second
   formatter.
4. **Vocabulary is `host`.** Never `device` for a Firewalla endpoint
   (`docs/ARCHITECTURE.md` lexicon). This applies to code, comments, tests and
   docs.
5. **Durable-rule direction.** Only persistent rules become switches. The user
   is told to create the app rule as an **always block** and then **pause** it
   (switch or rule service); the app's timed block options create temporary
   rules that expire and lose their id, so they stay excluded. The filter already
   enforces this: `supports_rule_switch` excludes `is_temporary`.
6. **Not in this change:** host names as `applies_to` filters, rule-ID rebinding
   or repair notifications (issue #53), entity-ID renames for existing selections.

## Phase 1 — Normalize host scope in `api/client.py`

File: `custom_components/firewalla_local/api/client.py`

1. Import `normalize_mac_address` from `..utils.mac`.
2. In `build_runtime_snapshot`, normalize lookup keys once:

   ```python
   host_lookup = {
       normalize_mac_address(host.mac) or host.mac: host.host_name for host in hosts
   }
   ```

3. In `_resolve_target_name`, `_RULE_TARGET_TYPE_MAC` branch:
   - Non-sentinel target: return `hosts.get(normalize_mac_address(target) or target)`.
   - Sentinel `TAG`: keep the existing `tag` resolution first; when no tag
     resolves, fall back to the new host-scope helper:

     ```python
     scope_name = self._resolve_host_scope_name(raw_rule, hosts=hosts)
     if scope_name:
         return scope_name
     ```

4. Add helper `_resolve_host_scope_name(self, raw_rule: dict[str, object], *, hosts: dict[str, str]) -> str | None`:
   - Read `raw_rule.get(_RAW_RULE_SCOPE_KEY)`; accept only a list of non-empty
     strings.
   - Normalize each entry with `normalize_mac_address` (`_RAW_RULE_SCOPE_KEY`
     already exists; reuse it).
   - Per MAC:
     - `host_name = hosts.get(normalized_mac)`
     - if `host_name` is `None` or `host_name.casefold() == normalized_mac.casefold()`:
       `display = normalized_mac`
     - else `display = f"{host_name} [{normalized_mac}]"`
   - Deduplicate preserving order; join with `", "`; return `None` when empty.
5. Do **not** change `_resolve_rule_applicability`, `format_policy_rule_name`,
   `format_policy_rule_label`, or `config_flow.py`.

Why no model change: `format_policy_rule_name`'s `is_tag_scoped` branch already
renders `f"{rule.action} internet for {rule.target_name}"` when `target_name`
is set. A custom `_name` still wins first, as today.

Automatic pickup for existing selections: `FirewallaRuleManager.load_selected_templates`
replaces a persisted template `name` with `format_policy_rule_name(live_rule)`
when the live rule exists, so an already-selected host rule renames itself on
the next refresh.

## Phase 2 — Tests

### `tests/components/firewalla_local/test_client.py`

Add coverage for the host-scoped `TAG` shape (today the fixture only covers the
`tag` form, rule `736`). Use host `{"mac": "A0:9F:10:68:0D:3C", "name": "Wopet"}`
and raw rule `813` above. Assert:

- `target_name == "Wopet [A0:9F:10:68:0D:3C]"`
- `scope == ("A0:9F:10:68:0D:3C",)`
- `applies_to == ()` and `applies_to_kind == ()`
- Existing tag-backed rule `736` still resolves `target_name == "Quarantine"`.

Parametrized edge cases:

- scope MAC absent from `hosts` → `target_name == "A0:9F:10:68:0D:3C"`
- host name equal to MAC (ignoring case) → MAC alone
- lower-case scope MAC still resolves through the normalized lookup
- multiple scope MACs → `"Wopet [A0:9F:10:68:0D:3C], Hub [B0:...]"`

### `tests/components/firewalla_local/test_models.py`

- Add `format_policy_rule_name` + `format_policy_rule_label` test for a rule with
  `target="TAG"`, `target_type="mac"`, `scope=("A0:9F:10:68:0D:3C",)`,
  `target_name="Wopet [A0:9F:10:68:0D:3C]"`:
  - name `block internet for Wopet [A0:9F:10:68:0D:3C]`
  - label `block internet for Wopet [A0:9F:10:68:0D:3C] (enabled)`
- Keep the existing global rule (`scope=()`) assertion `block internet`.

### `tests/components/firewalla_local/test_config_flow.py`

- Add a host-scoped rule `813` (scope MAC, `target_name` set) to the options-flow
  snapshot fixture used by the rule-selection tests.
- Assert the new option:
  `"813": "[813] block internet for Wopet [A0:9F:10:68:0D:3C] (enabled)"`.
- Confirm existing entries `735`–`743` are unchanged.

### `tests/components/firewalla_local/test_rule_manager.py`

- Extend the candidate test with a host-scoped `TAG` rule and assert it is a
  candidate and its choice label includes the host name and MAC.

### `tests/components/firewalla_local/test_runtime_inventory.py`

- Add a host-scoped rule and assert the record's `label`/`name` include the host
  and that `review_reasons` no longer contain `missing_readable_target_name` or
  `missing_tag_target_resolution`.
- Existing tag-scoped expectations for `736` stay as they are.

### `tests/components/firewalla_local/test_services.py`

- Add a `get_rules` case for a host-scoped rule:
  - `name == "block internet for Wopet [A0:9F:10:68:0D:3C]"`
  - `target is None` (the `TAG` sentinel stays suppressed)
  - `scope == ["A0:9F:10:68:0D:3C"]`
  - `applies_to == []`, `applies_to_kind == []`
- `test_get_rules_names_a_tag_scoped_rule_through_its_label` stays unchanged.

### `tests/components/firewalla_local/test_switch.py`

- Optional: assert `ATTR_RULE_NAME` for a selected host-scoped template carries the
  host name. No template/entity unique-id change is expected.

Keep all test wording on `host` (vocabulary tests enforce this).

## Phase 3 — Docs and comments

- `docs/RULE_MODEL.md`
  - *Identity and naming metadata*: a host-scoped Internet Block rule
    (`target: TAG`, `type: mac`, no `tag`, `scope` holds host MACs) resolves its
    readable name from host inventory as `host_name [MAC]`, MAC-only when the
    host is unknown or the name equals the MAC; host scope stays in `scope`.
  - *Rule identity model*: operational guidance that durable rules are created
    as an **always block** and paused/resumed, because temporary app blocks
    expire and lose their id.
- `docs/USER_GUIDE.md`
  - *Persistent rules versus temporary rules*: create the internet block in the
    app as **always block**, then pause the switch/rule; do not use the app's
    timed block options for something the integration controls.
  - Rule-selection section: host Internet Block rules show as
    `block internet for <host> [<MAC>]`.
- `docs/ARCHITECTURE.md`: lexicon table row *Scope metadata* says
  "Networks, **devices**, tags, targets" — change `devices` to `hosts` to match
  the vocabulary section.
- `custom_components/firewalla_local/services.py`: update the comment above
  `_serialize_rule_summary`'s `target` key (currently "A rule either targets a
  value or is scoped by a group/user, never both") to describe the third shape:
  a host-scoped Internet Block carries the `TAG` sentinel target and host MACs in
  `scope`, with the readable host name in `target_name`; `target` is still
  published as `null`.
- `docs/MCP_TOOL_REFERENCE.md` (`get_rules`): note that host-scoped internet
  blocks are named `block internet for <host> [<MAC>]` while their host stays in
  `scope`, so `applies_to` filtering is unchanged.

## Phase 4 — Validation and PR

Run in `/workspaces/firewalla-local-ha`:

```bash
python -m ruff check .
python -m ruff format .
python -m mypy custom_components/firewalla_local
python -m pytest tests/ -v
```

Optional full gate: `bash ./utils/quick_lint.sh`.

PR against `main`, `Closes #75`.

- Release summary: host-scoped Internet Block rules are now named by host
  (`block internet for <host> [<MAC>]`) instead of the bare `block internet`.
- Docs impact: user guide updated for rule naming and persistent-rule guidance.
- No breaking change: published `scope`, `applies_to`, `target` and rule IDs are
  unchanged; only the generated readable name gains the host.

## Out of scope

- Putting host scope into `applies_to` / `applies_to_kind` or accepting host
  names in `get_rules(applies_to=...)`.
- Rule-ID durability, matching by shape, or repair notifications (issue #53);
  the durable-rule guidance is documentation only.
- Renaming entity IDs of already-selected rules (entity unique IDs are keyed by
  `source_rule_id`, so selections remain intact).
- Removing the unused `FirewallaApiClient._build_host_lookup` helper.

## Risks and edge cases

- **MAC casing** — the wire uses uppercase, but normalization is applied to both
  the lookup keys and every `scope` entry so case cannot break resolution.
- **Unknown host** — a MAC not in host inventory falls back to the MAC, so the
  label can never return to the bare `block internet`.
- **Diagnostics redaction** — `target_name` and `scope` are both already in the
  redaction key lists (`helpers/snapshot_redaction.py`), so including the MAC in
  `target_name` adds no new exposure.
- **Entity naming** — newly selected host rules slugify the host and MAC into
  the entity ID; existing unique IDs are unaffected.
- **Custom name** — a user-defined `_name` still overrides the generated label
  because `format_policy_rule_name` checks it first.
