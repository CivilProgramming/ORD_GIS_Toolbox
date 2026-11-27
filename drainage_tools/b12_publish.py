# -*- coding: utf-8 -*-
"""
BUTTON 12 - PUBLISH FOR ORD (hosted feature layer)
==================================================

WHAT IT DOES
    Publishes chosen map layers (for example ORD_Structures, ORD_Pipes,
    Catchments, QA_Issues, Sinks) as ONE hosted feature layer in ArcGIS
    Online / your portal, then prints the REST URL.

WHY ADD THIS BUTTON
    * ORD (and MicroStation) can attach an ArcGIS feature service LIVE:
      Geospatial Context workflow > Feature Services > New > paste the URL.
      Designers then see current GIS data in ORD with no file exchange, and
      the next project starts with the existing drainage already in view.
    * The same service feeds ArcGIS Field Maps (inspections) and Dashboards,
      so the design becomes the asset inventory instead of being retyped.
    * Overwrite mode keeps the SAME URL each time you republish, so the ORD
      connection does not break after each design revision.

REQUIREMENTS
    Run inside ArcGIS Pro, signed in to ArcGIS Online/Enterprise with
    publishing privileges.  No extension license needed.
"""

import os

import arcpy

from . import common


class PublishForORD(object):
    def __init__(self):
        self.label = "12 Publish for ORD (feature service)"
        self.description = "Publish layers as a hosted feature layer and report the URL to attach in ORD."
        self.category = "4 - Share"
        self.canRunInBackground = False

    def getParameterInfo(self):
        layers = arcpy.Parameter(displayName="Layers to publish (from the active map)", name="layers",
                                 datatype="GPFeatureLayer", parameterType="Required",
                                 direction="Input", multiValue=True)

        name = arcpy.Parameter(displayName="Service name", name="name", datatype="GPString",
                               parameterType="Required", direction="Input")
        name.value = "Project_Drainage"

        summary = arcpy.Parameter(displayName="Summary", name="summary", datatype="GPString",
                                  parameterType="Optional", direction="Input")
        summary.value = "Drainage network and hydrology shared between ArcGIS and OpenRoads Designer"

        tags = arcpy.Parameter(displayName="Tags", name="tags", datatype="GPString",
                               parameterType="Optional", direction="Input")
        tags.value = "drainage, stormwater, ORD, OpenRoads"

        overwrite = arcpy.Parameter(displayName="Overwrite existing service (keeps the same URL)",
                                    name="overwrite", datatype="GPBoolean",
                                    parameterType="Optional", direction="Input")
        overwrite.value = True

        share = arcpy.Parameter(displayName="Share with", name="share", datatype="GPString",
                                parameterType="Required", direction="Input")
        share.filter.type = "ValueList"
        share.filter.list = ["Owner only", "Organization", "Everyone (public)"]
        share.value = "Organization"

        return [layers, name, summary, tags, overwrite, share]

    def execute(self, parameters, messages):
        common.setup_env()
        prm = common.p(parameters)

        # Must be signed in, otherwise there is nowhere to publish to.
        if not arcpy.GetSigninToken():
            raise arcpy.ExecuteError("Sign in to ArcGIS Online/your portal in ArcGIS Pro first.")

        aprx = arcpy.mp.ArcGISProject("CURRENT")
        m = aprx.activeMap
        if m is None:
            raise arcpy.ExecuteError("Open a map view that contains the layers.")

        # Match the chosen layer names to real Layer objects in the map.
        wanted = [v.strip().strip("'") for v in prm["layers"].valueAsText.split(";")]
        lyr_objs = [l for l in m.listLayers() if l.name in wanted or l.longName in wanted]
        if not lyr_objs:
            raise arcpy.ExecuteError("None of the chosen layers were found in the active map.")

        # Sharing draft -> service definition draft -> staged .sd -> upload.
        # This is the standard ArcPy publishing sequence for hosted layers.
        service = arcpy.ValidateTableName(prm["name"].valueAsText)
        draft = m.getWebLayerSharingDraft("HOSTING_SERVER", "FEATURE", service, lyr_objs)
        draft.summary = prm["summary"].valueAsText or ""
        draft.tags = prm["tags"].valueAsText or ""
        draft.overwriteExistingService = bool(prm["overwrite"].value)

        out_dir = arcpy.env.scratchFolder
        sddraft = os.path.join(out_dir, service + ".sddraft")
        sd = os.path.join(out_dir, service + ".sd")
        for f in (sddraft, sd):
            if os.path.exists(f):
                os.remove(f)
        draft.exportToSDDraft(sddraft)
        arcpy.AddMessage("Staging service...")
        arcpy.server.StageService(sddraft, sd)

        share = prm["share"].valueAsText
        public = "PUBLIC" if share.startswith("Everyone") else "PRIVATE"
        org = "SHARE_ORGANIZATION" if share != "Owner only" else "NO_SHARE_ORGANIZATION"
        arcpy.AddMessage("Uploading to {}...".format(arcpy.GetActivePortalURL()))
        result = arcpy.server.UploadServiceDefinition(
            sd, "My Hosted Services", "", "", "FROM_SERVICE_DEFINITION", "", "STARTED",
            "OVERRIDE_DEFINITION", "SHARE_ONLINE", public, org)

        # Print every output; one of them is the REST URL to paste into ORD.
        for i in range(result.outputCount):
            val = result.getOutput(i)
            if val:
                arcpy.AddMessage("Output {}: {}".format(i, val))
        arcpy.AddMessage("In ORD: Geospatial Context > Feature Services > New > paste the "
                         "FeatureServer URL (ends in /FeatureServer).")
