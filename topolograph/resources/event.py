"""Event resource for Topolograph API."""

import warnings
from typing import Any, Dict, List, Optional, Union
from datetime import datetime

from .query import QueryManager

_ROUTE_EVENT_FILTERS = frozenset({
    'start_time', 'end_time', 'last_minutes', 'vni', 'vrf', 'rt', 'rd', 'prefix', 'mac'})


class Event:
    """Represents a topology event.

    `event_detected_by` is the reporting router, a Node `{type, node_id,
    display_name, systemid, router_id}`; `event_object` is what changed: a Link `{type, edge_key,
    src, dst, local_ip_address, remote_ip_address, cost}` for metric, temetric, srv6_end_x and
    adj_sid events, a Network `{type, prefix}` for network, SRv6 locator and prefix SID events, a
    Node otherwise. Both routers report an up or a down of the same Link; for the other changes
    `src` is the router that changed. `isis_level` is 1 or 2, `None` for OSPF.
    A link up or down is `adjacency`, a cost change `metric`. `old_cost` is `None` for an object that came up,
    `new_cost` for one that went down.
    """
    
    def __init__(self, data: Dict[str, Any]):
        """Initialize an Event object.
        
        Args:
            data: Event data from API
        """
        self.event_detected_by = data.get('event_detected_by')
        self.graph_time = data.get('graph_time')
        self.timestamp = data.get('timestamp')
        self.watcher_time = data.get('watcher_time')
        self.event_status = data.get('event_status')
        self.watcher_name = data.get('watcher_name')
        self.isis_level = data.get('isis_level')
        self.event_name = data.get('event_name')
        self.event_object = data.get('event_object')
        self.area = data.get('area')
        self.asn = data.get('asn')
        self.new_cost = data.get('new_cost')
        self.old_cost = data.get('old_cost')
        self.protocol = data.get('protocol')
        self.object_status = data.get('object_status')
        # Network-specific fields
        self.subnet_type = data.get('subnet_type')
        self.int_ext_subtype = data.get('int_ext_subtype')
        # Additional attributes
        self.attributes = {k: v for k, v in data.items() if not hasattr(self, k)}
    
    def __repr__(self) -> str:
        return f"Event(name={self.event_name}, status={self.event_status}, object={self.event_object})"


