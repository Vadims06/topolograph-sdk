from topolograph.resources.event import Event, EventsManager


def test_adjacency_returns_srv6_events_as_event_objects(fake_client):
    fake_client.bodies['get'] = {
        'srv6_events': [
            {
                'event_name': 'srv6_locator',
                'event_object': '2001:db8:1::/48',
                'object_status': 'up',
            },
            {
                'event_name': 'srv6_end_x',
                'event_object': 'R2',
                'object_status': 'down',
            },
        ],
    }

    result = EventsManager(fake_client, 'graph-time').adjacency()

    assert len(result['srv6_events']) == 2
    assert all(isinstance(event, Event) for event in result['srv6_events'])
    assert [event.event_name for event in result['srv6_events']] == [
        'srv6_locator',
        'srv6_end_x',
    ]
    assert [event.event_object for event in result['srv6_events']] == [
        '2001:db8:1::/48',
        'R2',
    ]
