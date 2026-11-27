// DelineateCatchmentsButton.cs - Button 3 - Delineate Catchments
//
// WHAT IT DOES   Draws one drainage area per inlet from the DEM (Spatial Analyst).
// WHY IT EXISTS  Replaces hand-traced drainage areas; redraws every catchment when the inlet layout changes.
//
// The ribbon button (Config.daml id with className="DelineateCatchmentsButton") opens the Python tool
// class "DelineateCatchments" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class DelineateCatchmentsButton : DrainageToolButton
    {
        protected override string ToolName => "DelineateCatchments";
    }
}
