# -*- coding: utf-8 -*-
"""
ORD <-> ArcGIS Drainage Toolbox  (loader)
=========================================

This .pyt file is intentionally SHORT.  Each button lives in its own file in
the drainage_tools folder:

    drainage_tools/common.py                    shared helpers (IDs, units, CSV, XML)
    drainage_tools/ssurgo.py                    NRCS soils download (used by Button 1)
    drainage_tools/nlcd.py                      MRLC land cover download (used by Button 1)
    drainage_tools/b01_get_site_data.py         Button 1  Get Site Data
    drainage_tools/b02_soils_to_runoff.py       Button 2  Soils to Runoff (C and CN)
    drainage_tools/b03_delineate_catchments.py  Button 3  Delineate Catchments
    drainage_tools/b04_runoff_parameters.py     Button 4  Runoff Parameters (C, Tc)
    drainage_tools/b05_send_to_ord.py           Button 5  Send to ORD
    (Buttons 6-8 are ORD's own tools; see README.md)
    drainage_tools/b09_import_ord.py            Button 9a/9b  Import from ORD
    drainage_tools/b10_qa_compare.py            Button 10 QA / Compare
    drainage_tools/b11_terrain_check.py         Button 11 Proposed Terrain Check
    drainage_tools/b12_publish.py               Button 12 Publish for ORD

WHY SPLIT THE CODE THIS WAY
  * One file per button = easy to read, grade, debug and reuse.
  * A bug in one button cannot hide inside 1,500 lines of another.
  * importlib.reload() below means edits to a button file take effect the
    next time you open the tool. Otherwise ArcGIS Pro keeps the old copy in
    memory until you restart it.

INSTALL
  Keep this .pyt and the drainage_tools folder TOGETHER in one folder.
  Catalog pane > Toolboxes > right-click > Add Toolbox > pick this file.
"""

import importlib
import os
import sys

# Make the drainage_tools package importable from wherever the toolbox lives.
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import drainage_tools.common
import drainage_tools.ssurgo
import drainage_tools.nlcd
import drainage_tools.b01_get_site_data
import drainage_tools.b02_soils_to_runoff
import drainage_tools.b03_delineate_catchments
import drainage_tools.b04_runoff_parameters
import drainage_tools.b05_send_to_ord
import drainage_tools.b09_import_ord
import drainage_tools.b10_qa_compare
import drainage_tools.b11_terrain_check
import drainage_tools.b12_publish

# Reload common FIRST (the buttons depend on it), then every button.
for _mod in (drainage_tools.common,
             drainage_tools.ssurgo,
             drainage_tools.nlcd,
             drainage_tools.b01_get_site_data,
             drainage_tools.b02_soils_to_runoff,
             drainage_tools.b03_delineate_catchments,
             drainage_tools.b04_runoff_parameters,
             drainage_tools.b05_send_to_ord,
             drainage_tools.b09_import_ord,
             drainage_tools.b10_qa_compare,
             drainage_tools.b11_terrain_check,
             drainage_tools.b12_publish):
    importlib.reload(_mod)

from drainage_tools.b01_get_site_data import GetSiteData
from drainage_tools.b02_soils_to_runoff import SoilsToRunoff
from drainage_tools.b03_delineate_catchments import DelineateCatchments
from drainage_tools.b04_runoff_parameters import RunoffParameters
from drainage_tools.b05_send_to_ord import SendToORD
from drainage_tools.b09_import_ord import ImportDGNGraphics, ImportDrainageLandXML
from drainage_tools.b10_qa_compare import QACompare
from drainage_tools.b11_terrain_check import TerrainCheck
from drainage_tools.b12_publish import PublishForORD


class Toolbox(object):
    def __init__(self):
        self.label = "ORD-GIS Drainage"
        self.alias = "orddrain"
        # Order here = order in the Catalog pane (tools are also grouped by
        # each tool's 'category').
        self.tools = [GetSiteData, SoilsToRunoff, DelineateCatchments, RunoffParameters,
                      SendToORD, ImportDGNGraphics, ImportDrainageLandXML, QACompare,
                      TerrainCheck, PublishForORD]
