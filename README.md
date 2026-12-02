# ORD ↔ ArcGIS Drainage Toolbox
## 1. Folder contents

## 2. Install and make the buttons

1. Keep the `.pyt` file and the `drainage_tools` folder together.
2. In ArcGIS Pro, go to the **Catalog pane**, right-click **Toolboxes**, choose **Add Toolbox**, and pick `ORD_GIS_Drainage.pyt`.
3. To turn the tools into buttons, go to **Project → Options → Customize the Ribbon**. Choose **New Tab** (name it "Drainage"), then **New Group**, then find each tool under *Geoprocessing tools* and add it. You can also right-click any tool and choose **Add to Quick Access Toolbar**.
4. If you edit a button's `.py` file, close and reopen that tool. The loader reloads the code automatically, so you don't need to restart ArcGIS Pro.

## 3. The one rule: matching IDs

Every inlet's **ORD structure label** (for example `I-101`) must equal the **InletID** of its GIS catchment. Every join between the two programs uses this ID. Agree on the naming before you start, such as `I-` for inlets, `MH-` for manholes, `P-` for pipes and `OF-` for outfalls.

## 4. The workflow, button by button

| # | Button | Where | Main inputs | Main outputs | License |
|---|---|---|---|---|---|
| 1 | Get Site Data | ArcGIS | Project boundary (any polygon shapefile/feature class), optional DEM and Atlas 14 grids; soils **downloaded automatically from NRCS** and land cover **downloaded automatically from MRLC (NLCD)**, or supply your own | Clipped and projected data with DEM elevations converted to match the horizontal units | (Spatial Analyst only if Z units change) |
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

