# -*- coding: utf-8 -*-
"""Lo que enseñan las filas de Películas y Series, y su «Ver más» (1/1/2027).

Hasta la 1.0.25 las filas salían solo de dos webs (por Balandro) y de lo último del grupo de Telegram: cuando una web
cambió de dirección y la otra falló, se quedaron en 20 títulos. Ahora cada fila junta varias fuentes y ninguna es
imprescindible: las webs de Balandro, Telegram, los catálogos de PeLiS y TMDb (lo estrenado en España en digital, que es
lo que ya se puede ver en casa). Puro y ligero: lo carga rapido.py en cada fila.
"""
import datetime
from urllib.parse import urlencode

PAPA = 'plugin://script.papa.inicio/?'
TMDB = 'https://api.themoviedb.org/3/'
ROW = 30  # títulos por fila; el resto, en «Ver más»
PAGE = 40  # títulos por página de «Ver más» (2 páginas de TMDb)
TMDB_PAGE = 20
RECENT_DAYS = 365
TOP_YEARS = 3
TOP_RATING = 7.0  # nota de IMDb
DIGITAL = '4|5|6'  # tipos de estreno de TMDb: digital, físico y televisión

# fila → de dónde sale su «Ver más»: 'tmdb' (consulta por páginas), 'telegram' (todo el grupo) o 'copia' (lista entera
# ya preparada por el servicio).
MAS = {'peliculas.estrenos': 'tmdb', 'peliculas.recientes': 'telegram', 'peliculas.pelis': 'copia',
       'peliculas.top': 'copia', 'series.novedades': 'telegram', 'series.nuevas': 'tmdb'}
GENEROS = {
    'peliculas': [(28, 'Acción'), (12, 'Aventura'), (16, 'Animación'), (35, 'Comedia'), (80, 'Crimen'),
                  (99, 'Documental'), (18, 'Drama'), (10751, 'Familia'), (14, 'Fantasía'), (36, 'Historia'),
                  (27, 'Terror'), (10402, 'Música'), (9648, 'Misterio'), (10749, 'Romance'),
                  (878, 'Ciencia ficción'), (53, 'Suspense'), (10752, 'Bélica'), (37, 'Western')],
    'series': [(10759, 'Acción y aventura'), (16, 'Animación'), (35, 'Comedia'), (80, 'Crimen'), (99, 'Documental'),
               (18, 'Drama'), (10751, 'Familia'), (10762, 'Infantil'), (9648, 'Misterio'),
               (10765, 'Ciencia ficción y fantasía'), (10768, 'Bélica y política'), (37, 'Western')],
}
NOMBRES = {'peliculas.estrenos': 'Estrenos', 'peliculas.recientes': 'Recién añadidas',
           'peliculas.pelis': 'Estrenos de PeLiS', 'peliculas.top': 'Novedades con nota 7 o más',
           'series.novedades': 'Nuevos episodios', 'series.nuevas': 'Nuevas series'}
ICONO_MAS = 'special://skin/extras/icons/circle-plus.png'


def kind_of(key):
    """'peliculas' o 'series' de «peliculas.estrenos» o «peliculas.genero28»."""
    return key.split('.', 1)[0]


def mas_url(key, page=1):
    return PAPA + urlencode([('mas', key), ('pagina', page)])


def title(key):
    """El título de la pantalla de «Ver más» o de un género."""
    kind, name = key.split('.', 1)
    genres = {'genero%d' % gid: text for gid, text in GENEROS.get(kind, [])}
    return NOMBRES.get(key) or genres.get(name) or 'Kodi de Papá'


def more_item(key, page=1):
    return {'label': 'Ver más…', 'path': mas_url(key, page), 'folder': True, 'info': {'title': 'Ver más…'},
            'art': {'icon': ICONO_MAS, 'thumb': ICONO_MAS, 'poster': ICONO_MAS}, 'uniqueids': {}, 'properties': {}}


def genre_row(kind):
    return [{'label': name, 'path': mas_url('%s.genero%d' % (kind, gid)), 'folder': True, 'info': {'title': name},
             'art': {'icon': 'special://skin/extras/icons/genre.png'}, 'uniqueids': {}, 'properties': {}}
            for gid, name in GENEROS[kind]]


def years_ago(today, years):
    try:
        return today.replace(year=today.year - years)
    except ValueError:  # 29 de febrero
        return today.replace(year=today.year - years, day=28)


