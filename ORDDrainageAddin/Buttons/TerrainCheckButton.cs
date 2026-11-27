// TerrainCheckButton.cs - Button 11 - Proposed Terrain Check
//
// WHAT IT DOES   Finds new or deeper ponding in the ORD proposed terrain (Spatial + 3D Analyst).
// WHY IT EXISTS  Catches low spots while the design is still easy to change.
//
// The ribbon button (Config.daml id with className="TerrainCheckButton") opens the Python tool
// class "TerrainCheck" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class TerrainCheckButton : DrainageToolButton
    {
        protected override string ToolName => "TerrainCheck";
    }
}
