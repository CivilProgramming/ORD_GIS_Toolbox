# -*- coding: utf-8 -*-
"""
nlcd.py - download NLCD land cover for a project area from the MRLC web service.

Used by Button 1 (Get Site Data) when "Download land cover (NLCD)" is checked.

WHY THIS FILE EXISTS
--------------------
Getting NLCD by hand means opening the MRLC Viewer, drawing a box, downloading,
unzipping, then clipping and projecting the .tif.  MRLC (the USGS-led consortium
that publishes NLCD) also serves NLCD through a GeoServer Web Map Service (WMS).
When asked for "image/geotiff", that service returns the actual land cover
CODES (11, 21, 41, 82 ...), not just a colored picture.  This module:

    1. asks MRLC which NLCD layers it currently offers (GetCapabilities),
    2. picks the newest land cover year (or the year you asked for),
    3. requests a GeoTIFF covering the project study area at NLCD's native
       30 m cell size, in NLCD's own projection (EPSG:5070, CONUS Albers),
    4. CHECKS that the cells hold valid NLCD class codes (a styled color image
       would be useless for the C/CN lookup), and
    5. returns the .tif path; Button 1 then clips and projects it like any
       other land cover raster (nearest-neighbor, so codes are never blended).

WHY LOOK UP LAYER NAMES INSTEAD OF HARD-CODING ONE
    MRLC renames and adds layers with each release (e.g. NLCD_2021_Land_Cover_L48).
    Reading the service's own list each time keeps the button working after
    new releases without a code change.

LIMITS
    * Needs internet access to www.mrlc.gov.  If blocked, uncheck the box and
      use a downloaded NLCD .tif instead.
    * Lower 48 states only (the "L48" layers).
    * MRLC limits one request to roughly 8 million cells (about a 85 km square).
      Road corridors are far smaller; very large areas are stopped with a message.
    * NLCD is 30 m.  For roadway design, digitized pavement/roof/lawn polygons are
      more accurate; NLCD is the quick starting point.
"""

import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import arcpy

# WMS endpoints to try, in order.  "mrlc_download" serves raw class values.
WMS_ENDPOINTS = [
    "https://www.mrlc.gov/geoserver/mrlc_download/wms",
    "https://www.mrlc.gov/geoserver/ows",
]
NLCD_SR = 5070          # NAD83 / CONUS Albers - NLCD's native projection
CELL = 30.0             # NLCD cell size (meters)
MAX_CELLS = 8_000_000   # MRLC per-request limit (approximate)

# Valid NLCD land cover class codes (plus 0/250 = no data).
NLCD_CODES = {11, 12, 21, 22, 23, 24, 31, 41, 42, 43, 51, 52, 71, 72, 73, 74,
              81, 82, 90, 95}
NODATA_CODES = {0, 250, 255}

# Layer-name patterns, newest product family first.
LAYER_PATTERNS = [
    re.compile(r"NLCD_(\d{4})_Land_Cover_L48", re.I),
    re.compile(r"Annual_NLCD_LndCov_(\d{4})", re.I),
]


