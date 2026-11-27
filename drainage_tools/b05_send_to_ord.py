# -*- coding: utf-8 -*-
"""
BUTTON 5 - SEND TO ORD
======================

WHAT IT DOES
    Packages the GIS hydrology so OpenRoads Designer can use it:
        <prefix>_Catchments.shp / .gdb   catchment polygons in the ORD coordinate system
        <prefix>_Inlets.shp / .gdb       inlet points (optional)
        <prefix>_Catchment_Table.csv     InletID, Area_ac, C, CN, Tc, L, Slope, X, Y
        <prefix>_IDF.csv                 rainfall intensity table from Atlas 14 grids (optional)
        <prefix>_READ_ME_FOR_ORD.txt     coordinate system, units and import steps

WHY ADD THIS BUTTON
    * ORD reads shapefiles (reference into a DGN) and, from the 2025 release,
      Esri file geodatabases.  This button writes both, so it works with
      whatever ORD version your lab has.
    * PROJECTING HERE, not in ORD, avoids the most common hand-off failure:
      shapes landing miles away because of a feet/meters or state plane zone
      mismatch.
    * FIELD NAMES ARE 10 CHARACTERS OR FEWER (InletID, Area_ac, C_wtd, Tc_min).
      Shapefiles truncate longer names, which would break the join back in GIS.
    * THE CSV IS THE SAFETY NET: depending on the ORD version, polygon
      attributes may not map straight into Drainage and Utilities catchment
      properties.  A table keyed by InletID can always be pasted into ORD's
      catchment FlexTable / properties.
    * IDF TABLE: ORD needs rainfall intensity versus duration for each return
      period.  This samples NOAA Atlas 14 grids at the project center so the
      designer is not reading values off a website by hand.

ATLAS 14 GRID UNITS
    NOAA's GIS grids store depth as an integer in thousandths of an inch
    (value 2345 = 2.345 in), hence the default multiplier 0.001.  CHECK the
    metadata that came with your download and change the multiplier if needed.
    Intensity (in/hr) = depth (in) / duration (hr).

LICENSES
    None (GetCellValue is a core tool).
"""

import os

import arcpy

from . import common

CATCH_FIELDS = [common.ID_FIELD, "Area_ac", "C_wtd", "CN_wtd", "Tc_min", "L_ft", "Slope"]


