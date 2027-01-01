"""Path resource for Topolograph API."""

from typing import Any, Dict, List, Optional, Tuple, Union


class Path:
    """Shortest-path answer; fields keep the API's names so the answer is read as documented."""

    def __init__(self, data: dict):
        """Initialize a Path object.

        Args:
            data: Path answer from API. `from_` and `to` are Node objects
                (Network objects for `shortest_network`); each item of `paths`
                is {cost, nodes: [Node], links: [Link], matched?, sid_list?};
                each SID of sid_list is {type: sid, sid, behavior, kind, nodes: [Node]}.
        """
        self.raw = data
        self.from_ = data.get('from')
        self.to = data.get('to')
        self.cost = data.get('cost')
        self.paths = data.get('paths', [])
        self.links_without_backup = data.get('links_without_backup', [])
        self.overload = data.get('overload')

    def __repr__(self) -> str:
        return f"Path(cost={self.cost}, paths={len(self.paths)})"


class Srv6PathResult:
    """Where a packet goes for an SRv6 SID list: segments walked and why it stopped."""

    def __init__(self, data: dict):
        self.raw = data
        result = data.get('result', {})
        self.from_ = result.get('from')
        self.segments = result.get('segments', [])
        self.cost = result.get('cost')
        self.failure = result.get('failure')

    def __repr__(self) -> str:
        return f"Srv6PathResult(cost={self.cost}, segments={len(self.segments)}, failure={self.failure})"


