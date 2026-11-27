# -*- coding: utf-8 -*-
"""
BUTTON 3 - DELINEATE CATCHMENTS
===============================

WHAT IT DOES
    From the DEM and a set of inlet points, draws the drainage area
    (catchment) that flows to each inlet.  Optionally "burns" curb lines,
    gutters or ditches into the DEM first so water follows them.
    Outputs (in the project geodatabase):
        DEM_Conditioned, FlowDir, FlowAcc   - flow grids (reused by Button 4)
        Inlets_Snapped                      - where each inlet landed (check these!)
        Catchments                          - one polygon per inlet with InletID and Area_ac

WHY ADD THIS BUTTON
    * Tracing drainage areas from contours is the slowest, least repeatable
      step in inlet design.  When the inlet layout changes, this button
      redraws every catchment in seconds.
    * INLET POINTS CAN COME FROM ORD: export inlet nodes from Drainage and
      Utilities (shapefile or LandXML via Button 9) and the InletID values are
      already the ORD labels, so the results go straight back to ORD.
    * BURNING: a 1 m lidar DEM often misses a 6-inch curb, so modeled water
      crosses the road instead of running down the gutter.  Lowering the DEM
      along the gutter lines by a few tenths fixes that.
    * SNAPPING: an inlet digitized a foot off the flow line would get a tiny
      catchment.  Snap Pour Point moves it to the highest-flow cell within a
      short distance.  The snapped points are saved so you can check them.
    * INCREMENTAL AREAS: when one inlet is downstream of another, the
      Watershed tool gives each inlet only the area BETWEEN them.  That is
      exactly what ORD needs, because ORD adds upstream flows through the pipes.

LICENSES
    Spatial Analyst.
"""

import os

import arcpy

from . import common


