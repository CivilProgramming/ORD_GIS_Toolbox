// Module1.cs - the add-in's "module": one object that lives as long as ArcGIS Pro is open.
//
// WHY IT EXISTS
//   Buttons come and go, but the module is created once.  It is the right place
//   for work that should happen when ArcGIS Pro starts - here, the update check.
//
// Config.daml sets autoLoad="true" on this module, so Initialize() runs at
// ArcGIS Pro startup.  The template generates a Module1.cs; replace it with this.

using System.Threading.Tasks;
using ArcGIS.Desktop.Framework;
using ArcGIS.Desktop.Framework.Contracts;

namespace ORDDrainageAddin
{
    internal class Module1 : Module
    {
        private static Module1 _this = null;

        /// <summary>The single running instance of this module (template pattern).</summary>
        public static Module1 Current =>
            _this ??= (Module1)FrameworkApplication.FindModule("ORDDrainageAddin_Module");

        /// <summary>Runs once when ArcGIS Pro loads the add-in.</summary>
        protected override bool Initialize()
        {
            // Run the update check on a background thread.  Copying files over
            // the network on the UI thread would freeze ArcGIS Pro while it starts.
            // The "_ =" discards the Task: nobody needs to wait for it.  Buttons
            // clicked before it finishes simply use the copy already on disk.
            _ = Task.Run(() => Updater.CheckForUpdate());
            return true;
        }

        /// <summary>Allow ArcGIS Pro to unload the module when it closes.</summary>
        protected override bool CanUnload() => true;
    }
}
