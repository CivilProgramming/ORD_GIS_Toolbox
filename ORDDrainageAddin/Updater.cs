// Updater.cs - keeps each user's copy of the Python toolbox in step with the company share.
//
// WHY IT EXISTS
//   This is the "always up to date" part of the deployment plan.  Users install the
//   add-in once; after that, every ArcGIS Pro start compares versions and pulls a
//   newer approved release if there is one.
//
// HOW IT WORKS
//   Share layout (maintained by the tool maintainer / IT):
//       \\server\GIS\ORD_Drainage\current\version.txt          e.g. "1.2.0"
//       \\server\GIS\ORD_Drainage\current\ORD_GIS_Drainage.pyt
//       \\server\GIS\ORD_Drainage\current\drainage_tools\...
//   Local layout (created here, per user):
//       %LOCALAPPDATA%\ORD_Drainage\current\   <- tools run from here
//       %LOCALAPPDATA%\ORD_Drainage\previous\  <- last version, kept for fallback
//
//   1. Share not reachable (laptop off VPN)?  Do nothing; keep the local copy.
//   2. Share version newer than local?  Copy share -> "staging", then swap:
//      current -> previous, staging -> current.  Copying to staging FIRST means a
//      dropped connection mid-copy never leaves a half-copied "current".
//   3. Same or older?  Nothing to do.
//
// CHANGE SharePath to your company's folder.  Set it to "" to turn updates off.

using System;
using System.IO;

namespace ORDDrainageAddin
{
    internal static class Updater
    {
        /// <summary>Folder holding the approved release.  "" turns updating off.</summary>
        public const string SharePath = @"\\server\GIS\ORD_Drainage\current";

        /// <summary>Per-user folder where the toolbox runs from.</summary>
        public static readonly string LocalRoot = Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "ORD_Drainage");

        /// <summary>Result of the last check, shown by the About button.</summary>
        public static string LastMessage { get; private set; } = "Update check has not run yet.";

        private static readonly object _lock = new object();

        /// <summary>Compare versions and copy a newer release from the share. Safe to call any time.</summary>
        public static void CheckForUpdate()
        {
            // lock: the startup check and the "Check for Updates" button must never
            // copy files at the same moment.
            lock (_lock)
            {
                try
                {
                    if (string.IsNullOrWhiteSpace(SharePath))
                    {
                        LastMessage = "Updates are turned off (no share path set).";
                        return;
                    }
                    if (!Directory.Exists(SharePath))
                    {
                        LastMessage = "Company share not reachable; using the copy already on this computer.";
                        return;
                    }

                    var shareVersion = ReadVersion(Path.Combine(SharePath, "version.txt"));
                    if (shareVersion == null)
                    {
                        LastMessage = "No valid version.txt on the share; nothing updated.";
                        return;
                    }

                    var current = Path.Combine(LocalRoot, "current");
                    var localVersion = ReadVersion(Path.Combine(current, "version.txt"));
                    if (localVersion != null && shareVersion <= localVersion)
                    {
                        LastMessage = $"Up to date (version {localVersion}).";
                        return;
                    }

                    // Copy to staging first, then swap folders.
                    Directory.CreateDirectory(LocalRoot);
                    var staging = Path.Combine(LocalRoot, "staging");
                    var previous = Path.Combine(LocalRoot, "previous");
                    if (Directory.Exists(staging)) Directory.Delete(staging, true);
                    CopyDirectory(SharePath, staging);

                    if (Directory.Exists(current))
                    {
                        if (Directory.Exists(previous)) Directory.Delete(previous, true);
                        Directory.Move(current, previous);
                    }
                    Directory.Move(staging, current);

                    LastMessage = localVersion == null
                        ? $"Installed version {shareVersion}."
                        : $"Updated from {localVersion} to {shareVersion}. Reopen any tool dialog to use it.";
                }
                catch (Exception ex)
                {
                    // Never let an update problem stop ArcGIS Pro from working.
                    LastMessage = "Update check failed: " + ex.Message;
                }
            }
        }

        /// <summary>Read "1.2.0" (or "v1.2.0") from a version.txt file.</summary>
        private static Version ReadVersion(string path)
        {
            if (!File.Exists(path)) return null;
            var text = File.ReadAllText(path).Trim().TrimStart('v', 'V');
            return Version.TryParse(text, out var v) ? v : null;
        }

        /// <summary>Recursive folder copy that skips Python's __pycache__ folders.</summary>
        private static void CopyDirectory(string source, string destination)
        {
            Directory.CreateDirectory(destination);
            foreach (var file in Directory.GetFiles(source))
                File.Copy(file, Path.Combine(destination, Path.GetFileName(file)), true);
            foreach (var dir in Directory.GetDirectories(source))
            {
                var name = Path.GetFileName(dir);
                if (name.Equals("__pycache__", StringComparison.OrdinalIgnoreCase)) continue;
                CopyDirectory(dir, Path.Combine(destination, name));
            }
        }
    }
}
