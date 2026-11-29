# -*- coding: utf-8 -*-
"""
ssurgo.py - download SSURGO soils (the data behind Web Soil Survey) for a project area.

Used by Button 1 (Get Site Data) when "Download soils from NRCS" is checked.

WHY THIS FILE EXISTS
--------------------
Getting soils by hand means: open Web Soil Survey, draw an area of interest,
pick the Hydrologic Soil Group rating, download, unzip, add to ArcGIS, clip,
project.  That takes 15-30 minutes per project and is easy to get wrong.

NRCS publishes the same SSURGO database through a free web service called
Soil Data Access (SDA).  It accepts SQL queries over HTTPS and returns soil map
unit polygons and their attributes.  This module:

    1. takes the project study area (from your boundary shapefile, buffered),
    2. sends its bounding box (in lat/long, WGS84) to SDA,
    3. gets back every soil map unit polygon that touches that box,
    4. gets each map unit's hydrologic soil group (HSG) from the muaggatt table,
    5. writes a "Soils" feature class, clipped to the study area and projected
       into the project's coordinate system, with an HSG field ready for Button 2.

WHAT COMES BACK (fields in the Soils feature class)
    MUKEY   map unit key (SSURGO's ID; links to every other SSURGO table)
    MUSYM   map unit symbol shown on soil maps (e.g. "CeB2")
    MUNAME  map unit name (e.g. "Cecil sandy loam, 2 to 6 percent slopes")
    HSG     hydrologic soil group, dominant condition (A, B, C, D, or dual like B/D)
    HSG_DESC plain-language runoff potential for that group (shown in pop-ups)

DISPLAY (add_styled_soils)
    When run inside ArcGIS Pro, the Soils layer is added to the map already
    colored by HSG (green = A, low runoff ... red = D, high runoff) and labeled
    with the map unit symbol and soil group, e.g. "CeB2 / HSG B".  Reviewers can
    read the soils at a glance without opening the attribute table.

LIMITS
    * Needs internet access to sdmdataaccess.sc.egov.usda.gov.  Company
      firewalls/proxies can block it; if so, use the manual Soils input instead.
    * SDA limits how much one request can return.  Corridor projects of a few
      thousand acres are fine; very large areas may time out - split them.
    * The query uses the study area's BOUNDING BOX, then clips locally.  A box is
      simpler for the web service than a detailed polygon and gives the same
      result after clipping.
"""

import json
import os
import urllib.error
import urllib.request

import arcpy

SDA_URL = "https://sdmdataaccess.sc.egov.usda.gov/Tabular/post.rest"

# NRCS hydrologic soil group meanings (National Engineering Handbook, Part 630, Ch. 7).
# Stored in HSG_DESC so anyone clicking a polygon sees what the letter means.
HSG_DESCRIPTIONS = {
    "A": "A - low runoff potential (high infiltration, sandy/gravelly)",
    "B": "B - moderately low runoff potential",
    "C": "C - moderately high runoff potential",
    "D": "D - high runoff potential (clay, high water table or shallow)",
}

# Display colors by soil group: green (soaks in) -> red (runs off).
HSG_COLORS = {
    "A": [56, 168, 0, 100],
    "B": [170, 255, 0, 100],
    "C": [255, 170, 0, 100],
    "D": [230, 0, 0, 100],
}
DUAL_COLOR = [197, 0, 255, 100]    # dual groups (A/D, B/D, C/D): runoff depends on drainage
BLANK_COLOR = [178, 178, 178, 100]  # no rating (water, pits, urban land)


def describe_hsg(hsg):
    """Plain-language description for an HSG value, including dual groups like 'B/D'."""
    h = (hsg or "").strip().upper()
    if not h:
        return "Not rated (often water, pits or urban land)"
    if "/" in h:
        first, second = h.split("/", 1)
        return "{} - {} if drained, {} if undrained".format(h, first, second)
    return HSG_DESCRIPTIONS.get(h, h)
WGS84 = 4326          # SDA stores soil polygons in WGS84 lat/long
MAX_BOX_ACRES = 50000  # beyond this, warn that SDA may time out


