// ToolboxLocator.cs - finds ORD_GIS_Drainage.pyt so the buttons never use a hard-coded path.
//
// WHY IT EXISTS
//   A path like C:\Users\me\Downloads\... works on one computer and breaks on every
//   other one.  The buttons ask this class instead.  It checks these places in order
//   and uses the first one that has the toolbox:
//
//   1. ORD_DRAINAGE_TOOLBOX environment variable   - developer override (your working copy)
//   2. %LOCALAPPDATA%\ORD_Drainage\current\        - copy pulled from the company share
//   3. <add-in folder>\Toolbox\                    - bundled copy, if ArcGIS Pro unpacked it
//   4. Inside the installed .esriAddinX file       - bundled copy, extracted by THIS class to
//                                                    %LOCALAPPDATA%\ORD_Drainage\bundled\
//
//   Step 4 exists because ArcGIS Pro does not always unpack add-in content files next
//   to the DLL.  An .esriAddinX is a zip file, so we open it and extract the Toolbox
//   folder ourselves.  It is re-extracted only when the add-in file changes.
//
//   Every location tried is recorded in LastChecked, so the "not found" message can
//   say exactly where it looked.

using System;
using System.Collections.Generic;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;

namespace ORDDrainageAddin
{
    internal static class ToolboxLocator
    {
        public const string ToolboxFileName = "ORD_GIS_Drainage.pyt";
        public const string EnvironmentVariable = "ORD_DRAINAGE_TOOLBOX";
        private const string AddinFileName = "ORDDrainageAddin.esriAddinX";

        /// <summary>Locations checked on the last search (shown when nothing is found).</summary>
        public static List<string> LastChecked { get; } = new List<string>();

        /// <summary>Which of the four sources supplied the toolbox last time.</summary>
        public static string LastSource { get; private set; } = "Toolbox not found";

        private static readonly string ExtractRoot = Path.Combine(Updater.LocalRoot, "bundled");

        /// <summary>Full path to the .pyt file, or null if it cannot be found.</summary>
        public static string GetToolboxPath()
        {
            LastChecked.Clear();

            // 1. Developer override
            var env = Environment.GetEnvironmentVariable(EnvironmentVariable);
            LastChecked.Add("Environment variable " + EnvironmentVariable + " = " + (string.IsNullOrWhiteSpace(env) ? "(not set)" : env));
            if (!string.IsNullOrWhiteSpace(env) && File.Exists(env))
                return Found(env, "Developer override");

            // 2. Copy updated from the company share
            var local = Path.Combine(Updater.LocalRoot, "current", ToolboxFileName);
            LastChecked.Add(local);
            if (File.Exists(local))
                return Found(local, "Company share (local copy)");

            // 3. Bundled copy unpacked next to the add-in DLL
            var addinFolder = Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location) ?? "";
            var nextToDll = Path.Combine(addinFolder, "Toolbox", ToolboxFileName);
            LastChecked.Add(nextToDll);
            if (File.Exists(nextToDll))
                return Found(nextToDll, "Bundled with the add-in");

            // 4. Bundled copy still inside the installed .esriAddinX - extract it
            var extracted = ExtractFromInstalledAddin();
            if (extracted != null)
                return Found(extracted, "Bundled with the add-in (extracted)");

            LastSource = "Toolbox not found";
            return null;
        }

        /// <summary>Short text describing which copy is in use (shown by the About button).</summary>
        public static string DescribeSource()
        {
            GetToolboxPath();
            return LastSource;
        }

        private static string Found(string path, string source)
        {
            LastSource = source;
            return path;
        }

        // ------------------------------------------------------------------ step 4
        private static string ExtractFromInstalledAddin()
        {
            try
            {
                // Installed add-ins live under Documents\ArcGIS\AddIns\ArcGISPro\{GUID}\.
                var addinsRoot = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                    "ArcGIS", "AddIns", "ArcGISPro");
                LastChecked.Add(Path.Combine(addinsRoot, "{GUID}", AddinFileName) + "  (inside the .esriAddinX)");
                if (!Directory.Exists(addinsRoot)) return null;

                // Newest copy wins, in case an old build is still lying around.
                var addinFile = Directory.GetFiles(addinsRoot, AddinFileName, SearchOption.AllDirectories)
                                         .Select(f => new FileInfo(f))
                                         .OrderByDescending(f => f.LastWriteTimeUtc)
                                         .FirstOrDefault();
                if (addinFile == null) return null;

                var target = Path.Combine(ExtractRoot, ToolboxFileName);
                var stampFile = Path.Combine(ExtractRoot, "source.txt");
                var stamp = addinFile.FullName + "|" + addinFile.LastWriteTimeUtc.Ticks;

                // Already extracted from this exact add-in file?  Reuse it.
                if (File.Exists(target) && File.Exists(stampFile) && File.ReadAllText(stampFile) == stamp)
                    return target;

                if (Directory.Exists(ExtractRoot)) Directory.Delete(ExtractRoot, true);
                Directory.CreateDirectory(ExtractRoot);

                using (var zip = ZipFile.OpenRead(addinFile.FullName))
                {
                    foreach (var entry in zip.Entries)
                    {
                        // Entries look like "Install/Toolbox/drainage_tools/common.py".
                        var name = entry.FullName.Replace('\\', '/');
                        var i = name.IndexOf("Toolbox/", StringComparison.OrdinalIgnoreCase);
                        if (i < 0 || string.IsNullOrEmpty(entry.Name)) continue;   // not toolbox, or a folder entry
                        if (name.IndexOf("__pycache__", StringComparison.OrdinalIgnoreCase) >= 0) continue;

                        var relative = name.Substring(i + "Toolbox/".Length).Replace('/', Path.DirectorySeparatorChar);
                        var dest = Path.GetFullPath(Path.Combine(ExtractRoot, relative));
                        // Safety: never write outside the extraction folder.
                        if (!dest.StartsWith(Path.GetFullPath(ExtractRoot), StringComparison.OrdinalIgnoreCase)) continue;

                        Directory.CreateDirectory(Path.GetDirectoryName(dest));
                        entry.ExtractToFile(dest, true);
                    }
                }

                if (!File.Exists(target))
                {
                    LastChecked.Add("Opened " + addinFile.FullName + " but it contains no Toolbox folder - rebuild with the BundlePythonToolbox target.");
                    return null;
                }
                File.WriteAllText(stampFile, stamp);
                return target;
            }
            catch (Exception ex)
            {
                LastChecked.Add("Extracting from the add-in failed: " + ex.Message);
                return null;
            }
        }
    }
}
