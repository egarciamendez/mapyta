# Feature Groups

When your map has multiple categories of data, you want users to toggle them on and off. That's what "feature groups" are for, think of them as named folders. Everything you add while a group is active goes into that folder.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

m = Map(title="Utrecht POI")

# Group 1: Museums
m.create_feature_group("🏛️ Museums")
m.add_point(point=Point(5.1260, 52.0838), marker="🖼️", tooltip="**Centraal Museum**")
m.add_point(point=Point(5.1311, 52.0880), marker="🚂", tooltip="**Spoorwegmuseum**")

# Group 2: Parks
m.create_feature_group("🌳 Parks")
m.add_point(point=Point(5.1407, 52.0879), marker="🌳", tooltip="**Wilhelminapark**")
m.add_point(point=Point(5.1270, 52.1005), marker="🌿", tooltip="**Griftpark**")

m.add_layer_control(collapsed=False)

m.to_html("poi_layers.html")

print(m.to_html()) # markdown-exec: hide
```

## How it works

**`create_feature_group("name")`** creates a new group and immediately activates it. All subsequent `add_*` calls go into this group until you:

- Call `create_feature_group()` again to create and switch to a new group
- Call `set_feature_group("name")` to switch to an existing group
- Call `reset_target()` to go back to the base map

**`add_layer_control()`** adds the toggle widget in the corner. Set `collapsed=False` to show it expanded by default.

!!! tip "Hiding groups by default"

    Pass `show=False` to `create_feature_group()` to have a layer hidden when the map loads:

    ```python
    m.create_feature_group("🔵 Boreholes", show=False)
    ```

## Single-select dropdown

`add_layer_control()` lists every group as a checkbox, so users can show any combination at once. When the groups are mutually exclusive, one band of a graduated layer, one scenario, one year, that gets noisy and lets users tick contradictory combinations. `add_layer_dropdown()` replaces the checkboxes with a single `<select>`: exactly one group is visible at a time, and the dropdown shows which one.

```python exec="true" html="true" source="tabbed-right"
from shapely.geometry import Point
from mapyta import Map

# Each city is marked at its central station
cities = {
    "Amsterdam": Point(4.9008, 52.3791),
    "Rotterdam": Point(4.4665, 51.9243),
    "Den Haag": Point(4.3245, 52.0809),
    "Utrecht": Point(5.1089, 52.0908),
}

# Residents on 1 January, from CBS
population = {
    "2000": {"Amsterdam": 731_288, "Rotterdam": 592_673, "Den Haag": 441_094, "Utrecht": 233_667},
    "2010": {"Amsterdam": 767_457, "Rotterdam": 593_049, "Den Haag": 488_553, "Utrecht": 307_081},
    "2024": {"Amsterdam": 931_298, "Rotterdam": 670_610, "Den Haag": 566_221, "Utrecht": 374_238},
}

m = Map(title="Population by year")

for year, residents in population.items():
    m.create_feature_group(year)
    for city, point in cities.items():
        m.add_point(point=point, marker="🏙️", caption=f"{residents[city]:,}", tooltip=f"**{city}**, {year}")

m.add_layer_dropdown(label="Year")

m.to_html("layer_dropdown.html")

print(m.to_html()) # markdown-exec: hide
```

### How it works

**`names`** picks which groups appear, in display order. Leave it out (the default) to include every feature group in creation order. Unknown names are ignored; if none match, the call does nothing.

**`label`** is an optional caption above the dropdown. **`position`** takes any Leaflet corner (`"topleft"`, `"topright"`, `"bottomleft"`, `"bottomright"`).

**`inline`** puts the dropdown on the row of the corner's first control instead of below every control already there. On the default `"topleft"` that is beside the zoom buttons, which keeps the corner two rows tall rather than three and leaves more map visible down the left edge.

On load, only the first group is shown. Selecting an option hides the others.

!!! note "Mixing with `add_layer_control()`"

    A group handled by the dropdown is automatically removed from `add_layer_control()`'s checkbox list, so it never appears in both. Base/tile layers are untouched, so you can combine the two: keep radio-button tile layers in `add_layer_control()` while a dropdown switches the overlay groups.

## Search control

Add a search box to any map with `add_search_control()`. See the [Search Control](search.md) tutorial for full details and examples.