# ---------------------------------------------------------------------------
# Low-level: send one SQL query to Soil Data Access
# ---------------------------------------------------------------------------
def sda_query(sql, timeout=180):
    """Run a SQL query on NRCS Soil Data Access and return a list of dict rows.

    format "JSON+COLUMNNAME" makes the first row of the result the column names,
    so rows can be returned as {column: value} dictionaries.
    """
    body = json.dumps({"query": sql, "format": "JSON+COLUMNNAME"}).encode("utf-8")
    request = urllib.request.Request(SDA_URL, data=body,
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read().decode("utf-8")
    except urllib.error.HTTPError as err:
        # SDA puts the real reason (bad SQL, too much data) in the response body.
        detail = err.read().decode("utf-8", errors="replace")[:500]
        raise arcpy.ExecuteError("Soil Data Access returned an error ({}): {}".format(err.code, detail))
    except urllib.error.URLError as err:
        raise arcpy.ExecuteError(
            "Could not reach NRCS Soil Data Access ({}). Check your internet/VPN connection, "
            "or download soils from Web Soil Survey and use the Soils input instead.".format(err.reason))

    if not text.strip():
        return []
    table = json.loads(text).get("Table") or []
    if len(table) < 2:
        return []                      # only column names, or nothing: no rows
    columns = table[0]
    return [dict(zip(columns, row)) for row in table[1:]]


# ---------------------------------------------------------------------------
# High-level: build the Soils feature class for a study area
# ---------------------------------------------------------------------------
def download_soils(study_area, out_fc, project_sr):
    """Download SSURGO map units for study_area and write them to out_fc.

    study_area  polygon feature class (already buffered) in the project SR
    out_fc      output feature class path (e.g. <gdb>\\Soils)
    project_sr  arcpy.SpatialReference of the project (output is projected to it)
    Returns the number of soil polygons written.
    """
    wgs84 = arcpy.SpatialReference(WGS84)

    # ---- Step 1: study area bounding box in lat/long ------------------------
    ext = arcpy.Describe(study_area).extent
    box = ext.polygon.projectAs(wgs84).extent
    box_acres = ext.width * ext.height * (project_sr.metersPerUnit ** 2) / 4046.8564224
    if box_acres > MAX_BOX_ACRES:
        arcpy.AddWarning("The study area box is about {:,.0f} acres. Soil Data Access may time out "
                         "on very large areas; if it does, split the project.".format(box_acres))
    wkt_box = ("POLYGON(({x0} {y0}, {x1} {y0}, {x1} {y1}, {x0} {y1}, {x0} {y0}))"
               .format(x0=box.XMin, y0=box.YMin, x1=box.XMax, y1=box.YMax))

    # ---- Step 2: soil polygons that touch the box ---------------------------
    # mupolygon is SSURGO's spatial table; mupolygongeo holds the shape.
    # STAsText() returns each shape as WKT text that ArcGIS can read.
    arcpy.AddMessage("Requesting soil polygons from NRCS Soil Data Access...")
    polys = sda_query(
        "SELECT mukey, mupolygongeo.STAsText() AS wkt "
        "FROM mupolygon "
        "WHERE mupolygongeo.STIntersects(geometry::STGeomFromText('{}', {})) = 1"
        .format(wkt_box, WGS84))
    if not polys:
        raise arcpy.ExecuteError("Soil Data Access returned no soil polygons for this area. "
                                 "Check that the boundary is in the United States and has a "
                                 "correct coordinate system.")
    arcpy.AddMessage("Received {} soil polygons.".format(len(polys)))

    # ---- Step 3: map unit attributes, including hydrologic soil group -------
    # muaggatt.hydgrpdcd = hydrologic group, dominant condition - the same value
    # Web Soil Survey shows for its "Hydrologic Soil Group" rating.
    mukeys = sorted({str(p["mukey"]) for p in polys})
    attrs = {}
    for i in range(0, len(mukeys), 500):          # keep each IN (...) list a reasonable size
        chunk = ",".join("'{}'".format(k) for k in mukeys[i:i + 500])
        for row in sda_query(
                "SELECT mu.mukey, mu.musym, mu.muname, ma.hydgrpdcd "
                "FROM mapunit mu LEFT JOIN muaggatt ma ON ma.mukey = mu.mukey "
                "WHERE mu.mukey IN ({})".format(chunk)):
            attrs[str(row["mukey"])] = row
    arcpy.AddMessage("Received attributes for {} map units.".format(len(attrs)))

    # ---- Step 4: write polygons (in WGS84) to a scratch feature class -------
    tmp = os.path.join(arcpy.env.scratchGDB, "ssurgo_wgs84")
    if arcpy.Exists(tmp):
        arcpy.management.Delete(tmp)
    arcpy.management.CreateFeatureclass(os.path.dirname(tmp), os.path.basename(tmp),
                                        "POLYGON", spatial_reference=wgs84)
    for name, length in (("MUKEY", 30), ("MUSYM", 20), ("MUNAME", 175), ("HSG", 10),
                         ("HSG_DESC", 80)):
        arcpy.management.AddField(tmp, name, "TEXT", field_length=length)

    skipped = 0
    with arcpy.da.InsertCursor(tmp, ["SHAPE@", "MUKEY", "MUSYM", "MUNAME", "HSG",
                                     "HSG_DESC"]) as cur:
        for p in polys:
            try:
                geom = arcpy.FromWKT(p["wkt"], wgs84)
            except Exception:
                skipped += 1                       # a malformed shape should not stop the run
                continue
            a = attrs.get(str(p["mukey"]), {})
            hsg = a.get("hydgrpdcd") or ""
            cur.insertRow([geom, str(p["mukey"]), a.get("musym") or "",
                           (a.get("muname") or "")[:175], hsg, describe_hsg(hsg)[:80]])
    if skipped:
        arcpy.AddWarning("{} soil polygons could not be read and were skipped.".format(skipped))

    # ---- Step 5: clip to the study area and project to the project SR -------
    # outputCoordinateSystem makes the clip output land directly in the project SR.
    with arcpy.EnvManager(outputCoordinateSystem=project_sr):
        arcpy.analysis.PairwiseClip(tmp, study_area, out_fc)

    # Report soil groups found, so blanks are visible right away.
    counts = {}
    with arcpy.da.SearchCursor(out_fc, ["HSG"]) as cur:
        for (h,) in cur:
            counts[h or "(blank)"] = counts.get(h or "(blank)", 0) + 1
    arcpy.AddMessage("Hydrologic soil groups in study area: " +
                     ", ".join("{} ({})".format(k, v) for k, v in sorted(counts.items())))
    if "(blank)" in counts:
        arcpy.AddWarning("Some polygons have no HSG (often water, pits, or urban land). "
                         "Button 2 will use its 'blank soil group' setting for them.")
    return int(arcpy.management.GetCount(out_fc)[0])


# ---------------------------------------------------------------------------
# Display: color by soil group and label each polygon
# ---------------------------------------------------------------------------
def add_styled_soils(fc_path, label_field="MUSYM"):
    """Add the Soils layer to the active map, colored by HSG and labeled.

    Labels read e.g. "CeB2 / HSG B" (map unit symbol, then soil group).
    Set label_field="MUNAME" for full soil names instead of symbols.

    Every step is wrapped in try/except: styling is a convenience, so if a
    future ArcGIS Pro version changes the mapping API, the data is still
    created and added; it just appears with default symbology.
    """
    try:
        aprx = arcpy.mp.ArcGISProject("CURRENT")
        m = aprx.activeMap
    except Exception:
        return None                       # not running inside ArcGIS Pro
    if m is None:
        return None

    # Remove layers from an earlier run that point at the same data, so
    # re-running the tool doesn't stack duplicate Soils layers.
    target = os.path.normcase(os.path.abspath(fc_path))
    for old in m.listLayers():
        try:
            if old.isFeatureLayer and os.path.normcase(os.path.abspath(old.dataSource)) == target:
                m.removeLayer(old)
        except Exception:
            pass

    lyr = m.addDataFromPath(fc_path)
    try:
        lyr.name = "Soils (by hydrologic soil group)"
        lyr.transparency = 35             # basemap and roads stay visible underneath
    except Exception:
        pass

    # ---- colors: one class per HSG value ------------------------------------
    try:
        sym = lyr.symbology
        sym.updateRenderer("UniqueValueRenderer")
        sym.renderer.fields = ["HSG"]
        for group in sym.renderer.groups:
            for item in group.items:
                value = (item.values[0][0] if item.values and item.values[0] else "") or ""
                value = str(value).strip().upper()
                if not value or value == "<NULL>":
                    color = BLANK_COLOR
                elif "/" in value:
                    color = DUAL_COLOR
                else:
                    color = HSG_COLORS.get(value, BLANK_COLOR)
                item.symbol.color = {"RGB": color}
                item.label = describe_hsg(value)
        lyr.symbology = sym
    except Exception as ex:
        arcpy.AddWarning("Soils added, but automatic coloring failed ({}). "
                         "Use Symbology > Unique Values > HSG.".format(ex))

    # ---- labels: "symbol / HSG x" -------------------------------------------
    try:
        lc = lyr.listLabelClasses()[0]
        lc.expressionEngine = "Arcade"
        lc.expression = ("$feature.{} + TextFormatting.NewLine + "
                         "IIf(IsEmpty($feature.HSG), 'HSG n/a', 'HSG ' + $feature.HSG)").format(label_field)
        lyr.showLabels = True
    except Exception as ex:
        arcpy.AddWarning("Soils added, but automatic labels failed ({}). "
                         "Right-click the layer > Label.".format(ex))
    return lyr
