# -*- coding: utf-8 -*-
"""Lo que la skin pide sin parar, con el mínimo de carga: las filas ya montadas por el servicio (componer.py), la
búsqueda, los favoritos y «Ver más». Aquí no se importa nada pesado arriba (urllib.request, requests, hilos, sqlite…):
en la caja cada módulo cuenta (plugin.py)."""
import datetime
import json
from urllib.parse import parse_qs, urlencode

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from resources.lib import listas

ADDON_ID = 'script.papa.inicio'
PROFILE = 'special://profile/addon_data/%s/' % ADDON_ID
LISTAS = PROFILE + 'listas/'  # filas ya montadas (componer.py): <fila>.json y <fila>.todo.json
TELEGRAM = PROFILE + 'telegram.db'
FAVOURITES = 'special://profile/favourites.xml'
CACHE = PROFILE + 'favoritos_tmdb.json'
BASE = 'plugin://%s/' % ADDON_ID


def log(msg):
    xbmc.log('[%s] %s' % (ADDON_ID, msg), xbmc.LOGINFO)


def setting(sid):
    return xbmcaddon.Addon(ADDON_ID).getSetting(sid)


def read_json(path, default=None):
    if not xbmcvfs.exists(path):
        return default
    f = xbmcvfs.File(path)
    try:
        return json.loads(f.read() or 'null') or default
    except ValueError:
        return default
    finally:
        f.close()


def http_get(url):
    """JSON de una dirección con la descarga de Kodi: no hay que cargar la red de Python (0,37 s) y reutiliza la
    conexión. Pasa por un fichero temporal porque xbmcvfs.File no lee respuestas sin tamaño declarado (TMDb)."""
    import threading
    tmp = 'special://temp/papa-%d-%d.json' % (id(url), threading.get_ident())
    try:
        if not xbmcvfs.copy(url + '|connection-timeout=6', tmp):
            raise IOError('sin respuesta')
        data = read_json(tmp)
    finally:
        xbmcvfs.delete(tmp)
    if data is None:
        raise IOError('respuesta vacía')
    return data


def http_all(urls):
    """Varias a la vez; None en las que fallan."""
    import threading
    out = [None] * len(urls)

    def get(n):
        try:
            out[n] = http_get(urls[n])
        except Exception as exc:
            log('TMDb: %s' % type(exc).__name__)
    threads = [threading.Thread(target=get, args=(n,)) for n in range(1, len(urls))]
    for t in threads:
        t.start()
    if urls:
        get(0)
    for t in threads:
        t.join()
    return out


# Clave de filas.to_item()['info'] → método de InfoTagVideo (setInfo está obsoleto en Kodi 21).
SETTERS = {'title': ('setTitle', str), 'year': ('setYear', int), 'plot': ('setPlot', str),
           'rating': ('setRating', float), 'votes': ('setVotes', int), 'genre': ('setGenres', list),
           'duration': ('setDuration', int), 'mpaa': ('setMpaa', str), 'premiered': ('setPremiered', str),
           'studio': ('setStudios', list), 'country': ('setCountries', list), 'tagline': ('setTagLine', str),
           'originaltitle': ('setOriginalTitle', str), 'imdbnumber': ('setIMDBNumber', str),
           'tvshowtitle': ('setTvShowTitle', str), 'season': ('setSeason', int), 'episode': ('setEpisode', int),
           'trailer': ('setTrailer', str), 'director': ('setDirectors', list), 'mediatype': ('setMediaType', str)}


def _as(kind, value):
    if kind is list:
        return list(value) if isinstance(value, (list, tuple)) else [str(value)]
    try:
        return kind(value)
    except (TypeError, ValueError):
        return None


def list_item(item):
    li = xbmcgui.ListItem(item['label'], offscreen=True)
    li.setArt(item['art'])
    tag = li.getVideoInfoTag()
    for key, value in item['info'].items():
        name, kind = SETTERS.get(key, (None, None))
        value = _as(kind, value) if name else None
        if value is not None:
            getattr(tag, name)(value)
    if item['uniqueids']:
        default = 'tmdb' if 'tmdb' in item['uniqueids'] else next(iter(item['uniqueids']))
        tag.setUniqueIDs(item['uniqueids'], default)
    for name, value in item['properties'].items():
        li.setProperty(name, str(value))
    return li


def content(items):
    kinds = {i['info'].get('mediatype') for i in items if i['uniqueids']}
    return {('movie',): 'movies', ('tvshow',): 'tvshows'}.get(tuple(kinds), 'videos')


def show(handle, items):
    xbmcplugin.addDirectoryItems(handle, [(i['path'], list_item(i), i['folder']) for i in items], len(items))
    xbmcplugin.setContent(handle, content(items))
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)


def fila(handle, key, solo=False):
    """Una fila ya montada. False si el servicio aún no la ha montado (acciones.listar_fila). solo: sin «Ver más»
    (el destacado de la skin)."""
    if not key.replace('.', '').isalnum():  # nada de "../" desde la dirección
        return False
    row = read_json(LISTAS + key + '.json')
    if not row:
        return False
    show(handle, row['items'] + ([listas.more_item(key)] if row.get('mas') and not solo else []))
    return True


