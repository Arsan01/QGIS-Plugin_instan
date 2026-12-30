# -*- coding: utf-8 -*-
"""
IanTools
========

Plugin QGIS 3.x sederhana untuk Arsan (mahasiswa Teknik Pertambangan).

Fitur (dock panel + menu + toolbar):
1. Info layer aktif     : nama, tipe, CRS, jumlah fitur (kalau vektor).
2. Zoom ke layer aktif  : canvas difokuskan ke extent layer aktif.
3. Export GeoPackage    : layer aktif diexport ke file .gpkg lewat dialog.
4. Layout peta cepat    : buat print layout sederhana dari tampilan canvas
                          (peta + judul + skala batang + panah utara teks).
"""

import os

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QAction,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from qgis.core import (
    QgsCoordinateReferenceSystem,
    QgsLayoutItemLabel,
    QgsLayoutItemMap,
    QgsLayoutItemScaleBar,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsPrintLayout,
    QgsProject,
    QgsUnitTypes,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)
from qgis.gui import QgsMapCanvas


class IanToolsDock(QDockWidget):
    """Dock panel sederhana berisi tombol-tombol IanTools."""

    def __init__(self, plugin, parent=None):
        super().__init__("IanTools", parent)
        self.plugin = plugin
        self.setObjectName("IanToolsDock")

        widget = QWidget(self)
        layout = QVBoxLayout(widget)

        judul = QLabel("<b>IanTools</b> — alat bantu peta tambang")
        judul.setAlignment(Qt.AlignCenter)
        layout.addWidget(judul)

        self.btn_info = QPushButton("1. Info Layer Aktif")
        self.btn_info.clicked.connect(self.plugin.info_layer_aktif)
        layout.addWidget(self.btn_info)

        self.btn_zoom = QPushButton("2. Zoom ke Layer Aktif")
        self.btn_zoom.clicked.connect(self.plugin.zoom_layer_aktif)
        layout.addWidget(self.btn_zoom)

        self.btn_export = QPushButton("3. Export Layer ke GeoPackage")
        self.btn_export.clicked.connect(self.plugin.export_geopackage)
        layout.addWidget(self.btn_export)

        self.btn_layout = QPushButton("4. Buat Layout Peta Sederhana")
        self.btn_layout.clicked.connect(self.plugin.buat_layout)
        layout.addWidget(self.btn_layout)

        self.output = QTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Hasil info layer akan tampil di sini...")
        layout.addWidget(self.output)

        widget.setLayout(layout)
        self.setWidget(widget)

    def tampilkan(self, teks):
        """Tampilkan teks di kotak output dock."""
        self.output.setPlainText(teks)


