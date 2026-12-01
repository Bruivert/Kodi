# -*- coding: utf-8 -*-
"""Que la caja no se quede con otra skin (1/12/2026).

Esa madrugada Kodi actualizó solo Arctic Fuse 3 (3.6.0 → 3.6.1): para ello quitó la skin, y al volver a cargarla
aún no estaba instalada del todo, así que puso Estuary (la de serie) y se quedó con ella; además AF3 perdió sus
ajustes (el menú de papá). Si la skin no es la nuestra durante un rato (lo que tarda una actualización), se vuelve a
poner y se rehace el menú (kodi_setup.restore_skin). Solo con la caja sin usar y como mucho cada 10 minutos.
Todo llega inyectado para probarlo sin Kodi.
"""
GRACE = 120.0  # segundos con otra skin antes de actuar: una actualización normal la devuelve antes
AGAIN = 600.0  # entre intentos


class SkinGuard(object):
    def __init__(self, current, wanted, available, idle, restore, clock, grace=GRACE, again=AGAIN):
        self.current, self.wanted, self.available, self.idle = current, wanted, available, idle
        self.restore, self.clock, self.grace, self.again = restore, clock, grace, again
        self.wrong_since, self.last_try = None, -again

    def tick(self):
        """True si ha vuelto a poner la skin."""
        now = self.clock()
        if self.current() == self.wanted:
            self.wrong_since = None
            return False
        if self.wrong_since is None:
            self.wrong_since = now
        if now - self.wrong_since < self.grace or now - self.last_try < self.again:
            return False
        if not (self.available() and self.idle()):
            return False
        self.last_try = now
        self.restore()
        return True
