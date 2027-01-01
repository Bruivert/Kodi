# -*- coding: utf-8 -*-
"""Entrada del asistente como addon de vídeo. Lo que la skin pide sin parar (filas, búsqueda, favoritos, «Ver más») va
por rapido.py, que carga lo mínimo; lo demás (reproducir, temporadas…), por acciones.py.

Medido en la caja el 1/1/2027: un Python vacío arranca en 0,09 s, pero cargar todos los módulos costaba 1,1 s, y se
pagaba en cada fila y en cada letra de la búsqueda."""
import sys

from resources.lib import rapido

if __name__ == '__main__':
    if not rapido.main(sys.argv):
        from resources.lib import acciones
        acciones.main(sys.argv)
