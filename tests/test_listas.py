import datetime
from urllib.parse import parse_qs, urlparse

from resources.lib import listas as ls
from resources.lib import lupa

HOY = datetime.date(2027, 1, 1)


def peli(tmdb, date, title='T'):
    return lupa.to_items('peliculas', [{'id': tmdb, 'title': title, 'release_date': date, 'poster_path': '/p.jpg',
                                        'vote_average': 6.5}])[0]


def query(key, page=1):
    return {k: v[0] for k, v in parse_qs(urlparse(ls.discover_url(key, page, 'K', HOY)).query).items()}


def test_estrenos_are_what_came_out_at_home_in_spain_in_a_year():
    q = query('peliculas.estrenos', 3)
    assert q['region'] == 'ES' and q['with_release_type'] == '4|5|6' and q['page'] == '3'
    assert (q['release_date.gte'], q['release_date.lte']) == ('2026-01-01', '2027-01-01')


def test_top_looks_three_years_back_and_genres_by_id():
    assert query('peliculas.top')['release_date.gte'] == '2024-01-01'
    assert query('series.genero80')['with_genres'] == '80' and '/tv?' in ls.discover_url('series.genero80', 1, 'K', HOY)
    assert ls.discover_url('peliculas.otra', 1, 'K', HOY) == ''
    assert ls.years_ago(datetime.date(2028, 2, 29), 3) == datetime.date(2025, 2, 28)


def test_recent_keeps_last_year_in_january():
    # Con «solo las de este año», el 1 de enero la fila se quedaba casi vacía.
    items = [peli(1, '2026-12-20'), peli(2, '2025-11-01'), peli(3, '2026-01-01'), peli(4, '2027-01-01'), peli(5, '')]
    assert [ls.tmdb_of(i) for i in ls.recent(items, HOY)] == ['1', '3', '4']  # la 3: Telegram solo sabe el año


def test_add_new_never_repeats_a_title():
    assert [ls.tmdb_of(i) for i in ls.add_new([peli(1, '')], [peli(1, ''), peli(2, ''), peli(2, '')])] == ['1', '2']


def test_top_uses_the_imdb_rating_newest_first():
    items = [peli(1, '2025-01-01'), peli(2, '2026-05-01'), peli(3, '2026-06-01'), peli(4, '2026-07-01')]
    top = ls.top_items(items, {'1': {'nota': 7.0}, '2': {'nota': 8.1}, '3': {'nota': 6.9}})
    assert [(ls.tmdb_of(i), i['info']['rating']) for i in top] == [('2', 8.1), ('1', 7.0)]
    assert items[1]['info']['rating'] == 6.5  # sin tocar la original


def test_ratings_are_asked_again_sooner_when_there_was_none():
    items = [peli(n, '') for n in (1, 2, 3)]
    day = 86400
    notas = {'1': {'nota': 7.5, 'time': 0}, '2': {'nota': None, 'time': 0}}
    assert ls.to_rate(items, notas, 4 * day, 10) == ['2', '3'] and ls.to_rate(items, notas, 15 * day, 2) == ['1', '2']
    assert ls.imdb_rating({'imdbRating': '7.3'}) == 7.3
    assert ls.imdb_rating({'imdbRating': 'N/A'}) is None and ls.imdb_rating(None) is None


def test_pages_and_more_item():
    assert ls.page_of(list(range(85)), 1) == (list(range(40)), True)
    assert ls.page_of(list(range(85)), 3) == (list(range(80, 85)), False)
    more = ls.more_item('peliculas.estrenos', 2)
    assert more['folder'] and parse_qs(urlparse(more['path']).query) == {'mas': ['peliculas.estrenos'], 'pagina': ['2']}


def test_titles_of_the_screens():
    assert ls.title('peliculas.top') == 'Novedades con nota 7 o más' and ls.title('series.genero80') == 'Crimen'
    assert set(ls.NOMBRES) == set(ls.MAS)


def test_pelis_catalogue_ids():
    assert ls.pelis_ids([{'id': 'tmdb:12'}, {'id': 'tt3'}, {}]) == ['12'] and ls.pelis_ids(None) == []