class EventsManager:
    """Manager for event resources."""
    
    def __init__(self, client, graph_time: str):
        """Initialize the EventsManager.
        
        Args:
            client: Topolograph client instance
            graph_time: Graph time identifier
        """
        self._client = client
        self.graph_time = graph_time
        # route history of the bound BGP epochs (the latest of every source); rows carry moved_from_vtep on a MAC move
        self.routes = QueryManager(
            client, lambda filters: f'/events/{graph_time}/routes', _ROUTE_EVENT_FILTERS)
    
    def _get_events_page(self, route: str, start_time, end_time, last_minutes, page: int, per_page: int, **filters) -> Dict[str, Any]:
        """One page of a events route, its items as Event objects."""
        params = {'page': page, 'per_page': per_page, **{name: value for name, value in filters.items() if value is not None}}
        if last_minutes:
            params['last_minutes'] = last_minutes
        else:
            if start_time:
                params['start_time'] = start_time
            if end_time:
                params['end_time'] = end_time
        answer = self._client.get(f'/events/{self.graph_time}/{route}', params=params).json()
        return {**answer, 'items': [Event(item) for item in answer['items']]}

    def get_network_events(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        last_minutes: Optional[int] = None
    ) -> Dict[str, Any]:
        """Deprecated: use networks() instead."""
        warnings.warn(
            "EventsManager.get_network_events() is deprecated, use .networks() instead",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.networks(start_time=start_time, end_time=end_time, last_minutes=last_minutes)

    def networks(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        last_minutes: Optional[int] = None,
        page: int = 1,
        per_page: int = 50,
        node: Optional[str] = None,
        prefix: Optional[str] = None
    ) -> Dict[str, Any]:
        """Get network events (network up/down and network cost changes), oldest first.

        Args:
            start_time: Start time in ISO format (e.g., "2025-06-30T20:00:00Z")
            end_time: End time in ISO format
            last_minutes: Number of minutes to look back (overrides start_time/end_time)
            page: Page number (1-indexed)
            per_page: Events per page
            node: Keep the events this router reported (node id, display name, Router ID or System ID)
            prefix: Keep the events of this network, e.g. "10.0.12.0/30"

        Returns:
            Dictionary with:
            - items: Event objects; the kind is event_name, the state event_status
            - pagination: page, per_page, total, total_pages
        """
        return self._get_events_page('networks', start_time, end_time, last_minutes, page, per_page, node=node, prefix=prefix)

    def get_adjacency_events(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        last_minutes: Optional[int] = None
    ) -> Dict[str, Any]:
        """Deprecated: use adjacency() instead."""
        warnings.warn(
            "EventsManager.get_adjacency_events() is deprecated, use .adjacency() instead",
            DeprecationWarning,
            stacklevel=2,
        )
        return self.adjacency(start_time=start_time, end_time=end_time, last_minutes=last_minutes)

    def adjacency(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        last_minutes: Optional[int] = None,
        page: int = 1,
        per_page: int = 50,
        node: Union[str, List[str], None] = None
    ) -> Dict[str, Any]:
        """Get adjacency events (link up/down, link cost changes, SRv6 and SR changes), oldest first.

        Args:
            start_time: Start time in ISO format (e.g., "2025-06-30T20:00:00Z")
            end_time: End time in ISO format
            last_minutes: Number of minutes to look back (overrides start_time/end_time)
            page: Page number (1-indexed)
            per_page: Events per page
            node: One router keeps the events it reported or is an end of; a list of two keeps
                the events of the links between them (node id, display name, Router ID or System ID)

        Returns:
            Dictionary with:
            - items: Event objects; the kind is event_name, the state event_status
            - pagination: page, per_page, total, total_pages
        """
        return self._get_events_page('adjacency', start_time, end_time, last_minutes, page, per_page, node=node)

    def summary(
        self,
        start_time: Optional[str] = None,
        end_time: Optional[str] = None,
        last_minutes: Optional[int] = None,
        page: int = 1,
        per_page: int = 50
    ) -> Dict[str, Any]:
        """Tell what changed in a window: per link or prefix how often, between which times, and the longest calm.

        Reads adjacency up/down, IGP cost changes of links, prefix up/down and prefix
        cost changes. To read the events of an item, pass its start_time and end_time
        to adjacency() with the link's two routers as node, or to networks() with the prefix.

        Args:
            start_time: Start time in ISO format (e.g., "2025-06-30T20:00:00Z")
            end_time: End time in ISO format
            last_minutes: Number of minutes to look back (overrides start_time/end_time)
            page: Page number (1-indexed)
            per_page: Items per page

        Returns:
            Dictionary with keys:
            - graph_time, watcher_name
            - items: the objects that are down now first, then the most changed. Each has
              event_object (a Link or a Network), event_status (the state at the end of the
              window, "up" or "down", or "changed" for a cost), down_count, up_count and
              change_count (how often it went down, came up and changed its cost; a down_count
              of 0 means it only appeared), start_time and
              end_time (its first and last change in the window) and longest_calm_sec
              (whole seconds from a recovery to the next down, for a cost between two
              changes; None when that happened fewer than twice)
            - pagination: page, per_page, total, total_pages
        """
        params = {'page': page, 'per_page': per_page}
        if last_minutes:
            params['last_minutes'] = last_minutes
        else:
            if start_time:
                params['start_time'] = start_time
            if end_time:
                params['end_time'] = end_time

        response = self._client.get(
            f'/events/{self.graph_time}/summary',
            params=params
        )
        return response.json()