class IanTools:
    """Kelas utama plugin IanTools."""

    MENU_NAME = "&IanTools"

    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.actions = []
        self.toolbar = None
        self.dock = None

    # ------------------------------------------------------------------
    # Setup / teardown plugin
    # ------------------------------------------------------------------
    def initGui(self):
        icon_path = os.path.join(self.plugin_dir, "icon.png")
        icon = QIcon(icon_path) if os.path.exists(icon_path) else QIcon()

        self.toolbar = self.iface.addToolBar("IanTools")
        self.toolbar.setObjectName("IanToolsToolbar")

        self._tambah_action(
            icon,
            "IanTools: buka panel",
            self.toggle_dock,
            "Buka/tutup panel IanTools",
        )
        self._tambah_action(
            icon,
            "Info layer aktif",
            self.info_layer_aktif,
            "Tampilkan nama, CRS, dan jumlah fitur layer aktif",
        )
        self._tambah_action(
            icon,
            "Zoom ke layer aktif",
            self.zoom_layer_aktif,
            "Fokuskan canvas ke extent layer aktif",
        )
        self._tambah_action(
            icon,
            "Export layer ke GeoPackage",
            self.export_geopackage,
            "Export layer aktif ke file GeoPackage (.gpkg)",
        )
        self._tambah_action(
            icon,
            "Buat layout peta sederhana",
            self.buat_layout,
            "Buat print layout dari tampilan canvas saat ini",
        )

        self.dock = IanToolsDock(self, self.iface.mainWindow())
        self.iface.addDockWidget(Qt.RightDockWidgetArea, self.dock)

    def _tambah_action(self, icon, teks, callback, tooltip=""):
        action = QAction(icon, teks, self.iface.mainWindow())
        action.setToolTip(tooltip or teks)
        action.triggered.connect(callback)
        self.iface.addPluginToMenu(self.MENU_NAME, action)
        if self.toolbar is not None:
            self.toolbar.addAction(action)
        self.actions.append(action)
        return action

    def unload(self):
        for action in self.actions:
            self.iface.removePluginMenu(self.MENU_NAME, action)
        self.actions = []

        if self.toolbar is not None:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar = None

        if self.dock is not None:
            self.iface.removeDockWidget(self.dock)
            self.dock.deleteLater()
            self.dock = None

    # ------------------------------------------------------------------
    # Helper
    # ------------------------------------------------------------------
    def toggle_dock(self):
        if self.dock is not None:
            self.dock.setVisible(not self.dock.isVisible())

    def _layer_aktif(self):
        """Ambil layer aktif, beri peringatan kalau tidak ada."""
        layer = self.iface.activeLayer()
        if layer is None:
            QMessageBox.warning(
                self.iface.mainWindow(),
                "IanTools",
                "Belum ada layer aktif. Pilih dulu layer di panel Layers.",
            )
        return layer

    def _tulis_output(self, teks):
        if self.dock is not None:
            self.dock.tampilkan(teks)
            self.dock.setVisible(True)
        self.iface.messageBar().pushInfo("IanTools", teks.splitlines()[0])

    # ------------------------------------------------------------------
    # 1. Info layer aktif
    # ------------------------------------------------------------------
    def info_layer_aktif(self):
        layer = self._layer_aktif()
        if layer is None:
            return

        baris = []
        baris.append("Nama layer : {}".format(layer.name()))
        baris.append("ID layer   : {}".format(layer.id()))
        baris.append("Tipe       : {}".format(layer.type()))

        crs = layer.crs()
        if isinstance(crs, QgsCoordinateReferenceSystem) and crs.isValid():
            baris.append(
                "CRS        : {} ({})".format(crs.authid(), crs.description())
            )
        else:
            baris.append("CRS        : tidak terdefinisi")

        extent = layer.extent()
        baris.append(
            "Extent     : X {:.2f} s.d. {:.2f} | Y {:.2f} s.d. {:.2f}".format(
                extent.xMinimum(),
                extent.xMaximum(),
                extent.yMinimum(),
                extent.yMaximum(),
            )
        )

        if isinstance(layer, QgsVectorLayer):
            baris.append(
                "Geometri   : {}".format(
                    QgsWkbTypes.displayString(layer.wkbType())
                )
            )
            baris.append("Jumlah fitur: {}".format(layer.featureCount()))
            fields = [field.name() for field in layer.fields()]
            baris.append(
                "Field      : {}".format(", ".join(fields) if fields else "-")
            )
        else:
            baris.append("Jumlah fitur: - (bukan layer vektor)")

        self._tulis_output("\n".join(baris))

    # ------------------------------------------------------------------
    # 2. Zoom ke layer aktif
    # ------------------------------------------------------------------
    def zoom_layer_aktif(self):
        layer = self._layer_aktif()
        if layer is None:
            return

        canvas = self.iface.mapCanvas()
        if isinstance(canvas, QgsMapCanvas):
            canvas.setExtent(layer.extent())
            canvas.refresh()
        self._tulis_output("Zoom ke layer: {}".format(layer.name()))

    # ------------------------------------------------------------------
    # 3. Export layer aktif ke GeoPackage
    # ------------------------------------------------------------------
    def export_geopackage(self):
        layer = self._layer_aktif()
        if layer is None:
            return

        if not isinstance(layer, QgsVectorLayer):
            QMessageBox.warning(
                self.iface.mainWindow(),
                "IanTools",
                "Export GeoPackage hanya untuk layer vektor.",
            )
            return

        nama_awal = "{}.gpkg".format(layer.name().replace(" ", "_"))
        path, _filter = QFileDialog.getSaveFileName(
            self.iface.mainWindow(),
            "Export layer ke GeoPackage",
            nama_awal,
            "GeoPackage (*.gpkg)",
        )
        if not path:
            return  # user batal

        if not path.lower().endswith(".gpkg"):
            path += ".gpkg"

        options = QgsVectorFileWriter.SaveVectorOptions()
        options.driverName = "GPKG"
        options.fileEncoding = "UTF-8"
        options.layerName = layer.name()

        # API QGIS 3.20+ : writeAsVectorFormatV3
        # API lama        : writeAsVectorFormatV2
        if hasattr(QgsVectorFileWriter, "writeAsVectorFormatV3"):
            hasil = QgsVectorFileWriter.writeAsVectorFormatV3(
                layer,
                path,
                QgsProject.instance().transformContext(),
                options,
            )
        else:
            hasil = QgsVectorFileWriter.writeAsVectorFormatV2(
                layer,
                path,
                QgsProject.instance().transformContext(),
                options,
            )

        # hasil bisa berupa tuple (error_code, error_message, ...)
        if isinstance(hasil, (tuple, list)):
            kode_error = hasil[0]
            pesan_error = hasil[1] if len(hasil) > 1 else ""
        else:
            kode_error = hasil
            pesan_error = ""

        if kode_error == QgsVectorFileWriter.NoError:
            self._tulis_output(
                "Export berhasil:\n{}\nLayer: {}".format(path, layer.name())
            )
            QMessageBox.information(
                self.iface.mainWindow(),
                "IanTools",
                "Layer '{}' berhasil diexport ke:\n{}".format(
                    layer.name(), path
                ),
            )
        else:
            QMessageBox.critical(
                self.iface.mainWindow(),
                "IanTools",
                "Export gagal (kode {}): {}".format(kode_error, pesan_error),
            )

    # ------------------------------------------------------------------
    # 4. Buat layout peta sederhana dari canvas
    # ------------------------------------------------------------------
    def buat_layout(self):
        project = QgsProject.instance()
        manager = project.layoutManager()

        # Nama layout unik
        nama_dasar = "Layout IanTools"
        nama = nama_dasar
        nomor = 1
        while manager.layoutByName(nama) is not None:
            nomor += 1
            nama = "{} {}".format(nama_dasar, nomor)

        layout = QgsPrintLayout(project)
        layout.setName(nama)
        layout.initializeDefaults()  # halaman A4 landscape default QGIS

        canvas = self.iface.mapCanvas()

        # --- Item peta utama ---
        item_peta = QgsLayoutItemMap(layout)
        item_peta.setRect(10, 25, 277, 170)
        item_peta.setExtent(canvas.extent())
        layout.addLayoutItem(item_peta)
        item_peta.attemptMove(
            QgsLayoutPoint(10, 25, QgsUnitTypes.LayoutMillimeters)
        )
        item_peta.attemptResize(
            QgsLayoutSize(277, 170, QgsUnitTypes.LayoutMillimeters)
        )

        # --- Judul ---
        layer = self.iface.activeLayer()
        judul_teks = "PETA {}".format(
            layer.name().upper() if layer is not None else "LOKASI"
        )
        item_judul = QgsLayoutItemLabel(layout)
        item_judul.setText(judul_teks)
        font = item_judul.font()
        font.setPointSize(18)
        font.setBold(True)
        item_judul.setFont(font)
        item_judul.adjustSizeToText()
        layout.addLayoutItem(item_judul)
        item_judul.attemptMove(
            QgsLayoutPoint(10, 8, QgsUnitTypes.LayoutMillimeters)
        )

        # --- Panah utara (teks sederhana) ---
        item_utara = QgsLayoutItemLabel(layout)
        item_utara.setText("U\n^")
        font_utara = item_utara.font()
        font_utara.setPointSize(16)
        font_utara.setBold(True)
        item_utara.setFont(font_utara)
        item_utara.adjustSizeToText()
        layout.addLayoutItem(item_utara)
        item_utara.attemptMove(
            QgsLayoutPoint(280, 8, QgsUnitTypes.LayoutMillimeters)
        )

        # --- Skala batang ---
        item_skala = QgsLayoutItemScaleBar(layout)
        item_skala.setStyle("Single Box")
        item_skala.setLinkedMap(item_peta)
        item_skala.setUnits(QgsUnitTypes.DistanceMeters)
        item_skala.setNumberOfSegments(4)
        item_skala.setNumberOfSegmentsLeft(0)
        item_skala.setUnitsPerSegment(500)
        item_skala.setUnitLabel("m")
        layout.addLayoutItem(item_skala)
        item_skala.attemptMove(
            QgsLayoutPoint(10, 198, QgsUnitTypes.LayoutMillimeters)
        )

        manager.addLayout(layout)
        self.iface.openLayoutDesigner(layout)

        self._tulis_output(
            "Layout '{}' dibuat dari tampilan canvas.\n"
            "Atur lagi judul, legenda, dan grid di Layout Designer "
            "sebelum export PDF/gambar.".format(nama)
        )