def discover_url(key, page, api_key, today):
    """La consulta de TMDb de una lista, o '' si no sale de TMDb. today: datetime.date."""
    kind, name = key.split('.', 1)
    query = [('api_key', api_key), ('language', 'es-ES'), ('page', page), ('include_adult', 'false')]
    since = (today - datetime.timedelta(days=RECENT_DAYS)).isoformat()
    spain = [('region', 'ES'), ('with_release_type', DIGITAL), ('release_date.lte', today.isoformat())]
    watch = [('watch_region', 'ES'), ('with_watch_monetization_types', 'flatrate|free|ads')]
    popular = [('sort_by', 'popularity.desc')]
    if key == 'peliculas.estrenos':
        query += spain + [('release_date.gte', since)] + popular
    elif key == 'peliculas.top':
        # Candidatas: la nota buena es la de IMDb (top_items). La de TMDb suele ir ±0,7, así que aquí se pide menos.
        query += spain + [('release_date.gte', years_ago(today, TOP_YEARS).isoformat()), ('vote_average.gte', 6.3),
                          ('vote_count.gte', 100), ('sort_by', 'primary_release_date.desc')]
    elif key == 'series.nuevas':
        query += watch + [('first_air_date.gte', since), ('first_air_date.lte', today.isoformat()),
                          ('without_genres', '10763,10764,10767')] + popular  # sin noticias, realities ni tertulias
    elif name.startswith('genero') and name[6:].isdigit():
        query += [('with_genres', name[6:]), ('vote_count.gte', 50)] + (spain if kind == 'peliculas' else watch) + popular
    else:
        return ''
    return TMDB + 'discover/%s?%s' % ('movie' if kind == 'peliculas' else 'tv', urlencode(query))


def tmdb_of(item):
    return str((item.get('uniqueids') or {}).get('tmdb') or '')


def add_new(row, extra):
    """row y detrás lo de extra que no esté ya (por su id de TMDb)."""
    seen = {tmdb_of(i) for i in row if tmdb_of(i)}
    out = list(row)
    for item in extra:
        if tmdb_of(item) and tmdb_of(item) not in seen:
            seen.add(tmdb_of(item))
            out.append(item)
    return out


def released(item):
    """Fecha de estreno de un elemento, o None. Telegram solo sabe el año (lo da como 1 de enero): se toma a mitad de
    año, para que lo de finales del año pasado no desaparezca de «Estrenos» al empezar enero."""
    info = item.get('info') or {}
    text = str(info.get('premiered') or info.get('year') or '')
    if len(text) == 4 or text.endswith('-01-01'):
        text = text[:4] + '-07-01'
    try:
        return datetime.date(int(text[:4]), int(text[5:7]), int(text[8:10]))
    except ValueError:
        return None


def recent(items, today):
    """Los estrenados en los últimos 12 meses. Lo que dice solo un año en curso también vale."""
    since = today - datetime.timedelta(days=RECENT_DAYS)
    return [i for i in items if released(i) and (released(i) >= since or released(i).year == today.year)]


def page_of(items, page):
    """(los de esa página, si hay más)."""
    start = (max(page, 1) - 1) * PAGE
    return items[start:start + PAGE], len(items) > start + PAGE


def pelis_ids(metas):
    """Los ids de TMDb de un catálogo de PeLiS («tmdb:1457866»), en su orden."""
    ids = [str(m.get('id') or '') for m in metas or []]
    return [i[5:] for i in ids if i.startswith('tmdb:') and i[5:].isdigit()]


def top_items(items, ratings):
    """Las de TOP_RATING o más en IMDb, de la más reciente a la más antigua y con esa nota. ratings: {tmdb: {'nota'}}."""
    out = []
    for item in items:
        nota = (ratings.get(tmdb_of(item)) or {}).get('nota')
        if nota is not None and nota >= TOP_RATING:
            out.append(dict(item, info=dict(item['info'], rating=nota)))
    return sorted(out, key=lambda i: str(i['info'].get('premiered') or ''), reverse=True)


RATED_AGE = 14 * 86400  # s: la nota de IMDb se vuelve a mirar cada dos semanas
UNRATED_AGE = 3 * 86400  # s: y cada tres días si aún no tenía


def to_rate(items, ratings, now, limit):
    """Los ids de las candidatas cuya nota de IMDb falta o es vieja, las más recientes primero."""
    def due(tmdb):
        got = ratings.get(tmdb)
        return not got or now - got.get('time', 0) >= (RATED_AGE if got.get('nota') is not None else UNRATED_AGE)
    return [t for t in (tmdb_of(i) for i in items) if t and due(t)][:limit]


def imdb_rating(answer):
    """La nota de IMDb de una respuesta de OMDb, o None si no la tiene."""
    try:
        return float((answer or {}).get('imdbRating'))
    except (TypeError, ValueError):
        return None
