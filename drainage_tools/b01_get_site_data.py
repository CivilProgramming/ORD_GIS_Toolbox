# -*- coding: utf-8 -*-
"""
BUTTON 1 - GET SITE DATA
========================

WHAT IT DOES
    Takes a project boundary (for example, the ORD project limits) and builds
    one clean geodatabase holding every input the later buttons need:
        StudyArea      - project boundary plus a buffer
        DEM            - elevation, clipped, projected, Z converted to horizontal units
        Soils          - SSURGO / Web Soil Survey polygons with hydrologic soil group
        LandCover      - land cover raster (e.g., NLCD), clipped and projected
        Rain_<name>    - optional NOAA Atlas 14 rainfall grids, clipped

WHY ADD THIS BUTTON
    * Every project starts with the same 20 minutes of clipping and projecting.
      Doing it by hand invites mistakes, such as one layer left in a different
      coordinate system, or a DEM in meters used with feet.
    * The BUFFER matters for hydrology: water flows in from outside the project
      limits.  If the DEM is clipped exactly at the limits, the upslope drainage
      area is cut off and every catchment is too small.
    * The Z-UNIT CONVERSION matters for slope and Tc: USGS 3DEP DEMs store
      elevation in METERS even when you project them to state plane FEET.
      Slope = rise/run is only right when rise and run share units.
    * Everything ends up in the coordinate system of the boundary.  If the
      boundary came from ORD, every output already matches ORD.

LICENSES
    Clip and Project need none.  Converting DEM elevation units uses Spatial
    Analyst (only needed when the units differ).
"""

import os

import arcpy

from . import common


