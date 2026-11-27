// CheckUpdatesButton.cs - Help group: "Check for Updates"
//
// WHAT IT DOES   Runs the same update check as ArcGIS Pro startup, on demand, and reports the result.
// WHY IT EXISTS  When a fix is released mid-day, users can get it without restarting ArcGIS Pro.
//
// The check runs on a background thread (QueuedTask is not needed because it only
// touches files, not maps or layers), then the result is shown in a message box.

using System.Threading.Tasks;
using ArcGIS.Desktop.Framework.Contracts;
using ArcGIS.Desktop.Framework.Dialogs;

namespace ORDDrainageAddin
{
    internal class CheckUpdatesButton : Button
    {
        protected override async void OnClick()
        {
            await Task.Run(() => Updater.CheckForUpdate());
            MessageBox.Show(Updater.LastMessage, "ORD Drainage - Updates");
        }
    }
}
