---
hide:
  - navigation
---

![Mapyta logo](assets/images/mapyta-logo-light-mode.svg#only-light){ display: flex; justify-content: center; align-items: center; }
![Mapyta logo](assets/images/mapyta-logo-dark-mode.svg#only-dark){ display: flex; justify-content: center; align-items: center; }

**One import. A few method calls. A full interactive map.**

Build OpenStreetMap visualizations with hover tooltips, choropleths, heatmaps, and export to HTML or PNG all from Shapely geometries.

Perfect for geotechnical site plans, infrastructure overviews, or any spatial data visualization where you want more control than static images but don't need the full power of a GIS.

*Mapyta is standing on the shoulders of giants like Folium and Leaflet, but it's designed to be more intuitive and
Pythonic for users who are already familiar with Shapely and GeoPandas. It's not trying to replace a full GIS,
but rather to provide a simple way to create interactive maps without needing to learn a whole new set of tools.*

👉 **[See the Showcase](showcase.md)** — every feature as a live, interactive map on a single page.

---

**Key features:**

<div class="grid cards" markdown>

- 🗺️ **[Shapely-native](tutorial/geometries.md)** — pass `Point`, `Polygon`, `LineString` directly, including multi-geometries
- 📝 **[Markdown/HTML hover and popup text](tutorial/tooltips-popups.md)** — bold, italic, links, lists, and code in tooltips
- 📌 **[Emoji & icon markers](tutorial/markers.md)** — any text or Font Awesome icons as markers
- 🎨 **[Choropleth & heatmaps](tutorial/choropleth.md)** — color-coded maps from numeric data
- 📊 **[GeoPandas integration](tutorial/geodataframe.md)** — `Map.from_geodataframe()` one-liner
- 🗂️ **[DataFrame support](tutorial/dataframe.md)** — `add_dataframe()` works with any Pandas or Polars DataFrame with a WKT geometry column
- 🌐 **[Auto CRS detection](tutorial/coordinates.md)** — RD New (EPSG:28992) coordinates transform automatically
- 📤 **[Export anywhere](tutorial/export.md)** — HTML, PNG, GeoJSON, async variants, and `BytesIO` buffers
- 🧩 **[Feature groups](tutorial/layers.md)** — toggleable layers with a built-in layer control
- 🔌 **[Set of tile providers](tutorial/configuration.md)** — OpenStreetMap, CartoDB, Esri, Stamen, and Kadaster
- 🤖 **[Ready for AI agents](agents/index.md)** — a guide your coding agent can read, and an MCP server for maps without code

</div>

---

??? example "Full example for power users"

    Complete map with points, lines, polygons, popups, feature groups, layer control, and HTML export in one block.
    Everything below this fold explains each piece step by step.

    ```python exec="true" html="true" source="tabbed-right"
    from shapely.geometry import Point, LineString, Polygon
    from mapyta import Map, MapConfig

    m = Map(
        title="Amsterdam Overview",
        config=MapConfig(
            tile_layer=["openstreetmap", "esri_gray"],
            fullscreen=True,
            minimap=True,
            measure_control=True,
            mouse_position=True,
        ),
    )

    # Feature group: landmarks
    m.create_feature_group("🏛️ Landmarks")
    m.add_point(
        point=Point(4.8909, 52.3732),
        marker="🏛️",
        tooltip="**Royal Palace**",
        popup="**Royal Palace**\nDam Square, Amsterdam\nBuilt: 1665",
        popup_style={"width": 300, "height": 120},
    )
    m.add_point(
        point=Point(4.8843, 52.3749),
        marker="📖",
        tooltip="**Anne Frank House**",
        popup="**Anne Frank House**\nPrinsengracht 263\nVisitors/year: ~1.3 million",
        popup_style={"width": 300, "height": 120},
    )
    m.add_point(
        point=Point(4.8854, 52.3599),
        marker="fa-landmark",
        tooltip="**Rijksmuseum**",
        popup="**Rijksmuseum**\nDutch art and history since 1800",
        marker_style={"font-size": "24px", "color": "green"},
    )

    # Feature group: areas
    m.create_feature_group("📍 Areas of Interest")
    m.add_polygon(
        polygon=Polygon([
            (4.8884, 52.3805), (4.8831, 52.3747), (4.8828, 52.3662), (4.8792, 52.3649), (4.8775, 52.3668),
            (4.8744, 52.3722), (4.8799, 52.3812), (4.8796, 52.3819), (4.8817, 52.3842),
        ]),
        tooltip="**De Jordaan**\nHistoric neighbourhood",
        popup="**De Jordaan**\n\n- Narrow streets\n- Independent galleries\n- Brown cafés",
        stroke={"color": "green", "weight": 2},
        fill={"color": "blue", "opacity": 0.15},
        popup_style={"width": 300, "height": 180},
    )
    m.add_linestring(
        line=LineString([
            (4.9008, 52.3769), (4.9006, 52.3766), (4.8992, 52.3761), (4.8942, 52.3727), (4.8937, 52.3719),
            (4.8932, 52.3694), (4.8923, 52.3692), (4.8919, 52.3691), (4.8924, 52.3683), (4.8900, 52.3674),
            (4.8896, 52.3671), (4.8879, 52.3667), (4.8831, 52.3644), (4.8824, 52.3638), (4.8816, 52.3636),
        ]),
        tooltip="**Walking route**\n*Centraal → Leidseplein*",
        stroke={"color": "red", "weight": 4, "dash_array": "10 6"},
    )

    m.reset_target()
    m.add_circle(
        point=Point(4.8813, 52.3579),
        tooltip="**Van Gogh Museum**",
        style={"radius": 12, "stroke": {"color": "green", "weight": 2}, "fill": {"color": "orange", "opacity": 0.5}},
    )

    m.add_layer_control(collapsed=False)
    m.set_bounds(padding=0.005)

    print(m.to_html()) # markdown-exec: hide
    ```

## Quickstart

Install mapyta:

```bash
uv add mapyta
# or
pip install mapyta
```

Create your first map:

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Hello Utrecht")
m.add_point(
    point=Point(5.1214, 52.0906),  # the Dom Tower
    tooltip="**Utrecht**",
    popup="**Utrecht**\nCity in the Netherlands\nPopulation: ~374k",
    caption="UTR",
)
m.to_html("hello.html")

print(m.to_html()) # markdown-exec: hide
```

Open `hello.html` in any browser and you're done.

## License

This project is licensed under the terms of the MIT license.

<style>
  h1:first-of-type {
    display: none;
  }
</style>
