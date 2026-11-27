// ImportDrainageLandXMLButton.cs - Button 9b - Import ORD Drainage LandXML
//
// WHAT IT DOES   Builds structures and pipes, with inverts and sizes, from ORD's Drainage LandXML.
// WHY IT EXISTS  Brings the ORD design (with engineering attributes) back into GIS for QA and asset records.
//
// The ribbon button (Config.daml id with className="ImportDrainageLandXMLButton") opens the Python tool
// class "ImportDrainageLandXML" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class ImportDrainageLandXMLButton : DrainageToolButton
    {
        protected override string ToolName => "ImportDrainageLandXML";
    }
}
