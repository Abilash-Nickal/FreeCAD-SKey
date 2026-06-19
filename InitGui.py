def skey_start():
    import os
    import sys
    import FreeCAD
    import FreeCADGui

    FreeCAD.Console.PrintMessage("SKey DEBUG: skey_start executing!\n")

    # Ensure the SKey directory is in sys.path so we can import SKey
    addon_dir = None
    try:
        addon_dir = os.path.dirname(__file__)
    except NameError:
        user_path = os.path.join(FreeCAD.getUserAppDataDir(), "v1-1", "Mod", "SKey")
        system_path = os.path.join(FreeCAD.getHomePath(), "Mod", "SKey")
        if os.path.exists(user_path):
            addon_dir = user_path
        else:
            addon_dir = system_path

    if addon_dir and addon_dir not in sys.path:
        sys.path.append(addon_dir)
        FreeCAD.Console.PrintMessage(f"SKey DEBUG: Appended {addon_dir} to sys.path\n")

    class SKeyWorkbench(FreeCADGui.Workbench):
        def __init__(self):
            self.__class__.MenuText = "S-Key Shortcut"
            self.__class__.ToolTip = "SolidWorks-like S-Key menu"

        def Initialize(self):
            pass

        def GetClassName(self):
            return "Gui::PythonWorkbench"

    # Register the workbench so FreeCAD recognizes this addon
    try:
        FreeCADGui.addWorkbench(SKeyWorkbench())
        FreeCAD.Console.PrintMessage("SKey DEBUG: Workbench registered successfully.\n")
    except Exception as e:
        FreeCAD.Console.PrintMessage(f"SKey DEBUG: Failed to register workbench: {e}\n")

    # Import SKey logic and initialize shortcut hooks
    try:
        FreeCAD.Console.PrintMessage("SKey DEBUG: Attempting to import SKey...\n")
        import SKey
        FreeCAD.Console.PrintMessage("SKey DEBUG: SKey imported successfully. Initializing shortcut hooks...\n")
        SKey.init_skey()
        FreeCAD.Console.PrintMessage("SKey DEBUG: SKey hook initialized.\n")
        FreeCAD.Console.PrintLog("SKey Addon loaded and initialized successfully.\n")

        # Diagnostics: Dump all command names to a file in the workspace
        all_cmds = FreeCADGui.listCommands()
        sketcher_partdesign_cmds = [c for c in all_cmds if c.startswith("Sketcher_") or c.startswith("PartDesign_") or c.startswith("Part_")]
        output_file = "c:/Users/abila/Desktop/hobby projects/FreeCAD ADDon/freecad_commands.txt"
        with open(output_file, "w") as f:
            f.write("\n".join(sketcher_partdesign_cmds))
        FreeCAD.Console.PrintMessage(f"SKey DEBUG: Wrote {len(sketcher_partdesign_cmds)} command names to {output_file}\n")

    except Exception as e:
        FreeCAD.Console.PrintMessage(f"SKey DEBUG: Failed to load/initialize SKey addon: {e}\n")
        FreeCAD.Console.PrintError(f"Failed to load/initialize SKey addon: {e}\n")

try:
    skey_start()
except Exception as e:
    import FreeCAD
    FreeCAD.Console.PrintError(f"SKey: Startup crashed: {e}\n")
