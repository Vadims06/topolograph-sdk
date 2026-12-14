import pytest

from topolograph.resources.network import NetworksManager

R1 = {'type': 'node', 'node_id': '10.10.10.1', 'display_name': 'R1', 'systemid': None, 'router_id': '10.10.10.1'}
R2 = {'type': 'node', 'node_id': '10.10.10.2', 'display_name': 'R2', 'systemid': None, 'router_id': '10.10.10.2'}
NET_A = {'type': 'network', 'prefix': '10.0.0.0/24', 'is_backuped': True, 'areas': ['0.0.0.0', '0.0.0.1'],
         'advertised_by': [
             {**R1, 'cost': 10, 'area': '0.0.0.0', 'metric_type': 'intra'},
             {**R2, 'cost': 20, 'area': '0.0.0.1', 'metric_type': 'E2'}]}
NET_B = {'type': 'network', 'prefix': '10.0.1.0/24', 'is_backuped': False, 'areas': ['0.0.0.0'],
         'advertised_by': [{**R1, 'cost': 5, 'area': '0.0.0.0', 'metric_type': 'intra'}]}


def test_get_all_reads_every_item_with_the_answer_fields(fake_client):
    fake_client.bodies['get'] = {'items': [NET_A, NET_B]}

    networks = NetworksManager(fake_client, 'graph-time').get_all()

    assert fake_client.calls == [('get', '/network/graph-time', {'params': {}})]
    assert [network.prefix for network in networks] == ['10.0.0.0/24', '10.0.1.0/24']
    assert [network.is_backuped for network in networks] == [True, False]
    assert networks[0].areas == ['0.0.0.0', '0.0.0.1']
    assert networks[0].advertised_by == NET_A['advertised_by']


@pytest.mark.parametrize('method, argument, params', [
    ('find_by_ip', '10.0.0.7', {'ip_address': '10.0.0.7'}),
    ('find_by_node', '10.10.10.1', {'node_id': '10.10.10.1'}),
])
def test_finders_send_their_filter(fake_client, method, argument, params):
    fake_client.bodies['get'] = {'items': [NET_A]}

    networks = getattr(NetworksManager(fake_client, 'graph-time'), method)(argument)

    assert fake_client.calls == [('get', '/network/graph-time', {'params': params})]
    assert [network.prefix for network in networks] == ['10.0.0.0/24']


def test_networks_send_at_when_given(fake_client):
    fake_client.bodies['get'] = {'items': [NET_A]}

    NetworksManager(fake_client, 'graph-time').find_by_ip('10.0.0.7', at='2026-11-01T10:00:00Z')

    assert fake_client.calls == [('get', '/network/graph-time', {
        'params': {'ip_address': '10.0.0.7', 'at': '2026-11-01T10:00:00Z'}})]


@pytest.mark.parametrize('prefix, found', [('10.0.1.0/24', '10.0.1.0/24'), ('10.9.9.0/24', None)])
def test_find_by_network_returns_the_item_of_that_prefix(fake_client, prefix, found):
    fake_client.bodies['get'] = {'items': [NET_A, NET_B]}

    network = NetworksManager(fake_client, 'graph-time').find_by_network(prefix)

    assert (network.prefix if network else None) == found
