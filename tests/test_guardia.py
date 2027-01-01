from resources.lib import guardia


def test_puts_our_skin_back_after_a_while_and_only_when_idle():
    state = {'skin': 'skin.estuary', 'idle': False, 'available': True, 'now': 0.0}
    restored = []
    g = guardia.SkinGuard(lambda: state['skin'], 'skin.arctic.fuse.3', lambda: state['available'],
                          lambda: state['idle'], lambda: restored.append(state['now']), lambda: state['now'])
    assert not g.tick()  # acaba de cambiar: puede ser una actualización
    state['now'] = 130.0
    assert not g.tick()  # pasado el margen, pero alguien la está usando
    state['idle'] = True
    assert g.tick() and restored == [130.0]
    state['now'] = 200.0
    assert not g.tick()  # no insiste enseguida
    state['now'] = 800.0
    assert g.tick() and len(restored) == 2


def test_nothing_to_do_with_our_skin_or_if_it_is_not_installed():
    state = {'skin': 'skin.arctic.fuse.3', 'now': 0.0}
    restored = []
    g = guardia.SkinGuard(lambda: state['skin'], 'skin.arctic.fuse.3', lambda: False, lambda: True,
                          lambda: restored.append(1), lambda: state['now'])
    assert not g.tick()
    state['skin'], state['now'] = 'skin.estuary', 10.0
    g.tick()
    state['now'] = 500.0
    assert not g.tick() and restored == []  # AF3 no está (o desactivada): no se puede volver


def test_opens_home_when_kodi_is_left_without_any_screen():
    # 17/12/2026: tras actualizarse AF3 (3.8.3) Kodi cargó la skin y no abrió ninguna pantalla: 9 horas en negro.
    state = {'window': '', 'idle': False, 'now': 0.0}
    opened = []
    g = guardia.WindowGuard(lambda: state['window'], lambda: state['idle'], lambda: opened.append(state['now']),
                            lambda: state['now'])
    assert not g.tick()  # puede estar cargando la skin
    state['now'] = 130.0
    assert not g.tick()  # pasado el margen, pero algo suena o hay un diálogo
    state['idle'] = True
    assert g.tick() and opened == [130.0]
    state['now'] = 200.0
    assert not g.tick()  # no insiste enseguida
    state['window'] = 'Home.xml'
    state['now'] = 900.0
    assert not g.tick() and opened == [130.0]  # con pantalla no hace nada
    state['window'], state['now'] = '', 1000.0
    assert not g.tick()  # vuelve a esperar el margen entero


def test_window_guard_does_not_wait_for_a_paused_video():
    # 19/12/2026: un capítulo se quedó en pausa toda la noche; AF3 se actualizó (3.8.6) y Kodi se quedó sin pantalla.
    # La guardia esperaba a que no sonara nada (!Player.HasMedia) y un vídeo en pausa cuenta como sonando: no actuó.
    # Sin pantalla no hay vídeo que proteger; basta con que nadie esté usando el mando.
    assert 'Player' not in guardia.WINDOW_IDLE
    assert 'System.IdleTime' in guardia.WINDOW_IDLE
