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
