# IanTools — Plugin QGIS untuk Peta Tambang

## ⬇️ [DOWNLOAD IanTools.zip](https://github.com/Arsan01/QGIS-Plugin_instan/raw/main/IanTools.zip)

**Cara install:** klik tombol download di atas → buka QGIS →
**Plugins → Manage and Install Plugins → Install from ZIP** →
pilih file `IanTools.zip` yang baru diunduh → **Install Plugin** →
restart QGIS. Selesai, panel IanTools muncul di QGIS kamu.

Plugin QGIS 3.x oleh Muhammad Sanjaya Ardy Wibowo & Jung Lee-an
(versi 1.8.0). Panel (dock) + menu + toolbar dengan 11 tombol alat
bantu peta tambang dan geologi: layout peta formal A3, kontur
mayor/minor + kelas lereng Van Zuidam, analisis DAS, sayatan A-A'
korelasi bor, geostatistik dasar, zona UTM, dan unduh DEM
Copernicus GLO-30.

## Fitur

1. **Info Layer Aktif** — nama, tipe, CRS, extent, geometri, jumlah fitur,
   dan daftar field layer yang sedang dipilih.
2. **Zoom ke Layer Aktif** — canvas langsung fokus ke extent layer aktif.
3. **Export Layer ke GeoPackage** — layer vektor aktif diexport ke file
   `.gpkg` lewat dialog simpan file.
4. **Buat Layout Peta Sederhana** — print layout (A4 landscape) dari tampilan
   canvas: peta utama, judul, panah utara (teks), skala batang di bawah
   peta, plus panel kanan berisi legenda otomatis dan peta inset
   overview (kotak posisi peta utama).
5. **Buat Layout Peta Formal** — print layout **A3 landscape**
   berstruktur contoh peta sequence tambang: panel peta kiri besar
   dengan grid ganda UTM (angka meter) + geografis DMS di tepi dan
   garis grid dalam peta, extent-nya fokus layer aktif + buffer
   10%; panel kanan **berkotak per bagian** berisi judul
   multi-baris, kompas bintang **U/B/T/S** + skala batang + Skala
   angka, SISTEM REFERENSI KOORDINAT (WGS-1984/UTM/zona dari CRS),
   LEGENDA satu kolom, TABEL TONASE opsional, INSERT PETA overview
   kotak merah, INFORMASI/footer, dan placeholder logo. Klik
   tombolnya menanyakan berurutan: jenis peta (Kontur/Topografi,
   Kemajuan Tambang/Sequence, Kelas Lereng, DAS, Geologi, Umum —
   judul default menyesuaikan), layer yang masuk legenda
   (checkbox, default layer terlihat), judul, tabel tonase
   opsional isi manual `Nama | BCM | Tonase`, lalu
   informasi/footer.
6. **Zona UTM Layer Aktif** — dari centroid layer aktif (ditransform ke
   EPSG:4326) dihitung zona UTM dan EPSG-nya (326xx belahan utara,
   327xx belahan selatan). Contoh Lampung: zona 48S, EPSG:32748.
   Bila CRS layer sudah UTM, zona dibaca dari CRS-nya. Bila
   koordinat layer tampak sudah meter/UTM tetapi CRS-nya belum
   benar (mis. titik bor x=334298, y=9722575 masih berlabel
   EPSG:4326), plugin **tidak** menghitung zona dari angka itu —
   koordinat meter saja memang tidak bisa menentukan zona.
   Sebagai gantinya muncul daftar daerah Indonesia (Bangka 48S,
   Sulawesi Tengah/Tenggara 51S, Papua 52S/53S/54S, dst.) plus
   pilihan ketik zona manual (mis. `51S`) atau batal. Pilih
   daerahnya untuk dapat zona + EPSG, lalu set CRS layer ke EPSG
   itu (klik kanan layer > Layer CRS > Set Layer CRS) dan klik
   tombol ini lagi untuk verifikasi. Daerah yang membentang
   melewati batas zona/khatulistiwa bisa beda zona di ujungnya.
