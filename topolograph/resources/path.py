"""Path resource for Topolograph API."""

from typing import Any, Dict, List, Optional, Tuple, Union


class Path:
    """Represents a shortest path result."""

    def __init__(self, data: dict):
        """Initialize a Path object.

        Args:
            data: Path data from API
        """
        self.paths = data.get('spt_path_nodes_name_as_ll_in_ll', [])
        self.cost = data.get('cost')
        self.unbackup_paths = data.get('unbackup_paths_nodes_name_as_ll_in_ll', [])
        self.overload = data.get('overload')
        # SRv6 only: per path {mt_id, minimal, strict, compressed: {minimal, strict}}
        self.sid_lists = data.get('sid_lists')

    def __repr__(self) -> str:
        return f"Path(cost={self.cost}, paths={len(self.paths)})"


class Srv6PathResult:
    """Where a packet goes for an SRv6 SID list: segments walked and why it stopped."""

    def __init__(self, data: dict):
        self.raw = data
        result = data.get('result', {})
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
                 at: Optional[str] = None) -> Path:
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

        Returns:
            Path object
        """
        if with_lsps and at is not None:
            raise ValueError("with_lsps cannot be combined with at")
        params = {'with_lsps': 'true'} if with_lsps else {}
        if at is not None:
            params['at'] = at
        response = self._client.get(
            f'/graph/{self.graph_time}/path/{src_node}/{dst_node}', params=params)
        return Path(response.json())

    def shortest_to_many(self, src_node: str, dst_nodes: List[str],
                         at: Optional[str] = None) -> Dict[str, Any]:
        """One SPF from src_node to several targets, instead of one call per target.

        Args:
            src_node: Source node identifier.
            dst_nodes: Target node identifiers (more than one -- a single
                target should use `shortest` instead).
            at: ISO 8601 moment; paths in the graph with watcher events applied up to it.

        Returns:
            Dictionary keyed 'targets': per-target cost, path or error.
        """
        kwargs = {'params': {'at': at}} if at is not None else {}
        response = self._client.get(
            f'/graph/{self.graph_time}/path/{src_node}/{",".join(dst_nodes)}', **kwargs)
        return response.json()

    def shortest_network(self, src_ip_or_network: str, dst_ip_or_network: str) -> Path:
        """Compute the shortest path between two IP addresses or networks.

        Args:
            src_ip_or_network: Source IP address or network
            dst_ip_or_network: Destination IP address or network

        Returns:
            Path object
        """
        params = {
            'src_ip_or_network': src_ip_or_network,
            'dst_ip_or_network': dst_ip_or_network,
        }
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
            changed_edge_costs: cost planning, {igraph edge id: new metric}.

        Returns:
            Resolution result: one leg per routing decision, plus `evidence`
            naming what the answer rests on.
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
        response = self._client.post(
            f'/graph/{self.graph_time}/route-resolution/{start_node}', json=body)
        return response.json()

    def node_failure_reaction(self, failed_nodes: List[str]) -> dict:
        """Predict the whole-network impact if one or more routers go down.

        Args:
            failed_nodes: Node names of the failed routers

        Returns:
            The same dictionary as `edge_failure_reaction`.
        """
        payload = {'graph_time': self.graph_time, 'failed_nodes_list': list(failed_nodes)}
        response = self._client.post('/network_reaction/node_failure/', json=payload)
        return response.json()

    def what_if(
        self,
        failed_edges: Optional[List[str]] = None,
        failed_nodes: Optional[List[str]] = None,
        changed_costs: Optional[Dict[str, int]] = None,
        shared_media: bool = False,
        at: Optional[str] = None,
    ) -> dict:
        """Model combined failures and metric changes across the network.

        Args:
            failed_edges: Edge keys of failed bidirectional links.
            failed_nodes: Router identifiers to fail.
            changed_costs: New one-direction costs keyed by edge key.
            shared_media: Fail every adjacency on a failed multi-access segment.
            at: ISO 8601 moment to use for the analysis.

        Returns:
            Whole-network analysis result from the API.
        """
        if not failed_edges and not failed_nodes and not changed_costs:
            raise ValueError("what_if requires failed_edges, failed_nodes, or changed_costs")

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

        kwargs = {'params': {'at': at}} if at is not None else {}
        response = self._client.post(
            f'/graph/{self.graph_time}/analyse/what-if', json=body, **kwargs)
        return response.json()

    def srv6(self, head: str, sid_list: Union[str, List[str]], to: Optional[str] = None,
             level: Optional[int] = None, at: Optional[str] = None) -> Srv6PathResult:
        """Check where a packet goes when `head` pushes an SRv6 SID list.

        A list that stops early is an answer, not an error: see `failure`
        (reasons: not_an_address, unknown_sid, unreachable, ends_before_to).

        Args:
            head: Router the packet starts at.
            sid_list: SIDs and NEXT-CSID addresses, as one string or a list of
                strings (1 to 64 entries in total).
            to: Router the list is meant to end at.
            level: IS-IS level (1 or 2); both when omitted.
            at: ISO 8601 moment to use for the analysis.

        Returns:
            Srv6PathResult.
        """
        if not isinstance(sid_list, str):
            sid_list = ' '.join(sid_list)
        body: Dict[str, Any] = {'head': head, 'sid_list': sid_list}
        if to is not None:
            body['to'] = to
        if level is not None:
            body['level'] = level
        kwargs = {'params': {'at': at}} if at is not None else {}
        response = self._client.post(
            f'/graph/{self.graph_time}/srv6-path', json=body, **kwargs)
        return Srv6PathResult(response.json())

    def edge_failure_reaction(self, failed_edges: List[Tuple[str, str]]) -> dict:
        """Predict the whole-network impact if one or more links go down.

        Same shape as `node_failure_reaction`, for links instead of nodes.

        Args:
            failed_edges: List of (src, dst) node-name tuples identifying each failed link

        Returns:
            Dictionary with 'isGraphStillConnected', 'affectedLinks'
            (sptPathsIncreasedInPercent/sptPathsDecreasedInPercent, each a
            list of {'edge_key', 'from', 'to', 'value'}, one per link direction), and 'disjointedNodes'
            (list of node-name groups, if the graph split)
        """
        payload = {
            'graph_time': self.graph_time,
            'failed_edges_list': [[src, dst] for src, dst in failed_edges],
        }
        response = self._client.post('/network_reaction/edge_failure/', json=payload)
        return response.json()
