"""A diagram node answers with node_id; the SDK Node reads its id and name from it."""
from topolograph.resources.node import Node


def test_a_diagram_node_row_gives_the_node_its_id_and_name_from_node_id():
    row = {"type": "node", "node_id": "10.0.0.1", "display_name": "core-1", "systemid": None, "router_id": "10.0.0.1",
           "hostname": None, "location": "dc1"}

    node = Node(row)

    assert (node.id, node.name) == ("10.0.0.1", "10.0.0.1")
    assert node.attributes == {"type": "node", "display_name": "core-1", "systemid": None, "router_id": "10.0.0.1",
                               "hostname": None, "location": "dc1"}
