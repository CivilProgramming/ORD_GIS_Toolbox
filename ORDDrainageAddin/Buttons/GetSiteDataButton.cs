// GetSiteDataButton.cs - Button 1 - Get Site Data
//
// WHAT IT DOES   Clips, projects and unit-converts the DEM, soils, land cover and rainfall grids.
// WHY IT EXISTS  Every project starts by gathering the same data; one click puts it all in one geodatabase in the project coordinate system.
//
// The ribbon button (Config.daml id with className="GetSiteDataButton") opens the Python tool
// class "GetSiteData" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class GetSiteDataButton : DrainageToolButton
    {
        protected override string ToolName => "GetSiteData";
    }
}
