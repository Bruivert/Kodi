# -*- coding: utf-8 -*-
"""Monta las filas del menú desde el servicio (listas/<fila>.json), para que rapido.py solo tenga que enseñarlas.

Junta lo que haya de cada fuente (listas.py): si una falla, la fila sale con las demás. Lo de la red (PeLiS, TMDb, OMDb)
se guarda en listas/red.json y se renueva cada NET_AGE; si falla, se queda lo anterior."""
import datetime
import json
import time
from concurrent.futures import ThreadPoolExecutor

import xbmc
import xbmcvfs

from resources.lib import arte_deportes, balandro, calidad, fichas, filas, listas, lupa, pegar, telegram
from resources.lib import kodi_setup as ks
from resources.lib.rapido import LISTAS, read_json

RED = LISTAS + 'red.json'
NOTAS = LISTAS + 'notas.json'  # {tmdb: {'nota', 'time'}}: nota de IMDb de las candidatas a «Novedades con nota»
NET_AGE = 6 * 3600
REPAINT = 900  # s entre recargas del Inicio, y solo sin nadie al mando ni nada sonando
REPAINT_WHEN = 'System.IdleTime(60) + !Player.HasMedia'
NET_RETRY = 900  # s: si algo falló
TOP_PAGES = 30  # páginas de candidatas (20 cada una); el 1/1/2027 eran 399 títulos
RATE_BATCH = 20  # notas por vuelta
RATE_PER_DAY = 700  # la clave gratuita de OMDb da 1.000 al día y TMDb Helper también la usa
FILAS = ['peliculas.estrenos', 'peliculas.recientes', 'peliculas.pelis', 'peliculas.top', 'peliculas.generos',
         'series.novedades', 'series.nuevas', 'series.generos']


changed = set()  # filas cambiadas que la pantalla de Inicio aún no ha vuelto a pedir


def can_repaint():
    return bool(changed) and xbmc.getCondVisibility(REPAINT_WHEN)


def repaint():
    """Kodi no vuelve a pedir las filas del Inicio mientras no se cierre: se quedaban los partidos (o el error) del
    arranque. El fin de un escaneo de biblioteca, aunque sea de una carpeta que no existe, hace que las recargue."""
    changed.clear()
    xbmc.executebuiltin('UpdateLibrary(video,special://skin/papa)')


def _json(url):
    try:
        return json.loads(ks.fetch_text(url) or 'null')
    except ValueError:
        return None


def _raw(key):
    """Las fichas de la copia de una fila (filas.Refresher), solo las de 1080p o más si son de Balandro."""
    cached = ks.load_fila(key) or {}
    items = cached.get('items') or []
    if key not in balandro.FILAS or not (cached.get('path') or '').startswith(balandro.BALANDRO):
        return [fichas.from_palantir(i) for i in items]
    kind = balandro.row_kind(cached['path'])
    if kind:
        pages = ks.load_calidades()
        items = [i for i in items if balandro.says_hd(i) or calidad.page_ok(kind, pages.get(balandro.page_url(i)))]
    return balandro.fila(key, items)


def _discover(key, pages, previous):
    """Las primeras páginas de una lista de TMDb como fichas; previous si no contesta."""
    api_key, today, out = ks.setting('tmdb_key'), datetime.date.today(), []
    if not api_key:
        return previous
    for page in range(1, pages + 1):
        answer = _json(listas.discover_url(key, page, api_key, today))
        if not answer:
            return previous or out
        out = listas.add_new(out, lupa.to_items(listas.kind_of(key), answer.get('results')))
        if page >= answer.get('total_pages', 0):
            break
    return out


def _pelis(previous):
    """Lo último añadido a PeLiS y luego lo más popular, con la ficha de TMDb (sus pósters vienen de otra web)."""
    base, api_key = ks.setting(pegar.SETTING), ks.setting('tmdb_key')
    if not base or not api_key:
        return []
    ids = []
    for name in ('added-movies', 'new-movies'):
        ids += listas.pelis_ids((_json('%s/catalog/movie/%s.json' % (base, name)) or {}).get('metas'))
    ids = list(dict.fromkeys(ids))
    known = {listas.tmdb_of(i): i for i in previous}

    def ficha(tmdb):
        if tmdb in known:
            return known[tmdb]
        data = _json('%smovie/%s?api_key=%s&language=es-ES' % (listas.TMDB, tmdb, api_key))
        return (lupa.to_items('peliculas', [data]) or [None])[0] if data else None
    with ThreadPoolExecutor(4) as pool:
        found = [i for i in pool.map(ficha, ids) if i]
    return listas.recent(found, datetime.date.today()) or previous


