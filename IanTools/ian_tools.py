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
5. Layout peta formal   : print layout A3 landscape otomatis dari layer
                          project (peta + grid koordinat, panel kanan berisi
                          judul, panah utara, skala batang, legenda, peta
                          inset, dan kotak pengesahan).
6. Zona UTM             : zona UTM + EPSG dari centroid layer aktif.
7. Kontur + Van Zuidam  : kontur DEM + kelas lereng Van Zuidam.
8. Analisis DAS         : watershed dari DEM (butuh GRASS/SAGA).
9. Sayatan A-A'         : penampang korelasi bor berwarna menyambung
                          antar bor + kolom log bor + legenda litologi.
10. Geostatistik dasar  : statistik + variogram eksperimental isotropik.
"""

import csv
import datetime
import math
import statistics
import os
import traceback

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPen, QPolygonF
from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import (
    QAction,
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsPointXY,
    QgsRasterLayer,
    QgsLayoutItemLabel,
    QgsLayoutItemLegend,
    QgsLayoutItemMap,
    QgsLayoutItemScaleBar,
    QgsLayoutPoint,
    QgsLayoutSize,
    QgsPrintLayout,
    QgsProject,
    QgsRectangle,
    QgsUnitTypes,
    QgsVectorFileWriter,
    QgsVectorLayer,
    QgsWkbTypes,
)

try:
    from qgis.core import QgsLayoutItemMapGrid
except ImportError:  # QGIS sangat lama / API beda
    QgsLayoutItemMapGrid = None

try:
    from qgis.core import QgsLayoutItemMapOverview
except ImportError:
    QgsLayoutItemMapOverview = None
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

        self.btn_layout_formal = QPushButton("5. Buat Layout Peta Formal")
        self.btn_layout_formal.clicked.connect(
            self.plugin.buat_layout_formal
        )
        layout.addWidget(self.btn_layout_formal)

        for teks, cb in [
            ("6. Zona UTM Layer Aktif", self.plugin.zona_utm),
            ("7. Kontur + Kelas Lereng Van Zuidam", self.plugin.kontur_van_zuidam),
            ("8. Analisis DAS (Watershed)", self.plugin.analisis_das),
            ("9. Sayatan A-A' + Korelasi Bor", self.plugin.sayatan_bor),
            ("10. Geostatistik Dasar", self.plugin.geostatistik),
        ]:
            btn = QPushButton(teks)
            btn.clicked.connect(cb)
            layout.addWidget(btn)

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
        self._tambah_action(
            icon,
            "Buat layout peta formal",
            self.buat_layout_formal,
            "Buat print layout A3 formal dari layer project",
        )

        for teks, cb, tip in [
            ("Zona UTM layer aktif", self.zona_utm, "Hitung zona UTM dari centroid layer aktif"),
            ("Kontur + kelas lereng Van Zuidam", self.kontur_van_zuidam, "Kontur dan kelas lereng dari DEM aktif"),
            ("Analisis DAS", self.analisis_das, "Watershed dari DEM aktif (GRASS/SAGA)"),
            ("Sayatan A-A' + korelasi bor", self.sayatan_bor, "Penampang perlapisan sepanjang garis sayatan"),
            ("Geostatistik dasar", self.geostatistik, "Statistik dan variogram eksperimental"),
        ]:
            self._tambah_action(icon, teks, cb, tip)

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

    # ------------------------------------------------------------------
    # 5. Buat layout peta formal A3 dari layer project
    # ------------------------------------------------------------------
    @staticmethod
    def _angka_bulat_bagus(nilai):
        """Bulatkan ke 1/2/5 x 10^n terdekat (untuk interval grid/skala)."""
        if nilai <= 0:
            return 1000.0
        pangkat = math.floor(math.log10(nilai))
        dasar = nilai / (10 ** pangkat)
        for kandidat in (1, 2, 5, 10):
            if dasar <= kandidat:
                return kandidat * (10 ** pangkat)
        return 10 ** (pangkat + 1)

    def _label_layout(self, layout, teks, x, y, ukuran=10, tebal=False,
                      lebar=None, rata_tengah=False):
        item = QgsLayoutItemLabel(layout)
        item.setText(teks)
        font = item.font()
        font.setPointSize(ukuran)
        font.setBold(tebal)
        item.setFont(font)
        if rata_tengah:
            item.setHAlign(Qt.AlignCenter)
        layout.addLayoutItem(item)
        if lebar:
            item.attemptResize(
                QgsLayoutSize(lebar, 10, QgsUnitTypes.LayoutMillimeters)
            )
        item.adjustSizeToText()
        if lebar:
            # Lebar tetap panel, tinggi mengikuti teks
            tinggi = item.sizeWithUnits().height()
            item.attemptResize(
                QgsLayoutSize(lebar, tinggi, QgsUnitTypes.LayoutMillimeters)
            )
        item.attemptMove(
            QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters)
        )
        return item

    def buat_layout_formal(self):
        try:
            self._buat_layout_formal()
        except Exception:
            pesan = (
                "Gagal membuat layout peta formal:\n"
                + traceback.format_exc(limit=3)
            )
            self._tulis_output(pesan)
            QMessageBox.critical(
                self.iface.mainWindow(), "IanTools", pesan
            )

    def _buat_layout_formal(self):
        project = QgsProject.instance()
        layers = list(project.mapLayers().values())
        if not layers:
            self._tulis_output(
                "Belum ada layer di project. Tambahkan dulu layer "
                "(shapefile/GeoPackage/raster) ke panel Layers, "
                "baru buat layout peta formal."
            )
            return

        # --- Judul: dari judul project / layer aktif, bisa diedit ---
        layer_aktif = self.iface.activeLayer()
        judul_awal = project.title() or (
            "PETA {}".format(layer_aktif.name().upper())
            if layer_aktif is not None
            else "PETA LOKASI"
        )
        judul, ok = QInputDialog.getText(
            self.iface.mainWindow(),
            "IanTools — Layout Peta Formal",
            "Judul peta:",
            text=judul_awal,
        )
        if not ok:
            return  # user batal
        judul = judul.strip() or judul_awal

        # --- Extent peta utama: canvas, fallback gabungan layer ---
        canvas = self.iface.mapCanvas()
        extent = canvas.extent() if canvas is not None else QgsRectangle()
        if extent.isEmpty() or extent.width() <= 0:
            extent = QgsRectangle()
            for layer in layers:
                if layer.extent() and not layer.extent().isEmpty():
                    extent.combineExtentWith(layer.extent())
        if extent.isEmpty() or extent.width() <= 0:
            self._tulis_output(
                "Extent layer kosong/tidak valid, layout tidak dibuat. "
                "Cek CRS dan data layer-nya dulu."
            )
            return

        # --- Halaman A3 landscape (420 x 297 mm) ---
        manager = project.layoutManager()
        nama_dasar = "Layout Peta Formal"
        nama = nama_dasar
        nomor = 1
        while manager.layoutByName(nama) is not None:
            nomor += 1
            nama = "{} {}".format(nama_dasar, nomor)

        layout = QgsPrintLayout(project)
        layout.setName(nama)
        layout.initializeDefaults()
        halaman = layout.pageCollection().page(0)
        halaman.setPageSize(
            QgsLayoutSize(420, 297, QgsUnitTypes.LayoutMillimeters)
        )

        # Geometri halaman: margin 10 mm, panel kanan selebar 85 mm
        margin = 10.0
        panel_x = 325.0
        panel_lebar = 85.0
        peta_x, peta_y = margin, margin
        peta_lebar = panel_x - margin - 5.0   # 310 mm
        peta_tinggi = 297.0 - 2 * margin      # 277 mm

        # --- Peta utama + grid koordinat ---
        item_peta = QgsLayoutItemMap(layout)
        item_peta.setRect(peta_x, peta_y, peta_lebar, peta_tinggi)
        item_peta.setExtent(extent)
        item_peta.setFrameEnabled(True)
        layout.addLayoutItem(item_peta)
        item_peta.attemptMove(
            QgsLayoutPoint(peta_x, peta_y, QgsUnitTypes.LayoutMillimeters)
        )
        item_peta.attemptResize(
            QgsLayoutSize(
                peta_lebar, peta_tinggi, QgsUnitTypes.LayoutMillimeters
            )
        )

        interval = self._angka_bulat_bagus(extent.width() / 5.0)
        if QgsLayoutItemMapGrid is not None:
            try:
                grid = QgsLayoutItemMapGrid("Grid koordinat", item_peta)
                grid.setEnabled(True)
                grid.setIntervalX(interval)
                grid.setIntervalY(interval)
                grid.setAnnotationEnabled(True)
                grid.setAnnotationPrecision(0)
                item_peta.grids().addGrid(grid)
            except Exception:
                pass  # grid gagal bukan alasan layout batal

        # --- Panel kanan: judul ---
        y = margin
        item_judul = self._label_layout(
            layout, judul, panel_x, y, ukuran=16, tebal=True,
            lebar=panel_lebar, rata_tengah=True,
        )
        y += item_judul.sizeWithUnits().height() + 4

        # --- Panah utara + skala batang ---
        item_utara = self._label_layout(
            layout, "U\n^", panel_x, y, ukuran=16, tebal=True,
            lebar=20, rata_tengah=True,
        )
        item_skala = QgsLayoutItemScaleBar(layout)
        item_skala.setStyle("Single Box")
        item_skala.setLinkedMap(item_peta)
        item_skala.setUnits(QgsUnitTypes.DistanceMeters)
        item_skala.setNumberOfSegments(4)
        item_skala.setNumberOfSegmentsLeft(0)
        item_skala.setUnitsPerSegment(
            self._angka_bulat_bagus(extent.width() / 20.0)
        )
        item_skala.setUnitLabel("m")
        layout.addLayoutItem(item_skala)
        item_skala.attemptMove(
            QgsLayoutPoint(
                panel_x + 22, y + 6, QgsUnitTypes.LayoutMillimeters
            )
        )
        y += max(item_utara.sizeWithUnits().height(), 18) + 4

        # --- Legenda otomatis dari layer project ---
        item_legenda = QgsLayoutItemLegend(layout)
        item_legenda.setTitle("Legenda")
        item_legenda.setLinkedMap(item_peta)
        item_legenda.setFrameEnabled(True)
        layout.addLayoutItem(item_legenda)
        legenda_tinggi = 95.0
        item_legenda.attemptMove(
            QgsLayoutPoint(panel_x, y, QgsUnitTypes.LayoutMillimeters)
        )
        item_legenda.attemptResize(
            QgsLayoutSize(
                panel_lebar, legenda_tinggi,
                QgsUnitTypes.LayoutMillimeters,
            )
        )
        y += legenda_tinggi + 5

        # --- Peta inset (extent 3x lebih luas) ---
        self._label_layout(
            layout, "Peta Inset", panel_x, y, ukuran=10, tebal=True,
            lebar=panel_lebar, rata_tengah=True,
        )
        y += 7
        inset_tinggi = 55.0
        pusat = extent.center()
        extent_inset = QgsRectangle(
            pusat.x() - extent.width() * 1.5,
            pusat.y() - extent.height() * 1.5,
            pusat.x() + extent.width() * 1.5,
            pusat.y() + extent.height() * 1.5,
        )
        item_inset = QgsLayoutItemMap(layout)
        item_inset.setRect(panel_x, y, panel_lebar, inset_tinggi)
        item_inset.setExtent(extent_inset)
        item_inset.setFrameEnabled(True)
        layout.addLayoutItem(item_inset)
        item_inset.attemptMove(
            QgsLayoutPoint(panel_x, y, QgsUnitTypes.LayoutMillimeters)
        )
        item_inset.attemptResize(
            QgsLayoutSize(
                panel_lebar, inset_tinggi, QgsUnitTypes.LayoutMillimeters
            )
        )
        if QgsLayoutItemMapOverview is not None:
            try:
                overview = QgsLayoutItemMapOverview(
                    "Overview", item_inset
                )
                overview.setLinkedMap(item_peta)
                item_inset.overviews().addOverview(overview)
            except Exception:
                pass
        y += inset_tinggi + 5

        # --- Kotak pengesahan ---
        tanggal = datetime.date.today().strftime("%d-%m-%Y")
        teks_pengesahan = (
            "PENGESAHAN\n"
            "------------------------------\n"
            "Digambar  : ............  {}\n"
            "Diperiksa : ............  {}\n"
            "Disetujui : ............  {}".format(
                tanggal, tanggal, tanggal
            )
        )
        item_sah = self._label_layout(
            layout, teks_pengesahan, panel_x, y, ukuran=9,
            lebar=panel_lebar,
        )
        item_sah.setFrameEnabled(True)

        manager.addLayout(layout)
        self.iface.openLayoutDesigner(layout)

        self._tulis_output(
            "Layout peta formal '{}' (A3 landscape) dibuat dari {} layer.\n"
            "Judul: {}\n"
            "Grid koordinat interval {:.0f} m. Rapikan legenda, inset, "
            "dan kotak pengesahan di Layout Designer sebelum export "
            "PDF/gambar.".format(nama, len(layers), judul, interval)
        )


    # ------------------------------------------------------------------
    # Helper umum v0.3
    # ------------------------------------------------------------------
    def _aman(self, nama, fungsi):
        try:
            fungsi()
        except Exception:
            pesan = "Gagal {}:\n{}".format(nama, traceback.format_exc(limit=3))
            self._tulis_output(pesan)
            QMessageBox.critical(self.iface.mainWindow(), "IanTools", pesan)

    def _processing(self):
        try:
            import processing  # noqa
            return processing
        except Exception:
            return None

    def _algoritma_ada(self, alg_id):
        try:
            return QgsApplication.processingRegistry().algorithmById(alg_id) is not None
        except Exception:
            return False

    def _tambah_hasil(self, hasil, kunci, nama):
        layer = hasil.get(kunci) if isinstance(hasil, dict) else None
        if layer is None:
            return None
        if isinstance(layer, str):
            from qgis.core import QgsRasterLayer as _RL
            lyr = QgsVectorLayer(layer, nama, "ogr")
            if not lyr.isValid():
                lyr = _RL(layer, nama)
            layer = lyr
        try:
            layer.setName(nama)
        except Exception:
            pass
        QgsProject.instance().addMapLayer(layer)
        return layer

    def _pilih_layer(self, judul, syarat):
        layers = [l for l in QgsProject.instance().mapLayers().values() if syarat(l)]
        if not layers:
            return None
        nama, ok = QInputDialog.getItem(
            self.iface.mainWindow(), "IanTools", judul,
            [l.name() for l in layers], 0, False)
        if not ok:
            return None
        return layers[[l.name() for l in layers].index(nama)]

    def _pilih_field(self, layer, judul, numerik_saja=False):
        fields = []
        for f in layer.fields():
            if numerik_saja and not f.isNumeric():
                continue
            fields.append(f.name())
        if not fields:
            return None
        nama, ok = QInputDialog.getItem(
            self.iface.mainWindow(), "IanTools", judul, fields, 0, False)
        return nama if ok else None

    # ------------------------------------------------------------------
    # 6. Zona UTM
    # ------------------------------------------------------------------
    def zona_utm(self):
        self._aman("menghitung zona UTM", self._zona_utm)

    def _zona_utm(self):
        layer = self._layer_aktif()
        if layer is None:
            return
        pusat = layer.extent().center()
        crs = layer.crs()
        if not crs.isValid():
            self._tulis_output("CRS layer '{}' tidak terdefinisi, zona UTM tidak bisa dihitung.".format(layer.name()))
            return
        wgs = QgsCoordinateReferenceSystem("EPSG:4326")
        tr = QgsCoordinateTransform(crs, wgs, QgsProject.instance())
        titik = tr.transform(QgsPointXY(pusat.x(), pusat.y()))
        lon, lat = titik.x(), titik.y()
        zona = int((lon + 180) // 6) + 1
        belahan = "N" if lat >= 0 else "S"
        epsg = (32600 if lat >= 0 else 32700) + zona
        self._tulis_output(
            "Layer: {}\nCentroid: lon {:.6f}, lat {:.6f}\n"
            "Zona UTM: {}{}\nEPSG: EPSG:{} (WGS 84 / UTM zone {}{})\n"
            "Pakai CRS ini untuk layer/project agar jarak & luas benar (meter).".format(
                layer.name(), lon, lat, zona, belahan, epsg, zona, belahan))

    # ------------------------------------------------------------------
    # 7. Kontur + kelas lereng Van Zuidam
    # ------------------------------------------------------------------
    def kontur_van_zuidam(self):
        self._aman("membuat kontur/Van Zuidam", self._kontur_van_zuidam)

    def _kontur_van_zuidam(self):
        layer = self._layer_aktif()
        if layer is None:
            return
        if not isinstance(layer, QgsRasterLayer):
            self._tulis_output("Layer aktif harus raster DEM untuk kontur + Van Zuidam. Pilih layer DEM dulu.")
            return
        processing = self._processing()
        if processing is None:
            self._tulis_output("Plugin Processing QGIS tidak aktif. Aktifkan di Plugins > Manage and Install Plugins > Installed > Processing.")
            return
        interval, ok = QInputDialog.getDouble(
            self.iface.mainWindow(), "IanTools",
            "Interval kontur (m):", 10.0, 0.1, 10000.0, 2)
        if not ok:
            return
        catatan = []
        if self._algoritma_ada("gdal:contour"):
            hasil = processing.run("gdal:contour", {
                "INPUT": layer, "BAND": 1, "INTERVAL": interval,
                "FIELD_NAME": "elev", "CREATE_3D": False,
                "IGNORE_NODATA": False, "NODATA": None, "OFFSET": 0,
                "EXTRA": "", "OUTPUT": "TEMPORARY_OUTPUT"})
            self._tambah_hasil(hasil, "OUTPUT",
                                "Kontur {} m - {}".format(interval, layer.name()))
            catatan.append("Kontur interval {} m ditambahkan.".format(interval))
        else:
            catatan.append("Algoritma gdal:contour tidak tersedia (GDAL provider mati).")
        # Slope persen lalu reklasifikasi Van Zuidam
        slope_layer = None
        if self._algoritma_ada("gdal:slope"):
            hasil = processing.run("gdal:slope", {
                "INPUT": layer, "BAND": 1, "SCALE": 1.0,
                "AS_PERCENT": True, "COMPUTE_EDGES": False,
                "ZEVENBERGEN": False, "OPTIONS": "", "EXTRA": "",
                "OUTPUT": "TEMPORARY_OUTPUT"})
            slope_layer = hasil.get("OUTPUT")
        elif self._algoritma_ada("native:slope"):
            hasil = processing.run("native:slope", {
                "INPUT": layer, "Z_FACTOR": 1.0,
                "OUTPUT": "TEMPORARY_OUTPUT"})
            slope_layer = hasil.get("OUTPUT")
            catatan.append("Catatan: native:slope menghasilkan derajat, kelas persen Van Zuidam jadi pendekatan.")
        if slope_layer is not None and self._algoritma_ada("native:reclassifybytable"):
            tabel = [0, 2, 1, 2, 7, 2, 7, 15, 3, 15, 30, 4,
                     30, 70, 5, 70, 140, 6, 140, 100000, 7]
            hasil = processing.run("native:reclassifybytable", {
                "INPUT_RASTER": slope_layer, "RASTER_BAND": 1,
                "TABLE": tabel, "NO_DATA": -9999,
                "RANGE_BOUNDARIES": 0, "NODATA_FOR_MISSING": False,
                "DATA_TYPE": 5, "OUTPUT": "TEMPORARY_OUTPUT"})
            self._tambah_hasil(hasil, "OUTPUT",
                                "Kelas Lereng Van Zuidam - {}".format(layer.name()))
            catatan.append(
                "Kelas lereng Van Zuidam ditambahkan: 1=datar 0-2%, "
                "2=landai 2-7%, 3=miring 7-15%, 4=agak curam 15-30%, "
                "5=curam 30-70%, 6=sangat curam 70-140%, 7=terjal >140%. "
                "Atur simbologi paletted/unique values di Layer Properties.")
        else:
            catatan.append("Slope/reclassify tidak tersedia, kelas Van Zuidam tidak dibuat.")
        self._tulis_output("\n".join(catatan))

    # ------------------------------------------------------------------
    # 8. Analisis DAS
    # ------------------------------------------------------------------
    def analisis_das(self):
        self._aman("analisis DAS", self._analisis_das)

    def _analisis_das(self):
        layer = self._layer_aktif()
        if layer is None:
            return
        if not isinstance(layer, QgsRasterLayer):
            self._tulis_output("Layer aktif harus raster DEM untuk analisis DAS.")
            return
        processing = self._processing()
        if processing is None:
            self._tulis_output("Plugin Processing tidak aktif, DAS tidak bisa jalan.")
            return
        if self._algoritma_ada("grass7:r.watershed"):
            ambang, ok = QInputDialog.getInt(
                self.iface.mainWindow(), "IanTools",
                "Ambang akumulasi aliran (sel) untuk batas DAS:", 1000, 10, 10000000)
            if not ok:
                return
            dem = layer
            if self._algoritma_ada("grass7:r.fill.dir"):
                try:
                    hasil_fill = processing.run("grass7:r.fill.dir", {
                        "input": layer, "format": 0,
                        "output": "TEMPORARY_OUTPUT",
                        "direction": "TEMPORARY_OUTPUT",
                        "areas": "TEMPORARY_OUTPUT",
                        "GRASS_REGION_PARAMETER": None,
                        "GRASS_REGION_CELLSIZE_PARAMETER": 0,
                        "GRASS_RASTER_FORMAT_OPT": "",
                        "GRASS_RASTER_FORMAT_META": ""})
                    if hasil_fill.get("output") is not None:
                        dem = hasil_fill["output"]
                except Exception:
                    pass
            hasil = processing.run("grass7:r.watershed", {
                "elevation": dem, "depression": None, "flow": None,
                "disturbed_land": None, "blocking": None,
                "threshold": ambang, "max_slope_length": None,
                "convergence": 5, "memory": 300, "-s": False, "-m": False,
                "-4": False, "-a": False, "-b": False,
                "accumulation": "TEMPORARY_OUTPUT",
                "drainage": "TEMPORARY_OUTPUT",
                "basin": "TEMPORARY_OUTPUT",
                "stream": "TEMPORARY_OUTPUT",
                "half_basin": "TEMPORARY_OUTPUT",
                "length_slope": "TEMPORARY_OUTPUT",
                "slope_steepness": "TEMPORARY_OUTPUT",
                "tci": "TEMPORARY_OUTPUT", "spi": "TEMPORARY_OUTPUT",
                "GRASS_REGION_PARAMETER": None,
                "GRASS_REGION_CELLSIZE_PARAMETER": 0,
                "GRASS_RASTER_FORMAT_OPT": "",
                "GRASS_RASTER_FORMAT_META": ""})
            self._tambah_hasil(hasil, "basin", "DAS (basin) - {}".format(layer.name()))
            self._tambah_hasil(hasil, "accumulation", "Akumulasi aliran - {}".format(layer.name()))
            self._tambah_hasil(hasil, "stream", "Jaringan sungai - {}".format(layer.name()))
            self._tulis_output(
                "Analisis DAS selesai via GRASS r.watershed (ambang {} sel): "
                "layer basin, akumulasi aliran, dan jaringan sungai ditambahkan. "
                "Untuk batas DAS satu outlet, pakai r.water.outlet dengan titik outlet.".format(ambang))
            return
        self._tulis_output(
            "Analisis DAS belum bisa jalan: provider GRASS (grass7:r.watershed) "
            "tidak tersedia di QGIS ini. Aktifkan di Processing > Options > "
            "Providers > GRASS, atau install plugin WhiteboxTools/SAGA. "
            "Plugin tidak pura-pura membuat DAS tanpa algoritma hidrologi.")

    # ------------------------------------------------------------------
    # 9. Sayatan A-A' + korelasi bor
    # ------------------------------------------------------------------
    def sayatan_bor(self):
        self._aman("membuat sayatan bor", self._sayatan_bor)

    def _sayatan_bor(self):
        garis = self._pilih_layer("Layer garis sayatan A-A':",
            lambda l: isinstance(l, QgsVectorLayer)
            and l.geometryType() == QgsWkbTypes.LineGeometry)
        if garis is None:
            self._tulis_output(
                "Butuh layer garis sayatan. Buat layer garis, gambar satu garis "
                "A ke A' melintasi titik bor, lalu klik lagi.")
            return
        bor = self._pilih_layer("Layer titik bor:",
            lambda l: isinstance(l, QgsVectorLayer)
            and l.geometryType() == QgsWkbTypes.PointGeometry)
        if bor is None:
            self._tulis_output(
                "Butuh layer titik bor. Format: satu fitur per interval litologi, "
                "titik XY sama untuk bor yang sama, field nama bor, elevasi collar, "
                "litologi, dan tebal interval (m), urut dari atas ke bawah.")
            return
        f_nama = self._pilih_field(bor, "Field nama bor:")
        f_elev = self._pilih_field(bor, "Field elevasi collar (m):", True)
        f_lito = self._pilih_field(bor, "Field litologi:")
        f_tebal = self._pilih_field(bor, "Field tebal interval (m):", True)
        if None in (f_nama, f_elev, f_lito, f_tebal):
            return
        feat_garis = next(garis.getFeatures(), None)
        if feat_garis is None:
            self._tulis_output("Layer garis sayatan kosong.")
            return
        geom_garis = feat_garis.geometry()
        # Kelompokkan interval per bor, urutan sesuai urutan fitur
        bor_dict = {}
        for f in bor.getFeatures():
            if not f.geometry() or f.geometry().isEmpty():
                continue
            try:
                elev = float(f[f_elev]); tebal = float(f[f_tebal])
            except (TypeError, ValueError):
                continue
            nama = str(f[f_nama])
            titik = f.geometry().asPoint()
            jarak = geom_garis.lineLocatePoint(f.geometry())
            entri = bor_dict.setdefault(nama, {
                "nama": nama, "jarak": jarak, "elev": elev, "interval": []})
            entri["interval"].append((str(f[f_lito]), tebal))
        daftar = sorted(bor_dict.values(), key=lambda b: b["jarak"])
        if len(daftar) < 2:
            self._tulis_output(
                "Minimal 2 bor untuk korelasi sayatan, ditemukan {}. "
                "Cek field elevasi/tebal harus numerik.".format(len(daftar)))
            return
        path, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(), "Simpan penampang sayatan A-A'",
            "sayatan_AA.png", "PNG (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        cara = self._gambar_sayatan(daftar, path)
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self._tulis_output(
            "Sayatan A-A' dibuat ({}) dari {} bor: {}.\nFile: {}\n"
            "Perlapisan diinterpolasi lurus antar bor sejenis urutan interval; "
            "cek lagi korelasinya secara geologi sebelum dipakai.".format(
                cara, len(daftar),
                ", ".join(b["nama"] for b in daftar), path))

    @staticmethod
    def _batas_bor(b):
        """Daftar (litologi, elev_atas, elev_bawah) dari collar ke bawah."""
        hasil, z = [], b["elev"]
        for lito, tebal in b["interval"]:
            hasil.append((lito, z, z - tebal))
            z -= tebal
        return hasil

    # Warna tetap per nama litologi (keyword dicocokkan lowercase).
    _WARNA_LITOLOGI = [
        (("batubara", "coal"), "#111111"),
        (("limonit", "limonite"), "#b5651d"),
        (("saprolit", "saprolite"), "#e3c878"),
        (("bedrock", "batuan dasar", "basement"), "#8d8d8d"),
        (("sandstone", "batupasir", "batu pasir"), "#f2d16b"),
        (("mudstone", "batulumpur", "batu lumpur"), "#4e9b47"),
        (("siltstone", "batulanau", "batu lanau"), "#7fb069"),
        (("claystone", "batulempung", "batu lempung", "clay"), "#a67c52"),
        (("shale", "serpih"), "#5b7c99"),
        (("laterit", "laterite"), "#c1440e"),
        (("topsoil", "soil", "tanah"), "#8b5a2b"),
        (("overburden",), "#d9a441"),
        (("interburden",), "#b8a88a"),
        (("waste",), "#999999"),
        (("ore", "bijih"), "#d97706"),
    ]
    _PALET_CADANGAN = ["#4e79a7", "#59a14f", "#e15759", "#b07aa1",
                       "#f28e2b", "#76b7b2", "#9c755f", "#bab0ac",
                       "#c9a227", "#7a4a21"]

    def _warna_litologi(self, daftar):
        """Warna konsisten per litologi: palet nama, fallback berputar."""
        warna = {}
        for b in daftar:
            for lito, _tebal in b["interval"]:
                if lito in warna:
                    continue
                nama = lito.strip().lower()
                cocok = None
                for keywords, hex_warna in self._WARNA_LITOLOGI:
                    if any(k in nama for k in keywords):
                        cocok = hex_warna
                        break
                if cocok is None:
                    cocok = self._PALET_CADANGAN[
                        len(warna) % len(self._PALET_CADANGAN)]
                warna[lito] = cocok
        return warna

    @staticmethod
    def _unit_korelasi(lap1, lap2):
        """Satukan urutan interval dua bor jadi unit korelasi bersama.

        Interval dipasangkan per litologi + urutan kemunculan.
        Unit yang absen di satu bor diberi tebal nol pada elevasi
        sisipan di bor itu (menipis/pinch-out di titik bor), sehingga
        batas lapisan bersama menutup tanpa celah putih.
        Hasil: daftar (litologi, atas1, bawah1, atas2, bawah2).
        """
        def berkunci(lap):
            hitung, hasil = {}, []
            for lito, atas, bawah in lap:
                kunci_dasar = lito.strip().lower()
                hitung[kunci_dasar] = hitung.get(kunci_dasar, 0) + 1
                hasil.append(((kunci_dasar, hitung[kunci_dasar]),
                              lito, atas, bawah))
            return hasil

        kiri, kanan = berkunci(lap1), berkunci(lap2)
        peta_kiri = {k: (lito, atas, bawah) for k, lito, atas, bawah in kiri}
        peta_kanan = {k: (lito, atas, bawah)
                      for k, lito, atas, bawah in kanan}
        # Gabung urutan: urutan kiri, sisipkan unit kanan yang baru
        # sesudah tetangga sebelumnya yang sudah ada.
        urutan = [k for k, _l, _a, _b in kiri]
        for i, (kunci, _l, _a, _b) in enumerate(kanan):
            if kunci in urutan:
                continue
            posisi = 0
            for j in range(i - 1, -1, -1):
                if kanan[j][0] in urutan:
                    posisi = urutan.index(kanan[j][0]) + 1
                    break
            urutan.insert(posisi, kunci)

        def elevasi_sisipan(peta, lap, idx):
            for j in range(idx - 1, -1, -1):
                if urutan[j] in peta:
                    return peta[urutan[j]][2]  # bawah unit di atasnya
            for j in range(idx + 1, len(urutan)):
                if urutan[j] in peta:
                    return peta[urutan[j]][1]  # atas unit di bawahnya
            return lap[0][1] if lap else 0.0

        hasil = []
        for idx, kunci in enumerate(urutan):
            if kunci in peta_kiri:
                lito, atas1, bawah1 = peta_kiri[kunci]
            else:
                lito = peta_kanan[kunci][0]
                atas1 = bawah1 = elevasi_sisipan(peta_kiri, lap1, idx)
            if kunci in peta_kanan:
                _l, atas2, bawah2 = peta_kanan[kunci]
            else:
                atas2 = bawah2 = elevasi_sisipan(peta_kanan, lap2, idx)
            hasil.append((lito, atas1, bawah1, atas2, bawah2))
        return hasil

    def _gambar_sayatan(self, daftar, path):
        lito_warna = self._warna_litologi(daftar)
        x0 = min(b["jarak"] for b in daftar)
        x1 = max(b["jarak"] for b in daftar)
        z_atas = max(b["elev"] for b in daftar)
        z_bawah = min(self._batas_bor(b)[-1][2] for b in daftar)
        rentang_x = max(x1 - x0, 1.0)
        rentang_z = max(z_atas - z_bawah, 1.0)
        # Lebar kolom log bor di sumbu jarak (m).
        lebar_kolom = rentang_x * 0.012
        # Perkiraan exaggeration vertikal pada figur 16x7 inci
        # (area sumbu kira-kira 12,3 x 5,0 inci setelah legenda).
        exaggeration = (5.0 / rentang_z) / (12.3 / rentang_x)
        # Skala nominal bila dicetak A3 landscape (area gambar
        # kira-kira 32 x 13 cm).
        skala_h = rentang_x * 100.0 / 32.0
        skala_v = rentang_z * 100.0 / 13.0
        teks_skala = (
            "Panjang sayatan: {:.0f} m | Rentang elevasi: {:.0f} m\n"
            "Skala horizontal kira-kira 1:{:,.0f} | "
            "Skala vertikal kira-kira 1:{:,.0f} (cetak A3)\n"
            "Vertical exaggeration kira-kira {:.1f}x"
        ).format(rentang_x, rentang_z, skala_h, skala_v, exaggeration)

        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            from matplotlib.patches import Patch, Polygon as MplPolygon
            from matplotlib.patches import Rectangle as MplRectangle

            fig, ax = plt.subplots(figsize=(16, 7))

            # 1) Perlapisan berwarna menyambung antar bor.
            for i in range(len(daftar) - 1):
                b1, b2 = daftar[i], daftar[i + 1]
                for lito, atas1, bawah1, atas2, bawah2 in \
                        self._unit_korelasi(self._batas_bor(b1),
                                            self._batas_bor(b2)):
                    ax.add_patch(MplPolygon(
                        [(b1["jarak"], atas1), (b2["jarak"], atas2),
                         (b2["jarak"], bawah2), (b1["jarak"], bawah1)],
                        closed=True, facecolor=lito_warna[lito],
                        edgecolor="black", linewidth=0.6, zorder=1))

            # 2) Garis permukaan (collar) menyambung antar bor.
            ax.plot([b["jarak"] for b in daftar],
                    [b["elev"] for b in daftar],
                    color="black", linewidth=1.4, zorder=3)

            # 3) Kolom log bor vertikal + label di tiap bor.
            for b in daftar:
                for lito, z_top, z_bot in self._batas_bor(b):
                    ax.add_patch(MplRectangle(
                        (b["jarak"] - lebar_kolom / 2.0, z_bot),
                        lebar_kolom, z_top - z_bot,
                        facecolor=lito_warna[lito],
                        edgecolor="black", linewidth=0.8, zorder=4))
                    if z_top - z_bot >= rentang_z * 0.05:
                        ax.annotate(
                            "{:.1f} m".format(z_top - z_bot),
                            (b["jarak"] + lebar_kolom, (z_top + z_bot) / 2.0),
                            fontsize=7, va="center", zorder=5)
                kedalaman = b["elev"] - self._batas_bor(b)[-1][2]
                ax.annotate(
                    "{}\nCollar {:.1f} m".format(b["nama"], b["elev"]),
                    (b["jarak"], b["elev"]),
                    textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=9, fontweight="bold", zorder=5)
                ax.annotate(
                    "TD {:.1f} m".format(kedalaman),
                    (b["jarak"], self._batas_bor(b)[-1][2]),
                    textcoords="offset points", xytext=(0, -14),
                    ha="center", fontsize=8, zorder=5)

            ax.set_xlim(x0 - rentang_x * 0.04, x1 + rentang_x * 0.04)
            ax.set_ylim(z_bawah - rentang_z * 0.10,
                        z_atas + rentang_z * 0.16)
            ax.set_xlabel("Jarak sepanjang sayatan A-A' (m)")
            ax.set_ylabel("Elevasi (m)")
            ax.set_title("Penampang Korelasi Bor A-A'",
                         fontsize=15, fontweight="bold", pad=28)
            ax.text(0.0, 1.04, "A", transform=ax.transAxes,
                    fontsize=16, fontweight="bold")
            ax.text(1.0, 1.04, "A'", transform=ax.transAxes,
                    fontsize=16, fontweight="bold", ha="right")
            ax.grid(True, alpha=0.3, zorder=0)
            ax.legend(
                handles=[Patch(facecolor=c, edgecolor="black", label=l)
                         for l, c in lito_warna.items()],
                title="Legenda Litologi", loc="upper left",
                bbox_to_anchor=(1.01, 1.0), fontsize=9)
            fig.text(0.01, 0.01, teks_skala, fontsize=8, va="bottom")
            fig.tight_layout(rect=(0, 0.06, 0.86, 1.0))
            fig.savefig(path, dpi=200)
            plt.close(fig)
            return "matplotlib"
        except Exception:
            pass

        # Fallback QImage/QPainter (matplotlib tidak ada).
        lebar, tinggi = 2000, 1000
        img = QImage(lebar, tinggi, QImage.Format_RGB32)
        img.fill(QColor("white"))
        painter = QPainter(img)
        kiri, kanan, atas, bawah = 110, lebar - 340, 130, tinggi - 170

        def px(x):
            return kiri + (x - x0) / rentang_x * (kanan - kiri)

        def py(z):
            return atas + (z_atas - z) / rentang_z * (bawah - atas)

        # Perlapisan menyambung antar bor.
        for i in range(len(daftar) - 1):
            b1, b2 = daftar[i], daftar[i + 1]
            for lito, atas1, bawah1, atas2, bawah2 in \
                    self._unit_korelasi(self._batas_bor(b1),
                                        self._batas_bor(b2)):
                poly = QPolygonF([
                    QPointF(px(b1["jarak"]), py(atas1)),
                    QPointF(px(b2["jarak"]), py(atas2)),
                    QPointF(px(b2["jarak"]), py(bawah2)),
                    QPointF(px(b1["jarak"]), py(bawah1))])
                painter.setBrush(QColor(lito_warna[lito]))
                painter.setPen(QPen(QColor("black"), 1))
                painter.drawPolygon(poly)

        # Garis permukaan + kolom log bor + label.
        painter.setPen(QPen(QColor("black"), 2))
        for i in range(len(daftar) - 1):
            painter.drawLine(
                int(px(daftar[i]["jarak"])), int(py(daftar[i]["elev"])),
                int(px(daftar[i + 1]["jarak"])),
                int(py(daftar[i + 1]["elev"])))
        lebar_px = max(int(lebar_kolom / rentang_x * (kanan - kiri)), 8)
        for b in daftar:
            for lito, z_top, z_bot in self._batas_bor(b):
                painter.setBrush(QColor(lito_warna[lito]))
                painter.setPen(QPen(QColor("black"), 1))
                painter.drawRect(
                    int(px(b["jarak"]) - lebar_px / 2), int(py(z_top)),
                    lebar_px, max(int(py(z_bot) - py(z_top)), 1))
            kedalaman = b["elev"] - self._batas_bor(b)[-1][2]
            painter.setPen(QPen(QColor("black"), 1))
            painter.drawText(int(px(b["jarak"])) - 30,
                             int(py(b["elev"])) - 24, b["nama"])
            painter.drawText(int(px(b["jarak"])) - 45,
                             int(py(b["elev"])) - 8,
                             "Collar {:.1f} m".format(b["elev"]))
            painter.drawText(int(px(b["jarak"])) - 30,
                             int(py(self._batas_bor(b)[-1][2])) + 18,
                             "TD {:.1f} m".format(kedalaman))

        # Judul, label A/A', sumbu sederhana, legenda, skala.
        painter.setPen(QPen(QColor("black"), 2))
        painter.drawText(kiri, 45, "Penampang Korelasi Bor A-A'")
        painter.drawText(kiri, 95, "A")
        painter.drawText(kanan - 25, 95, "A'")
        painter.drawText(kiri, bawah + 30,
                         "Jarak sepanjang sayatan A-A' (m)")
        painter.drawText(15, atas - 10, "Elevasi (m)")
        for z in (z_bawah, (z_bawah + z_atas) / 2.0, z_atas):
            painter.drawText(35, int(py(z)) + 4, "{:.0f}".format(z))
        x_leg = kanan + 40
        y_leg = atas
        painter.drawText(x_leg, y_leg - 15, "Legenda Litologi")
        for lito, warna in lito_warna.items():
            painter.setBrush(QColor(warna))
            painter.setPen(QPen(QColor("black"), 1))
            painter.drawRect(x_leg, y_leg, 24, 16)
            painter.drawText(x_leg + 32, y_leg + 14, lito)
            y_leg += 28
        for i, baris in enumerate(teks_skala.splitlines()):
            painter.drawText(kiri, tinggi - 70 + i * 20, baris)
        painter.end()
        img.save(path, "PNG")
        return "QImage (matplotlib tidak ada)"


    # ------------------------------------------------------------------
    # 10. Geostatistik dasar
    # ------------------------------------------------------------------
    def geostatistik(self):
        self._aman("geostatistik dasar", self._geostatistik)

    def _geostatistik(self):
        layer = self._layer_aktif()
        if layer is None:
            return
        if not isinstance(layer, QgsVectorLayer) or \
                layer.geometryType() != QgsWkbTypes.PointGeometry:
            self._tulis_output("Layer aktif harus layer titik untuk geostatistik.")
            return
        field = self._pilih_field(layer, "Field numerik (mis. kadar Ni):", True)
        if field is None:
            return
        titik = []
        for f in layer.getFeatures():
            if not f.geometry() or f.geometry().isEmpty():
                continue
            try:
                nilai = float(f[field])
            except (TypeError, ValueError):
                continue
            p = f.geometry().asPoint()
            titik.append((p.x(), p.y(), nilai))
        if len(titik) < 3:
            self._tulis_output("Data titik numerik kurang dari 3, statistik tidak bermakna.")
            return
        nilai = [t[2] for t in titik]
        mean = statistics.fmean(nilai)
        stdev = statistics.stdev(nilai) if len(nilai) > 1 else 0.0
        cv = stdev / mean if mean != 0 else float("nan")
        diag = math.hypot(layer.extent().width(), layer.extent().height())
        lebar_lag, ok = QInputDialog.getDouble(
            self.iface.mainWindow(), "IanTools",
            "Lebar lag variogram (m):", max(diag / 10.0, 1.0), 0.1, 1e7, 2)
        if not ok:
            return
        maks_lag = diag / 2.0
        n_bin = max(int(maks_lag // lebar_lag), 1)
        jumlah = [0.0] * n_bin
        pasangan = [0] * n_bin
        data = titik[:2000]
        for i in range(len(data)):
            xi, yi, zi = data[i]
            for j in range(i + 1, len(data)):
                xj, yj, zj = data[j]
                h = math.hypot(xi - xj, yi - yj)
                b = int(h // lebar_lag)
                if 0 <= b < n_bin:
                    jumlah[b] += 0.5 * (zi - zj) ** 2
                    pasangan[b] += 1
        baris = [
            "Geostatistik '{}' field '{}'".format(layer.name(), field),
            "n={} min={:.4g} max={:.4g} mean={:.4g} median={:.4g} "
            "stdev={:.4g} CV={:.3f}".format(
                len(nilai), min(nilai), max(nilai), mean,
                statistics.median(nilai), stdev, cv),
            "Variogram eksperimental isotropik (lag {} m):".format(lebar_lag),
            "lag_tengah_m  gamma  n_pasangan",
        ]
        csv_baris = []
        for b in range(n_bin):
            tengah = (b + 0.5) * lebar_lag
            gamma = jumlah[b] / pasangan[b] if pasangan[b] else float("nan")
            baris.append("{:.1f}  {:.5g}  {}".format(tengah, gamma, pasangan[b]))
            csv_baris.append([tengah, gamma, pasangan[b]])
        if len(titik) > 2000:
            baris.append("Catatan: variogram dihitung dari 2000 titik pertama.")
        self._tulis_output("\n".join(baris))
        path, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(), "Simpan variogram CSV (batal = tidak simpan)",
            "variogram_{}.csv".format(field), "CSV (*.csv)")
        if path:
            with open(path, "w", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["lag_tengah_m", "gamma", "n_pasangan"])
                w.writerows(csv_baris)
            self._tulis_output("\n".join(baris) + "\nCSV tersimpan: " + path)