class DelineateCatchments(object):
    def __init__(self):
        self.label = "03 Delineate Catchments"
        self.description = "Condition the DEM, build flow grids and delineate one catchment per inlet."
        self.category = "1 - Prepare hydrology (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        dem = arcpy.Parameter(displayName="DEM (from Button 1)", name="dem",
                              datatype="GPRasterLayer", parameterType="Required", direction="Input")

        inlets = arcpy.Parameter(displayName="Inlet points", name="inlets",
                                 datatype="GPFeatureLayer", parameterType="Required",
                                 direction="Input")
        inlets.filter.list = ["Point"]

        id_field = arcpy.Parameter(displayName="Inlet ID field (must match ORD labels)",
                                   name="id_field", datatype="Field",
                                   parameterType="Required", direction="Input")
        id_field.parameterDependencies = [inlets.name]

        snap = arcpy.Parameter(displayName="Snap distance (map units)", name="snap",
                               datatype="GPDouble", parameterType="Required", direction="Input")
        snap.value = 10.0   # about 10 ft: enough to reach the gutter, not the next street

        burn = arcpy.Parameter(displayName="Lines to burn in (curb/gutter/ditch, optional)",
                               name="burn", datatype="GPFeatureLayer",
                               parameterType="Optional", direction="Input")
        burn.filter.list = ["Polyline"]

        depth = arcpy.Parameter(displayName="Burn depth (elevation units)", name="depth",
                                datatype="GPDouble", parameterType="Optional", direction="Input")
        depth.value = 0.5

        out_gdb = arcpy.Parameter(displayName="Output project geodatabase", name="out_gdb",
                                  datatype="DEWorkspace", parameterType="Required",
                                  direction="Input")
        out_gdb.filter.list = ["Local Database"]

        return [dem, inlets, id_field, snap, burn, depth, out_gdb]

    def execute(self, parameters, messages):
        common.setup_env()
        common.require_extension("Spatial")
        prm = common.p(parameters)
        dem = common.catalog_path(prm["dem"].value)
        gdb = prm["out_gdb"].valueAsText
        id_field = prm["id_field"].valueAsText
        sr = common.require_projected(dem)

        # Line every raster up with the DEM grid.  Without this, rasters made
        # later can be shifted by half a cell and the math between them breaks.
        arcpy.env.snapRaster = dem
        arcpy.env.cellSize = dem
        arcpy.env.extent = dem
        arcpy.env.outputCoordinateSystem = sr

        # ---- Step 1: read inlets and check IDs are unique ----------------
        # Duplicate IDs would merge two catchments and break every join with ORD.
        work_pts = os.path.join(gdb, "Inlets_Work")
        arcpy.management.CopyFeatures(prm["inlets"].valueAsText, work_pts)
        common.add_field_if_missing(work_pts, "PP_ID", "LONG")
        seen, id_by_pp = set(), {}
        with arcpy.da.UpdateCursor(work_pts, [id_field, "PP_ID"]) as cur:
            for n, row in enumerate(cur, start=1):
                iid = common.norm_id(row[0])
                if not iid:
                    raise arcpy.ExecuteError("An inlet has a blank ID. Every inlet needs an ID.")
                if iid in seen:
                    raise arcpy.ExecuteError("Duplicate inlet ID '{}'. IDs must be unique.".format(iid))
                seen.add(iid)
                # Watershed needs an INTEGER zone value, but ORD labels are
                # text ("I-101").  PP_ID is a temporary integer; we remember
                # which PP_ID belongs to which InletID and swap back at the end.
                row[1] = n
                id_by_pp[n] = iid
                cur.updateRow(row)
        arcpy.AddMessage("{} inlets read.".format(len(id_by_pp)))

        # ---- Step 2: condition the DEM -------------------------------------
        surface = arcpy.sa.Raster(dem)
        if prm["burn"].value:
            burn_fc = os.path.join(arcpy.env.scratchGDB, "burn_lines")
            arcpy.management.CopyFeatures(prm["burn"].valueAsText, burn_fc)
            common.add_field_if_missing(burn_fc, "BURN", "SHORT")
            arcpy.management.CalculateField(burn_fc, "BURN", "1")
            burn_ras = os.path.join(arcpy.env.scratchGDB, "burn_ras")
            arcpy.conversion.PolylineToRaster(burn_fc, "BURN", burn_ras, cellsize=dem)
            # Where a burn line exists, lower the ground; elsewhere keep it.
            surface = arcpy.sa.Con(arcpy.sa.IsNull(burn_ras), surface,
                                   surface - float(prm["depth"].value or 0.5))
            arcpy.AddMessage("Burned drainage lines into the DEM.")

        # Fill removes small pits (data noise) that would trap flow.
        filled = arcpy.sa.Fill(surface)
        filled.save(os.path.join(gdb, "DEM_Conditioned"))

        # ---- Step 3: flow grids --------------------------------------------
        # D8 (each cell drains to one neighbor) is required by Watershed and is
        # the standard for small urban/roadway catchments.
        fdir = arcpy.sa.FlowDirection(filled, "NORMAL", None, "D8")
        fdir_path = os.path.join(gdb, "FlowDir")
        fdir.save(fdir_path)
        facc = arcpy.sa.FlowAccumulation(fdir, None, "FLOAT", "D8")
        facc_path = os.path.join(gdb, "FlowAcc")
        facc.save(facc_path)
        arcpy.AddMessage("Flow direction and accumulation saved (Button 4 reuses FlowDir).")

        # ---- Step 4: snap inlets onto the flow line ------------------------
        snapped = arcpy.sa.SnapPourPoint(work_pts, facc, float(prm["snap"].value), "PP_ID")
        snapped_pts = os.path.join(gdb, "Inlets_Snapped")
        arcpy.conversion.RasterToPoint(snapped, snapped_pts, "Value")
        common.add_to_map(snapped_pts)

        # ---- Step 5: watersheds -> polygons --------------------------------
        ws = arcpy.sa.Watershed(fdir, snapped, "Value")
        ws_poly = os.path.join(arcpy.env.scratchGDB, "ws_poly")
        arcpy.conversion.RasterToPolygon(ws, ws_poly, "NO_SIMPLIFY", "Value")
        catch = os.path.join(gdb, "Catchments")
        # Dissolve so each inlet has exactly ONE (possibly multipart) polygon.
        arcpy.analysis.PairwiseDissolve(ws_poly, catch, "gridcode")

        # ---- Step 6: put the real IDs back and compute area ----------------
        common.add_field_if_missing(catch, common.ID_FIELD, "TEXT", 50)
        common.add_field_if_missing(catch, "Area_ac", "DOUBLE")
        found = set()
        with arcpy.da.UpdateCursor(catch, ["gridcode", common.ID_FIELD]) as cur:
            for row in cur:
                row[1] = id_by_pp.get(int(row[0]), "")
                found.add(row[1])
                cur.updateRow(row)
        arcpy.management.CalculateGeometryAttributes(catch, [["Area_ac", "AREA"]],
                                                     area_unit="ACRES")
        common.add_to_map(catch)

        missing = sorted(seen - found)
        if missing:
            arcpy.AddWarning("No catchment for: {}. Check Inlets_Snapped; the inlet may sit "
                             "on a ridge or need a larger snap distance.".format(", ".join(missing)))
        arcpy.AddMessage("{} catchments written to {}".format(len(found), catch))
