# Building the "Drainage" ribbon (ArcGIS Pro add-in)

This folder holds the source code for a custom **Drainage** tab on the ArcGIS Pro ribbon. Each button opens one of the Python tools in `ORD_GIS_Drainage.pyt`, so all the drainage logic stays in Python and the add-in is a thin layer on top.

```
Drainage tab
├── Prepare Hydrology : Get Site Data | Soils to Runoff | Delineate Catchments | Runoff Parameters
├── Send to ORD       : Send to ORD
├── From ORD          : Import ORD Drainage | Import DGN Graphics
├── Check and Share   : QA / Compare | Terrain Check | Publish for ORD
└── Help              : Check for Updates | About
```

## What each file does

| File | Purpose |
|---|---|
| `Config.daml` | Defines the tab, groups, buttons, icons and tooltips |
| `Module1.cs` | Starts with ArcGIS Pro and runs the update check in the background |
| `ToolboxLocator.cs` | Finds the `.pyt` (share copy → bundled copy → developer override), so there are no hard-coded paths |
| `Updater.cs` | Copies a newer approved version from the company share to `%LOCALAPPDATA%\ORD_Drainage\current` |
| `Buttons\DrainageToolButton.cs` | Shared click logic: find the toolbox and open a tool dialog |
| `Buttons\<Name>Button.cs` | One file per button; each names the Python tool it opens |
| `Buttons\CheckUpdatesButton.cs`, `AboutButton.cs` | Help group |

## 1. One-time setup
1. Install **Visual Studio 2022** (Community is free) with the **.NET desktop development** workload.
2. In Visual Studio, go to **Extensions → Manage Extensions**, search **ArcGIS Pro SDK for .NET**, install it, and restart Visual Studio.
3. ArcGIS Pro must be installed on the same computer.

## 2. Create the project
1. **File → New → Project → ArcGIS Pro Module Add-in**.
2. Name it exactly **`ORDDrainageAddin`**, because the namespace and DAML IDs in these files use that name. Save it in `Final Project\ORDDrainageAddin`.
3. Visual Studio creates `Config.daml`, `Module1.cs`, an `Images` folder and the project file.

## 3. Add these files
1. **Config.daml:** open the one Visual Studio created. **Keep** its top `<ArcGIS ...>` line and its `<AddInInfo id="{...GUID...}">` block. **Replace** everything from `<modules>` to `</modules>` with the `<modules>` section from this folder's `Config.daml`.
2. **Module1.cs:** replace the generated file's contents with this folder's `Module1.cs`.
3. Copy **`ToolboxLocator.cs`**, **`Updater.cs`** and the **`Buttons`** folder into the project folder. In Solution Explorer, click **Show All Files**, right-click each new item, and choose **Include In Project**.
4. In **`Updater.cs`**, set `SharePath` to your company folder, or to `""` while you're still testing.

## 4. Bundle the Python toolbox (so the ribbon works with no share)
1. In the project, create a folder named **`Toolbox`**.
2. Copy into it: `ORD_GIS_Drainage.pyt`, the `drainage_tools` folder, `Runoff_Lookup_TEMPLATE.csv`, `README.md`, and a `version.txt` containing e.g. `1.0.0`. Don't copy `__pycache__`.
3. Select all of those files in Solution Explorer, and in **Properties** set **Build Action = AddinContent**. This packs them inside the add-in file.

   Or add this to the `.csproj` file in one step:
   ```xml
   <ItemGroup>
     <AddinContent Include="Toolbox\**\*" Exclude="Toolbox\**\__pycache__\**" />
   </ItemGroup>
   ```

## 5. Build, test, install
- **Test:** press **F5**. Visual Studio builds the add-in and starts ArcGIS Pro with it loaded. Open a project; the **Drainage** tab appears on the ribbon. Click each button; its tool dialog should open in the Geoprocessing pane.
- **Install for real:** **Build → Build Solution** creates `bin\...\ORDDrainageAddin.esriAddinX`. Double-click it and choose **Install Add-In**, then restart ArcGIS Pro.
- **Uninstall:** in ArcGIS Pro, **Project → Add-In Manager**, select it, and choose **Delete this add-in**.

## 6. While developing the Python code
Set a user environment variable so the ribbon uses your working copy instead of the bundled one:
```powershell
setx ORD_DRAINAGE_TOOLBOX "C:\path\to\Final Project\ORD_GIS_Drainage.pyt"
```
Restart ArcGIS Pro after setting it. Python edits then take effect the next time you open the tool, with no add-in rebuild. Remove the variable (`setx ORD_DRAINAGE_TOOLBOX ""`) to go back to normal.

## Troubleshooting
| Problem | Fix |
|---|---|
| No Drainage tab | Check **Project → Add-In Manager**. If the add-in is listed as blocked, go to Add-In Manager → **Options** and allow unsigned add-ins (for company rollout, sign it instead). |
| Tab appears but a button does nothing | Its `className` in Config.daml must match the C# class name exactly. |
| "Toolbox could not be found" | Check the `Toolbox` files have Build Action = AddinContent, or set the environment variable. |
| Tool dialog says the tool doesn't exist | The `ToolName` string must match the **Python class name** in the `.pyt` (e.g. `SoilsToRunoff`). |
| An icon is blank | Swap that button's image to `GenericButtonBlue16/32` in Config.daml, or add your own PNGs. |
| Build error about .NET version | Pro 3.3+ uses .NET 8, and Pro 3.0–3.2 use .NET 6. Match `desktopVersion` in `<AddInInfo>` to your Pro version. |
