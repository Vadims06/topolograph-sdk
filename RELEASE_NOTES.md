# Release Notes - topolograph-sdk v1.2.0

Requires Topolograph 3.3.0 for names and slugs. With an earlier server `name` and `slug` are `None`.

- `graph.name` is the name you gave the graph, `graph.slug` its short identifier, which a refresh or a rename does not change.
- `topo.graphs.get_by_time("k7f3m9qa")` and `topo.graphs.delete(...)` take the slug as well as `graph_time`.
- The `name` filter of `topo.graphs.list()` and `get()` also searches the graph's name.

# Release Notes - topolograph-sdk v1.1.0

Requires Topolograph 3.2.2 for the new arguments.

- `graph.events.adjacency(node=...)` keeps the events of one router, or of the links between two.
- `graph.events.networks(node=..., prefix=...)` keeps the events a router reported, or of one network.
- An admin group is returned as 0x and eight hex digits: `add_edge(admin_group='0x1')` gives `0x00000001`.

# Release Notes - topolograph-sdk v1.0.0

Requires a Topolograph release whose API answers with standard objects.

| SDK | Topolograph |
|---|---|
| up to 0.7.0 | 3.x, answers before standard objects |
| 1.0.0 and later | the release with standard objects |

The API answers with four objects: Node `{type, node_id, display_name, systemid, router_id}`, Link
`{type, edge_key, src, dst, local_ip_address, remote_ip_address, cost}`, Network
`{type, prefix}` and Path `{cost, nodes, links, matched?, sid_list?}`. The SDK
exposes those field names as they are.

`node_id` is the router's key in the graph. An IS-IS router without a TE Router ID is keyed by a minted
`127.0.0.x` address, so read `router_id` for the Router ID: it is `None` for such a router and `systemid`
holds the IS-IS System ID (`None` for OSPF and BGP-only routers).

## Breaking changes

- `Path` holds the path answer: `from_`, `to`, `cost`, `paths` (Path objects, not name lists),
  `links_without_backup`, `overload`. Removed: `unbackup_paths`, `sid_lists` (read `sid_list`
  of each item of `paths`).
- `Network` holds an item of the networks answer: `prefix`, `is_backuped`, `areas`,
  `advertised_by` (each entry a Node with `cost`, `area`, `metric_type` beside it). Removed: `network`, `attributes`.
- `Srv6PathResult.from_` is new; segment `nodes` and `paths` are Node and Path objects.
- `paths.shortest_to_many`, `paths.resolve_route`, `graph.cspf_path`, `graph.edges_list`,
  `graph.networks_list` return the new answers (see their docstrings).
- `paths.what_if` answers `result: {connected, subgraphs, links_total, links, ...}` with `pagination`.
- `paths.node_failure_reaction` and `paths.edge_failure_reaction` run on `what_if` and return its
  answer. `edge_failure_reaction` looks up the edge keys of both directions of each pair and
  raises `ValueError` when a pair has no link.
- LSPs (`graph.lsps_list`, `graph.lsp`, `add_lsp`, `update_lsp`): a tunnel is an lsp object
  `{type, name, src, dst}` with its settings; `src` and `dst` are Node objects, a path's `path`
  is a Path object or `None`, `observed_sessions[].head_end` is a Node. Requests are unchanged.
- IGP events (`graph.events.networks`, `adjacency`): `event_detected_by` is a
  Node; `event_object` is the Link (adjacency, metric, temetric, End.X and Adj-SID events), a Network (network,
  SRv6 locator and prefix SID events) or a Node. Both routers report an up or a down of the same Link;
  for the other changes `src` is the router that changed. The addresses are `event.event_object['local_ip_address']` and `['remote_ip_address']`: `event.local_ip_address` is gone.
- `graph.events.networks()` and `graph.events.adjacency()` answer `{items, pagination}` with Event objects
  oldest first, one page per call (`page`, `per_page`), instead of one list per kind. The kind is
  `event_name`, the state `event_status` (up, down or changed). A link up or down is `adjacency`, no longer
  `metric`; `old_cost` and `new_cost` are integers, `None` instead of `"-1"`, and `None` for a TE change. Gone: `all_host_up_down_events`,
  `single_host_up_events`, `single_host_down_events`, `adjacency_cost_change_events`, `srv6_events`,
  `network_up_down_events`, `network_cost_change_events`.
- `graph.events.summary()` replaces `timeline()` and `get_events_timeline()`: it lists what changed, one item
  per link or prefix, with `event_status`, `count` (a break told by both routers counted once),
  `start_time` and `end_time` (its first and last change) and `longest_calm_sec`; down now first. It reads
  `GET /events/{graph_time}/summary`; `start_time` and `end_time` of an item read its events from
  `adjacency()` and `networks()`. `waves`, `gap_multiplier` and `median_gap_sec` are gone.
