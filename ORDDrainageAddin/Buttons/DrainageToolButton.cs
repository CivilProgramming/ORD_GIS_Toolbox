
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
