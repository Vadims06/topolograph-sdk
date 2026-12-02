import pytest

from topolograph.resources.path import PathsManager, Srv6PathResult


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


SRV6_ANSWER = {
    'result': {
        'segments': [
            {'sid': 'fc00:0:3:4::', 'behavior': 5, 'kind': 'link', 'nodes': [], 'entry': 1,
             'address': 'fc00:0:3:4::', 'paths': [['R1', 'R3', 'R6']], 'cost': 20},
            {'sid': 'fc00:0:6::', 'behavior': 1, 'kind': 'node', 'nodes': [], 'entry': 2,
             'address': 'fc00:0:6::', 'paths': [['R6']], 'cost': 0},
        ],
        'cost': 20,
        'failure': {'entry': 3, 'address': 'fc00:0:9::', 'reason': 'unknown_sid',
                    'at': {'rid': '10.10.10.6', 'name': 'R6'}, 'owner': None},
    },
    'nodes': [],
    'edges': [],
}


@pytest.mark.parametrize('sid_list', [
    ['fc00:0:3:4::', 'fc00:0:6::'],
    'fc00:0:3:4:: fc00:0:6::',
])
def test_srv6_posts_the_joined_list_and_returns_the_answer(fake_client, sid_list):
    fake_client.bodies['post'] = SRV6_ANSWER

    result = PathsManager(fake_client, 'graph-time').srv6(
        'R1', sid_list, to='R6', level=2, at='2026-11-01T10:00:00Z')

    assert fake_client.calls == [
        (
            'post',
            '/graph/graph-time/srv6-path',
            {
                'params': {'at': '2026-11-01T10:00:00Z'},
                'json': {'head': 'R1', 'sid_list': 'fc00:0:3:4:: fc00:0:6::', 'to': 'R6', 'level': 2},
            },
        ),
    ]
    assert isinstance(result, Srv6PathResult)
    assert result.cost == 20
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