def buscar(handle, kind, text):
    """La lupa en TMDb, películas y series a la vez. False si falla (el catálogo de Palantir, acciones.py)."""
    import time
    from resources.lib import lupa
    start = time.time()
    key, items = setting('tmdb_key'), []
    if not key:
        return False
    if len(text.strip()) >= lupa.MIN_CHARS:
        kinds = lupa.kinds(kind)
        for k, answer in zip(kinds, http_all([lupa.search_url(k, text, key) for k in kinds])):
            if answer is None:
                return False
            items += lupa.to_items(k, answer.get('results'))
    show(handle, items)
    log('buscar %s %r: %d en %.2fs' % (kind, text, len(items), time.time() - start))
    return True


def mas(handle, key, page):
    """«Ver más» de una fila, o un género, por páginas de listas.PAGE."""
    from resources.lib import lupa
    kind, source, page = listas.kind_of(key), listas.MAS.get(key, 'tmdb'), max(page, 1)
    if source == 'copia':
        items, more = listas.page_of((read_json(LISTAS + key + '.todo.json') or {}).get('items') or [], page)
    elif source == 'telegram':
        from resources.lib import telegram
        path = xbmcvfs.translatePath(TELEGRAM)
        found = telegram.newest(path, kind, limit=listas.PAGE + 1, offset=(page - 1) * listas.PAGE)
        items, more = lupa.to_items(kind, found[:listas.PAGE], limit=listas.PAGE), len(found) > listas.PAGE
    else:
        api_key, today = setting('tmdb_key'), datetime.date.today()
        pages = listas.PAGE // listas.TMDB_PAGE
        first = (page - 1) * pages + 1
        urls = [listas.discover_url(key, p, api_key, today) for p in range(first, first + pages)] if api_key else []
        answers = [a for a in http_all([u for u in urls if u]) if a]
        items = []
        for a in answers:
            items = listas.add_new(items, lupa.to_items(kind, a.get('results')))
        more = bool(answers) and answers[-1].get('total_pages', 0) >= first + pages
        if not answers:
            xbmcgui.Dialog().notification('Kodi de Papá', 'TMDb no responde: prueba en un momento')
    xbmcplugin.setPluginCategory(handle, listas.title(key))
    show(handle, items + ([listas.more_item(key, page + 1)] if more else []))


def _fav_item(fav, info):
    li = xbmcgui.ListItem(fav['name'], offscreen=True)
    art = {'thumb': fav['thumb'], 'icon': fav['thumb'], 'poster': fav['thumb']}
    tag = li.getVideoInfoTag()
    if info:
        # Con el tipo y el id de TMDb, la skin y TMDb Helper lo tratan como las películas de Palantir (fondo, logo…).
        art['fanart'] = info['fanart']
        art['poster'] = fav['thumb'] or info['poster']
        tag.setMediaType('movie' if info['kind'] == 'movie' else 'tvshow')
        tag.setTitle(info['title'])
        if info['year']:
            tag.setYear(int(info['year']))
        tag.setPlot(info['plot'])
        tag.setUniqueIDs({'tmdb': str(info['tmdb_id'])}, 'tmdb')
        li.setProperty('tmdb_id', str(info['tmdb_id']))
    li.setArt(art)
    return li


def favoritos(handle):
    from resources.lib import favoritos as fv
    cache = read_json(CACHE, {})
    before = dict(cache)
    api_key = setting('tmdb_key')
    f = xbmcvfs.File(FAVOURITES)
    try:
        text = f.read()
    finally:
        f.close()
    for fav in fv.parse(text):
        li = _fav_item(fav, fv.lookup(fav, api_key, http_get, cache))
        kind, path = fv.target(fav['action'])
        if kind == 'play':
            li.setProperty('IsPlayable', 'true')  # lo mismo que PlayMedia(ruta)
        elif kind == 'builtin':
            path = BASE + '?' + urlencode({'run': path})
        xbmcplugin.addDirectoryItem(handle, path, li, isFolder=kind == 'folder')
    xbmcplugin.setContent(handle, 'videos')
    xbmcplugin.endOfDirectory(handle, cacheToDisc=False)
    if cache != before:
        from resources.lib import kodi_setup as ks
        ks.write_file(CACHE, json.dumps(cache, ensure_ascii=False))


def main(argv):
    """True si lo ha atendido; False si es cosa de acciones.py."""
    handle = int(argv[1]) if len(argv) > 1 and argv[1].lstrip('-').isdigit() else -1
    p = {k: v[0] for k, v in parse_qs((argv[2] if len(argv) > 2 else '').lstrip('?')).items()}
    if p.get('fila'):
        return fila(handle, p['fila'], bool(p.get('solo')))
    if p.get('mas'):
        mas(handle, p['mas'], int(p['pagina']) if p.get('pagina', '').isdigit() else 1)
        return True
    if p.get('buscar'):
        return buscar(handle, p['buscar'], p.get('q', ''))
    if p.get('lista') == 'favoritos':
        favoritos(handle)
        return True
    return False