def _get(url, timeout=120):
    """HTTP GET returning (bytes, content-type), with readable errors."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as err:
        raise arcpy.ExecuteError("MRLC returned an error ({}): {}".format(
            err.code, err.read()[:300].decode("utf-8", "replace")))
    except urllib.error.URLError as err:
        raise arcpy.ExecuteError(
            "Could not reach the MRLC land cover service ({}). Check your internet/VPN, "
            "or uncheck 'Download land cover' and use a downloaded NLCD .tif.".format(err.reason))


def find_layer(year=None):
    """Return (endpoint, layer_name, year) for the best NLCD land cover layer.

    year=None picks the newest available.  If a year is given but not offered,
    the closest available year is used and a warning explains it.
    """
    for endpoint in WMS_ENDPOINTS:
        try:
            body, _ = _get(endpoint + "?service=WMS&version=1.1.1&request=GetCapabilities")
            root = ET.fromstring(body)
        except Exception:
            continue                                    # try the next endpoint
        names = [el.text for el in root.iter() if el.tag.split("}")[-1] == "Name" and el.text]
        for pattern in LAYER_PATTERNS:
            found = {}
            for n in names:
                m = pattern.search(n)
                if m:
                    found[int(m.group(1))] = n
            if not found:
                continue
            if year and int(year) in found:
                return endpoint, found[int(year)], int(year)
            if year:
                best = min(found, key=lambda y: abs(y - int(year)))
                arcpy.AddWarning("NLCD {} is not offered by MRLC; using {} instead.".format(year, best))
                return endpoint, found[best], best
            newest = max(found)
            return endpoint, found[newest], newest
    raise arcpy.ExecuteError("No NLCD land cover layer was found on the MRLC web service. "
                             "Download NLCD manually from mrlc.gov and use the Land cover input.")


def download_nlcd(study_area, out_folder, year=None):
    """Download NLCD for study_area; return the path of a GeoTIFF of class codes."""
    endpoint, layer, used_year = find_layer(year)
    arcpy.AddMessage("Using MRLC layer {} (NLCD {}).".format(layer, used_year))

    # ---- Step 1: request box in NLCD's own projection, snapped to 30 m -----
    albers = arcpy.SpatialReference(NLCD_SR)
    ext = arcpy.Describe(study_area).extent.polygon.projectAs(albers).extent
    pad = 2 * CELL                                       # small margin so clipping never runs short
    x0 = (int((ext.XMin - pad) // CELL)) * CELL
    y0 = (int((ext.YMin - pad) // CELL)) * CELL
    x1 = (int((ext.XMax + pad) // CELL) + 1) * CELL
    y1 = (int((ext.YMax + pad) // CELL) + 1) * CELL
    width, height = int(round((x1 - x0) / CELL)), int(round((y1 - y0) / CELL))
    if width * height > MAX_CELLS:
        raise arcpy.ExecuteError("The study area is too large for one NLCD request "
                                 "({:,} cells; limit about {:,}). Split the project or "
                                 "download NLCD manually.".format(width * height, MAX_CELLS))

    # ---- Step 2: GetMap as GeoTIFF = real class codes ------------------------
    params = {
        "service": "WMS", "version": "1.1.1", "request": "GetMap",
        "layers": layer, "styles": "", "srs": "EPSG:{}".format(NLCD_SR),
        "bbox": "{},{},{},{}".format(x0, y0, x1, y1),
        "width": width, "height": height, "format": "image/geotiff",
    }
    arcpy.AddMessage("Requesting NLCD land cover ({} x {} cells)...".format(width, height))
    body, ctype = _get(endpoint + "?" + urllib.parse.urlencode(params), timeout=300)
    if "xml" in ctype.lower() or body[:5] in (b"<?xml", b"<Serv"):
        raise arcpy.ExecuteError("MRLC returned a message instead of an image: " +
                                 body[:300].decode("utf-8", "replace"))

    os.makedirs(out_folder, exist_ok=True)
    tif = os.path.join(out_folder, "nlcd_{}_download.tif".format(used_year))
    with open(tif, "wb") as fh:
        fh.write(body)

    # Some servers omit the projection in the file; define it if missing.
    if arcpy.Describe(tif).spatialReference.name in ("Unknown", ""):
        arcpy.management.DefineProjection(tif, albers)

    # ---- Step 3: make sure these are land cover CODES, not colors -----------
    _check_codes(tif)
    return tif


def _check_codes(tif):
    """Stop if the download is a color picture instead of NLCD class codes."""
    desc = arcpy.Describe(tif)
    if getattr(desc, "bandCount", 1) != 1:
        raise arcpy.ExecuteError("MRLC returned a {}-band color image instead of land cover codes. "
                                 "Download NLCD manually from mrlc.gov.".format(desc.bandCount))
    import numpy
    values = set(numpy.unique(arcpy.RasterToNumPyArray(tif)).tolist())
    bad = values - NLCD_CODES - NODATA_CODES
    if not (values & NLCD_CODES) or len(bad) > 3:
        raise arcpy.ExecuteError("The downloaded raster does not contain NLCD class codes "
                                 "(found values like {}). Download NLCD manually from mrlc.gov."
                                 .format(sorted(values)[:10]))
    arcpy.AddMessage("NLCD classes in the area: {}".format(sorted(values & NLCD_CODES)))
