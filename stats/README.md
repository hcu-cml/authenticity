# Per-city content metrics

`<city>_content_metrics.json`, one per city: a machine-readable profile of the released graph, measured against the live graph at release time. These are the numbers behind the per-city tables in the paper and in [../docs/](../docs/), so a claim can be checked without restoring 27 GiB. The paper's thematic-key counts (Table 2) exclude the two derived keys `ground_z` and `has_bbox_envelope`, which the `building_keys_by_class.thematic` lists include.

Each file records:

| Key | Content |
| --- | --- |
| `city`, `uri`, `generated` | which graph, the local Bolt address it was profiled from, and when (`YYYYMMDD_HHMMSS`) |
| `total_nodes`, `total_rels` | graph size |
| `node_property_records`, `rel_property_records` | property counts, the basis of the 1.18 B figure for the corpus |
| `boundary_surface_split` | boundary-surface counts by type (wall, roof, ground; Tokyo also has closure, floor, ceiling, and interior surfaces) |
| `building_key_histogram` | every property key present on `Building`, with how many buildings carry it |
| `building_keys_by_class` | the same keys partitioned into `structural`, `thematic`, `osm`, `ml`, and `lod3`, which is the provenance partition made countable |
| `building_property_records_by_class` | property records per provenance class |
| `thematic_attrs_per_building` | distribution (`min`, `p50`, `avg`, `max`, `n`) of source thematic attributes per building |
| `buildings_with_poi`, `nonbuilding_with_poi` | how many buildings and how many non-building city objects carry at least one OSM point of interest (`HAS_POI`) |
| `spatial_layers`, `rtree_layers` | the Neo4j Spatial layer configurations, and the R-tree layers with the node labels and counts each one indexes (`features`, `osm_features`, and `lod3_features` on Hamburg) |
| `roofmat_material_count_histogram` | how many buildings carry one, two, or three predicted roof materials (empty where the layer is absent) |
| `elapsed_s` | profiling run time in seconds |

The `building_keys_by_class` partition is the most useful entry point for anyone building features for the representation-learning tasks: it says exactly which keys are authoritative, which are mirrored from OpenStreetMap, and which are model output, for that city.

Label and relationship-type inventories, nodes per building, and the height distribution are in the per-city anomaly reports, `stats_control_<city>.md` under [../quality/](../quality/README.md), not in these files.

Note that `uri` records the local Bolt address the profile was taken from. It is provenance about the measurement, not something to connect to.
