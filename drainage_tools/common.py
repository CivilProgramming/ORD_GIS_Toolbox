# -*- coding: utf-8 -*-
"""
common.py - shared helpers used by every button in the ORD <-> ArcGIS Drainage toolbox.

WHY THIS FILE EXISTS
--------------------
Several buttons need the same small jobs: checking licenses, converting units,
reading the C / CN lookup table, writing CSV files, adding results to the map.
Putting them in ONE place means:
  * a fix made here is fixed for every button,
  * each button file stays focused on its own drainage task,
  * students/graders can read the drainage logic without wading through plumbing.

THE ONE RULE THAT MAKES THE WHOLE TOOLBAR WORK
----------------------------------------------
Every inlet / catchment is tied together by a single text ID stored in the
field named by ID_FIELD ("InletID").  The SAME value must be used as the
structure label in ORD Drainage and Utilities (for example "I-101").
Every hand-off (GIS -> ORD -> GIS) joins on that value, so if the IDs match,
nothing has to be matched by hand.
"""

import csv
import os

import arcpy

# ---------------------------------------------------------------------------
# Shared constants
# ---------------------------------------------------------------------------

# Field that links GIS catchments to ORD inlet structures.  Kept to 10
# characters or fewer so it survives a shapefile export unchanged.
ID_FIELD = "InletID"

# One foot in meters (international foot).  Used for unit conversions.
FOOT_IN_METERS = 0.3048


# ---------------------------------------------------------------------------
# Environment / licensing
# ---------------------------------------------------------------------------

def setup_env():
    """Settings every button wants.

    overwriteOutput = True  -> re-running a button replaces its old outputs,
                               which is what you want while iterating on a design.
    """
    arcpy.env.overwriteOutput = True


def require_extension(name):
    """Check out an extension or stop with a clear message.

    name: "Spatial" (Spatial Analyst) or "3D" (3D Analyst).
    Failing early with a readable message is far better than a cryptic
    error halfway through a long run.
    """
    if arcpy.CheckExtension(name) != "Available":
        raise arcpy.ExecuteError(
            "This button needs the {} extension, which is not available. "
            "Ask your lab administrator to enable it.".format(name))
    arcpy.CheckOutExtension(name)


def require_projected(dataset):
    """Return the spatial reference of a dataset, but only if it is projected.

    Areas (acres), flow lengths (feet) and slopes are meaningless in degrees,
    so every hydrology button refuses geographic (lat/long) data.
    """
    sr = arcpy.Describe(dataset).spatialReference
    if sr is None or sr.type != "Projected":
        raise arcpy.ExecuteError(
            "{} is not in a projected coordinate system. Project it to the same "
            "state plane / UTM system your ORD project uses first.".format(dataset))
    return sr


def feet_per_unit(sr):
    """How many feet are in one horizontal unit of this spatial reference.

    Used so the Tc equations (written in feet) work whether the project is in
    US survey feet, international feet or meters.
    """
    return sr.metersPerUnit / FOOT_IN_METERS


# ---------------------------------------------------------------------------
# Small data helpers
# ---------------------------------------------------------------------------

def p(parameters):
    """Turn the parameter list into a dict keyed by parameter name.

    Reason: params["dem"] is far easier to read (and harder to get wrong)
    than parameters[2] when a tool has ten inputs.
    """
    return {prm.name: prm for prm in parameters}


def norm_id(value):
    """Normalize an ID for joining: text, trimmed, upper case.

    ' i-101' in GIS and 'I-101' in ORD should still match.
    """
    if value is None:
        return ""
    return str(value).strip().upper()


