# ORD ↔ ArcGIS Drainage Toolbox

This is a custom ArcGIS Pro toolbox for running drainage work between **ArcGIS Pro** and **OpenRoads Designer (ORD)**. ArcGIS does the hydrology: soils, land cover, drainage areas, C and Tc. ORD does the hydraulics: inlets, pipes, profiles and plans. The buttons move the data both ways and check the results.

> **Starter code for a class project.** It has been checked for Python syntax but not yet run against your lab's ArcGIS Pro and ORD versions. Test each button on a copy of your data, and check the results by hand on a few catchments before you trust them.

---

## 1. Folder contents

```
ORD_GIS_Drainage/
├── ORD_GIS_Drainage.pyt              ← add THIS to ArcGIS Pro (short loader)
├── Runoff_Lookup_TEMPLATE.csv        ← C / CN table: replace with your manual's values
├── README.md
└── drainage_tools/                   ← one file per button
    ├── common.py                     shared helpers (IDs, units, CSV, LandXML parsing)
    ├── ssurgo.py                     downloads SSURGO soils from NRCS Soil Data Access (Button 1)
    ├── nlcd.py                       downloads NLCD land cover from the MRLC web service (Button 1)
    ├── b01_get_site_data.py
    ├── b02_soils_to_runoff.py
    ├── b03_delineate_catchments.py
    ├── b04_runoff_parameters.py
    ├── b05_send_to_ord.py
    ├── b09_import_ord.py             (9a DGN graphics, 9b Drainage LandXML)
    ├── b10_qa_compare.py
    ├── b11_terrain_check.py
    └── b12_publish.py
```

Each button file starts with a block of comments that explains **what it does**, **why it was added** and **which licenses it needs**. Comments inside the code explain each step.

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

### Buttons 6–8 (inside ORD, no code needed)
- **6 – Bring in catchments.** Open the drainage DGN in the *Drainage and Utilities* workflow. Reference `<prefix>_Catchments.shp`, or import the `.gdb` if you have ORD 2025 or later. Then run **Extract Utilities From Graphics** and **save the filter**, so next time it's one click. Connect each catchment to the inlet with the same label. If C or Tc didn't come through, paste them from `<prefix>_Catchment_Table.csv` into the catchment properties or FlexTable.
- **7 – Design the network.** Place nodes and conduits and run Design or Analysis as usual. Enter the IDF values from `<prefix>_IDF.csv` in the rainfall or storm data setup.
- **8 – Export results.** Go to **Home → Model Import/Export → Export Utilities → Drainage LandXML**. For Button 11, also export the proposed terrain with **Terrain → Miscellaneous → Export To File (LandXML)**.

## 5. Shortest demo loop (for a presentation)
Run Button 2, then 4, then 5. Then, in ORD, import the files, design the network and export LandXML. Back in ArcGIS, run Button 9b and then 10. The QA points show on the map, and you can fix the issues in ORD and run 9b and 10 again.

## 6. Assumptions and limits (put these in your report)
- **Rational Method screening.** Button 10's capacity check adds up C·A for everything upstream of each pipe. It uses the longest upstream inlet Tc and ignores pipe travel time, which makes it conservative. It flags pipes to look at; it doesn't replace ORD's hydraulics.
- **Slope in Button 4** is (highest − lowest elevation) ÷ longest flow length. That's a screening estimate.
- **Tc equations** use US units: TR-55 sheet flow (max 100 ft) plus shallow concentrated flow, or Kirpich. A minimum Tc is applied.
- **Atlas 14 grid units:** NOAA's GIS grids are usually stored in thousandths of an inch, which is why the default multiplier is 0.001. Check the metadata.
- **LandXML tag names** can vary between ORD versions. Open your export in a text editor and compare it with the notes at the top of `b09_import_ord.py`.
- **Coordinates:** LandXML lists northing before easting. Button 9b swaps them by default.
- **Lookup values** in `Runoff_Lookup_TEMPLATE.csv` are **examples only**. Replace them with your agency's tables.

## 7. Test checklist
- [ ] Button 1 outputs line up with an aerial, and the DEM elevations look right (feet versus meters).
- [ ] Button 2 reports no missing LandCover/HSG pairs.
- [ ] Button 3 snapped inlets sit on gutters or flow lines.
- [ ] Button 4 values for 2–3 catchments match a hand calculation.
- [ ] Button 5 files land in the right place in ORD.
- [ ] Button 9b pipes connect to structures, and the inverts match ORD.
- [ ] Button 10 catches a pipe you deliberately set uphill.
- [ ] Button 11 flags a low spot you know about.
