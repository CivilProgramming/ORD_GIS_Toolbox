# -*- coding: utf-8 -*-
"""
BUTTON 4 - RUNOFF PARAMETERS (Area, weighted C / CN, flow length, slope, Tc)
============================================================================

WHAT IT DOES
    Adds to each catchment from Button 3 the numbers ORD's Rational Method
    needs:
        C_wtd    area-weighted runoff coefficient   (from Button 2 surface)
        CN_wtd   area-weighted curve number          (for NRCS/TR-55 work)
        L_ft     longest flow path inside the catchment, in feet
        Slope    average slope along that path, ft/ft
        Tc_min   time of concentration, minutes
        TcMethod which equation was used

WHY ADD THIS BUTTON
    * These are the hand-calculation inputs that usually live in a
      spreadsheet next to ORD.  Computing them from the map makes them
      consistent, repeatable and easy to check.
    * WEIGHTED C: a catchment that is 40% pavement (C ~0.9) and 60% lawn
      (C ~0.25) is neither; ORD needs one number, so we average by area:
            C_wtd = sum(C_i * A_i) / sum(A_i)
    * LONGEST FLOW PATH: Tc is governed by the hydraulically most distant
      point.  Each catchment is processed ON ITS OWN (flow direction masked to
      that catchment) so a downstream catchment's length does not include
      upstream catchments.  ORD's network adds the pipe travel time itself.
    * TWO Tc METHODS, because agencies differ:
        TR-55 segmented: sheet flow (first <= 100 ft) + shallow concentrated
                         flow (rest), from NRCS TR-55 Chapter 3.
        Kirpich:         one equation from length and slope; quick, common in
                         small-watershed and DOT practice.
      A MINIMUM Tc (often 5 or 10 min) is applied because IDF curves and the
      Rational Method are not intended for shorter durations.

    EQUATIONS (US units)
        Sheet flow     Tt(hr) = 0.007 (n L)^0.8 / (P2^0.5 * S^0.4)
                         n = Manning's n for sheet flow, L in ft (<= 100),
                         P2 = 2-yr 24-hr rainfall (in), S = slope (ft/ft)
        Shallow conc.  V(ft/s) = 16.1345 S^0.5 (unpaved) or 20.3282 S^0.5 (paved)
                         Tt(hr) = L / (3600 V)
        Kirpich        Tc(min) = 0.0078 L^0.77 S^-0.385   (L in ft)

    SLOPE SIMPLIFICATION: slope = (highest - lowest elevation) / longest flow
    length.  This is a screening-level estimate; note it in your report or
    replace it with a profile along the actual flow path.

    NOTE: this button WRITES FIELDS INTO the Catchments layer instead of
    making a copy.  One feature class then carries everything to ORD
    (Button 5) with no extra joins.

LICENSES
    Spatial Analyst.
"""

import os

import arcpy

from . import common


