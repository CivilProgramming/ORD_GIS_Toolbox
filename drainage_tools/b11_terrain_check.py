# -*- coding: utf-8 -*-
"""
BUTTON 11 - PROPOSED TERRAIN CHECK (ponding / sinks)
====================================================

WHAT IT DOES
    Brings the ORD PROPOSED terrain (LandXML from Terrain > Miscellaneous >
    Export To File) into ArcGIS, drops it into the existing lidar DEM, and
    finds low spots ("sinks") where water would pond.  Each sink is labeled:
        Status     New / Deeper / Existing   (compared with the existing DEM)
        InCorridor 1 if it touches the ORD design surface
        NearStruct nearest ORD structure within the search distance (if any)
        Flag       REVIEW when a New/Deeper sink in the corridor has no structure nearby
    Outputs: Proposed_Composite (DEM), SinkDepth (raster), Sinks (polygons).

WHY ADD THIS BUTTON
    * Ponding on a new road is usually found at plan review or after paving.
      This button finds it while the design is still easy to change.
    * The ORD corridor only covers the road, so on its own it has no
      "outside world" for water to come from or go to.  Replacing the lidar
      with the corridor where the corridor exists gives a full surface.
    * SINK DEPTH = Fill(surface) - surface.  Fill raises every pit to its
      spill elevation, so the difference is exactly how deep water would pond.
    * Comparing with the existing DEM separates sinks the DESIGN created from
      ones that were already there (natural depressions, existing ponds).
    * A sink with an inlet or pond structure next to it is intentional;
      a NEW sink with nothing nearby is what the designer needs to see.

LICENSES
    3D Analyst (LandXML To TIN, TIN To Raster) and Spatial Analyst.
"""

import os

import arcpy

from . import common


