// ToolboxLocator.cs - finds ORD_GIS_Drainage.pyt so the buttons never use a hard-coded path.
//
// WHY IT EXISTS
//   A path like C:\Users\me\Downloads\... works on one computer and breaks on
//   every other one.  The buttons ask this class instead.  It checks three places,
//   in order, and uses the first one that exists:
//
//   1. ORD_DRAINAGE_TOOLBOX environment variable  - a developer override, so you can
//      point the ribbon at your working copy while editing the Python code.
//   2. %LOCALAPPDATA%\ORD_Drainage\current\       - the copy the Updater pulled from
//      the company share (the normal case after company rollout).
//   3. <add-in folder>\Toolbox\                   - the copy packed inside the add-in
//      (Build Action = AddinContent), so the ribbon works even with no share at all.

using System;
using System.IO;
using System.Reflection;

namespace ORDDrainageAddin
{
    internal static class ToolboxLocator
    {
        public const string ToolboxFileName = "ORD_GIS_Drainage.pyt";
        public const string EnvironmentVariable = "ORD_DRAINAGE_TOOLBOX";

        /// <summary>Full path to the .pyt file, or null if it cannot be found.</summary>
        public static string GetToolboxPath()
        {
            // 1. Developer override
            var env = Environment.GetEnvironmentVariable(EnvironmentVariable);
            if (!string.IsNullOrWhiteSpace(env) && File.Exists(env))
                return env;

            // 2. Copy updated from the company share
            var local = Path.Combine(Updater.LocalRoot, "current", ToolboxFileName);
            if (File.Exists(local))
                return local;

            // 3. Copy bundled inside the add-in
            var addinFolder = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location);
            var bundled = Path.Combine(addinFolder ?? "", "Toolbox", ToolboxFileName);
            if (File.Exists(bundled))
                return bundled;

            return null;
        }

        /// <summary>Short text describing which copy is in use (shown by the About button).</summary>
        public static string DescribeSource()
        {
            var path = GetToolboxPath();
            if (path == null) return "Toolbox not found";
            if (path.StartsWith(Updater.LocalRoot, StringComparison.OrdinalIgnoreCase)) return "Company share (local copy)";
            if (!string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable(EnvironmentVariable))) return "Developer override";
            return "Bundled with the add-in";
        }
    }
}
