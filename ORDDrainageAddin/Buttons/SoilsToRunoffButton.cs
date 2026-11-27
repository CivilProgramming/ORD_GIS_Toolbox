// SoilsToRunoffButton.cs - Button 2 - Soils to Runoff
//
// WHAT IT DOES   Assigns runoff coefficient C and curve number CN from soils and land cover.
// WHY IT EXISTS  Brings soil data into the drainage workflow so C values are mapped, consistent and traceable.
//
// The ribbon button (Config.daml id with className="SoilsToRunoffButton") opens the Python tool
// class "SoilsToRunoff" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class SoilsToRunoffButton : DrainageToolButton
    {
        protected override string ToolName => "SoilsToRunoff";
    }
}
