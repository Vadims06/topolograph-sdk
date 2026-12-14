import pytest

from topolograph.resources.event import Event, EventsManager

NODE_1 = {'type': 'node', 'node_id': '1.1.1.1', 'display_name': 'R1', 'systemid': None, 'router_id': '1.1.1.1'}
NODE_2 = {'type': 'node', 'node_id': '2.2.2.2', 'display_name': 'R2', 'systemid': None, 'router_id': '2.2.2.2'}
LINK = {'type': 'link', 'edge_key': '1.1.1.1|2.2.2.2|ip:10.1.2.1', 'src': NODE_1, 'dst': NODE_2,
        'local_ip_address': '10.1.2.1', 'remote_ip_address': '10.1.2.2', 'cost': 10}


def test_adjacency_returns_its_page_of_events_as_event_objects(fake_client):
    fake_client.bodies['get'] = {
        'items': [
            {
                'event_name': 'srv6_locator',
                'event_object': {'type': 'network', 'prefix': '2001:db8:1::/48'},
                'event_status': 'up',
            },
            {
                'event_name': 'srv6_end_x',
                'event_object': LINK,
                'event_status': 'down',
            },
        ],
        'pagination': {'page': 2, 'per_page': 2, 'total': 4, 'total_pages': 2},
    }

    result = EventsManager(fake_client, 'graph-time').adjacency(page=2, per_page=2)

    assert all(isinstance(event, Event) for event in result['items'])
    assert [(event.event_name, event.event_status, event.event_object) for event in result['items']] == [
        ('srv6_locator', 'up', {'type': 'network', 'prefix': '2001:db8:1::/48'}),
        ('srv6_end_x', 'down', LINK),
    ]
    assert result['pagination'] == {'page': 2, 'per_page': 2, 'total': 4, 'total_pages': 2}
    assert fake_client.calls[-1] == ('get', '/events/graph-time/adjacency', {'params': {'page': 2, 'per_page': 2}})


@pytest.mark.parametrize('method, filters', [
    ('adjacency', {'node': ['R1', 'R2']}),
    ('networks', {'node': 'R1', 'prefix': '10.0.12.0/30'}),
])
def test_the_filters_reach_the_server(fake_client, method, filters):
    fake_client.bodies['get'] = {'items': [], 'pagination': {}}

    getattr(EventsManager(fake_client, 'graph-time'), method)(last_minutes=60, **filters)

    assert fake_client.calls[-1] == (
        'get', f'/events/graph-time/{method}', {'params': {'page': 1, 'per_page': 50, 'last_minutes': 60, **filters}})


def test_an_event_reads_its_level_as_isis_level_and_its_area_as_area():
    ospf_event = Event({'event_name': 'metric', 'isis_level': None, 'area': '0.0.0.0'})
    isis_event = Event({'event_name': 'metric', 'isis_level': 2, 'area': '49.0001'})

    assert [(event.isis_level, event.area) for event in (ospf_event, isis_event)] == [(None, '0.0.0.0'), (2, '49.0001')]
