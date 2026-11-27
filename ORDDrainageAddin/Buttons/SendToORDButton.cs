// SendToORDButton.cs - Button 5 - Send to ORD
//
// WHAT IT DOES   Exports catchments, a parameter table and an IDF table in the ORD coordinate system.
// WHY IT EXISTS  The hand-off from GIS hydrology to ORD hydraulics, in files ORD can read.
//
// The ribbon button (Config.daml id with className="SendToORDButton") opens the Python tool
// class "SendToORD" in ORD_GIS_Drainage.pyt.  All click logic lives in
// DrainageToolButton; this file only names the tool.  If the Python class is ever
// renamed, change the string below to match.

namespace ORDDrainageAddin
{
    internal class SendToORDButton : DrainageToolButton
    {
        protected override string ToolName => "SendToORD";
    }
}
