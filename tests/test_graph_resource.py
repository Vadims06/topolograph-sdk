from unittest.mock import MagicMock

import pytest

from topolograph.resources.graph import Graph


def test_a_graph_carries_the_names_of_the_answer_and_none_of_an_older_server():
    named = Graph(MagicMock(), {"graph_time": "18Jan2026_15h53m13s_3_hosts", "name": "Core lab", "slug": "k7f3m9qa"})
    assert (named.name, named.slug) == ("Core lab", "k7f3m9qa")

    older = Graph(MagicMock(), {"graph_time": "18Jan2026_15h53m13s_3_hosts"})
    assert (older.name, older.slug) == (None, None)


@pytest.mark.parametrize("lookup", [{"prefix": "172.19.35.0/24"}, {"ip_address": "172.19.35.7"}])
def test_a_network_is_asked_for_by_its_prefix_or_by_an_address(lookup):
    client = MagicMock()
    Graph(client, {"graph_time": "graph-time"}).networks_list(**lookup)

    client.get.assert_called_once_with(
        "/graph/graph-time/networks", params={"page": 1, "per_page": 20, "filter_type": "all", **lookup})
