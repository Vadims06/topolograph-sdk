import pytest

from topolograph.resources.path import Path, PathsManager, Srv6PathResult


def test_what_if_posts_failures_and_changed_costs_at_a_moment(fake_client):
    answer = {'result': {'connected': True}}
    fake_client.bodies['post'] = answer
    paths = PathsManager(fake_client, 'graph-time')

    result = paths.what_if(
        failed_nodes=['R1'],
        changed_costs={'R1|R2|ord:0': 20, 'R2|R3|ord:0': 30},
        at='2026-11-01T10:00:00Z',
    )

    assert result == answer
    assert fake_client.calls == [
        (
            'post',
            '/graph/graph-time/analyse/what-if',
            {
                'params': {'at': '2026-11-01T10:00:00Z'},
                'json': {
                    'failed_nodes': ['R1'],
                    'changed_costs': [
                        {'edge_key': 'R1|R2|ord:0', 'cost': 20},
                        {'edge_key': 'R2|R3|ord:0', 'cost': 30},
                    ],
                    'shared_media': False,
                },
            },
        ),
    ]


def test_what_if_requires_a_failure_or_cost_change(fake_client):
    with pytest.raises(ValueError):
        PathsManager(fake_client, 'graph-time').what_if()

    assert fake_client.calls == []


R1 = {'type': 'node', 'node_id': '10.10.10.1', 'display_name': 'R1', 'systemid': None, 'router_id': '10.10.10.1'}
R3 = {'type': 'node', 'node_id': '10.10.10.3', 'display_name': 'R3', 'systemid': None, 'router_id': '10.10.10.3'}
R6 = {'type': 'node', 'node_id': '10.10.10.6', 'display_name': 'R6', 'systemid': None, 'router_id': '10.10.10.6'}
LINK_R1_R3 = {'type': 'link', 'edge_key': 'R1|R3|ord:0', 'src': R1, 'dst': R3,
              'local_ip_address': '10.1.3.1', 'remote_ip_address': '10.1.3.3', 'cost': 10}
PATH_OBJECT = {'cost': 20, 'nodes': [R1, R3, R6], 'links': [LINK_R1_R3]}

SRV6_ANSWER = {
    'result': {
        'from': R1,
        'segments': [
            {'sid': 'fc00:0:3:4::', 'behavior': 5, 'kind': 'link', 'nodes': [R3, R6], 'entry': 1,
             'address': 'fc00:0:3:4::', 'paths': [PATH_OBJECT], 'cost': 20},
            {'sid': 'fc00:0:6::', 'behavior': 1, 'kind': 'node', 'nodes': [R6], 'entry': 2,
             'address': 'fc00:0:6::', 'paths': [], 'cost': 0},
        ],
        'cost': 20,
        'failure': {'entry': 3, 'address': 'fc00:0:9::', 'reason': 'unknown_sid',
                    'at': R6, 'owner': None},
    },
}


@pytest.mark.parametrize('sid_list', [
    ['fc00:0:3:4::', 'fc00:0:6::'],
    'fc00:0:3:4:: fc00:0:6::',
])
def test_srv6_posts_the_joined_list_and_returns_the_answer(fake_client, sid_list):
    fake_client.bodies['post'] = SRV6_ANSWER

    result = PathsManager(fake_client, 'graph-time').srv6(
        'R1', sid_list, to='R6', isis_level=2, at='2026-11-01T10:00:00Z')

    assert fake_client.calls == [
        (
            'post',
            '/graph/graph-time/srv6-path',
            {
                'params': {'at': '2026-11-01T10:00:00Z'},
                'json': {'head': 'R1', 'sid_list': 'fc00:0:3:4:: fc00:0:6::', 'to': 'R6', 'isis_level': 2},
            },
        ),
    ]
    assert isinstance(result, Srv6PathResult)
    assert result.cost == 20
    assert result.from_ == R1
    assert [segment['sid'] for segment in result.segments] == ['fc00:0:3:4::', 'fc00:0:6::']
    assert result.failure['reason'] == 'unknown_sid'
    assert result.raw == SRV6_ANSWER


def test_srv6_sends_only_head_and_list_by_default(fake_client):
    fake_client.bodies['post'] = {'result': {'segments': [], 'cost': 0, 'failure': None}}

    result = PathsManager(fake_client, 'graph-time').srv6('R1', 'fc00:0:6::')

    assert fake_client.calls == [
        ('post', '/graph/graph-time/srv6-path', {'json': {'head': 'R1', 'sid_list': 'fc00:0:6::'}}),
    ]
    assert result.failure is None


def test_path_exposes_the_answer_fields():
    answer = {'from': R1, 'to': R6, 'cost': 20, 'paths': [PATH_OBJECT],
              'links_without_backup': [LINK_R1_R3]}

    path = Path(answer)

    assert path.from_ == R1
    assert path.to == R6
    assert path.cost == 20
    assert path.paths == [PATH_OBJECT]
    assert path.links_without_backup == [LINK_R1_R3]
    assert path.overload is None


