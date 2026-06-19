import os
import json
import traceback
import FreeCAD
import FreeCADGui

# Resolve PySide imports
try:
    from PySide6 import QtGui, QtCore, QtWidgets
except ImportError:
    try:
        from PySide2 import QtGui, QtCore, QtWidgets
    except ImportError:
        from PySide import QtGui, QtCore
        QtWidgets = QtGui

# Resolve QAction namespace dynamically
if hasattr(QtWidgets, "QAction"):
    QAction = QtWidgets.QAction
elif hasattr(QtGui, "QAction"):
    QAction = QtGui.QAction
else:
    try:
        from PySide6.QtGui import QAction
    except ImportError:
        from PySide2.QtWidgets import QAction

# We can save configurations in the user's AppData directory
def get_config_path():
    app_data = FreeCAD.getUserAppDataDir()
    if not os.path.exists(app_data):
        os.makedirs(app_data)
    return os.path.join(app_data, "skey_config.json")

DEFAULT_WORKBENCH_COMMANDS = {
    "PartDesignWorkbench": [
        "PartDesign_Pad",
        "PartDesign_Pocket",
        "PartDesign_Hole",
        "PartDesign_Fillet",
        "PartDesign_Chamfer",
        "PartDesign_Boolean",
        "Sketcher_NewSketch"
    ],
    "SketcherWorkbench": [
        "Sketcher_CreateLine",
        "Sketcher_CreateCircle",
        "Sketcher_CreateRectangle",
        "Sketcher_ConstrainDistance",
        "Sketcher_ConstrainDistanceX",
        "Sketcher_ConstrainDistanceY",
        "Sketcher_ConstrainCoincidentUnified",
        "Sketcher_ConstrainEqual",
        "Sketcher_ConstrainVertical",
        "Sketcher_ConstrainHorizontal"
    ],
    "PartWorkbench": [
        "Part_Box",
        "Part_Cylinder",
        "Part_Sphere",
        "Part_Boolean",
        "Part_Cut",
        "Part_Fuse",
        "Part_Common",
        "Part_Fillet",
        "Part_Chamfer"
    ],
    "AssemblyWorkbench": [
        "Assembly_CreateAssembly",
        "Assembly_InsertLink",
        "Assembly_CreateJointFixed",
        "Assembly_CreateJointRevolute",
        "Assembly_CreateJointCylindrical",
        "Assembly_CreateJointSlider"
    ],
    "A2plusWorkbench": [
        "A2p_ImportPart",
        "A2p_ConstraintCoincident",
        "A2p_ConstraintPointOnLine",
        "A2p_ConstraintPointOnPlane",
        "A2p_ConstraintParallel",
        "A2p_ConstraintAngle"
    ],
    "Global": [
        "Std_Undo",
        "Std_Redo",
        "Std_Save",
        "Std_Print"
    ]
}

DEFAULT_COMMANDS = [
    "Std_Undo",
    "Std_Redo",
    "Std_Save"
]

def load_config():
    config_path = get_config_path()
    if os.path.exists(config_path):
        try:
            with open(config_path, "r") as f:
                return json.load(f)
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: Error loading config: {e}\n")
    return DEFAULT_WORKBENCH_COMMANDS.copy()

def save_config(config_data):
    config_path = get_config_path()
    try:
        with open(config_path, "w") as f:
            json.dump(config_data, f, indent=4)
    except Exception as e:
        FreeCAD.Console.PrintError(f"SKey: Error saving config: {e}\n")


