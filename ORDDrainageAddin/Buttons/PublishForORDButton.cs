// PublishForORDButton.cs - Button 12 - Publish for ORD
//
// WHAT IT DOES   Publishes layers as a hosted feature layer for ORD, Field Maps and dashboards.
// WHY IT EXISTS  Lets ORD attach current GIS data live and turns the design into the asset inventory.
//
// The ribbon button (Config.daml id with className="PublishForORDButton") opens the Python tool
// class "PublishForORD" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class PublishForORDButton : DrainageToolButton
    {
        protected override string ToolName => "PublishForORD";
    }
}
