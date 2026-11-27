# -*- coding: utf-8 -*-
"""
BUTTON 10 - QA / COMPARE  (GIS hydrology vs. ORD design)
=======================================================

WHAT IT DOES
    Joins GIS catchments (Buttons 3-4) to the ORD network (Button 9b) on
    InletID = StructID and runs these checks:
      A. ID checks     duplicates; catchments with no ORD structure; ORD inlets
                       with no catchment.
      B. Pipe checks   missing size; adverse slope (water would run uphill);
                       slope flatter than the minimum.
      C. Capacity      screening Rational Method check: flow arriving at each
                       pipe vs. its Manning full-flow capacity.
      D. ORD vs GIS    if you export ORD's catchment table, compares area, C
                       and Tc and flags differences larger than a tolerance.
    Outputs:
        QA_Issues   points (at the structure or pipe midpoint), one row per issue,
                    with Severity, Check, FeatureID and Detail
        QA_Pipes    copy of the ORD pipes with CA_sum, Tc_used, i_inhr,
                    Q_design, Q_full and Ratio
        QA_Summary.csv next to the geodatabase

WHY ADD THIS BUTTON
    * The point of linking ORD and GIS is that each can CHECK the other.
      This button closes the loop: design in ORD, verify in GIS, fix in ORD.
    * ID checks come first because every other check depends on the join.
    * Capacity is an INDEPENDENT screening check, not a replacement for ORD's
      hydraulics.  It sums C*A of everything upstream of each pipe, uses the
      LONGEST upstream inlet Tc (ignoring pipe travel time, which is
      conservative) and compares Q = C i A against full-flow capacity:
            Q_full = (1.486 / n) * A * R^(2/3) * S^(1/2)      (US units, circular pipe)
      Ratio > 1.0 means "look at this pipe in ORD", not "this design fails".
    * Results are POINTS ON A MAP so a reviewer can click straight to the
      problem, instead of scanning a spreadsheet.

LICENSES
    None.
"""

import math
import os

import arcpy

from . import common

SIZE_TO_FEET = {"inch": 1 / 12.0, "inches": 1 / 12.0, "in": 1 / 12.0,
                "foot": 1.0, "feet": 1.0, "ft": 1.0, "ussurveyfoot": 1.0,
                "millimeter": 0.0032808, "mm": 0.0032808,
                "meter": 3.28084, "m": 3.28084}


