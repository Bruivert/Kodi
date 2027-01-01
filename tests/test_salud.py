import time

from resources.lib import salud

NOW = time.mktime(time.strptime('2026-11-26 10:00', '%Y-%m-%d %H:%M'))
GOOD = {'telegram': {'authorized': True, 'crypto': 'OpenSSL native (libkodi.so) - fast'},
        'alldebrid': {'isPremium': True, 'premiumUntil': NOW + 60 * 86400},
        'pelis': True, 'torrentio': True, 'tmdb': True, 'catalogo_dia': '2026-11-26'}


def test_all_good():
    assert salud.problems(GOOD, NOW) == [] and salud.summary([]) == 'Todo funciona'


def test_each_problem_in_plain_words():
    bad = dict(GOOD, telegram={'authorized': False}, alldebrid={'isPremium': True, 'premiumUntil': NOW + 3 * 86400},
               pelis=False, catalogo_dia='2026-11-20')
    assert salud.problems(bad, NOW) == ['Telegram: hay que volver a iniciar sesión', 'AllDebrid caduca en 3 días',
                                        'PeLiS no responde', 'El catálogo de Telegram lleva 6 días sin actualizarse']
    assert salud.problems(dict(GOOD, telegram=None, alldebrid=None), NOW) == [
        'Telegram no responde (¿addon parado?)', 'AllDebrid no responde o no está vinculado']
    assert salud.problems(dict(GOOD, pelis=None), NOW) == []  # PeLiS sin configurar no es un fallo
    assert 'modo lento' in salud.problems(dict(GOOD, telegram={'authorized': True, 'crypto': 'pure Python (slow)'}), NOW)[0]


def test_notice_once_a_day_in_the_menu_by_day():
    shown = []
    state = {'dia': '2026-11-26', 'problemas': ['PeLiS no responde', 'Torrentio no responde']}
    clock = [NOW]
    menu = [True]
    n = salud.Notice(lambda: state, shown.append, lambda: menu[0], lambda: clock[0])
    assert n.tick() and shown == ['Kodi de Papá: PeLiS no responde (y 1 más)']
    assert not n.tick()  # una vez al día
    menu[0] = False
    clock[0] = NOW + 86400
    assert not n.tick()  # viendo algo: no
    menu[0] = True
    clock[0] = time.mktime(time.strptime('2026-11-27 02:00', '%Y-%m-%d %H:%M'))
    assert not n.tick()  # de noche: no
    clock[0] = NOW + 86400
    assert n.tick() and len(shown) == 2
    assert not salud.Notice(lambda: {'problemas': []}, shown.append, lambda: True, lambda: NOW).tick()


def test_what_failed_silently_on_new_year_is_now_told():
    # 1/1/2027: «Todo funciona» con las listas de Balandro vacías y el código de BlackGhost caducado.
    bad = dict(GOOD, blackghost=False, pelis_enlaces=False, balandro={'DonTorrent': False, 'PasateATorrent': True},
               filas={'series.nuevas': 3.0, 'peliculas.estrenos': 0.1})
    assert salud.problems(bad, NOW) == [
        'PeLiS responde, pero no da enlaces',
        'Deportes: el código de BlackGhost ha caducado, hay que poner el nuevo',
        'Balandro: DonTorrent no da resultados', '1 listas de Balandro llevan más de un día sin renovarse']
    good = dict(GOOD, blackghost=None, pelis_enlaces=True, balandro={'DonTorrent': True}, filas={'x': 0.2})
    assert salud.problems(good, NOW) == []
