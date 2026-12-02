# -*- coding: utf-8 -*-
"""
BUTTON 1 - GET SITE DATA
========================

WHAT IT DOES
    Takes a project boundary (for example, the ORD project limits) and builds
    one clean geodatabase holding every input the later buttons need:
        StudyArea      - project boundary plus a buffer
        DEM            - elevation, clipped, projected, Z converted to horizontal units
        Soils          - SSURGO soil polygons with an HSG (hydrologic soil group) field,
                         EITHER downloaded automatically from NRCS for the boundary
                         ("Download soils from NRCS", see ssurgo.py) OR clipped from a
                         soils layer you supply
        LandCover      - land cover raster (NLCD class codes), EITHER downloaded
                         automatically from MRLC ("Download land cover (NLCD)",
                         see nlcd.py) OR clipped from a raster you supply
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
    * AUTOMATIC SOILS: drawing an area in Web Soil Survey, downloading, unzipping
      and clipping takes 15-30 minutes per project.  With "Download soils from
      NRCS" checked, the boundary shapefile you created in ArcGIS is sent to
      NRCS Soil Data Access and the soils come back ready for Button 2, with
      the hydrologic soil group already in a field named HSG.
    * AUTOMATIC LAND COVER: with "Download land cover (NLCD)" checked, NLCD is
      pulled from MRLC's web service for the same study area, so soils AND land
      cover - the two inputs Button 2 needs - come from one click.
    * The DEM is optional so you can run this button just to pull soils (for
      example, to test the download) and add the DEM later.

LICENSES
    Clip and Project need none.  Converting DEM elevation units uses Spatial
    Analyst (only needed when the units differ).  The soils download needs
    internet access to sdmdataaccess.sc.egov.usda.gov.
"""

import os

import arcpy

