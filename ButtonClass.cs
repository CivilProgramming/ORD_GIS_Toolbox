using ArcGIS.Desktop.Core.Geoprocessing;
using ArcGIS.Desktop.Framework.Contracts;

internal class SoilsToRunoffButton : Button
{
    // Path to the toolbox + the tool's CLASS NAME inside the .pyt
    private const string ToolPath =
        @"C:\GIS\ORD_GIS_Drainage\ORD_GIS_Drainage.pyt\SoilsToRunoff";

    protected override void OnClick()
    {
        Geoprocessing.OpenToolDialog(ToolPath, null);
    }
}