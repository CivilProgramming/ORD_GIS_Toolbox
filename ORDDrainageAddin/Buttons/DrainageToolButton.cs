// DrainageToolButton.cs - shared behavior for every ribbon button that opens a Python tool.
//
// WHY A BASE CLASS
//   All ten tool buttons do the same thing: find the toolbox, then open one tool's
//   dialog.  Writing that once here means each button file only has to say WHICH
//   tool it opens (one line).  A fix here fixes every button.
//
// WHAT HAPPENS ON CLICK
//   1. ToolboxLocator finds ORD_GIS_Drainage.pyt (share copy, bundled copy, or override).
//   2. The tool path is "<toolbox>.pyt\<ClassName>", where ClassName is the Python
//      class name inside the .pyt (e.g. SoilsToRunoff), NOT the label users see.
//   3. Geoprocessing.OpenToolDialog shows that tool in the Geoprocessing pane,
//      exactly as if the user had double-clicked it in the Catalog pane.  The
//      Python code then does the real work.

using System.IO;
using ArcGIS.Desktop.Core.Geoprocessing;
using ArcGIS.Desktop.Framework.Contracts;
using ArcGIS.Desktop.Framework.Dialogs;

namespace ORDDrainageAddin
{
    internal abstract class DrainageToolButton : Button
    {
        /// <summary>Python class name of the tool inside ORD_GIS_Drainage.pyt.</summary>
        protected abstract string ToolName { get; }

        protected override void OnClick()
        {
            var toolbox = ToolboxLocator.GetToolboxPath();
            if (toolbox == null)
            {
                MessageBox.Show(
                    "The ORD Drainage toolbox could not be found.\n\n" +
                    "Checked: the company share copy, the copy bundled with the add-in, and the " +
                    ToolboxLocator.EnvironmentVariable + " environment variable.\n\n" +
                    "Use Drainage > Check for Updates, or contact the tool maintainer.",
                    "ORD Drainage");
                return;
            }

            // null = no preset values; the user fills in the dialog.
            Geoprocessing.OpenToolDialog(Path.Combine(toolbox, ToolName), null);
        }
    }
}