class TerrainCheck(object):
    def __init__(self):
        self.label = "11 Proposed Terrain Check (ponding)"
        self.description = "Find new or deeper sinks created by the ORD proposed terrain."
        self.category = "3 - Bring ORD results back (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        xml = arcpy.Parameter(displayName="ORD proposed terrain (LandXML)", name="xml",
                              datatype="DEFile", parameterType="Required", direction="Input")
        xml.filter.list = ["xml"]

        dem = arcpy.Parameter(displayName="Existing DEM (Button 1)", name="dem",
                              datatype="GPRasterLayer", parameterType="Required", direction="Input")

        thr = arcpy.Parameter(displayName="Minimum ponding depth to report (elevation units)",
                              name="thr", datatype="GPDouble", parameterType="Required",
                              direction="Input")
        thr.value = 0.1

        min_cells = arcpy.Parameter(displayName="Minimum sink size (cells)", name="min_cells",
                                    datatype="GPLong", parameterType="Required", direction="Input")
        min_cells.value = 10

        structs = arcpy.Parameter(displayName="ORD structures (optional, Button 9b)", name="structs",
                                  datatype="GPFeatureLayer", parameterType="Optional",
                                  direction="Input")

        near = arcpy.Parameter(displayName="Search distance to a structure (map units)", name="near",
                               datatype="GPDouble", parameterType="Optional", direction="Input")
        near.value = 25.0

        gdb = arcpy.Parameter(displayName="Output geodatabase", name="gdb", datatype="DEWorkspace",
                              parameterType="Required", direction="Input")
        gdb.filter.list = ["Local Database"]

        return [xml, dem, thr, min_cells, structs, near, gdb]

    def execute(self, parameters, messages):
        common.setup_env()
        common.require_extension("3D")
        common.require_extension("Spatial")
        prm = common.p(parameters)
        dem = common.catalog_path(prm["dem"].value)
        gdb = prm["gdb"].valueAsText
        thr = float(prm["thr"].value)
        min_cells = int(prm["min_cells"].value)
        sr = common.require_projected(dem)

        arcpy.env.snapRaster = dem
        arcpy.env.cellSize = dem
        arcpy.env.extent = dem
        arcpy.env.outputCoordinateSystem = sr
        cell = arcpy.Describe(dem).meanCellWidth

        # ---- Step 1: LandXML -> TIN -> raster on the DEM grid -------------
        # TINs live in a folder, not in a geodatabase.
        tin_dir = os.path.join(os.path.dirname(gdb), "ord_tins")
        os.makedirs(tin_dir, exist_ok=True)
        arcpy.ddd.LandXMLToTin(prm["xml"].valueAsText, tin_dir, "prop")
        with arcpy.EnvManager(workspace=tin_dir):
            tins = arcpy.ListDatasets("prop*", "Tin") or []
        if not tins:
            raise arcpy.ExecuteError("No TIN was created from the LandXML file.")
        if len(tins) > 1:
            arcpy.AddWarning("LandXML held {} surfaces; using {}.".format(len(tins), tins[0]))
        prop_ras = os.path.join(gdb, "Proposed_Surface")
        arcpy.ddd.TinRaster(os.path.join(tin_dir, tins[0]), prop_ras, "FLOAT", "LINEAR",
                            "CELLSIZE {}".format(cell))

        # ---- Step 2: composite = proposed where it exists, else existing --
        existing = arcpy.sa.Raster(dem)
        prop = arcpy.sa.Raster(prop_ras)
        comp = arcpy.sa.Con(arcpy.sa.IsNull(prop), existing, prop)
        comp_path = os.path.join(gdb, "Proposed_Composite")
        comp.save(comp_path)
        corridor = arcpy.sa.Con(arcpy.sa.IsNull(prop), 0, 1)   # 1 inside the ORD surface

        # ---- Step 3: sink depth, existing and proposed --------------------
        d_prop = arcpy.sa.Fill(comp) - comp
        d_exist = arcpy.sa.Fill(existing) - existing
        d_prop_path = os.path.join(gdb, "SinkDepth")
        arcpy.sa.SetNull(d_prop < thr, d_prop).save(d_prop_path)
        common.add_to_map(d_prop_path)

        # ---- Step 4: group connected sink cells into individual sinks ------
        regions = arcpy.sa.RegionGroup(arcpy.sa.Con(d_prop >= thr, 1), "EIGHT", "WITHIN", "NO_LINK")
        reg_path = os.path.join(gdb, "SinkRegions")
        regions.save(reg_path)

        t_prop = os.path.join(arcpy.env.scratchGDB, "z_prop")
        t_exist = os.path.join(arcpy.env.scratchGDB, "z_exist")
        t_corr = os.path.join(arcpy.env.scratchGDB, "z_corr")
        arcpy.sa.ZonalStatisticsAsTable(reg_path, "Value", d_prop, t_prop, "DATA", "ALL")
        arcpy.sa.ZonalStatisticsAsTable(reg_path, "Value", d_exist, t_exist, "DATA", "MAXIMUM")
        arcpy.sa.ZonalStatisticsAsTable(reg_path, "Value", corridor, t_corr, "DATA", "MAXIMUM")

        def read(tbl, fields):
            with arcpy.da.SearchCursor(tbl, ["Value"] + fields) as cur:
                return {r[0]: r[1:] for r in cur}
        stats_p = read(t_prop, ["COUNT", "MAX", "SUM"])
        stats_e = read(t_exist, ["MAX"])
        stats_c = read(t_corr, ["MAX"])

        # ---- Step 5: polygons with attributes ------------------------------
        poly_tmp = os.path.join(arcpy.env.scratchGDB, "sink_poly")
        arcpy.conversion.RasterToPolygon(reg_path, poly_tmp, "NO_SIMPLIFY", "Value")
        sinks = os.path.join(gdb, "Sinks")
        arcpy.analysis.PairwiseDissolve(poly_tmp, sinks, "gridcode")
        for f, t in (("Cells", "LONG"), ("MaxDepth", "DOUBLE"), ("Volume", "DOUBLE"),
                     ("ExistMax", "DOUBLE"), ("Status", "TEXT"), ("InCorridor", "SHORT"),
                     ("NearStruct", "TEXT"), ("Flag", "TEXT")):
            common.add_field_if_missing(sinks, f, t)

        cell_area = cell * cell
        with arcpy.da.UpdateCursor(sinks, ["gridcode", "Cells", "MaxDepth", "Volume", "ExistMax",
                                           "Status", "InCorridor"]) as cur:
            for row in cur:
                cnt, mx, sm = stats_p.get(row[0], (0, 0, 0))
                if cnt < min_cells:
                    cur.deleteRow()            # too small to matter (DEM noise)
                    continue
                ex = (stats_e.get(row[0]) or (0,))[0] or 0.0
                if ex < thr:
                    status = "New"
                elif mx > ex + thr:
                    status = "Deeper"
                else:
                    status = "Existing"
                row[1:] = [cnt, round(mx, 2), round(sm * cell_area, 1), round(ex, 2), status,
                           int((stats_c.get(row[0]) or (0,))[0] or 0)]
                cur.updateRow(row)

        # ---- Step 6: is there a drainage structure next to each sink? ------
        near_id = {}
        if prm["structs"].value:
            structs = common.catalog_path(prm["structs"].value)
            arcpy.analysis.Near(sinks, structs, float(prm["near"].value or 25.0))
            sid_by_oid = {}
            s_oid = arcpy.Describe(structs).OIDFieldName
            id_field = "StructID" if "StructID" in common.field_names(structs) else s_oid
            with arcpy.da.SearchCursor(structs, [s_oid, id_field]) as cur:
                sid_by_oid = {r[0]: str(r[1]) for r in cur}
            with arcpy.da.SearchCursor(sinks, ["gridcode", "NEAR_FID"]) as cur:
                near_id = {r[0]: sid_by_oid.get(r[1], "") for r in cur}

        review = 0
        with arcpy.da.UpdateCursor(sinks, ["gridcode", "Status", "InCorridor", "NearStruct",
                                           "Flag"]) as cur:
            for row in cur:
                row[3] = near_id.get(row[0], "")
                flag = row[1] in ("New", "Deeper") and row[2] == 1 and not row[3]
                row[4] = "REVIEW" if flag else ""
                review += 1 if flag else 0
                cur.updateRow(row)

        common.add_to_map(sinks)
        arcpy.AddMessage("{} sinks need review (new/deeper, in corridor, no structure nearby)."
                         .format(review))
        arcpy.AddMessage("Send them back to ORD: export 'Sinks' with Button 5 or publish with Button 12.")
