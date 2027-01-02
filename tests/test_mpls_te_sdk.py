"""
SDK sync for the MPLS TE plan (docs/todo/2026-07-16-mpls-lsp-tunnels-plan.md,
flask-visual repo): cspf_path, edges_list(include=), lsps_list filters,
paths.shortest(with_lsps=).
"""
import pytest

from topolograph.resources.graph import Graph
from topolograph.resources.path import Path


class _Response:
    def __init__(self, body):
        self.body = body

    def json(self):
        return self.body


class _Client:
    def __init__(self):
        self.calls = []

    def _call(self, method, path, **kwargs):
        self.calls.append((method, path, kwargs))
        return _Response({'ok': True})

    def get(self, path, **kwargs):
        return self._call('get', path, **kwargs)

    def post(self, path, **kwargs):
        return self._call('post', path, **kwargs)

    def patch(self, path, **kwargs):
        return self._call('patch', path, **kwargs)

    def delete(self, path, **kwargs):
        return self._call('delete', path, **kwargs)


def test_lsps_list_without_filters_matches_old_bare_call():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.lsps_list()

    assert client.calls == [('get', '/graph/graph-time/lsps', {})]


def test_lsps_list_with_filters_builds_query_params():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.lsps_list(status='unplaced', via_node='R2', via_edge='R1,R2',
                     via_edge_key='R1|R2|0', include_path=True)

    assert client.calls == [(
        'get', '/graph/graph-time/lsps',
        {'params': {
            'status': 'unplaced', 'via_node': 'R2', 'via_edge': 'R1,R2',
            'via_edge_key': 'R1|R2|0', 'include': 'path',
        }},
    )]


def test_edges_list_include_param():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.edges_list(include=['lsp_left_bw', 'edge_key'])

    ((method, path, kwargs),) = client.calls
    assert method == 'get'
    assert path == '/graph/graph-time/edges'
    assert kwargs['params']['include'] == 'lsp_left_bw,edge_key'


@pytest.mark.parametrize('is_te_link, expected', [(True, 'true'), (False, 'false')])
def test_edges_list_is_te_link_filter_is_sent_as_a_lowercase_boolean(is_te_link, expected):
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.edges_list(is_te_link=is_te_link)

    ((_method, _path, kwargs),) = client.calls
    assert kwargs['params']['is_te_link'] == expected


def test_edges_list_without_is_te_link_sends_no_filter():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.edges_list()

    ((_method, _path, kwargs),) = client.calls
    assert 'is_te_link' not in kwargs['params']


@pytest.mark.parametrize('filters, expected', [
    ({'admin_include_any': ['4', '6']}, {'admin_include_any': '4,6'}),
    ({'admin_include_all': ['5'], 'admin_exclude_any': ['4', 'gold']}, {'admin_include_all': '5', 'admin_exclude_any': '4,gold'}),
    ({'admin_include_all': '4,5'}, {'admin_include_all': '4,5'}),
    ({'admin_include_any': [4, 6]}, {'admin_include_any': '4,6'}),
    ({'admin_include_all': 0}, {'admin_include_all': 0}),
    ({'srlg_exclude': 100}, {'srlg_exclude': 100}),
    ({'srlg': 100}, {'srlg': 100}),
    ({'srlg_exclude': [100, 200]}, {'srlg_exclude': '100,200'}),
    ({'mt_id': 0}, {'mt_id': 0}),
    ({'admin_include_any': [], 'srlg_exclude': []}, {}),
])
def test_edges_list_sends_groups_srlgs_and_the_topology(filters, expected):
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.edges_list(**filters)

    ((_method, _path, kwargs),) = client.calls
    assert kwargs['params'] == {'page': 1, 'per_page': 50, **expected}


def test_cspf_path_builds_query_params():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    result = graph.cspf_path(
        'R1', 'R3', bandwidth='2G', metric_type='te',
        admin_exclude_any=['red'], srlg_exclude=[1001, 1002])

    assert result == {'ok': True}
    ((method, path, kwargs),) = client.calls
    assert method == 'get'
    assert path == '/graph/graph-time/cspf-path/R1/R3'
    assert kwargs['params'] == {
        'metric_type': 'te', 'setup_priority': 7, 'bandwidth': '2G',
        'admin_exclude_any': 'red', 'srlg_exclude': '1001,1002',
    }


def test_cspf_path_isis_level_param():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.cspf_path('R1', 'R3', isis_level=1)

    ((method, path, kwargs),) = client.calls
    assert method == 'get'
    assert path == '/graph/graph-time/cspf-path/R1/R3'
    assert kwargs['params']['isis_level'] == 1


def test_cspf_path_without_isis_level_omits_query_param():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.cspf_path('R1', 'R3')

    ((method, path, kwargs),) = client.calls
    assert 'isis_level' not in kwargs['params']


def test_paths_shortest_without_with_lsps_omits_query_param():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.paths.shortest('R1', 'R2')

    assert client.calls == [
        ('get', '/graph/graph-time/path/R1/R2', {'params': {}}),
    ]


def test_paths_shortest_with_lsps_sets_query_param():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.paths.shortest('R1', 'R2', with_lsps=True)

    assert client.calls == [
        ('get', '/graph/graph-time/path/R1/R2', {'params': {'with_lsps': 'true'}}),
    ]


@pytest.mark.parametrize('compression', ['auto', 'none', 'next', 'replace'])
def test_paths_shortest_sends_compression(compression):
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.paths.shortest('R1', 'R2', compression=compression)

    assert client.calls == [
        ('get', '/graph/graph-time/path/R1/R2', {'params': {'compression': compression}}),
    ]


def test_paths_shortest_network_sends_compression():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.paths.shortest_network('192.1.112.99', '192.1.213.0/24', compression='replace')

    assert client.calls == [
        ('get', '/graph/graph-time/path/network', {'params': {
            'src_ip_or_network': '192.1.112.99', 'dst_ip_or_network': '192.1.213.0/24',
            'compression': 'replace',
        }}),
    ]


def test_paths_shortest_network():
    client = _Client()
    graph = Graph(client, {'graph_time': 'graph-time'})

    graph.paths.shortest_network('192.1.112.99', '192.1.213.0/24')

    assert client.calls == [
        ('get', '/graph/graph-time/path/network', {'params': {
            'src_ip_or_network': '192.1.112.99', 'dst_ip_or_network': '192.1.213.0/24',
        }}),
    ]


@pytest.mark.parametrize('at, expected', [(None, {}), ('2026-11-01T10:00:00Z', {'at': '2026-11-01T10:00:00Z'})])
def test_areas_list_sends_at_only_when_given(at, expected):
    client = _Client()

    Graph(client, {'graph_time': 'graph-time'}).areas_list(at=at)

    assert client.calls == [('get', '/graph/graph-time/areas', {'params': expected})]
