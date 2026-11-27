// RunoffParametersButton.cs - Button 4 - Runoff Parameters
//
// WHAT IT DOES   Adds weighted C/CN, flow length, slope and Tc to each catchment (Spatial Analyst).
// WHY IT EXISTS  Computes the Rational Method inputs ORD needs instead of keeping them in a side spreadsheet.
//
// The ribbon button (Config.daml id with className="RunoffParametersButton") opens the Python tool
// class "RunoffParameters" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class RunoffParametersButton : DrainageToolButton
    {
        protected override string ToolName => "RunoffParameters";
    }
}
