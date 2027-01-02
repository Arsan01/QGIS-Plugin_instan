# Changelog

Catatan perubahan per versi. Riwayat git repo ini dibangun dari
snapshot ZIP asli tiap versi (nama file ZIP tidak selalu sama dengan
versi di `metadata.txt`): `IanTools.zip` = 0.1, `IanTools_1.0.zip` =
0.3, `IanTools_1.1.zip` = 0.3.1, `IanTools_1.5.zip` = 0.3.5,
`IanTools_V1.6.zip` = 1.6.0, `IanTools_v_1.7.zip` = 1.6.2,
`IanTools_V1.8.zip` = 1.7.0, `IanTools_V1.9.zip` = 1.7.3,
`IanTools_V.1.91.zip` = 1.8.0. Versi di antaranya (0.3.2–0.3.4,
0.3.6–0.3.7, 0.4.0, 1.6.1, 1.7.1–1.7.2) hanya tercatat di catatan
di bawah, tanpa snapshot kode terpisah.

## 1.8.2 — English edition

Full English edition of 1.8.1, distributed separately as `IanTools_EN.zip`: English interface, metadata, and documentation. The Indonesian edition remains available separately as `IanTools_ID.zip` version 1.8.1. No 1.9.x features are included.

## 1.8.1

Perbaikan fungsi sayatan A-A' (masukan review Claude): baris dengan
elevasi collar/tebal kosong atau bukan angka tidak lagi dilewati
diam-diam — bor itu ditolak seluruhnya dan namanya beserta alasannya
ditampilkan di panel output; pilihan field tebal yang sama dengan
field elevasi collar ditolak dengan pesan jelas; bila layer punya
field kedalaman from/to (mis. `dept_from`/`dept_to`), interval
diurutkan dari `from` dan tebal dihitung dari `to - from`, jadi
urutan lapisan tidak bergantung urutan baris data.

## 1.8.0

tombol 5 Layout Peta Formal mengikuti struktur contoh peta sequence tambang Arsan — panel kanan **berkotak per bagian**: kotak judul, kotak kompas + skala, kotak sistem referensi koordinat, kotak legenda, kotak tabel tonase (bila diisi), kotak insert peta, dan kotak informasi/footer + placeholder logo. Panah utara sekarang **kompas bintang 8 arah hitam-putih berlabel U/B/T/S** (Utara/Barat/Timur/Selatan) seperti gambar kiriman, menggantikan label N/W/E/S. Saat tombol diklik, urutan dialognya: (1) **jenis peta** — Peta Kontur/Topografi, Peta Kemajuan Tambang/Sequence, Peta Kelas Lereng, Peta DAS, Peta Geologi, atau Umum — judul default menyesuaikan jenisnya; (2) **layer legenda** dengan checkbox daftar layer project, default tercentang layer yang sedang terlihat, jadi legenda hanya berisi layer pilihan (layer di peta utama tidak diubah; boleh kosong); (3) judul multi-baris bisa diedit; (4) **tabel tonase opsional** — tanpa tabel, atau isi manual per baris format `Nama | BCM | Tonase` (default Cadangan/Waste/ Total, maksimal 6 baris; untuk peta sequence pilihan isi manual jadi default); (5) informasi/footer bisa diedit. Ruang legenda dan insert menyesuaikan ada/tidaknya tabel. Belum diuji visual di QGIS Arsan.

## 1.7.3

ambang akumulasi aliran tombol 8 Analisis DAS tidak lagi tetap besar. Ambang sekarang ditanyakan **sesudah DEM disiapkan** (clip/resample selesai), dengan default **1% jumlah sel DEM hasil persiapan, dibatasi 50–5.000 sel** — misalnya DEM clip 98 × 79 = 7.742 sel default ambangnya 77 sel, bukan 5.000 sel yang membuat basin dan jaringan sungai kosong. Dialognya menjelaskan ambang kecil = jaringan sungai rapat dan basin kecil-kecil banyak, ambang besar = hanya sungai utama dan basin besar-besar sedikit; ambang yang mendekati/melebihi jumlah sel DEM diberi peringatan di panel output. Catatan hasil menyebut ambang dalam sel dan persen dari DEM hasil persiapan.

## 1.7.2

tombol 8 Analisis DAS sekarang punya pilihan **clip ke extent layer vektor pilihan + resample 30 m** di dialog persiapan DEM, selain pilihan clip canvas yang lama. Sesudah pilihan itu dipilih, plugin menanyakan layer vektornya — default layer yang namanya mengandung "wiup" bila ada (mis. `wiup — entities` dari DXF) — lalu DEM di-clip ke extent layer itu (extent-nya, bukan mask poligon) dan di-resample (resolusi ditanyakan, default 30 m) sebelum watershed jalan. Extent layer vektor ditransform ke CRS DEM bila beda dan diiris extent DEM; CRS layer vektor yang belum terdefinisi atau extent yang tidak beririsan dengan DEM ditolak dengan pesan jelas. Catatan hasil persiapan menyebut sumber clip-nya.

## 1.7.1