class SendToORD(object):
    def __init__(self):
        self.label = "05 Send to ORD"
        self.description = "Export catchments, inlets, a parameter table and an IDF table in ORD's coordinate system."
        self.category = "2 - Hand off to ORD"
        self.canRunInBackground = False

    def getParameterInfo(self):
        catch = arcpy.Parameter(displayName="Catchments (after Button 4)", name="catch",
                                datatype="GPFeatureLayer", parameterType="Required",
                                direction="Input")
        catch.filter.list = ["Polygon"]

        inlets = arcpy.Parameter(displayName="Inlet points (optional)", name="inlets",
                                 datatype="GPFeatureLayer", parameterType="Optional",
                                 direction="Input")
        inlets.filter.list = ["Point"]

        ord_sr = arcpy.Parameter(displayName="ORD project coordinate system", name="ord_sr",
                                 datatype="GPSpatialReference", parameterType="Required",
                                 direction="Input")

        folder = arcpy.Parameter(displayName="Output folder for ORD", name="folder",
                                 datatype="DEFolder", parameterType="Required", direction="Input")

        prefix = arcpy.Parameter(displayName="File name prefix (e.g., project number)",
                                 name="prefix", datatype="GPString", parameterType="Required",
                                 direction="Input")
        prefix.value = "DRN"

        formats = arcpy.Parameter(displayName="Formats to write", name="formats",
                                  datatype="GPString", parameterType="Required", direction="Input",
                                  multiValue=True)
        formats.filter.type = "ValueList"
        formats.filter.list = ["Shapefile", "File Geodatabase"]
        formats.values = ["Shapefile", "File Geodatabase"]

        idf = arcpy.Parameter(displayName="Atlas 14 grids for IDF table (optional)", name="idf",
                              datatype="GPValueTable", parameterType="Optional", direction="Input")
        idf.columns = [["GPRasterLayer", "Rainfall grid"],
                       ["GPLong", "Return period (yr)"],
                       ["GPLong", "Duration (min)"]]

        mult = arcpy.Parameter(displayName="Grid value multiplier to get inches", name="mult",
                               datatype="GPDouble", parameterType="Optional", direction="Input")
        mult.value = 0.001

        return [catch, inlets, ord_sr, folder, prefix, formats, idf, mult]

    # ----------------------------------------------------------------- helpers
    @staticmethod
    def _export(src, ord_sr, folder, gdb_path, name, formats):
        """Project once to scratch, then copy to each requested format."""
        tmp = os.path.join(arcpy.env.scratchGDB, name)
        arcpy.management.Project(src, tmp, ord_sr)
        written = []
        if "Shapefile" in formats:
            shp = os.path.join(folder, name + ".shp")
            arcpy.conversion.ExportFeatures(tmp, shp)
            written.append(shp)
        if "File Geodatabase" in formats:
            out = os.path.join(gdb_path, name)
            arcpy.conversion.ExportFeatures(tmp, out)
            written.append(out)
        return tmp, written

    # ----------------------------------------------------------------- execute
    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)
        catch = common.catalog_path(prm["catch"].value)
        ord_sr = prm["ord_sr"].value
        folder = prm["folder"].valueAsText
        prefix = arcpy.ValidateTableName(prm["prefix"].valueAsText)
        formats = prm["formats"].values or ["Shapefile"]

        missing = [f for f in CATCH_FIELDS if f not in common.field_names(catch)]
        if missing:
            raise arcpy.ExecuteError("Catchments are missing {}. Run Button 4 first.".format(missing))

        gdb_path = os.path.join(folder, prefix + "_ToORD.gdb")
        if "File Geodatabase" in formats and not arcpy.Exists(gdb_path):
            arcpy.management.CreateFileGDB(folder, prefix + "_ToORD.gdb")

        # ---- Step 1: geometry ----------------------------------------------
        proj_catch, written = self._export(catch, ord_sr, folder, gdb_path,
                                           prefix + "_Catchments", formats)
        if prm["inlets"].value:
            _, w2 = self._export(prm["inlets"].valueAsText, ord_sr, folder, gdb_path,
                                 prefix + "_Inlets", formats)
            written += w2
        for w in written:
            arcpy.AddMessage("Wrote {}".format(w))

        # ---- Step 2: parameter table ---------------------------------------
        # X/Y of each catchment centroid (in ORD coordinates) is included so a
        # designer can find the catchment in ORD by coordinates if needed.
        rows = []
        with arcpy.da.SearchCursor(proj_catch, CATCH_FIELDS + ["SHAPE@TRUECENTROID"]) as cur:
            for r in cur:
                x, y = r[-1]
                rows.append(list(r[:-1]) + [round(x, 3), round(y, 3)])
        rows.sort(key=lambda r: str(r[0]))
        table_csv = os.path.join(folder, prefix + "_Catchment_Table.csv")
        common.write_csv(table_csv, CATCH_FIELDS + ["X", "Y"], rows)
        arcpy.AddMessage("Wrote {}".format(table_csv))

        # ---- Step 3: IDF table from Atlas 14 grids -------------------------
        idf_rows = []
        if prm["idf"].value:
            mult = float(prm["mult"].value or 0.001)
            ext = arcpy.Describe(proj_catch).extent
            center = arcpy.PointGeometry(
                arcpy.Point((ext.XMin + ext.XMax) / 2.0, (ext.YMin + ext.YMax) / 2.0), ord_sr)
            for raster, rp, dur in prm["idf"].values:
                rpath = common.catalog_path(raster)
                # Sample in the raster's own coordinate system: Atlas 14 grids
                # are geographic (lat/long), the project is in state plane.
                pt = center.projectAs(arcpy.Describe(rpath).spatialReference)
                val = arcpy.management.GetCellValue(
                    rpath, "{} {}".format(pt.firstPoint.X, pt.firstPoint.Y)).getOutput(0)
                depth = common.to_float(str(val).replace(",", "."))
                if depth is None:
                    arcpy.AddWarning("No value in {} at the project center.".format(rpath))
                    continue
                depth *= mult
                intensity = depth / (float(dur) / 60.0)
                idf_rows.append([int(rp), int(dur), round(depth, 3), round(intensity, 3)])
            idf_rows.sort()
            idf_csv = os.path.join(folder, prefix + "_IDF.csv")
            common.write_csv(idf_csv, ["ReturnPeriod_yr", "Duration_min", "Depth_in",
                                       "Intensity_inhr"], idf_rows)
            arcpy.AddMessage("Wrote {} (also used by Button 10 for capacity checks)".format(idf_csv))

        # ---- Step 4: notes for the ORD user --------------------------------
        notes = os.path.join(folder, prefix + "_READ_ME_FOR_ORD.txt")
        with open(notes, "w", encoding="utf-8") as fh:
            fh.write("Drainage hand-off from ArcGIS to OpenRoads Designer\n")
            fh.write("Coordinate system: {} (WKID {})\n".format(ord_sr.name, ord_sr.factoryCode))
            fh.write("Linear unit: {}\n".format(ord_sr.linearUnitName))
            fh.write("Catchments: {}\n".format(len(rows)))
            fh.write("\nORD steps:\n")
            fh.write(" 1. Open the drainage DGN (Drainage and Utilities workflow).\n")
            fh.write(" 2. Reference the _Catchments shapefile, or import the .gdb (ORD 2025+).\n")
            fh.write(" 3. Use Extract Utilities From Graphics to create catchments; save the filter.\n")
            fh.write(" 4. Connect each catchment to the inlet with the same label as InletID.\n")
            fh.write(" 5. Enter or paste C_wtd and Tc_min from _Catchment_Table.csv if they did not map.\n")
            fh.write(" 6. Enter the IDF values from _IDF.csv in the storm data / rainfall setup.\n")
        arcpy.AddMessage("Wrote {}".format(notes))