7. **Kontur Mayor/Minor + Van Zuidam** — layer aktif harus raster DEM.
   Membuat layer kontur (`gdal:contour`, interval minor ditanyakan,
   default 10 m), lalu interval kontur **mayor** ditanyakan (default
   5× interval minor, mis. minor 10 m → mayor 50 m). Kontur mayor
   digambar garis tebal cokelat gelap + label elevasi, kontur minor
   garis tipis abu kecokelatan (symbology rule-based pada field
   `elev`). Sesudah itu dibuat raster kelas lereng Van Zuidam dari
   slope persen:
   1 = datar 0–2%, 2 = landai 2–7%, 3 = miring 7–15%,
   4 = agak curam 15–30%, 5 = curam 30–70%, 6 = sangat curam 70–140%,
   7 = terjal >140%. **DEM geografis (derajat, mis. Copernicus
   GLO-30 tombol 11 / DEMNAS EPSG:4326) di-warp dulu ke UTM
   setempat** agar slope persen tidak salah skala (dx derajat
   membuat slope membengkak ~111.320x); DEM yang sudah proyeksi
   meter dipakai apa adanya. Simbologi kelas **paletted/unique
   values hijau–kuning–merah terpasang otomatis** dengan label
   kelasnya. Kalau algoritma GDAL/Processing tidak tersedia,
   plugin memberi pesan jelas, tidak error diam-diam.
8. **Analisis DAS (Watershed)** — dari DEM aktif memakai GRASS
   `r.fill.dir` (fill sink) + `r.watershed`: menghasilkan layer basin
   DAS, akumulasi aliran, dan jaringan sungai. Ambang akumulasi
   aliran (dalam sel) ditanyakan **sesudah DEM disiapkan**, dengan
   default **1% jumlah sel DEM hasil persiapan, dibatasi
   50–5.000 sel** (DEM clip 98 × 79 sel → default 77 sel): ambang
   kecil = jaringan sungai rapat, basin kecil-kecil banyak; ambang
   besar = hanya sungai utama, basin besar-besar sedikit; ambang
   mendekati/melebihi jumlah sel DEM membuat basin dan jaringan
   sungai kosong. **Sebelum jalan** plugin menampilkan ukuran
   raster (kolom × baris = total sel) dan meminta pilihan menyiapkan
   DEM: **clip ke extent canvas + resample 30 m** (default,
   disarankan — zoom dulu canvas ke area yang mau dianalisis),
   **clip ke extent layer vektor pilihan + resample 30 m** (layer
   vektornya ditanyakan, default layer bernama mengandung "wiup"
   bila ada; yang dipakai extent-nya, bukan mask poligon),
   clip saja, resample saja, seluruh DEM resolusi asli (berat,
   bisa lama sekali), atau batal. Resolusi resample ditanyakan
   (default 30 m). DEM geografis seperti DEMNAS (EPSG:4326)
   di-warp ke UTM setempat agar resolusi/ambang dalam meter benar.
   Selama proses ada dialog progres dengan tombol **Batalkan**;
   membatalkan di tahap mana pun tidak menambahkan layer hasil.
   Kalau DEM hasil persiapan masih di atas 20 juta sel, plugin
   minta konfirmasi sekali lagi (default: tidak lanjut).
   **Syarat: provider GRASS aktif** di
   Processing > Options > Providers. Kalau GRASS/SAGA/Whitebox tidak
   ada, plugin jujur bilang belum bisa — tidak pura-pura membuat DAS.
   Batas DAS satu outlet (titik pour point) belum termasuk; pakai
   `r.water.outlet` manual untuk itu.
9. **Sayatan A-A' + Korelasi Bor** — gambar **Penampang Korelasi Bor
   A-A'** sepanjang garis sayatan, label ujung **A** (kiri) dan **A'**
   (kanan), disimpan PNG dan langsung dibuka. Perlapisan berwarna
   menyambung antar titik bor (poligon antar interval sejenis;
   lapisan yang absen di satu bor menipis/pinch-out di bor itu),
   ada kolom log bor vertikal di posisi tiap bor dengan label nama
   bor, elevasi collar, dan kedalaman total (TD, sekali per bor),
   legenda litologi, serta keterangan panjang sayatan, skala
   horizontal/vertikal kira-kira (cetak A3), dan vertical
   exaggeration. Warna litologi tetap per nama: batubara hitam,
   sandstone/batupasir kuning, mudstone/batulumpur hijau, soil
   cokelat, limonit cokelat-oranye, saprolit kuning, bedrock abu;
   litologi lain memakai palet berputar. Bor diproyeksikan ke garis
   dan diurutkan jaraknya; batas lapisan diinterpolasi lurus antar
   bor (sederhana, bukan Leapfrog — korelasi geologinya tetap kamu
   yang nilai). Hanya bor dalam toleransi jarak dari garis
   (ditanyakan, default 25 m) yang dipakai. Default field dialog
   auto-terdeteksi (`hole_id`, `z_collar`, `litho`, `tebal`, dst.).
   Jarak dihitung dalam meter: CRS derajat ditransform ke UTM
   setempat; CRS meter salah label ditolak dengan pesan set CRS
   dulu. Memakai matplotlib kalau ada, kalau tidak fallback
   gambar QImage/QPainter dengan isi yang sama.