class PathsManager:
    """Manager for path computation."""

    def __init__(self, client, graph_time: str):
        """Initialize the PathsManager.

        Args:
            client: Topolograph client instance
            graph_time: Graph time identifier
        """
        self._client = client
        self.graph_time = graph_time

    def shortest(self, src_node: str, dst_node: str, with_lsps: bool = False,
                 at: Optional[str] = None, mt_id: Optional[int] = None,
                 compression: Optional[str] = None) -> Path:
        """Compute the shortest path between two nodes.

        Plain IGP shortest path by default. For "what if this link is down"
        backup-path analysis, use `what_if` instead -- that
        question now has its own endpoint (whole-network impact, not just a
        recomputed path), and also covers cost changes.

        Args:
            src_node: Source node identifier
            dst_node: Destination node identifier
            with_lsps: If True, account for autoroute-enabled MPLS-TE tunnels
                as forwarding shortcuts -- the path traffic actually takes
                given the tunnels currently in the graph, not the plain IGP
                path. Off by default (a signaled LSP does not redirect
                traffic on its own without autoroute configured on the tunnel).
            mt_id: IS-IS topology the path runs in, 0..4095 (server default 0). SID lists are
                read in it and are null when it has no locators, so pass the locators' topology.
            compression: SRv6 SID list format: auto, none, next or replace.
                Absent means next; the format used is compressed.compression.

        Returns:
            Path object
        """
        if with_lsps and at is not None:
            raise ValueError("with_lsps cannot be combined with at")
        params = {'with_lsps': 'true'} if with_lsps else {}
        if at is not None:
            params['at'] = at
        if mt_id is not None:
            params['mt_id'] = mt_id
        if compression is not None:
            params['compression'] = compression
        response = self._client.get(
            f'/graph/{self.graph_time}/path/{src_node}/{dst_node}', params=params)
        return Path(response.json())

    def shortest_to_many(self, src_node: str, dst_nodes: List[str],
                         at: Optional[str] = None, mt_id: Optional[int] = None) -> Dict[str, Any]:
        """One SPF from src_node to several targets, instead of one call per target.

        Args:
            src_node: Source node identifier.
            dst_nodes: Target node identifiers (more than one -- a single
                target should use `shortest` instead).
            at: ISO 8601 moment; paths in the graph with watcher events applied up to it.
            mt_id: IS-IS topology the paths run in, 0..4095 (server default 0).

        Returns:
            Dictionary {from: Node, targets: [...]}; each target is
            {to: Node, cost, paths, links_without_backup}, or {to, error}
            for a target that is no router of the graph.
        """
        params = {name: value for name, value in (('at', at), ('mt_id', mt_id)) if value is not None}
        kwargs = {'params': params} if params else {}
        response = self._client.get(
            f'/graph/{self.graph_time}/path/{src_node}/{",".join(dst_nodes)}', **kwargs)
        return response.json()

    def shortest_network(self, src_ip_or_network: str, dst_ip_or_network: str,
                         at: Optional[str] = None, mt_id: Optional[int] = None,
                         compression: Optional[str] = None) -> Path:
        """Compute the shortest path between two IP addresses or networks.

        Args:
            src_ip_or_network: Source IP address or network
            dst_ip_or_network: Destination IP address or network
            at: ISO 8601 moment; the path in the graph with watcher events applied up to it.
            mt_id: IS-IS topology the path runs in, 0..4095 (server default 0).
            compression: SRv6 SID list format: auto, none, next or replace.

        Returns:
            Path object
        """
        params = {
            'src_ip_or_network': src_ip_or_network,
            'dst_ip_or_network': dst_ip_or_network,
        }
        if at is not None:
            params['at'] = at
        if mt_id is not None:
            params['mt_id'] = mt_id
        if compression is not None:
            params['compression'] = compression
        response = self._client.get(f'/graph/{self.graph_time}/path/network', params=params)
        return Path(response.json())

    def resolve_route(
        self,
        start_node: str,
        destination: str,
        rt: Optional[str] = None,
        vrf: Optional[str] = None,
        rd: Optional[str] = None,
        evidence: Optional[str] = None,
        with_lsps: bool = True,
        changed_edge_costs: Optional[Dict[str, int]] = None,
        mt_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Protocol-aware path resolution: walk start_node toward destination,
        handing off between static/BGP/IGP/LSP wherever one overrides the plain
        SPF path. One row per routing decision.

        Args:
            start_node: router the walk starts from.
            destination: a router ID or a free-typed prefix.
            rt / vrf / rd: name the VPN to resolve in; only `rt` identifies it
                across PEs, the other two are resolved to it. Omit for the
                global table.
            evidence: which table the answer rests on when the start router's
                RIB is not observed directly -- pre_policy, post_policy,
                loc_rib (default) or fib.
            with_lsps: account for autoroute MPLS-TE tunnels as shortcuts.
            changed_edge_costs: Deprecated, igraph edge ids shift after any
                edit; use `what_if(src_node=, dst_node=, changed_costs=)`.
            mt_id: IS-IS topology the walk runs in, 0..4095 (server default 0). The
                `warning` of a no_route answer names the topology that advertises the prefix.

        Returns:
            {from, to, rows, paths, overload, status, warning, evidence}:
            one row per routing decision (`router` is a Node, `matched` a
            Network or an LSP, `nexthop` a Node when the next hop is a router of the graph, else
            `nexthop_address`), `paths`
            the IGP legs, `evidence` naming what the answer rests on. `status` is
            delivered, no_route (nothing covers the destination or its router is
            unreachable; the lists are empty) or max_rounds_exceeded.
        """
        body: Dict[str, Any] = {"destination": destination, "with_lsps": with_lsps}
        if rt is not None:
            body["rt"] = rt
        if vrf is not None:
            body["vrf"] = vrf
        if rd is not None:
            body["rd"] = rd
        if evidence is not None:
            body["evidence"] = evidence
        if changed_edge_costs:
            body["changed_edge_costs"] = changed_edge_costs
        if mt_id is not None:
            body["mt_id"] = mt_id
        response = self._client.post(
            f'/graph/{self.graph_time}/route-resolution/{start_node}', json=body)
        return response.json()

    def node_failure_reaction(self, failed_nodes: List[str]) -> dict:
        """Keep the call of the removed network-reaction route working through `what_if`.

        Args:
            failed_nodes: Node names of the failed routers

        Returns:
            The `what_if` answer.
        """
        return self.what_if(failed_nodes=list(failed_nodes))

    def what_if(
        self,
        failed_edges: Optional[List[str]] = None,
        failed_nodes: Optional[List[str]] = None,
        changed_costs: Optional[Dict[str, int]] = None,
        shared_media: bool = False,
        at: Optional[str] = None,
        src_node: Optional[str] = None,
        dst_node: Optional[str] = None,
        change: Optional[str] = None,
        page: Optional[int] = None,
        per_page: Optional[int] = None,
        mt_id: Optional[int] = None,
    ) -> dict:
        """Model combined failures and metric changes across the network.

        Args:
            failed_edges: Edge keys of failed bidirectional links.
            failed_nodes: Router identifiers to fail.
            changed_costs: New one-direction costs keyed by edge key.
            shared_media: Fail every adjacency on a failed multi-access segment.
            at: ISO 8601 moment to use for the analysis.
            src_node, dst_node: Router, hostname, prefix or address (dst_node
                only); sent as `from`/`to`, they add the paths before and
                after the change. Both or neither.
            change: 'increase' or 'decrease', which links each topology lists.
            page, per_page: Page of those links.
            mt_id: IS-IS topology to answer for, 0..4095; without it the answer
                has every topology of the graph.

        Returns:
            {result: {from?, to?, topologies: [{mt_id, connected, subgraphs:
            [[Node]], links_total: {increase, decrease}, links: [Link +
            paths_before, paths_after], paths_before?, paths_after?}]},
            pagination}. OSPF and IS-IS without multi-topology have one
            topology, mt_id 0.
        """
        if not failed_edges and not failed_nodes and not changed_costs:
            raise ValueError("what_if requires failed_edges, failed_nodes, or changed_costs")
        if (src_node is None) != (dst_node is None):
            raise ValueError("what_if takes src_node and dst_node together")

        body: Dict[str, Any] = {'shared_media': shared_media}
        if failed_edges is not None:
            body['failed_edges'] = failed_edges
        if failed_nodes is not None:
            body['failed_nodes'] = failed_nodes
        if changed_costs is not None:
            body['changed_costs'] = [
                {'edge_key': edge_key, 'cost': cost}
                for edge_key, cost in changed_costs.items()
            ]
        if src_node is not None:
            body['from'] = src_node
            body['to'] = dst_node
        if mt_id is not None:
            body['mt_id'] = mt_id

        params = {
            name: value
            for name, value in (('at', at), ('change', change), ('page', page), ('per_page', per_page))
            if value is not None
        }
        kwargs = {'params': params} if params else {}
        response = self._client.post(
            f'/graph/{self.graph_time}/analyse/what-if', json=body, **kwargs)
        return response.json()

    def srv6(self, head: str, sid_list: Union[str, List[str]], to: Optional[str] = None,
             isis_level: Optional[int] = None, at: Optional[str] = None) -> Srv6PathResult:
        """Check where a packet goes when `head` pushes an SRv6 SID list.

        A list that stops early is an answer, not an error: see `failure`
        (reasons: not_an_address, unknown_sid, unreachable, ends_before_to).

        Args:
            head: Router the packet starts at.
            sid_list: SIDs and NEXT-CSID addresses, as one string or a list of
                strings (1 to 64 entries in total).
            to: Router the list is meant to end at.
            isis_level: IS-IS level (1 or 2); both when omitted.
            at: ISO 8601 moment to use for the analysis.

        Returns:
            Srv6PathResult.
        """
        if not isinstance(sid_list, str):
            sid_list = ' '.join(sid_list)
        body: Dict[str, Any] = {'head': head, 'sid_list': sid_list}
        if to is not None:
            body['to'] = to
        if isis_level is not None:
            body['isis_level'] = isis_level
        kwargs = {'params': {'at': at}} if at is not None else {}
        response = self._client.post(
            f'/graph/{self.graph_time}/srv6-path', json=body, **kwargs)
        return Srv6PathResult(response.json())

    def _get_edge_keys_between(self, src: str, dst: str) -> List[str]:
        """Edge keys of both directions of every link between two nodes."""
        edge_keys: List[str] = []
        for first, second in ((src, dst), (dst, src)):
            page = 1
            while True:
                body = self._client.get(
                    f'/graph/{self.graph_time}/edges',
                    params={'src_node': first, 'dst_node': second, 'page': page, 'per_page': 100},
                ).json()
                edge_keys.extend(item['edge_key'] for item in body.get('items', []))
                if page >= body.get('pagination', {}).get('total_pages', 0):
                    break
                page += 1
        if not edge_keys:
            raise ValueError(f"no link between {src} and {dst}")
        return list(dict.fromkeys(edge_keys))

    def edge_failure_reaction(self, failed_edges: List[Tuple[str, str]]) -> dict:
        """Fail links named by their ends, for callers that do not hold edge keys.

        Args:
            failed_edges: List of (src, dst) node-name tuples; every link
                between the two nodes fails, in both directions.

        Returns:
            The `what_if` answer.

        Raises:
            ValueError: A pair has no link between its nodes.
        """
        edge_keys: List[str] = []
        for src, dst in failed_edges:
            edge_keys.extend(self._get_edge_keys_between(src, dst))
        return self.what_if(failed_edges=list(dict.fromkeys(edge_keys)))