def get_command_icon(cmd_name, action_cache=None):
    """
    Tries to retrieve the correct QIcon for a command name.
    1. Looks in MainWindow actions cache.
    2. Looks in Qt's resource manager (SVG/PNG paths: :/icons/).
    3. Truncates prefix and looks for short name or camelcase.
    """
    # 1. Action Cache check
    if action_cache and cmd_name in action_cache:
        action = action_cache[cmd_name]
        if action and not action.icon().isNull():
            return action.icon()

    # 2. FreeCAD Command Pixmap check (helps with unloaded workbench icons)
    try:
        cmd = FreeCADGui.Command.get(cmd_name)
        if cmd:
            res = cmd.GetResources()
            if res and 'Pixmap' in res:
                pix = res['Pixmap']
                if pix:
                    if isinstance(pix, QtGui.QIcon):
                        return pix
                    pix_str = str(pix)
                    if pix_str.startswith(":/") or os.path.exists(pix_str):
                        icon = QtGui.QIcon(pix_str)
                        if not icon.isNull():
                            return icon
                    for path in [f":/icons/{pix_str}", f":/icons/{pix_str}.svg", f":/icons/{pix_str}.png", f":/icons/XPM/{pix_str}.xpm"]:
                        icon = QtGui.QIcon(path)
                        if not icon.isNull():
                            return icon
    except Exception:
        pass

    # 3. Match exact command name in Qt resources
    icon = QtGui.QIcon(f":/icons/{cmd_name}.svg")
    if not icon.isNull():
        return icon
    icon = QtGui.QIcon(f":/icons/{cmd_name}.png")
    if not icon.isNull():
        return icon

    # 3. Handle naming variations (e.g. PartDesign_Pad -> Pad or PartDesignPad)
    if "_" in cmd_name:
        parts = cmd_name.split("_")
        short_name = parts[-1]
        
        # Try trailing short name
        icon = QtGui.QIcon(f":/icons/{short_name}.svg")
        if not icon.isNull():
            return icon
        icon = QtGui.QIcon(f":/icons/{short_name}.png")
        if not icon.isNull():
            return icon
            
        # Try concatenated camelcase
        camel_name = "".join(parts)
        icon = QtGui.QIcon(f":/icons/{camel_name}.svg")
        if not icon.isNull():
            return icon
        icon = QtGui.QIcon(f":/icons/{camel_name}.png")
        if not icon.isNull():
            return icon

    return QtGui.QIcon()