class RunoffParameters(object):
    def __init__(self):
        self.label = "04 Runoff Parameters (C, Tc)"
        self.description = "Weighted C/CN, longest flow path, slope and time of concentration per catchment."
        self.category = "1 - Prepare hydrology (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        catch = arcpy.Parameter(displayName="Catchments (from Button 3)", name="catch",
                                datatype="GPFeatureLayer", parameterType="Required",
                                direction="Input")
        catch.filter.list = ["Polygon"]

        runoff = arcpy.Parameter(displayName="Runoff surface (from Button 2)", name="runoff",
                                 datatype="GPFeatureLayer", parameterType="Required",
                                 direction="Input")

        fdir = arcpy.Parameter(displayName="Flow direction raster (FlowDir from Button 3)",
                               name="fdir", datatype="GPRasterLayer",
                               parameterType="Required", direction="Input")

        dem = arcpy.Parameter(displayName="DEM (Z in same units as XY)", name="dem",
                              datatype="GPRasterLayer", parameterType="Required", direction="Input")

        method = arcpy.Parameter(displayName="Tc method", name="method", datatype="GPString",
                                 parameterType="Required", direction="Input")
        method.filter.type = "ValueList"
        method.filter.list = ["TR-55 segmented (sheet + shallow)", "Kirpich"]
        method.value = method.filter.list[0]

        p2 = arcpy.Parameter(displayName="2-yr 24-hr rainfall P2 (in) - TR-55 only", name="p2",
                             datatype="GPDouble", parameterType="Optional", direction="Input")
        p2.value = 3.5   # placeholder; read the real value from NOAA Atlas 14 for your site

        n_sheet = arcpy.Parameter(displayName="Sheet flow Manning's n - TR-55 only", name="n_sheet",
                                  datatype="GPDouble", parameterType="Optional", direction="Input")
        n_sheet.value = 0.15   # short grass (TR-55 Table 3-1); 0.011 for smooth pavement

        max_sheet = arcpy.Parameter(displayName="Max sheet flow length (ft)", name="max_sheet",
                                    datatype="GPDouble", parameterType="Optional", direction="Input")
        max_sheet.value = 100.0

        surface = arcpy.Parameter(displayName="Shallow concentrated flow surface", name="surface",
                                  datatype="GPString", parameterType="Optional", direction="Input")
        surface.filter.type = "ValueList"
        surface.filter.list = ["Paved", "Unpaved"]
        surface.value = "Paved"

        min_tc = arcpy.Parameter(displayName="Minimum Tc (min)", name="min_tc", datatype="GPDouble",
                                 parameterType="Required", direction="Input")
        min_tc.value = 5.0

        min_slope = arcpy.Parameter(displayName="Minimum slope (ft/ft) to avoid divide-by-zero",
                                    name="min_slope", datatype="GPDouble",
                                    parameterType="Required", direction="Input")
        min_slope.value = 0.005

        return [catch, runoff, fdir, dem, method, p2, n_sheet, max_sheet, surface, min_tc, min_slope]

    # ------------------------------------------------------------ Tc formulas
    @staticmethod
    def tc_tr55(L_ft, S, P2, n, max_sheet, paved):
        Ls = min(L_ft, max_sheet)                    # sheet flow part
        Lc = max(L_ft - Ls, 0.0)                     # shallow concentrated part
        t_sheet = 0.007 * (n * Ls) ** 0.8 / (P2 ** 0.5 * S ** 0.4)          # hours
        v = (20.3282 if paved else 16.1345) * S ** 0.5                     # ft/s
        t_shallow = Lc / (3600.0 * v) if v > 0 else 0.0                    # hours
        return 60.0 * (t_sheet + t_shallow)

    @staticmethod
    def tc_kirpich(L_ft, S):
        return 0.0078 * L_ft ** 0.77 * S ** -0.385

    # ----------------------------------------------------------------- execute
    def execute(self, parameters, messages):
        common.setup_env()
        common.require_extension("Spatial")
        prm = common.p(parameters)
        catch = common.catalog_path(prm["catch"].value)
        runoff = common.catalog_path(prm["runoff"].value)
        fdir = common.catalog_path(prm["fdir"].value)
        dem = common.catalog_path(prm["dem"].value)
        sr = common.require_projected(catch)
        ft = common.feet_per_unit(sr)
        arcpy.env.snapRaster = dem
        arcpy.env.cellSize = dem

        # ---- Step 1: area-weighted C and CN --------------------------------
        inter = os.path.join(arcpy.env.scratchGDB, "catch_runoff")
        arcpy.analysis.PairwiseIntersect([catch, runoff], inter)
        sums = {}   # InletID -> [area, sum C*A, area with C, sum CN*A, area with CN]
        with arcpy.da.SearchCursor(inter, [common.ID_FIELD, "C", "CN", "SHAPE@AREA"]) as cur:
            for iid, c, cn, a in cur:
                s = sums.setdefault(common.norm_id(iid), [0.0, 0.0, 0.0, 0.0, 0.0])
                s[0] += a
                if c is not None:
                    s[1] += c * a
                    s[2] += a
                if cn is not None:
                    s[3] += cn * a
                    s[4] += a

        # ---- Step 2: per-catchment flow length and slope -------------------
        method = prm["method"].valueAsText
        P2 = float(prm["p2"].value or 3.5)
        n = float(prm["n_sheet"].value or 0.15)
        max_sheet = float(prm["max_sheet"].value or 100.0)
        paved = (prm["surface"].valueAsText or "Paved") == "Paved"
        min_tc = float(prm["min_tc"].value)
        min_slope = float(prm["min_slope"].value)

        for name, ftype, length in (("C_wtd", "DOUBLE", None), ("CN_wtd", "DOUBLE", None),
                                    ("L_ft", "DOUBLE", None), ("Slope", "DOUBLE", None),
                                    ("Tc_min", "DOUBLE", None), ("TcMethod", "TEXT", 20)):
            common.add_field_if_missing(catch, name, ftype, length)

        oid = arcpy.Describe(catch).OIDFieldName
        lyr = "one_catchment"
        count = int(arcpy.management.GetCount(catch)[0])
        arcpy.SetProgressor("step", "Computing flow paths...", 0, count, 1)

        with arcpy.da.UpdateCursor(catch, [oid, common.ID_FIELD, "SHAPE@AREA", "C_wtd", "CN_wtd",
                                           "L_ft", "Slope", "Tc_min", "TcMethod"]) as cur:
            for row in cur:
                iid = common.norm_id(row[1])
                arcpy.SetProgressorLabel("Catchment {}".format(iid))

                # Weighted C / CN.  Warn if the runoff surface does not cover
                # most of the catchment: the average would be based on part of it.
                s = sums.get(iid)
                if s and s[2] > 0:
                    row[3] = round(s[1] / s[2], 3)
                if s and s[4] > 0:
                    row[4] = round(s[3] / s[4], 1)
                if not s or s[2] < 0.95 * row[2]:
                    arcpy.AddWarning("{}: runoff surface covers less than 95% of the catchment."
                                     .format(iid))

                # Mask flow direction to THIS catchment, then measure downstream
                # length: each cell's distance to the catchment outlet.  The
                # largest value is the longest flow path.
                arcpy.management.MakeFeatureLayer(
                    catch, lyr, "{} = {}".format(arcpy.AddFieldDelimiters(catch, oid), row[0]))
                fd_c = arcpy.sa.ExtractByMask(fdir, lyr)
                flen = arcpy.sa.FlowLength(fd_c, "DOWNSTREAM")
                dem_c = arcpy.sa.ExtractByMask(dem, lyr)
                L = common.raster_stat(flen, "MAXIMUM") or 0.0
                zmax = common.raster_stat(dem_c, "MAXIMUM")
                zmin = common.raster_stat(dem_c, "MINIMUM")
                arcpy.management.Delete(lyr)

                L_ft = L * ft
                slope = ((zmax - zmin) / L) if (L > 0 and zmax is not None) else min_slope
                slope = max(slope, min_slope)

                if L_ft <= 0:
                    tc = min_tc
                elif method.startswith("Kirpich"):
                    tc = self.tc_kirpich(L_ft, slope)
                else:
                    tc = self.tc_tr55(L_ft, slope, P2, n, max_sheet, paved)

                row[5] = round(L_ft, 1)
                row[6] = round(slope, 4)
                row[7] = round(max(tc, min_tc), 1)
                row[8] = "Kirpich" if method.startswith("Kirpich") else "TR-55"
                cur.updateRow(row)
                arcpy.SetProgressorPosition()

        arcpy.ResetProgressor()
        arcpy.AddMessage("C_wtd, CN_wtd, L_ft, Slope and Tc_min written to {}".format(catch))
        arcpy.AddMessage("Next: Button 5 (Send to ORD).")
