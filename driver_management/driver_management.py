"""
Driver Management Module GUI for Logistics & Transportation Analytics.
Delivers a professional corporate interface with list, form fields, and search functionality.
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

# pyrefly: ignore [missing-import]
import customtkinter as ctk

# Import validation and data services
try:
    from driver_management.validation import validate_driver_profile
    from driver_management.driver_service import (
        get_all_drivers,
        get_driver_by_id,
        add_driver,
        update_driver,
        delete_driver,
        search_drivers
    )
except (ModuleNotFoundError, ImportError):
    from validation import validate_driver_profile
    from driver_service import (
        get_all_drivers,
        get_driver_by_id,
        add_driver,
        update_driver,
        delete_driver,
        search_drivers
    )

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Configure CustomTkinter default themes
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class DriverManagementFrame(ctk.CTkFrame):
    """
    Main Driver Management layout frame. Contains Search Bar, Treeview Table,
    and Form Editor for driver profiles.
    """
    def __init__(self, parent, controller=None):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # Selected Driver ID reference
        self.selected_driver_id = None
        self._all_loaded_drivers = []
        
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
        
        # Configure overall Treeview colors
        style.configure(
            "Treeview",
            background="#1e293b",       # Slate-800
            foreground="#e2e8f0",       # Slate-200
            rowheight=30,
            fieldbackground="#1e293b",
            borderwidth=0,
            font=("Segoe UI", 11)
        )
        
        # Selected Row highlight styling
        style.map(
            "Treeview",
            background=[("selected", "#2563eb")], # Blue-600
            foreground=[("selected", "#ffffff")]
        )
        
        # Header layout and background styling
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
        """Builds the top dashboard pane with search, refresh, and title."""
        self.top_pane = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f172a", height=65) # Slate-900
        self.top_pane.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        
        # Column weights
        self.top_pane.grid_columnconfigure(5, weight=1)
        
        # Icon / Title Label
        self.title_label = ctk.CTkLabel(
            self.top_pane,
            text="Driver Fleet Directory",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#60a5fa"
        )
        self.title_label.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Search Entry Label
        self.search_label = ctk.CTkLabel(
            self.top_pane,
            text="Driver ID:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.search_label.grid(row=0, column=1, padx=(10, 5), pady=15, sticky="e")
        
        # Search Entry
        self.search_entry = ctk.CTkEntry(
            self.top_pane,
            width=150,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.search_entry.grid(row=0, column=2, padx=5, pady=15, sticky="w")

        # Driver Status Filter Label
        self.status_filter_label = ctk.CTkLabel(
            self.top_pane,
            text="Driver Status:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.status_filter_label.grid(row=0, column=3, padx=(15, 5), pady=15, sticky="e")

        # Driver Status Filter OptionMenu dropdown
        self.status_filter_menu = ctk.CTkOptionMenu(
            self.top_pane,
            values=["All", "Available", "On Trip", "Inactive", "Leave"],
            width=120,
            height=32,
            command=self.handle_status_filter_change
        )
        self.status_filter_menu.grid(row=0, column=4, padx=5, pady=15, sticky="w")
        self.status_filter_menu.set("All")
        
        # Button frame
        self.search_btns = ctk.CTkFrame(self.top_pane, fg_color="transparent")
        self.search_btns.grid(row=0, column=6, padx=(10, 20), pady=15, sticky="e")
        
        # Search Button
        self.search_btn = ctk.CTkButton(
            self.search_btns,
            text="Search ID",
            width=90,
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
            text="Refresh List",
            width=90,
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
        self.split_container.grid_columnconfigure(0, weight=3, minsize=420)
        self.split_container.grid_columnconfigure(1, weight=2, minsize=380)
        self.split_container.grid_rowconfigure(0, weight=1)
        
        # Left Panel (Table container)
        self.table_frame = ctk.CTkFrame(self.split_container, corner_radius=10, fg_color="#0f172a")
        self.table_frame.grid(row=0, column=0, padx=(0, 10), pady=0, sticky="nsew")
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(0, weight=1)
        
        self._build_treeview_table()
        
        # Right Panel (Form Editor container)
        self.form_frame = ctk.CTkScrollableFrame(self.split_container, corner_radius=10, label_text="Driver Profile Details", label_font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), label_text_color="#60a5fa")
        self.form_frame.grid(row=0, column=1, padx=(10, 0), pady=0, sticky="nsew")
        self.form_frame.grid_columnconfigure(0, weight=1)
        self.form_frame.grid_columnconfigure(1, weight=1)
        
        self._build_editor_form()

    def _build_treeview_table(self):
        """Builds and mounts the styled ttk.Treeview table and scrollbar."""
        # Columns
        columns = ("driver_id", "name", "mobile", "license_no", "status")
        
        # Treeview object
        self.tree = ttk.Treeview(self.table_frame, columns=columns, show="headings", selectmode="browse")
        
        # Heading declarations
        self.tree.heading("driver_id", text="Driver ID")
        self.tree.heading("name", text="Driver Name")
        self.tree.heading("mobile", text="Mobile Number")
        self.tree.heading("license_no", text="License No")
        self.tree.heading("status", text="Status")
        
        # Column size alignments
        self.tree.column("driver_id", width=80, anchor="center")
        self.tree.column("name", width=140, anchor="w")
        self.tree.column("mobile", width=110, anchor="center")
        self.tree.column("license_no", width=120, anchor="w")
        self.tree.column("status", width=95, anchor="center")
        
        # Vertical scrollbar
        self.vsb = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.vsb.set)
        
        # Mount elements in grid
        self.tree.grid(row=0, column=0, padx=(15, 0), pady=15, sticky="nsew")
        self.vsb.grid(row=0, column=1, padx=(0, 15), pady=15, sticky="ns")
        
        # Bind row selection event
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)

    def _build_editor_form(self):
        """Builds all form fields, input entries, OptionMenus, and action buttons."""
        row_idx = 0
        
        # --- Field 1: Driver ID (Disabled) ---
        self.lbl_id = self._create_form_label("Driver ID", row_idx, 0)
        self.entry_id = ctk.CTkEntry(self.form_frame, height=32, state="disabled")
        self.entry_id.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 2: Driver Name (Required) ---
        self.lbl_name = self._create_form_label("Driver Name *", row_idx, 0)
        self.entry_name = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_name.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 3: Mobile Number (Required) ---
        self.lbl_mobile = self._create_form_label("Mobile Number *", row_idx, 0)
        self.entry_mobile = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_mobile.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 4: Driving License Number (Required) ---
        self.lbl_license = self._create_form_label("License Number *", row_idx, 0)
        self.entry_license = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_license.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 5: Driver Status (Required) ---
        self.lbl_status = self._create_form_label("Driver Status *", row_idx, 0)
        self.menu_status = ctk.CTkOptionMenu(
            self.form_frame,
            values=["Available", "On Trip", "Inactive", "Leave"],
            height=32
        )
        self.menu_status.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.menu_status.set("Available")
        row_idx += 1
        
        # --- Field 6: Gender (Required) ---
        self.lbl_gender = self._create_form_label("Gender *", row_idx, 0)
        self.menu_gender = ctk.CTkOptionMenu(
            self.form_frame,
            values=["Male", "Female", "Other"],
            height=32
        )
        self.menu_gender.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.menu_gender.set("Male")
        row_idx += 1
        
        # --- Field 7: Age (Required) ---
        self.lbl_age = self._create_form_label("Age *", row_idx, 0)
        self.entry_age = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_age.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 8: Email (Required) ---
        self.lbl_email = self._create_form_label("Email Address *", row_idx, 0)
        self.entry_email = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_email.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 9: Address (Required) ---
        self.lbl_address = self._create_form_label("Address *", row_idx, 0)
        self.txt_address = ctk.CTkTextbox(self.form_frame, height=65, border_width=1, border_color="#334155")
        self.txt_address.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Action Buttons Grid ---
        self.actions_pane = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.actions_pane.grid(row=row_idx, column=0, columnspan=2, padx=10, pady=(20, 10), sticky="ew")
        self.actions_pane.grid_columnconfigure((0, 1), weight=1, uniform="ctrl_buttons")
        row_idx += 1
        
        # Add Driver Button
        self.btn_add = ctk.CTkButton(
            self.actions_pane,
            text="Add Driver",
            fg_color="#0f766e",        # Teal-700
            hover_color="#0d9488",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_add
        )
        self.btn_add.grid(row=0, column=0, padx=(0, 5), pady=5, sticky="ew")
        
        # Update Driver Button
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
        
        # Delete Driver Button
        self.btn_delete = ctk.CTkButton(
            self.actions_pane,
            text="Delete Driver",
            fg_color="#ef4444",        # Red-500
            hover_color="#dc2626",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_delete
        )
        self.btn_delete.grid(row=1, column=0, padx=(0, 5), pady=5, sticky="ew")
        
        # Clear Form Button
        self.btn_clear = ctk.CTkButton(
            self.actions_pane,
            text="Clear Form",
            fg_color="#334155",        # Slate-700
            hover_color="#475569",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.clear_form
        )
        self.btn_clear.grid(row=1, column=1, padx=(5, 0), pady=5, sticky="ew")

    def _create_form_label(self, text, row, col):
        lbl = ctk.CTkLabel(
            self.form_frame,
            text=text,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            anchor="w"
        )
        lbl.grid(row=row, column=col, padx=10, pady=6, sticky="w")
        return lbl

    def populate_form(self, driver):
        """Populates form controls with the values of the selected driver."""
        self.clear_form(clear_table_selection=False)
        
        self.selected_driver_id = driver["driver_id"]
        status = driver.get("status", "Available") or "Available"
        
        # Update driver ID view
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, "end")
        self.entry_id.insert(0, driver["driver_id"])
        self.entry_id.configure(state="disabled")
        
        # Populate simple entry inputs
        self.entry_name.insert(0, driver.get("name", ""))
        self.entry_mobile.insert(0, driver.get("mobile", ""))
        self.entry_email.insert(0, driver.get("email", ""))
        self.entry_age.insert(0, driver.get("age", ""))
        self.entry_license.insert(0, driver.get("license_no", ""))
        
        # Populate option menus
        self.menu_status.set(status)
        self.menu_gender.set(driver.get("gender", "Male") or "Male")
        
        # Populate textbox
        self.txt_address.insert("0.0", driver.get("address", ""))
        
        # Mode rules: Existing Driver Mode
        self.btn_add.configure(state="disabled")
        
        if status.strip().title() == "On Trip":
            self.btn_update.configure(state="disabled")
            self.menu_status.configure(state="disabled")
        else:
            self.btn_update.configure(state="normal")
            self.menu_status.configure(state="normal")
        
    def clear_form(self, clear_table_selection=True):
        """Clears all inputs and resets options to default."""
        self.selected_driver_id = None
        
        if clear_table_selection:
            # Deselect row from Treeview
            for item in self.tree.selection():
                self.tree.selection_remove(item)
        
        # Clear normal fields
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, "end")
        self.entry_id.configure(state="disabled")
        
        self.entry_name.delete(0, "end")
        self.entry_mobile.delete(0, "end")
        self.entry_email.delete(0, "end")
        self.entry_age.delete(0, "end")
        self.entry_license.delete(0, "end")
        
        # Reset menus
        self.menu_status.set("Available")
        self.menu_status.configure(state="normal")
        self.menu_gender.set("Male")
        
        # Clear textbox
        self.txt_address.delete("0.0", "end")
        
        # New Driver Mode UI button states
        self.btn_add.configure(state="normal")
        self.btn_update.configure(state="disabled")

    def collect_form_data(self) -> dict:
        """Extracts data values from editor fields into a dictionary."""
        return {
            "name": self.entry_name.get().strip(),
            "mobile": self.entry_mobile.get().strip(),
            "email": self.entry_email.get().strip(),
            "address": self.txt_address.get("0.0", "end-1c").strip(),
            "gender": self.menu_gender.get(),
            "age": self.entry_age.get().strip(),
            "license_no": self.entry_license.get().strip(),
            "status": self.menu_status.get()
        }

    # --- Event Handlers ---
    
    def on_row_select(self, event):
        selected_items = self.tree.selection()
        if not selected_items:
            return
            
        # Get driver ID of the selected row
        item_id = selected_items[0]
        row_values = self.tree.item(item_id, "values")
        if not row_values:
            return
            
        driver_id = row_values[0]
        driver = get_driver_by_id(driver_id)
        if driver:
            self.populate_form(driver)

    def handle_refresh(self):
        self.search_entry.delete(0, "end")
        self.refresh_list()
        self.clear_form()
        logger.info("Driver list refreshed successfully.")

    def handle_status_filter_change(self, selected_status):
        query_id = self.search_entry.get().strip()
        if query_id:
            # Query driver ID and apply status filter
            results = search_drivers(query_id)
            if selected_status != "All":
                results = [d for d in results if str(d.get("status", "")).strip().title() == selected_status.strip().title()]
                
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            for d in results:
                self.tree.insert("", "end", values=(
                    d["driver_id"],
                    d["name"],
                    d["mobile"],
                    d["license_no"],
                    d["status"]
                ))
        else:
            # Filter from local cache
            filtered = getattr(self, "_all_loaded_drivers", [])
            if selected_status != "All":
                filtered = [d for d in filtered if str(d.get("status", "")).strip().title() == selected_status.strip().title()]
                
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            for d in filtered:
                self.tree.insert("", "end", values=(
                    d["driver_id"],
                    d["name"],
                    d["mobile"],
                    d["license_no"],
                    d["status"]
                ))

    def handle_search(self):
        query_id = self.search_entry.get().strip()
        status_filter = self.status_filter_menu.get() if hasattr(self, "status_filter_menu") else "All"
        
        if not query_id:
            # If search box is cleared and they click Search, apply status filter to all drivers
            filtered = getattr(self, "_all_loaded_drivers", [])
            if status_filter != "All":
                filtered = [d for d in filtered if str(d.get("status", "")).strip().title() == status_filter.strip().title()]
                
            for item in self.tree.get_children():
                self.tree.delete(item)
                
            for d in filtered:
                self.tree.insert("", "end", values=(
                    d["driver_id"],
                    d["name"],
                    d["mobile"],
                    d["license_no"],
                    d["status"]
                ))
            return
            
        results = search_drivers(query_id)
        if status_filter != "All":
            results = [d for d in results if str(d.get("status", "")).strip().title() == status_filter.strip().title()]
            
        # Clear current rows
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Load results
        if not results:
            messagebox.showinfo("No Results", f"No driver found matching the specified filters.", parent=self)
        else:
            for d in results:
                self.tree.insert("", "end", values=(
                    d["driver_id"],
                    d["name"],
                    d["mobile"],
                    d["license_no"],
                    d["status"]
                ))
            # Pre-select result
            children = self.tree.get_children()
            if children:
                self.tree.selection_set(children[0])

    def refresh_list(self):
        """Reloads the Treeview table with all records from driver_service asynchronously."""
        import threading
        
        # Clear items
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Add a temporary loading row
        loading_id = self.tree.insert("", "end", values=("Loading...", "Gathering data...", "", "", ""))
        
        def worker():
            try:
                drivers = get_all_drivers()
                self._all_loaded_drivers = drivers
                
                def gui_update():
                    if not self.winfo_exists():
                        return
                    try:
                        self.tree.delete(loading_id)
                    except Exception:
                        pass
                    
                    status_filter = self.status_filter_menu.get() if hasattr(self, "status_filter_menu") else "All"
                    filtered = drivers
                    if status_filter != "All":
                        filtered = [d for d in drivers if str(d.get("status", "")).strip().title() == status_filter.strip().title()]
                        
                    for d in filtered:
                        self.tree.insert("", "end", values=(
                            d["driver_id"],
                            d["name"],
                            d["mobile"],
                            d["license_no"],
                            d["status"]
                        ))
                
                self.after(0, gui_update)
            except Exception as e:
                logger.error(f"Error refreshing driver list: {e}")
                def gui_error():
                    if not self.winfo_exists():
                        return
                    try:
                        self.tree.delete(loading_id)
                    except Exception:
                        pass
                    self.tree.insert("", "end", values=("Error", "Failed to load data", "", "", ""))
                self.after(0, gui_error)
                
        threading.Thread(target=worker, daemon=True).start()

    def handle_add(self):
        # Enforce New Driver Mode Duplicate Protection
        if self.selected_driver_id is not None:
            messagebox.showerror("Operation Error", "❌ Cannot add a driver when an existing driver is selected. Please clear the form first.", parent=self)
            self.btn_add.configure(state="disabled")
            return
            
        form_data = self.collect_form_data()
        
        # Validate data
        is_valid, err_msg = validate_driver_profile(form_data)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        # Add to database
        success, message, new_id = add_driver(form_data)
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            
            # Switch to Existing Driver Mode by fetching and populating the newly created driver
            new_driver = get_driver_by_id(new_id)
            if new_driver:
                self.populate_form(new_driver)
        else:
            messagebox.showerror("Database Error", message, parent=self)

    def handle_update(self):
        if not self.selected_driver_id:
            messagebox.showwarning("Selection Error", "Please select a driver from the list to update.", parent=self)
            return
            
        # Double check database state to prevent bypasses
        db_driver = get_driver_by_id(self.selected_driver_id)
        if db_driver and db_driver.get("status", "").strip().title() == "On Trip":
            messagebox.showerror("Update Error", "❌ Updates are prohibited for drivers currently On Trip.", parent=self)
            self.btn_update.configure(state="disabled")
            self.menu_status.configure(state="disabled")
            return
            
        form_data = self.collect_form_data()
        
        # Validate data
        is_valid, err_msg = validate_driver_profile(form_data)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        # Update record
        success, message = update_driver(self.selected_driver_id, form_data)
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            
            # Re-select the updated driver in list and refresh controls
            updated_driver = get_driver_by_id(self.selected_driver_id)
            if updated_driver:
                self.populate_form(updated_driver)
        else:
            messagebox.showerror("Database Error", message, parent=self)

    def handle_delete(self):
        if not self.selected_driver_id:
            messagebox.showwarning("Selection Error", "Please select a driver from the list to delete.", parent=self)
            return
            
        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to permanently delete Driver '{self.selected_driver_id}'?",
            parent=self
        )
        if not confirm:
            return
            
        success, message = delete_driver(self.selected_driver_id)
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            self.clear_form()
        else:
            messagebox.showerror("Database Error", message, parent=self)


class DriverManagementApp(ctk.CTk):
    """
    Main application wrapper when executing Driver Management standalone.
    """
    def __init__(self):
        super().__init__()
        self.title("Logistics Analytics System - Driver Fleet Management")
        self.geometry("950x650")
        
        # Center the window
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        # Load frame
        self.mgmt_frame = DriverManagementFrame(self)
        self.mgmt_frame.pack(fill="both", expand=True, padx=10, pady=10)


if __name__ == "__main__":
    try:
        app = DriverManagementApp()
        app.mainloop()
    except Exception as e:
        logger.critical(f"Driver Management standalone crash: {e}", exc_info=True)
        sys.exit(1)
