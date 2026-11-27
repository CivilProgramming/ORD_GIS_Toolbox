# -*- coding: utf-8 -*-
"""
BUTTON 2 - SOILS TO RUNOFF
==========================

WHAT IT DOES
    Overlays soils (hydrologic soil group A/B/C/D) with land cover and assigns
    every resulting polygon a Rational Method runoff coefficient (C) and an
    NRCS curve number (CN) from a lookup table you control.
    Output: "RunoffSurface", a polygon layer where every spot on the ground
    has LandCover, HSG, C and CN.

WHY ADD THIS BUTTON
    * This is the "bring soil data into ArcGIS" piece of the workflow.  In ORD
      the designer usually types one C value per catchment from judgement;
      here C comes from mapped soils and land cover, so it is consistent and
      traceable.
    * Runoff depends on BOTH soil and cover: grass on sand (HSG A) sheds far
      less water than grass on clay (HSG D).  That is why the lookup is keyed
      on the pair (LandCover, HSG), not on land cover alone.
    * The lookup table is a plain CSV so the values are visible, citable and
      easy to swap for your state drainage manual.  No numbers are hidden in
      the code.
    * It writes C AND CN, so the same surface supports the Rational Method
      (what ORD Drainage and Utilities uses) and NRCS/TR-55 methods
      (ponds, larger areas).

DUAL SOIL GROUPS
    SSURGO uses groups like "B/D": B if drained, D if not.  Road projects
    rarely know which applies, so the default uses the SECOND letter
    (undrained, more runoff, conservative).  You can switch to drained.

LICENSES
    None (Raster To Polygon and Intersect are core tools).
"""

import os

import arcpy

from . import common