layout formal diperbaiki dari screenshot hasil Arsan. Legenda sekarang **satu kolom** (tidak lagi dua kolom meluber keluar panel), tingginya mengikuti isi terukur, dan font/simbol legenda mengecil bertahap bila kelasnya banyak agar tidak menimpa insert peta; ruang legenda dihitung dari sisa panel kanan sesudah insert, footer, dan logo. Judul panjang tidak bertumpuk: jumlah baris bungkus diukur dari lebar panel, font judul dikecilkan seperlunya, dan kotak judul ditinggikan mengikuti baris visualnya. Panah utara memakai **SVG tertanam di plugin** (`icons/panah_utara.svg`, bintang kompas + lingkaran), bukan lagi teks N/W/E/S dan tidak bergantung SVG bawaan instalasi QGIS. Extent peta utama sekarang fokus ke **extent layer aktif + buffer 10%** (bukan extent canvas yang bisa sangat luas karena basemap), fallback canvas/gabungan layer hanya bila layer aktif kosong. Label grid insert peta intervalnya lebih jarang (maksimal kira-kira 3 garis melintasi insert) dan fontnya lebih kecil agar tidak bertumpuk.

## 1.7.0

tombol 5 Layout Peta Formal diubah meniru template peta topografi Arsan (contoh PETA_TOPOGRAFI): A3 landscape, panel peta kiri besar berbingkai dengan **grid ganda** — garis grid + angka UTM meter di dalam tepi dan anotasi geografis DMS (derajat-menit-detik + E/S) di luar tepi dengan tick frame — panel kanan berbingkai berisi judul multi-baris (dialog bisa edit, baris pertama lebih besar, serif), panah utara (SVG bawaan QGIS bila ketemu, teks N/W/E/S bila tidak), skala batang 2 segmen + teks Skala angka bulat (skala peta dibulatkan 1/2/2,5/5 x 10^n seperti 25.000), SISTEM REFERENSI KOORDINAT (Datum WGS-1984, Proyeksi Universal Transverse Mercator, Zona dibaca dari CRS peta/centroid, Sistem Grid geografis dan UTM), LEGENDA otomatis tanpa bingkai, INSERT PETA extent 8x lebih luas dengan kotak merah posisi peta utama + grid bujur/lintang kecil, footer mata kuliah/prodi/ITERA/tahun (dialog bisa edit), dan dua kotak placeholder LOGO (logo asli tidak disertakan, ganti di Layout Designer). Kotak pengesahan versi lama dihilangkan mengikuti contoh. Insert menampilkan layer project yang sama; tambahkan layer basemap bila ingin insert seperti contoh. Belum diuji visual di QGIS Arsan: arah/posisi anotasi grid, panah utara SVG, dan tumpang-tindih legenda perlu dicek dari screenshot hasil.

## 1.6.2

tombol 7 Kontur + Van Zuidam diperbaiki dari bug nyata (layer Kelas Lereng nilainya 7 sampai 10.930.051). Penyebabnya: DEM Copernicus GLO-30 hasil tombol 11 ber-CRS geografis EPSG:4326, jadi ukuran pikselnya derajat (~0,00028 derajat), tetapi slope persen dihitung seolah pikselnya meter — slope membengkak sekitar 111.320x (meter per derajat) menjadi jutaan persen, lalu nilai di atas batas tabel reklasifikasi lama (100.000) lolos apa adanya ke layer kelas. Sekarang DEM geografis/bukan meter **di-warp ke UTM setempat** (resolusi meter kira-kira sama dengan piksel asli) sebelum slope persen dihitung; kalau `gdal:warpreproject` tidak ada, slope memakai SCALE meter-per-derajat setempat. Tabel reklasifikasi kelas 7 batas atasnya sangat besar dan nilai di luar tabel menjadi nodata, bukan dipertahankan. Simbologi kelas lereng **paletted/unique values dipasang otomatis** (hijau datar → kuning → merah terjal, label kelas + rentang persen), tidak lagi singleband pseudocolor equal interval. Kontur tetap jalan seperti sebelumnya. Layer Kelas Lereng lama yang nilainya raksasa hapus saja, lalu klik tombol 7 lagi.

## 1.6.1

author plugin menjadi Muhammad Sanjaya Ardy Wibowo & Jung Lee-an. Gambar sayatan tombol 9 sekarang menggabungkan interval berurutan berlitologi sama per bor menjadi satu zona, sehingga garis hanya digambar di kontak perlapisan antar litologi berbeda, bukan di tiap interval 1 m (berlaku renderer matplotlib dan fallback QPainter).

## 1.6.0

tombol Sayatan A-A' diperbaiki dari bug nyata (penampang menumpuk 125 bor, collar terbaca 0, panjang sayatan 1 m). Sekarang: (1) default dialog field auto-terdeteksi dari nama umum — nama bor `hole_id`, collar `z_collar`/`collar`/ `elevasi`, litologi `litho`/`litologi`, tebal `tebal`/ `thickness`; (2) hanya bor dalam **toleransi jarak dari garis sayatan** yang dipakai (ditanyakan, default **25 m**), bor di luar toleransi dilaporkan jumlahnya dan tidak digambar; (3) jarak selalu dihitung dalam **meter** — CRS derajat/ geografis ditransform ke UTM setempat, CRS meter salah label ditolak dengan pesan set CRS meter dulu; sumbu jarak gambar 0 di A sampai panjang garis di A'; (4) label nama/collar/TD tepat sekali per bor, bukan per interval.

