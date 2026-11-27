import pytest

from topolograph.resources.path import PathsManager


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
