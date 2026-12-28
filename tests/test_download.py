import os
from xml.etree import ElementTree

from plexapi.video import Movie


def test_download_Movie(monkeydownload, tmpdir, movie):
    filepaths = movie.download(savepath=str(tmpdir))
    assert len(filepaths) == 1
    with_resolution = movie.download(
        savepath=str(tmpdir), keep_original_filename=True, videoResolution="500x300"
    )
    assert len(with_resolution) == 1
    filename = os.path.basename(movie.media[0].parts[0].file)
    assert filename in with_resolution[0]


def test_download_Show(monkeydownload, tmpdir, show):
    total = len(show.episodes())
    filepaths = show.download(savepath=str(tmpdir))
    assert len(filepaths) == total
    subfolders = show.download(savepath=str(tmpdir), subfolders=True)
    assert len(subfolders) == total


def test_download_Season(monkeydownload, tmpdir, show):
    season = show.season(1)
    total = len(season.episodes())
    filepaths = season.download(savepath=str(tmpdir))
    assert len(filepaths) == total


def test_download_Episode(monkeydownload, tmpdir, episode):
    filepaths = episode.download(savepath=str(tmpdir))
    assert len(filepaths) == 1
    with_resolution = episode.download(savepath=str(tmpdir), videoResolution="500x300")
    assert len(with_resolution) == 1


def _mocked_movie(mocker, tmpdir, *versions):
    """ Build a movie with the given part files per version, mocking utils.download. """
    medias = ""
    for media_id, files in enumerate(versions, start=10):
        parts = "".join(
            f'<Part id="{media_id}{n}" key="/library/parts/{media_id}{n}/file.mp4" '
            f'file="{file}" container="mp4"/>'
            for n, file in enumerate(files)
        )
        medias += f'<Media id="{media_id}" container="mp4">{parts}</Media>'
    xml = (
        '<Video ratingKey="1" key="/library/metadata/1" type="movie" title="Heat" year="1995">'
        f"{medias}</Video>"
    )
    server = mocker.MagicMock()
    server.url = lambda path: f"http://plex.test{path}"
    movie = Movie(server, ElementTree.fromstring(xml), "/library/metadata/1")
    saved = []
    mocker.patch(
        "plexapi.utils.download",
        side_effect=lambda url, token, filename=None, **kwargs: saved.append(filename) or filename,
    )
    return movie, saved


def _download_filenames(mocker, tmpdir, *versions):
    movie, saved = _mocked_movie(mocker, tmpdir, *versions)
    movie.download(savepath=str(tmpdir))
    return saved


def test_download_single_part_filename(mocker, tmpdir):
    assert _download_filenames(mocker, tmpdir, ["/m/Heat.mp4"]) == ["Heat (1995).mp4"]


def test_download_versions_filenames(mocker, tmpdir):
    saved = _download_filenames(mocker, tmpdir, ["/m/Heat.1080p.mp4"], ["/m/Heat.720p.mp4"])
    assert saved == ["Heat (1995) - 1.mp4", "Heat (1995) - 2.mp4"]


def test_download_split_parts_filenames(mocker, tmpdir):
    saved = _download_filenames(mocker, tmpdir, ["/m/Heat.cd1.mp4", "/m/Heat.cd2.mp4"])
    assert saved == ["Heat (1995) - pt1.mp4", "Heat (1995) - pt2.mp4"]


def test_download_versions_with_split_parts_filenames(mocker, tmpdir):
    saved = _download_filenames(
        mocker, tmpdir, ["/m/Heat.1080p.cd1.mp4", "/m/Heat.1080p.cd2.mp4"], ["/m/Heat.720p.mp4"]
    )
    assert saved == ["Heat (1995) - 1 - pt1.mp4", "Heat (1995) - 1 - pt2.mp4", "Heat (1995) - 2.mp4"]


def test_download_media_all_versions_filenames(mocker, tmpdir):
    movie, saved = _mocked_movie(
        mocker, tmpdir, ["/m/Heat.1080p.cd1.mp4", "/m/Heat.1080p.cd2.mp4"], ["/m/Heat.720p.mp4"]
    )
    filepaths = movie.media[0].download(savepath=str(tmpdir))
    assert saved == ["Heat (1995) - 1 - pt1.mp4", "Heat (1995) - 1 - pt2.mp4"]
    assert filepaths == saved


def test_download_media_part_single_part(mocker, tmpdir):
    # A single part has no -ptX suffix
    movie, saved = _mocked_movie(mocker, tmpdir, ["/m/Heat.1080p.mp4"], ["/m/Heat.720p.mp4"])
    filepath = movie.media[1].parts[0].download(savepath=str(tmpdir))
    assert saved == ["Heat (1995) - 2.mp4"]
    assert filepath == saved[0]


def test_download_media_part_split_parts(mocker, tmpdir):
    movie, saved = _mocked_movie(mocker, tmpdir, ["/m/Heat.cd1.mp4", "/m/Heat.cd2.mp4"])
    filepath = movie.media[0].parts[1].download(savepath=str(tmpdir))
    assert saved == ["Heat (1995) - pt2.mp4"]
    assert filepath == saved[0]


def test_download_transcode_after_reload(mocker, tmpdir):
    # No year, so the movie reloads itself while the filename is built
    xml = (
        '<MediaContainer><Video ratingKey="1" key="/library/metadata/1" type="movie" title="Heat">'
        '<Media id="10" container="mp4">'
        '<Part id="100" key="/library/parts/100/file.mp4" file="/m/Heat.cd1.mp4" container="mp4"/>'
        '<Part id="101" key="/library/parts/101/file.mp4" file="/m/Heat.cd2.mp4" container="mp4"/>'
        "</Media></Video></MediaContainer>"
    )
    server = mocker.MagicMock()
    server.query.return_value = ElementTree.fromstring(xml)
    movie = Movie(server, ElementTree.fromstring(xml)[0], "/library/sections/1/all")
    streamurl = mocker.patch.object(Movie, "getStreamURL", return_value="http://plex.test/transcode")
    mocker.patch("plexapi.utils.download", return_value="saved")
    movie.download(savepath=str(tmpdir), videoResolution="800x600")
    indexes = [(call.kwargs["mediaIndex"], call.kwargs["partIndex"]) for call in streamurl.call_args_list]
    assert indexes == [(0, 0), (0, 1)]