## 0.4.0

tombol 11 **Unduh DEM Area Layer** — dari extent layer aktif (ditransform ke EPSG:4326) + buffer (ditanyakan, default 2 km), plugin mengunduh tile DEM **Copernicus GLO-30** (DSM 30 m, publik dari AWS, butuh internet) yang menutupi area itu, menyimpannya ke folder pilihanmu, meng-clip-nya ke extent+buffer bila Processing/GDAL ada, dan menambahkannya ke project. Ini **bukan DEMNAS BIG** — DEMNAS perlu diunduh manual dari situs BIG dan lebih detail; Copernicus GLO-30 model permukaan (termasuk vegetasi/bangunan) resolusi 30 m, cukup untuk kontur/DAS awal di sekitar titik bor/WIUP. Tile yang sudah ada di folder dipakai ulang, tile lautan yang tidak ada di server dilewati, dan gagal unduh/offline diberi pesan jelas. CRS layer harus benar dulu (mis. titik bor Sulawesi EPSG:32751); koordinat meter yang salah label CRS ditolak, tidak diunduhkan tile dari angka mustahil. Versi 0.3.7: bila koordinat layer tampak sudah meter/UTM tetapi CRS-nya belum benar, tombol Zona UTM sekarang menawarkan pilihan daerah Indonesia (Bangka/Belitung/Sumsel/Lampung/Jawa Barat 48S, Jawa Timur 49S, Kalsel/Kaltim/NTB 50S, Sulteng/Sultra/NTT 51S, Sulut 51N, Halmahera 52N/52S, Papua 52S/53S/54S) lewat daftar, lalu menampilkan zona + EPSG dan instruksi set CRS. Tetap jujur: koordinat meter saja tidak bisa menentukan zona (angka X/Y yang sama ada di semua zona) — zona datang dari petunjuk daerah yang dipilih, bukan dari angkanya. Versi 0.3.6: tombol Zona UTM tidak lagi menghitung zona dari koordinat meter yang salah label CRS (dulu x=334298, y=9722575 dibaca sebagai lon/lat sehingga keluar zona mustahil 55747N). Sekarang hasil transform divalidasi ke rentang bujur/lintang (-180..180 / -90..90); di luar itu plugin berhenti, bilang koordinat tampak sudah UTM/meter dan CRS layer belum benar, lalu menanyakan zona yang diketahui (mis. 51S) atau meminta set CRS layer dulu. Bila CRS layer sudah proyeksi UTM, zona dibaca langsung dari CRS-nya. Versi 0.3.5: analisis DAS tombol 8 tidak lagi langsung jalan di DEM satu lembar penuh (penyebab QGIS not responding). Sekarang ada peringatan ukuran raster (kolom × baris = total sel), pilihan menyiapkan DEM dulu — default **clip ke extent canvas + resample 30 m** (resolusi bisa diubah), atau clip saja, resample saja, seluruh DEM resolusi asli, atau batal — dan dialog progres dengan tombol **Batalkan** selama proses. DEM geografis (DEMNAS EPSG:4326) di-warp ke UTM setempat. Versi 0.3.4: layout sederhana tombol 4 sekarang ada legenda otomatis + peta inset overview di panel kanan, skala batang segmennya mengikuti lebar extent agar label tidak bertumpuk; layout formal tombol 5 legenda di-refresh (auto-update model) dan overview inset di-enable eksplisit. Versi 0.3.3: kontur tombol 7 sekarang mayor/minor (mayor tebal berlabel elevasi, minor tipis). Versi 0.3.2: tiap tombol toolbar punya ikon sendiri (folder `icons/`): panel layer, info i, zoom kaca pembesar, export panah keluar, layout sederhana, layout formal, UTM globe, kontur, DAS sungai bercabang, sayatan A-A', geostatistik grafik.


## 0.3.5

Snapshot `IanTools_1.5.zip`. Analisis DAS tombol 8 tidak lagi langsung
jalan di DEM satu lembar penuh: ada peringatan ukuran raster, pilihan
clip ke extent canvas + resample 30 m (default), clip saja, resample
saja, seluruh DEM resolusi asli, atau batal, plus dialog progres yang
bisa dibatalkan. Ikon per tombol sudah ada sejak 0.3.2.

## 0.3.1

Snapshot `IanTools_1.1.zip`. Perbaikan kecil dari 0.3.

## 0.3

Snapshot `IanTools_1.0.zip`. Alat bantu peta tambang: info layer,
zoom, export GeoPackage, layout peta formal A3, zona UTM, kontur +
kelas lereng Van Zuidam, analisis DAS, sayatan A-A' korelasi bor, dan
geostatistik dasar.

## 0.1

Snapshot `IanTools.zip`. Versi awal: info layer, zoom, export
GeoPackage, dan layout peta cepat.
