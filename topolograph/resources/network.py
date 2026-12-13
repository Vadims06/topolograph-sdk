"""Network resource for Topolograph API."""

from typing import Any, Dict, List, Optional


class Network:
    """A network of the graph, with the fields of the API's answer."""

    def __init__(self, data: Dict[str, Any]):
        """Initialize a Network object.

        Args:
            data: One item of the answer: {type: 'network', prefix,
                is_backuped, areas, advertised_by: [{type: 'node', node_id,
                display_name, systemid, router_id, cost, area, metric_type}]}.
        """
        self.raw = data
        self.prefix = data.get('prefix')
        self.is_backuped = data.get('is_backuped')
        self.areas = data.get('areas', [])
        self.advertised_by = data.get('advertised_by', [])

    def __repr__(self) -> str:
        return f"Network(prefix={self.prefix}, routers={len(self.advertised_by)})"


class NetworksManager:
    """Manager for network resources."""

    def __init__(self, client, graph_time: str):
        """Initialize the NetworksManager.

        Args:
            client: Topolograph client instance
            graph_time: Graph time identifier
        """
        self._client = client
        self.graph_time = graph_time

    def _get_networks(self, params: Dict[str, str], at: Optional[str]) -> List[Network]:
        if at is not None:
            params = {**params, 'at': at}
        response = self._client.get(f'/network/{self.graph_time}', params=params)
        return [Network(item) for item in response.json().get('items', [])]

    def find_by_ip(self, ip_address: str, at: Optional[str] = None) -> List[Network]:
        """Find networks by IP address.

        Args:
            ip_address: IP address to search for
            at: ISO 8601 moment; networks with watcher events applied up to it.

        Returns:
            List of Network objects
        """
        return self._get_networks({'ip_address': ip_address}, at)

    def find_by_network(self, network_with_mask: str, at: Optional[str] = None) -> Optional[Network]:
        """Find a specific network by network/mask notation.

        Args:
            network_with_mask: Network with mask (e.g., "10.10.10.0/24")
            at: ISO 8601 moment; networks with watcher events applied up to it.

        Returns:
            Network object or None if not found
        """
        for network in self._get_networks({'network_w_digit_mask': network_with_mask}, at):
            if network.prefix == network_with_mask:
                return network
        return None

    def find_by_node(self, node_id: str, at: Optional[str] = None) -> List[Network]:
        """Find all networks terminated by a specific node.

        Args:
            node_id: Node identifier (OSPF RID or IS-IS System ID)
            at: ISO 8601 moment; networks with watcher events applied up to it.

        Returns:
            List of Network objects
        """
        return self._get_networks({'node_id': node_id}, at)

    def get_all(self, at: Optional[str] = None) -> List[Network]:
        """Get all networks in the graph.

        Args:
            at: ISO 8601 moment; networks with watcher events applied up to it.

        Returns:
            List of Network objects
        """
        return self._get_networks({}, at)
