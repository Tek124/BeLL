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
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Moon Lake\Daten Kpm\kpm_vario_MoonLake.txt") as file:
    inhalt = file.read()

spalten = inhalt.splitlines()
spalten.pop(0)  # Beschriftung entfernen

Vario = []
for row in spalten:
    Time = row[13:21]
    Field = row[34:41]
    Vario.append([Time, Field])

# Profil-Daten einlesen
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Moon Lake\Daten Kpm\kpm_profil_MoonLake.txt") as file:
    inhalt = file.read()

spalten = inhalt.splitlines()
spalten.pop(0)
spalten.pop(127)  # fehlerhafte Zeile entfernen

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

# Durchschnitt und Abweichungen berechnen
Durchschnitt = np.mean([row[1] for row in InterpolierteDaten])

finaleBerechneteDaten = []
for row in InterpolierteDaten:
    Differenz = row[1] - Durchschnitt
    Varioneu = 45789.7 + Differenz
    Abweichung = float(row[0][0][1]) - Varioneu
    finaleBerechneteDaten.append(Abweichung)

# GPS-Daten einlesen
with open(r"C:\Users\Paula\OneDrive\Desktop\Schule\Bell\Messungen Vulcano\Moon Lake\GPS Punkte\GPS_MoonLake.txt") as file:
    inhalt = file.read()

alles = inhalt.splitlines()
alles.pop(0)

Longitudep = []
Latitudep = []
for row in alles:
    spalten = row.split('\t')
    Longitudep.append(float(spalten[2]))
    Latitudep.append(float(spalten[3]))

# DataFrame und GeoDataFrame erstellen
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
    grid_spacing = 1  # Genauigkeit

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
    
    # Plot erstellen
    fig, ax = plt.subplots(figsize=(15, 15))
    show(src, ax=ax, title="Karte Moon Lake (GeoTIFF)")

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

    sm = plt.cm.ScalarMappable(cmap='seismic', norm=mpl.colors.Normalize(vmin=geo_df['GPSdifferenz'].min(), vmax=geo_df['GPSdifferenz'].max()))
    sm.set_array([]) 
    #Farben: inferno, plasma, viridis, cividis, seismic
    
    geo_df.plot(
        ax=ax, 
        color=geo_df['Farbe'], 
        markersize=40,  
        edgecolor='black',  
        linewidth=0.5, 
    )  
    
    # Konturen
    contours = ax.contour(
        grid_x, grid_y, interpolated,
        levels=20,
        cmap=plt.cm.seismic,
        linewidths=1.5
    )
    ax.clabel(contours, inline=True, fontsize=8, fmt='%1.0f')

    minx, miny, maxx, maxy = geo_df.total_bounds
    margin = 10

    ax.set_xlim(minx - margin, maxx + margin) #zoomen
    ax.set_ylim(miny - margin, maxy + margin)

    max_ticks = 500
    ticks = np.arange(-max_ticks, max_ticks + 1, 50)
    cbar = plt.colorbar(sm, ax=ax)
    cbar.set_label('Abweichung Magnetfeld in nT')
    cbar.set_ticks(ticks)

plt.show()