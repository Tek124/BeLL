import matplotlib.pyplot as plt
import matplotlib as mpl
import numpy as np
import pandas as pd
from datetime import datetime
import geopandas as gpd
from shapely.geometry import Point
from scipy.interpolate import griddata
import rasterio
from rasterio.plot import show

# Vario-Daten einlesen
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Vulcanello\2024-06-16_Vulcanello_Teil_1\kpm_vario_vulcanello1_vollständig.txt") as file:
    inhalt = file.read()
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Vulcanello\2024-06-19_Vulcanello_Teil_2\kpm_vario_komplett_Vulcanello2.txt") as file:
    inhalt += file.read()

spalten = inhalt.splitlines()
spalten.pop(0)  # Beschriftung entfernen
spalten.pop(531) # fehlerhafte Zeile aus Datei 2
Vario = []
for row in spalten:
    Time = row[13:21]
    Field = row[34:41]
    Vario.append([Time, Field])

# Profil-Daten einlesen
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Vulcanello\2024-06-16_Vulcanello_Teil_1\kpm_profil_2024-06-16_Vulcanello - Kopie.txt") as file:
    inhalt = file.read()
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Vulcanello\2024-06-19_Vulcanello_Teil_2\Kpm_profil_Vulcanello2_komplett.txt") as file:
    inhalt += file.read()

spalten = inhalt.splitlines()
spalten.pop(0) # Beschriftung entfernen
# Fehlerhafte Zeilen entfernen
spalten.pop(3)
spalten.pop(3)
spalten.pop(4)
spalten.pop(8)
    
Profil = []
for row in spalten:
    Time = row[13:21]
    Field = row[34:41]
    Profil.append([Time, Field])

# Vario + Profil kombinieren
KombinierteDaten = []
letzterWert = ""
for manuell in Profil:
    for referenz in Vario:
        if manuell[0] < referenz[0]:
            KombinierteDaten.append([manuell, letzterWert, referenz])
            break
        letzterWert = referenz

# Interpolation zwischen Vario-Punkten
InterpolierteDaten = []
for row in KombinierteDaten:
    t0 = datetime.strptime(row[1][0], '%H:%M:%S')
    w0 = float(row[1][1])
    t1 = datetime.strptime(row[2][0], '%H:%M:%S')
    w1 = float(row[2][1])
    tx = datetime.strptime(row[0][0], '%H:%M:%S')

    delta_w = w1 - w0
    delta_t = (t1 - t0).total_seconds()
    m = delta_w / delta_t
    delta_t2 = (tx - t0).total_seconds()
    wx = m * delta_t2 + w0
    InterpolierteDaten.append([row, wx])

# Durchschnitt berechnen
Durchschnitt = np.mean([row[1] for row in InterpolierteDaten])

# Abweichungen berechnen
finaleBerechneteDaten = []
for row in InterpolierteDaten:
    Differenz = row[1] - Durchschnitt
    Varioneu = 45789.7 + Differenz
    Abweichung = float(row[0][0][1]) - Varioneu
    finaleBerechneteDaten.append(Abweichung)

# GPS-Daten einlesen
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Vulcanello\GPS_Vulcanello.txt") as file:
    inhalt = file.read()

alles = inhalt.splitlines()
alles.pop(0)

Longitudep = []
Latitudep = []
for row in alles:
    spalten = row.split('\t')
    Longitudep.append(float(spalten[4]))
    Latitudep.append(float(spalten[5]))

data = {
    'Longitude': Longitudep,
    'Latitude': Latitudep,
    'GPSdifferenz': finaleBerechneteDaten
}
df = pd.DataFrame(data)
geometry = [Point(xy) for xy in zip(df['Longitude'], df['Latitude'])]
geo_df = gpd.GeoDataFrame(df, geometry=geometry, crs='EPSG:4326')

# GeoTIFF-Karte einlesen
tiff_path = r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Karten\PCN-Ortofoto2012_1mpx_mosaic.tif"

with rasterio.open(tiff_path) as src:
    tiff_crs = src.crs
    geo_df = geo_df.to_crs(tiff_crs)
    geo_df['Markergröße'] = 20

    # Interpolation auf Raster
    x_min, y_min, x_max, y_max = geo_df.total_bounds
    grid_spacing = 5  # Genauigkeit anpassen

    grid_x, grid_y = np.meshgrid(
        np.arange(x_min, x_max, grid_spacing),
        np.arange(y_min, y_max, grid_spacing)
    )

    interpolated = griddata(
        points=(geo_df.geometry.x, geo_df.geometry.y),
        values=geo_df['GPSdifferenz'],
        xi=(grid_x, grid_y),
        method='linear'
    )

    # Plot
    fig, ax = plt.subplots(figsize=(15, 15))
    show(src, ax=ax, title="Karte Vulcanello (GeoTIFF)")

    # Heatmap
    heatmap = ax.imshow(
        interpolated,
        extent=(x_min, x_max, y_min, y_max),
        origin='lower',
        cmap='seismic',
        alpha=0.8
    )

    # Punkte
    norm = (geo_df['GPSdifferenz'] - geo_df['GPSdifferenz'].min()) / (geo_df['GPSdifferenz'].max() - geo_df['GPSdifferenz'].min())
    geo_df['Farbe'] = [plt.cm.seismic(val) for val in norm]
    geo_df.plot(
        ax=ax,
        color=geo_df['Farbe'],
        markersize=40,
        edgecolor='black',
        linewidth=0.5
    )

    # Konturen farbig passend zur Heatmap
    cmap_contour = plt.cm.seismic  
    contours = ax.contour(
        grid_x, grid_y, interpolated,
        levels=20,
        cmap=cmap_contour,
        linewidths=1.5
    )
    ax.clabel(contours, inline=True, fontsize=8, fmt='%1.0f')

    # Achsen und Colorbar
    minx, miny, maxx, maxy = geo_df.total_bounds
    margin = 100
    ax.set_xlim(minx - margin, maxx + margin)
    ax.set_ylim(miny - margin, maxy + margin)

    sm = plt.cm.ScalarMappable(cmap='seismic', norm=mpl.colors.Normalize(vmin=geo_df['GPSdifferenz'].min(), vmax=geo_df['GPSdifferenz'].max()))
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax)
    cbar.set_label('Abweichung Magnetfeld in nT')
    cbar.set_ticks(np.arange(-5500, 5500+1, 500))

plt.show()
