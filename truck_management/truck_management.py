"""
Truck Management Module GUI for Logistics & Transportation Analytics.
Provides lists, form entries, search capabilities, and CRUD options.
Uses CustomTkinter and a styled ttk.Treeview.
"""

import os
import sys
import logging
from tkinter import messagebox, ttk
import tkinter as tk

# Set up project path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

import customtkinter as ctk

# Import validation and data services
try:
    from truck_management.validation import validate_truck_profile
    from truck_management.truck_service import (
        get_all_trucks,
        get_truck_by_id,
        add_truck,
        update_truck,
        delete_truck,
        search_trucks
    )
except (ModuleNotFoundError, ImportError):
    from validation import validate_truck_profile
    from truck_service import (
        get_all_trucks,
        get_truck_by_id,
        add_truck,
        update_truck,
        delete_truck,
        search_trucks
    )

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Configure CustomTkinter default themes
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class ViewTruckWindow(ctk.CTkToplevel):
    """
    A read-only detail popup window that summarizes a truck's current profile.
    """
    def __init__(self, parent, truck):
        super().__init__(parent)
        
        self.title(f"Truck Profile Details - {truck['truck_id']}")
        self.geometry("450x520")
        self.resizable(False, False)
        
        # Keep window on top (modal behavior)
        self.transient(parent)
        self.grab_set()
        
        # Configure layout grids
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Main Frame
        self.main_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="#0f172a") # Slate-900
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(1, weight=2)
        
        # Title Label
        self.title_label = ctk.CTkLabel(
            self.main_frame,
            text=f"TRUCK PROFILE: {truck['truck_id']}",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#60a5fa"
        )
        self.title_label.grid(row=0, column=0, columnspan=2, pady=(25, 20), sticky="ew")
        
        # Fields layout
        row_idx = 1
        fields = [
            ("Truck ID:", truck["truck_id"]),
            ("Truck Number:", truck["truck_number"]),
            ("Truck Type:", truck["truck_type"]),
            ("Capacity (Tons):", f"{truck['capacity']} Tons"),
            ("Fuel Type:", truck["fuel_type"]),
            ("Truck Status:", truck["truck_status"])
        ]
        
        for lbl_txt, val_txt in fields:
            lbl = ctk.CTkLabel(
                self.main_frame,
                text=lbl_txt,
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                text_color="#94a3b8",
                anchor="w"
            )
            lbl.grid(row=row_idx, column=0, padx=25, pady=8, sticky="w")
            
            val = ctk.CTkLabel(
                self.main_frame,
                text=val_txt,
                font=ctk.CTkFont(family="Segoe UI", size=13),
                text_color="#f8fafc",
                anchor="w"
            )
            val.grid(row=row_idx, column=1, padx=10, pady=8, sticky="w")
            
            # Highlight status color
            if lbl_txt == "Truck Status:":
                status_colors = {
                    "Available": "#10b981",
                    "On Trip": "#3b82f6",
                    "Under Maintenance": "#f59e0b",
                    "Out of Service": "#ef4444"
                }
                val.configure(text_color=status_colors.get(val_txt, "#ffffff"), font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"))
                
            row_idx += 1
            
        # Close Button
        self.close_button = ctk.CTkButton(
            self.main_frame,
            text="Close Details",
            fg_color="#334155",
            hover_color="#475569",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.destroy
        )
        self.close_button.grid(row=row_idx, column=0, columnspan=2, pady=(30, 20), padx=25, sticky="ew")


class TruckManagementFrame(ctk.CTkFrame):
    """
    Main Truck Management layout frame. Contains Search Bar, Treeview Table,
    and Form Editor for truck profiles.
    """
    def __init__(self, parent, controller=None):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # Selected Truck ID reference
        self.selected_truck_id = None
        self._all_loaded_trucks = []
        
        self._build_style()
        self._build_search_bar()
        self._build_main_split_layout()
        
        # Populate initial list
        self.refresh_list()
        self.clear_form()
        
    def _build_style(self):
        """Sets up Treeview styling to match the dark CustomTkinter theme."""
        style = ttk.Style()
        style.theme_use("default")
        
        style.configure(
            "Treeview",
            background="#1e293b",       # Slate-800
            foreground="#e2e8f0",       # Slate-200
            rowheight=30,
            fieldbackground="#1e293b",
            borderwidth=0,
            font=("Segoe UI", 11)
        )
        
        style.map(
            "Treeview",
            background=[("selected", "#2563eb")], # Blue-600
            foreground=[("selected", "#ffffff")]
        )
        
        style.configure(
            "Treeview.Heading",
            background="#0f172a",       # Slate-900
            foreground="#ffffff",
            relief="flat",
            font=("Segoe UI", 11, "bold")
        )
        
        style.map(
            "Treeview.Heading",
            background=[("active", "#1e3a8a")] # Dark Blue
        )

    def _build_search_bar(self):
        """Builds the top toolbar panel with search criteria controls."""
        self.top_pane = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f172a", height=65) # Slate-900
        self.top_pane.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        self.top_pane.grid_columnconfigure(5, weight=1)
        
        # Section Title
        self.title_label = ctk.CTkLabel(
            self.top_pane,
            text="Truck Fleet Directory",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#60a5fa"
        )
        self.title_label.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Search criteria label
        self.search_label = ctk.CTkLabel(
            self.top_pane,
            text="Search by Truck ID:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.search_label.grid(row=0, column=1, padx=(10, 5), pady=15, sticky="e")
        
        # Search ID input field
        self.search_entry = ctk.CTkEntry(
            self.top_pane,
            width=150,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.search_entry.grid(row=0, column=2, padx=5, pady=15, sticky="w")
        
        # Truck Status criteria label
        self.status_filter_label = ctk.CTkLabel(
            self.top_pane,
            text="Truck Status:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.status_filter_label.grid(row=0, column=3, padx=(15, 5), pady=15, sticky="e")
        
        # Truck Status filter dropdown CTkOptionMenu
        self.status_filter_menu = ctk.CTkOptionMenu(
            self.top_pane,
            values=["All", "Available", "On Trip", "Under Maintenance", "Out of Service"],
            width=150,
            height=32,
            command=self.handle_status_filter_change
        )
        self.status_filter_menu.grid(row=0, column=4, padx=5, pady=15, sticky="w")
        self.status_filter_menu.set("All")
        
        # Toolbar actions frame
        self.search_btns = ctk.CTkFrame(self.top_pane, fg_color="transparent")
        self.search_btns.grid(row=0, column=6, padx=(10, 20), pady=15, sticky="e")
        
        # Search Button
        self.search_btn = ctk.CTkButton(
            self.search_btns,
            text="Search Button",
            width=100,
            height=32,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_search
        )
        self.search_btn.pack(side="left", padx=5)
        
        # Refresh Button
        self.refresh_btn = ctk.CTkButton(
            self.search_btns,
            text="Refresh Button",
            width=110,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_refresh
        )
        self.refresh_btn.pack(side="left", padx=5)

    def _build_main_split_layout(self):
        """Constructs the two-column split layout for Table (left) and Form (right)."""
        self.split_container = ctk.CTkFrame(self, fg_color="transparent")
        self.split_container.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        
        # Column configuration: Left (table) gets more weight than Right (editor form)
        self.split_container.grid_columnconfigure(0, weight=4, minsize=460)
        self.split_container.grid_columnconfigure(1, weight=3, minsize=380)
        self.split_container.grid_rowconfigure(0, weight=1)
        
        # Left Panel (Table container)
        self.table_frame = ctk.CTkFrame(self.split_container, corner_radius=10, fg_color="#0f172a")
        self.table_frame.grid(row=0, column=0, padx=(0, 10), pady=0, sticky="nsew")
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(0, weight=1)
        
        self._build_treeview_table()
        
        # Right Panel (Form Editor container)
        self.form_frame = ctk.CTkScrollableFrame(self.split_container, corner_radius=10, label_text="Truck Details Profile", label_font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), label_text_color="#60a5fa")
        self.form_frame.grid(row=0, column=1, padx=(10, 0), pady=0, sticky="nsew")
        self.form_frame.grid_columnconfigure(0, weight=1)
        self.form_frame.grid_columnconfigure(1, weight=1)
        
        self._build_editor_form()

    def _build_treeview_table(self):
        """Builds the styled table listing all truck columns including Actions."""
        columns = ("truck_id", "truck_number", "truck_type", "capacity", "fuel_type", "truck_status", "actions")
        
        self.tree = ttk.Treeview(self.table_frame, columns=columns, show="headings", selectmode="browse")
        
        # Headings
        self.tree.heading("truck_id", text="Truck ID")
        self.tree.heading("truck_number", text="Truck Number")
        self.tree.heading("truck_type", text="Truck Type")
        self.tree.heading("capacity", text="Capacity (T)")
        self.tree.heading("fuel_type", text="Fuel Type")
        self.tree.heading("truck_status", text="Status")
        self.tree.heading("actions", text="Actions")
        
        # Column alignments
        self.tree.column("truck_id", width=80, anchor="center")
        self.tree.column("truck_number", width=120, anchor="center")
        self.tree.column("truck_type", width=110, anchor="w")
        self.tree.column("capacity", width=95, anchor="center")
        self.tree.column("fuel_type", width=95, anchor="center")
        self.tree.column("truck_status", width=105, anchor="center")
        self.tree.column("actions", width=90, anchor="center")
        
        # Vertical scrollbar
        self.vsb = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.vsb.set)
        
        # Placement
        self.tree.grid(row=0, column=0, padx=(15, 0), pady=15, sticky="nsew")
        self.vsb.grid(row=0, column=1, padx=(0, 15), pady=15, sticky="ns")
        
        # Bind row selection event
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)

    def _build_editor_form(self):
        """Constructs fields inputs and control buttons for adding/editing trucks."""
        row_idx = 0
        
        # --- Field 1: Truck ID (Disabled) ---
        self.lbl_id = self._create_form_label("Truck ID", row_idx, 0)
        self.entry_id = ctk.CTkEntry(self.form_frame, height=32, state="disabled")
        self.entry_id.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 2: Truck Number (Required) ---
        self.lbl_number = self._create_form_label("Truck Number *", row_idx, 0)
        self.entry_number = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_number.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 3: Truck Type (Required) ---
        self.lbl_type = self._create_form_label("Truck Type *", row_idx, 0)
        self.entry_type = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_type.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 4: Capacity (Required) ---
        self.lbl_capacity = self._create_form_label("Capacity (Tons) *", row_idx, 0)
        self.entry_capacity = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_capacity.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 5: Fuel Type (Required) ---
        self.lbl_fuel = self._create_form_label("Fuel Type *", row_idx, 0)
        self.menu_fuel = ctk.CTkOptionMenu(
            self.form_frame,
            values=["Diesel", "Petrol", "CNG", "Electric"],
            height=32
        )
        self.menu_fuel.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.menu_fuel.set("Diesel")
        row_idx += 1
        
        # --- Field 6: Truck Status (Required) ---
        self.lbl_status = self._create_form_label("Truck Status *", row_idx, 0)
        self.menu_status = ctk.CTkOptionMenu(
            self.form_frame,
            values=["Available", "On Trip", "Under Maintenance", "Out of Service"],
            height=32
        )
        self.menu_status.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.menu_status.set("Available")
        row_idx += 1
        
        # --- Action Buttons Layout Grid ---
        self.actions_pane = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.actions_pane.grid(row=row_idx, column=0, columnspan=2, padx=10, pady=(20, 10), sticky="ew")
        self.actions_pane.grid_columnconfigure((0, 1), weight=1, uniform="ctrl_buttons")
        row_idx += 1
        
        # Add Truck Button
        self.btn_add = ctk.CTkButton(
            self.actions_pane,
            text="Add Truck",
            fg_color="#0f766e",        # Teal-700
            hover_color="#0d9488",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_add
        )
        self.btn_add.grid(row=0, column=0, padx=(0, 5), pady=5, sticky="ew")
        
        # Update Details Button
        self.btn_update = ctk.CTkButton(
            self.actions_pane,
            text="Update Details",
            fg_color="#2563eb",        # Blue-600
            hover_color="#1d4ed8",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_update
        )
        self.btn_update.grid(row=0, column=1, padx=(5, 0), pady=5, sticky="ew")
        
        # Delete Truck Button
        self.btn_delete = ctk.CTkButton(
            self.actions_pane,
            text="Delete Truck",
            fg_color="#ef4444",        # Red-500
            hover_color="#dc2626",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_delete
        )
        self.btn_delete.grid(row=1, column=0, padx=(0, 5), pady=5, sticky="ew")
        
        # View Details Button (New requirement)
        self.btn_view = ctk.CTkButton(
            self.actions_pane,
            text="View Truck",
            fg_color="#3b82f6",        # Blue-500
            hover_color="#2563eb",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_view_details
        )
        self.btn_view.grid(row=1, column=1, padx=(5, 0), pady=5, sticky="ew")
        
        # Clear Form Button
        self.btn_clear = ctk.CTkButton(
            self.form_frame,
            text="Clear Form",
            fg_color="#334155",        # Slate-700
            hover_color="#475569",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.clear_form
        )
        self.btn_clear.grid(row=row_idx, column=0, columnspan=2, padx=10, pady=(5, 15), sticky="ew")

    def _create_form_label(self, text, row, col):
        lbl = ctk.CTkLabel(
            self.form_frame,
            text=text,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            anchor="w"
        )
        lbl.grid(row=row, column=col, padx=10, pady=6, sticky="w")
        return lbl

    def populate_form(self, truck):
        """Populates form controls with the values of the selected truck."""
        self.clear_form(clear_table_selection=False)
        
        self.selected_truck_id = truck["truck_id"]
        
        # Update truck ID
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, "end")
        self.entry_id.insert(0, truck["truck_id"])
        self.entry_id.configure(state="disabled")
        
        # Populate simple entries
        self.entry_number.insert(0, truck.get("truck_number", ""))
        self.entry_type.insert(0, truck.get("truck_type", ""))
        self.entry_capacity.insert(0, truck.get("capacity", ""))
        
        # Option menus
        self.menu_fuel.set(truck.get("fuel_type", "Diesel") or "Diesel")
        status_val = truck.get("truck_status", "Available") or "Available"
        self.menu_status.set(status_val)
        
        # Mode rules: Existing Truck Mode
        self.btn_add.configure(state="disabled")
        
        # Lock editability if truck is currently On Trip
        if str(status_val).strip().title() == "On Trip":
            self.entry_number.configure(state="disabled")
            self.entry_type.configure(state="disabled")
            self.entry_capacity.configure(state="disabled")
            self.menu_fuel.configure(state="disabled")
            self.menu_status.configure(state="disabled")
            self.btn_update.configure(state="disabled")
        else:
            self.entry_number.configure(state="normal")
            self.entry_type.configure(state="normal")
            self.entry_capacity.configure(state="normal")
            self.menu_fuel.configure(state="normal")
            self.menu_status.configure(state="normal")
            self.btn_update.configure(state="normal")

    def clear_form(self, clear_table_selection=True):
        """Clears all form controls and resets options to default."""
        self.selected_truck_id = None
        
        if clear_table_selection:
            # Clear treeview selection highlight
            for item in self.tree.selection():
                self.tree.selection_remove(item)
                
        # Re-enable input controls if previously locked
        self.entry_number.configure(state="normal")
        self.entry_type.configure(state="normal")
        self.entry_capacity.configure(state="normal")
        self.menu_fuel.configure(state="normal")
        self.menu_status.configure(state="normal")
        
        # Clear fields
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, "end")
        self.entry_id.configure(state="disabled")
        
        self.entry_number.delete(0, "end")
        self.entry_type.delete(0, "end")
        self.entry_capacity.delete(0, "end")
        
        # Reset default choices
        self.menu_fuel.set("Diesel")
        self.menu_status.set("Available")
        
        # New Truck Mode button states
        self.btn_add.configure(state="normal")
        self.btn_update.configure(state="disabled")

    def collect_form_data(self) -> dict:
        """Extracts data values from editor fields into a dictionary."""
        return {
            "truck_number": self.entry_number.get().strip(),
            "truck_type": self.entry_type.get().strip(),
            "capacity": self.entry_capacity.get().strip(),
            "fuel_type": self.menu_fuel.get(),
            "truck_status": self.menu_status.get()
        }

    # --- Event Handlers ---
    
    def on_row_select(self, event):
        selected_items = self.tree.selection()
        if not selected_items:
            return
            
        item_id = selected_items[0]
        row_values = self.tree.item(item_id, "values")
        if not row_values:
            return
            
        truck_id = row_values[0]
        truck = get_truck_by_id(truck_id)
        if truck:
            self.populate_form(truck)

    def handle_refresh(self):
        self.search_entry.delete(0, "end")
        self.refresh_list()
        self.clear_form()
        logger.info("Truck list refreshed successfully.")

    def handle_status_filter_change(self, selected_status):
        query_id = self.search_entry.get().strip()
        if query_id:
            # Query truck ID and apply status filter
            results = search_trucks(query_id)
            if selected_status != "All":
                results = [t for t in results if str(t.get("truck_status", "")).strip().title() == selected_status.strip().title()]
                
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            for t in results:
                self.tree.insert("", "end", values=(
                    t["truck_id"],
                    t["truck_number"],
                    t["truck_type"],
                    t["capacity"],
                    t["fuel_type"],
                    t["truck_status"],
                    "View/Edit"
                ))
        else:
            # Filter from local cache
            filtered = getattr(self, "_all_loaded_trucks", [])
            if selected_status != "All":
                filtered = [t for t in filtered if str(t.get("truck_status", "")).strip().title() == selected_status.strip().title()]
                
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            for t in filtered:
                self.tree.insert("", "end", values=(
                    t["truck_id"],
                    t["truck_number"],
                    t["truck_type"],
                    t["capacity"],
                    t["fuel_type"],
                    t["truck_status"],
                    "View/Edit"
                ))

    def handle_search(self):
        query_id = self.search_entry.get().strip()
        status_filter = self.status_filter_menu.get() if hasattr(self, "status_filter_menu") else "All"
        
        if not query_id:
            # Apply status filter to all loaded trucks
            filtered = getattr(self, "_all_loaded_trucks", [])
            if status_filter != "All":
                filtered = [t for t in filtered if str(t.get("truck_status", "")).strip().title() == status_filter.strip().title()]
                
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            for t in filtered:
                self.tree.insert("", "end", values=(
                    t["truck_id"],
                    t["truck_number"],
                    t["truck_type"],
                    t["capacity"],
                    t["fuel_type"],
                    t["truck_status"],
                    "View/Edit"
                ))
            return
            
        results = search_trucks(query_id)
        if status_filter != "All":
            results = [t for t in results if str(t.get("truck_status", "")).strip().title() == status_filter.strip().title()]
            
        # Clear current rows
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Load results
        if not results:
            messagebox.showinfo("No Results", f"No truck found matching the specified filters.", parent=self)
        else:
            for t in results:
                self.tree.insert("", "end", values=(
                    t["truck_id"],
                    t["truck_number"],
                    t["truck_type"],
                    t["capacity"],
                    t["fuel_type"],
                    t["truck_status"],
                    "View/Edit"
                ))
            # Pre-select result
            children = self.tree.get_children()
            if children:
                self.tree.selection_set(children[0])

    def refresh_list(self):
        """Reloads the Treeview table with all records from truck_service asynchronously."""
        import threading
        
        # Clear items
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Add a temporary loading row
        loading_id = self.tree.insert("", "end", values=("Loading...", "Gathering data...", "", "", "", "", ""))
        
        def worker():
            try:
                trucks = get_all_trucks()
                self._all_loaded_trucks = trucks
                
                def gui_update():
                    if not self.winfo_exists():
                        return
                    try:
                        self.tree.delete(loading_id)
                    except Exception:
                        pass
                    
                    status_filter = self.status_filter_menu.get() if hasattr(self, "status_filter_menu") else "All"
                    filtered = trucks
                    if status_filter != "All":
                        filtered = [t for t in trucks if str(t.get("truck_status", "")).strip().title() == status_filter.strip().title()]
                        
                    for t in filtered:
                        self.tree.insert("", "end", values=(
                            t["truck_id"],
                            t["truck_number"],
                            t["truck_type"],
                            t["capacity"],
                            t["fuel_type"],
                            t["truck_status"],
                            "View/Edit"
                        ))
                
                self.after(0, gui_update)
            except Exception as e:
                logger.error(f"Error refreshing truck list: {e}")
                def gui_error():
                    if not self.winfo_exists():
                        return
                    try:
                        self.tree.delete(loading_id)
                    except Exception:
                        pass
                    self.tree.insert("", "end", values=("Error", "Failed to load data", "", "", "", "", ""))
                self.after(0, gui_error)
                
        threading.Thread(target=worker, daemon=True).start()

    def handle_add(self):
        # Enforce New Truck Mode Duplicate Protection
        if self.selected_truck_id is not None:
            messagebox.showerror("Operation Error", "Please clear the form before adding a new truck.", parent=self)
            self.btn_add.configure(state="disabled")
            return
            
        form_data = self.collect_form_data()
        
        # Validate data
        is_valid, err_msg = validate_truck_profile(form_data)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        # Add to datastore
        success, message, new_id = add_truck(form_data)
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            self.clear_form()
            # Disable Add and Update buttons as requested after successful addition
            self.btn_add.configure(state="disabled")
            self.btn_update.configure(state="disabled")
        else:
            messagebox.showerror("Database Error", message, parent=self)

    def handle_update(self):
        if not self.selected_truck_id:
            messagebox.showwarning("Selection Error", "⚠️ Please select a truck from the list to update.", parent=self)
            return
            
        truck = get_truck_by_id(self.selected_truck_id)
        if truck and str(truck.get("truck_status", "")).strip().title() == "On Trip":
            messagebox.showwarning("Update Prohibited", "Truck is currently on an active trip and cannot be edited.", parent=self)
            return
            
        form_data = self.collect_form_data()
        
        # Validate data
        is_valid, err_msg = validate_truck_profile(form_data)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        # Update record
        success, message = update_truck(self.selected_truck_id, form_data)
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            
            # Keep focus on updated item
            for item in self.tree.get_children():
                if self.tree.item(item, "values")[0] == self.selected_truck_id:
                    self.tree.selection_set(item)
                    break
        else:
            if "Truck is currently on an active trip and cannot be edited." in message:
                messagebox.showwarning("Update Prohibited", message, parent=self)
            else:
                messagebox.showerror("Database Error", message, parent=self)

    def handle_delete(self):
        if not self.selected_truck_id:
            messagebox.showwarning("Selection Error", "⚠️ Please select a truck from the list to delete.", parent=self)
            return
            
        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to permanently delete Truck '{self.selected_truck_id}'?",
            parent=self
        )
        if not confirm:
            return
            
        success, message = delete_truck(self.selected_truck_id)
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            self.clear_form()
        else:
            messagebox.showerror("Database Error", message, parent=self)

    def handle_view_details(self):
        # Determine target ID
        target_id = self.selected_truck_id
        
        # If no selected item via form reference, check active row select in treeview
        if not target_id:
            selected_items = self.tree.selection()
            if selected_items:
                row_values = self.tree.item(selected_items[0], "values")
                if row_values:
                    target_id = row_values[0]
                    
        if not target_id:
            messagebox.showwarning("Selection Error", "⚠️ Please select a truck from the list to view.", parent=self)
            return
            
        truck = get_truck_by_id(target_id)
        if truck:
            ViewTruckWindow(self, truck)
        else:
            messagebox.showerror("Error", "❌ Truck ID not found.", parent=self)


class TruckManagementApp(ctk.CTk):
    """
    Main application wrapper when executing Truck Management standalone.
    """
    def __init__(self):
        super().__init__()
        self.title("Logistics Analytics System - Truck Fleet Management")
        self.geometry("980x660")
        
        # Center the window
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        # Load frame
        self.mgmt_frame = TruckManagementFrame(self)
        self.mgmt_frame.pack(fill="both", expand=True, padx=10, pady=10)


if __name__ == "__main__":
    try:
        app = TruckManagementApp()
        app.mainloop()
    except Exception as e:
        logger.critical(f"Truck Management standalone crash: {e}", exc_info=True)
        sys.exit(1)