class SKeyPopupWidget(QtWidgets.QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("SKeyPopupWidget")
        self.setWindowFlags(QtCore.Qt.FramelessWindowHint | QtCore.Qt.Popup | QtCore.Qt.WindowStaysOnTopHint)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground, True)
        
        self.action_cache = {}
        self.build_action_cache()
        
        # Main layout
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        # Top layout
        top_layout = QtWidgets.QHBoxLayout()
        top_layout.setSpacing(6)
        
        self.search_bar = QtWidgets.QLineEdit(self)
        self.search_bar.setObjectName("SKeySearch")
        self.search_bar.setPlaceholderText("Search commands...")
        self.search_bar.textChanged.connect(self.on_search_changed)
        self.search_bar.installEventFilter(self)
        top_layout.addWidget(self.search_bar)
        
        self.customize_btn = QtWidgets.QPushButton("⚙", self)
        self.customize_btn.setObjectName("CustomizeButton")
        self.customize_btn.setFixedSize(28, 28)
        self.customize_btn.setToolTip("Customize S-Key shortcut menu")
        self.customize_btn.clicked.connect(self.on_customize)
        top_layout.addWidget(self.customize_btn)
        
        layout.addLayout(top_layout)
        
        # Grid container
        self.grid_container = QtWidgets.QWidget(self)
        self.grid_layout = QtWidgets.QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(0, 0, 0, 0)
        self.grid_layout.setSpacing(6)
        layout.addWidget(self.grid_container)
        
        # Results list
        self.results_list = QtWidgets.QListWidget(self)
        self.results_list.setFocusPolicy(QtCore.Qt.NoFocus)
        self.results_list.itemClicked.connect(self.on_result_clicked)
        self.results_list.hide()
        layout.addWidget(self.results_list)
        
        # QSS stylesheet (Premium light mode)
        self.setStyleSheet("""
            QWidget#SKeyPopupWidget {
                background-color: rgba(255, 255, 255, 235);
                border: 1px solid rgba(180, 180, 185, 200);
                border-radius: 8px;
            }
            QLineEdit#SKeySearch {
                background-color: rgba(240, 240, 245, 255);
                color: #1c1c1e;
                border: 1px solid rgba(180, 180, 190, 120);
                border-radius: 4px;
                padding: 4px 8px;
                font-size: 13px;
            }
            QLineEdit#SKeySearch:focus {
                border: 1px solid #007aff;
            }
            QToolButton {
                background-color: rgba(245, 245, 247, 200);
                border: 1px solid rgba(210, 210, 215, 120);
                border-radius: 4px;
                padding: 4px;
            }
            QToolButton:hover {
                background-color: rgba(0, 122, 255, 0.15);
                border: 1px solid rgba(0, 122, 255, 0.4);
            }
            QListWidget {
                background-color: rgba(255, 255, 255, 245);
                border: 1px solid rgba(200, 200, 205, 150);
                border-radius: 4px;
                color: #1c1c1e;
                font-size: 12px;
            }
            QListWidget::item {
                padding: 4px 6px;
                border-radius: 3px;
                color: #1c1c1e;
            }
            QListWidget::item:hover {
                background-color: rgba(0, 122, 255, 0.08);
            }
            QListWidget::item:selected {
                background-color: #007aff;
                color: #ffffff;
            }
            QPushButton#CustomizeButton {
                background-color: transparent;
                color: #8e8e93;
                font-size: 16px;
                border: none;
            }
            QPushButton#CustomizeButton:hover {
                background-color: rgba(0, 0, 0, 0.05);
                border-radius: 4px;
                color: #007aff;
            }
        """)

    def build_action_cache(self):
        try:
            self.action_cache = {}
            main_win = FreeCADGui.getMainWindow()
            if main_win:
                for action in main_win.findChildren(QAction):
                    name = action.objectName()
                    if name:
                        self.action_cache[name] = action
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: build_action_cache failed: {e}\n")

    def refresh_grid(self):
        try:
            while self.grid_layout.count():
                item = self.grid_layout.takeAt(0)
                widget = item.widget()
                if widget:
                    widget.deleteLater()
                    
            config = load_config()
            
            # Active workbench
            wb = FreeCADGui.activeWorkbench()
            wb_name = wb.name() if wb else ""
            
            # Context sensitivity: check if currently editing a sketch
            active_doc = FreeCADGui.ActiveDocument
            if active_doc:
                in_edit = active_doc.getInEdit()
                if in_edit:
                    try:
                        module_name = getattr(in_edit, "Module", "")
                        type_name = in_edit.TypeId if hasattr(in_edit, "TypeId") else ""
                        if "Sketch" in type_name or module_name == "SketcherGui":
                            wb_name = "SketcherWorkbench"
                    except Exception:
                        pass
            
            commands = config.get(wb_name, config.get("Global", DEFAULT_COMMANDS))
            if not commands:
                commands = DEFAULT_COMMANDS
                
            row = 0
            col = 0
            max_cols = 4
            
            for cmd_name in commands:
                if cmd_name == "-":
                    continue
                    
                action = self.action_cache.get(cmd_name)
                btn = QtWidgets.QToolButton(self)
                btn.setIconSize(QtCore.QSize(28, 28))
                
                display_text = cmd_name.replace("_", " ")
                tooltip = cmd_name
                
                # Fetch icon dynamically
                icon = get_command_icon(cmd_name, self.action_cache)
                if not icon.isNull():
                    btn.setIcon(icon)
                
                if action:
                    display_text = action.text().replace("&", "")
                    tooltip = action.toolTip() or display_text
                    
                btn.setToolTip(f"{display_text}\n({cmd_name})")
                
                if btn.icon().isNull():
                    btn.setToolButtonStyle(QtCore.Qt.ToolButtonTextOnly)
                    btn.setText(display_text[:5] + ".." if len(display_text) > 7 else display_text)
                else:
                    btn.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
                    
                # Connect using closure
                btn.clicked.connect(lambda checked=False, c=cmd_name: self.run_cmd(c))
                
                self.grid_layout.addWidget(btn, row, col)
                col += 1
                if col >= max_cols:
                    col = 0
                    row += 1
                    
            self.adjustSize()
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: refresh_grid failed: {e}\n{traceback.format_exc()}\n")

    def run_cmd(self, cmd_name):
        self.close()
        try:
            FreeCADGui.runCommand(cmd_name)
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: Failed to run command '{cmd_name}': {e}\n")

    def show_at_cursor(self):
        try:
            self.build_action_cache()
            self.refresh_grid()
            self.search_bar.clear()
            self.search_bar.setFocus()
            
            # Diagnostics: Dump all command names to a file in the workspace
            try:
                all_cmds = FreeCADGui.listCommands()
                sketcher_partdesign_cmds = [c for c in all_cmds if c.startswith("Sketcher_") or c.startswith("PartDesign_") or c.startswith("Part_") or c.startswith("Std_")]
                output_file = "c:/Users/abila/Desktop/hobby projects/FreeCAD ADDon/freecad_commands.txt"
                with open(output_file, "w") as f:
                    f.write("\n".join(sketcher_partdesign_cmds))
            except Exception as diag_err:
                FreeCAD.Console.PrintError(f"SKey Diagnostics Error: {diag_err}\n")
            
            pos = QtGui.QCursor.pos()
            self.move(pos.x() - 20, pos.y() - 15)
            self.show()
            self.raise_()
            self.activateWindow()
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: show_at_cursor failed: {e}\n{traceback.format_exc()}\n")

    def on_search_changed(self, text):
        try:
            if not text:
                self.results_list.hide()
                self.grid_container.show()
                self.adjustSize()
                return
                
            self.grid_container.hide()
            self.results_list.show()
            self.results_list.clear()
            
            query = text.lower()
            matches = []
            all_cmds = FreeCADGui.listCommands()
            
            for cmd_name in all_cmds:
                score = 0
                if query in cmd_name.lower():
                    score += 10
                    
                action = self.action_cache.get(cmd_name)
                action_text = ""
                action_tooltip = ""
                if action:
                    action_text = action.text().replace("&", "")
                    action_tooltip = action.toolTip()
                    if query in action_text.lower():
                        score += 15
                    if query in action_tooltip.lower():
                        score += 5
                        
                if score > 0:
                    matches.append((score, cmd_name, action_text, action_tooltip, action))
                    
            matches.sort(key=lambda x: (-x[0], x[1].lower()))
            
            for score, cmd_name, action_text, action_tooltip, action in matches[:12]:
                display_text = action_text if action_text else cmd_name.replace("_", " ")
                item_text = f"{display_text} ({cmd_name})"
                
                item = QtWidgets.QListWidgetItem()
                item.setText(item_text)
                item.setData(QtCore.Qt.UserRole, cmd_name)
                
                icon = get_command_icon(cmd_name, self.action_cache)
                if not icon.isNull():
                    item.setIcon(icon)
                    
                self.results_list.addItem(item)
                
            if self.results_list.count() > 0:
                self.results_list.setCurrentRow(0)
                
            self.adjustSize()
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: search failed: {e}\n")

    def on_result_clicked(self, item):
        cmd_name = item.data(QtCore.Qt.UserRole)
        if cmd_name:
            self.run_cmd(cmd_name)

    def on_customize(self):
        try:
            self.close()
            dialog = SKeyCustomizeDialog(FreeCADGui.getMainWindow())
            dialog.exec_()
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: on_customize failed: {e}\n{traceback.format_exc()}\n")

    def eventFilter(self, obj, event):
        try:
            if obj == self.search_bar and event.type() == QtCore.QEvent.KeyPress:
                key = event.key()
                if key == QtCore.Qt.Key_Down:
                    curr_row = self.results_list.currentRow()
                    if curr_row < self.results_list.count() - 1:
                        self.results_list.setCurrentRow(curr_row + 1)
                    return True
                elif key == QtCore.Qt.Key_Up:
                    curr_row = self.results_list.currentRow()
                    if curr_row > 0:
                        self.results_list.setCurrentRow(curr_row - 1)
                    return True
                elif key in (QtCore.Qt.Key_Return, QtCore.Qt.Key_Enter):
                    selected_item = self.results_list.currentItem()
                    if selected_item:
                        cmd_name = selected_item.data(QtCore.Qt.UserRole)
                        if cmd_name:
                            self.run_cmd(cmd_name)
                    return True
                elif key == QtCore.Qt.Key_Escape:
                    self.close()
                    return True
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: popup eventFilter error: {e}\n")
                
        return super().eventFilter(obj, event)


