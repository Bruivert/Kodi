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


# Cuándo puede abrir el Inicio la guardia de pantalla: basta con que nadie toque el mando en un minuto. No mira si
# suena algo: el 19/12/2026 un capítulo en pausa toda la noche (cuenta como Player.HasMedia) la dejó parada.
WINDOW_IDLE = 'System.IdleTime(60)'


class WindowGuard(object):
    """Que Kodi no se quede sin pantalla (17/12/2026).

    De madrugada Kodi actualizó AF3 (3.8.3), quitó la skin, cargó la nueva y no volvió a abrir ninguna ventana: la
    tele enseñó solo el fondo (y el aviso de TMDb Helper sincronizando) hasta que alguien lo miró, 9 horas después.
    Si no hay ventana durante un rato, se abre el Inicio, aunque haya un vídeo en pausa (19/12: pasó con uno así;
    el vídeo sigue en pausa detrás). Solo si nadie está usando el mando (WINDOW_IDLE).
    window() da el archivo de la ventana actual ('' si no hay ninguna)."""

    def __init__(self, window, idle, open_home, clock, grace=GRACE, again=AGAIN):
        self.window, self.idle, self.open_home, self.clock = window, idle, open_home, clock
        self.grace, self.again = grace, again
        self.empty_since, self.last_try = None, -again

    def tick(self):
        """True si ha abierto el Inicio."""
        now = self.clock()
        if self.window():
            self.empty_since = None
            return False
        if self.empty_since is None:
            self.empty_since = now
        if now - self.empty_since < self.grace or now - self.last_try < self.again or not self.idle():
            return False
        self.last_try = now
        self.open_home()
        return True
