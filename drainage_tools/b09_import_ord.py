# -*- coding: utf-8 -*-
"""
BUTTON 9 - IMPORT FROM ORD  (two tools: 9a DGN graphics, 9b Drainage LandXML)
============================================================================

(Buttons 6-8 happen inside ORD with its built-in tools; see README.md.)

9a  IMPORT ORD DGN GRAPHICS
    Reads an ORD .dgn directly.  ArcGIS Pro reads MicroStation DGN V8 files
    (which includes ORD files) as read-only CAD feature datasets, split into
    Point / Polyline / Polygon / Annotation / MultiPatch.
    WHY: fastest way to see design linework (edge of pavement, ditches,
    drainage cells) in GIS with no export step in ORD.
    LIMIT: you get GEOMETRY and LEVEL names, not ORD's engineering properties
    (inverts, pipe sizes, C values).  For those, use 9b.

9b  IMPORT ORD DRAINAGE LANDXML
    Reads the LandXML written by ORD Drainage and Utilities
    (Home > Model Import/Export > Export Utilities > Drainage LandXML) and builds:
        ORD_Structures  points: StructID, StructType, RimElev, SumpElev, LowInvert
        ORD_Pipes       lines:  PipeID, FromStruct, ToStruct, Size, SizeUnits,
                                Material, InvertUp, InvertDn, Length_File, Slope
    WHY: this is the route that carries the ENGINEERING data back into GIS,
    so Button 10 can QA the design and Button 12 can publish it as assets.

HOW LandXML STORES A PIPE NETWORK (what the parser looks for)
    <PipeNetwork>
      <Structs>
        <Struct name="I-101" elevRim="..." elevSump="...">
          <Center>N E (Z)</Center>                 northing first, then easting
          <CircStruct .../> or <RectStruct .../>   structure shape
          <Invert elev="..." flowDir="out" refPipe="P-101"/>
      <Pipes>
        <Pipe name="P-101" refStart="I-101" refEnd="MH-1" length=".." slope="..">
          <CircPipe diameter=".." material=".."/>
    Exports vary a little between ORD versions: open your file in a text
    editor and adjust the tag names below if needed.
"""

import os
import xml.etree.ElementTree as ET

import arcpy

from . import common


# =============================================================================
# 9a - DGN graphics
# =============================================================================
class ImportDGNGraphics(object):
    def __init__(self):
        self.label = "09a Import ORD DGN Graphics"
        self.description = "Copy geometry from an ORD/MicroStation DGN into a geodatabase, filtered by level."
        self.category = "3 - Bring ORD results back (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        dgn = arcpy.Parameter(displayName="ORD design file (.dgn)", name="dgn",
                              datatype="DEFile", parameterType="Required", direction="Input")
        dgn.filter.list = ["dgn"]

        geom = arcpy.Parameter(displayName="Geometry type", name="geom", datatype="GPString",
                               parameterType="Required", direction="Input")
        geom.filter.type = "ValueList"
        geom.filter.list = ["Point", "Polyline", "Polygon", "Annotation", "MultiPatch"]
        geom.value = "Polyline"

        levels = arcpy.Parameter(displayName="Level names to keep (blank = all)", name="levels",
                                 datatype="GPString", parameterType="Optional", direction="Input",
                                 multiValue=True)

        sr = arcpy.Parameter(displayName="Coordinate system of the DGN (if not set in file)",
                             name="sr", datatype="GPSpatialReference",
                             parameterType="Optional", direction="Input")

        out_fc = arcpy.Parameter(displayName="Output feature class", name="out_fc",
                                 datatype="DEFeatureClass", parameterType="Required",
                                 direction="Output")
        return [dgn, geom, levels, sr, out_fc]

    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)
        dgn = prm["dgn"].valueAsText
        levels = prm["levels"].values or []
        out_fc = prm["out_fc"].valueAsText

        # A DGN with no coordinate system lands at 0,0 in GIS.  Define
        # Projection writes a small .prj file next to the DGN; the design is untouched.
        if prm["sr"].value and arcpy.Describe(dgn).spatialReference.name == "Unknown":
            arcpy.management.DefineProjection(dgn, prm["sr"].value)

        cad_fc = os.path.join(dgn, prm["geom"].valueAsText)
        if not arcpy.Exists(cad_fc):
            raise arcpy.ExecuteError("No {} features in {}".format(prm["geom"].valueAsText, dgn))

        lyr = "dgn_lyr"
        arcpy.management.MakeFeatureLayer(cad_fc, lyr)
        if levels:
            # DGN level names appear in 'Layer' or 'Level' depending on version.
            names = common.field_names(cad_fc)
            fld = "Layer" if "Layer" in names else "Level"
            vals = ",".join("'{}'".format(v.replace("'", "''")) for v in levels)
            arcpy.management.SelectLayerByAttribute(lyr, "NEW_SELECTION", "{} IN ({})".format(fld, vals))

        arcpy.management.CopyFeatures(lyr, out_fc)
        arcpy.management.Delete(lyr)
        common.add_to_map(out_fc)
        arcpy.AddMessage("Copied {} features to {}".format(arcpy.management.GetCount(out_fc)[0], out_fc))