- BGP: `bgp.nodes.list` items are Node objects with `observed_by` as a list of Nodes (`name`
  removed); `bgp.sessions.list` items name `src` and `dst` as Nodes (`source`, `target`,
  `source_router_id`, `target_router_id` removed); `graph.vrfs` items carry `node` (`router_id`
  removed); `bgp.igp_bindings` carry `matched_nodes` (`matched_rids` removed); route rows carry
  `bmp_source` as Nodes and `originator` as a Node or `None` (`originator_id` removed), also in
  `diff_prev`; BGP event peer rows carry `src` and `dst` (`peer_source`, `peer_target` removed).
  Filters and arguments such as `router_id=` are unchanged.
- `bgp.events.timeline()` is now `bgp.events.list()`: one page of events, newest first, with `page` and
  `per_page`; the per-second histogram is gone from the API. Count events with `pagination.total`.
- `bgp.routes.search()` no longer accepts `table_filters`, and its answer no longer holds `sortable_columns`;
  `sort` takes afi, safi, prefix_len, local_pref, med, prefix, nexthop or peer_ip, and another value is an error.
- The graph answer no longer holds `networks.url_link`.

## Format fixes

Removed and renamed names, with what replaces them:

| Was | Now |
|---|---|
| `Node.id`, `Node.name` read the `id` and `name` fields of a diagram node | both read `node_id`; `Node.attributes` has no `node_id` and holds `display_name`, `systemid`, `router_id`, `hostname` |
| `Graph.is_monitored` | `Graph.is_from_watcher` (the `is_monitored=` filter argument stays) |
| Router ID set by hand shown as the derived value | `router_id` of every Node shows it |
| `hostname` of a diagram node of an OSPF graph | `None`; the name is `display_name` |
| GraphNode `pseudo_rid`; node table columns `name`, `label` | removed; `node_id`, `display_name` |
| upload `diff.graphs_diff.new_nodes`, `old_nodes` (names) | Node objects |
| `diff.graphs_diff.all_edges_stats_ll` | `diff.graphs_diff.links`: Link with `link_status`, `old_cost`; TE rows keep `attribute`, `old_value`, `new_value` |
| `diff.networks_diff.new_subnets_attr_dd_ll`, `old_subnets_attr_dd_ll` | `new_subnets`, `old_subnets`: Network with `advertised_by` Nodes |
| status `details.top_unstable_devices[].device`, `details.is_monitored` | Node objects with `event_count`; removed |
| bulk node edit rows `ip`, answer `skipped`; body field `name` | `node` (Node); removed (an unknown node answers 400); `node_id` |
| Link `local_ip_address`, `remote_ip_address` absent when unknown | always present, `None` when unknown |
| multi-target path `to` for an unknown target; CSPF `to: None` | `requested`, no `to` |
| route resolution `evidence.level`, `evidence.observed_from` | `rib_view`, `observed_by` (Nodes) |
| route resolution row `nexthop` text, `nexthop_address` only outside the graph | `nexthop` a Node, else `nexthop_address` |
| LSP path `ero` entries as sent | `{node: Node, hop: "loose" or "strict"}` |
| `adj_sids[].neighbor`, `srv6_end_x[].neighbor` (System ID), the same fields of events | Node or `None` |
| BGP route and event rows `nexthop` text | `nexthop` Node or `None` and `nexthop_address` (the filter `nexthop=` is unchanged) |
| TE event `admin_groups`, `unreserved_bandwidth_N` | `admin_group`, `unreserved_bw_N` |
| path between networks to an address only the default route covers: not found | the path to the nearest originator of the default route |
| event `level_number` (absent, 0 or text for OSPF), `area_num` | `isis_level` (1, 2 or `None` for OSPF), `area`; `Event.level_number`, `Event.area_num` are `Event.isis_level`, `Event.area` |
| `adj_sids[].level`, `srv6_end_x[].level`, `prefix_sids[].level` | `isis_level` |
| `areas_list()` items `area_id` | `area` |
| an OSPF area `0`, `"0"`, `"backbone"` or `"0.0.0.0"` in any answer | one text form `"0.0.0.0"`; an IS-IS area stays `"49.0001"`; the `area=` filter takes any spelling |
| watcher status rows `area_num` | `area` |
| link `isis_level` 1, 2 or 3 (both levels) | `isis_levels`: `[1, 2]`, `[1]`, `[2]`, `None` outside IS-IS; the edge filter `isis_level=1` also matches a link in both levels |
| `graph.cspf_path(level=)`, `paths.srv6(level=)` | `isis_level=` |
| CSPF answer with an unknown source: `from: None` | no `from`, the source as sent in `requested_from` |
| status `no_monitoring_data` for a small graph without events | only when no watcher monitors the graph |
| error answers `{"detail": ...}` or a bare text on public routes | `{"error": ...}` |