class QACompare(object):
    def __init__(self):
        self.label = "10 QA / Compare GIS and ORD"
        self.description = "Check IDs, pipe slopes and screening capacity; compare ORD and GIS catchment values."
        self.category = "3 - Bring ORD results back (ArcGIS)"
        self.canRunInBackground = False

    def getParameterInfo(self):
        catch = arcpy.Parameter(displayName="GIS catchments (Button 4)", name="catch",
                                datatype="GPFeatureLayer", parameterType="Required", direction="Input")
        structs = arcpy.Parameter(displayName="ORD structures (Button 9b)", name="structs",
                                  datatype="GPFeatureLayer", parameterType="Required", direction="Input")
        pipes = arcpy.Parameter(displayName="ORD pipes (Button 9b)", name="pipes",
                                datatype="GPFeatureLayer", parameterType="Required", direction="Input")

        inlet_prefix = arcpy.Parameter(
            displayName="Prefix that marks inlet structures (e.g., I-). Blank = skip that check",
            name="inlet_prefix", datatype="GPString", parameterType="Optional", direction="Input")
        inlet_prefix.value = "I-"

        min_slope = arcpy.Parameter(displayName="Minimum pipe slope (ft/ft)", name="min_slope",
                                    datatype="GPDouble", parameterType="Required", direction="Input")
        min_slope.value = 0.005

        idf = arcpy.Parameter(displayName="IDF table (CSV from Button 5) - enables capacity check",
                              name="idf", datatype="DEFile", parameterType="Optional", direction="Input")
        idf.filter.list = ["csv"]

        rp = arcpy.Parameter(displayName="Design return period (yr)", name="rp", datatype="GPLong",
                             parameterType="Optional", direction="Input")
        rp.value = 10

        n = arcpy.Parameter(displayName="Pipe Manning's n", name="n", datatype="GPDouble",
                            parameterType="Optional", direction="Input")
        n.value = 0.013   # concrete pipe

        size_units = arcpy.Parameter(displayName="Pipe size units if not in data", name="size_units",
                                     datatype="GPString", parameterType="Optional", direction="Input")
        size_units.filter.type = "ValueList"
        size_units.filter.list = ["inches", "feet", "mm", "m"]
        size_units.value = "inches"

        ord_table = arcpy.Parameter(displayName="ORD catchment table (optional: Excel sheet or CSV)",
                                    name="ord_table", datatype="DETable", parameterType="Optional",
                                    direction="Input")
        ord_id = arcpy.Parameter(displayName="  ORD table: ID field", name="ord_id", datatype="Field",
                                 parameterType="Optional", direction="Input")
        ord_area = arcpy.Parameter(displayName="  ORD table: area (acres) field", name="ord_area",
                                   datatype="Field", parameterType="Optional", direction="Input")
        ord_c = arcpy.Parameter(displayName="  ORD table: runoff C field", name="ord_c",
                                datatype="Field", parameterType="Optional", direction="Input")
        ord_tc = arcpy.Parameter(displayName="  ORD table: Tc (min) field", name="ord_tc",
                                 datatype="Field", parameterType="Optional", direction="Input")
        for f in (ord_id, ord_area, ord_c, ord_tc):
            f.parameterDependencies = [ord_table.name]

        tol = arcpy.Parameter(displayName="Tolerance for ORD vs GIS differences (%)", name="tol",
                              datatype="GPDouble", parameterType="Optional", direction="Input")
        tol.value = 10.0

        gdb = arcpy.Parameter(displayName="Output geodatabase", name="gdb", datatype="DEWorkspace",
                              parameterType="Required", direction="Input")
        gdb.filter.list = ["Local Database"]

        return [catch, structs, pipes, inlet_prefix, min_slope, idf, rp, n, size_units,
                ord_table, ord_id, ord_area, ord_c, ord_tc, tol, gdb]

    # ----------------------------------------------------------------- execute
    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)
        catch = common.catalog_path(prm["catch"].value)
        structs_fc = common.catalog_path(prm["structs"].value)
        pipes_fc = common.catalog_path(prm["pipes"].value)
        gdb = prm["gdb"].valueAsText
        sr = arcpy.Describe(structs_fc).spatialReference
        issues = []   # [geometry, severity, check, id, detail]

        def issue(geom, sev, check, fid, detail):
            issues.append([geom, sev, check, fid, detail])
            log = arcpy.AddWarning if sev != "Info" else arcpy.AddMessage
            log("[{}] {} {}: {}".format(sev, check, fid, detail))

        # ---- load data -----------------------------------------------------
        # Catchment geometry is projected to the ORD system so issue points
        # line up with the structures.
        catchments, dup_c = {}, set()
        with arcpy.da.SearchCursor(catch, [common.ID_FIELD, "Area_ac", "C_wtd", "Tc_min",
                                           "SHAPE@"], spatial_reference=sr) as cur:
            for iid, area, c, tc, geom in cur:
                k = common.norm_id(iid)
                if k in catchments:
                    dup_c.add(k)
                catchments[k] = dict(area=area, c=c, tc=tc, pt=geom.labelPoint)

        structures, dup_s = {}, set()
        with arcpy.da.SearchCursor(structs_fc, ["StructID", "SHAPE@"]) as cur:
            for sid, geom in cur:
                k = common.norm_id(sid)
                if k in structures:
                    dup_s.add(k)
                structures[k] = geom.firstPoint

        pipes = []
        names = common.field_names(pipes_fc)
        want = ["PipeID", "FromStruct", "ToStruct", "ShapeType", "Size", "SizeUnits",
                "InvertUp", "InvertDn", "Length_File", "Slope", "SHAPE@"]
        with arcpy.da.SearchCursor(pipes_fc, [f for f in want if f in names or f == "SHAPE@"]) as cur:
            fields = cur.fields
            for row in cur:
                d = dict(zip(fields, row))
                pipes.append(d)

        def pt(x):
            return arcpy.PointGeometry(x, sr) if x is not None else None

        # ---- A. ID checks --------------------------------------------------
        for k in sorted(dup_c):
            issue(pt(catchments[k]["pt"]), "Error", "Duplicate catchment ID", k, "ID used more than once")
        for k in sorted(dup_s):
            issue(pt(structures[k]), "Error", "Duplicate structure ID", k, "ID used more than once")
        for k, c in sorted(catchments.items()):
            if k not in structures:
                issue(pt(c["pt"]), "Error", "No ORD structure", k,
                      "Catchment has no ORD structure with the same label")
        prefix = (prm["inlet_prefix"].valueAsText or "").strip().upper()
        if prefix:
            for k, xy in sorted(structures.items()):
                if k.startswith(prefix) and k not in catchments:
                    issue(pt(xy), "Warning", "No GIS catchment", k,
                          "ORD inlet has no GIS catchment (bypass/unused inlet?)")

        # ---- B. pipe checks ------------------------------------------------
        min_slope = float(prm["min_slope"].value)
        default_units = prm["size_units"].valueAsText or "inches"
        for d in pipes:
            mid = d["SHAPE@"].positionAlongLine(0.5, True)
            pid = d.get("PipeID")
            up, dn, L = d.get("InvertUp"), d.get("InvertDn"), d.get("Length_File")
            s = d.get("Slope")
            if s is None and up is not None and dn is not None and L:
                s = (up - dn) / L
            d["S"] = s
            if d.get("Size") in (None, 0):
                issue(mid, "Error", "Missing size", pid, "Pipe has no size")
            if (up is not None and dn is not None and up < dn) or (s is not None and s < 0):
                issue(mid, "Error", "Adverse slope", pid,
                      "Upstream invert {} below downstream invert {}".format(up, dn))
            elif s is not None and s < min_slope:
                issue(mid, "Warning", "Flat pipe", pid,
                      "Slope {:.4f} < minimum {:.4f}".format(s, min_slope))

        # ---- C. screening capacity -----------------------------------------
        cap_rows = {}
        if prm["idf"].value:
            idf = common.read_idf(prm["idf"].valueAsText)
            rp = int(prm["rp"].value or 10)
            if rp not in idf:
                raise arcpy.ExecuteError("Return period {} not in IDF table (has {})".format(rp, sorted(idf)))
            n = float(prm["n"].value or 0.013)

            # Build the network: which pipes flow INTO each structure.
            into = {}
            for d in pipes:
                into.setdefault(common.norm_id(d["ToStruct"]), []).append(common.norm_id(d["FromStruct"]))

            memo = {}

            def upstream(sid, path=()):
                """Return (sum C*A, max Tc) for everything draining to structure sid.

                Recursive walk up the network.  'path' guards against loops,
                which would mean an error in the ORD connectivity.
                """
                if sid in memo:
                    return memo[sid]
                if sid in path:
                    arcpy.AddWarning("Loop in network at {}".format(sid))
                    return (0.0, 0.0)
                c = catchments.get(sid)
                ca = (c["c"] or 0) * (c["area"] or 0) if c else 0.0
                tc = (c["tc"] or 0) if c else 0.0
                for up_id in into.get(sid, []):
                    u_ca, u_tc = upstream(up_id, path + (sid,))
                    ca += u_ca
                    tc = max(tc, u_tc)
                memo[sid] = (ca, tc)
                return memo[sid]

            for d in pipes:
                pid = d.get("PipeID")
                ca, tc = upstream(common.norm_id(d["FromStruct"]))
                tc_used = max(tc, 5.0)
                i = common.intensity_at(idf[rp], tc_used)
                q_design = ca * i                       # Q = C i A  (cfs, A in acres)

                q_full = None
                shape = (d.get("ShapeType") or "CircPipe")
                units = (d.get("SizeUnits") or default_units).lower()
                size = d.get("Size")
                if size and d.get("S") and d["S"] > 0 and shape.startswith("Circ"):
                    D = size * SIZE_TO_FEET.get(units, 1 / 12.0)
                    area = math.pi * D ** 2 / 4.0
                    R = D / 4.0                             # hydraulic radius, full circle
                    q_full = (1.486 / n) * area * R ** (2.0 / 3.0) * d["S"] ** 0.5
                ratio = (q_design / q_full) if q_full else None
                cap_rows[pid] = (ca, tc_used, i, q_design, q_full, ratio)
                if ratio is not None and ratio > 1.0:
                    issue(d["SHAPE@"].positionAlongLine(0.5, True), "Warning", "Over capacity", pid,
                          "Q {:.2f} cfs > full-flow {:.2f} cfs (ratio {:.2f}); check in ORD"
                          .format(q_design, q_full, ratio))

        # ---- D. ORD vs GIS catchment values --------------------------------
        if prm["ord_table"].value and prm["ord_id"].value:
            tol = float(prm["tol"].value or 10.0) / 100.0
            cols = [prm["ord_id"].valueAsText]
            labels = []
            for key, label in (("ord_area", "area"), ("ord_c", "C"), ("ord_tc", "Tc")):
                if prm[key].value:
                    cols.append(prm[key].valueAsText)
                    labels.append(label)
            gis_key = {"area": "area", "C": "c", "Tc": "tc"}
            with arcpy.da.SearchCursor(prm["ord_table"].valueAsText, cols) as cur:
                for row in cur:
                    k = common.norm_id(row[0])
                    c = catchments.get(k)
                    if not c:
                        continue
                    for label, val in zip(labels, row[1:]):
                        o, g = common.to_float(val), c[gis_key[label]]
                        if o is None or g in (None, 0):
                            continue
                        diff = (o - g) / g
                        if abs(diff) > tol:
                            issue(pt(c["pt"]), "Warning", "ORD vs GIS " + label, k,
                                  "ORD {:.3f} vs GIS {:.3f} ({:+.0%})".format(o, g, diff))

        # ---- write outputs -------------------------------------------------
        qa = arcpy.management.CreateFeatureclass(gdb, "QA_Issues", "POINT", spatial_reference=sr)[0]
        for f, t, ln in (("Severity", "TEXT", 10), ("CheckName", "TEXT", 40),
                         ("FeatureID", "TEXT", 50), ("Detail", "TEXT", 255)):
            arcpy.management.AddField(qa, f, t, field_length=ln)
        with arcpy.da.InsertCursor(qa, ["SHAPE@", "Severity", "CheckName", "FeatureID", "Detail"]) as cur:
            for row in issues:
                cur.insertRow(row)
        common.add_to_map(qa)

        if cap_rows:
            qp = os.path.join(gdb, "QA_Pipes")
            arcpy.management.CopyFeatures(pipes_fc, qp)
            flds = ["CA_sum", "Tc_used", "i_inhr", "Q_design", "Q_full", "Ratio"]
            for f in flds:
                common.add_field_if_missing(qp, f, "DOUBLE")
            with arcpy.da.UpdateCursor(qp, ["PipeID"] + flds) as cur:
                for row in cur:
                    vals = cap_rows.get(row[0])
                    if vals:
                        row[1:] = [round(v, 3) if v is not None else None for v in vals]
                        cur.updateRow(row)
            common.add_to_map(qp)

        summary = os.path.join(os.path.dirname(gdb), "QA_Summary.csv")
        common.write_csv(summary, ["Severity", "Check", "FeatureID", "Detail"], [r[1:] for r in issues])
        errors = sum(1 for r in issues if r[1] == "Error")
        warns = sum(1 for r in issues if r[1] == "Warning")
        arcpy.AddMessage("QA complete: {} errors, {} warnings. Summary: {}".format(errors, warns, summary))
