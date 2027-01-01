# Topolograph Python SDK

A Pythonic, object-oriented client for the Topolograph REST API with built-in topology ingestion via SSH.

## Features

- **Pythonic API Client**: Clean, object-oriented interface to the Topolograph REST API
- **SSH-Based Collection**: Collect IGP LSDB data directly from network devices using Nornir
- **CLI Interface**: Command-line tool built on top of the SDK
- **PyPI Ready**: Installable via `pip install topolograph-sdk`

## Installation

```bash
pip install topolograph-sdk
```

**PyPI Package**: [https://pypi.org/project/topolograph-sdk/](https://pypi.org/project/topolograph-sdk/)

## Quick Start

### Basic Usage

```python
from topolograph import Topolograph

# Initialize client
topo = Topolograph(
    url="http://localhost:8080",
    token="your-api-token"  # or set TOPOLOGRAPH_TOKEN env var
)

# Get latest graph
graph = topo.graphs.get(latest=True)

# Access graph properties
print(f"Graph Time: {graph.graph_time}")
print(f"Protocols: {graph.protocols}")
print(f"Hosts: {graph.hosts['count']}")

# Get graph status
status = graph.status()
print(f"Status: {status['status']}")
```

### Collecting Topology Data

```python
from topolograph import TopologyCollector

# Create collector with inventory file
collector = TopologyCollector("inventory.yaml")

# Collect LSDB data
result = collector.collect()

# Access results
print(f"Collected from {len(result.host_results)} hosts")
print(f"LSDB text length: {len(result.raw_lsdb_text)}")

# Upload to Topolograph
graph = topo.uploader.upload_raw(
    lsdb_text=result.raw_lsdb_text,
    vendor="FRR",
    protocol="isis"
)
```

### Inventory Format

Create a YAML inventory file with explicit vendor and protocol metadata. A sample inventory file (`inventory.yaml.example`) is provided in the project root:

```yaml
---
router1:
  hostname: 172.20.20.2
  username: admin
  password: admin
  vendor: frr
  protocol: isis
  port: 22

router2:
  hostname: 172.20.20.3
  username: admin
  password: admin
  vendor: cisco
  protocol: ospf
  port: 22
```

**Required fields:**
- `hostname`: IP address or hostname of the device
- `username`: SSH username
- `password`: SSH password
- `vendor`: Device vendor (`cisco`, `juniper`, `frr`, `arista`, `nokia`, `huawei`)
- `protocol`: IGP protocol (`ospf`, `isis`)
- `port`: SSH port (optional, defaults to 22)

**Quick start:** Copy the example inventory file:
```bash
cp inventory.yaml.example inventory.yaml
# Edit inventory.yaml with your device credentials
```

### Working with Graphs

```python
# List all graphs
graphs = topo.graphs.list(protocol="ospf")

# Get specific graph
graph = topo.graphs.get_by_time("18Jan2026_15h53m13s_3_hosts")
# or by its slug, which a refresh or a rename does not change
graph = topo.graphs.get_by_time("k7f3m9qa")

# Nodes: all(), filter(**kw), get(name=...), count(**kw); pages are fetched while iterating
for node in graph.nodes.all():
    print(node["node_id"], node["display_name"], node["systemid"], node["router_id"])
abrs = list(graph.nodes.filter(abr=True))
node = graph.nodes.get(name="10.0.0.1")   # one node or None

# Find networks; a Network carries prefix, is_backuped, areas, advertised_by
networks = graph.networks.find_by_ip("10.10.10.1")
networks = graph.networks.find_by_node("1.1.1.1")
network = graph.networks.find_by_network("10.10.10.0/24")
for advert in network.advertised_by:
    print(advert["display_name"], advert["cost"], advert["metric_type"])
```

### Uploading YAML Diagrams

Upload arbitrary network topologies defined in YAML format:

```python
# Define topology in YAML format
yaml_diagram = """
nodes:
  10.10.10.1:
    label: Router1
    location: dc1
  10.10.10.2:
    label: Router2
    location: dc1
edges:
  - src: 10.10.10.1
    dst: 10.10.10.2
    cost: 10
    bw: 1000
"""

# Upload diagram
graph = topo.graphs.upload_diagram(yaml_diagram)
print(f"Diagram uploaded with graph_time: {graph.graph_time}")
```

### Updating Node Attributes

Update node attributes in YAML-based diagrams:

```python
# Get a YAML diagram graph
graph = topo.graphs.get_by_time("18Jan2026_15h53m13s_3_hosts_yaml")

# Get a node
node = graph.nodes.get_by_id(0)
print(f"Current name: {node.name}")

# Update node completely (PUT - replaces all attributes)
updated_node = graph.nodes.update(
    node.id,
    {
        'name': 'new_router_name',
        'location': 'datacenter1',
        'role': 'core_router',
        'vendor': 'cisco'
    }
)

# Partially update node (PATCH - only specified attributes)
updated_node = graph.nodes.patch(
    node.id,
    {'name': 'renamed_router'}
)

# Or use instance methods for convenience
node = graph.nodes.get_by_id(0)
updated_node = node.patch(name='new_name', location='dc2')
```

### Path Computation

```python
# Shortest path between nodes
path = graph.paths.shortest("1.1.1.1", "2.2.2.2")
print(f"Path cost: {path.cost}")
for path_object in path.paths:  # {cost, nodes: [Node], links: [Link], ...}
    print(" -> ".join(node["display_name"] for node in path_object["nodes"]))
print(path.links_without_backup)  # Links whose loss leaves the ends without another way

# Shortest path between networks/IPs
path = graph.paths.shortest_network("192.168.1.1", "192.168.2.1")

# Path as of a moment (watcher events applied up to it); not with with_lsps
path = graph.paths.shortest("1.1.1.1", "2.2.2.2", at="2026-11-01T10:00:00Z")

# SRv6 SID list format: auto, none, next (default) or replace; also for shortest_network
path = graph.paths.shortest("1.1.1.1", "2.2.2.2", compression="replace")

# SID lists are read in the IS-IS topology of the path: pass the one the locators are in
path = graph.paths.shortest("1.1.1.1", "2.2.2.2", mt_id=2)

# Whole-network impact of a one-direction cost change
impact = graph.paths.what_if(changed_costs={"R1|R2|ord:0": 20})
for topology in impact["result"]["topologies"]:  # one per IS-IS topology; a single one with mt_id 0 otherwise
    print(topology["mt_id"], topology["connected"], topology["links_total"])

# Impact of a failure on one path, with the paths before and after
impact = graph.paths.what_if(failed_edges=["R1|R2|ord:0"], src_node="R1", dst_node="0.0.0.0/0")
for topology in impact["result"]["topologies"]:
    print(topology["mt_id"], topology["paths_before"], topology["paths_after"])

# Where a head router's SRv6 SID list leads (a list of strings is joined with spaces)
walk = graph.paths.srv6("R1", ["fc00:0:3:4::", "fc00:0:6::"], to="R6")
print(walk.cost, walk.failure)  # failure is None when the whole list was walked
```

### Events

```python
# Get network events
network_events = graph.events.networks(last_minutes=60)  # one page, oldest first
for event in network_events['items']:
    # event_detected_by is a Node, event_object a Network {type, prefix}; event_status is up, down or changed
    print(f"Network {event.event_object['prefix']} is {event.event_status}")
print(network_events['pagination'])  # page, per_page, total, total_pages

# Get adjacency events
adjacency_events = graph.events.adjacency(
    start_time="2024-01-15T10:00:00Z",
    end_time="2024-01-15T11:00:00Z"
)
for event in adjacency_events['items']:
    if event.event_object['type'] == 'link':  # link up/down, cost, TE, End.X and Adj-SID changes
        link = event.event_object
        print(link['src']['display_name'], link['dst']['display_name'], event.event_name, event.event_status)
# Other items name a Network (srv6_locator, prefix_sid) or a Node (sr_capability)

# Events of one link, one router or one network
graph.events.adjacency(last_minutes=60, node=["R1", "R2"])
graph.events.adjacency(last_minutes=60, node="R1")
graph.events.networks(last_minutes=60, prefix="10.0.12.0/30")
```

### BGP topology

Requires Topolograph >= 2.69.

```python
# List BGP epochs, take the newest
bgp = client.bgp_graphs.get_latest()

# Speakers and sessions
bgp.nodes.list(role="rr")
bgp.sessions.list(bgp_session_type="ebgp")

# Route table (one row per RFC 4271 9.1 path); pass router_id to scope it
# to that router's resolved RIB view
bgp.routes.search(prefix="10.0.0.0/24", community="65000:100")
bgp.routes.search(router_id="1.1.1.1", ribs="loc-rib")
bgp.routes.summary("1.1.1.1")

# Point-in-time state and a two-timestamp diff
bgp.routes.state(at="2026-08-30T10:00:00Z")
bgp.routes.compare("2026-08-30T09:00:00Z", "2026-08-30T10:00:00Z")

# BGP change events, IGP bindings
bgp.events.list(last_minutes=15)
bgp.igp_bindings.list()

# VRF inventory for an IGP graph's routers
graph.vrfs(router_id="1.1.1.1")

# Protocol-aware path resolution (static/BGP/IGP/LSP hand-off)
graph.paths.resolve_route("R1", "8.8.8.8", vrf="BLUE")
```

### BGP/EVPN over the IGP graph

Every VPN/EVPN question is answered from the IGP graph the BGP epoch is bound
to -- no separate `bgp_graph_time` needed.

```python
# VNI/VRF inventory, fabric-wide or as one router sees it
graph.vpns.all()
graph.vpns.filter(router_id="leaf1")

# Leaves that carry a VNI or VRF
graph.nodes.filter(protocol="bgp", vni=1010)

# Routes: VRF/VNI contents, or where a MAC/IP currently is
graph.routes.filter(mac="aa:bb:cc:00:00:01")
graph.routes.filter(router_id="leaf1", vrf="tenant1")
graph.routes.count(vni=1010)

# History: did a MAC move, from which VTEP to which
for event in graph.events.routes.filter(mac="aa:bb:cc:00:00:01", last_minutes=60):
    print(event.get("moved_from_vtep"))

# Path to several VTEPs at once (underlay colouring)
graph.paths.shortest_to_many("leaf1", ["leaf2", "leaf3"])
```

## CLI Usage

The SDK includes a CLI tool accessible via the `topo` command:

### List Graphs

```bash
# List all graphs
topo graphs --list

# Get latest graph
topo graphs --latest

# Filter by protocol
topo graphs --list --protocol ospf

# Filter by watcher
topo graphs --list --watcher production-watcher
```

### Collect and Upload Topology

```bash
# Collect LSDB from devices
topo ingest inventory.yaml --protocol isis

# Collect and save to file
topo ingest inventory.yaml --output lsdb.txt

# Collect and upload to Topolograph
topo ingest inventory.yaml --upload --url http://localhost:8080
```

### Compute Paths

```bash
# Shortest path between nodes
topo path --src 1.1.1.1 --dst 2.2.2.2

# Shortest path between networks
topo path --src 192.168.1.1 --dst 192.168.2.1 --network

# Use specific graph
topo path --src 1.1.1.1 --dst 2.2.2.2 --graph-time "2024-01-15T10:30:00Z"
```

### Upload LSDB Files

```bash
# Upload a LSDB file
topo upload --file lsdb.txt --vendor FRR --protocol isis

# Upload with watcher name
topo upload --file lsdb.txt --vendor Cisco --protocol ospf --watcher prod-watcher
```

## Supported Vendors and Protocols

### OSPF
- **Cisco**: `show ip ospf database router`, `show ip ospf database network`, `show ip ospf database external`
- **Juniper**: `show ospf database router extensive | no-more`, etc.
- **FRR/Quagga**: `show ip ospf database router`, etc.
- **Arista**: `show ip ospf database router detail`, etc.
- **Nokia**: `show router ospf database router detail`, etc.

### IS-IS
- **Cisco**: `show isis database detail`
- **Juniper**: `show isis database extensive`
- **FRR**: `show isis database detail`
- **Nokia**: `show router isis database detail`
- **Huawei**: `display isis lsdb verbose`

## Traffic Engineering attributes

Edges carry the TE attributes advertised by the routers: `temetric`, `admin_group`,
`max_link_bw`, `max_rsrv_link_bw`, `unreserved_bw_0` … `unreserved_bw_7`, `srlg`, and
`is_te_link` (true when at least one TE value is present). Filter them with range
operators and run a constrained path with `cspf_path`, optionally for one IS-IS level:

```python
edges = graph.edges_list(temetric__gte=100)
te_links = graph.edges_list(is_te_link=True)
past_edges = graph.edges_list(at="2026-11-01T10:00:00Z")  # also nodes_list, networks_list
path = graph.cspf_path("10.10.10.1", "10.10.10.7", bandwidth="5G", isis_level=2)
```

Which vendor's output provides which attribute, with the RFC section of each, is in
[TE attributes by vendor](https://docs.topolograph.com/reference/supported-vendors/#te-attributes-by-vendor).
A step-by-step example with SDK calls on a 13-router IS-IS lab is in the
[IS-IS runbook](https://topolograph.com/how-to/isis).

## Authentication

The SDK supports multiple authentication methods (in priority order):

1. **Explicit token parameter**:
   ```python
   topo = Topolograph(url="...", token="your-token")
   ```

2. **Environment variable**:
   ```bash
   export TOPOLOGRAPH_TOKEN="your-token"
   ```

3. **Basic authentication** (deprecated, the next Topolograph release removes it):
   ```python
   topo = Topolograph(url="...", username="user", password="pass")
   ```

## Error Handling

The SDK raises custom exceptions for different error scenarios:

```python
from topolograph.exceptions import (
    AuthenticationError,
    NotFoundError,
    ValidationError,
    APIError
)

try:
    graph = topo.graphs.get_by_time("invalid-time")
except NotFoundError:
    print("Graph not found")
except AuthenticationError:
    print("Authentication failed")
except APIError as e:
    print(f"API error: {e}")
```

## Testing

Run integration tests with containerlab:

```bash
# Set environment variables
export TOPOLOGRAPH_URL="http://localhost:8080"
export TOPOLOGRAPH_TOKEN="your-token"

# Run tests
pytest tests/test_integration.py -v
```

Or use the manual test script:

```bash
python test_sdk.py
```

## Development

### Setup Development Environment

```bash
# Clone repository
git clone https://github.com/topolograph/topolograph-sdk.git
cd topolograph-sdk

# Install in development mode
pip install -e ".[dev]"
```

### Project Structure

```
topolograph-sdk/
├── topolograph/          # SDK package
│   ├── client.py        # Core HTTP client
│   ├── resources/       # Resource objects (Graph, Node, Network, etc.)
│   ├── collector/       # SSH-based topology collection
│   └── upload/          # Upload pipeline
├── cli/                 # CLI interface
├── tests/               # Test suite
└── pyproject.toml       # Package configuration
```

## License

Apache License 2.0 - See LICENSE file for details.

## Contributing

Contributions are welcome! Please open an issue or submit a pull request.

## Support

For issues, questions, or feature requests, please open an issue on GitHub.
