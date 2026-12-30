from unittest.mock import MagicMock

from topolograph.resources.graph import Graph


def test_a_graph_carries_the_names_of_the_answer_and_none_of_an_older_server():
    named = Graph(MagicMock(), {"graph_time": "18Jan2026_15h53m13s_3_hosts", "name": "Core lab", "slug": "k7f3m9qa"})
    assert (named.name, named.slug) == ("Core lab", "k7f3m9qa")

    older = Graph(MagicMock(), {"graph_time": "18Jan2026_15h53m13s_3_hosts"})
    assert (older.name, older.slug) == (None, None)
