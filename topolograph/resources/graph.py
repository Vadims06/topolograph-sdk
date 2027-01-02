"""Graph resource for Topolograph API."""

import warnings
from typing import Optional, List, Dict, Any, Union
from .node import NodesManager
from .network import NetworksManager
from .path import PathsManager
from .event import EventsManager
from .query import QueryManager

_VPN_FILTERS = frozenset({'router_id'})
_ROUTE_FILTERS = frozenset({'router_id', 'vni', 'vrf', 'rt', 'rd', 'vtep', 'prefix', 'mac', 'at'})


class Graph:
    """Represents a single Topolograph graph."""
    
    def __init__(self, client, data: Dict[str, Any]):
        """Initialize a Graph object.
        
        Args:
            client: Topolograph client instance
            data: Graph data from API
        """
        self._client = client
        self.graph_time = data.get('graph_time')
        self.name = data.get('name')
        self.slug = data.get('slug')
        self.timestamp = data.get('timestamp')
        # older servers send the single IGP as `protocol`
        self.protocols = data.get('protocols') or ([data['protocol']] if data.get('protocol') else [])
        self.watcher_name = data.get('watcher_name')
        self.is_from_watcher = data.get('is_from_watcher', False)
        self.is_live = data.get('is_live', False)
        self.hosts = data.get('hosts', {})
        self.networks_data = data.get('networks', {})
        self.areas = data.get('areas', [])
        
        # Initialize resource managers
        self._nodes_manager = None
        self._networks_manager = None
        self._paths_manager = None
        self._events_manager = None
    
    @property
    def protocol(self) -> Optional[str]:
        """Deprecated: use protocols, whose first item is the IGP."""
        warnings.warn(
            "Graph.protocol is deprecated, use Graph.protocols instead",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.protocols[0] if self.protocols else None

    @property
    def nodes(self) -> NodesManager:
        """Get nodes manager for this graph."""
        if self._nodes_manager is None:
            self._nodes_manager = NodesManager(self._client, self.graph_time)
        return self._nodes_manager
    
    @property
    def networks(self) -> NetworksManager:
        """Get networks manager for this graph."""
        if self._networks_manager is None:
            self._networks_manager = NetworksManager(self._client, self.graph_time)
        return self._networks_manager
    
    @property
    def paths(self) -> PathsManager:
        """Get paths manager for this graph."""
        if self._paths_manager is None:
            self._paths_manager = PathsManager(self._client, self.graph_time)
        return self._paths_manager
    
    @property
    def events(self) -> EventsManager:
        """Get events manager for this graph."""
        if self._events_manager is None:
            self._events_manager = EventsManager(self._client, self.graph_time)
        return self._events_manager
    
    def status(self) -> Dict[str, Any]:
        """Get the status of this graph.
        
        Returns:
            Dictionary with status information including:
            - status: ok, warning, critical, or no_monitoring_data (no watcher monitors the graph)
            - details: is_connected, event counts, and
              top_unstable_devices (top-N Node objects, each with event_count, sorted desc)
        """
        response = self._client.get(f'/graph/{self.graph_time}/status')
        return response.json()
    
    def networks_list(
        self,
        page: int = 1,
        per_page: int = 20,
        filter_type: str = 'all',
        at: Optional[str] = None,
        prefix: Optional[str] = None,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get paginated list of networks with optional filtering.
        
        Args:
            page: Page number (default: 1)
            per_page: Items per page (default: 20)
            filter_type: Filter type - 'all', 'backuped_only', or 'non_backuped_only' (default: 'all')
            at: ISO 8601 moment; networks with watcher events applied up to it.
            prefix: This network only, e.g. "172.19.35.0/24". Not together with ip_address.
            ip_address: The most specific network the address is in, never a default route.
        
        Returns:
            Dictionary with:
            - items: Network objects {type, prefix, is_backuped, areas,
              advertised_by: [{type, node_id, display_name, systemid, router_id, cost, area,
                metric_type}]}
            - pagination: Dictionary with page, per_page, total, total_pages
        """
        params = {
            'page': page,
            'per_page': per_page,
            'filter_type': filter_type
        }
        if at is not None:
            params['at'] = at
        if prefix is not None:
            params['prefix'] = prefix
        if ip_address is not None:
            params['ip_address'] = ip_address
        response = self._client.get(f'/graph/{self.graph_time}/networks', params=params)
        return response.json()
    
    def nodes_list(
        self,
        page: int = 1,
        per_page: int = 50,
        protocol: Optional[str] = None,
        watcher: Optional[bool] = None,
        area: Optional[str] = None,
        abr: Optional[bool] = None,
        asbr: Optional[bool] = None,
        overload: Optional[bool] = None,
        attached: Optional[bool] = None,
        maxmetric: Optional[bool] = None,
        at: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Deprecated: use nodes.filter() instead. `at`: ISO 8601 moment to read the nodes as of."""
        warnings.warn(
            "Graph.nodes_list() is deprecated, use Graph.nodes.filter() instead",
            DeprecationWarning,
            stacklevel=2,
        )
        filters = dict(protocol=protocol, watcher=watcher, area=area, abr=abr, asbr=asbr,
                       overload=overload, attached=attached, maxmetric=maxmetric, at=at)
        return self.nodes._page(filters, page, per_page)
    
    def areas_list(self, at: Optional[str] = None) -> Dict[str, Any]:
        """Get list of areas (no pagination needed, typically < 20 areas).

        Works for both OSPF and IS-IS graphs.
        OSPF: area is dotted decimal ("0.0.0.0"); is_backbone is True or False.
        IS-IS: area is the IS-IS area address string ("49.0001"); is_backbone is None.

        Args:
            at: ISO 8601 moment; areas of the graph with watcher events applied up to it.

        Returns:
            Dictionary with:
            - items: List of area dicts with area, nodes_count, networks_count,
                     and is_backbone (None for IS-IS)
        """
        params = {'at': at} if at is not None else {}
        response = self._client.get(f'/graph/{self.graph_time}/areas', params=params)
        return response.json()
    
    def vrfs(
        self,
        router_id: Optional[str] = None,
        rd: Optional[str] = None,
    ) -> Dict[str, Any]:
        """VRF inventory for this graph's routers, as of the graph timestamp.

        Args:
            router_id: keep only VRFs on this router.
            rd: keep only VRFs with this route distinguisher.

        Returns:
            Dictionary with 'items': list of VRF dicts (name, node (the
            router, a Node), rd, families with import/export route targets).
        """
        params: Dict[str, Any] = {}
        if router_id:
            params['router_id'] = router_id
        if rd:
            params['rd'] = rd
        response = self._client.get(f'/graph/{self.graph_time}/vrfs', params=params)
        return response.json()

    @property
    def vpns(self) -> QueryManager:
        """VPN/VRF/VNI inventory of the bound BGP epochs: all(), filter(router_id=), count().

        Rows: name, route_targets, route_distinguishers, vni, l3vni,
        prefix_count. router_id scopes to that router's resolved RIB view.
        """
        return QueryManager(self._client, self._bgp_path('vpns'), _VPN_FILTERS)

    @property
    def routes(self) -> QueryManager:
        """Routes of the bound BGP epochs: VRF/VNI contents, where a MAC/IP is.

        filter() accepts router_id (that router's resolved RIB view), vni,
        vrf, rt, rd, vtep, mac, at (point in time instead of current state)
        and prefix: a CIDR is an exact match, an address returns every
        covering route, longest prefix first.
        """
        return QueryManager(self._client, self._bgp_path('routes'), _ROUTE_FILTERS)

    def _bgp_path(self, collection: str):
        def path(filters: Dict[str, Any]) -> str:
            router_id = filters.pop('router_id', None)
            if router_id:
                return f'/graph/{self.graph_time}/node/{router_id}/{collection}'
            return f'/graph/{self.graph_time}/{collection}'
        return path

    def edges_list(
        self,
        src_node: Optional[str] = None,
        dst_node: Optional[str] = None,
        protocol: Optional[str] = None,
        watcher: Optional[bool] = None,
        area: Optional[str] = None,
        include: Optional[List[str]] = None,
        page: int = 1,
        per_page: int = 50,
        is_te_link: Optional[bool] = None,
        at: Optional[str] = None,
        admin_exclude_any: Optional[List[str]] = None,
        admin_include_any: Optional[List[str]] = None,
        admin_include_all: Optional[List[str]] = None,
        srlg_exclude: Optional[List[int]] = None,
        mt_id: Optional[int] = None,
        **edge_query_params: Union[str, int, float]
    ) -> Dict[str, Any]:
        """Get paginated list of edges with optional filters and TE link attribute querying.

        Supports exact match (e.g. weight=10) and range operators __gt, __lt, __gte, __lte
        for numeric/float attributes (e.g. temetric__gt=100, unreserved_bw_0__lt=1000000000).
        TE attributes when present: temetric, admin_group, max_link_bw, max_rsrv_link_bw,
        unreserved_bw_0 through unreserved_bw_7. IS-IS: isis_level=1 or 2, which also keeps a link in both levels;
        a link names its levels in `isis_levels` ([1, 2] for both, None outside IS-IS).
        Arbitrary user-defined attributes (e.g. isp_provider='verizon') are also supported.

        Args:
            src_node: Filter edges by source node name.
            dst_node: Filter edges by destination node name.
            protocol: Graph-level filter (ospf, ospfv3, isis, yaml).
            watcher: Graph-level filter — True for watcher-uploaded, False for manually parsed.
            area: Graph-level filter by area in any spelling (e.g. "0", "0.0.0.0", "49.0001").
            include: Extra MPLS-TE fields, hidden by default: 'lsp_left_bw' (how much TE
                bandwidth is left per edge after accounting for placed LSP tunnels —
                lsp_left_bw_0..7 plus a human-readable lsp_reserved_bw/lsp_left_bw/
                lsp_bandwidth_usage pair at the default priority-7 pool), 'lsps' (which
                LSP tunnels traverse this edge), 'is_te_link' (true when the link
                advertises at least one optional TE value: TE metric, admin group,
                max/reservable/unreserved bandwidth or SRLG; a zero counts, interface
                and neighbor addresses do not), 'edge_key' (always present now; accepted for older servers).
            page: Page number (default: 1).
            per_page: Items per page (default: 50).
            is_te_link: True keeps only TE links, False only links that are not.
                Any other type is rejected by the server with HTTP 400.
            at: ISO 8601 moment; edges with watcher events applied up to it.
            admin_exclude_any: Admin groups a link must not carry. Groups are bit numbers
                (e.g. ["4", "6"]) or, on a YAML graph, affinity names too. The rules combine.
            admin_include_any: Admin groups a link must carry at least one of.
            admin_include_all: Admin groups a link must all carry.
            srlg_exclude: SRLG ids a link must not be in; srlg=100 keeps the links in one.
            mt_id: Links of this IS-IS topology, 0 is the standard one and 2 is IPv6 unicast.
            **edge_query_params: Per-edge attribute filters. Exact match or range suffix
                (e.g. weight=10, temetric__gt=100, unreserved_bw_0__lt=1e9).

        Returns:
            Dictionary with:
            - items: Link objects {type, edge_key, src: Node, dst: Node,
              local_ip_address, remote_ip_address, cost} plus optional TE/IS-IS/user attrs
            - pagination: Dictionary with page, per_page, total, total_pages
        """
        params: Dict[str, Any] = {'page': page, 'per_page': per_page}
        if src_node is not None:
            params['src_node'] = src_node
        if dst_node is not None:
            params['dst_node'] = dst_node
        if protocol:
            params['protocol'] = protocol
        if watcher is not None:
            params['watcher'] = str(watcher).lower()
        if area:
            params['area'] = area
        if include:
            params['include'] = ','.join(include)
        if is_te_link is not None:
            params['is_te_link'] = str(is_te_link).lower()
        if at is not None:
            params['at'] = at
        for name, values in (('admin_exclude_any', admin_exclude_any), ('admin_include_any', admin_include_any),
                             ('admin_include_all', admin_include_all), ('srlg_exclude', srlg_exclude)):
            if isinstance(values, (str, int)):
                # one group, or "4,5", was the accepted form before a list was
                params[name] = values
            elif values:
                params[name] = ','.join(map(str, values))
        if mt_id is not None:
            params['mt_id'] = mt_id
        params.update(edge_query_params)
        response = self._client.get(f'/graph/{self.graph_time}/edges', params=params)
        return response.json()

    def _warn_if_edge_id(self, edge_key: Union[str, int, None], edge_id: Optional[int]) -> Union[str, int]:
        """One place that turns the deprecated integer id into the warning and the index route."""
        if edge_id is None and isinstance(edge_key, str):
            return edge_key
        if edge_id is None and edge_key is None:
            raise TypeError('an edge is named by its edge_key')
        warnings.warn(
            'An edge id shifts after any deletion; pass the `edge_key` an edge carries.',
            DeprecationWarning, stacklevel=3)
        return edge_id if edge_id is not None else edge_key

    def edge(self, edge_key: Union[str, int, None] = None, *, edge_id: Optional[int] = None) -> Dict[str, Any]:
        """Get one edge of the diagram with all its attributes.

        Args:
            edge_key: The `edge_key` an `edges_list` item carries. An integer is read as the
                deprecated `id`, as is `edge_id`.

        Raises:
            NotFoundError: If the graph has no edge with this key.
        """
        return self._get_edge(self._warn_if_edge_id(edge_key, edge_id))

    def _get_edge(self, target: Union[str, int]) -> Dict[str, Any]:
        """The read behind `edge`, so a deprecated call that refetches warns once."""
        if isinstance(target, str):
            return self._client.get(f'/diagram/{self.graph_time}/edges', params={'edge_key': target}).json()
        return self._client.get(f'/diagram/{self.graph_time}/edges/{target}').json()

    def add_edge(self, src: str, dst: str, **attributes: Any) -> Dict[str, Any]:
        """Add an edge between two existing nodes.

        Args:
            src: Source node name.
            dst: Destination node name.
            **attributes: Edge attributes, e.g. weight=10, temetric=7, admin_group='0x1',
                srlg=[100], max_rsrv_link_bw=1.25e7. An admin group is returned as
                0x and eight hex digits: '0x1' comes back as '0x00000001'.

        Returns:
            The new edge, with the `edge_key` it was given.
        """
        body = {'src': src, 'dst': dst, **attributes}
        return self._client.post(f'/diagram/{self.graph_time}/edges', json=body).json()

    def update_edge(
        self,
        edge_key: Union[str, int, None] = None,
        isis_level: Optional[int] = None,
        *,
        edge_id: Optional[int] = None,
        **attributes: Any,
    ) -> Dict[str, Any]:
        """Change some attributes of an edge and leave the others as they are.

        Metric and TE values of an IS-IS edge are written into every level the edge is
        in, or only into `isis_level`. None clears a TE value, and so does '' for
        admin_group and [] for srlg.

        Args:
            edge_key: The `edge_key` an `edges_list` item carries. An integer is read as the
                deprecated `id`, as is `edge_id`.
            isis_level: 1 or 2 to write one level only. The server refuses with a 400 an
                edge that is not in that level or has no per-level IS-IS data.
            **attributes: Attributes to change, e.g. srlg=[100], temetric=7.

        Returns:
            The edge as stored after the change.

        Raises:
            ValidationError: On a value of the wrong type (e.g. srlg=5) or an unknown level.
        """
        target = self._warn_if_edge_id(edge_key, edge_id)
        params = {'isis_level': isis_level} if isis_level is not None else {}
        if isinstance(target, str):
            self._client.patch(f'/diagram/{self.graph_time}/edges', params=params, json={**attributes, 'edge_key': target})
            return self._get_edge(target)
        self._client.patch(f'/diagram/{self.graph_time}/edges/{target}', params=params, json=attributes)
        # The API answers with a message, not the edge -- refetch it.
        return self._get_edge(target)

    def replace_edge(
        self,
        edge_key: Union[str, int, None] = None,
        *,
        edge_id: Optional[int] = None,
        **attributes: Any,
    ) -> Dict[str, Any]:
        """Rewrite an edge: every attribute not given is dropped, TE values and IS-IS level data included.

        Use `update_edge` to change a few attributes. After this, an explicit-level CSPF on
        the graph is refused (422) because the edge no longer has per-level data.
        """
        target = self._warn_if_edge_id(edge_key, edge_id)
        if isinstance(target, str):
            self._client.put(f'/diagram/{self.graph_time}/edges', json={**attributes, 'edge_key': target})
            return self._get_edge(target)
        self._client.put(f'/diagram/{self.graph_time}/edges/{target}', json=attributes)
        return self._get_edge(target)

    def delete_edge(self, edge_key: Union[str, int, None] = None, *, edge_id: Optional[int] = None) -> None:
        """Delete an edge. Other edges keep their `edge_key`."""
        target = self._warn_if_edge_id(edge_key, edge_id)
        if isinstance(target, str):
            self._client.delete(f'/diagram/{self.graph_time}/edges', params={'edge_key': target})
            return
        self._client.delete(f'/diagram/{self.graph_time}/edges/{target}')

    def lsps_list(
        self,
        status: Optional[str] = None,
        via_node: Optional[str] = None,
        via_edge: Optional[str] = None,
        via_edge_key: Optional[str] = None,
        include_path: bool = False,
    ) -> Dict[str, Any]:
        """Get MPLS TE LSP tunnels attached to this graph.

        Each returned path carries its last CSPF placement outcome: placed
        (bool), reason (human-readable explanation, null when placed),
        reason_code (failure category, null when placed), binding_constraints
        (which constraints block it), cost (total path metric, null when
        unplaced).

        Each tunnel is an lsp object `{type: 'lsp', name, src, dst}` (src and
        dst are Nodes) with its settings. A path's `path` is a Path
        `{cost, nodes, links}`, or None while unplaced; it is present when
        include_path is set. `observed_sessions[].head_end` is a Node.

        reason_code distinguishes the two failures that need opposite fixes:
        'disconnected' means no path exists even with every constraint lifted,
        so the topology must be repaired; 'constraints_unsatisfiable' means a
        path exists but the request is too strict, so relax the constraints
        named in binding_constraints ('bandwidth', 'affinity', 'srlg'). More
        than one entry means they block only in combination. Other values:
        'ero_strict_hop_unreachable', 'endpoint_not_found'.

        Args:
            status: 'placed' or 'unplaced' — keep only paths matching.
            via_node: Keep only paths whose CSPF-computed path visits this node.
            via_edge: 'srcNode,dstNode' — keep only paths traversing this hop.
            via_edge_key: Exact stable edge_key (from edges_list)
                — disambiguates parallel/ECMP edges that via_edge alone cannot.
            include_path: Also return each path's `path` (Path object)
                (omitted by default to keep the list light with many tunnels).
        """
        params: Dict[str, Any] = {}
        if status:
            params['status'] = status
        if via_node:
            params['via_node'] = via_node
        if via_edge:
            params['via_edge'] = via_edge
        if via_edge_key:
            params['via_edge_key'] = via_edge_key
        if include_path:
            params['include'] = 'path'
        kwargs = {'params': params} if params else {}
        return self._client.get(f'/graph/{self.graph_time}/lsps', **kwargs).json()

    def lsp(self, name: str) -> Dict[str, Any]:
        """Get one MPLS TE LSP tunnel by name (always includes each path's `path`, a Path or None)."""
        return self._client.get(f'/graph/{self.graph_time}/lsps/{name}').json()

    def add_lsp(self, lsp: Dict[str, Any]) -> Dict[str, Any]:
        """Add an MPLS TE LSP tunnel; the answer is the lsp object with its settings."""
        return self._client.post(f'/graph/{self.graph_time}/lsps', json=lsp).json()

    def update_lsp(self, name: str, **changes: Any) -> Dict[str, Any]:
        """Update or rename an MPLS TE LSP tunnel."""
        return self._client.patch(f'/graph/{self.graph_time}/lsps/{name}', json=changes).json()

    def delete_lsp(self, name: str) -> Dict[str, Any]:
        """Delete one MPLS TE LSP tunnel."""
        return self._client.delete(f'/graph/{self.graph_time}/lsps/{name}').json()

    def delete_lsps(self) -> Dict[str, Any]:
        """Delete all MPLS TE LSP tunnels attached to this graph."""
        return self._client.delete(f'/graph/{self.graph_time}/lsps').json()

    def cspf_path(
        self,
        node_a: str,
        node_b: str,
        bandwidth: Optional[str] = None,
        metric_type: str = 'igp',
        admin_exclude_any: Optional[List[str]] = None,
        admin_include_any: Optional[List[str]] = None,
        admin_include_all: Optional[List[str]] = None,
        srlg_exclude: Optional[List[int]] = None,
        setup_priority: int = 7,
        isis_level: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Constrained-shortest-path (CSPF) feasibility check between two nodes.

        On-demand computation, same class as `paths.shortest` — just over a
        graph pre-filtered by the given TE constraints instead of the plain
        one. No tunnel is created or persisted.

        Args:
            admin_exclude_any: Admin groups to avoid. On an IS-IS graph a group is the
                number of a bit of the link's admin group mask, bit 0 being the least
                significant: ['2'] avoids links with mask 0x00000004. On a YAML diagram
                it is an affinity name.
            admin_include_any: Admin groups of which a link must carry at least one.
            admin_include_all: Admin groups a link must all carry.
            isis_level: Restrict the path to IS-IS level 1 or 2 (RFC 1195 S1.2: L1
                and L2 are independent topologies, so a link whose TE data was
                only advertised at the other level cannot carry a real
                single-level RSVP-TE session). Omit for no level restriction.
                No effect on a non-IS-IS graph. Raises on a graph that cannot
                answer an explicit level exactly (predates per-level IS-IS
                storage, or is a YAML diagram).

        Returns:
            Dictionary {from: Node, to: Node, requested_from?, requested?, cost,
            paths: [Path], reason, reason_code?, binding_constraints?}: an end the
            graph has no router for is not a Node but stays as sent in `requested_from`
            (source) or `requested` (target). `paths` is empty when none
            satisfies the constraints, `cost` is null then, `reason` says why
            (empty string on success). The reason tells a
            severed topology apart from an over-strict request, so it is never
            attributed to the constraints when no path exists without them.
        """
        params: Dict[str, Any] = {'metric_type': metric_type, 'setup_priority': setup_priority}
        if bandwidth:
            params['bandwidth'] = bandwidth
        if admin_exclude_any:
            params['admin_exclude_any'] = ','.join(admin_exclude_any)
        if admin_include_any:
            params['admin_include_any'] = ','.join(admin_include_any)
        if admin_include_all:
            params['admin_include_all'] = ','.join(admin_include_all)
        if srlg_exclude:
            params['srlg_exclude'] = ','.join(str(value) for value in srlg_exclude)
        if isis_level is not None:
            params['isis_level'] = isis_level
        response = self._client.get(
            f'/graph/{self.graph_time}/cspf-path/{node_a}/{node_b}', params=params)
        return response.json()
    
    def delete(self) -> None:
        """Delete this graph."""
        self._client.delete(f'/graph/{self.graph_time}')
    
    def __repr__(self) -> str:
        return f"Graph(graph_time={self.graph_time}, protocols={self.protocols})"


class GraphsManager:
    """Manager for graph resources."""
    
    def __init__(self, client):
        """Initialize the GraphsManager.
        
        Args:
            client: Topolograph client instance
        """
        self._client = client
    
    def get(
        self,
        latest: bool = True,
        protocol: Optional[str] = None,
        area: Optional[str] = None,
        is_monitored: Optional[bool] = None,
        name: Optional[str] = None,
    ) -> Optional[Graph]:
        """Retrieve a graph.

        Args:
            latest: If True, return only the latest graph (default: True)
            protocol: Filter by protocol (ospf, ospfv3, isis, yaml)
            area: Filter by area, in any spelling ("0", "0.0.0.0", "49.0001")
            is_monitored: True = only watcher-received graphs, False = only manually uploaded
            name: Case-insensitive substring over graph_time, watcher_name or name

        Returns:
            Graph object or None if not found
        """
        params: Dict[str, Any] = {}
        if latest:
            params['latest_only'] = True
        if protocol:
            params['protocol'] = protocol
        if area:
            params['area'] = area
        if is_monitored is not None:
            params['is_monitored'] = str(is_monitored).lower()
        if name:
            params['name'] = name

        response = self._client.get('/graph/', params=params)
        body = response.json()
        items = body.get('items', []) if isinstance(body, dict) else (body or [])
        if items:
            return Graph(self._client, items[0])
        return None

    def list(
        self,
        protocol: Optional[str] = None,
        area: Optional[str] = None,
        is_monitored: Optional[bool] = None,
        name: Optional[str] = None,
        latest_only: bool = False,
        page: int = 1,
        per_page: int = 50,
    ) -> List[Graph]:
        """List graphs with optional filters.

        Args:
            protocol: Filter by protocol (ospf, ospfv3, isis, yaml)
            area: Filter by area, in any spelling ("0", "0.0.0.0", "49.0001")
            is_monitored: True = only watcher-received graphs, False = only manually uploaded
            name: Case-insensitive substring over graph_time, watcher_name or name (e.g. "before_maintenance")
            latest_only: Return only the single newest graph among those matching the filters
            page: Page number, 1-indexed
            per_page: Items per page

        Returns:
            List of Graph objects (each exposing is_from_watcher and is_live)
        """
        params: Dict[str, Any] = {'page': page, 'per_page': per_page}
        if protocol:
            params['protocol'] = protocol
        if area:
            params['area'] = area
        if is_monitored is not None:
            params['is_monitored'] = str(is_monitored).lower()
        if name:
            params['name'] = name
        if latest_only:
            params['latest_only'] = True

        response = self._client.get('/graph/', params=params)
        body = response.json()
        items = body.get('items', []) if isinstance(body, dict) else (body or [])
        return [Graph(self._client, g) for g in items]
    
    def get_by_time(self, graph_time: str) -> Graph:
        """Get a specific graph by graph_time.
        
        Args:
            graph_time: Graph time identifier, or the graph's slug
        
        Returns:
            Graph object
        
        Raises:
            NotFoundError: If graph not found
        """
        response = self._client.get(f'/graph/{graph_time}')
        return Graph(self._client, response.json())
    
    def delete(self, graph_time: str) -> None:
        """Delete a graph by graph_time.
        
        Args:
            graph_time: Graph time identifier, or the graph's slug
        """
        self._client.delete(f'/graph/{graph_time}')
    
    def upload(
        self,
        lsdb_data: str,
        vendor: str,
        protocol: str,
        watcher_name: Optional[str] = None,
        graph_description: Optional[str] = None
    ) -> Graph:
        """Upload a raw LSDB and create a new graph.

        Args:
            lsdb_data: Raw LSDB text output
            vendor: Vendor name (e.g., 'Cisco', 'Juniper', 'FRR')
            protocol: Protocol name (ospf, ospfv3, isis)
            watcher_name: Optional watcher name
            graph_description: Optional human-readable suffix to tell saved graphs apart

        Returns:
            Graph object with diff information
        """
        payload = {
            'lsdb_output': lsdb_data,
            'vendor_device': vendor,
            'igp_protocol': protocol
        }
        if watcher_name:
            payload['watcher_name'] = watcher_name
        if graph_description:
            payload['graph_description'] = graph_description

        response = self._client.post('/graph/', json=payload)
        return Graph(self._client, response.json())
    
    def upload_multi(self, lsdb_array: List[Dict[str, Any]]) -> Graph:
        """Upload multiple LSDB files and create a new graph.
        
        Args:
            lsdb_array: List of LSDB dictionaries, each with:
                - lsdb_output: Raw LSDB text
                - vendor_device: Vendor name
                - igp_protocol: Protocol name (ospf, ospfv3, isis)
                - watcher_name: Optional watcher name
        
        Returns:
            Graph object with diff information
        """
        response = self._client.post('/graphs', json=lsdb_array)
        return Graph(self._client, response.json())
    
    def upload_diagram(self, yaml_str: str) -> Graph:
        """Upload a YAML diagram and create a new graph.
        
        Args:
            yaml_str: YAML diagram as a string. Format:
                nodes:
                  - name: node1
                  - name: node2
                edges:
                  - src: node1
                    dst: node2
                    weight: 10
        
        Returns:
            Graph object representing the uploaded diagram
            
        Raises:
            ValidationError: If YAML is invalid or empty
        """
        payload = {'yaml_diagram_str': yaml_str}
        response = self._client.post('/diagram', json=payload)
        diagram_data = response.json()
        # DIAGRAM response has: url, graph_time, timestamp
        # Convert to Graph-compatible format
        graph_data = {
            'graph_time': diagram_data['graph_time'],
            'timestamp': diagram_data.get('timestamp'),
            'protocols': ['yaml'],
            'is_from_watcher': False
        }
        return Graph(self._client, graph_data)
