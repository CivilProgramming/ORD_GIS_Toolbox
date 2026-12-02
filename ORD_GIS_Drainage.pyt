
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