class SKeyCustomizeDialog(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Customize S-Key Shortcut Menu")
        self.resize(700, 500)
        
        # Premium light mode styling
        self.setStyleSheet("""
            QDialog {
                background-color: #f5f5f7;
                color: #1c1c1e;
            }
            QLabel {
                color: #1c1c1e;
                font-weight: 500;
            }
            QComboBox {
                background-color: #ffffff;
                border: 1px solid #d1d1d6;
                border-radius: 4px;
                padding: 4px 8px;
                color: #1c1c1e;
            }
            QListWidget {
                background-color: #ffffff;
                border: 1px solid #d1d1d6;
                border-radius: 6px;
                color: #1c1c1e;
            }
            QListWidget::item {
                padding: 6px;
            }
            QListWidget::item:hover {
                background-color: #e5e5ea;
            }
            QListWidget::item:selected {
                background-color: #007aff;
                color: #ffffff;
            }
            QLineEdit {
                background-color: #ffffff;
                border: 1px solid #d1d1d6;
                border-radius: 4px;
                padding: 4px 8px;
                color: #1c1c1e;
            }
            QPushButton {
                background-color: #ffffff;
                border: 1px solid #d1d1d6;
                border-radius: 4px;
                padding: 5px 12px;
                color: #1c1c1e;
            }
            QPushButton:hover {
                background-color: #e5e5ea;
            }
            QPushButton:pressed {
                background-color: #d1d1d6;
            }
            QPushButton[default="true"] {
                background-color: #007aff;
                color: #ffffff;
                border: 1px solid #007aff;
            }
            QPushButton[default="true"]:hover {
                background-color: #0062cc;
            }
        """)
        
        self.config = load_config()
        self.action_cache = {}
        
        try:
            main_win = FreeCADGui.getMainWindow()
            if main_win:
                for action in main_win.findChildren(QAction):
                    name = action.objectName()
                    if name:
                        self.action_cache[name] = action
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: CustomizeDialog action lookup failed: {e}\n")
                    
        # Layout
        main_layout = QtWidgets.QVBoxLayout(self)
        
        wb_layout = QtWidgets.QHBoxLayout()
        wb_layout.addWidget(QtWidgets.QLabel("Active Workbench:"))
        self.wb_combo = QtWidgets.QComboBox(self)
        wb_layout.addWidget(self.wb_combo)
        wb_layout.addStretch()
        main_layout.addLayout(wb_layout)
        
        content_layout = QtWidgets.QHBoxLayout()
        
        # Left Panel (Grid buttons)
        left_layout = QtWidgets.QVBoxLayout()
        left_layout.addWidget(QtWidgets.QLabel("Active Grid Tools:"))
        self.grid_list = QtWidgets.QListWidget(self)
        left_layout.addWidget(self.grid_list)
        
        left_btns = QtWidgets.QHBoxLayout()
        self.btn_up = QtWidgets.QPushButton("Move Up", self)
        self.btn_down = QtWidgets.QPushButton("Move Down", self)
        self.btn_remove = QtWidgets.QPushButton("Remove", self)
        
        self.btn_up.clicked.connect(self.move_up)
        self.btn_down.clicked.connect(self.move_down)
        self.btn_remove.clicked.connect(self.remove_item)
        
        left_btns.addWidget(self.btn_up)
        left_btns.addWidget(self.btn_down)
        left_btns.addWidget(self.btn_remove)
        left_layout.addLayout(left_btns)
        content_layout.addLayout(left_layout, 1)
        
        # Mid Panel (Arrow Button)
        mid_layout = QtWidgets.QVBoxLayout()
        self.btn_add = QtWidgets.QPushButton("◀ Add", self)
        self.btn_add.setToolTip("Add selected command to grid")
        self.btn_add.clicked.connect(self.add_item)
        mid_layout.addStretch()
        mid_layout.addWidget(self.btn_add)
        mid_layout.addStretch()
        content_layout.addLayout(mid_layout, 0)
        
        # Right Panel (Library)
        right_layout = QtWidgets.QVBoxLayout()
        right_layout.addWidget(QtWidgets.QLabel("Command Library:"))
        
        lib_filter_layout = QtWidgets.QHBoxLayout()
        self.lib_search = QtWidgets.QLineEdit(self)
        self.lib_search.setPlaceholderText("Search library...")
        self.lib_search.textChanged.connect(self.filter_library)
        lib_filter_layout.addWidget(self.lib_search, 2)
        
        self.lib_wb_filter = QtWidgets.QComboBox(self)
        self.lib_wb_filter.addItems(["All", "Sketcher", "PartDesign", "Part", "Assembly", "Standard (Std)", "Other"])
        self.lib_wb_filter.currentIndexChanged.connect(lambda idx: self.filter_library(self.lib_search.text()))
        lib_filter_layout.addWidget(self.lib_wb_filter, 1)
        right_layout.addLayout(lib_filter_layout)
        
        self.lib_list = QtWidgets.QListWidget(self)
        right_layout.addWidget(self.lib_list)
        content_layout.addLayout(right_layout, 1)
        
        main_layout.addLayout(content_layout)
        
        line = QtWidgets.QFrame(self)
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        main_layout.addWidget(line)
        
        bottom_layout = QtWidgets.QHBoxLayout()
        self.btn_defaults = QtWidgets.QPushButton("Restore Defaults", self)
        self.btn_defaults.clicked.connect(self.restore_defaults)
        self.btn_save = QtWidgets.QPushButton("Save Changes", self)
        self.btn_save.setDefault(True)
        self.btn_save.clicked.connect(self.save_and_close)
        self.btn_cancel = QtWidgets.QPushButton("Cancel", self)
        self.btn_cancel.clicked.connect(self.reject)
        
        bottom_layout.addWidget(self.btn_defaults)
        bottom_layout.addStretch()
        bottom_layout.addWidget(self.btn_save)
        bottom_layout.addWidget(self.btn_cancel)
        main_layout.addLayout(bottom_layout)
        
        try:
            self.init_workbenches()
            self.wb_combo.currentIndexChanged.connect(self.load_workbench_commands)
            self.init_library()
            self.load_workbench_commands()
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: CustomizeDialog init elements failed: {e}\n{traceback.format_exc()}\n")

    def init_workbenches(self):
        wbs = set(DEFAULT_WORKBENCH_COMMANDS.keys())
        wbs.update(self.config.keys())
        
        # Get active workbench name with Sketcher override
        wb = FreeCADGui.activeWorkbench()
        wb_name = wb.name() if wb else ""
        active_doc = FreeCADGui.ActiveDocument
        if active_doc:
            in_edit = active_doc.getInEdit()
            if in_edit:
                try:
                    module_name = getattr(in_edit, "Module", "")
                    type_name = in_edit.TypeId if hasattr(in_edit, "TypeId") else ""
                    if "Sketch" in type_name or module_name == "SketcherGui":
                        wb_name = "SketcherWorkbench"
                except Exception:
                    pass
                    
        if wb_name:
            wbs.add(wb_name)
            
        sorted_wbs = sorted(list(wbs))
        self.wb_combo.addItems(sorted_wbs)
        if wb_name in sorted_wbs:
            self.wb_combo.setCurrentText(wb_name)

    def init_library(self):
        self.all_commands = sorted(FreeCADGui.listCommands())
        self.filter_library("")

    def filter_library(self, filter_text):
        self.lib_list.clear()
        query = filter_text.lower()
        selected_filter = self.lib_wb_filter.currentText()
        
        for cmd_name in self.all_commands:
            # Filter by workbench prefix if not "All"
            if selected_filter != "All":
                if selected_filter == "Standard (Std)":
                    if not cmd_name.startswith("Std_"):
                        continue
                elif selected_filter == "Other":
                    if any(cmd_name.startswith(p) for p in ["Sketcher_", "PartDesign_", "Part_", "Assembly_", "Std_"]):
                        continue
                else:
                    prefix = selected_filter + "_"
                    if not cmd_name.startswith(prefix):
                        continue
            
            action = self.action_cache.get(cmd_name)
            action_text = action.text().replace("&", "") if action else ""
            if query and query not in cmd_name.lower() and query not in action_text.lower():
                continue
            display = f"{action_text} ({cmd_name})" if action_text else cmd_name
            item = QtWidgets.QListWidgetItem(display)
            item.setData(QtCore.Qt.UserRole, cmd_name)
            
            icon = get_command_icon(cmd_name, self.action_cache)
            if not icon.isNull():
                item.setIcon(icon)
                
            self.lib_list.addItem(item)

    def load_workbench_commands(self):
        self.grid_list.clear()
        wb_name = self.wb_combo.currentText()
        commands = self.config.get(wb_name, DEFAULT_WORKBENCH_COMMANDS.get(wb_name, DEFAULT_COMMANDS))
        for cmd_name in commands:
            action = self.action_cache.get(cmd_name)
            action_text = action.text().replace("&", "") if action else ""
            display = f"{action_text} ({cmd_name})" if action_text else cmd_name
            item = QtWidgets.QListWidgetItem(display)
            item.setData(QtCore.Qt.UserRole, cmd_name)
            
            icon = get_command_icon(cmd_name, self.action_cache)
            if not icon.isNull():
                item.setIcon(icon)
                
            self.grid_list.addItem(item)

    def move_up(self):
        curr_row = self.grid_list.currentRow()
        if curr_row > 0:
            item = self.grid_list.takeItem(curr_row)
            self.grid_list.insertItem(curr_row - 1, item)
            self.grid_list.setCurrentRow(curr_row - 1)

    def move_down(self):
        curr_row = self.grid_list.currentRow()
        if curr_row >= 0 and curr_row < self.grid_list.count() - 1:
            item = self.grid_list.takeItem(curr_row)
            self.grid_list.insertItem(curr_row + 1, item)
            self.grid_list.setCurrentRow(curr_row + 1)

    def remove_item(self):
        curr_row = self.grid_list.currentRow()
        if curr_row >= 0:
            self.grid_list.takeItem(curr_row)

    def add_item(self):
        lib_item = self.lib_list.currentItem()
        if not lib_item:
            return
        cmd_name = lib_item.data(QtCore.Qt.UserRole)
        # Prevent duplicates in the shortcut list
        for i in range(self.grid_list.count()):
            if self.grid_list.item(i).data(QtCore.Qt.UserRole) == cmd_name:
                return
        action = self.action_cache.get(cmd_name)
        action_text = action.text().replace("&", "") if action else ""
        display = f"{action_text} ({cmd_name})" if action_text else cmd_name
        item = QtWidgets.QListWidgetItem(display)
        item.setData(QtCore.Qt.UserRole, cmd_name)
        
        icon = get_command_icon(cmd_name, self.action_cache)
        if not icon.isNull():
            item.setIcon(icon)
            
        self.grid_list.addItem(item)
        self.grid_list.setCurrentRow(self.grid_list.count() - 1)

    def restore_defaults(self):
        wb_name = self.wb_combo.currentText()
        if wb_name in DEFAULT_WORKBENCH_COMMANDS:
            self.config[wb_name] = DEFAULT_WORKBENCH_COMMANDS[wb_name].copy()
        else:
            self.config[wb_name] = DEFAULT_COMMANDS.copy()
        self.load_workbench_commands()

    def save_and_close(self):
        wb_name = self.wb_combo.currentText()
        commands = []
        for i in range(self.grid_list.count()):
            cmd = self.grid_list.item(i).data(QtCore.Qt.UserRole)
            commands.append(cmd)
        self.config[wb_name] = commands
        save_config(self.config)
        self.accept()


# Event Filter and Command Registration
_popup_instance = None
_event_filter = None

class SKeyEventFilter(QtCore.QObject):
    def eventFilter(self, obj, event):
        try:
            if event.type() == QtCore.QEvent.KeyPress:
                if event.key() == QtCore.Qt.Key_S and event.modifiers() == QtCore.Qt.NoModifier:
                    focused = QtWidgets.QApplication.focusWidget()
                    is_input = False
                    if focused:
                        try:
                            class_name = focused.metaObject().className()
                            if any(x in class_name for x in ["LineEdit", "TextEdit", "SpinBox", "ComboBox", "Console"]):
                                is_input = True
                        except Exception:
                            pass
                            
                    if not is_input:
                        show_popup()
                        return True # Consume key event
        except Exception as e:
            FreeCAD.Console.PrintError(f"SKey: Event filter execution failed: {e}\n{traceback.format_exc()}\n")
        return super().eventFilter(obj, event)

def show_popup():
    global _popup_instance
    try:
        main_win = FreeCADGui.getMainWindow()
        if not main_win:
            FreeCAD.Console.PrintError("SKey: Main window not ready.\n")
            return
        if _popup_instance is None:
            _popup_instance = SKeyPopupWidget(main_win)
            
        if _popup_instance.isVisible():
            _popup_instance.close()
        else:
            _popup_instance.show_at_cursor()
    except Exception as e:
        FreeCAD.Console.PrintError(f"SKey: show_popup failed: {e}\n{traceback.format_exc()}\n")

def setup_shortcut():
    global _event_filter
    try:
        qapp = QtWidgets.QApplication.instance()
        if qapp and _event_filter is None:
            _event_filter = SKeyEventFilter(qapp)
            qapp.installEventFilter(_event_filter)
            FreeCAD.Console.PrintLog("SKey: Global event filter registered.\n")
    except Exception as e:
        FreeCAD.Console.PrintError(f"SKey: setup_shortcut failed: {e}\n{traceback.format_exc()}\n")

def init_skey():
    try:
        qapp = QtWidgets.QApplication.instance()
        if qapp:
            setup_shortcut()
        else:
            QtCore.QTimer.singleShot(500, init_skey)
    except Exception as e:
        FreeCAD.Console.PrintError(f"SKey: init_skey failed: {e}\n{traceback.format_exc()}\n")


# FreeCAD Command Wrapper
class SKeyCommand:
    def GetResources(self):
        return {
            'Pixmap': 'Std_Undo',
            'MenuText': 'S-Key Menu',
            'ToolTip': 'Show context-sensitive tool menu',
            'Shortcut': 'S'
        }

    def Activated(self):
        show_popup()

    def IsActive(self):
        return True

# Register with FreeCADGui
try:
    FreeCADGui.addCommand('SKey_Popup', SKeyCommand())
except Exception as e:
    FreeCAD.Console.PrintError(f"SKey: Command registration failed: {e}\n")