## New

- `paths.what_if(src_node=, dst_node=)`: the paths before and after the change.
- `paths.what_if(change=, page=, per_page=)`: choose and page the links of the result.
- `mt_id=` (0..4095, server default 0), the IS-IS topology a path runs in, on `paths.shortest`, `shortest_to_many`, `shortest_network`, `resolve_route` and `what_if`. A topology not in the graph is a 400.
- `at=` on `graph.areas_list`, on the `networks` finders and `get_all`, and on `paths.shortest_network`.

## Deprecated

- `Topolograph(username=, password=)`: use `token=`. Creating a client with a password gives a `DeprecationWarning`;
  the next Topolograph release removes basic auth.
- `paths.resolve_route(changed_edge_costs=)`: use `paths.what_if(src_node=, dst_node=, changed_costs=)`.

---

# Release Notes - topolograph-sdk v0.7.0

Requires Topolograph 3.0.24 or later.

- `graph.paths.srv6(head, sid_list, to=None, level=None)`: where an SRv6 SID list leads - the segments, cost and the entry where the walk stops.
- `Path.sid_lists` carries the compressed (NEXT-CSID) SID list when the routers advertise uN/uA SIDs.

---

# Release Notes - topolograph-sdk v0.6.0

Requires Topolograph 3.0.23 or later.

- `Path.sid_lists`: the SRv6 SID lists (minimal and strict) of each shortest path on a graph with SRv6.
- `graph.events.adjacency()` includes SRv6 locator and End.X changes in `srv6_events`.

---

# Release Notes - topolograph-sdk v0.5.0

Requires Topolograph 3.0.21 or later.

- `graph.paths.what_if(...)` models combined node or link failures and one-direction
  cost changes across the whole network.

---

# Release Notes - topolograph-sdk v0.4.0

Requires Topolograph 3.0.12 or later.

## New

- `at` (ISO 8601 moment) on `graph.paths.shortest`, `shortest_to_many`, `graph.nodes_list`,
  `edges_list` and `networks_list`: the graph with watcher events applied up to that moment.
  `shortest` raises `ValueError` for `with_lsps=True` together with `at`.

---

# Release Notes - topolograph-sdk v0.3.0

Requires Topolograph 3.0.2 or later: its diagram edges carry `edge_key`.

## Changed

- `graph.edge`, `update_edge`, `replace_edge` and `delete_edge` take the `edge_key` an
  edge carries (`graph.edges_list()` items, `graph.add_edge()` answer) instead of the
  integer `id`. A key keeps naming the same edge after another edge is deleted; the id
  does not. A key is fixed when the edge is created; replacing the whole diagram text
  names the edges anew.

## Deprecated

- Passing an integer, or `edge_id=`, still works for this release and raises a
  `DeprecationWarning`. It will be removed in the next release.

---

# Release Notes - topolograph-sdk v0.2.1

## New

- `graph.paths.node_failure_reaction(["10.1.1.2", "10.1.1.4"])`: what happens to the
  network if these routers go down, in the same shape as `edge_failure_reaction`.

## Changed

- Topolograph >= 3.0.2 lists every link whose load changes in `affectedLinks`:
  `sptPathsIncreasedInPercent` and `sptPathsDecreasedInPercent` are lists of
  `{edge_key, from, to, value}`, one record per direction of each link, so parallel
  links are told apart. Earlier versions returned only one of the links.

---

# Release Notes - topolograph-sdk v0.2.0

Requires Topolograph >= 2.73.

## New

- **BGP VPN and EVPN on the IGP graph.** Every question is asked on the OSPF/IS-IS
  graph; the BGP epoch bound to it answers, with no `bgp_graph_time`.
  - `graph.vpns`: VNIs and VRFs of the fabric; `graph.vpns.filter(router_id=...)` for one router.
  - `graph.routes`: where a MAC or IP is, what a VRF or VNI holds. Filters: `mac`, `prefix`,
    `vni`, `vrf`, `rt`, `rd`, `vtep`, `at`, `router_id`.
  - `graph.events.routes`: route history; a MAC's arrival on a new VTEP carries `moved_from_vtep`.
  - `graph.nodes.filter(protocol="bgp", vni=...)` (or `vrf=`, `rt=`): the leaves that carry it.
  - `graph.paths.shortest_to_many(src, [dst1, dst2])`: paths to several targets from one SPF.
- **Managers in pynetbox style.** `graph.nodes`, `graph.vpns` and `graph.routes` have
  `all()`, `filter(**filters)` and `count(**filters)`; pages are fetched while iterating.
  `graph.nodes.get(name=...)` returns one node or `None`.