from . import common
from . import nlcd
from . import ssurgo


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
            displayName="DEM (lidar elevation raster) - optional if you only need soils",
            name="dem", datatype="GPRasterLayer", parameterType="Optional", direction="Input")

        z_units = arcpy.Parameter(
            displayName="DEM elevation (Z) units", name="z_units",
            datatype="GPString", parameterType="Required", direction="Input")
        z_units.filter.type = "ValueList"
        z_units.filter.list = ["Meters", "Feet", "Same as horizontal"]
        z_units.value = "Meters"   # USGS 3DEP default

        cell = arcpy.Parameter(
            displayName="Output DEM cell size (blank = keep source)", name="cell",
            datatype="GPDouble", parameterType="Optional", direction="Input")

        # Checked = pull soils from NRCS for the boundary (no manual download).
        # Unchecked = use the soils layer below, if one is given.
        get_soils = arcpy.Parameter(
            displayName="Download soils from NRCS (Web Soil Survey data) for the boundary",
            name="get_soils", datatype="GPBoolean",
            parameterType="Optional", direction="Input")
        get_soils.value = True

        soils = arcpy.Parameter(
            displayName="Soils polygons you already have (used only if download is unchecked)",
            name="soils", datatype="GPFeatureLayer", parameterType="Optional", direction="Input")
        soils.filter.list = ["Polygon"]

        # What the soil labels on the map show (downloaded soils only).
        soil_labels = arcpy.Parameter(
            displayName="Label downloaded soils with", name="soil_labels",
            datatype="GPString", parameterType="Optional", direction="Input")
        soil_labels.filter.type = "ValueList"
        soil_labels.filter.list = ["MUSYM", "MUNAME"]
        soil_labels.value = "MUSYM"   # short symbols keep the map readable; MUNAME = full names

        # Checked = pull NLCD from MRLC for the study area (no manual download).
        get_landcover = arcpy.Parameter(
            displayName="Download land cover (NLCD) from MRLC for the boundary",
            name="get_landcover", datatype="GPBoolean",
            parameterType="Optional", direction="Input")
        get_landcover.value = True

        nlcd_year = arcpy.Parameter(
            displayName="NLCD year (blank = newest available)", name="nlcd_year",
            datatype="GPLong", parameterType="Optional", direction="Input")

        landcover = arcpy.Parameter(
            displayName="Land cover raster you already have (used only if download is unchecked)",
            name="landcover",
            datatype="GPRasterLayer", parameterType="Optional", direction="Input")

        rain = arcpy.Parameter(
            displayName="NOAA Atlas 14 rainfall grids (optional)", name="rain",
            datatype="GPRasterLayer", parameterType="Optional", direction="Input",
            multiValue=True)

        out_gdb = arcpy.Parameter(
            displayName="Output project geodatabase", name="out_gdb",
            datatype="DEWorkspace", parameterType="Required", direction="Input")
        out_gdb.filter.list = ["Local Database"]

        return [boundary, buffer, get_soils, soil_labels, soils, get_landcover, nlcd_year, landcover,
                dem, z_units, cell, rain, out_gdb]

    def isLicensed(self):
        return True

    def updateParameters(self, parameters):
        # Grey out the manual soils input while the download box is checked,
        # so it is obvious which source will be used.
        prm = common.p(parameters)
        prm["soils"].enabled = not bool(prm["get_soils"].value)
        prm["soil_labels"].enabled = bool(prm["get_soils"].value)
        # Same idea for land cover: download OR your own raster, never both.
        prm["landcover"].enabled = not bool(prm["get_landcover"].value)
        prm["nlcd_year"].enabled = bool(prm["get_landcover"].value)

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

        # Helper for rasters.  Each raster is projected FIRST (with the right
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

        # Step 2 - soils, done first because it is the most likely step to need
        # attention (internet access, unusual areas) and is quick to check.
        soils_out = os.path.join(gdb, "Soils")
        if prm["get_soils"].value:
            # Download from NRCS Soil Data Access using the buffered boundary.
            count = ssurgo.download_soils(study, soils_out, sr)
            # Add to the map colored by soil group and labeled with soil symbol + HSG.
            ssurgo.add_styled_soils(soils_out, prm["soil_labels"].valueAsText or "MUSYM")
            arcpy.AddMessage("Downloaded {} soil polygons from NRCS. In Button 2, choose the "
                             "field 'HSG' as the hydrologic soil group field.".format(count))
        elif prm["soils"].value:
            # Use the soils layer the user supplied.  outputCoordinateSystem makes
            # the clip output land directly in the project coordinate system.
            with arcpy.EnvManager(outputCoordinateSystem=sr):
                arcpy.analysis.PairwiseClip(prm["soils"].valueAsText, study, soils_out)
            common.add_to_map(soils_out)
            arcpy.AddMessage("Soils clipped. Make sure it has a hydrologic soil group "
                             "field (e.g., 'hydgrpdcd' or a Web Soil Survey HSG rating).")
        else:
            arcpy.AddWarning("No soils requested: check 'Download soils from NRCS' or supply a "
                             "soils layer. Button 2 needs soils.")

        # Step 3 - DEM (optional), then make elevation units match horizontal units.
        if prm["dem"].value:
            dem_out = project_and_clip(prm["dem"].value, "DEM_raw", "BILINEAR")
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
                if arcpy.Exists(dem_final):
                    arcpy.management.Delete(dem_final)
                arcpy.management.Rename(dem_out, dem_final)
            common.add_to_map(dem_final)
        else:
            arcpy.AddMessage("No DEM given; skipped. Button 3 needs a DEM, so add one before running it.")

        # Step 4 - land cover (downloaded or supplied) and optional rainfall grids.
        if prm["get_landcover"].value:
            # Download NLCD for the study area, then clip/project it exactly like a
            # user-supplied raster.  NEAREST keeps class codes intact (bilinear would
            # invent codes such as 31.5 that are not land cover classes).
            tif = nlcd.download_nlcd(study, arcpy.env.scratchFolder, prm["nlcd_year"].value)
            lc = project_and_clip(tif, "LandCover", "NEAREST")
            common.add_to_map(lc)
            arcpy.AddMessage("Land cover saved as LandCover. In Button 2, pick it as the land "
                             "cover input and leave the class field blank.")
        elif prm["landcover"].value:
            lc = project_and_clip(prm["landcover"].value, "LandCover", "NEAREST")
            common.add_to_map(lc)

        for r in (prm["rain"].values or []):
            name = "Rain_" + arcpy.ValidateTableName(
                os.path.splitext(os.path.basename(common.catalog_path(r)))[0], gdb)
            project_and_clip(r, name, "BILINEAR")
            arcpy.AddMessage("Clipped rainfall grid {}".format(name))

        common.add_to_map(study)
        arcpy.AddMessage("Done. Next: Button 2 (Soils to Runoff) and Button 3 (Delineate).")
