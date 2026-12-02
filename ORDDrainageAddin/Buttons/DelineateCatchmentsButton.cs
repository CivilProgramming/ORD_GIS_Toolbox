// DelineateCatchmentsButton.cs - Button 3 - Delineate Catchments
//
// WHAT IT DOES   Draws one drainage area per inlet from the DEM (Spatial Analyst).
// WHY IT EXISTS  Replaces hand-traced drainage areas; redraws every catchment when the inlet layout changes.
//


namespace ORDDrainageAddin
{
    internal class DelineateCatchmentsButton : DrainageToolButton
    {
        protected override string ToolName => "DelineateCatchments";
    }
}
