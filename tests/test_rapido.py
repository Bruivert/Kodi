import json
import os
import subprocess
import sys

import pytest

from resources.lib import componer, listas, lupa, rapido
from resources.lib import kodi_setup as ks

ADDON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src', 'script.papa.inicio')


def titles(n, start=1, date='2026-12-01'):
    return [{'id': i, 'title': 'T%d' % i, 'name': 'T%d' % i, 'release_date': date, 'first_air_date': date,
             'poster_path': '/p.jpg', 'vote_average': 7} for i in range(start, start + n)]


@pytest.fixture
def caja(monkeypatch):
    """Ficheros de la caja en memoria y lo que se enseña."""
    files, shown = {}, []
    monkeypatch.setattr(ks, 'read_file', lambda p: files.get(p, ''))
    monkeypatch.setattr(ks, 'write_file', lambda p, t: files.__setitem__(p, t))
    monkeypatch.setattr(ks, 'log', lambda m: None)
    monkeypatch.setattr(ks, 'setting', lambda s: {'tmdb_key': 'K', 'omdb_key': 'abc', 'pelis_url': 'https://p/c'}.get(s, ''))
    monkeypatch.setattr(ks, 'load_fila', lambda k: None)
    monkeypatch.setattr(ks, 'load_arte', lambda: {})

    def read(path, default=None):
        return json.loads(files[path]) if path in files else default
    monkeypatch.setattr(rapido, 'read_json', read)
    monkeypatch.setattr(componer, 'read_json', read)
    monkeypatch.setattr(componer.telegram, 'newest', lambda *a, **k: [])
    monkeypatch.setattr(rapido, 'setting', lambda s: 'K')
    monkeypatch.setattr(rapido, 'show', lambda h, items: shown.append([i['label'] for i in items]))
    return files, shown


def test_the_fast_path_loads_nothing_heavy():
    # Medido en la caja: red 0,37 s, hilos 0,2 s, Telegram 0,08 s… en cada fila y cada letra de la búsqueda.
    code = ('import sys; sys.path.insert(0, %r); from resources.lib import rapido, lupa, listas; '
            'print([m for m in ("requests", "concurrent.futures", "sqlite3", "http.server", '
            '"resources.lib.kodi_setup", "resources.lib.acciones") if m in sys.modules])' % ADDON)
    # Los dobles de Kodi de los tests cargan urllib.request por su cuenta: esa se mira en el texto.
    assert subprocess.check_output([sys.executable, '-c', code]).decode().strip() == '[]'
    with open(os.path.join(ADDON, 'resources', 'lib', 'rapido.py'), encoding='utf-8') as f:
        assert 'import urllib.request' not in f.read()


def test_row_is_composed_from_every_source_and_shown_with_ver_mas(caja):
    files, shown = caja
    files[componer.RED] = json.dumps({'estrenos': lupa.to_items('peliculas', titles(50), limit=50)})
    componer.compose('peliculas.estrenos')  # sin Balandro ni Telegram: TMDb basta
    assert rapido.fila(1, 'peliculas.estrenos')
    assert len(shown[0]) == listas.ROW + 1 and shown[0][-1] == 'Ver más…'
    assert rapido.fila(1, 'peliculas.estrenos', solo=True) and 'Ver más…' not in shown[1]


def test_row_not_composed_yet_or_odd_key_goes_to_the_slow_path(caja):
    assert rapido.fila(1, 'peliculas.estrenos') is False and rapido.fila(1, '../secreto') is False


def test_ver_mas_of_tmdb_goes_page_by_page(caja, monkeypatch):
    asked = []

    def get(urls):
        asked.extend(urls)
        return [{'results': titles(20, 1 + 20 * n), 'total_pages': 3} for n in range(len(urls))]
    monkeypatch.setattr(rapido, 'http_all', get)
    rapido.mas(1, 'peliculas.estrenos', 1)
    rapido.mas(1, 'peliculas.estrenos', 2)
    assert len(caja[1][0]) == 41 and caja[1][0][-1] == 'Ver más…' and caja[1][1][-1] != 'Ver más…'
    assert ['page=%d&' % n in u for n, u in zip((1, 2, 3, 4), asked)] == [True] * 4


def test_search_asks_films_and_shows_and_falls_back_when_tmdb_fails(caja, monkeypatch):
    monkeypatch.setattr(rapido, 'log', lambda m: None)
    monkeypatch.setattr(rapido, 'http_all', lambda urls: [{'results': titles(2)}, {'results': titles(1, 9)}])
    assert rapido.buscar(1, 'todo', 'bat') and caja[1] == [['T1', 'T2', 'T9']]
    monkeypatch.setattr(rapido, 'http_all', lambda urls: [None, None])
    assert rapido.buscar(1, 'todo', 'bat') is False


def test_net_failure_keeps_what_there_was_and_retries_soon(caja, monkeypatch):
    files, _ = caja
    good = lupa.to_items('peliculas', titles(3))
    files[componer.RED] = json.dumps({'estrenos': good, 'nuevas': good, 'top': good, 'pelis': good, 'siguiente': 0})
    monkeypatch.setattr(ks, 'fetch_text', lambda url: '')
    assert componer.refresh_net() == 'pelis 3, estrenos 3, nuevas 3, top 3'


def test_imdb_ratings_fill_the_row_and_the_daily_limit_is_not_a_rating(caja, monkeypatch):
    files, _ = caja
    files[componer.RED] = json.dumps({'top': lupa.to_items('peliculas', titles(3))})

    def fetch(url):
        if 'external_ids' in url:
            return json.dumps({'imdb_id': 'tt' + url.split('/movie/')[1].split('/')[0]})
        return json.dumps({'tt1': {'imdbRating': '7.4'}, 'tt2': {'imdbRating': '6.1'},
                           'tt3': {'Response': 'False', 'Error': 'Request limit reached!'}}[
            url.split('i=')[1].split('&')[0]])
    monkeypatch.setattr(ks, 'fetch_text', fetch)
    assert componer.rate() == '2 notas de IMDb'
    assert [i['label'] for i in json.loads(files[componer.LISTAS + 'peliculas.top.json'])['items']] == ['T1']
    assert '3' not in json.loads(files[componer.NOTAS])


def test_home_is_repainted_once_and_only_when_a_row_changed(caja, monkeypatch):
    # 1/1/2027: el Inicio seguía con «Error al descargar eventos» aunque la fila ya tenía los 134 del día.
    files, _ = caja
    ran = []
    monkeypatch.setattr(componer.xbmc, 'getCondVisibility', lambda c: True)
    monkeypatch.setattr(componer.xbmc, 'executebuiltin', ran.append)
    componer.changed.clear()
    files[componer.RED] = json.dumps({'estrenos': lupa.to_items('peliculas', titles(3))})
    componer.compose('peliculas.estrenos')
    assert componer.can_repaint()
    componer.repaint()
    componer.compose('peliculas.estrenos')  # igual que estaba
    assert ran == ['UpdateLibrary(video,special://skin/papa)'] and not componer.can_repaint()
