# IanTools — QGIS Plugin for Mining Maps

## ⬇️ [DOWNLOAD IanTools_EN.zip](https://github.com/Arsan01/QGIS-Plugin_instan/raw/main/IanTools_EN.zip)

**Install:** download the ZIP → open QGIS → **Plugins → Manage and Install Plugins → Install from ZIP** → select `IanTools_EN.zip` → **Install Plugin** → restart QGIS.

IanTools 1.8.2 is the English edition of the Indonesian 1.8.1 release, by Muhammad Sanjaya Ardy Wibowo & Jung Lee-an. It adds a dock panel, menu, and toolbar with 11 mining and geology mapping tools.

## Tools

1. **Active Layer Info** — name, type, CRS, extent, geometry, feature count, and fields.
2. **Zoom to Active Layer** — focus the canvas on the active layer extent.
3. **Export Layer to GeoPackage** — export the active vector layer to `.gpkg`.
4. **Create Simple Map Layout** — A4 landscape layout with title, north arrow, scale bar, legend, and inset overview.
5. **Create Formal Map Layout** — A3 landscape mining-sequence style layout with dual UTM/DMS grid, boxed right panel, legend, optional tonnage table, inset map, information/footer, and logo placeholder.
6. **Active Layer UTM Zone** — calculate the UTM zone and EPSG code, with Indonesian region choices when metre coordinates have an incorrect CRS label.
7. **Major/Minor Contours + Van Zuidam** — labeled major contours, minor contours, and Van Zuidam slope classes from a DEM.
8. **Watershed Analysis** — GRASS-based basins, flow accumulation, and stream network, with DEM clipping/resampling and cancellable progress.
9. **A-A' Section + Borehole Correlation** — colored correlated lithology section with borehole logs and legend, exported as PNG.
10. **Basic Geostatistics** — summary statistics and an isotropic experimental variogram, with CSV export.
11. **Download DEM for Layer Area** — download and clip public Copernicus GLO-30 DEM tiles covering the active layer extent plus buffer.

## Borehole section data

Use one section line and one point feature per lithology interval. Boreholes with several intervals use repeated points at the same XY location, ordered from top to bottom. The dialog asks for borehole name, collar elevation, lithology, and interval thickness fields.

## Requirements

- QGIS 3.x with Processing enabled.
- GRASS provider enabled for watershed analysis.
- Matplotlib optional for borehole sections.
- Internet access for Copernicus GLO-30 DEM download.

## License

MIT — see [LICENSE](LICENSE).

Indonesian documentation: [README_ID.md](README_ID.md).
