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
                          (peta + judul + legenda otomatis + peta inset
                          overview + skala batang + panah utara teks).
5. Layout peta formal   : print layout A3 landscape, panel peta kiri
                          grid ganda UTM meter + geografis DMS, panel
                          kanan berkotak per bagian (judul, kompas
                          bintang U/B/T/S + skala, sistem referensi,
                          legenda layer pilihan, tabel tonase opsional,
                          insert peta, informasi/footer + logo).
                          Jenis peta dipilih dulu: kontur/topografi,
                          kemajuan tambang/sequence, kelas lereng,
                          DAS, geologi, atau umum.
6. Zona UTM             : zona UTM + EPSG dari centroid layer aktif;
                          koordinat meter tanpa CRS benar ditawari
                          pilihan daerah Indonesia (koordinat meter
                          saja tidak bisa menentukan zona).
7. Kontur + Van Zuidam  : kontur mayor/minor berlabel + kelas lereng
                          Van Zuidam dari DEM. DEM geografis (derajat)
                          di-warp ke UTM meter setempat sebelum slope
                          persen dihitung, dan simbologi kelas lereng
                          paletted hijau-kuning-merah dipasang otomatis.
8. Analisis DAS         : watershed dari DEM (butuh GRASS); ada
                          peringatan ukuran raster, clip ke extent
                          canvas atau layer vektor pilihan (mis. WIUP)
                          + resample (default 30 m), dialog progres
                          yang bisa dibatalkan.
9. Sayatan A-A'         : penampang korelasi bor berwarna menyambung
                          antar bor + kolom log bor + legenda litologi.
10. Geostatistik dasar  : statistik + variogram eksperimental isotropik.
11. Unduh DEM area layer: unduh tile DEM Copernicus GLO-30 (30 m)
                          publik dari AWS yang menutupi extent layer
                          aktif + buffer, lalu clip dan tambah ke
                          project. Ini BUKAN DEMNAS BIG (DEMNAS perlu
                          unduh manual dari situs BIG).