10. **Geostatistik Dasar** — layer titik aktif + field numerik pilihan
    (mis. kadar Ni): statistik n, min, max, mean, median, stdev, CV,
    plus variogram eksperimental isotropik (lebar lag ditanyakan)
    ditampilkan di panel dan bisa disimpan CSV. Maksimal 2.000 titik
    pertama untuk variogram agar tidak berat.
11. **Unduh DEM Area Layer** — butuh **internet**. Dari extent layer
    aktif (mis. titik bor / batas WIUP; CRS layer harus benar, mis.
    EPSG:32751 untuk Sulawesi) ditransform ke bujur/lintang, buffer
    ditanyakan (default 2 km, maks 50 km), lalu tile DEM
    **Copernicus GLO-30** 1×1 derajat yang menutupi area itu
    diunduh dari AWS publik
    (`copernicus-dem-30m.s3.amazonaws.com`) ke folder pilihanmu,
    dengan dialog progres + tombol Batalkan. Tile yang sudah ada di
    folder (>1 MB) dipakai ulang, jadi klik ulang sesudah gagal
    tidak mengunduh dari nol. Sesudahnya DEM di-clip ke
    extent+buffer (`gdal:cliprasterbyextent`, digabung dulu dengan
    `gdal:merge` bila lebih dari satu tile) dan ditambahkan ke
    project sebagai `DEM Copernicus GLO-30 (clip area layer)`;
    kalau Processing/GDAL tidak ada atau clip gagal, tile
    ditambahkan apa adanya dan alasannya ditulis di panel.
    **Ini bukan DEMNAS BIG** — DEMNAS perlu diunduh manual dari
    situs BIG. Copernicus GLO-30 adalah DSM (model permukaan,
    termasuk vegetasi/bangunan) resolusi 30 m, lebih kasar dari
    DEMNAS, tetapi cukup untuk kontur (tombol 7) dan DAS awal
    (tombol 8) di sekitar area layer. Tile lautan yang tidak
    diterbitkan server dilewati; offline/gagal unduh diberi pesan
    jelas, bukan crash. Area sangat luas (>16 tile) minta
    konfirmasi dulu karena tiap tile bisa 10–40 MB.

## Format Data Sayatan (tombol 9)

- **Layer garis**: satu garis sayatan dari A ke A' melintasi titik bor.
- **Layer titik bor**: **satu fitur per interval litologi**. Bor yang
  sama = beberapa titik dengan XY sama, urut dari atas ke bawah.
  Field yang ditanyakan saat tombol diklik:
  - nama bor (teks, mis. `BH-01`)
  - elevasi collar (numerik, meter)
  - litologi (teks, mis. `limonit`, `saprolit`, `bedrock`)
  - tebal interval (numerik, meter)

  Contoh isi untuk BH-01 (collar 845 m): limonit 12 m, saprolit 8 m,
  bedrock 20 m → tiga fitur titik di XY yang sama.
- Minimal 2 bor. Interval dikorelasikan per nama litologi + urutan
  kemunculannya antar bor tetangga, jadi samakan penulisan nama
  litologi dan urutannya antar bor. Lapisan yang hanya ada di satu
  bor digambar menipis (pinch-out) ke bor sebelahnya.

## Format Data Geostatistik (tombol 10)

- Layer titik (mis. komposit bor / titik sampel) dengan satu field
  numerik kadar. CRS sebaiknya proyeksi meter (UTM, lihat tombol 6)
  agar lag variogram dalam meter benar.

## Cara Install

1. Unduh `IanTools.zip` dari rilis, atau zip folder `IanTools/`.
2. QGIS > **Plugins > Manage and Install Plugins...** >
   tab **Install from ZIP**, pilih zip-nya, **Install Plugin**.
3. Peringatan plugin tidak tepercaya > **Yes**.
4. Panel **IanTools** muncul di kanan. Update: install ZIP baru
   menimpa versi lama.

## Syarat

- QGIS 3.x (Python 3, PyQt5), plugin Processing aktif (tombol 7–8).
- Provider GRASS aktif untuk analisis DAS (tombol 8).
- matplotlib opsional untuk sayatan (tombol 9).
- Internet untuk unduh DEM Copernicus GLO-30 (tombol 11).

## Lisensi

MIT — lihat [LICENSE](LICENSE).

Riwayat versi: [CHANGELOG.md](CHANGELOG.md).
