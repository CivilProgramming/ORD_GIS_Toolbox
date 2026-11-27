// QACompareButton.cs - Button 10 - QA / Compare
//
// WHAT IT DOES   Checks IDs, pipe slopes and screening capacity; compares ORD and GIS values.
// WHY IT EXISTS  Closes the loop: GIS checks the ORD design and puts each issue on the map.
//
// The ribbon button (Config.daml id with className="QACompareButton") opens the Python tool
// class "QACompare" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class QACompareButton : DrainageToolButton
    {
        protected override string ToolName => "QACompare";
    }
}
