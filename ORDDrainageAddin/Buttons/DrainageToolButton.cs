// DrainageToolButton.cs - shared behavior for every ribbon button that opens a Python tool.
//
// WHY A BASE CLASS
//   All ten tool buttons do the same thing: find the toolbox, then open one tool's
//   dialog.  Writing that once here means each button file only says WHICH tool it
//   opens (one line).  A fix here fixes every button.
//
// WHAT HAPPENS ON CLICK
//   1. ToolboxLocator finds ORD_GIS_Drainage.pyt (override, share copy, or bundled copy).
//   2. The tool path is "<toolbox>.pyt\<ClassName>", where ClassName is the Python class
//      name inside the .pyt (e.g. SoilsToRunoff), NOT the label users see.
//   3. Geoprocessing.OpenToolDialog shows that tool in the Geoprocessing pane, exactly
//      as if the user had double-clicked it in the Catalog pane.
//   If the toolbox is missing, the message lists every place that was checked, so the
//   cause is visible instead of guessed.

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
                    "The ORD Drainage toolbox could not be found.\n\nChecked:\n - " +
                    string.Join("\n - ", ToolboxLocator.LastChecked) +
                    "\n\nUse Drainage > Check for Updates, or contact the tool maintainer.",
                    "ORD Drainage");
                return;
            }

            // null = no preset values; the user fills in the dialog.
            Geoprocessing.OpenToolDialog(Path.Combine(toolbox, ToolName), null);
        }
    }
}