# =============================================================================
# 9b - Drainage LandXML
# =============================================================================
class ImportDrainageLandXML(object):
    def __init__(self):
        self.label = "09b Import ORD Drainage LandXML"
        self.description = "Build structure points and pipe lines, with inverts and sizes, from ORD's Drainage LandXML."
        self.category = "3 - Bring ORD results back (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        xml = arcpy.Parameter(displayName="Drainage LandXML file (.xml)", name="xml",
                              datatype="DEFile", parameterType="Required", direction="Input")
        xml.filter.list = ["xml"]

        gdb = arcpy.Parameter(displayName="Output geodatabase", name="gdb", datatype="DEWorkspace",
                              parameterType="Required", direction="Input")
        gdb.filter.list = ["Local Database"]

        sr = arcpy.Parameter(displayName="ORD project coordinate system", name="sr",
                             datatype="GPSpatialReference", parameterType="Required",
                             direction="Input")

        prefix = arcpy.Parameter(displayName="Output name prefix", name="prefix", datatype="GPString",
                                 parameterType="Optional", direction="Input")
        prefix.value = "ORD"

        swap = arcpy.Parameter(displayName="Coordinates in file are Northing Easting (LandXML default)",
                               name="swap", datatype="GPBoolean", parameterType="Optional",
                               direction="Input")
        swap.value = True

        out_s = arcpy.Parameter(displayName="Structures", name="out_s", datatype="DEFeatureClass",
                                parameterType="Derived", direction="Output")
        out_p = arcpy.Parameter(displayName="Pipes", name="out_p", datatype="DEFeatureClass",
                                parameterType="Derived", direction="Output")
        return [xml, gdb, sr, prefix, swap, out_s, out_p]

    @staticmethod
    def _xyz(text, swap):
        """'N E Z' text -> (x, y, z).  LandXML lists northing (Y) before easting (X)."""
        parts = [common.to_float(v) for v in (text or "").split()]
        if len(parts) < 2 or parts[0] is None or parts[1] is None:
            return None
        a, b = parts[0], parts[1]
        z = parts[2] if len(parts) > 2 else None
        return (b, a, z) if swap else (a, b, z)

    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)
        xml_path = prm["xml"].valueAsText
        gdb = prm["gdb"].valueAsText
        sr = prm["sr"].value
        prefix = prm["prefix"].valueAsText or "ORD"
        swap = bool(prm["swap"].value)

        root = ET.parse(xml_path).getroot()

        # Pipe-size units are declared once in <Units>; record them so
        # Button 10 converts sizes correctly (inches vs. feet vs. mm).
        size_units = ""
        units = common.xml_first(root, "Units")
        if units is not None and len(units):
            size_units = units[0].get("diameterUnit", "")

        # ---- structures (and the invert of every pipe at each structure) ---
        structs = {}
        pipe_inv = {}   # (pipe name, struct name) -> invert elevation
        for s in root.iter():
            if common.xml_local(s.tag) != "Struct":
                continue
            name = s.get("name")
            center = common.xml_first(s, "Center")
            xyz = self._xyz(center.text if center is not None else None, swap)
            if not name or xyz is None:
                continue
            kind = next((k for k in ("CircStruct", "RectStruct", "InletStruct", "OutletStruct",
                                     "Connection") if common.xml_children(s, k)), "")
            inverts = []
            for inv in common.xml_children(s, "Invert"):
                elev = common.to_float(inv.get("elev"))
                if elev is None:
                    continue
                inverts.append(elev)
                if inv.get("refPipe"):
                    pipe_inv[(inv.get("refPipe"), name)] = elev
            structs[name] = dict(xyz=xyz, kind=kind, desc=s.get("desc", ""),
                                 rim=common.to_float(s.get("elevRim")),
                                 sump=common.to_float(s.get("elevSump")),
                                 low=min(inverts) if inverts else None)

        # ---- pipes ---------------------------------------------------------
        pipes = []
        for p_el in root.iter():
            if common.xml_local(p_el.tag) != "Pipe":
                continue
            name, start, end = p_el.get("name"), p_el.get("refStart"), p_el.get("refEnd")
            if start not in structs or end not in structs:
                arcpy.AddWarning("Pipe {} skipped: start/end structure not found.".format(name))
                continue
            shape, size, material = "", None, ""
            for k in ("CircPipe", "RectPipe", "EllipPipe", "EggPipe", "Channel"):
                g = common.xml_children(p_el, k)
                if g:
                    shape = k
                    size = common.to_float(g[0].get("diameter") or g[0].get("height")
                                           or g[0].get("hgt"))
                    material = g[0].get("material", "")
                    break
            inv_up = pipe_inv.get((name, start))
            inv_dn = pipe_inv.get((name, end))
            length = common.to_float(p_el.get("length"))
            slope = common.to_float(p_el.get("slope"))
            # If ORD did not write a slope, compute it from the inverts.
            if slope is None and inv_up is not None and inv_dn is not None and length:
                slope = (inv_up - inv_dn) / length
            pipes.append([name, start, end, p_el.get("desc", ""), shape, size, size_units,
                          material, inv_up, inv_dn, length, slope])

        arcpy.AddMessage("Found {} structures and {} pipes.".format(len(structs), len(pipes)))

        # ---- write structures ---------------------------------------------
        s_fc = arcpy.management.CreateFeatureclass(gdb, prefix + "_Structures", "POINT",
                                                   spatial_reference=sr, has_z="ENABLED")[0]
        s_fields = [("StructID", "TEXT"), ("StructType", "TEXT"), ("Descr", "TEXT"),
                    ("RimElev", "DOUBLE"), ("SumpElev", "DOUBLE"), ("LowInvert", "DOUBLE")]
        for f, t in s_fields:
            arcpy.management.AddField(s_fc, f, t)
        with arcpy.da.InsertCursor(s_fc, ["SHAPE@"] + [f for f, _ in s_fields]) as cur:
            for name, d in structs.items():
                x, y, z = d["xyz"]
                z = z if z is not None else (d["rim"] or 0.0)
                cur.insertRow([arcpy.PointGeometry(arcpy.Point(x, y, z), sr, True),
                               name, d["kind"], d["desc"], d["rim"], d["sump"], d["low"]])

        # ---- write pipes (straight line between structure centers) --------
        p_fc = arcpy.management.CreateFeatureclass(gdb, prefix + "_Pipes", "POLYLINE",
                                                   spatial_reference=sr)[0]
        p_fields = [("PipeID", "TEXT"), ("FromStruct", "TEXT"), ("ToStruct", "TEXT"),
                    ("Descr", "TEXT"), ("ShapeType", "TEXT"), ("Size", "DOUBLE"),
                    ("SizeUnits", "TEXT"), ("Material", "TEXT"), ("InvertUp", "DOUBLE"),
                    ("InvertDn", "DOUBLE"), ("Length_File", "DOUBLE"), ("Slope", "DOUBLE")]
        for f, t in p_fields:
            arcpy.management.AddField(p_fc, f, t)
        with arcpy.da.InsertCursor(p_fc, ["SHAPE@"] + [f for f, _ in p_fields]) as cur:
            for row in pipes:
                a, b = structs[row[1]]["xyz"], structs[row[2]]["xyz"]
                line = arcpy.Polyline(arcpy.Array([arcpy.Point(a[0], a[1]),
                                                   arcpy.Point(b[0], b[1])]), sr)
                cur.insertRow([line] + row)

        prm["out_s"].value = s_fc
        prm["out_p"].value = p_fc
        common.add_to_map(p_fc)
        common.add_to_map(s_fc)
        arcpy.AddMessage("Next: Button 10 (QA / Compare).")