def to_float(value):
    """float() that returns None instead of crashing on blanks or text."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def field_names(dataset):
    return [f.name for f in arcpy.ListFields(dataset)]


def add_field_if_missing(dataset, name, field_type, length=None):
    """Add a field only if it does not exist yet (lets buttons be re-run)."""
    if name not in field_names(dataset):
        if length:
            arcpy.management.AddField(dataset, name, field_type, field_length=length)
        else:
            arcpy.management.AddField(dataset, name, field_type)


def catalog_path(value):
    """Get a real path from a layer object, layer name or path string."""
    try:
        return arcpy.Describe(value).catalogPath
    except Exception:
        return str(value)


def add_to_map(path):
    """Add an output to the active map when running inside ArcGIS Pro.

    Wrapped in try/except because the same tool can be run from a
    standalone Python script, where there is no 'CURRENT' project.
    """
    try:
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        if aprx.activeMap is not None:
            aprx.activeMap.addDataFromPath(path)
    except Exception:
        pass


def raster_stat(raster, stat):
    """Read MINIMUM / MAXIMUM / MEAN from a raster, calculating stats if needed.

    Temporary rasters from Spatial Analyst often have no statistics yet,
    so the property would come back empty without this step.
    """
    try:
        arcpy.management.CalculateStatistics(raster)
    except Exception:
        pass
    value = arcpy.management.GetRasterProperties(raster, stat).getOutput(0)
    return to_float(str(value).replace(",", "."))


# ---------------------------------------------------------------------------
# CSV helpers
# ---------------------------------------------------------------------------

def read_lookup(csv_path):
    """Read the runoff lookup table (LandCover, HSG, C, CN).

    Returns {(landcover, hsg): (C, CN)}.  HSG may be '*' to mean
    "any soil group" (handy for pavement or roofs, where soil does not matter).
    Lines starting with '#' are comments, so the table can carry notes about
    where its values came from (cite your drainage manual!).
    """
    table = {}
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        rows = [line for line in fh if line.strip() and not line.lstrip().startswith("#")]
    for row in csv.DictReader(rows):
        lc = str(row.get("LandCover", "")).strip()
        hsg = str(row.get("HSG", "*")).strip().upper() or "*"
        table[(lc, hsg)] = (to_float(row.get("C")), to_float(row.get("CN")))
    return table


def lookup_runoff(table, landcover, hsg):
    """Find (C, CN) for a land cover / soil combination, falling back to '*'."""
    lc = str(landcover).strip()
    if lc.endswith(".0"):            # raster values sometimes arrive as '21.0'
        lc = lc[:-2]
    return table.get((lc, hsg)) or table.get((lc, "*"))


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)


def read_idf(csv_path):
    """Read the IDF table written by Button 5: {return_period: [(duration_min, intensity_inhr), ...]}."""
    idf = {}
    with open(csv_path, newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            rp = int(float(row["ReturnPeriod_yr"]))
            idf.setdefault(rp, []).append((float(row["Duration_min"]), float(row["Intensity_inhr"])))
    for rp in idf:
        idf[rp].sort()
    return idf


def intensity_at(idf_rows, tc_min):
    """Rainfall intensity for a given Tc, interpolated on a log-log scale.

    IDF curves are close to straight lines on log-log paper, so log-log
    interpolation is more accurate than straight-line interpolation.
    Values outside the table are clamped to the nearest end.
    """
    import math
    if not idf_rows:
        return None
    if tc_min <= idf_rows[0][0]:
        return idf_rows[0][1]
    if tc_min >= idf_rows[-1][0]:
        return idf_rows[-1][1]
    for (d1, i1), (d2, i2) in zip(idf_rows, idf_rows[1:]):
        if d1 <= tc_min <= d2:
            t = (math.log(tc_min) - math.log(d1)) / (math.log(d2) - math.log(d1))
            return math.exp(math.log(i1) + t * (math.log(i2) - math.log(i1)))
    return idf_rows[-1][1]


# ---------------------------------------------------------------------------
# XML helpers (for ORD LandXML files)
# ---------------------------------------------------------------------------

def xml_local(tag):
    """'{http://www.landxml.org/schema/LandXML-1.2}Struct' -> 'Struct'.

    LandXML files carry a namespace that changes with the schema version
    (1.0, 1.1, 1.2).  Comparing only the local name makes the reader work
    with all of them.
    """
    return tag.split("}", 1)[-1]


def xml_children(elem, name):
    return [c for c in elem if xml_local(c.tag) == name]


def xml_first(elem, name):
    for c in elem.iter():
        if xml_local(c.tag) == name:
            return c
    return None