"""

import csv
import datetime
import math
import re
import statistics
import os
import traceback
import urllib.error
import urllib.request

from PyQt5.QtCore import Qt, QUrl
from PyQt5.QtGui import (
    QColor,
    QDesktopServices,
    QFont,
    QFontMetricsF,
    QIcon,
    QImage,
    QPainter,
    QPen,
    QPolygonF,
)
from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from qgis.core import (
    QgsApplication,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
    QgsGeometry,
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

try:
    from qgis.core import QgsLegendStyle
except ImportError:  # enum gaya legenda beda di QGIS lama
    QgsLegendStyle = None

try:
    from qgis.core import QgsFillSymbol, QgsLayoutItemPicture
except ImportError:  # API beda di QGIS lama
    QgsFillSymbol = None
    QgsLayoutItemPicture = None

try:
    from qgis.core import QgsProcessingFeedback
except ImportError:
    QgsProcessingFeedback = None

try:
    from qgis.core import QgsPalettedRasterRenderer
except ImportError:  # API symbology raster beda di QGIS lama
    QgsPalettedRasterRenderer = None

try:
    from qgis.core import QgsProcessingParameterDefinition
except ImportError:
    QgsProcessingParameterDefinition = None

try:
    from qgis.core import (
        QgsLineSymbol,
        QgsPalLayerSettings,
        QgsRuleBasedRenderer,
        QgsTextBufferSettings,
        QgsTextFormat,
        QgsVectorLayerSimpleLabeling,
    )
except ImportError:  # API symbology/labeling beda di QGIS lama
    QgsLineSymbol = None
    QgsPalLayerSettings = None
    QgsRuleBasedRenderer = None
    QgsTextBufferSettings = None
    QgsTextFormat = None
    QgsVectorLayerSimpleLabeling = None
from qgis.gui import QgsMapCanvas


def _fmt_angka(nilai):
    """Format angka interval: 50.0 -> '50', 2.5 -> '2.5'."""
    nilai = float(nilai)
    if nilai == int(nilai):
        return str(int(nilai))
    return "{:g}".format(nilai)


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
            ("7. Kontur Mayor/Minor + Van Zuidam", self.plugin.kontur_van_zuidam),
            ("8. Analisis DAS (Watershed)", self.plugin.analisis_das),
            ("9. Sayatan A-A' + Korelasi Bor", self.plugin.sayatan_bor),
            ("10. Geostatistik Dasar", self.plugin.geostatistik),
            ("11. Unduh DEM Area Layer", self.plugin.unduh_dem),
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

    # Daerah tambang umum Indonesia -> (zona UTM, belahan). Dipakai
    # hanya sebagai petunjuk lokasi dari pengguna: koordinat meter
    # saja tidak bisa menentukan zona, karena angka X/Y yang sama
    # ada di semua zona. Daerah yang membentang melewati batas zona
    # atau khatulistiwa dipecah jadi entri terpisah.
    DAERAH_UTM = [
        ("Bangka — 48S", 48, "S"),
        ("Belitung — 48S", 48, "S"),
        ("Sumatera Selatan — 48S", 48, "S"),
        ("Lampung — 48S", 48, "S"),
        ("Jawa Barat — 48S", 48, "S"),
        ("Jawa Timur — 49S", 49, "S"),
        ("Kalimantan Selatan/Timur — 50S", 50, "S"),
        ("NTB (Lombok/Sumbawa) — 50S", 50, "S"),
        ("Sulawesi Tengah/Tenggara — 51S", 51, "S"),
        ("Sulawesi Utara — 51N", 51, "N"),
        ("NTT (Flores/Timor) — 51S", 51, "S"),
        ("Halmahera utara — 52N", 52, "N"),
        ("Halmahera selatan — 52S", 52, "S"),
        ("Papua barat — 52S", 52, "S"),
        ("Papua tengah — 53S", 53, "S"),
        ("Papua timur — 54S", 54, "S"),
    ]

    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(os.path.abspath(__file__))
        self.actions = []
        self.toolbar = None
        self.dock = None

    # ------------------------------------------------------------------
    # Setup / teardown plugin
    # ------------------------------------------------------------------
    def _icon(self, nama):
        path = os.path.join(self.plugin_dir, "icons", nama)
        if os.path.exists(path):
            return QIcon(path)
        fallback = os.path.join(self.plugin_dir, "icon.png")
        return QIcon(fallback) if os.path.exists(fallback) else QIcon()

    def initGui(self):

        self.toolbar = self.iface.addToolBar("IanTools")
        self.toolbar.setObjectName("IanToolsToolbar")

        self._tambah_action(
            self._icon("panel.png"),
            "IanTools: buka panel",
            self.toggle_dock,
            "Buka/tutup panel IanTools",
        )
        self._tambah_action(
            self._icon("info.png"),
            "Info layer aktif",
            self.info_layer_aktif,
            "Tampilkan nama, CRS, dan jumlah fitur layer aktif",
        )
        self._tambah_action(
            self._icon("zoom.png"),
            "Zoom ke layer aktif",
            self.zoom_layer_aktif,
            "Fokuskan canvas ke extent layer aktif",
        )
        self._tambah_action(
            self._icon("export.png"),
            "Export layer ke GeoPackage",
            self.export_geopackage,
            "Export layer aktif ke file GeoPackage (.gpkg)",
        )
        self._tambah_action(
            self._icon("layout_sederhana.png"),
            "Buat layout peta sederhana",
            self.buat_layout,
            "Buat print layout dari tampilan canvas saat ini",
        )
        self._tambah_action(
            self._icon("layout_formal.png"),
            "Buat layout peta formal",
            self.buat_layout_formal,
            "Buat print layout A3 formal dari layer project",
        )

        for ikon, teks, cb, tip in [
            ("utm.png", "Zona UTM layer aktif", self.zona_utm, "Hitung zona UTM dari centroid layer aktif"),
            ("kontur.png", "Kontur mayor/minor + kelas lereng Van Zuidam", self.kontur_van_zuidam, "Kontur mayor/minor berlabel dan kelas lereng dari DEM aktif"),
            ("das.png", "Analisis DAS", self.analisis_das, "Watershed dari DEM aktif (GRASS/SAGA)"),
            ("sayatan.png", "Sayatan A-A' + korelasi bor", self.sayatan_bor, "Penampang perlapisan sepanjang garis sayatan"),
            ("geostatistik.png", "Geostatistik dasar", self.geostatistik, "Statistik dan variogram eksperimental"),
            ("dem.png", "Unduh DEM area layer", self.unduh_dem, "Unduh DEM Copernicus GLO-30 (30 m) untuk extent layer aktif + buffer"),
        ]:
            self._tambah_action(self._icon(ikon), teks, cb, tip)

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
    # Helper layout: legenda, inset overview, skala batang
    # ------------------------------------------------------------------
    @staticmethod
    def _angka_bulat_bagus(nilai):
        """Bulatkan ke 1/2/5 x 10^n terdekat secara logaritmik
        (interval grid/skala; mis. 1125 -> 1000, 800 -> 1000)."""
        if nilai <= 0:
            return 1000.0
        pangkat = math.floor(math.log10(nilai))
        kandidat = [k * (10 ** pangkat) for k in (1, 2, 5, 10)]
        return float(min(
            kandidat,
            key=lambda k: abs(math.log10(k / nilai)),
        ))

    @staticmethod
    def _hitung_baris_legenda(layer_legenda=None):
        """Perkiraan baris legenda dari layer pilihan + kelasnya.

        Tanpa pilihan eksplisit, layer tercentang/terlihat dipakai.
        Layer satu simbol = 1 baris; layer berkelas = judul layer +
        satu baris per kelas. Dipakai memilih ukuran font legenda
        sebelum item dibuat, agar tidak meluber ke insert peta.
        """
        project = QgsProject.instance()
        baris = 0
        if layer_legenda is not None:
            layers = list(layer_legenda)
        else:
            try:
                node_layers = project.layerTreeRoot().findLayers()
            except Exception:
                node_layers = []
            layers = []
            for node in node_layers:
                try:
                    if not node.itemVisibilityChecked():
                        continue
                    layer = node.layer()
                except Exception:
                    layer = None
                if layer is not None:
                    layers.append(layer)
            if not layers:
                layers = list(project.mapLayers().values())
        for layer in layers:
            jumlah_kelas = 1
            try:
                renderer = layer.renderer()
            except Exception:
                renderer = None
            if renderer is not None:
                for nama_metode in ("legendSymbolItems",
                                    "legendSymbologyItems",
                                    "classes"):
                    metode = getattr(renderer, nama_metode, None)
                    if metode is None:
                        continue
                    try:
                        hasil = metode()
                        if hasil:
                            jumlah_kelas = max(1, len(hasil))
                            break
                    except Exception:
                        pass
            baris += jumlah_kelas + (1 if jumlah_kelas > 1 else 0)
        return max(1, baris)

    def _tambah_legenda(self, layout, item_peta, x, y, lebar, tinggi,
                        judul="Legenda", bingkai=True, serif=False,
                        kolom=1, ukuran_font=None, layer_legenda=None):
        """Legenda otomatis satu kolom, tinggi mengikuti isi.

        `tinggi` adalah tinggi maksimum yang boleh dipakai. Font dan
        simbol dikecilkan bertahap bila isi terukur (adjustBoxSize)
        melewati maksimum itu, jadi legenda tidak meluber menimpa
        item di bawahnya. Tinggi akhir dibaca pemanggil dari
        legenda.sizeWithUnits().height().
        """
        legenda = QgsLayoutItemLegend(layout)
        legenda.setTitle(judul)
        legenda.setLinkedMap(item_peta)
        legenda.setFrameEnabled(bingkai)
        if not bingkai:
            self._panggil_aman(legenda, "setBackgroundEnabled", False)
        # Satu kolom selalu: dua kolom membuat kelas Van Zuidam +
        # kontur meluber keluar panel kanan (screenshot Arsan).
        self._panggil_aman(legenda, "setColumnCount", max(1, kolom))
        self._panggil_aman(legenda, "setEqualColumnWidth", False)
        self._panggil_aman(legenda, "setSplitLayer", False)
        self._panggil_aman(legenda, "setResizeToContents", True)
        self._panggil_aman(legenda, "setBoxSpace", 1.0)
        self._panggil_aman(legenda, "setColumnSpace", 2.0)
        try:
            # Pilihan layer eksplisit harus bertahan: model legenda
            # tidak boleh auto-update balik ke semua layer project.
            legenda.setAutoUpdateModel(layer_legenda is None)
        except Exception:
            pass
        try:
            legenda.setLegendFilterByMapEnabled(False)
        except Exception:
            pass
        if layer_legenda is not None:
            # Buang node layer yang tidak dipilih pengguna dari model
            # legenda saja; layer di peta utama tidak diubah.
            dipilih = {layer.id() for layer in layer_legenda}
            try:
                akar = legenda.model().rootGroup()
                for layer in QgsProject.instance().mapLayers().values():
                    if layer.id() in dipilih:
                        continue
                    node = akar.findLayer(layer.id())
                    if node is not None and node.parent() is not None:
                        node.parent().removeChildNode(node)
            except Exception:
                pass

        if ukuran_font is None:
            baris = self._hitung_baris_legenda(layer_legenda)
            if judul:
                baris += 1
            # Tinggi baris kira-kira 0,45 mm per pt font + spasi.
            ukuran_font = (tinggi / max(1, baris) - 1.0) / 0.45
            ukuran_font = max(6.5, min(10.0, ukuran_font))

        def terapkan_font(ukuran):
            if serif:
                for nama_gaya in ("Title", "Group", "Subgroup",
                                  "SymbolLabel"):
                    gaya = None
                    for kelas in (QgsLegendStyle,
                                  QgsLayoutItemLegend):
                        if kelas is None:
                            continue
                        gaya = getattr(kelas, nama_gaya, None)
                        if gaya is None:
                            gaya_enum = getattr(kelas, "Style", None)
                            if gaya_enum is not None:
                                gaya = getattr(
                                    gaya_enum, nama_gaya, None)
                        if gaya is not None:
                            break
                    if gaya is None:
                        continue
                    font = QFont("Times New Roman")
                    font.setPointSizeF(ukuran)
                    self._panggil_aman(
                        legenda, "setStyleFont", gaya, font)
            self._panggil_aman(
                legenda, "setSymbolHeight", max(2.4, ukuran * 0.36))
            self._panggil_aman(legenda, "setSymbolWidth", 6.0)
            self._panggil_aman(
                legenda, "setMaxSymbolSize", max(3.0, ukuran * 0.42))
            self._panggil_aman(legenda, "setLineSpacing", 0.8)

        layout.addLayoutItem(legenda)
        legenda.attemptMove(
            QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters))
        legenda.attemptResize(
            QgsLayoutSize(lebar, tinggi, QgsUnitTypes.LayoutMillimeters))

        # Ukur isi sebenarnya; kecilkan font sampai muat maksimum.
        tinggi_isi = tinggi
        ukuran = ukuran_font
        while True:
            terapkan_font(ukuran)
            for nama_metode in ("updateLegend", "adjustBoxSize"):
                metode = getattr(legenda, nama_metode, None)
                if metode is not None:
                    try:
                        metode()
                    except Exception:
                        pass
            try:
                tinggi_isi = legenda.sizeWithUnits().height()
            except Exception:
                tinggi_isi = tinggi
            if tinggi_isi <= tinggi or ukuran <= 6.5:
                break
            ukuran = max(6.5, ukuran - 0.5)

        tinggi_akhir = max(6.0, min(tinggi, tinggi_isi))
        legenda.attemptMove(
            QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters))
        legenda.attemptResize(
            QgsLayoutSize(
                lebar, tinggi_akhir, QgsUnitTypes.LayoutMillimeters))
        return legenda

    def _tambah_inset(self, layout, item_peta, extent, x, y, lebar, tinggi,
                      faktor=3.0, kotak_merah=False,
                      grid_geografis=False):
        """Peta inset extent `faktor`x lebih luas + kotak overview
        peta utama (merah bila kotak_merah, seperti insert peta)."""
        pusat = extent.center()
        extent_inset = QgsRectangle(
            pusat.x() - extent.width() * faktor / 2.0,
            pusat.y() - extent.height() * faktor / 2.0,
            pusat.x() + extent.width() * faktor / 2.0,
            pusat.y() + extent.height() * faktor / 2.0,
        )
        inset = QgsLayoutItemMap(layout)
        inset.setRect(x, y, lebar, tinggi)
        inset.setExtent(extent_inset)
        inset.setFrameEnabled(True)
        layout.addLayoutItem(inset)
        inset.attemptMove(
            QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters))
        inset.attemptResize(
            QgsLayoutSize(lebar, tinggi, QgsUnitTypes.LayoutMillimeters))
        if QgsLayoutItemMapOverview is not None:
            try:
                overview = QgsLayoutItemMapOverview("Overview", inset)
                overview.setLinkedMap(item_peta)
                # Overview harus di-enable eksplisit, kalau tidak
                # kotak posisi peta utama tidak digambar.
                try:
                    overview.setEnabled(True)
                except Exception:
                    pass
                if kotak_merah and QgsFillSymbol is not None:
                    try:
                        simbol = QgsFillSymbol.createSimple({
                            "color": "255,0,0,0",
                            "outline_color": "255,0,0",
                            "outline_width": "0.8",
                        })
                        overview.setFrameSymbol(simbol)
                    except Exception:
                        pass
                inset.overviews().addOverview(overview)
            except Exception:
                pass
        if grid_geografis and QgsLayoutItemMapGrid is not None:
            # Grid bujur/lintang kecil di tepi insert, seperti contoh.
            try:
                lebar_derajat = extent_inset.width()
                if lebar_derajat > 360:  # extent meter, kira-kira derajat
                    lebar_derajat = lebar_derajat / 111320.0
                # Interval jarang: maksimal kira-kira 3 garis melintasi
                # insert, label tidak bertumpuk di tepi sempit.
                interval = self._interval_derajat_minimum(
                    lebar_derajat / 3.0)
                grid = QgsLayoutItemMapGrid("Grid insert", inset)
                grid.setEnabled(True)
                grid.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
                grid.setIntervalX(interval)
                grid.setIntervalY(interval)
                grid.setAnnotationEnabled(True)
                grid.setAnnotationPrecision(
                    0 if interval >= 1 else 1 if interval >= 0.1 else 2)
                self._panggil_aman(
                    grid, "setAnnotationFrameDistance", 1.0)
                fmt = self._enum_grid(
                    "DecimalWithSuffix", "Decimal")
                if fmt is not None:
                    self._panggil_aman(grid, "setAnnotationFormat", fmt)
                gaya = self._enum_grid("FrameAnnotationsOnly")
                if gaya is not None:
                    self._panggil_aman(grid, "setStyle", gaya)
                font = QFont("Times New Roman")
                font.setPointSizeF(5.5)
                self._panggil_aman(grid, "setAnnotationFont", font)
                inset.grids().addGrid(grid)
            except Exception:
                pass
        return inset

    def _tambah_skala_batang(self, layout, item_peta, extent, x, y,
                             pembagi=20.0, segmen=4, gaya="Single Box",
                             satuan_per_segmen=None):
        """Skala batang; panjang segmen mengikuti lebar extent
        (dibulatkan 1/2/5 x 10^n) agar label angka tidak bertumpuk,
        atau satuan_per_segmen eksplisit bila diberikan."""
        skala = QgsLayoutItemScaleBar(layout)
        try:
            skala.setStyle(gaya)
        except Exception:
            skala.setStyle("Single Box")
        skala.setLinkedMap(item_peta)
        skala.setUnits(QgsUnitTypes.DistanceMeters)
        skala.setNumberOfSegments(segmen)
        skala.setNumberOfSegmentsLeft(0)
        skala.setUnitsPerSegment(
            satuan_per_segmen
            if satuan_per_segmen
            else self._angka_bulat_bagus(extent.width() / pembagi))
        skala.setUnitLabel("m")
        try:
            font = skala.font()
            font.setPointSize(8)
            skala.setFont(font)
        except Exception:
            pass
        try:
            skala.setLabelBarSize(2.5)
        except Exception:
            pass
        layout.addLayoutItem(skala)
        skala.attemptMove(
            QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters))
        return skala

    # ------------------------------------------------------------------
    # 4. Buat layout peta sederhana dari canvas
    # ------------------------------------------------------------------
    def buat_layout(self):
        project = QgsProject.instance()
        manager = project.layoutManager()

        nama_dasar = "Layout IanTools"
        nama = nama_dasar
        nomor = 1
        while manager.layoutByName(nama) is not None:
            nomor += 1
            nama = "{} {}".format(nama_dasar, nomor)

        layout = QgsPrintLayout(project)
        layout.setName(nama)
        layout.initializeDefaults()  # A4 landscape 297 x 210 mm

        canvas = self.iface.mapCanvas()
        extent = canvas.extent()

        # Geometri: peta utama kiri, panel kanan legenda + inset.
        # Peta 205 mm, panel kanan 67 mm, margin 10 mm.
        peta_x, peta_y, peta_lebar, peta_tinggi = 10.0, 22.0, 205.0, 162.0
        panel_x, panel_lebar = 220.0, 67.0

        item_peta = QgsLayoutItemMap(layout)
        item_peta.setRect(peta_x, peta_y, peta_lebar, peta_tinggi)
        item_peta.setExtent(extent)
        item_peta.setFrameEnabled(True)
        layout.addLayoutItem(item_peta)
        item_peta.attemptMove(
            QgsLayoutPoint(peta_x, peta_y, QgsUnitTypes.LayoutMillimeters))
        item_peta.attemptResize(
            QgsLayoutSize(peta_lebar, peta_tinggi,
                          QgsUnitTypes.LayoutMillimeters))

        layer = self.iface.activeLayer()
        judul_teks = "PETA {}".format(
            layer.name().upper() if layer is not None else "LOKASI")
        item_judul = QgsLayoutItemLabel(layout)
        item_judul.setText(judul_teks)
        font = item_judul.font()
        font.setPointSize(16)
        font.setBold(True)
        item_judul.setFont(font)
        item_judul.adjustSizeToText()
        layout.addLayoutItem(item_judul)
        item_judul.attemptMove(
            QgsLayoutPoint(10, 7, QgsUnitTypes.LayoutMillimeters))

        item_utara = QgsLayoutItemLabel(layout)
        item_utara.setText("U\n^")
        font_utara = item_utara.font()
        font_utara.setPointSize(14)
        font_utara.setBold(True)
        item_utara.setFont(font_utara)
        item_utara.adjustSizeToText()
        layout.addLayoutItem(item_utara)
        item_utara.attemptMove(
            QgsLayoutPoint(275, 5, QgsUnitTypes.LayoutMillimeters))

        # Legenda otomatis di panel kanan atas
        self._tambah_legenda(layout, item_peta, panel_x, peta_y,
                             panel_lebar, 82.0)

        # Peta inset overview di panel kanan bawah
        label_inset = QgsLayoutItemLabel(layout)
        label_inset.setText("Peta Inset")
        font_inset = label_inset.font()
        font_inset.setPointSize(10)
        font_inset.setBold(True)
        label_inset.setFont(font_inset)
        label_inset.setHAlign(Qt.AlignCenter)
        layout.addLayoutItem(label_inset)
        label_inset.attemptResize(
            QgsLayoutSize(panel_lebar, 6, QgsUnitTypes.LayoutMillimeters))
        label_inset.attemptMove(
            QgsLayoutPoint(panel_x, 108, QgsUnitTypes.LayoutMillimeters))
        self._tambah_inset(layout, item_peta, extent, panel_x, 115.0,
                           panel_lebar, 52.0)

        # Skala batang di bawah peta utama, jauh dari teks lain
        self._tambah_skala_batang(layout, item_peta, extent, 10.0, 190.0)

        manager.addLayout(layout)
        self.iface.openLayoutDesigner(layout)

        self._tulis_output(
            "Layout '{}' dibuat dari tampilan canvas, lengkap dengan "
            "legenda otomatis dan peta inset overview.\n"
            "Rapikan judul dan legenda di Layout Designer sebelum "
            "export PDF/gambar.".format(nama))

    # ------------------------------------------------------------------
    # 5. Buat layout peta formal A3 (template peta topografi)
    # ------------------------------------------------------------------
    @staticmethod
    def _panggil_aman(obj, nama_metode, *args):
        """Panggil metode API QGIS bila ada; kegagalan tidak fatal.

        API grid/layout beda antar versi QGIS, jadi fitur kosmetik
        (arah anotasi, gaya frame, dst.) tidak boleh membatalkan
        layout yang sudah jadi.
        """
        metode = getattr(obj, nama_metode, None)
        if metode is None:
            return False
        try:
            metode(*args)
            return True
        except Exception:
            return False

    @staticmethod
    def _enum_grid(*nama_kandidat):
        """Cari nilai enum QgsLayoutItemMapGrid dari beberapa nama.

        QGIS lama mengekspos enum datar (QgsLayoutItemMapGrid.Decimal),
        QGIS baru sebagian scoped (…AnnotationFormat.Decimal). Coba
        keduanya untuk tiap kandidat nama.
        """
        if QgsLayoutItemMapGrid is None:
            return None
        grup_enum = (
            "AnnotationFormat", "AnnotationPosition",
            "AnnotationDirection", "AnnotationDisplay", "Border",
            "GridStyle", "FrameStyle",
        )
        for nama in nama_kandidat:
            nilai = getattr(QgsLayoutItemMapGrid, nama, None)
            if nilai is not None:
                return nilai
            for grup in grup_enum:
                kelas = getattr(QgsLayoutItemMapGrid, grup, None)
                if kelas is not None:
                    nilai = getattr(kelas, nama, None)
                    if nilai is not None:
                        return nilai
        return None

    @staticmethod
    def _interval_derajat_bagus(target_derajat):
        """Interval grid geografis bulat (derajat) terdekat target."""
        kandidat = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)
        if target_derajat <= 0:
            return 0.5
        return min(
            kandidat,
            key=lambda k: abs(math.log10(k / target_derajat)),
        )

    @staticmethod
    def _interval_derajat_minimum(target_derajat):
        """Interval grid geografis bulat terkecil yang >= target.

        Dipakai grid insert: interval tidak boleh lebih rapat dari
        target, supaya jumlah label tepi tetap sedikit.
        """
        kandidat = (0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0)
        for nilai in kandidat:
            if nilai >= target_derajat:
                return nilai
        return kandidat[-1]

    @staticmethod
    def _interval_dms_bagus(target_detik):
        """Interval grid DMS bulat (detik busur) terdekat target.

        36 detik = 0,01 derajat, seperti contoh (105°0'36"E dst.).
        """
        kandidat = (1, 2, 5, 10, 15, 20, 30, 36, 60, 120, 180, 300,
                    600, 900, 1800, 3600)
        if target_detik <= 0:
            return 36.0
        return float(min(
            kandidat,
            key=lambda k: abs(math.log10(k / target_detik)),
        ))

    @staticmethod
    def _skala_bagus(skala_mentah):
        """Bulatkan skala peta ke 1/2/2,5/5 x 10^n di atas mentah,
        agar seluruh extent tetap masuk frame (mis. 25.000)."""
        if skala_mentah <= 0:
            return 25000.0
        pangkat = math.floor(math.log10(skala_mentah))
        dasar = skala_mentah / (10 ** pangkat)
        for kandidat in (1, 2, 2.5, 5, 10):
            if dasar <= kandidat:
                return kandidat * (10 ** pangkat)
        return 10 ** (pangkat + 1)

    def _label_layout(self, layout, teks, x, y, ukuran=10, tebal=False,
                      lebar=None, rata_tengah=False, serif=False,
                      tinggi=None):
        item = QgsLayoutItemLabel(layout)
        item.setText(teks)
        font = item.font()
        if serif:
            font.setFamily("Times New Roman")
        font.setPointSizeF(ukuran)
        font.setBold(tebal)
        item.setFont(font)
        if rata_tengah:
            item.setHAlign(Qt.AlignCenter)
        self._panggil_aman(item, "setVAlign", Qt.AlignTop)
        # Teks panjang membungkus di dalam lebar kotak, bukan
        # meluber keluar panel.
        self._panggil_aman(item, "setWordWrap", True)
        layout.addLayoutItem(item)
        if lebar:
            item.attemptResize(
                QgsLayoutSize(lebar, 10, QgsUnitTypes.LayoutMillimeters)
            )
        item.adjustSizeToText()
        if lebar:
            # Lebar tetap panel, tinggi mengikuti teks (atau eksplisit)
            tinggi_akhir = (
                tinggi if tinggi is not None
                else item.sizeWithUnits().height()
            )
            item.attemptResize(
                QgsLayoutSize(
                    lebar, tinggi_akhir,
                    QgsUnitTypes.LayoutMillimeters)
            )
        item.attemptMove(
            QgsLayoutPoint(x, y, QgsUnitTypes.LayoutMillimeters)
        )
        return item

    @staticmethod
    def _jumlah_baris_bungkus(teks, lebar_mm, ukuran_pt, serif=True):
        """Jumlah baris visual teks sesudah dibungkus selebar kotak.

        Diukur dengan QFontMetricsF (lebar kotak mm -> pt), kata per
        kata; kata tunggal yang lebih panjang dari kotak dihitung
        beberapa baris. Dipakai agar kotak judul cukup tinggi dan
        baris judul panjang tidak bertumpuk baris berikutnya.
        """
        font = QFont("Times New Roman" if serif else "Sans Serif")
        font.setPointSizeF(ukuran_pt)
        metrik = QFontMetricsF(font)
        lebar_pt = max(10.0, lebar_mm / 0.3528)
        total = 0
        for baris in teks.splitlines() or [""]:
            kata = baris.split()
            if not kata:
                total += 1
                continue
            baris_ini = 1
            lebar_ini = 0.0
            lebar_spasi = metrik.horizontalAdvance(" ")
            for satu in kata:
                lebar_kata = metrik.horizontalAdvance(satu)
                if lebar_kata > lebar_pt:
                    # Kata sangat panjang: pecah per lebar kotak.
                    pecahan = int(math.ceil(lebar_kata / lebar_pt))
                    if lebar_ini > 0:
                        baris_ini += 1
                        lebar_ini = 0.0
                    baris_ini += pecahan - 1
                    lebar_ini = lebar_kata - (pecahan - 1) * lebar_pt
                    continue
                tambahan = lebar_kata if lebar_ini == 0 else (
                    lebar_spasi + lebar_kata)
                if lebar_ini + tambahan > lebar_pt:
                    baris_ini += 1
                    lebar_ini = lebar_kata
                else:
                    lebar_ini += tambahan
            total += baris_ini
        return max(1, total)

    def _kotak_panel(self, layout, x, y, lebar, tinggi, teks="",
                     ukuran=8, latar=True):
        """Kotak berbingkai (panel/placeholder logo) dari label.

        latar=False untuk bingkai bagian yang digambar sesudah isi:
        hanya garis tepinya, isinya tidak tertutup putih.
        """
        item = self._label_layout(
            layout, teks, x, y, ukuran=ukuran, lebar=lebar,
            rata_tengah=True, serif=True, tinggi=tinggi,
        )
        item.setFrameEnabled(True)
        self._panggil_aman(item, "setFrameStrokeColor", QColor(0, 0, 0))
        self._panggil_aman(item, "setBackgroundEnabled", bool(latar))
        if latar:
            self._panggil_aman(
                item, "setBackgroundColor", QColor(255, 255, 255))
        if teks:
            self._panggil_aman(item, "setVAlign", Qt.AlignVCenter)
            self._panggil_aman(
                item, "setFontColor", QColor(120, 120, 120))
        return item

    def _tambah_panah_utara(self, layout, x, y, lebar, tinggi):
        """Panah utara dari SVG tertanam di plugin (icons/).

        Tidak lagi bergantung SVG bawaan instalasi QGIS dan tidak
        jatuh ke teks U: berkas panah_utara.svg (kompas bintang
        hitam-putih U/B/T/S) ikut di dalam
        ZIP plugin. Teks hanya darurat bila item gambar tidak ada.
        """
        if QgsLayoutItemPicture is not None:
            kandidat = [
                os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "icons", "panah_utara.svg"),
            ]
            try:
                akar = os.path.join(
                    QgsApplication.pkgDataPath(), "svg", "north_arrows")
                if os.path.isdir(akar):
                    kandidat.extend(sorted(
                        os.path.join(akar, nama)
                        for nama in os.listdir(akar)
                        if nama.lower().endswith((".svg", ".png"))
                    ))
            except Exception:
                pass
            for pilihan in kandidat:
                if not os.path.isfile(pilihan):
                    continue
                try:
                    gambar = QgsLayoutItemPicture(layout)
                    gambar.setPicturePath(pilihan)
                    layout.addLayoutItem(gambar)
                    gambar.attemptMove(QgsLayoutPoint(
                        x, y, QgsUnitTypes.LayoutMillimeters))
                    gambar.attemptResize(QgsLayoutSize(
                        lebar, tinggi, QgsUnitTypes.LayoutMillimeters))
                    return True
                except Exception:
                    continue
        self._label_layout(
            layout, "U\n^", x, y, ukuran=11,
            lebar=lebar, rata_tengah=True, serif=True, tinggi=tinggi,
        )
        return False

    def _atur_anotasi_grid(self, grid, posisi, ukuran_font):
        """Posisi/arah anotasi grid: atas-bawah horizontal,
        kiri-kanan vertikal (seperti contoh), semua sisi tampil."""
        font = QFont("Times New Roman", ukuran_font)
        self._panggil_aman(grid, "setAnnotationFont", font)
        self._panggil_aman(grid, "setAnnotationFrameDistance", 1.2)
        nilai_posisi = self._enum_grid(posisi)
        horizontal = self._enum_grid("Horizontal")
        vertikal = self._enum_grid("Vertical")
        tampil = self._enum_grid("ShowAll")
        for sisi, arah in (("Top", horizontal), ("Bottom", horizontal),
                           ("Left", vertikal), ("Right", vertikal)):
            nilai_sisi = self._enum_grid(sisi)
            if nilai_sisi is None:
                continue
            if nilai_posisi is not None:
                self._panggil_aman(
                    grid, "setAnnotationPosition",
                    nilai_posisi, nilai_sisi)
            if arah is not None:
                self._panggil_aman(
                    grid, "setAnnotationDirection", arah, nilai_sisi)
            if tampil is not None:
                self._panggil_aman(
                    grid, "setAnnotationDisplay", tampil, nilai_sisi)

    def _tambah_grid_ganda(self, item_peta, crs_utm, interval_m,
                           interval_detik):
        """Grid ganda contoh: garis + angka UTM meter di dalam tepi,
        anotasi geografis DMS di luar tepi dengan tick frame."""
        if QgsLayoutItemMapGrid is None:
            return "Grid tidak tersedia di versi QGIS ini."
        catatan = []
        # --- Grid UTM: garis dalam peta + angka meter ---
        try:
            grid_utm = QgsLayoutItemMapGrid("Grid UTM", item_peta)
            grid_utm.setEnabled(True)
            if crs_utm is not None and crs_utm.isValid():
                grid_utm.setCrs(crs_utm)
            grid_utm.setIntervalX(interval_m)
            grid_utm.setIntervalY(interval_m)
            grid_utm.setAnnotationEnabled(True)
            grid_utm.setAnnotationPrecision(0)
            fmt = self._enum_grid("Decimal")
            if fmt is not None:
                self._panggil_aman(
                    grid_utm, "setAnnotationFormat", fmt)
            gaya = self._enum_grid("Solid")
            if gaya is not None:
                self._panggil_aman(grid_utm, "setStyle", gaya)
            self._panggil_aman(grid_utm, "setGridLineWidth", 0.15)
            self._panggil_aman(
                grid_utm, "setGridLineColor", QColor(0, 0, 0))
            frame = self._enum_grid("LineBorder")
            if frame is not None:
                self._panggil_aman(grid_utm, "setFrameStyle", frame)
            self._atur_anotasi_grid(
                grid_utm, "InsideMapFrame", 8)
            item_peta.grids().addGrid(grid_utm)
            catatan.append(
                "grid UTM interval {:.0f} m".format(interval_m))
        except Exception:
            catatan.append("grid UTM gagal ditambahkan")
        # --- Grid geografis: anotasi DMS di luar, tick saja ---
        try:
            interval_derajat = interval_detik / 3600.0
            grid_geo = QgsLayoutItemMapGrid(
                "Grid geografis", item_peta)
            grid_geo.setEnabled(True)
            grid_geo.setCrs(
                QgsCoordinateReferenceSystem("EPSG:4326"))
            grid_geo.setIntervalX(interval_derajat)
            grid_geo.setIntervalY(interval_derajat)
            grid_geo.setAnnotationEnabled(True)
            grid_geo.setAnnotationPrecision(0)
            fmt = self._enum_grid(
                "DegreeMinuteSecondSuffix",
                "DegreeMinuteSecondWithSuffix",
                "DegreeMinuteSecond",
                "DegreeMinute",
            )
            if fmt is not None:
                self._panggil_aman(
                    grid_geo, "setAnnotationFormat", fmt)
            gaya = self._enum_grid("FrameAnnotationsOnly")
            if gaya is not None:
                self._panggil_aman(grid_geo, "setStyle", gaya)
            frame = self._enum_grid(
                "ExteriorTicks", "InteriorExteriorTicks")
            if frame is not None:
                self._panggil_aman(grid_geo, "setFrameStyle", frame)
            self._panggil_aman(grid_geo, "setTickLength", 2.0)
            self._atur_anotasi_grid(
                grid_geo, "OutsideMapFrame", 8)
            item_peta.grids().addGrid(grid_geo)
            catatan.append(
                "grid geografis DMS interval {:.0f} detik".format(
                    interval_detik))
        except Exception:
            catatan.append("grid geografis gagal ditambahkan")
        return ", ".join(catatan)

    def _pilih_layer_legenda(self, project):
        """Dialog checkbox layer yang masuk legenda.

        Default tercentang = layer yang sedang terlihat di panel
        Layers. Mengembalikan daftar layer terpilih (boleh kosong),
        atau None bila pengguna membatalkan.
        """
        terlihat = {}
        urutan = []
        try:
            for node in project.layerTreeRoot().findLayers():
                layer = node.layer()
                if layer is None or layer.id() in terlihat:
                    continue
                try:
                    terlihat[layer.id()] = bool(
                        node.itemVisibilityChecked())
                except Exception:
                    terlihat[layer.id()] = True
                urutan.append(layer)
        except Exception:
            pass
        for layer in project.mapLayers().values():
            if layer.id() not in terlihat:
                terlihat[layer.id()] = False
                urutan.append(layer)

        dialog = QDialog(self.iface.mainWindow())
        dialog.setWindowTitle("IanTools — Layer Legenda")
        dialog.resize(420, 420)
        tata = QVBoxLayout(dialog)
        tata.addWidget(QLabel(
            "Centang layer yang mau ditampilkan di legenda.\n"
            "Default: layer yang sedang terlihat. Layer di peta "
            "tidak diubah."))
        daftar = QListWidget(dialog)
        for layer in urutan:
            item = QListWidgetItem(layer.name(), daftar)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(
                Qt.Checked if terlihat.get(layer.id()) else Qt.Unchecked)
            item.setData(Qt.UserRole, layer.id())
        tata.addWidget(daftar)
        baris_tombol = QHBoxLayout()
        tombol_semua = QPushButton("Centang semua", dialog)
        tombol_bersih = QPushButton("Kosongkan", dialog)

        def atur_semua(keadaan):
            for i in range(daftar.count()):
                daftar.item(i).setCheckState(keadaan)

        tombol_semua.clicked.connect(
            lambda: atur_semua(Qt.Checked))
        tombol_bersih.clicked.connect(
            lambda: atur_semua(Qt.Unchecked))
        baris_tombol.addWidget(tombol_semua)
        baris_tombol.addWidget(tombol_bersih)
        tata.addLayout(baris_tombol)
        tombol = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel, dialog)
        tombol.accepted.connect(dialog.accept)
        tombol.rejected.connect(dialog.reject)
        tata.addWidget(tombol)
        if dialog.exec_() != QDialog.Accepted:
            return None
        per_id = {layer.id(): layer for layer in urutan}
        return [
            per_id[daftar.item(i).data(Qt.UserRole)]
            for i in range(daftar.count())
            if daftar.item(i).checkState() == Qt.Checked
        ]

    @staticmethod
    def _urai_tabel_tonase(teks):
        """Baris 'Nama | BCM | Tonase' -> daftar 3 kolom teks."""
        baris = []
        for mentah in (teks or "").splitlines():
            if not mentah.strip():
                continue
            kolom = [b.strip() for b in mentah.split("|")]
            while len(kolom) < 3:
                kolom.append("")
            baris.append(kolom[:3])
            if len(baris) >= 6:
                break
        return baris

    def _kotak_bagian(self, layout, panel_x, y, panel_lebar, tinggi):
        """Bingkai satu bagian panel kanan (judul/legenda/dst.)."""
        return self._kotak_panel(
            layout, panel_x + 3, y, panel_lebar - 6, tinggi,
            latar=False)

    def _gambar_tabel_tonase(self, layout, x, y, lebar, baris):
        """Tabel tonase berkotak: Tertambang | BCM | Tonase."""
        lebar_kolom = [lebar * 0.36, lebar * 0.32, lebar * 0.32]
        isi = [["Tertambang", "BCM", "Tonase"]] + list(baris)
        tinggi_baris = 6.0
        for r, kolom in enumerate(isi):
            cx = x
            for c, nilai in enumerate(kolom):
                sel = self._kotak_panel(
                    layout, cx, y + r * tinggi_baris,
                    lebar_kolom[c], tinggi_baris,
                    teks=nilai, ukuran=8)
                # Teks sel hitam (kotak_panel mengabukan teksnya)
                self._panggil_aman(
                    sel, "setFontColor", QColor(0, 0, 0))
                font = sel.font()
                font.setBold(r == 0 or c == 0)
                sel.setFont(font)
                cx += lebar_kolom[c]
        return tinggi_baris * len(isi)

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

        # --- CRS peta: canvas, fallback CRS project ---
        canvas = self.iface.mapCanvas()
        crs_peta = None
        if canvas is not None:
            try:
                crs_peta = canvas.mapSettings().destinationCrs()
            except Exception:
                crs_peta = None
        if crs_peta is None or not crs_peta.isValid():
            crs_peta = project.crs()

        # --- Jenis peta: judul default menyesuaikan ---
        layer_aktif = self.iface.activeLayer()
        jenis_peta = [
            ("Peta Kontur / Topografi", "PETA KONTUR / TOPOGRAFI"),
            ("Peta Kemajuan Tambang / Sequence",
             "PETA KEMAJUAN TAMBANG / SEQUENCE"),
            ("Peta Kelas Lereng", "PETA KELAS LERENG"),
            ("Peta DAS", "PETA DAERAH ALIRAN SUNGAI (DAS)"),
            ("Peta Geologi", "PETA GEOLOGI"),
            ("Umum", "PETA UMUM"),
        ]
        pilihan_jenis, ok = QInputDialog.getItem(
            self.iface.mainWindow(),
            "IanTools — Layout Peta Formal",
            "Jenis peta:",
            [nama for nama, _judul in jenis_peta],
            0, False,
        )
        if not ok:
            return  # user batal
        judul_jenis = dict(jenis_peta)[pilihan_jenis]
        peta_sequence = pilihan_jenis.startswith(
            "Peta Kemajuan Tambang")

        # --- Layer yang masuk legenda (checkbox, default terlihat) ---
        layer_legenda = self._pilih_layer_legenda(project)
        if layer_legenda is None:
            return  # user batal

        # --- Judul multi-baris, default dari jenis peta ---
        if project.title():
            judul_awal = "{}\n{}".format(judul_jenis, project.title())
        else:
            judul_awal = (
                "{}\nLOKASI / DAERAH\n"
                "KABUPATEN ... PROVINSI ...".format(judul_jenis)
            )
        judul, ok = QInputDialog.getMultiLineText(
            self.iface.mainWindow(),
            "IanTools — Layout Peta Formal",
            "Judul peta (satu baris per baris judul):",
            judul_awal,
        )
        if not ok:
            return  # user batal
        judul = judul.strip() or judul_awal

        # --- Tabel tonase opsional, isi manual atau kosong ---
        pilihan_tabel = [
            "Tanpa tabel tonase",
            "Isi tabel tonase manual",
        ]
        pilihan, ok = QInputDialog.getItem(
            self.iface.mainWindow(),
            "IanTools — Layout Peta Formal",
            "Tabel tonase (cadangan/waste):",
            pilihan_tabel,
            1 if peta_sequence else 0, False,
        )
        if not ok:
            return
        baris_tabel = []
        if pilihan == pilihan_tabel[1]:
            teks_tabel, ok = QInputDialog.getMultiLineText(
                self.iface.mainWindow(),
                "IanTools — Tabel Tonase",
                "Satu baris per baris tabel, format:\n"
                "Nama | BCM | Tonase\n"
                "(maksimal 6 baris; kosongkan nilai yang belum ada)",
                "Cadangan |  | \nWaste |  | \nTotal |  | ",
            )
            if not ok:
                return
            baris_tabel = self._urai_tabel_tonase(teks_tabel)

        tahun = datetime.date.today().year
        footer_awal = (
            "MATA KULIAH TEKNIK EKSPLORASI\n"
            "PROGRAM STUDI TEKNIK PERTAMBANGAN\n"
            "INSTITUT TEKNOLOGI SUMATERA\n"
            "{}".format(tahun)
        )
        footer, ok = QInputDialog.getMultiLineText(
            self.iface.mainWindow(),
            "IanTools — Layout Peta Formal",
            "Informasi / footer (institusi/perusahaan/tahun):",
            footer_awal,
        )
        if not ok or not footer.strip():
            footer = footer_awal  # batal footer = pakai bawaan
        else:
            footer = footer.strip()

        # --- Extent peta utama: layer aktif + buffer 10% ---
        # Bukan extent canvas: canvas yang sedang zoom-out (mis.
        # basemap satelit luas) membuat area layer kecil tenggelam
        # di tengah peta. Fallback canvas, lalu gabungan layer,
        # hanya bila layer aktif tidak ada/extent-nya kosong.
        extent = QgsRectangle()
        sumber_extent = "canvas"
        if layer_aktif is not None:
            try:
                ext_aktif = layer_aktif.extent()
            except Exception:
                ext_aktif = None
            if ext_aktif is not None and not ext_aktif.isEmpty():
                extent = QgsRectangle(ext_aktif)
                sumber_extent = "layer aktif '{}'".format(
                    layer_aktif.name())
                try:
                    if (crs_peta is not None and crs_peta.isValid()
                            and layer_aktif.crs() != crs_peta):
                        transform = QgsCoordinateTransform(
                            layer_aktif.crs(), crs_peta, project)
                        extent = transform.transformBoundingBox(extent)
                except Exception:
                    extent = QgsRectangle()
        if extent.isEmpty() or extent.width() <= 0:
            extent = (canvas.extent() if canvas is not None
                      else QgsRectangle())
            sumber_extent = "canvas"
        if extent.isEmpty() or extent.width() <= 0:
            extent = QgsRectangle()
            sumber_extent = "gabungan layer"
            for layer in layers:
                ext_layer = layer.extent()
                if ext_layer is None or ext_layer.isEmpty():
                    continue
                try:
                    if (crs_peta is not None and crs_peta.isValid()
                            and layer.crs() != crs_peta):
                        transform = QgsCoordinateTransform(
                            layer.crs(), crs_peta, project)
                        ext_layer = transform.transformBoundingBox(
                            ext_layer)
                except Exception:
                    pass
                extent.combineExtentWith(ext_layer)
        if extent.isEmpty() or extent.width() <= 0:
            self._tulis_output(
                "Extent layer kosong/tidak valid, layout tidak dibuat. "
                "Cek CRS dan data layer-nya dulu."
            )
            return
        # Buffer 10%: extent diperluas 5% lebar/tinggi ke tiap sisi
        # (total lebar dan tinggi naik 10%) agar tepi layer tidak
        # menempel frame peta.
        buffer_x = extent.width() * 0.05
        buffer_y = extent.height() * 0.05
        extent = QgsRectangle(
            extent.xMinimum() - buffer_x,
            extent.yMinimum() - buffer_y,
            extent.xMaximum() + buffer_x,
            extent.yMaximum() + buffer_y,
        )

        # --- Zona UTM: dari CRS peta bila UTM, else centroid ---
        zona_teks = None
        crs_utm = None
        authid = ""
        if crs_peta is not None and crs_peta.isValid():
            authid = crs_peta.authid() or ""
        cocok = re.match(r"EPSG:(326|327)(\d{2})$", authid)
        if cocok:
            zona_teks = "{}{}".format(
                int(cocok.group(2)),
                "N" if cocok.group(1) == "326" else "S",
            )
            crs_utm = crs_peta
        else:
            try:
                pusat = extent.center()
                if (crs_peta is not None and crs_peta.isValid()
                        and authid != "EPSG:4326"):
                    transform = QgsCoordinateTransform(
                        crs_peta,
                        QgsCoordinateReferenceSystem("EPSG:4326"),
                        project,
                    )
                    pusat = transform.transform(pusat)
                lon, lat = pusat.x(), pusat.y()
                if -180 <= lon <= 180 and -90 <= lat <= 90:
                    zona = int((lon + 180) // 6) + 1
                    belahan = "N" if lat >= 0 else "S"
                    zona_teks = "{}{}".format(zona, belahan)
                    crs_utm = QgsCoordinateReferenceSystem(
                        "EPSG:{}{:02d}".format(
                            326 if lat >= 0 else 327, zona))
            except Exception:
                zona_teks = None
        if zona_teks is None:
            zona_teks = "— (cek CRS peta)"
            crs_utm = crs_peta

        # --- Ukuran extent dalam meter (untuk skala + interval) ---
        if authid == "EPSG:4326" or (
                crs_peta is not None
                and crs_peta.isValid()
                and crs_peta.isGeographic()):
            lat_tengah = extent.center().y()
            lebar_m = (extent.width() * 111320.0
                       * max(0.1, math.cos(math.radians(lat_tengah))))
            tinggi_m = extent.height() * 110540.0
        else:
            lebar_m = extent.width()
            tinggi_m = extent.height()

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

        # Geometri meniru contoh: panel peta kiri besar, panel kanan
        # sempit, keduanya berbingkai dengan margin halaman 8 mm.
        panel_kiri_x, panel_kiri_y = 8.0, 8.0
        panel_kiri_lebar, panel_tinggi = 292.0, 281.0
        panel_x = 306.0
        panel_lebar = 106.0
        isi_x = panel_x + 6.0          # teks panel kanan
        isi_lebar = panel_lebar - 12.0
        # Frame peta disisakan ruang anotasi DMS di luar tepi
        peta_x, peta_y = 27.0, 25.0
        peta_lebar, peta_tinggi = 254.0, 246.0

        self._kotak_panel(
            layout, panel_kiri_x, panel_kiri_y,
            panel_kiri_lebar, panel_tinggi)
        self._kotak_panel(
            layout, panel_x, panel_kiri_y, panel_lebar, panel_tinggi)

        # --- Peta utama ---
        item_peta = QgsLayoutItemMap(layout)
        item_peta.setRect(peta_x, peta_y, peta_lebar, peta_tinggi)
        if crs_peta is not None and crs_peta.isValid():
            self._panggil_aman(item_peta, "setCrs", crs_peta)
        item_peta.setExtent(extent)
        item_peta.setFrameEnabled(True)
        self._panggil_aman(
            item_peta, "setFrameStrokeColor", QColor(0, 0, 0))
        layout.addLayoutItem(item_peta)
        item_peta.attemptMove(
            QgsLayoutPoint(peta_x, peta_y, QgsUnitTypes.LayoutMillimeters)
        )
        item_peta.attemptResize(
            QgsLayoutSize(
                peta_lebar, peta_tinggi, QgsUnitTypes.LayoutMillimeters
            )
        )

        # Skala angka bulat seperti contoh (Skala : 25,000); extent
        # efektif memperhitungkan rasio frame peta.
        rasio_frame = peta_lebar / peta_tinggi
        lebar_efektif_m = max(lebar_m, tinggi_m * rasio_frame)
        skala = self._skala_bagus(
            lebar_efektif_m / (peta_lebar / 1000.0))
        if self._panggil_aman(item_peta, "setScale", skala):
            try:
                skala_aktual = item_peta.scale()
                if skala_aktual and skala_aktual > 0:
                    skala = skala_aktual
            except Exception:
                pass

        # --- Grid ganda UTM + geografis DMS ---
        interval_m = self._angka_bulat_bagus(lebar_efektif_m / 4.0)
        lebar_derajat = lebar_efektif_m / 111320.0
        interval_detik = self._interval_dms_bagus(
            lebar_derajat * 3600.0 / 4.5)
        catatan_grid = self._tambah_grid_ganda(
            item_peta, crs_utm, interval_m, interval_detik)

        # --- Panel kanan: judul multi-baris, kotak mengikuti isi ---
        # Judul panjang (mis. nama layer Van Zuidam + DEM) membungkus
        # beberapa baris visual; font dikecilkan dan kotak ditinggikan
        # sesuai jumlah baris bungkus agar tidak bertumpuk baris
        # berikutnya seperti screenshot Arsan.
        baris_judul = [b for b in judul.splitlines() if b.strip()]
        y = 11.0
        bagian_y = y
        y += 2.0
        ukuran_utama = 16.0
        while ukuran_utama > 11.0:
            baris_visual = self._jumlah_baris_bungkus(
                baris_judul[0], isi_lebar, ukuran_utama)
            if baris_visual <= 2:
                break
            ukuran_utama -= 1.0
        baris_visual = self._jumlah_baris_bungkus(
            baris_judul[0], isi_lebar, ukuran_utama)
        tinggi_utama = baris_visual * ukuran_utama * 0.42 + 1.5
        self._label_layout(
            layout, baris_judul[0], isi_x, y, ukuran=ukuran_utama,
            lebar=isi_lebar, rata_tengah=True, serif=True,
            tinggi=tinggi_utama,
        )
        y += tinggi_utama + 1.0
        if len(baris_judul) > 1:
            sisa = "\n".join(baris_judul[1:])
            ukuran_sisa = 11.5
            while ukuran_sisa > 9.0:
                if self._jumlah_baris_bungkus(
                        sisa, isi_lebar, ukuran_sisa) <= len(
                        baris_judul) - 1:
                    break
                ukuran_sisa -= 0.5
            baris_sisa = self._jumlah_baris_bungkus(
                sisa, isi_lebar, ukuran_sisa)
            tinggi_sisa = baris_sisa * ukuran_sisa * 0.42 + 1.0
            self._label_layout(
                layout, sisa, isi_x, y, ukuran=ukuran_sisa,
                lebar=isi_lebar, rata_tengah=True, serif=True,
                tinggi=tinggi_sisa,
            )
            y += tinggi_sisa
        y += 2.0
        self._kotak_bagian(
            layout, panel_x, bagian_y, panel_lebar, y - bagian_y)
        y += 2.0

        # --- Kotak panah utara kompas U/B/T/S + skala ---
        bagian_y = y
        y += 2.0
        self._tambah_panah_utara(
            layout, panel_x + panel_lebar / 2.0 - 12, y, 24, 22)
        y += 26  # ruang label skala batang di atas batangnya

        # --- Skala batang 2 segmen + skala angka ---
        segmen_m = self._angka_bulat_bagus(0.032 * skala)
        lebar_batang_mm = segmen_m / skala * 1000.0 * 2
        batang_x = panel_x + (panel_lebar - lebar_batang_mm) / 2.0
        self._tambah_skala_batang(
            layout, item_peta, extent, batang_x, y,
            segmen=2, gaya="Line Ticks Middle",
            satuan_per_segmen=segmen_m)
        y += 9
        skala_teks = "{:,}".format(int(round(skala))).replace(
            ",", ".")
        self._label_layout(
            layout, "Skala : {}".format(skala_teks),
            isi_x, y, ukuran=10.5, lebar=isi_lebar,
            rata_tengah=True, serif=True, tinggi=6,
        )
        y += 8.0
        self._kotak_bagian(
            layout, panel_x, bagian_y, panel_lebar, y - bagian_y)
        y += 2.0

        # --- Kotak sistem referensi koordinat ---
        bagian_y = y
        y += 2.0
        self._label_layout(
            layout, "SISTEM REFERENSI KOORDINAT",
            isi_x, y, ukuran=12, lebar=isi_lebar, serif=True,
            tinggi=7,
        )
        y += 8
        teks_referensi = (
            "Datum : WGS-1984\n"
            "Proyeksi : Universal Transverse Mercator\n"
            "Zona : {}\n"
            "Sistem Grid : Sistem Koordinat Geografis dan UTM"
        ).format(zona_teks)
        self._label_layout(
            layout, teks_referensi, isi_x, y, ukuran=8.5,
            lebar=isi_lebar, serif=True, tinggi=20,
        )
        y += 22.0
        self._kotak_bagian(
            layout, panel_x, bagian_y, panel_lebar, y - bagian_y)
        y += 2.0

        # --- Ruang bawah panel dihitung dulu: tabel opsional +
        # insert + informasi/footer + logo menempel bawah, legenda
        # memakai sisa ruang di antaranya ---
        baris_footer = [b for b in footer.splitlines() if b.strip()]
        tinggi_footer = 5.2 * len(baris_footer)
        tinggi_logo = 16.0
        logo_y = panel_kiri_y + panel_tinggi - 6 - tinggi_logo
        footer_y = logo_y - 3 - tinggi_footer
        info_y = footer_y - 9.0  # judul INFORMASI + padding kotak
        inset_tinggi = 38.0
        # Padding + label INSERT + inset + label grid bawah + jeda
        ruang_insert = 2 + 8 + inset_tinggi + 7 + 2
        ruang_tabel = (
            2 + 8 + 6.0 * (len(baris_tabel) + 1) + 4
            if baris_tabel else 0.0)

        # --- Kotak legenda: hanya layer pilihan pengguna ---
        bagian_y = y
        y += 2.0
        self._label_layout(
            layout, "LEGENDA", isi_x, y, ukuran=12,
            lebar=isi_lebar, serif=True, tinggi=7,
        )
        y += 8
        legenda_maks = (
            info_y - ruang_insert - ruang_tabel - y - 4)
        if legenda_maks < 36.0:
            # Judul/tabel panjang: inset dipendekkan agar legenda
            # tetap dapat ruang yang layak.
            inset_tinggi = max(
                28.0, inset_tinggi - (36.0 - legenda_maks))
            ruang_insert = 2 + 8 + inset_tinggi + 7 + 2
            legenda_maks = (
                info_y - ruang_insert - ruang_tabel - y - 4)
        legenda_maks = max(20.0, legenda_maks)
        if layer_legenda:
            legenda = self._tambah_legenda(
                layout, item_peta, isi_x, y, isi_lebar, legenda_maks,
                judul="", bingkai=False, serif=True, kolom=1,
                layer_legenda=layer_legenda)
            try:
                legenda_tinggi = legenda.sizeWithUnits().height()
            except Exception:
                legenda_tinggi = legenda_maks
        else:
            self._label_layout(
                layout, "—", isi_x, y, ukuran=10,
                lebar=isi_lebar, rata_tengah=True, serif=True,
                tinggi=6)
            legenda_tinggi = 6.0
        y += legenda_tinggi + 2.0
        self._kotak_bagian(
            layout, panel_x, bagian_y, panel_lebar, y - bagian_y)
        y += 2.0

        # --- Kotak tabel tonase opsional ---
        if baris_tabel:
            bagian_y = y
            y += 2.0
            self._label_layout(
                layout, "TABEL TONASE", isi_x, y, ukuran=12,
                lebar=isi_lebar, serif=True, tinggi=7,
            )
            y += 8
            y += self._gambar_tabel_tonase(
                layout, isi_x, y, isi_lebar, baris_tabel)
            y += 2.0
            self._kotak_bagian(
                layout, panel_x, bagian_y, panel_lebar,
                y - bagian_y)
            y += 2.0

        # --- Kotak insert peta: overview kotak merah, extent jauh
        # lebih luas seperti contoh (wilayah sekitar lokasi) ---
        bagian_y = y
        y += 2.0
        self._label_layout(
            layout, "INSERT PETA", isi_x, y, ukuran=12,
            lebar=isi_lebar, serif=True, tinggi=7,
        )
        y += 8
        self._tambah_inset(
            layout, item_peta, extent,
            isi_x + 5, y, isi_lebar - 10, inset_tinggi,
            faktor=8.0, kotak_merah=True, grid_geografis=True)
        y += inset_tinggi + 7  # ruang label grid di bawah insert
        self._kotak_bagian(
            layout, panel_x, bagian_y, panel_lebar, y - bagian_y)

        # --- Kotak informasi/footer + placeholder logo, menempel
        # bawah panel seperti contoh sequence ---
        info_y = max(y + 2.0, info_y)
        footer_y = info_y + 9.0
        logo_y = footer_y + tinggi_footer + 3.0
        self._label_layout(
            layout, "INFORMASI", isi_x, info_y + 2.0, ukuran=12,
            lebar=isi_lebar, serif=True, tinggi=7,
        )
        self._label_layout(
            layout, "\n".join(baris_footer), isi_x, footer_y,
            ukuran=10.5, lebar=isi_lebar, rata_tengah=True,
            serif=True, tinggi=tinggi_footer,
        )
        lebar_logo = (isi_lebar - 6) / 2.0
        self._kotak_panel(
            layout, isi_x, logo_y, lebar_logo, tinggi_logo, teks="LOGO")
        self._kotak_panel(
            layout, isi_x + lebar_logo + 6, logo_y, lebar_logo,
            tinggi_logo, teks="LOGO")
        self._kotak_bagian(
            layout, panel_x, info_y, panel_lebar,
            logo_y + tinggi_logo + 2.0 - info_y)

        manager.addLayout(layout)
        self.iface.openLayoutDesigner(layout)

        self._tulis_output(
            "Layout peta formal '{}' (A3 landscape, {}) dibuat "
            "dengan panel kanan berkotak per bagian.\n"
            "Judul: {}\n"
            "Legenda: {} layer pilihan pengguna{}.\n"
            "Extent peta utama dari {} + buffer 10%.\n"
            "Skala 1:{}; zona {}; {}.\n"
            "Insert peta menampilkan layer project yang sama pada "
            "extent 8x lebih luas dengan kotak merah posisi peta "
            "utama — tambahkan layer basemap bila ingin seperti "
            "contoh. Kotak LOGO adalah placeholder, ganti dengan "
            "logo asli di Layout Designer. Cek visual grid DMS, "
            "legenda, dan panah utara sebelum export PDF/gambar."
            .format(
                nama, pilihan_jenis,
                " / ".join(baris_judul), len(layer_legenda),
                ("; tabel tonase {} baris".format(len(baris_tabel))
                 if baris_tabel else "; tanpa tabel tonase"),
                sumber_extent,
                skala_teks, zona_teks, catatan_grid)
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

    def _pilih_field(self, layer, judul, numerik_saja=False,
                     kandidat=None):
        fields = []
        for f in layer.fields():
            if numerik_saja and not f.isNumeric():
                continue
            fields.append(f.name())
        if not fields:
            return None
        # Auto-deteksi default dari nama field umum. Pencocokan
        # dinormalisasi (huruf kecil, spasi/strip -> underscore),
        # urutan kandidat adalah urutan prioritas.
        indeks_default = 0
        if kandidat:
            def normal(teks):
                return re.sub(r"[^a-z0-9]+", "_",
                              str(teks).strip().lower()).strip("_")
            peta = {normal(nama): i for i, nama in enumerate(fields)}
            for nama_kandidat in kandidat:
                kunci = normal(nama_kandidat)
                if kunci in peta:
                    indeks_default = peta[kunci]
                    break
            else:
                for nama_kandidat in kandidat:
                    kunci = normal(nama_kandidat)
                    cocok = [i for nama_norm, i in peta.items()
                             if nama_norm.startswith(kunci + "_")
                             or nama_norm.endswith("_" + kunci)]
                    if cocok:
                        indeks_default = cocok[0]
                        break
        nama, ok = QInputDialog.getItem(
            self.iface.mainWindow(), "IanTools", judul, fields,
            indeks_default, False)
        return nama if ok else None

    # ------------------------------------------------------------------
    # 6. Zona UTM
    # ------------------------------------------------------------------
    def zona_utm(self):
        self._aman("menghitung zona UTM", self._zona_utm)

    @staticmethod
    def _zona_dari_crs_utm(crs):
        """Baca (zona, belahan) dari CRS UTM, atau None bila bukan UTM.

        Mencoba EPSG:326xx/327xx, deskripsi 'UTM zone 51S', dan
        parameter proj '+zone=51 +south'.
        """
        authid = (crs.authid() or "").upper()
        m = re.match(r"EPSG:(326|327)(\d{2})$", authid)
        if m:
            zona = int(m.group(2))
            if 1 <= zona <= 60:
                return zona, ("N" if m.group(1) == "326" else "S")
        for teks in (crs.description() or "", crs.toProj() or ""):
            m = re.search(r"UTM\s+zone\s+(\d{1,2})\s*([NS])", teks,
                          re.IGNORECASE)
            if m and 1 <= int(m.group(1)) <= 60:
                return int(m.group(1)), m.group(2).upper()
            m = re.search(r"\+zone=(\d{1,2})\b", teks)
            if m and 1 <= int(m.group(1)) <= 60:
                selatan = "+south" in teks.lower()
                return int(m.group(1)), ("S" if selatan else "N")
        return None

    def _zona_utm_tidak_valid(self, layer, x, y, crs):
        """Koordinat di luar rentang lon/lat: jangan hitung zona.

        Koordinat seperti x=334298, y=9722575 tampak sudah UTM/meter
        tetapi CRS layer belum benar (mis. masih EPSG:4326), sehingga
        transform menghasilkan lon/lat mustahil. Koordinat meter saja
        tidak bisa menentukan zona, jadi tawarkan pilihan daerah
        Indonesia / ketik zona manual, atau minta set CRS layer dulu.
        """
        pesan = (
            "Layer: {}\n"
            "Centroid terbaca: x {:.3f}, y {:.3f} (CRS layer: {})\n"
            "Koordinat ini di luar rentang bujur/lintang "
            "(-180..180 / -90..90), jadi zona UTM TIDAK dihitung.\n"
            "Koordinatnya tampak sudah UTM/meter, tetapi CRS layer "
            "belum benar. Set CRS layer dulu (klik kanan layer > "
            "Layer CRS > Set Layer CRS, pilih UTM zona yang benar), "
            "lalu klik tombol ini lagi.".format(
                layer.name(), x, y,
                crs.authid() or crs.description() or "tidak terdefinisi"))
        self._tulis_output(pesan)
        # Koordinat meter saja tidak bisa menentukan zona: angka X/Y
        # yang sama ada di semua zona UTM. Yang bisa menentukan zona
        # adalah petunjuk lokasi dari pengguna, jadi tawarkan daftar
        # daerah Indonesia (plus ketik manual / batal set CRS dulu).
        pilihan_manual = "Ketik zona manual (mis. 51S)..."
        pilihan_batal = "Batal — set CRS layer dulu"
        daftar = ([nama for nama, _z, _b in self.DAERAH_UTM]
                  + [pilihan_manual, pilihan_batal])
        pilihan, ok = QInputDialog.getItem(
            self.iface.mainWindow(), "IanTools — Zona UTM",
            "Koordinat tampak sudah UTM/meter, CRS layer belum benar.\n"
            "Koordinat meter saja tidak bisa menentukan zona (angka "
            "yang sama ada di semua zona).\n"
            "Data ini dari daerah mana?",
            daftar, 0, False)
        if not ok or pilihan == pilihan_batal:
            return
        if pilihan == pilihan_manual:
            teks, ok = QInputDialog.getText(
                self.iface.mainWindow(), "IanTools — Zona UTM",
                "Ketik zona UTM yang diketahui (mis. 51S):",
                text="")
            if not ok or not teks.strip():
                return
            m = re.match(r"^\s*(\d{1,2})\s*([NSns])\s*$", teks)
            if not m or not (1 <= int(m.group(1)) <= 60):
                self._tulis_output(
                    "Zona '{}' tidak terbaca. Format yang benar mis. "
                    "51S atau 48S (angka 1-60 + N/S). Set CRS layer "
                    "manual dulu, lalu coba lagi.".format(teks.strip()))
                return
            zona = int(m.group(1))
            belahan = m.group(2).upper()
            sumber = "Zona dari pengguna"
        else:
            _nama, zona, belahan = next(
                d for d in self.DAERAH_UTM if d[0] == pilihan)
            sumber = "Daerah dipilih: {}".format(pilihan)
        epsg = (32600 if belahan == "N" else 32700) + zona
        self._tulis_output(
            "{}\n"
            "Zona UTM: {}{}\n"
            "EPSG: EPSG:{} (WGS 84 / UTM zone {}{})\n"
            "Catatan: zona ini dari petunjuk daerah/zona yang kamu "
            "pilih, bukan dari koordinat meternya — koordinat meter "
            "saja tidak bisa menentukan zona. Daerah yang "
            "membentang melewati batas zona/khatulistiwa bisa beda "
            "zona di ujungnya.\n"
            "Set CRS layer '{}' ke EPSG:{} (klik kanan layer > "
            "Layer CRS > Set Layer CRS) agar layer jatuh di tempat "
            "yang benar, lalu klik tombol ini lagi untuk "
            "verifikasi.".format(sumber, zona, belahan, epsg, zona,
                                 belahan, layer.name(), epsg))

    def _zona_utm(self):
        layer = self._layer_aktif()
        if layer is None:
            return
        pusat = layer.extent().center()
        crs = layer.crs()
        if not crs.isValid():
            self._zona_utm_tidak_valid(layer, pusat.x(), pusat.y(), crs)
            return
        # CRS layer sudah UTM: zona dibaca dari CRS-nya, bukan
        # dihitung dari koordinat meter yang disangka lon/lat.
        dari_crs = self._zona_dari_crs_utm(crs)
        if dari_crs is not None:
            zona, belahan = dari_crs
            epsg = (32600 if belahan == "N" else 32700) + zona
            self._tulis_output(
                "Layer: {}\nCentroid: x {:.3f}, y {:.3f} (meter)\n"
                "CRS layer: {} ({})\n"
                "Zona UTM (dari CRS layer): {}{}\n"
                "EPSG: EPSG:{} (WGS 84 / UTM zone {}{})".format(
                    layer.name(), pusat.x(), pusat.y(),
                    crs.authid() or "-", crs.description() or "-",
                    zona, belahan, epsg, zona, belahan))
            return
        wgs = QgsCoordinateReferenceSystem("EPSG:4326")
        tr = QgsCoordinateTransform(crs, wgs, QgsProject.instance())
        titik = tr.transform(QgsPointXY(pusat.x(), pusat.y()))
        lon, lat = titik.x(), titik.y()
        # Validasi wajib: hasil transform di luar rentang lon/lat
        # berarti CRS layer salah label (koordinat meter dibaca
        # sebagai derajat). Jangan pernah menghitung zona darinya.
        if (not math.isfinite(lon) or not math.isfinite(lat)
                or not (-180.0 <= lon <= 180.0)
                or not (-90.0 <= lat <= 90.0)):
            self._zona_utm_tidak_valid(layer, pusat.x(), pusat.y(), crs)
            return
        zona = int((lon + 180) // 6) + 1
        zona = max(1, min(60, zona))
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

    def _simbol_kontur_mayor_minor(self, layer, interval_minor,
                                   interval_mayor):
        """Beri symbology kontur mayor (tebal + label) / minor (tipis).

        Mengembalikan teks catatan hasil; tidak melempar exception agar
        kegagalan symbology tidak membatalkan layer kontur/Van Zuidam.
        """
        if layer is None or not isinstance(layer, QgsVectorLayer):
            return "Symbology mayor/minor dilewati: layer kontur tidak ada."
        if QgsRuleBasedRenderer is None or QgsLineSymbol is None:
            return ("Symbology mayor/minor dilewati: API "
                    "QgsRuleBasedRenderer/QgsLineSymbol tidak tersedia "
                    "di QGIS ini.")

        # Field elevasi: utamakan 'elev' (hasil gdal:contour), kalau
        # tidak ada pakai field numerik pertama.
        field_elev = None
        for field in layer.fields():
            if field.name().strip().lower() == "elev":
                field_elev = field.name()
                break
        if field_elev is None:
            for field in layer.fields():
                if field.isNumeric():
                    field_elev = field.name()
                    break
        if field_elev is None:
            return ("Symbology mayor/minor dilewati: field elevasi "
                    "numerik tidak ditemukan di layer kontur.")

        # Mayor = elevasi kelipatan interval mayor. Toleransi kecil
        # untuk sisa float dari gdal:contour.
        toleransi = max(1e-6, interval_minor * 0.01)
        field_ref = '"{}"'.format(field_elev.replace('"', '""'))
        ekspresi_mayor = (
            "abs({f} - round({f} / {mayor}) * {mayor}) < {tol}"
        ).format(f=field_ref, mayor=repr(float(interval_mayor)),
                 tol=repr(float(toleransi)))

        try:
            simbol_mayor = QgsLineSymbol.createSimple({
                "color": "90,55,20,255",      # cokelat gelap
                "width": "0.55",
                "width_unit": "MM",
                "capstyle": "round",
                "joinstyle": "round",
            })
            simbol_minor = QgsLineSymbol.createSimple({
                "color": "165,140,115,255",   # abu kecokelatan tipis
                "width": "0.18",
                "width_unit": "MM",
                "capstyle": "round",
                "joinstyle": "round",
            })

            akar = QgsRuleBasedRenderer.Rule(None)
            aturan_mayor = QgsRuleBasedRenderer.Rule(
                simbol_mayor, 0, 0, ekspresi_mayor,
                "Kontur mayor ({} m)".format(_fmt_angka(interval_mayor)),
            )
            aturan_minor = QgsRuleBasedRenderer.Rule(
                simbol_minor, 0, 0, "",
                "Kontur minor ({} m)".format(_fmt_angka(interval_minor)),
            )
            try:
                aturan_minor.setIsElse(True)
            except Exception:
                aturan_minor.setFilterExpression(
                    "NOT ({})".format(ekspresi_mayor))
            akar.appendChild(aturan_minor)
            akar.appendChild(aturan_mayor)
            layer.setRenderer(QgsRuleBasedRenderer(akar))
        except Exception:
            return ("Symbology mayor/minor gagal dipasang:\n"
                    + traceback.format_exc(limit=2))

        catatan = (
            "Kontur mayor tiap {} m digambar tebal cokelat gelap, "
            "kontur minor tiap {} m tipis abu kecokelatan."
        ).format(_fmt_angka(interval_mayor), _fmt_angka(interval_minor))

        # Label elevasi hanya pada kontur mayor: ekspresi label
        # mengembalikan teks kosong untuk kontur minor.
        if QgsPalLayerSettings is None or \
                QgsVectorLayerSimpleLabeling is None:
            return catatan + " Label elevasi dilewati (API labeling tidak ada)."
        try:
            pengaturan = QgsPalLayerSettings()
            pengaturan.isExpression = True
            pengaturan.fieldName = (
                "CASE WHEN {mayor} THEN "
                "format_number({f}, 0) ELSE '' END"
            ).format(mayor=ekspresi_mayor, f=field_ref)
            try:
                pengaturan.placement = QgsPalLayerSettings.Line
            except Exception:
                pass  # placement default QGIS
            if QgsTextFormat is not None:
                format_teks = QgsTextFormat()
                format_teks.setSize(8)
                format_teks.setColor(QColor(90, 55, 20))
                if QgsTextBufferSettings is not None:
                    buffer_teks = QgsTextBufferSettings()
                    buffer_teks.setEnabled(True)
                    buffer_teks.setSize(0.8)
                    buffer_teks.setColor(QColor(255, 255, 255))
                    format_teks.setBuffer(buffer_teks)
                pengaturan.setFormat(format_teks)
            layer.setLabeling(
                QgsVectorLayerSimpleLabeling(pengaturan))
            layer.setLabelsEnabled(True)
            catatan += " Label elevasi tampil di kontur mayor."
        except Exception:
            catatan += (" Label elevasi mayor gagal dipasang:\n"
                        + traceback.format_exc(limit=2))
        try:
            layer.triggerRepaint()
        except Exception:
            pass
        return catatan

    # Kelas lereng Van Zuidam: (nilai, batas bawah %, batas atas %,
    # label, warna). Warna hijau (datar) -> kuning -> merah (terjal).
    KELAS_VAN_ZUIDAM = [
        (1, 0.0, 2.0, "1 - Datar (0-2%)", "#1a9850"),
        (2, 2.0, 7.0, "2 - Landai (2-7%)", "#66bd63"),
        (3, 7.0, 15.0, "3 - Miring (7-15%)", "#a6d96a"),
        (4, 15.0, 30.0, "4 - Agak curam (15-30%)", "#fee08b"),
        (5, 30.0, 70.0, "5 - Curam (30-70%)", "#fdae61"),
        (6, 70.0, 140.0, "6 - Sangat curam (70-140%)", "#f46d43"),
        (7, 140.0, None, "7 - Terjal (>140%)", "#d73027"),
    ]

    def _dem_meter_untuk_slope(self, processing, layer, catatan):
        """Siapkan DEM bersatuan meter untuk hitung slope persen.

        Mengembalikan (dem_input, scale_gdal) atau (None, pesan_gagal).
        scale_gdal adalah parameter SCALE gdal:slope (rasio satuan
        vertikal terhadap horizontal); 1.0 bila DEM sudah meter.

        Kenapa wajib: slope persen = 100 * dz/dx. Bila DEM geografis
        (EPSG:4326, mis. Copernicus GLO-30 / DEMNAS), dx terbaca
        dalam derajat (~0,00028 derajat per piksel 30 m), sehingga
        slope membengkak sekitar 111.320x (meter per derajat) dan
        nilainya jutaan persen. DEM seperti itu di-warp dulu ke UTM
        setempat (meter). Bila gdal:warpreproject tidak ada, dipakai
        SCALE = meter per derajat bujur setempat (perilaku gdaldem
        untuk data lat/lon) agar slope tetap benar.
        """
        crs = layer.crs()
        cell_x = abs(layer.rasterUnitsPerPixelX())
        if not crs.isValid():
            if cell_x < 0.01:
                return None, (
                    "CRS DEM tidak terdefinisi dan ukuran pikselnya "
                    "({:g}) tampak derajat, bukan meter. Set CRS layer "
                    "DEM dulu (klik kanan layer > Layer CRS > Set "
                    "Layer CRS, mis. EPSG:4326 untuk DEM geografis "
                    "atau EPSG UTM yang benar), lalu klik tombol ini "
                    "lagi. Kelas Van Zuidam tidak dibuat agar slope "
                    "tidak salah skala.".format(cell_x))
            catatan.append(
                "Peringatan: CRS DEM tidak terdefinisi; ukuran piksel "
                "{:g} diasumsikan meter untuk slope.".format(cell_x))
            return layer, 1.0

        satuan = crs.mapUnits()
        if not crs.isGeographic() and \
                satuan == QgsUnitTypes.DistanceMeters:
            if cell_x < 0.01:
                return None, (
                    "CRS DEM mengaku meter ({}) tetapi ukuran "
                    "pikselnya {:g}, tampak derajat. CRS layer "
                    "kemungkinan salah label; set CRS yang benar "
                    "dulu, lalu klik tombol ini lagi. Kelas Van "
                    "Zuidam tidak dibuat agar slope tidak salah "
                    "skala.".format(crs.authid() or "-", cell_x))
            return layer, 1.0

        # CRS geografis (derajat) atau satuan horizontal bukan meter:
        # warp ke UTM setempat. Centroid ditransform ke bujur/lintang
        # untuk menentukan zona.
        pusat = layer.extent().center()
        wgs = QgsCoordinateReferenceSystem("EPSG:4326")
        tr = QgsCoordinateTransform(crs, wgs, QgsProject.instance())
        titik = tr.transform(QgsPointXY(pusat.x(), pusat.y()))
        lon, lat = titik.x(), titik.y()
        if (not math.isfinite(lon) or not math.isfinite(lat)
                or not (-180.0 <= lon <= 180.0)
                or not (-90.0 <= lat <= 90.0)):
            return None, (
                "Centroid DEM di luar rentang bujur/lintang sesudah "
                "transform (lon {:g}, lat {:g}); CRS layer "
                "kemungkinan salah label. Set CRS DEM yang benar "
                "dulu, lalu klik tombol ini lagi. Kelas Van Zuidam "
                "tidak dibuat.".format(lon, lat))
        zona = max(1, min(60, int((lon + 180) // 6) + 1))
        epsg = (32600 if lat >= 0 else 32700) + zona
        crs_target = QgsCoordinateReferenceSystem(
            "EPSG:{}".format(epsg))

        # Resolusi target meter kira-kira sama dengan piksel asli.
        if crs.isGeographic() or \
                satuan == QgsUnitTypes.DistanceDegrees:
            meter_per_derajat = 111320.0 * max(
                0.2, math.cos(math.radians(lat)))
            resolusi = cell_x * meter_per_derajat
        else:
            faktor = {
                QgsUnitTypes.DistanceKilometers: 1000.0,
                QgsUnitTypes.DistanceCentimeters: 0.01,
                QgsUnitTypes.DistanceMillimeters: 0.001,
                QgsUnitTypes.DistanceFeet: 0.3048,
                QgsUnitTypes.DistanceYards: 0.9144,
                QgsUnitTypes.DistanceMiles: 1609.344,
            }.get(satuan, 1.0)
            meter_per_derajat = None
            resolusi = cell_x * faktor
        resolusi = max(1.0, round(resolusi))

        if self._algoritma_ada("gdal:warpreproject"):
            hasil = processing.run("gdal:warpreproject", {
                "INPUT": layer,
                "SOURCE_CRS": crs,
                "TARGET_CRS": crs_target,
                "RESAMPLING": 1,  # bilinear, halus untuk DEM
                "NODATA": None,
                "TARGET_RESOLUTION": resolusi,
                "OPTIONS": "",
                "DATA_TYPE": 0,
                "TARGET_EXTENT": None,
                "TARGET_EXTENT_CRS": None,
                "MULTITHREADING": True,
                "EXTRA": "",
                "OUTPUT": "TEMPORARY_OUTPUT"})
            dem = hasil.get("OUTPUT") if isinstance(hasil, dict) \
                else None
            if dem is None:
                return None, (
                    "Warp DEM ke UTM (EPSG:{}) tidak menghasilkan "
                    "output. Kelas Van Zuidam tidak dibuat."
                    .format(epsg))
            catatan.append(
                "DEM {} ({}) di-warp ke EPSG:{} (UTM zona {}{}, "
                "meter) resolusi {:.0f} m sebelum slope dihitung, "
                "agar slope persen tidak salah skala derajat."
                .format(layer.name(), crs.authid() or "-",
                        epsg, zona, "N" if lat >= 0 else "S",
                        resolusi))
            return dem, 1.0

        if meter_per_derajat is not None:
            catatan.append(
                "gdal:warpreproject tidak tersedia, slope dihitung "
                "dari DEM derajat dengan SCALE {:.0f} (meter per "
                "derajat bujur setempat) agar persennya benar."
                .format(meter_per_derajat))
            return layer, meter_per_derajat
        return None, (
            "Satuan horizontal DEM bukan meter dan "
            "gdal:warpreproject tidak tersedia untuk warp ke UTM. "
            "Kelas Van Zuidam tidak dibuat agar slope tidak salah "
            "skala.")

    def _simbol_van_zuidam(self, layer):
        """Pasang simbologi paletted/unique values kelas 1-7.

        Mengembalikan teks catatan; tidak melempar exception agar
        kegagalan simbology tidak membatalkan layer kelas lereng.
        """
        if layer is None or not isinstance(layer, QgsRasterLayer):
            return "Simbologi Van Zuidam dilewati: layer tidak ada."
        if QgsPalettedRasterRenderer is None:
            return ("Simbologi Van Zuidam dilewati: API "
                    "QgsPalettedRasterRenderer tidak tersedia di "
                    "QGIS ini; atur manual Paletted/Unique values "
                    "kelas 1-7 di Layer Properties > Symbology.")
        try:
            kelas = [
                QgsPalettedRasterRenderer.Class(
                    float(nilai), QColor(warna), label)
                for nilai, _bawah, _atas, label, warna
                in self.KELAS_VAN_ZUIDAM
            ]
            renderer = QgsPalettedRasterRenderer(
                layer.dataProvider(), 1, kelas)
            layer.setRenderer(renderer)
            layer.triggerRepaint()
        except Exception:
            return ("Simbologi paletted Van Zuidam gagal dipasang:\n"
                    + traceback.format_exc(limit=2))
        return ("Simbologi kelas lereng dipasang otomatis "
                "(paletted/unique values, hijau datar -> kuning -> "
                "merah terjal).")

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
            layer_kontur = self._tambah_hasil(
                hasil, "OUTPUT",
                "Kontur {} m - {}".format(_fmt_angka(interval), layer.name()))
            catatan.append(
                "Kontur interval minor {} m ditambahkan.".format(
                    _fmt_angka(interval)))
            if layer_kontur is not None:
                interval_mayor, ok_mayor = QInputDialog.getDouble(
                    self.iface.mainWindow(), "IanTools",
                    "Interval kontur mayor (m) — garis tebal + label "
                    "elevasi:", interval * 5.0, 0.1, 100000.0, 2)
                if not ok_mayor:
                    catatan.append(
                        "Kontur mayor/minor dilewati (dialog dibatalkan).")
                elif interval_mayor <= interval:
                    catatan.append(
                        "Kontur mayor/minor dilewati: interval mayor "
                        "({} m) harus lebih besar dari interval minor "
                        "({} m).".format(_fmt_angka(interval_mayor),
                                         _fmt_angka(interval)))
                else:
                    catatan.append(self._simbol_kontur_mayor_minor(
                        layer_kontur, interval, interval_mayor))
        else:
            catatan.append("Algoritma gdal:contour tidak tersedia (GDAL provider mati).")
        # Slope persen lalu reklasifikasi Van Zuidam. DEM harus
        # bersatuan meter dulu: DEM geografis (derajat) di-warp ke
        # UTM setempat, kalau tidak slope persen membengkak
        # ~111.320x (lihat _dem_meter_untuk_slope).
        dem_slope, scale_atau_pesan = self._dem_meter_untuk_slope(
            processing, layer, catatan)
        slope_layer = None
        slope_derajat = False
        if dem_slope is None:
            catatan.append(scale_atau_pesan)
        elif self._algoritma_ada("gdal:slope"):
            hasil = processing.run("gdal:slope", {
                "INPUT": dem_slope, "BAND": 1,
                "SCALE": float(scale_atau_pesan),
                "AS_PERCENT": True, "COMPUTE_EDGES": False,
                "ZEVENBERGEN": False, "OPTIONS": "", "EXTRA": "",
                "OUTPUT": "TEMPORARY_OUTPUT"})
            slope_layer = hasil.get("OUTPUT")
        elif self._algoritma_ada("native:slope"):
            # native:slope hanya jalan benar di DEM meter dan
            # hasilnya derajat kemiringan. Kelas persen Van Zuidam
            # tetap tepat lewat batas derajat atan(persen/100).
            if float(scale_atau_pesan) != 1.0:
                catatan.append(
                    "gdal:slope tidak tersedia dan DEM masih "
                    "derajat; native:slope akan salah skala, kelas "
                    "Van Zuidam tidak dibuat.")
            else:
                hasil = processing.run("native:slope", {
                    "INPUT": dem_slope, "Z_FACTOR": 1.0,
                    "OUTPUT": "TEMPORARY_OUTPUT"})
                slope_layer = hasil.get("OUTPUT")
                slope_derajat = True
                catatan.append(
                    "Catatan: gdal:slope tidak tersedia, dipakai "
                    "native:slope (derajat); batas kelas Van Zuidam "
                    "dikonversi atan(persen/100) agar setara persen.")
        if slope_layer is not None and self._algoritma_ada("native:reclassifybytable"):
            # Tabel [min, maks, kelas, ...]. Batas atas kelas 7
            # dibuat sangat besar dan NODATA_FOR_MISSING True agar
            # nilai slope ekstrem tidak lolos apa adanya (dulu
            # batas 100000 + missing dipertahankan membuat nilai
            # slope raksasa ikut masuk layer kelas).
            tabel = []
            for nilai, bawah, atas, _label, _warna in \
                    self.KELAS_VAN_ZUIDAM:
                if slope_derajat:
                    bawah = math.degrees(math.atan(bawah / 100.0))
                    atas = 90.0 if atas is None else math.degrees(
                        math.atan(atas / 100.0))
                elif atas is None:
                    atas = 999999999.0
                tabel.extend([bawah, atas, nilai])
            hasil = processing.run("native:reclassifybytable", {
                "INPUT_RASTER": slope_layer, "RASTER_BAND": 1,
                "TABLE": tabel, "NO_DATA": -9999,
                # 1 = min <= value < max, agar slope 0% masuk kelas 1
                "RANGE_BOUNDARIES": 1, "NODATA_FOR_MISSING": True,
                "DATA_TYPE": 5, "OUTPUT": "TEMPORARY_OUTPUT"})
            layer_vz = self._tambah_hasil(
                hasil, "OUTPUT",
                "Kelas Lereng Van Zuidam - {}".format(layer.name()))
            catatan.append(
                "Kelas lereng Van Zuidam ditambahkan: 1=datar 0-2%, "
                "2=landai 2-7%, 3=miring 7-15%, 4=agak curam 15-30%, "
                "5=curam 30-70%, 6=sangat curam 70-140%, 7=terjal >140%.")
            catatan.append(self._simbol_van_zuidam(layer_vz))
        elif dem_slope is not None:
            catatan.append("Slope/reclassify tidak tersedia, kelas Van Zuidam tidak dibuat.")
        self._tulis_output("\n".join(catatan))

    # ------------------------------------------------------------------
    # 8. Analisis DAS
    # ------------------------------------------------------------------
    def analisis_das(self):
        if getattr(self, "_das_berjalan", False):
            self._tulis_output(
                "Analisis DAS masih berjalan. Tunggu selesai atau "
                "batalkan lewat dialog progresnya.")
            return
        self._aman("analisis DAS", self._analisis_das)

    @staticmethod
    def _fmt_ribuan(nilai):
        return "{:,}".format(int(nilai)).replace(",", ".")

    def _jalankan_dengan_feedback(self, processing, alg_id, params,
                                  label, dialog):
        """Jalankan satu algoritma Processing dengan dialog progres.

        Feedback dihubungkan ke QProgressDialog: persen diperbarui dan
        event UI diproses tiap progres berubah, tombol Batalkan di
        dialog memanggil feedback.cancel(). Mengembalikan dict hasil,
        atau None bila pengguna membatalkan. Exception lain diteruskan.
        Catatan jujur: processing.run tetap sinkron di thread utama;
        yang membuat UI tidak membeku adalah callback progres +
        processEvents, dan yang paling menentukan adalah DEM yang
        sudah di-clip/resample sebelum tahap ini.
        """
        feedback = None
        if QgsProcessingFeedback is not None:
            feedback = QgsProcessingFeedback()

            def _progres(persen):
                try:
                    nilai = max(0, min(100, int(persen)))
                    dialog.setValue(nilai)
                    dialog.setLabelText(
                        "{} — {}%\nKlik Batalkan untuk menghentikan."
                        .format(label, nilai))
                except Exception:
                    pass
                QApplication.processEvents()

            try:
                feedback.progressChanged.connect(_progres)
            except Exception:
                pass
            try:
                dialog.canceled.connect(feedback.cancel)
            except Exception:
                pass
        dialog.setValue(0)
        dialog.setLabelText(
            "{}\nKlik Batalkan untuk menghentikan.".format(label))
        dialog.show()
        QApplication.processEvents()
        try:
            if feedback is not None:
                hasil = processing.run(alg_id, params, feedback=feedback)
            else:
                hasil = processing.run(alg_id, params)
        except Exception:
            if feedback is not None and feedback.isCanceled():
                return None
            raise
        if feedback is not None and feedback.isCanceled():
            return None
        return hasil

    def _siapkan_dem_das(self, processing, layer, mode, resolusi,
                         dialog, layer_clip=None):
        """Clip/resample DEM sebelum watershed.

        mode: 'clip_resample', 'clip_vektor_resample', 'clip',
        'resample', atau 'penuh'. Untuk clip_vektor_resample,
        layer_clip adalah layer vektor yang extent-nya jadi batas
        clip (mis. WIUP); yang dipakai extent-nya, bukan mask
        poligonnya.
        Mengembalikan (dem_input, catatan, estimasi_sel) atau
        (None, pesan_batal, 0) bila dibatalkan/tidak bisa disiapkan.
        DEM geografis (mis. DEMNAS EPSG:4326) di-warp ke UTM setempat
        agar resolusi dan ambang sel dalam meter masuk akal.
        """
        crs_layer = layer.crs()
        extent_layer = layer.extent()

        # Extent clip: canvas (CRS project) atau layer vektor pilihan
        # (mis. WIUP) -> CRS layer DEM, lalu diiris extent DEM.
        extent_clip = None
        sumber_clip = ""
        if mode in ("clip_resample", "clip_vektor_resample", "clip"):
            if mode == "clip_vektor_resample":
                if layer_clip is None:
                    return None, (
                        "Layer vektor untuk clip belum dipilih. "
                        "Analisis dibatalkan."), 0
                extent_sumber_clip = layer_clip.extent()
                crs_sumber_clip = layer_clip.crs()
                sumber_clip = "extent layer '{}'".format(
                    layer_clip.name())
                if extent_sumber_clip.isEmpty() \
                        or extent_sumber_clip.width() <= 0 \
                        or extent_sumber_clip.height() <= 0:
                    return None, (
                        "Extent layer '{}' kosong. Periksa layer "
                        "vektornya, lalu klik lagi. Analisis "
                        "dibatalkan.".format(layer_clip.name())), 0
                if not crs_sumber_clip.isValid():
                    return None, (
                        "CRS layer '{}' belum terdefinisi, extent-nya "
                        "tidak bisa dicocokkan ke DEM. Set CRS layer "
                        "itu dulu (klik kanan layer > Layer CRS > Set "
                        "Layer CRS), lalu klik lagi. Analisis "
                        "dibatalkan.".format(layer_clip.name())), 0
            else:
                canvas = self.iface.mapCanvas()
                extent_sumber_clip = canvas.extent() \
                    if canvas is not None else QgsRectangle()
                if extent_sumber_clip.isEmpty() \
                        or extent_sumber_clip.width() <= 0:
                    return None, (
                        "Extent canvas kosong. Zoom dulu ke area DEM "
                        "yang mau dianalisis, lalu klik lagi. "
                        "Analisis dibatalkan."), 0
                crs_sumber_clip = canvas.mapSettings().destinationCrs()
                sumber_clip = "extent canvas"
            if crs_sumber_clip.isValid() and crs_layer.isValid() \
                    and crs_sumber_clip != crs_layer:
                tr = QgsCoordinateTransform(
                    crs_sumber_clip, crs_layer, QgsProject.instance())
                extent_sumber_clip = tr.transformBoundingBox(
                    extent_sumber_clip)
            extent_clip = extent_sumber_clip.intersect(extent_layer)
            if extent_clip.isEmpty() or extent_clip.width() <= 0 \
                    or extent_clip.height() <= 0:
                return None, (
                    "{} tidak beririsan dengan DEM. Periksa posisi/"
                    "CRS-nya terhadap DEM dulu. Analisis dibatalkan."
                    .format(sumber_clip.capitalize())), 0

        extent_sumber = extent_clip if extent_clip is not None \
            else extent_layer

        # CRS target: UTM setempat bila DEM geografis, selain itu
        # CRS layer apa adanya (diasumsikan meter).
        geografis = crs_layer.isGeographic() if crs_layer.isValid() \
            else False
        if geografis:
            pusat = extent_sumber.center()
            zona = int((pusat.x() + 180) // 6) + 1
            epsg = (32600 if pusat.y() >= 0 else 32700) + zona
            crs_target = QgsCoordinateReferenceSystem(
                "EPSG:{}".format(epsg))
        else:
            crs_target = crs_layer

        # Extent target dalam CRS target.
        if crs_target.isValid() and crs_layer.isValid() \
                and crs_target != crs_layer:
            tr = QgsCoordinateTransform(
                crs_layer, crs_target, QgsProject.instance())
            extent_target = tr.transformBoundingBox(extent_sumber)
        else:
            extent_target = QgsRectangle(extent_sumber)

        # Resolusi target (meter): pilihan pengguna, atau asli.
        if mode in ("clip_resample", "clip_vektor_resample",
                    "resample"):
            resolusi_target = float(resolusi)
        elif geografis:
            # Ukuran piksel asli derajat -> meter kira-kira.
            lat = extent_sumber.center().y()
            resolusi_target = max(
                1.0, layer.rasterUnitsPerPixelX()
                * 111320.0 * max(0.2, math.cos(math.radians(lat))))
        else:
            resolusi_target = max(
                0.01, layer.rasterUnitsPerPixelX())

        kolom = max(1, int(math.ceil(
            extent_target.width() / resolusi_target)))
        baris = max(1, int(math.ceil(
            extent_target.height() / resolusi_target)))
        estimasi_sel = kolom * baris

        # DEM penuh, sudah proyeksi meter, tanpa clip/resample:
        # tidak perlu warp sama sekali.
        if mode == "penuh" and not geografis:
            return layer, (
                "Memakai seluruh DEM resolusi asli ({} x {} sel)."
                .format(self._fmt_ribuan(layer.width()),
                        self._fmt_ribuan(layer.height()))), estimasi_sel

        if not self._algoritma_ada("gdal:warpreproject"):
            return None, (
                "Algoritma gdal:warpreproject tidak tersedia, DEM "
                "tidak bisa di-clip/resample dengan aman. Aktifkan "
                "provider GDAL di Processing > Options > Providers. "
                "Analisis dibatalkan, DEM penuh tidak dijalankan."
            ), 0

        hasil = self._jalankan_dengan_feedback(
            processing, "gdal:warpreproject", {
                "INPUT": layer,
                "SOURCE_CRS": crs_layer,
                "TARGET_CRS": crs_target,
                "RESAMPLING": 1,  # bilinear, halus untuk DEM
                "NODATA": None,
                "TARGET_RESOLUTION": resolusi_target,
                "OPTIONS": "",
                "DATA_TYPE": 0,
                "TARGET_EXTENT": "{},{},{},{}".format(
                    extent_target.xMinimum(), extent_target.xMaximum(),
                    extent_target.yMinimum(), extent_target.yMaximum()),
                "TARGET_EXTENT_CRS": crs_target,
                "MULTITHREADING": True,
                "EXTRA": "",
                "OUTPUT": "TEMPORARY_OUTPUT",
            },
            "Menyiapkan DEM (clip/resample)", dialog)
        if hasil is None:
            return None, "Dibatalkan saat menyiapkan DEM.", 0
        dem = hasil.get("OUTPUT")
        if dem is None:
            return None, (
                "Clip/resample DEM tidak menghasilkan output. "
                "Analisis dibatalkan."), 0
        catatan = (
            "DEM disiapkan{}: {} x {} sel (estimasi), resolusi "
            "{:.1f} m, CRS {}.".format(
                " (clip ke {})".format(sumber_clip)
                if sumber_clip else "",
                self._fmt_ribuan(kolom), self._fmt_ribuan(baris),
                resolusi_target,
                crs_target.authid() if crs_target.isValid() else "-"))
        return dem, catatan, estimasi_sel

    def _output_opsional(self, alg_id, nama):
        """None bila parameter output opsional (tidak usah dihitung),
        selain itu TEMPORARY_OUTPUT agar algoritma tetap jalan."""
        try:
            alg = QgsApplication.processingRegistry().algorithmById(alg_id)
            param = alg.parameterDefinition(nama)
            if param is not None and QgsProcessingParameterDefinition \
                    is not None and (
                        param.flags()
                        & QgsProcessingParameterDefinition.FlagOptional):
                return None
        except Exception:
            pass
        return "TEMPORARY_OUTPUT"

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
        if not self._algoritma_ada("grass7:r.watershed"):
            self._tulis_output(
                "Analisis DAS belum bisa jalan: provider GRASS (grass7:r.watershed) "
                "tidak tersedia di QGIS ini. Aktifkan di Processing > Options > "
                "Providers > GRASS, atau install plugin WhiteboxTools/SAGA. "
                "Plugin tidak pura-pura membuat DAS tanpa algoritma hidrologi.")
            return

        # --- Peringatan ukuran raster sebelum apa pun jalan ---
        kolom, baris = layer.width(), layer.height()
        total_sel = kolom * baris
        ukuran_piksel = layer.rasterUnitsPerPixelX()
        satuan = "derajat" if (layer.crs().isValid()
                               and layer.crs().isGeographic()) else "satuan CRS"
        pilihan = [
            "Clip ke extent canvas + resample 30 m (disarankan)",
            "Clip ke extent layer vektor pilihan + resample 30 m",
            "Clip ke extent canvas saja (resolusi asli)",
            "Resample saja, seluruh DEM (resolusi ditanyakan)",
            "Seluruh DEM resolusi asli (berat, bisa lama sekali)",
            "Batal",
        ]
        teks_peringatan = (
            "DEM '{}': {} kolom x {} baris = {} sel, piksel {:.6g} {}.\n"
            "Watershed di DEM satu lembar penuh bisa membuat QGIS "
            "not responding lama sekali.\n"
            "Pilih cara menyiapkan DEM dulu:"
        ).format(layer.name(), self._fmt_ribuan(kolom),
                 self._fmt_ribuan(baris), self._fmt_ribuan(total_sel),
                 ukuran_piksel, satuan)
        dipilih, ok = QInputDialog.getItem(
            self.iface.mainWindow(), "IanTools — Analisis DAS",
            teks_peringatan, pilihan, 0, False)
        if not ok or dipilih == "Batal":
            self._tulis_output(
                "Analisis DAS dibatalkan, tidak ada proses yang jalan.")
            return
        mode = {
            pilihan[0]: "clip_resample",
            pilihan[1]: "clip_vektor_resample",
            pilihan[2]: "clip",
            pilihan[3]: "resample",
            pilihan[4]: "penuh",
        }[dipilih]

        # Clip ke layer vektor: tanya layernya, default layer yang
        # namanya mengandung "wiup" bila ada (mis. "wiup — entities"
        # dari DXF), selain itu layer vektor pertama.
        layer_clip = None
        if mode == "clip_vektor_resample":
            layer_vektor = [
                lyr for lyr in
                QgsProject.instance().mapLayers().values()
                if isinstance(lyr, QgsVectorLayer) and lyr.isValid()
                and not lyr.extent().isEmpty()]
            if not layer_vektor:
                self._tulis_output(
                    "Tidak ada layer vektor di project untuk clip. "
                    "Tambahkan dulu layer batasnya (mis. WIUP), atau "
                    "pilih clip ke extent canvas. Analisis "
                    "dibatalkan, tidak ada proses yang jalan.")
                return
            label_layer = []
            for i, lyr in enumerate(layer_vektor):
                nama = lyr.name()
                if [l.name() for l in layer_vektor].count(nama) > 1:
                    nama = "{} ({})".format(nama, i + 1)
                label_layer.append(nama)
            indeks_default = 0
            for i, lyr in enumerate(layer_vektor):
                if "wiup" in lyr.name().lower():
                    indeks_default = i
                    break
            dipilih_layer, ok = QInputDialog.getItem(
                self.iface.mainWindow(), "IanTools — Analisis DAS",
                "Clip DEM ke extent layer vektor:",
                label_layer, indeks_default, False)
            if not ok:
                self._tulis_output(
                    "Analisis DAS dibatalkan, tidak ada proses "
                    "yang jalan.")
                return
            layer_clip = layer_vektor[label_layer.index(dipilih_layer)]

        resolusi = 30.0
        if mode in ("clip_resample", "clip_vektor_resample",
                    "resample"):
            resolusi, ok = QInputDialog.getDouble(
                self.iface.mainWindow(), "IanTools — Analisis DAS",
                "Resolusi DEM hasil resample (m):",
                30.0, 1.0, 1000.0, 1)
            if not ok:
                self._tulis_output(
                    "Analisis DAS dibatalkan, tidak ada proses yang jalan.")
                return

        # Ambang akumulasi aliran ditanyakan nanti, sesudah DEM
        # disiapkan, supaya default-nya bisa menyesuaikan ukuran
        # DEM hasil clip/resample (bukan DEM aslinya).

        # --- Jalankan dengan dialog progres; UI dikunci dari klik
        # ulang selama proses, tombol Batalkan tetap hidup. ---
        dialog = QProgressDialog(
            "Menyiapkan analisis DAS...", "Batalkan", 0, 100,
            self.iface.mainWindow())
        dialog.setWindowTitle("IanTools — Analisis DAS")
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.setMinimumDuration(0)
        self._das_berjalan = True
        tombol_dock = []
        if self.dock is not None:
            tombol_dock = self.dock.findChildren(QPushButton)
        for tombol in tombol_dock:
            tombol.setEnabled(False)
        for action in self.actions:
            action.setEnabled(False)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            dem, catatan_siap, estimasi_sel = self._siapkan_dem_das(
                processing, layer, mode, resolusi, dialog,
                layer_clip=layer_clip)
            if dem is None:
                self._tulis_output(catatan_siap)
                return

            # Konfirmasi terakhir, terutama bila sel masih raksasa.
            if estimasi_sel > 20000000:
                dialog.hide()
                jawab = QMessageBox.question(
                    self.iface.mainWindow(), "IanTools — Analisis DAS",
                    "{}\nItu masih {} sel, watershed bisa sangat lama "
                    "dan QGIS terasa membeku.\nTetap lanjut?".format(
                        catatan_siap, self._fmt_ribuan(estimasi_sel)),
                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                if jawab != QMessageBox.Yes:
                    self._tulis_output(
                        "Analisis DAS dibatalkan sebelum watershed "
                        "jalan. Kecilkan extent clip atau naikkan "
                        "resolusi resample, lalu coba lagi.")
                    return

            catatan = [catatan_siap]

            # Ambang akumulasi aliran: default 1% jumlah sel DEM
            # hasil persiapan, dibatasi 50-5.000 sel. Ambang tetap
            # besar (mis. 5.000) di DEM clip kecil (mis. 98 x 79 =
            # 7.742 sel) membuat basin dan jaringan sungai kosong,
            # karena hampir tidak ada sel yang akumulasinya
            # mencapai ambang itu.
            ambang_default = max(
                50, min(5000, int(round(estimasi_sel * 0.01))))
            dialog.hide()
            ambang, ok = QInputDialog.getInt(
                self.iface.mainWindow(), "IanTools — Analisis DAS",
                "DEM hasil persiapan kira-kira {} sel.\n"
                "Ambang akumulasi aliran (sel) untuk batas DAS dan "
                "jaringan sungai:\n"
                "Ambang kecil = jaringan sungai rapat, basin "
                "kecil-kecil banyak. Ambang besar = hanya sungai "
                "utama, basin besar-besar sedikit. Ambang mendekati "
                "atau melebihi jumlah sel DEM membuat basin dan "
                "jaringan sungai kosong.\n"
                "Default {} sel = 1% jumlah sel DEM hasil persiapan "
                "(dibatasi 50-5.000 sel).".format(
                    self._fmt_ribuan(estimasi_sel),
                    self._fmt_ribuan(ambang_default)),
                ambang_default, 10, 10000000)
            if not ok:
                self._tulis_output(
                    "Analisis DAS dibatalkan, DEM hasil persiapan "
                    "tidak dipakai dan tidak ada layer hasil yang "
                    "ditambahkan.")
                return
            if ambang >= estimasi_sel:
                catatan.append(
                    "Peringatan: ambang {} sel mendekati/melebihi "
                    "jumlah sel DEM hasil persiapan ({} sel), basin "
                    "dan jaringan sungai kemungkinan kosong. Kecilkan "
                    "ambang lalu klik lagi bila hasilnya kosong."
                    .format(self._fmt_ribuan(ambang),
                            self._fmt_ribuan(estimasi_sel)))

            if self._algoritma_ada("grass7:r.fill.dir"):
                try:
                    hasil_fill = self._jalankan_dengan_feedback(
                        processing, "grass7:r.fill.dir", {
                            "input": dem, "format": 0,
                            "output": "TEMPORARY_OUTPUT",
                            "direction": self._output_opsional(
                                "grass7:r.fill.dir", "direction"),
                            "areas": self._output_opsional(
                                "grass7:r.fill.dir", "areas"),
                            "GRASS_REGION_PARAMETER": None,
                            "GRASS_REGION_CELLSIZE_PARAMETER": 0,
                            "GRASS_RASTER_FORMAT_OPT": "",
                            "GRASS_RASTER_FORMAT_META": ""},
                        "Fill sink DEM (r.fill.dir)", dialog)
                except Exception:
                    hasil_fill = {}
                    catatan.append(
                        "Fill sink gagal, lanjut dengan DEM apa adanya.")
                if hasil_fill is None:
                    self._tulis_output(
                        "Analisis DAS dibatalkan saat fill sink, "
                        "tidak ada layer hasil yang ditambahkan.")
                    return
                if hasil_fill.get("output") is not None:
                    dem = hasil_fill["output"]

            hasil = self._jalankan_dengan_feedback(
                processing, "grass7:r.watershed", {
                    "elevation": dem, "depression": None, "flow": None,
                    "disturbed_land": None, "blocking": None,
                    "threshold": ambang, "max_slope_length": None,
                    "convergence": 5, "memory": 1024, "-s": False,
                    "-m": False, "-4": False, "-a": False, "-b": False,
                    "accumulation": "TEMPORARY_OUTPUT",
                    "drainage": self._output_opsional(
                        "grass7:r.watershed", "drainage"),
                    "basin": "TEMPORARY_OUTPUT",
                    "stream": "TEMPORARY_OUTPUT",
                    "half_basin": self._output_opsional(
                        "grass7:r.watershed", "half_basin"),
                    "length_slope": self._output_opsional(
                        "grass7:r.watershed", "length_slope"),
                    "slope_steepness": self._output_opsional(
                        "grass7:r.watershed", "slope_steepness"),
                    "tci": self._output_opsional(
                        "grass7:r.watershed", "tci"),
                    "spi": self._output_opsional(
                        "grass7:r.watershed", "spi"),
                    "GRASS_REGION_PARAMETER": None,
                    "GRASS_REGION_CELLSIZE_PARAMETER": 0,
                    "GRASS_RASTER_FORMAT_OPT": "",
                    "GRASS_RASTER_FORMAT_META": ""},
                "Watershed (r.watershed)", dialog)
            if hasil is None:
                self._tulis_output(
                    "Analisis DAS dibatalkan saat watershed, "
                    "tidak ada layer hasil yang ditambahkan.")
                return
            self._tambah_hasil(hasil, "basin", "DAS (basin) - {}".format(layer.name()))
            self._tambah_hasil(hasil, "accumulation", "Akumulasi aliran - {}".format(layer.name()))
            self._tambah_hasil(hasil, "stream", "Jaringan sungai - {}".format(layer.name()))
            catatan.append(
                "Analisis DAS selesai via GRASS r.watershed (ambang {} sel, "
                "{:.2g}% dari DEM hasil persiapan): "
                "layer basin, akumulasi aliran, dan jaringan sungai ditambahkan. "
                "Kalau basin/jaringan sungai kosong atau terlalu rapat, "
                "klik lagi dan ubah ambangnya. "
                "Untuk batas DAS satu outlet, pakai r.water.outlet dengan titik outlet.".format(
                    self._fmt_ribuan(ambang),
                    100.0 * ambang / max(1, estimasi_sel)))
            self._tulis_output("\n".join(catatan))
        finally:
            self._das_berjalan = False
            QApplication.restoreOverrideCursor()
            for tombol in tombol_dock:
                tombol.setEnabled(True)
            for action in self.actions:
                action.setEnabled(True)
            dialog.close()


    # ------------------------------------------------------------------
    # 9. Sayatan A-A' + korelasi bor
    # ------------------------------------------------------------------
    def sayatan_bor(self):
        self._aman("membuat sayatan bor", self._sayatan_bor)

    def _crs_metrik_sayatan(self, garis, bor, geom_garis_asli):
        """Tentukan CRS meter bersama untuk garis + titik bor.

        Mengembalikan (crs_metrik, pesan_error). CRS geografis/derajat
        ditransform ke UTM setempat (dari centroid garis dalam
        bujur/lintang) agar jarak sayatan dan toleransi dalam meter,
        bukan derajat (penyebab lama: panjang sayatan terbaca 1 m).
        CRS tidak terdefinisi dengan koordinat tampak meter ditolak:
        zona UTM-nya tidak bisa ditebak dari angka meter saja.
        """
        crs_garis = garis.crs()
        crs_bor = bor.crs()

        def geografis(crs):
            try:
                return crs.isValid() and crs.isGeographic()
            except Exception:
                return False

        def satuan_meter(crs):
            try:
                return (crs.isValid()
                        and crs.mapUnits() == QgsUnitTypes.DistanceMeters)
            except Exception:
                return False

        # Keduanya sudah proyeksi meter: pakai CRS garis (bor
        # ditransform ke situ bila CRS-nya beda).
        if satuan_meter(crs_garis) and satuan_meter(crs_bor):
            return crs_garis, None

        # Tentukan CRS sumber bujur/lintang untuk centroid garis.
        pusat = geom_garis_asli.centroid().asPoint()
        if crs_garis.isValid():
            crs_sumber = crs_garis
        elif (-180.0 <= pusat.x() <= 180.0
              and -90.0 <= pusat.y() <= 90.0):
            # Tanpa CRS tetapi koordinat dalam rentang bujur/lintang:
            # anggap EPSG:4326.
            crs_sumber = QgsCoordinateReferenceSystem("EPSG:4326")
        else:
            return None, (
                "CRS layer garis/bor belum benar dan koordinatnya "
                "tampak sudah meter/UTM (centroid garis x {:.3f}, "
                "y {:.3f}), jadi jarak sayatan tidak bisa dihitung "
                "dengan benar. Set CRS layer garis dan titik bor ke "
                "CRS meter yang benar dulu (mis. EPSG:32751 untuk "
                "Sulawesi 51S; klik kanan layer > Layer CRS > Set "
                "Layer CRS), lalu klik tombol sayatan lagi.".format(
                    pusat.x(), pusat.y()))
        if not crs_bor.isValid() and not (
                -180.0 <= bor.extent().center().x() <= 180.0
                and -90.0 <= bor.extent().center().y() <= 90.0):
            return None, (
                "CRS layer titik bor belum terdefinisi dan "
                "koordinatnya tampak sudah meter/UTM. Set CRS layer "
                "titik bor ke CRS meter yang benar dulu (mis. "
                "EPSG:32751 untuk Sulawesi 51S), lalu klik tombol "
                "sayatan lagi.")
        # Centroid garis -> bujur/lintang -> zona UTM setempat.
        wgs = QgsCoordinateReferenceSystem("EPSG:4326")
        try:
            titik = QgsCoordinateTransform(
                crs_sumber, wgs, QgsProject.instance()).transform(pusat)
        except Exception:
            titik = None
        if (titik is None or not math.isfinite(titik.x())
                or not math.isfinite(titik.y())
                or not (-180.0 <= titik.x() <= 180.0)
                or not (-90.0 <= titik.y() <= 90.0)):
            return None, (
                "Centroid garis sayatan tidak terbaca sebagai "
                "bujur/lintang yang valid, jadi CRS meter setempat "
                "tidak bisa ditentukan. Set CRS layer garis dan "
                "titik bor ke CRS meter yang benar dulu (mis. UTM "
                "setempat), lalu klik tombol sayatan lagi.")
        zona = max(1, min(60, int((titik.x() + 180.0) // 6) + 1))
        epsg = (32600 if titik.y() >= 0 else 32700) + zona
        return QgsCoordinateReferenceSystem(
            "EPSG:{}".format(epsg)), None

    @staticmethod
    def _geom_ke_crs(geom, crs_asal, crs_tujuan):
        """Salin geometri dan transform ke CRS tujuan (meter)."""
        hasil = QgsGeometry(geom)
        if crs_asal.isValid() and crs_asal != crs_tujuan:
            hasil.transform(QgsCoordinateTransform(
                crs_asal, crs_tujuan, QgsProject.instance()))
        elif not crs_asal.isValid():
            # Koordinat tanpa CRS yang lolos validasi adalah
            # bujur/lintang (EPSG:4326).
            hasil.transform(QgsCoordinateTransform(
                QgsCoordinateReferenceSystem("EPSG:4326"), crs_tujuan,
                QgsProject.instance()))
        return hasil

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
        # Default dialog auto-terdeteksi dari nama field umum, agar
        # tidak salah pilih (mis. tebal terbaca z_collar/x dan
        # collar terbaca 0).
        f_nama = self._pilih_field(
            bor, "Field nama bor:",
            kandidat=["hole_id", "holeid", "id_bor", "bh_id",
                      "nama_bor", "borehole", "hole", "nama"])
        f_elev = self._pilih_field(
            bor, "Field elevasi collar (m):", True,
            kandidat=["z_collar", "collar_elev", "elev_collar",
                      "elevasi_collar", "collar", "elevasi",
                      "elevation", "z"])
        f_lito = self._pilih_field(
            bor, "Field litologi:",
            kandidat=["litho", "litologi", "lithology", "lith",
                      "rock_type", "ore_type"])
        f_tebal = self._pilih_field(
            bor, "Field tebal interval (m):", True,
            kandidat=["tebal", "thickness", "thick",
                      "tebal_interval", "interval_thickness"])
        if None in (f_nama, f_elev, f_lito, f_tebal):
            return
        if f_tebal == f_elev:
            self._tulis_output(
                "Field tebal dan elevasi collar tidak boleh sama "
                "('{}'). Pilih field tebal interval yang benar, "
                "lalu klik tombol sayatan lagi.".format(f_tebal))
            return
        # Field kedalaman from/to (bila ada) dipakai mengurutkan
        # interval dan menghitung tebal = to - from, agar urutan
        # lapisan tidak bergantung urutan baris data.
        nama_field = [fld.name() for fld in bor.fields()]
        def _cari_field(kandidat):
            for k in kandidat:
                for nf in nama_field:
                    if nf.lower() == k:
                        return nf
            return None
        f_from = _cari_field(["dept_from", "depth_from", "from_m",
                              "depthfrom", "from"])
        f_to = _cari_field(["dept_to", "depth_to", "to_m",
                            "depthto", "to"])
        if f_from is None or f_to is None:
            f_from = f_to = None
        toleransi, ok = QInputDialog.getDouble(
            self.iface.mainWindow(), "IanTools — Sayatan A-A'",
            "Toleransi jarak bor dari garis sayatan (m):\n"
            "Hanya bor dalam jarak ini yang dipakai.",
            25.0, 0.0, 100000.0, 1)
        if not ok:
            return
        feat_garis = next(garis.getFeatures(), None)
        if feat_garis is None or not feat_garis.geometry() \
                or feat_garis.geometry().isEmpty():
            self._tulis_output("Layer garis sayatan kosong.")
            return
        # Semua jarak dihitung dalam CRS meter bersama. CRS derajat
        # ditransform ke UTM setempat; CRS meter salah label ditolak
        # dengan pesan jelas (lihat _crs_metrik_sayatan).
        crs_metrik, pesan_error = self._crs_metrik_sayatan(
            garis, bor, feat_garis.geometry())
        if crs_metrik is None:
            self._tulis_output(pesan_error)
            return
        geom_garis = self._geom_ke_crs(
            feat_garis.geometry(), garis.crs(), crs_metrik)
        panjang_garis = geom_garis.length()
        if not math.isfinite(panjang_garis) or panjang_garis <= 0:
            self._tulis_output(
                "Panjang garis sayatan tidak valid sesudah "
                "ditransform ke {}. Cek CRS layer garis.".format(
                    crs_metrik.authid()))
            return
        # Kelompokkan interval per bor, urutan sesuai urutan fitur.
        # Hanya bor dalam toleransi jarak tegak lurus dari garis
        # yang dipakai, agar penampang tidak menumpuk semua bor di
        # project (bug lama: 125 bor ikut semua).
        bor_dict = {}
        bor_ditolak = set()
        # Bor dengan baris tidak valid ditolak seluruhnya dan
        # namanya dilaporkan; baris buruk tidak dilewati diam-diam
        # karena lapisan di bawahnya akan ikut naik.
        bor_invalid = {}
        for urut, f in enumerate(bor.getFeatures()):
            nama_mentah = f[f_nama]
            nama = "" if nama_mentah is None else str(nama_mentah).strip()
            if not nama:
                nama = "(tanpa nama)"
            if not f.geometry() or f.geometry().isEmpty():
                bor_invalid.setdefault(nama, "geometri kosong")
                continue
            try:
                elev = float(f[f_elev]); tebal = float(f[f_tebal])
            except (TypeError, ValueError):
                bor_invalid.setdefault(
                    nama, "elevasi collar/tebal kosong atau bukan angka")
                continue
            if not math.isfinite(elev) or not math.isfinite(tebal) \
                    or tebal <= 0:
                bor_invalid.setdefault(
                    nama, "elevasi collar/tebal tidak valid")
                continue
            kunci_urut = float(urut)
            if f_from is not None:
                try:
                    d_from = float(f[f_from]); d_to = float(f[f_to])
                except (TypeError, ValueError):
                    bor_invalid.setdefault(
                        nama, "kedalaman from/to kosong atau bukan angka")
                    continue
                if not math.isfinite(d_from) or not math.isfinite(d_to) \
                        or d_to <= d_from:
                    bor_invalid.setdefault(
                        nama, "kedalaman from/to tidak konsisten "
                              "(to harus > from)")
                    continue
                # Tebal dari kedalaman lebih dapat dipercaya
                # daripada field tebal yang mungkin salah isi.
                tebal = d_to - d_from
                kunci_urut = d_from
            geom_titik = self._geom_ke_crs(
                f.geometry(), bor.crs(), crs_metrik)
            jarak_tegak = geom_garis.distance(geom_titik)
            if jarak_tegak > toleransi:
                bor_ditolak.add(nama)
                continue
            jarak = geom_garis.lineLocatePoint(geom_titik)
            entri = bor_dict.setdefault(nama, {
                "nama": nama, "jarak": jarak, "elev": elev,
                "jarak_tegak": jarak_tegak, "interval": []})
            entri["interval"].append((kunci_urut, str(f[f_lito]), tebal))
        for nama in bor_invalid:
            bor_dict.pop(nama, None)
            bor_ditolak.discard(nama)
        for entri in bor_dict.values():
            entri["interval"] = [
                (lito, tebal) for _k, lito, tebal in
                sorted(entri["interval"], key=lambda t: t[0])]
        daftar = sorted(bor_dict.values(), key=lambda b: b["jarak"])
        teks_invalid = ""
        if bor_invalid:
            teks_invalid = (
                " Bor ditolak karena data tidak valid: {}.".format(
                    "; ".join("{} ({})".format(n, a) for n, a in
                              sorted(bor_invalid.items()))))
        if len(daftar) < 2:
            self._tulis_output(
                "Minimal 2 bor dalam toleransi {:.0f} m dari garis "
                "sayatan, ditemukan {} bor ({} bor di luar "
                "toleransi). Perbesar toleransi atau geser garis "
                "sayatan melewati titik bor, lalu coba lagi. "
                "Field terpilih: nama={}, collar={}, litologi={}, "
                "tebal={}.{}".format(
                    toleransi, len(daftar), len(bor_ditolak),
                    f_nama, f_elev, f_lito, f_tebal, teks_invalid))
            return
        path, _ = QFileDialog.getSaveFileName(
            self.iface.mainWindow(), "Simpan penampang sayatan A-A'",
            "sayatan_AA.png", "PNG (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        cara = self._gambar_sayatan(daftar, path, panjang_garis)
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self._tulis_output(
            "Sayatan A-A' dibuat ({}) dari {} bor dalam toleransi "
            "{:.0f} m dari garis ({} bor di luar toleransi tidak "
            "dipakai): {}.\n"
            "Panjang garis sayatan: {:.0f} m (jarak dihitung dalam "
            "{}, meter).\n"
            "Field terpilih: nama={}, collar={}, litologi={}, "
            "tebal={}.\nFile: {}\n"
            "Perlapisan diinterpolasi lurus antar bor sejenis urutan interval; "
            "cek lagi korelasinya secara geologi sebelum dipakai.{}".format(
                cara, len(daftar), toleransi, len(bor_ditolak),
                ", ".join(b["nama"] for b in daftar), panjang_garis,
                crs_metrik.authid(), f_nama, f_elev, f_lito, f_tebal,
                path, teks_invalid))

    @staticmethod
    def _batas_bor(b):
        """Daftar zona (litologi, elev_atas, elev_bawah) dari collar.

        Interval berurutan dengan litologi sama digabung menjadi satu
        zona, sehingga garis gambar hanya muncul di kontak antar
        litologi berbeda, bukan di tiap batas interval (mis. 1 m).
        Litologi sama yang terpisah litologi lain tetap zona sendiri.
        Dipakai bersama renderer matplotlib dan fallback QPainter.
        """
        hasil, z = [], b["elev"]
        for lito, tebal in b["interval"]:
            bawah = z - tebal
            if hasil and hasil[-1][0].strip().lower() == \
                    str(lito).strip().lower():
                hasil[-1] = (hasil[-1][0], hasil[-1][1], bawah)
            else:
                hasil.append((lito, z, bawah))
            z = bawah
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

    def _gambar_sayatan(self, daftar, path, panjang_garis=None):
        lito_warna = self._warna_litologi(daftar)
        # Sumbu jarak = sepanjang garis A-A' dalam meter (0 di A,
        # panjang garis di A'), bukan rentang bor saja.
        if panjang_garis and panjang_garis > 0:
            x0, x1 = 0.0, float(panjang_garis)
        else:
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
                batas = self._batas_bor(b)
                for lito, z_top, z_bot in batas:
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
                # Label nama/collar/TD tepat sekali per bor,
                # bukan per interval.
                kedalaman = b["elev"] - batas[-1][2]
                ax.annotate(
                    "{}\nCollar {:.1f} m".format(b["nama"], b["elev"]),
                    (b["jarak"], b["elev"]),
                    textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=9, fontweight="bold", zorder=5)
                ax.annotate(
                    "TD {:.1f} m".format(kedalaman),
                    (b["jarak"], batas[-1][2]),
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
            batas = self._batas_bor(b)
            for lito, z_top, z_bot in batas:
                painter.setBrush(QColor(lito_warna[lito]))
                painter.setPen(QPen(QColor("black"), 1))
                painter.drawRect(
                    int(px(b["jarak"]) - lebar_px / 2), int(py(z_top)),
                    lebar_px, max(int(py(z_bot) - py(z_top)), 1))
            # Label nama/collar/TD tepat sekali per bor.
            kedalaman = b["elev"] - batas[-1][2]
            painter.setPen(QPen(QColor("black"), 1))
            painter.drawText(int(px(b["jarak"])) - 30,
                             int(py(b["elev"])) - 24, b["nama"])
            painter.drawText(int(px(b["jarak"])) - 45,
                             int(py(b["elev"])) - 8,
                             "Collar {:.1f} m".format(b["elev"]))
            painter.drawText(int(px(b["jarak"])) - 30,
                             int(py(batas[-1][2])) + 18,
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



    # ------------------------------------------------------------------
    # 11. Unduh DEM area layer (Copernicus GLO-30)
    # ------------------------------------------------------------------
    def unduh_dem(self):
        self._aman("mengunduh DEM area layer", self._unduh_dem)

    @staticmethod
    def _tile_copernicus(lon_sw, lat_sw):
        """Nama file + URL tile Copernicus GLO-30 1x1 derajat.

        Tile dinamai dari sudut barat daya (floor bujur/lintang),
        mis. lon 121,2 / lat -2,5 -> tile E121 S03.
        """
        belahan_lat = "N" if lat_sw >= 0 else "S"
        belahan_lon = "E" if lon_sw >= 0 else "W"
        nama = "Copernicus_DSM_COG_10_{}{:02d}_00_{}{:03d}_00_DEM".format(
            belahan_lat, abs(lat_sw), belahan_lon, abs(lon_sw))
        berkas = nama + ".tif"
        url = ("https://copernicus-dem-30m.s3.amazonaws.com/"
               "{}/{}".format(nama, berkas))
        return berkas, url

    def _unduh_dem(self):
        layer = self._layer_aktif()
        if layer is None:
            return
        crs = layer.crs()
        if not crs.isValid():
            self._tulis_output(
                "CRS layer '{}' belum terdefinisi, jadi extent-nya "
                "tidak bisa diubah ke bujur/lintang untuk mencari "
                "tile DEM. Set CRS layer dulu (klik kanan layer > "
                "Layer CRS > Set Layer CRS; untuk titik bor Sulawesi "
                "mis. EPSG:32751 / UTM 51S), lalu klik tombol ini "
                "lagi.".format(layer.name()))
            return
        extent = layer.extent()
        if extent.isEmpty():
            self._tulis_output(
                "Extent layer '{}' kosong, tidak ada area untuk "
                "diunduh DEM-nya.".format(layer.name()))
            return
        # Extent layer -> EPSG:4326 (bujur/lintang).
        if (crs.authid() or "").upper() == "EPSG:4326":
            rect = QgsRectangle(extent)
        else:
            wgs = QgsCoordinateReferenceSystem("EPSG:4326")
            tr = QgsCoordinateTransform(crs, wgs, QgsProject.instance())
            try:
                rect = tr.transformBoundingBox(extent)
            except Exception:
                rect = None
        # Validasi wajib, sama seperti tombol Zona UTM: hasil di luar
        # rentang bujur/lintang berarti CRS layer salah label
        # (koordinat meter dibaca derajat) — jangan unduh tile dari
        # angka mustahil itu.
        if (rect is None or rect.isEmpty()
                or not all(math.isfinite(v) for v in (
                    rect.xMinimum(), rect.xMaximum(),
                    rect.yMinimum(), rect.yMaximum()))
                or not (-180.0 <= rect.xMinimum() <= 180.0)
                or not (-180.0 <= rect.xMaximum() <= 180.0)
                or not (-90.0 <= rect.yMinimum() <= 90.0)
                or not (-90.0 <= rect.yMaximum() <= 90.0)):
            self._tulis_output(
                "Extent layer '{}' sesudah diubah ke bujur/lintang "
                "berada di luar rentang -180..180 / -90..90, jadi "
                "tile DEM TIDAK diunduh.\n"
                "Koordinat layer tampak sudah UTM/meter tetapi CRS "
                "layer belum benar (CRS sekarang: {}). Set CRS layer "
                "dulu (klik kanan layer > Layer CRS > Set Layer CRS; "
                "untuk titik bor Sulawesi mis. EPSG:32751 / UTM 51S), "
                "lalu klik tombol ini lagi.".format(
                    layer.name(),
                    crs.authid() or crs.description() or "tidak terdefinisi"))
            return
        buffer_km, ok = QInputDialog.getDouble(
            self.iface.mainWindow(), "IanTools — Unduh DEM",
            "Buffer di sekeliling extent layer (km):",
            2.0, 0.0, 50.0, 1)
        if not ok:
            return
        # Buffer km -> derajat (pendekatan: 1 derajat lintang
        # ~111,32 km; bujur menyusut mengikuti cos lintang).
        lat_tengah = max(-85.0, min(85.0, rect.center().y()))
        d_lat = buffer_km / 111.32
        d_lon = buffer_km / (111.32 * max(
            math.cos(math.radians(lat_tengah)), 0.01))
        xmin = max(-180.0, rect.xMinimum() - d_lon)
        xmax = min(180.0, rect.xMaximum() + d_lon)
        ymin = max(-90.0, rect.yMinimum() - d_lat)
        ymax = min(90.0, rect.yMaximum() + d_lat)
        # Tile 1x1 derajat yang menutupi extent + buffer. Sudut tile
        # adalah floor bujur/lintang; tepi tepat di bilangan bulat
        # tidak perlu tile sebelahnya (kurangi epsilon).
        tiles = []
        for lon_sw in range(int(math.floor(xmin)),
                            int(math.floor(xmax - 1e-9)) + 1):
            for lat_sw in range(int(math.floor(ymin)),
                                int(math.floor(ymax - 1e-9)) + 1):
                if -180 <= lon_sw < 180 and -90 <= lat_sw < 90:
                    tiles.append((lon_sw, lat_sw))
        if not tiles:
            self._tulis_output(
                "Tidak ada tile DEM yang menutupi extent layer '{}'."
                .format(layer.name()))
            return
        if len(tiles) > 16:
            jawab = QMessageBox.question(
                self.iface.mainWindow(), "IanTools — Unduh DEM",
                "Area ini butuh {} tile DEM (masing-masing bisa "
                "10-40 MB). Unduh semuanya?".format(len(tiles)),
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if jawab != QMessageBox.Yes:
                return
        folder = QFileDialog.getExistingDirectory(
            self.iface.mainWindow(),
            "Pilih folder simpan DEM Copernicus GLO-30")
        if not folder:
            return

        progres = QProgressDialog(
            "Mengunduh DEM Copernicus GLO-30 ({} tile)...".format(
                len(tiles)),
            "Batalkan", 0, 100, self.iface.mainWindow())
        progres.setWindowTitle("IanTools — Unduh DEM")
        progres.setWindowModality(Qt.WindowModal)
        progres.setMinimumDuration(0)
        progres.setValue(0)
        progres.show()

        terunduh = []   # path tile yang siap dipakai
        dipakai_ulang = []
        dilewati = []   # tile tidak ada di server (mis. lautan)
        gagal = []
        dibatalkan = False
        try:
            for i, (lon_sw, lat_sw) in enumerate(tiles):
                if progres.wasCanceled():
                    dibatalkan = True
                    break
                berkas, url = self._tile_copernicus(lon_sw, lat_sw)
                tujuan = os.path.join(folder, berkas)
                progres.setLabelText(
                    "Tile {}/{}: {}".format(i + 1, len(tiles), berkas))
                QApplication.processEvents()
                if (os.path.exists(tujuan)
                        and os.path.getsize(tujuan) > 1024 * 1024):
                    terunduh.append(tujuan)
                    dipakai_ulang.append(berkas)
                    progres.setValue(int((i + 1) * 100 / len(tiles)))
                    continue
                sementara = tujuan + ".part"
                try:
                    permintaan = urllib.request.Request(
                        url, headers={"User-Agent": "IanTools-QGIS"})
                    with urllib.request.urlopen(
                            permintaan, timeout=30) as respons:
                        total = respons.headers.get("Content-Length")
                        total = int(total) if total else 0
                        terbaca = 0
                        with open(sementara, "wb") as fh:
                            while True:
                                if progres.wasCanceled():
                                    dibatalkan = True
                                    break
                                potong = respons.read(256 * 1024)
                                if not potong:
                                    break
                                fh.write(potong)
                                terbaca += len(potong)
                                if total:
                                    fraksi = terbaca / float(total)
                                    progres.setValue(int(
                                        (i + fraksi) * 100 / len(tiles)))
                                QApplication.processEvents()
                    if dibatalkan:
                        if os.path.exists(sementara):
                            os.remove(sementara)
                        break
                    os.replace(sementara, tujuan)
                    terunduh.append(tujuan)
                except urllib.error.HTTPError as e:
                    if os.path.exists(sementara):
                        os.remove(sementara)
                    if e.code == 404:
                        # Tile lautan / di luar cakupan memang tidak
                        # diterbitkan; lewati, bukan kegagalan.
                        dilewati.append(berkas)
                    else:
                        gagal.append("{} (HTTP {})".format(berkas, e.code))
                except (urllib.error.URLError, OSError) as e:
                    if os.path.exists(sementara):
                        os.remove(sementara)
                    gagal.append("{} ({})".format(berkas, e))
                    # Offline / server tak terjangkau: berhenti, jangan
                    # mengulang timeout untuk tiap tile.
                    break
                progres.setValue(int((i + 1) * 100 / len(tiles)))
                QApplication.processEvents()
        finally:
            progres.close()

        catatan_sumber = (
            "Sumber: Copernicus DEM GLO-30 (DSM 30 m, publik dari "
            "AWS). Ini BUKAN DEMNAS BIG — DEMNAS perlu diunduh "
            "manual dari situs BIG. Copernicus GLO-30 adalah model "
            "permukaan (termasuk vegetasi/bangunan) resolusi 30 m, "
            "jadi lebih kasar dari DEMNAS, tetapi cukup untuk "
            "kontur/DAS awal di sekitar area layer.")
        if dibatalkan:
            self._tulis_output(
                "Unduhan DEM dibatalkan. Tile yang sudah selesai "
                "tetap ada di folder {} ({} tile), belum ditambahkan "
                "ke project.\n{}".format(
                    folder, len(terunduh), catatan_sumber))
            return
        if not terunduh:
            rincian = []
            if dilewati:
                rincian.append(
                    "Tile tidak ada di server (kemungkinan lautan / "
                    "di luar cakupan): " + ", ".join(dilewati))
            if gagal:
                rincian.append(
                    "Gagal unduh: " + "; ".join(gagal) +
                    "\nPeriksa koneksi internet lalu coba lagi — "
                    "plugin ini butuh internet untuk mengunduh DEM.")
            self._tulis_output(
                "Tidak ada tile DEM yang berhasil diunduh untuk "
                "extent layer '{}'.\n{}\n{}".format(
                    layer.name(), "\n".join(rincian), catatan_sumber))
            return

        # Clip ke extent + buffer bila Processing/GDAL tersedia;
        # kalau tidak, tambahkan tile apa adanya.
        ditambahkan = []
        catatan_clip = ""
        processing = self._processing()
        if processing is not None and self._algoritma_ada(
                "gdal:cliprasterbyextent"):
            try:
                masukan = terunduh[0]
                if len(terunduh) > 1:
                    if not self._algoritma_ada("gdal:merge"):
                        raise RuntimeError("gdal:merge tidak tersedia")
                    gabungan = os.path.join(
                        folder, "DEM_Copernicus_GLO30_gabungan.tif")
                    processing.run("gdal:merge", {
                        "INPUT": terunduh,
                        "PCT": False,
                        "SEPARATE": False,
                        "NODATA_INPUT": None,
                        "NODATA_OUTPUT": None,
                        "OPTIONS": "",
                        "DATA_TYPE": 0,
                        "OUTPUT": gabungan,
                    })
                    masukan = gabungan
                hasil_clip = os.path.join(
                    folder, "DEM_Copernicus_GLO30_clip.tif")
                processing.run("gdal:cliprasterbyextent", {
                    "INPUT": masukan,
                    "PROJWIN": "{},{},{},{}".format(xmin, xmax, ymin, ymax),
                    "OVERCRS": False,
                    "NODATA": None,
                    "OPTIONS": "",
                    "DATA_TYPE": 0,
                    "OUTPUT": hasil_clip,
                })
                if not os.path.exists(hasil_clip):
                    raise RuntimeError("file hasil clip tidak terbentuk")
                lyr = QgsRasterLayer(
                    hasil_clip, "DEM Copernicus GLO-30 (clip area layer)")
                if not lyr.isValid():
                    raise RuntimeError("layer hasil clip tidak valid")
                QgsProject.instance().addMapLayer(lyr)
                ditambahkan.append(hasil_clip)
            except Exception as e:
                catatan_clip = (
                    "Clip ke extent+buffer gagal ({}), tile DEM "
                    "ditambahkan apa adanya.".format(e))
                ditambahkan = []
        else:
            catatan_clip = (
                "Processing/GDAL tidak tersedia, tile DEM "
                "ditambahkan apa adanya tanpa clip.")
        if not ditambahkan:
            for path in terunduh:
                nama_tile = os.path.splitext(os.path.basename(path))[0]
                lyr = QgsRasterLayer(
                    path, "DEM Copernicus GLO-30 {}".format(nama_tile))
                if lyr.isValid():
                    QgsProject.instance().addMapLayer(lyr)
                    ditambahkan.append(path)

        baris = [
            "DEM area layer '{}' selesai.".format(layer.name()),
            "Extent + buffer {} km: bujur {:.5f}..{:.5f}, "
            "lintang {:.5f}..{:.5f}".format(
                _fmt_angka(buffer_km), xmin, xmax, ymin, ymax),
            "Tile siap: {} ({} baru diunduh, {} sudah ada di folder)"
            .format(len(terunduh),
                    len(terunduh) - len(dipakai_ulang),
                    len(dipakai_ulang)),
            "Folder simpan: {}".format(folder),
            "Ditambahkan ke project: {}".format(
                ", ".join(os.path.basename(p) for p in ditambahkan)
                or "tidak ada (layer raster tidak valid)"),
        ]
        if dilewati:
            baris.append(
                "Tile dilewati, tidak ada di server (lautan/di luar "
                "cakupan): " + ", ".join(dilewati))
        if gagal:
            baris.append(
                "Tile gagal diunduh: " + "; ".join(gagal) +
                " — periksa internet, klik tombol ini lagi untuk "
                "melanjutkan (tile yang sudah ada dipakai ulang).")
        if catatan_clip:
            baris.append(catatan_clip)
        baris.append(catatan_sumber)
        baris.append(
            "Langkah berikutnya: jadikan layer DEM ini layer aktif, "
            "lalu tombol 7 (kontur + Van Zuidam) atau tombol 8 "
            "(DAS, clip ke canvas area WIUP dulu).")
        self._tulis_output("\n".join(baris))
