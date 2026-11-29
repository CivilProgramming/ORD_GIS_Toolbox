# ORD ↔ ArcGIS Drainage Toolbox

This is a custom ArcGIS Pro toolbox for running drainage work between **ArcGIS Pro** and **OpenRoads Designer (ORD)**. ArcGIS does the hydrology: soils, land cover, drainage areas, C and Tc. ORD does the hydraulics: inlets, pipes, profiles and plans. The buttons move the data both ways and check the results.

---

## 1. Folder contents

```
ORD_GIS_Drainage/
├── ORD_GIS_Drainage.pyt              
├── Runoff_Lookup_TEMPLATE.csv        
├── README.md
└── drainage_tools/                  
    ├── common.py                     
    ├── ssurgo.py                     
    ├── b01_get_site_data.py
    ├── b02_soils_to_runoff.py
    ├── b03_delineate_catchments.py
    ├── b04_runoff_parameters.py
    ├── b05_send_to_ord.py
    ├── b09_import_ord.py             
    ├── b10_qa_compare.py
    ├── b11_terrain_check.py
    └── b12_publish.py
```
## 2. Button Purpose

| # | Button | Where | Main inputs | Main outputs | License |
|---|---|---|---|---|---|
| 1 | Get Site Data | ArcGIS | Project boundary (any polygon shapefile/feature class), optional DEM, land cover, Atlas 14 grids; soils **downloaded automatically from NRCS** (or supply your own) | Clipped and projected data with DEM elevations converted to match the horizontal units | (Spatial Analyst only if Z units change) |
| 2 | Soils to Runoff | ArcGIS | Soils + hydrologic soil group field, land cover, lookup CSV | `RunoffSurface` with LandCover, HSG, C, CN | none |
| 3 | Delineate Catchments | ArcGIS | DEM, inlet points with IDs, optional curb/ditch lines to burn in | `Catchments` (InletID, Area_ac), `FlowDir`, `Inlets_Snapped` | Spatial Analyst |
| 4 | Runoff Parameters | ArcGIS | Catchments, RunoffSurface, FlowDir, DEM | Adds C_wtd, CN_wtd, L_ft, Slope, Tc_min | Spatial Analyst |
| 5 | Send to ORD | ArcGIS | Catchments, ORD coordinate system, optional Atlas 14 grids | SHP/GDB, `_Catchment_Table.csv`, `_IDF.csv`, notes | none |
| 6 | Bring in catchments | **ORD** | Files from Button 5 | Drainage and Utilities catchments | — |
| 7 | Design the network | **ORD** | Normal Drainage and Utilities design | Inlets, pipes, sizes, inverts | — |
| 8 | Export results | **ORD** | Export Utilities → Drainage LandXML | `.xml` file | — |
| 9a | Import ORD DGN Graphics | ArcGIS | `.dgn` file | Design linework by level | none |
| 9b | Import ORD Drainage LandXML | ArcGIS | Drainage LandXML | `ORD_Structures`, `ORD_Pipes` with inverts and sizes | none |
| 10 | QA / Compare | ArcGIS | Catchments, ORD structures and pipes, IDF CSV | `QA_Issues` map points, `QA_Pipes`, `QA_Summary.csv` | none |
| 11 | Proposed Terrain Check | ArcGIS | ORD proposed terrain LandXML, existing DEM | `Sinks` labeled New/Deeper/Existing and flagged for REVIEW | 3D + Spatial Analyst |
| 12 | Publish for ORD | ArcGIS | Any layers | Hosted feature layer URL to attach in ORD | none (sign-in) |