class SoilsToRunoff(object):
    def __init__(self):
        self.label = "02 Soils to Runoff (C and CN)"
        self.description = ("Intersect soils and land cover and assign runoff coefficient C and "
                            "curve number CN from a lookup table.")
        self.category = "1 - Prepare hydrology (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        soils = arcpy.Parameter(
            displayName="Soils polygons", name="soils", datatype="GPFeatureLayer",
            parameterType="Required", direction="Input")
        soils.filter.list = ["Polygon"]

        hsg_field = arcpy.Parameter(
            displayName="Hydrologic soil group field", name="hsg_field", datatype="Field",
            parameterType="Required", direction="Input")
        hsg_field.parameterDependencies = [soils.name]

        landcover = arcpy.Parameter(
            displayName="Land cover (raster such as NLCD, or digitized polygons)",
            name="landcover", datatype=["GPRasterLayer", "GPFeatureLayer"],
            parameterType="Required", direction="Input")

        lc_field = arcpy.Parameter(
            displayName="Land cover class field (polygons only; rasters use cell value)",
            name="lc_field", datatype="Field", parameterType="Optional", direction="Input")
        lc_field.parameterDependencies = [landcover.name]

        lookup = arcpy.Parameter(
            displayName="Runoff lookup table (CSV: LandCover, HSG, C, CN)", name="lookup",
            datatype="DEFile", parameterType="Required", direction="Input")
        lookup.filter.list = ["csv"]

        dual = arcpy.Parameter(
            displayName="Dual soil groups such as B/D", name="dual", datatype="GPString",
            parameterType="Required", direction="Input")
        dual.filter.type = "ValueList"
        dual.filter.list = ["Undrained - use second letter (conservative)",
                            "Drained - use first letter"]
        dual.value = dual.filter.list[0]

        missing = arcpy.Parameter(
            displayName="Soil group to use where soil data is blank", name="missing",
            datatype="GPString", parameterType="Required", direction="Input")
        missing.filter.type = "ValueList"
        missing.filter.list = ["A", "B", "C", "D"]
        missing.value = "D"   # most runoff = safest assumption for drainage design

        out_fc = arcpy.Parameter(
            displayName="Output runoff surface", name="out_fc", datatype="DEFeatureClass",
            parameterType="Required", direction="Output")

        return [soils, hsg_field, landcover, lc_field, lookup, dual, missing, out_fc]

    def updateMessages(self, parameters):
        # Polygons need a class field; rasters do not.  Warn the user in the
        # dialog itself instead of failing after they press Run.
        prm = common.p(parameters)
        if prm["landcover"].value and not prm["lc_field"].value:
            try:
                if arcpy.Describe(prm["landcover"].value).dataType in ("FeatureLayer", "FeatureClass",
                                                                       "ShapeFile"):
                    prm["lc_field"].setErrorMessage("Pick the land cover class field for polygons.")
            except Exception:
                pass

    # ----------------------------------------------------------------- helpers
    @staticmethod
    def _clean_hsg(value, use_second, missing):
        """'B/D' -> 'D' (or 'B'), ' c ' -> 'C', '' -> missing."""
        text = (value or "").strip().upper()
        if not text:
            return missing
        if "/" in text:
            parts = [x for x in text.split("/") if x]
            text = parts[-1] if use_second else parts[0]
        return text[0] if text[0] in "ABCD" else missing

    # ----------------------------------------------------------------- execute
    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)
        soils = prm["soils"].valueAsText
        hsg_field = prm["hsg_field"].valueAsText
        lc = prm["landcover"].value
        out_fc = prm["out_fc"].valueAsText
        use_second = prm["dual"].valueAsText.startswith("Undrained")
        missing = prm["missing"].valueAsText
        table = common.read_lookup(prm["lookup"].valueAsText)
        arcpy.AddMessage("Lookup table has {} LandCover/HSG rows.".format(len(table)))

        # Step 1 - make land cover polygons.
        # A raster has to become polygons so it can be overlaid with soils
        # polygons.  NO_SIMPLIFY keeps edges on cell boundaries (no shifting).
        desc = arcpy.Describe(lc)
        if desc.dataType in ("RasterLayer", "RasterDataset"):
            lc_poly = os.path.join(arcpy.env.scratchGDB, "lc_poly")
            arcpy.conversion.RasterToPolygon(lc, lc_poly, "NO_SIMPLIFY", "Value")
            lc_field = "gridcode"
        else:
            lc_poly = common.catalog_path(lc)
            lc_field = prm["lc_field"].valueAsText

        # Step 2 - overlay.  Every output polygon has ONE soil and ONE cover.
        inter = os.path.join(arcpy.env.scratchGDB, "soil_lc")
        arcpy.analysis.PairwiseIntersect([soils, lc_poly], inter)

        # Step 3 - assign values from the lookup.
        # Find the real field names after the intersect: duplicates get
        # suffixes such as "_1".
        names = common.field_names(inter)
        hsg_src = hsg_field if hsg_field in names else next(n for n in names if n.startswith(hsg_field))
        lc_src = lc_field if lc_field in names else next(n for n in names if n.startswith(lc_field))

        for name, ftype, length in (("LandCover", "TEXT", 50), ("HSG", "TEXT", 5),
                                    ("C", "DOUBLE", None), ("CN", "DOUBLE", None)):
            common.add_field_if_missing(inter, name, ftype, length)

        not_found = {}
        with arcpy.da.UpdateCursor(inter, [lc_src, hsg_src, "LandCover", "HSG", "C", "CN",
                                           "SHAPE@AREA"]) as cur:
            for row in cur:
                lc_val = str(row[0]).strip()
                if lc_val.endswith(".0"):
                    lc_val = lc_val[:-2]
                hsg = self._clean_hsg(row[1], use_second, missing)
                found = common.lookup_runoff(table, lc_val, hsg)
                if found is None:
                    # Keep the polygon but leave C/CN empty, and REPORT it.
                    # Silently guessing a value would hide a gap in the table.
                    not_found[(lc_val, hsg)] = not_found.get((lc_val, hsg), 0) + row[6]
                    found = (None, None)
                row[2], row[3], row[4], row[5] = lc_val, hsg, found[0], found[1]
                cur.updateRow(row)

        # Step 4 - dissolve on the four attributes.  Thousands of tiny
        # polygons become a few dozen, which makes Button 4 much faster.
        arcpy.analysis.PairwiseDissolve(inter, out_fc, ["LandCover", "HSG", "C", "CN"])
        common.add_to_map(out_fc)

        if not_found:
            arcpy.AddWarning("These LandCover/HSG pairs are missing from the lookup table "
                             "(C and CN left blank). Add them and re-run:")
            for (lcv, h), area in sorted(not_found.items()):
                arcpy.AddWarning("   LandCover {} / HSG {}  ({:,.0f} sq units)".format(lcv, h, area))
        arcpy.AddMessage("Runoff surface written to {}".format(out_fc))
