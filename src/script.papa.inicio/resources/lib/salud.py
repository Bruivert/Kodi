# -*- coding: utf-8 -*-
"""¿Funciona todo? Chequeo de cada madrugada de las fuentes (26/11/2026).

Si caduca la sesión de Telegram, se acaba AllDebrid o PeLiS deja de responder, nadie se entera hasta que tu padre
pulsa algo y no va. Cada madrugada se mira todo y se guarda (salud.json); si algo falla, un aviso en la tele una vez
al día por la mañana (para que lo cuente) y en la página de la caja (http://<caja>:8770, pegar.py). Puro.
"""
import time

AD_WARN_DAYS = 7  # avisar cuando a AllDebrid le queden estos días o menos
CATALOG_DAYS = 3  # el catálogo de Telegram se actualiza cada noche: a los 3 días sin hacerlo, algo pasa
ROW_DAYS = 1.5  # las listas de Balandro se renuevan cada hora
NOTICE_HOURS = (9, 22)  # el aviso en la tele, solo de día


def problems(checks, now):
    """Lo que no va, en frases cortas para la tele. checks: lo medido (kodi_setup.health)."""
    out = []
    tg = checks.get('telegram')
    if tg is None:
        out.append('Telegram no responde (¿addon parado?)')
    elif not tg.get('authorized'):
        out.append('Telegram: hay que volver a iniciar sesión')
    elif 'slow' in (tg.get('crypto') or ''):
        out.append('Telegram va en modo lento (descifrado)')
    ad = checks.get('alldebrid')
    if ad is None:
        out.append('AllDebrid no responde o no está vinculado')
    elif not ad.get('isPremium'):
        out.append('AllDebrid: la cuenta ya no es premium')
    elif ad.get('premiumUntil'):
        days = int((ad['premiumUntil'] - now) // 86400)
        if days <= AD_WARN_DAYS:
            out.append('AllDebrid caduca en %d días' % max(days, 0))
    if checks.get('pelis') is False:
        out.append('PeLiS no responde')
    elif checks.get('pelis_enlaces') is False:
        out.append('PeLiS responde, pero no da enlaces')
    if checks.get('blackghost') is False:
        out.append('Deportes: el código de BlackGhost ha caducado, hay que poner el nuevo')
    out += ['Balandro: %s no da resultados' % name for name, ok in sorted((checks.get('balandro') or {}).items())
            if not ok]
    old = [key for key, days in (checks.get('filas') or {}).items() if days >= ROW_DAYS]
    if old:
        out.append('%d listas de Balandro llevan más de un día sin renovarse' % len(old))
    if checks.get('torrentio') is False:
        out.append('Torrentio no responde')
    if checks.get('tmdb') is False:
        out.append('TMDb no responde (pósters y fichas)')
    day = checks.get('catalogo_dia') or ''
    if not day:
        out.append('El catálogo de Telegram no se ha actualizado nunca')
    else:
        try:
            age = (now - time.mktime(time.strptime(day, '%Y-%m-%d'))) // 86400
        except ValueError:
            age = 0
        if age >= CATALOG_DAYS:
            out.append('El catálogo de Telegram lleva %d días sin actualizarse' % age)
    return out


def summary(found):
    return 'Todo funciona' if not found else '; '.join(found)


class Notice(object):
    """El aviso en la tele: si el último chequeo encontró algo, una vez al día, de día y en el menú (no encima de
    una película). load() → {'dia', 'problemas'}; notify(texto); in_menu() → bool; clock() → time."""

    def __init__(self, load, notify, in_menu, clock, hours=NOTICE_HOURS):
        self.load, self.notify, self.in_menu, self.clock, self.hours = load, notify, in_menu, clock, hours
        self.shown_for = None

    def tick(self):
        now = time.localtime(self.clock())
        if not (self.hours[0] <= now.tm_hour < self.hours[1]) or not self.in_menu():
            return False
        state = self.load() or {}
        found = state.get('problemas') or []
        key = (time.strftime('%Y-%m-%d', now), state.get('dia'))
        if not found or self.shown_for == key:
            return False
        self.shown_for = key
        self.notify('Kodi de Papá: ' + found[0] + ('' if len(found) == 1 else ' (y %d más)' % (len(found) - 1)))
        return True
