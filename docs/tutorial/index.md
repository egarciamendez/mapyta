# Tutorial

This tutorial walks you through mapyta from the absolute minimum to advanced features. Each page introduces exactly one concept on top of the previous one.

## Prerequisites

- Python 3.12 or later
- mapyta installed:

```bash
uv add mapyta
# or
pip install mapyta
```

## What you'll learn

| Page | Concept |
|------|---------|
| [Your First Map](first-map.md) | Create a map with a single point and export to HTML |
| [Lines & Polygons](geometries.md) | Add linestrings, polygons, and multi-geometries |
| [Markers](markers.md) | Emoji, Font Awesome, and circle markers |
| [Tooltips & Popups](tooltips-popups.md) | Markdown tooltips, click popups, and raw HTML |
| [Feature Groups](layers.md) | Toggleable layers with layer control |
| [Choropleth Maps](choropleth.md) | Color-code areas by numeric value |
| [Heatmaps](heatmaps.md) | Visualize point density |
| [Marker Clusters](clusters.md) | Group hundreds of markers at low zoom |
| [GeoPandas Integration](geodataframe.md) | Build a map directly from a GeoDataFrame |
| [DataFrames (Pandas & Polars)](dataframe.md) | Add any DataFrame with a WKT geometry column |
| [Open data (CBS & PDOK)](open-data.md) | Real Dutch datasets: provinces, population density, BAG buildings |
| [Coordinate Detection](coordinates.md) | Automatic RD New → WGS84 transformation |
| [Map Configuration](configuration.md) | Tile providers, zoom, and optional plugins |
| [Text Annotations](text-annotations.md) | Floating labels and site plan markers |
| [Export](export.md) | HTML, PNG, SVG, GeoJSON, download button, async, BytesIO |
| [Drawing Tools](drawing.md) | Let users draw on the map and capture their input |
| [Animated Layers](animated.md) | Ant paths, heatmap-with-time, timestamped GeoJSON |
| [Advanced](advanced.md) | Merge maps, GeoJSON layers, escape hatch |
| [Zoom-dependent Visibility](min-zoom.md) | Hide layers until the user zooms in |
| [FAQ](faq.md) | Common questions and answers |

## About the example data

The places, routes and outlines in these pages are real. Coordinates you see typed out in an example were looked up, and the larger datasets
are small GeoJSON files in the [mapyta repository](https://github.com/egarciamendez/mapyta/tree/main/docs/_data) that the examples download,
so every example runs as shown. All of it comes from Dutch open data:

| Data | Source |
|------|--------|
| Addresses and landmarks | [PDOK Locatieserver](https://www.pdok.nl/pdok-locatieserver) and the BAG (Kadaster) |
| Districts, neighbourhoods and population | [CBS Wijken en Buurten](https://www.cbs.nl/nl-nl/dossier/nederland-regionaal/geografische-data/wijk-en-buurtkaart-2024) and CBS StatLine |
| Parks, streets and walking and cycling routes | [TOP10NL](https://www.pdok.nl/introductie/-/article/basisregistratie-topografie-brt-topnl) (Kadaster) |
| Railway lines and stations | [ProRail Spoorwegen](https://www.pdok.nl/introductie/-/article/spoorwegen) |
| Cone penetration tests | [Basisregistratie Ondergrond](https://www.broloket.nl) (BRO) |
| National monuments | [Rijksdienst voor het Cultureel Erfgoed](https://www.cultureelerfgoed.nl/onderwerpen/bronnen-en-kaarten/overzicht) |
| Buildings and their year of construction | [BAG](https://www.pdok.nl/introductie/-/article/basisregistratie-adressen-en-gebouwen-ba-1) (Kadaster) |

Polygons and lines are simplified so they fit in a code block. A city is marked at its central station.
