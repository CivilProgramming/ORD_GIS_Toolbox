// AboutButton.cs - Help group: "About"
//
// WHAT IT DOES   Shows the tool version, which toolbox copy is in use, its path, and the last update result.
// WHY IT EXISTS  When a user reports a problem, the first question is "which version are you on?".
//                This answers it in one click and makes support much faster.

using System.IO;
using ArcGIS.Desktop.Framework.Contracts;
using ArcGIS.Desktop.Framework.Dialogs;

namespace ORDDrainageAddin
{
    internal class AboutButton : Button
    {
        protected override void OnClick()
        {
            var toolbox = ToolboxLocator.GetToolboxPath();
            var version = "unknown";
            if (toolbox != null)
            {
                // version.txt sits next to the .pyt in released copies.
                var versionFile = Path.Combine(Path.GetDirectoryName(toolbox) ?? "", "version.txt");
                if (File.Exists(versionFile)) version = File.ReadAllText(versionFile).Trim();
            }

            MessageBox.Show(
                "ORD Drainage tools\n\n" +
                $"Version: {version}\n" +
                $"Source: {ToolboxLocator.DescribeSource()}\n" +
                $"Toolbox: {toolbox ?? "not found"}\n\n" +
                $"Updates: {Updater.LastMessage}\n\n" +
                "Code: github.com/CivilProgramming/ORD_GIS_Toolbox",
                "About ORD Drainage");
        }
    }
}