- `graph.protocols`: the graph's IGP, plus `bgp` when a BGP epoch is bound to it.
- `graph.events.networks()`, `.adjacency()`, `.timeline()`.

## Deprecated (still work, emit `DeprecationWarning`)

| Old | New |
|---|---|
| `graph.protocol` | `graph.protocols` |
| `graph.nodes_list()` | `graph.nodes.filter()` |
| `graph.nodes.get()` with filters or paging | `graph.nodes.filter()` / `.count()` |
| `graph.events.get_network_events()` | `graph.events.networks()` |
| `graph.events.get_adjacency_events()` | `graph.events.adjacency()` |
| `graph.events.get_events_timeline()` | `graph.events.timeline()` |

## Removed

- `graph.vpn_routers()`: use `graph.nodes.filter(protocol="bgp")`.
- `lpm` in BGP route search: pass an address as `prefix=`; covering routes come back
  longest prefix first. Passing `lpm` raises `ValueError`.

---

# Release Notes - topolograph-sdk v0.1.5

## ✨ New

- **`graph.events.get_events_timeline(...)`**: adjacency events grouped into
  chronological time *waves* (server-side), with a per-wave summary
  (`pattern` outage/flap/up, `converged`, `trigger_device`, and more).
  `start_ts`/`end_ts` are ISO 8601, reusable as `get_adjacency_events`
  `start_time`/`end_time` to fetch a wave's individual events.
  Requires Topolograph >= 2.65.
- **`graph.status()`** now also returns `top_unstable_devices` in `details`
  (top-N `{device, event_count}` sorted desc).

---

# Release Notes - topolograph-sdk v0.1.1

## 🎉 Initial Release

This is the first public release of the Topolograph Python SDK, providing a Pythonic interface to the Topolograph REST API with built-in SSH-based topology ingestion.

## ✨ Features

### Core SDK
- **Pythonic API Client**: Clean, object-oriented interface to the Topolograph REST API
- **Graph Management**: Retrieve, list, and query network topology graphs
- **Node & Network Queries**: Find nodes and networks by various criteria (IP, network, node ID)
- **Path Computation**: Calculate shortest paths between nodes or networks with backup path support
- **Event Monitoring**: Retrieve network and adjacency events with time-based filtering

### Topology Collection
- **SSH-Based Collection**: Collect IGP LSDB data directly from network devices using Nornir
- **Multi-Vendor Support**: Cisco, Juniper, FRR, Arista, Nokia, Huawei
- **Multi-Protocol Support**: OSPF and IS-IS
- **Command Registry**: Centralized command mapping per vendor and protocol
- **Raw LSDB Upload**: Upload collected LSDB data to Topolograph

### CLI Interface
- **Command-Line Tool**: `topo` command for all SDK operations
- **Graph Management**: List and query graphs via CLI
- **Topology Ingestion**: Collect and upload topology data from inventory files
- **Path Computation**: Compute shortest paths from command line

## 📦 Installation

```bash
pip install topolograph-sdk
```

## 🚀 Quick Start

```python
from topolograph import Topolograph

# Initialize client
topo = Topolograph(
    url="http://localhost:8080",
    token="your-api-token"  # or set TOPOLOGRAPH_TOKEN env var
)

# Get latest graph
graph = topo.graphs.get(latest=True)

# Collect topology from devices
from topolograph import TopologyCollector
collector = TopologyCollector("inventory.yaml")
result = collector.collect()

# Upload to Topolograph
graph = topo.uploader.upload_raw(
    lsdb_text=result.raw_lsdb_text,
    vendor="FRR",
    protocol="isis"
)
```

## 📋 Supported Vendors & Protocols

### OSPF
- Cisco, Juniper, FRR, Arista, Nokia

### IS-IS
- Cisco, Juniper, FRR, Nokia, Huawei

## 🔧 Requirements

- Python 3.8+
- Network devices accessible via SSH
- Topolograph API endpoint

## 📚 Documentation

Full documentation available in the [README](README.md) and on [GitHub](https://github.com/Vadims06/topolograph-sdk).

## 🔗 Links

- **PyPI**: https://pypi.org/project/topolograph-sdk/
- **GitHub**: https://github.com/Vadims06/topolograph-sdk
- **Issues**: https://github.com/Vadims06/topolograph-sdk/issues

## 📝 Changes in v0.1.1

- Fixed GitHub repository URLs in package metadata
- Updated package links to point to correct repository

## 🙏 Acknowledgments

Built with:
- [Nornir](https://github.com/nornir-automation/nornir) for network automation
- [Typer](https://typer.tiangolo.com/) for CLI interface
- [Rich](https://rich.readthedocs.io/) for beautiful terminal output
