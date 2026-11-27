// ImportDGNGraphicsButton.cs - Button 9a - Import ORD DGN Graphics
//
// WHAT IT DOES   Copies linework from an ORD .dgn into a geodatabase, filtered by level.
// WHY IT EXISTS  Quick look at design linework in GIS with no export step in ORD.
//
// The ribbon button (Config.daml id with className="ImportDGNGraphicsButton") opens the Python tool
// class "ImportDGNGraphics" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class ImportDGNGraphicsButton : DrainageToolButton
    {
        protected override string ToolName => "ImportDGNGraphics";
    }
}
