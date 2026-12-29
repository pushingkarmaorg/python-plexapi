from xml.etree.ElementTree import Element, fromstring

import pytest
from plexapi.audio import Album, Track
from plexapi.base import MediaContainer


def test_media_container_is_list():
    container = MediaContainer(None, None, Track(None, None))
    assert isinstance(container, list)
    assert len(container) == 1
    container.append(Track(None, None))
    assert len(container) == 2


def test_media_container_extend():
    container_1 = MediaContainer(None, None, Track(None, None))
    container_2 = MediaContainer(
        None, None, [Track(None, None), Track(None, None)]
    )
    container_1.size, container_2.size = 1, 2
    container_1.offset, container_2.offset = 3, 4
    container_1.totalSize = container_2.totalSize = 10
    container_1.extend(container_2)
    assert container_1.size == 1 + 2
    assert container_1.offset == min(3, 4)
    assert container_1.totalSize == 10


def test_fetch_items_with_media_container(show):
    all_episodes = show.episodes()
    some_episodes = show.episodes(maxresults=2)
    assert some_episodes.size == 2
    assert some_episodes.offset == 0
    assert some_episodes.totalSize == len(all_episodes)


def test_find_items_empty_data(plex):
    result = plex.findItems(Element(""), rtag="foo")
    assert len(result) == 0
    result = plex.findItems(Element("MediaContainer"))
    assert isinstance(result, MediaContainer)


def test_build_query_key(plex):
    key = '/test/key'
    key_with_query = f'{key}?foo=bar'
    kwargs = {'index': 1, 'type': 2}

    query_key = plex._buildQueryKey(key)
    assert query_key.startswith(key)
    assert '?includeGuids=1' in query_key

    query_key = plex._buildQueryKey(key, **kwargs)
    query_params = []
    for k, v in kwargs.items():
        query_param = f'{k}={v}'
        assert query_param in query_key
        query_params.append(query_param)

    query_key = plex._buildQueryKey(key_with_query, **kwargs)
    assert query_key.startswith(key_with_query)
    assert '&includeGuids=1' in query_key
    assert f'&{"&".join(query_params)}' in query_key


@pytest.mark.parametrize('kwargs, expected', [
    ({'title': 'Pilot', 'viewCount': 0}, False),
    ({'viewCount': 0, 'title': 'Pilot'}, False),
    ({'viewCount': 0, 'title': 'Finale'}, True),
    ({'index__gte': 1, 'index__lte': 5}, False),
    ({'index__lte': 5, 'index__gte': 1}, False),
    ({'index__gte': 5, 'index__lte': 10}, True),
    ({'viewCount__exists': False}, True),
    ({'viewCount__exists': True}, False),
    ({'index__exists': False}, False),
])
def test_check_attrs_multiple_filters(kwargs, expected):
    episode = Element('Video', title='Finale', index='10')
    assert Track(None, None)._checkAttrs(episode, **kwargs) is expected


@pytest.mark.parametrize("container_attrs", ['size="1" librarySectionID="6"', 'size="1"'])
def test_reload_keeps_library_section_id(mocker, container_attrs):
    album_xml = '<Directory ratingKey="1" key="/library/metadata/1/children" type="album" title="Layers"/>'
    server = mocker.MagicMock()
    server.query.return_value = fromstring(
        f'<MediaContainer size="1" totalSize="1" librarySectionID="6">{album_xml}</MediaContainer>'
    )
    parent = Track(server, None)
    album = parent.fetchItem("/library/sections/6/all", cls=Album)
    assert album.librarySectionID == 6

    server.query.return_value = fromstring(f"<MediaContainer {container_attrs}>{album_xml}</MediaContainer>")
    album.reload()
    assert album.librarySectionID == 6
