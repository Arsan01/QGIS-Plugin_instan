# -*- coding: utf-8 -*-
"""IanTools - plugin QGIS sederhana untuk Arsan."""


def classFactory(iface):
    """Entry point yang dipanggil QGIS saat plugin dimuat."""
    from .ian_tools import IanTools

    return IanTools(iface)