class GetSiteData(object):
    def __init__(self):
        self.label = "01 Get Site Data"
        self.description = ("Clip, project and unit-convert the DEM, soils, land cover and "
                            "rainfall grids to a buffered project boundary.")
        self.category = "1 - Prepare hydrology (ArcGIS)"
        self.canRunInBackground = False

    # -------------------------------------------------------------- parameters
    def getParameterInfo(self):
        boundary = arcpy.Parameter(
            displayName="Project boundary (sets the output coordinate system)",
            name="boundary", datatype="GPFeatureLayer",
            parameterType="Required", direction="Input")
        boundary.filter.list = ["Polygon"]

        buffer = arcpy.Parameter(
            displayName="Buffer distance (captures off-site drainage)",
            name="buffer", datatype="GPLinearUnit",
            parameterType="Required", direction="Input")
        buffer.value = "500 Feet"

        dem = arcpy.Parameter(
            displayName="DEM (lidar elevation raster)", name="dem",
            datatype="GPRasterLayer", parameterType="Required", direction="Input")

        z_units = arcpy.Parameter(
            displayName="DEM elevation (Z) units", name="z_units",
            datatype="GPString", parameterType="Required", direction="Input")
        z_units.filter.type = "ValueList"
        z_units.filter.list = ["Meters", "Feet", "Same as horizontal"]
        z_units.value = "Meters"   # USGS 3DEP default

        cell = arcpy.Parameter(
            displayName="Output DEM cell size (blank = keep source)", name="cell",
            datatype="GPDouble", parameterType="Optional", direction="Input")

        soils = arcpy.Parameter(
            displayName="Soils polygons (Web Soil Survey / gSSURGO)", name="soils",
            datatype="GPFeatureLayer", parameterType="Optional", direction="Input")
        soils.filter.list = ["Polygon"]

        landcover = arcpy.Parameter(
            displayName="Land cover raster (e.g., NLCD)", name="landcover",
            datatype="GPRasterLayer", parameterType="Optional", direction="Input")

        rain = arcpy.Parameter(
            displayName="NOAA Atlas 14 rainfall grids (optional)", name="rain",
            datatype="GPRasterLayer", parameterType="Optional", direction="Input",
            multiValue=True)

        out_gdb = arcpy.Parameter(
            displayName="Output project geodatabase", name="out_gdb",
            datatype="DEWorkspace", parameterType="Required", direction="Input")
        out_gdb.filter.list = ["Local Database"]

        return [boundary, buffer, dem, z_units, cell, soils, landcover, rain, out_gdb]

    def isLicensed(self):
        return True

    # ----------------------------------------------------------------- execute
    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)

        boundary = prm["boundary"].valueAsText
        gdb = prm["out_gdb"].valueAsText
        sr = common.require_projected(boundary)
        cell = prm["cell"].value

        # Step 1 - buffered study area.
        # Dissolve ALL so we get a single clipping polygon even if the
        # boundary has several parts.
        study = os.path.join(gdb, "StudyArea")
        arcpy.analysis.PairwiseBuffer(boundary, study, prm["buffer"].valueAsText,
                                      dissolve_option="ALL")
        ext = arcpy.Describe(study).extent
        rect = "{} {} {} {}".format(ext.XMin, ext.YMin, ext.XMax, ext.YMax)
        arcpy.AddMessage("Study area created with buffer {}".format(prm["buffer"].valueAsText))

        # Step 2 - rasters.  Each raster is projected FIRST (with the right
        # resampling) and clipped SECOND.
        #   BILINEAR for elevation/rainfall: they are continuous surfaces.
        #   NEAREST for land cover: it is categorical.  Bilinear would invent
        #   class codes that do not exist (the average of 21 and 41 is not a
        #   land cover).
        def project_and_clip(src, out_name, resampling):
            src_path = common.catalog_path(src)
            src_sr = arcpy.Describe(src_path).spatialReference
            work = src_path
            if src_sr.name != sr.name or cell:
                work = os.path.join(arcpy.env.scratchGDB, out_name + "_prj")
                arcpy.management.ProjectRaster(src_path, work, sr, resampling,
                                               cell if cell else "")
            out = os.path.join(gdb, out_name)
            arcpy.management.Clip(work, rect, out, study, "", "ClippingGeometry",
                                  "NO_MAINTAIN_EXTENT")
            return out

        dem_out = project_and_clip(prm["dem"].value, "DEM_raw", "BILINEAR")

        # Step 3 - make DEM elevation units match horizontal units.
        horiz_ft = abs(common.feet_per_unit(sr) - 1.0) < 0.01     # feet-based SR?
        z_units = prm["z_units"].valueAsText
        factor = 1.0
        if z_units == "Meters" and horiz_ft:
            factor = 1.0 / common.FOOT_IN_METERS       # m -> ft
        elif z_units == "Feet" and not horiz_ft:
            factor = common.FOOT_IN_METERS             # ft -> m
        dem_final = os.path.join(gdb, "DEM")
        if abs(factor - 1.0) > 1e-9:
            common.require_extension("Spatial")
            (arcpy.sa.Raster(dem_out) * factor).save(dem_final)
            arcpy.management.Delete(dem_out)
            arcpy.AddMessage("DEM elevations multiplied by {:.5f} so Z matches XY units.".format(factor))
        else:
            arcpy.management.Rename(dem_out, dem_final)
        common.add_to_map(dem_final)

        # Step 4 - optional land cover and rainfall grids.
        if prm["landcover"].value:
            lc = project_and_clip(prm["landcover"].value, "LandCover", "NEAREST")
            common.add_to_map(lc)

        for r in (prm["rain"].values or []):
            name = "Rain_" + arcpy.ValidateTableName(
                os.path.splitext(os.path.basename(common.catalog_path(r)))[0], gdb)
            project_and_clip(r, name, "BILINEAR")
            arcpy.AddMessage("Clipped rainfall grid {}".format(name))

        # Step 5 - soils.  outputCoordinateSystem makes the clip output land
        # directly in the project coordinate system.
        if prm["soils"].value:
            with arcpy.EnvManager(outputCoordinateSystem=sr):
                soils_out = os.path.join(gdb, "Soils")
                arcpy.analysis.PairwiseClip(prm["soils"].valueAsText, study, soils_out)
            common.add_to_map(soils_out)
            arcpy.AddMessage("Soils clipped. Make sure it has a hydrologic soil group "
                             "field (e.g., 'hydgrpdcd' or a Web Soil Survey HSG rating).")

        common.add_to_map(study)
        arcpy.AddMessage("Done. Next: Button 2 (Soils to Runoff) and Button 3 (Delineate).")