def test_path_without_a_route_is_empty():
    path = Path({'from': R1, 'to': R6, 'cost': None, 'paths': [], 'links_without_backup': []})

    assert path.cost is None
    assert path.paths == []


def test_what_if_sends_ends_as_from_and_to_and_page_params(fake_client):
    PathsManager(fake_client, 'graph-time').what_if(
        failed_edges=['R1|R2|ord:0'], src_node='R1', dst_node='0.0.0.0/0',
        change='decrease', page=2, per_page=10)

    assert fake_client.calls == [
        (
            'post',
            '/graph/graph-time/analyse/what-if',
            {
                'params': {'change': 'decrease', 'page': 2, 'per_page': 10},
                'json': {'shared_media': False, 'failed_edges': ['R1|R2|ord:0'],
                         'from': 'R1', 'to': '0.0.0.0/0'},
            },
        ),
    ]


@pytest.mark.parametrize('ends', [{'src_node': 'R1'}, {'dst_node': 'R6'}])
def test_what_if_takes_the_ends_together(fake_client, ends):
    with pytest.raises(ValueError):
        PathsManager(fake_client, 'graph-time').what_if(failed_nodes=['R2'], **ends)

    assert fake_client.calls == []


def test_node_failure_reaction_fails_the_nodes_through_what_if(fake_client):
    PathsManager(fake_client, 'graph-time').node_failure_reaction(['R2', 'R4'])

    assert fake_client.calls == [
        ('post', '/graph/graph-time/analyse/what-if',
         {'json': {'shared_media': False, 'failed_nodes': ['R2', 'R4']}}),
    ]


def test_edge_failure_reaction_fails_the_parallel_links_of_a_pair_in_both_directions(fake_client):
    fake_client.bodies['get'] = {
        'items': [{'edge_key': 'R1|R2|ord:0'}, {'edge_key': 'R1|R2|ord:1'}],
        'pagination': {'page': 1, 'per_page': 100, 'total': 2, 'total_pages': 1},
    }

    PathsManager(fake_client, 'graph-time').edge_failure_reaction([('R1', 'R2')])

    assert fake_client.calls == [
        ('get', '/graph/graph-time/edges',
         {'params': {'src_node': 'R1', 'dst_node': 'R2', 'page': 1, 'per_page': 100}}),
        ('get', '/graph/graph-time/edges',
         {'params': {'src_node': 'R2', 'dst_node': 'R1', 'page': 1, 'per_page': 100}}),
        ('post', '/graph/graph-time/analyse/what-if',
         {'json': {'shared_media': False, 'failed_edges': ['R1|R2|ord:0', 'R1|R2|ord:1']}}),
    ]


def test_edge_failure_reaction_refuses_a_pair_without_a_link(fake_client):
    fake_client.bodies['get'] = {'items': [], 'pagination': {'total_pages': 0}}

    with pytest.raises(ValueError):
        PathsManager(fake_client, 'graph-time').edge_failure_reaction([('R1', 'R9')])

    assert [call[0] for call in fake_client.calls] == ['get', 'get']


MT_ID_CALLS = [
    ('shortest', ('R1', 'R6'), 'get', '/graph/graph-time/path/R1/R6', 'params'),
    ('shortest_to_many', ('R1', ['R3', 'R6']), 'get', '/graph/graph-time/path/R1/R3,R6', 'params'),
    ('shortest_network', ('10.1.0.0/24', '10.6.0.0/24'), 'get', '/graph/graph-time/path/network', 'params'),
    ('resolve_route', ('R1', '10.6.0.0/24'), 'post', '/graph/graph-time/route-resolution/R1', 'json'),
    ('what_if', (), 'post', '/graph/graph-time/analyse/what-if', 'json'),
]


@pytest.mark.parametrize('method, args, verb, path, field', MT_ID_CALLS)
def test_path_calls_send_mt_id_only_when_given(fake_client, method, args, verb, path, field):
    fake_client.bodies[verb] = {'from': R1, 'to': R6, 'paths': []}
    paths = PathsManager(fake_client, 'graph-time')
    kwargs = {'failed_nodes': ['R1']} if method == 'what_if' else {}

    getattr(paths, method)(*args, mt_id=2, **kwargs)
    getattr(paths, method)(*args, **kwargs)

    (_, with_path, with_kwargs), (_, _, without_kwargs) = fake_client.calls
    assert with_path == path
    assert with_kwargs[field]['mt_id'] == 2
    assert 'mt_id' not in without_kwargs.get(field, {})


def test_shortest_network_sends_at(fake_client):
    fake_client.bodies['get'] = {'from': R1, 'to': R6, 'paths': []}

    PathsManager(fake_client, 'graph-time').shortest_network('10.1.0.0/24', '10.6.0.0/24', at='2026-11-01T10:00:00Z')

    assert fake_client.calls == [('get', '/graph/graph-time/path/network', {'params': {
        'src_ip_or_network': '10.1.0.0/24', 'dst_ip_or_network': '10.6.0.0/24', 'at': '2026-11-01T10:00:00Z'}})]