def refresh_net(force=False):
    """Renueva lo de la red si toca. Devuelve un resumen o None."""
    red, now = read_json(RED, {}), time.time()
    if not force and now < red.get('siguiente', 0):
        return None
    for key, job in (('pelis', lambda old: _pelis(old)),
                     ('estrenos', lambda old: _discover('peliculas.estrenos', 3, old)),
                     ('nuevas', lambda old: _discover('series.nuevas', 2, old)),
                     ('top', lambda old: _discover('peliculas.top', TOP_PAGES, old))):
        try:
            red[key] = job(red.get(key) or [])
        except Exception as exc:
            ks.log('listas, %s: %s' % (key, type(exc).__name__))
    complete = all(red.get(k) for k in ('estrenos', 'nuevas', 'top'))
    red['siguiente'] = now + (NET_AGE if complete else NET_RETRY)
    ks.write_file(RED, json.dumps(red, ensure_ascii=False))
    return ', '.join('%s %d' % (k, len(red.get(k) or [])) for k in ('pelis', 'estrenos', 'nuevas', 'top'))


def rate():
    """Pregunta a OMDb la nota de IMDb de las candidatas que falten, RATE_BATCH por vuelta. Devuelve cuántas o None."""
    omdb, api_key = ks.clean_key(ks.setting('omdb_key')), ks.setting('tmdb_key')
    if not omdb or not api_key:
        return None
    notas, now, today = read_json(NOTAS, {}), time.time(), time.strftime('%Y-%m-%d')
    used = notas.get('uso') or {}
    used = used if used.get('dia') == today else {'dia': today, 'n': 0}
    todo = listas.to_rate(read_json(RED, {}).get('top') or [], notas, now, min(RATE_BATCH, RATE_PER_DAY - used['n']))
    if not todo:
        return None

    def nota(tmdb):
        ids = _json('%smovie/%s/external_ids?api_key=%s' % (listas.TMDB, tmdb, api_key))
        if ids is None:
            return None
        if not ids.get('imdb_id'):
            return {'nota': None, 'time': now}
        answer = _json('https://www.omdbapi.com/?i=%s&apikey=%s' % (ids['imdb_id'], omdb))
        if not answer or 'limit' in str(answer.get('Error') or ''):  # sin red o límite diario: otra vez será
            return None
        return {'nota': listas.imdb_rating(answer), 'time': now}
    with ThreadPoolExecutor(4) as pool:
        found = {t: n for t, n in zip(todo, pool.map(nota, todo)) if n}
    used['n'] += len(todo)
    notas.update(found)
    notas['uso'] = used
    ks.write_file(NOTAS, json.dumps(notas))
    compose('peliculas.top')
    return '%d notas de IMDb' % len(found)


def build(key):
    """(fichas de la fila, lista entera para «Ver más» o None)."""
    if key.startswith('deportes.'):  # BlackGhost no trae fondos: los de TheSportsDB
        return arte_deportes.apply((ks.load_fila(key) or {}).get('items') or [], key, ks.load_arte()), None
    if key.endswith('.generos'):
        return listas.genre_row(listas.kind_of(key)), None
    red, today = read_json(RED, {}), datetime.date.today()
    if key == 'peliculas.pelis':
        return red.get('pelis') or [], red.get('pelis') or []
    if key == 'peliculas.top':
        found = listas.top_items(red.get('top') or [], read_json(NOTAS, {}))
        return found, found
    items = _raw(key)
    if key in telegram.FILAS:
        kind = telegram.FILAS[key]
        since = today.year - 1 if key == 'peliculas.estrenos' else None
        items = telegram.mix(items, lupa.to_items(kind, telegram.newest(xbmcvfs.translatePath(ks.TELEGRAM), kind,
                                                                        since=since), limit=telegram.NEWEST))
    if key == 'peliculas.estrenos':
        items = listas.add_new(listas.recent(items, today), red.get('estrenos') or [])
    elif key == 'peliculas.recientes':
        items = listas.add_new(items, red.get('pelis') or [])
    elif key == 'series.nuevas':
        items = listas.add_new(items, red.get('nuevas') or [])
    return items, None


def _save(path, text):
    if ks.read_file(path) == text:  # sin desgastar la memoria de la caja si no cambia nada
        return False
    ks.write_file(path, text)
    return True


def compose(key):
    """Monta y guarda una fila. Devuelve sus fichas."""
    items, whole = build(key)
    sports = key.startswith('deportes.')
    row = items if sports or key.endswith('.generos') else items[:listas.ROW]
    entry = {'items': row, 'mas': key in listas.MAS and (whole is None or len(whole) > len(row))}
    text = json.dumps(entry, ensure_ascii=False)
    if _save(LISTAS + key + '.json', text):
        changed.add(key)
    if whole is not None:
        _save(LISTAS + key + '.todo.json', json.dumps({'items': whole}, ensure_ascii=False))
    return entry


def compose_all():
    for key in FILAS + ['deportes.' + k for k in filas.FILAS_DEPORTES]:
        try:
            compose(key)
        except Exception as exc:
            ks.log('fila %s: %s' % (key, exc))


def tick():
    """Para el servicio: lo de la red si toca y, si cambia, las filas."""
    done = refresh_net()
    compose_all()
    return done
