"""
Driver Portal GUI for Logistics & Transportation Analytics System.
Displays dashboard metrics, driver profile, assigned trips list, and workflow actions.
Optimized with background threading, loading states, statement timeouts, and dynamic selection constraints.
"""

import os
import sys
import logging
import traceback
import threading
import time
import queue
from tkinter import messagebox, ttk, filedialog
import tkinter as tk
import datetime

# Import Matplotlib for Dashboard Performance Chart
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# Set up project path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

# pyrefly: ignore [missing-import]
import customtkinter as ctk

# Import validation and service modules
try:
    from driver_portal.validation import validate_rejection, validate_trip_expenses
    from driver_portal.driver_portal_service import (
        get_driver_kpis,
        get_driver_dashboard_bundle,
        get_driver_profile,
        get_assigned_trips,
        get_trip_by_id,
        search_driver_trips,
        start_trip,
        complete_trip,
        reject_trip,
        get_all_drivers_list,
        check_driver_exists,
        get_trip_for_expenses,
        save_trip_expenses
    )
    from authentication.authentication_service import get_current_session, clear_session
    from authentication.logout import logout_user
except (ModuleNotFoundError, ImportError):
    from validation import validate_rejection, validate_trip_expenses
    from driver_portal_service import (
        get_driver_kpis,
        get_driver_dashboard_bundle,
        get_driver_profile,
        get_assigned_trips,
        get_trip_by_id,
        search_driver_trips,
        start_trip,
        complete_trip,
        reject_trip,
        get_all_drivers_list,
        check_driver_exists,
        get_trip_for_expenses,
        save_trip_expenses
    )
    try:
        from authentication.authentication_service import get_current_session, clear_session
        from authentication.logout import logout_user
    except (ModuleNotFoundError, ImportError):
        try:
            from authentication_service import get_current_session, clear_session
            from logout import logout_user
        except Exception:
            get_current_session = lambda: None
            clear_session = lambda: None
            logout_user = lambda app: app.show_login_screen() if hasattr(app, "show_login_screen") else None

# Import Trip Expences module
try:
    from trip_expences.trip_expences_service import has_expense
except Exception:
    try:
        from trip_expenses.trip_expenses_service import has_expense
    except Exception:
        try:
            from driver_portal.driver_portal_service import has_expense
        except Exception:
            has_expense = None

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class ViewTripDetailsWindow(ctk.CTkToplevel):
    """
    A popup window displaying complete details for a selected trip.
    """
    def __init__(self, parent, trip):
        super().__init__(parent)
        
        self.title(f"Trip details - {trip.get('trip_id', '')}")
        self.geometry("500x600")
        self.resizable(False, False)
        
        self.transient(parent)
        self.grab_set()
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.main_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="#0f172a")
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(1, weight=2)
        
        # Title Label
        self.title_label = ctk.CTkLabel(
            self.main_frame,
            text=f"TRIP SUMMARY: {trip.get('trip_id', '')}",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#2dd4bf"
        )
        self.title_label.grid(row=0, column=0, columnspan=2, pady=(25, 20), sticky="ew")
        
        # Fields layout
        salary_val = trip.get("driver_trip_salary")
        salary_str = f"₹{float(salary_val):,.2f}" if salary_val is not None and salary_val != "" else "Not Assigned"
        
        fields = [
            ("Trip ID:", trip.get("trip_id", "")),
            ("Driver ID:", trip.get("driver_id", "")),
            ("Truck ID:", trip.get("truck_id", "")),
            ("Source:", trip.get("source", "")),
            ("Destination:", trip.get("destination", "")),
            ("Distance (KM):", f"{trip.get('distance', '0.0')} KM"),
            ("Cargo Type:", trip.get("cargo_type", "Other")),
            ("Start Date:", trip.get("start_date") if trip.get("start_date") else "N/A"),
            ("End Date:", trip.get("end_date") if trip.get("end_date") else "N/A"),
            ("Trip Status:", trip.get("trip_status", "Scheduled")),
            ("Driver Trip Salary:", salary_str)
        ]
        
        # Check if trip was rejected to show details
        if trip.get("trip_status") == "Rejected":
            fields.append(("Rejection Reason:", trip.get("rejection_reason", "N/A")))
            fields.append(("Rejected By:", trip.get("rejected_by", "N/A")))
            fields.append(("Rejected At:", trip.get("rejected_at", "N/A")))
            
        row_idx = 1
        for lbl_txt, val_txt in fields:
            lbl = ctk.CTkLabel(
                self.main_frame,
                text=lbl_txt,
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                text_color="#94a3b8",
                anchor="w"
            )
            lbl.grid(row=row_idx, column=0, padx=25, pady=6, sticky="w")
            
            val = ctk.CTkLabel(
                self.main_frame,
                text=val_txt,
                font=ctk.CTkFont(family="Segoe UI", size=13),
                text_color="#f8fafc",
                anchor="w",
                wraplength=280
            )
            val.grid(row=row_idx, column=1, padx=10, pady=6, sticky="w")
            
            if lbl_txt == "Trip Status:":
                status_colors = {
                    "Scheduled": "#f59e0b",
                    "In Progress": "#3b82f6",
                    "Completed": "#10b981",
                    "Rejected": "#ef4444"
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
        self.close_button.grid(row=row_idx, column=0, columnspan=2, pady=(25, 20), padx=25, sticky="ew")


class RejectionDialogWindow(ctk.CTkToplevel):
    """
    A modal dialog window asking the driver to choose and submit a rejection reason.
    Runs updates in background thread.
    """
    def __init__(self, parent, trip_id, driver_id, run_background_callback, on_success_callback):
        super().__init__(parent)
        self.trip_id = trip_id
        self.driver_id = driver_id
        self.run_background_callback = run_background_callback
        self.on_success_callback = on_success_callback
        
        self.title("Reject Trip Reason Form")
        self.geometry("450x380")
        self.resizable(False, False)
        
        self.transient(parent)
        self.grab_set()
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.main_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="#0f172a")
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_columnconfigure((0, 1), weight=1)
        
        # Header title
        self.title_lbl = ctk.CTkLabel(
            self.main_frame,
            text=f"REJECT TRIP: {self.trip_id}",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#ef4444"
        )
        self.title_lbl.grid(row=0, column=0, columnspan=2, pady=(20, 15))
        
        # Dropdown selection
        self.lbl_reason = ctk.CTkLabel(
            self.main_frame,
            text="Rejection Category *",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_reason.grid(row=1, column=0, columnspan=2, padx=25, pady=(5, 2), sticky="w")
        
        self.menu_reason = ctk.CTkOptionMenu(
            self.main_frame,
            values=["Health Issue", "Vehicle Breakdown", "Personal Emergency", "Route Problem", "Family Emergency", "Other"],
            command=self._on_reason_change,
            height=32
        )
        self.menu_reason.grid(row=2, column=0, columnspan=2, padx=25, pady=(0, 15), sticky="ew")
        self.menu_reason.set("Health Issue")
        
        # Custom description text field
        self.lbl_desc = ctk.CTkLabel(
            self.main_frame,
            text="Custom Explanation (Required for 'Other')",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#64748b"
        )
        self.lbl_desc.grid(row=3, column=0, columnspan=2, padx=25, pady=(5, 2), sticky="w")
        
        self.entry_desc = ctk.CTkEntry(self.main_frame, height=32, state="disabled", placeholder_text="e.g. Broken windshield wiper...")
        self.entry_desc.grid(row=4, column=0, columnspan=2, padx=25, pady=(0, 20), sticky="ew")
        
        # Action controls
        self.btn_reject = ctk.CTkButton(
            self.main_frame,
            text="Confirm Rejection",
            fg_color="#ef4444",
            hover_color="#dc2626",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._handle_rejection_submit
        )
        self.btn_reject.grid(row=5, column=0, padx=(25, 5), pady=10, sticky="ew")
        
        self.btn_cancel = ctk.CTkButton(
            self.main_frame,
            text="Cancel",
            fg_color="#334155",
            hover_color="#475569",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.destroy
        )
        self.btn_cancel.grid(row=5, column=1, padx=(5, 25), pady=10, sticky="ew")

    def _on_reason_change(self, value):
        if value == "Other":
            self.entry_desc.configure(state="normal")
            self.lbl_desc.configure(text_color="#94a3b8")
        else:
            self.entry_desc.delete(0, "end")
            self.entry_desc.configure(state="disabled")
            self.lbl_desc.configure(text_color="#64748b")

    def _handle_rejection_submit(self):
        category = self.menu_reason.get()
        custom = self.entry_desc.get().strip()
        
        is_valid, err_msg = validate_rejection(category, custom)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        final_reason = custom if category == "Other" else category
        self.btn_reject.configure(state="disabled")
        
        # Execute rejection service call in background
        self.run_background_callback(
            lambda: reject_trip(self.trip_id, self.driver_id, final_reason),
            on_success=self._on_rejection_success,
            on_failure=self._on_rejection_failure
        )

    def _on_rejection_success(self, result):
        self.btn_reject.configure(state="normal")
        success, msg = result
        if success:
            messagebox.showinfo("Success", msg, parent=self)
            self.on_success_callback()
            self.destroy()
        else:
            messagebox.showerror("Rejection Error", msg, parent=self)

    def _on_rejection_failure(self, error_msg):
        self.btn_reject.configure(state="normal")
        messagebox.showerror("Rejection Error", f"❌ Failed to reject trip: {error_msg}", parent=self)


class TripExpensesDialogWindow(ctk.CTkToplevel):
    """
    Modal dialog window for submitting trip expenses.
    Automatically displays read-only Trip ID, Driver ID, and Truck ID retrieved from Snowflake.
    Accepts Fuel Expense, Fuel Bill (upload), Other Expense, and Other Expense Description,
    with real-time total calculation and background saving to Snowflake.
    """
    def __init__(self, parent, trip_data, run_background_callback, on_success_callback):
        super().__init__(parent)
        self.trip_data = trip_data
        self.trip_id = trip_data.get("trip_id", "")
        self.driver_id = trip_data.get("driver_id", "")
        self.truck_id = trip_data.get("truck_id", "")
        self.run_background_callback = run_background_callback
        self.on_success_callback = on_success_callback
        self.selected_bill_path = ""
        
        self.title(f"Trip Expenses - {self.trip_id}")
        self.geometry("520x680")
        self.resizable(False, False)
        
        self.transient(parent)
        self.grab_set()
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.main_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="#0f172a")
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_columnconfigure((0, 1), weight=1)
        
        # Header Title
        self.title_lbl = ctk.CTkLabel(
            self.main_frame,
            text="TRIP EXPENSES",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#2dd4bf"
        )
        self.title_lbl.grid(row=0, column=0, columnspan=2, pady=(20, 2))
        
        self.subtitle_lbl = ctk.CTkLabel(
            self.main_frame,
            text="Log on-trip expenses for active route",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#94a3b8"
        )
        self.subtitle_lbl.grid(row=1, column=0, columnspan=2, pady=(0, 15))
        
        # Read-Only Details Card
        self.card_readonly = ctk.CTkFrame(self.main_frame, corner_radius=10, fg_color="#1e293b", border_width=1, border_color="#334155")
        self.card_readonly.grid(row=2, column=0, columnspan=2, padx=20, pady=(0, 15), sticky="ew")
        self.card_readonly.grid_columnconfigure((0, 1, 2), weight=1)
        
        # Trip ID (Read-only)
        ctk.CTkLabel(self.card_readonly, text="Trip ID", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#94a3b8").grid(row=0, column=0, padx=10, pady=(10, 0))
        ctk.CTkLabel(self.card_readonly, text=self.trip_id, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color="#2dd4bf").grid(row=1, column=0, padx=10, pady=(0, 10))
        
        # Driver ID (Read-only)
        ctk.CTkLabel(self.card_readonly, text="Driver ID", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#94a3b8").grid(row=0, column=1, padx=10, pady=(10, 0))
        ctk.CTkLabel(self.card_readonly, text=self.driver_id, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color="#f8fafc").grid(row=1, column=1, padx=10, pady=(0, 10))
        
        # Truck ID (Read-only)
        ctk.CTkLabel(self.card_readonly, text="Truck ID", font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#94a3b8").grid(row=0, column=2, padx=10, pady=(10, 0))
        ctk.CTkLabel(self.card_readonly, text=self.truck_id, font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color="#f8fafc").grid(row=1, column=2, padx=10, pady=(0, 10))
        
        # --- Form Inputs ---
        curr_row = 3
        
        # 1. Fuel Expense
        self.lbl_fuel = ctk.CTkLabel(
            self.main_frame,
            text="Fuel Expense",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_fuel.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(5, 2), sticky="w")
        curr_row += 1
        
        self.entry_fuel = ctk.CTkEntry(
            self.main_frame,
            placeholder_text="Enter amount (e.g. 1500.00)",
            height=34,
            font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.entry_fuel.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(0, 10), sticky="ew")
        self.entry_fuel.bind("<KeyRelease>", self._update_total_expense)
        curr_row += 1
        
        # 2. Fuel Bill Upload
        self.lbl_bill = ctk.CTkLabel(
            self.main_frame,
            text="Fuel Bill",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_bill.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(5, 2), sticky="w")
        curr_row += 1
        
        self.bill_frame = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.bill_frame.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(0, 10), sticky="ew")
        self.bill_frame.grid_columnconfigure(1, weight=1)
        
        self.btn_upload_bill = ctk.CTkButton(
            self.bill_frame,
            text="Upload Fuel Bill",
            fg_color="#0891b2",
            hover_color="#0e7490",
            height=32,
            width=140,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._handle_upload_bill
        )
        self.btn_upload_bill.grid(row=0, column=0, padx=(0, 10), sticky="w")
        
        self.lbl_bill_file = ctk.CTkLabel(
            self.bill_frame,
            text="No bill chosen",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#64748b",
            anchor="w"
        )
        self.lbl_bill_file.grid(row=0, column=1, sticky="w")
        curr_row += 1
        
        # 3. Other Expense
        self.lbl_other = ctk.CTkLabel(
            self.main_frame,
            text="Other Expense",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_other.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(5, 2), sticky="w")
        curr_row += 1
        
        self.entry_other = ctk.CTkEntry(
            self.main_frame,
            placeholder_text="Enter amount (e.g. 250.00)",
            height=34,
            font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.entry_other.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(0, 10), sticky="ew")
        self.entry_other.bind("<KeyRelease>", self._update_total_expense)
        curr_row += 1
        
        # 4. Other Expense Description
        self.lbl_other_desc = ctk.CTkLabel(
            self.main_frame,
            text="Other Expense Description",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_other_desc.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(5, 2), sticky="w")
        curr_row += 1
        
        self.entry_other_desc = ctk.CTkEntry(
            self.main_frame,
            placeholder_text="e.g. Toll taxes, repairs, parking...",
            height=34,
            font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.entry_other_desc.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(0, 15), sticky="ew")
        curr_row += 1
        
        # 5. Total Expense Banner
        self.card_total = ctk.CTkFrame(self.main_frame, corner_radius=10, fg_color="#1e293b", border_width=1, border_color="#334155")
        self.card_total.grid(row=curr_row, column=0, columnspan=2, padx=20, pady=(0, 15), sticky="ew")
        self.card_total.grid_columnconfigure(0, weight=1)
        self.card_total.grid_columnconfigure(1, weight=1)
        
        self.lbl_total_title = ctk.CTkLabel(
            self.card_total,
            text="Total Expense",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_total_title.grid(row=0, column=0, padx=15, pady=10, sticky="w")
        
        self.lbl_total_val = ctk.CTkLabel(
            self.card_total,
            text="₹0.00",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#2dd4bf"
        )
        self.lbl_total_val.grid(row=0, column=1, padx=15, pady=10, sticky="e")
        curr_row += 1
        
        # 6. Action Buttons
        self.btn_submit = ctk.CTkButton(
            self.main_frame,
            text="Submit Expenses",
            fg_color="#059669",
            hover_color="#047857",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._handle_submit
        )
        self.btn_submit.grid(row=curr_row, column=0, padx=(20, 5), pady=(5, 15), sticky="ew")
        
        self.btn_cancel = ctk.CTkButton(
            self.main_frame,
            text="Cancel",
            fg_color="#334155",
            hover_color="#475569",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.destroy
        )
        self.btn_cancel.grid(row=curr_row, column=1, padx=(5, 20), pady=(5, 15), sticky="ew")
        
    def _update_total_expense(self, event=None):
        fuel_str = self.entry_fuel.get().strip()
        other_str = self.entry_other.get().strip()
        
        fuel_val = 0.0
        other_val = 0.0
        
        if fuel_str:
            try:
                fuel_val = max(0.0, float(fuel_str))
            except ValueError:
                fuel_val = 0.0
                
        if other_str:
            try:
                other_val = max(0.0, float(other_str))
            except ValueError:
                other_val = 0.0
                
        total = round(fuel_val + other_val, 2)
        self.lbl_total_val.configure(text=f"₹{total:,.2f}")

    def _handle_upload_bill(self):
        file_path = filedialog.askopenfilename(
            parent=self,
            title="Select Fuel Bill / Receipt PDF",
            filetypes=[
                ("PDF Documents", "*.pdf"),
                ("Receipt Images", "*.png;*.jpg;*.jpeg;*.webp"),
                ("All Files", "*.*")
            ]
        )
        if file_path:
            self.selected_bill_path = file_path
            filename = os.path.basename(file_path)
            disp_name = filename if len(filename) <= 24 else f"{filename[:21]}..."
            self.lbl_bill_file.configure(text=disp_name, text_color="#2dd4bf")

    def _handle_submit(self):
        fuel_str = self.entry_fuel.get().strip()
        other_str = self.entry_other.get().strip()
        other_desc = self.entry_other_desc.get().strip()
        bill_path = self.selected_bill_path
        
        is_valid, err_msg, fuel_val, other_val, total_val = validate_trip_expenses(
            fuel_str, other_str, other_desc, bill_path
        )
        
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        self.btn_submit.configure(state="disabled", text="Submitting...")
        
        self.run_background_callback(
            lambda: save_trip_expenses(
                self.trip_id,
                self.driver_id,
                self.truck_id,
                fuel_val,
                bill_path,
                other_val,
                other_desc,
                total_val
            ),
            on_success=self._on_submit_success,
            on_failure=self._on_submit_failure
        )

    def _on_submit_success(self, result):
        self.btn_submit.configure(state="normal", text="Submit Expenses")
        success, msg = result
        if success:
            messagebox.showinfo("Success", msg, parent=self)
            if self.on_success_callback:
                self.on_success_callback()
            self.destroy()
        else:
            messagebox.showerror("Submission Error", msg, parent=self)

    def _on_submit_failure(self, error_msg):
        self.btn_submit.configure(state="normal", text="Submit Expenses")
        messagebox.showerror("Submission Error", f"❌ Failed to submit expenses: {error_msg}", parent=self)


TripExpensesFormDialog = TripExpensesDialogWindow


class DriverPortalFrame(ctk.CTkFrame):
    """
    Main Frame hosting the Driver Portal Views: Dashboard, Profile, and Assigned Trips.
    Optimized with non-blocking threads, loading layouts, and dynamic selection constraints.
    """
    def __init__(self, parent, controller=None, driver_id=None):
        logger.info("Driver Portal Started")
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._is_active = True
        self.cached_kpis = None
        self.cached_trips = None
        self.active_kpi_card = None
        self.active_kpi_category = None
        self._gui_queue = queue.Queue()
        self._process_gui_queue()
        
        # Grid stack
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Dynamically resolve driver ID without any hardcoded fallback
        resolved_id = driver_id or self._resolve_logged_in_driver() or ""
        self.driver_id = str(resolved_id).strip()
        
        if self.driver_id:
            self._start_verification()
        else:
            self.verify_label = ctk.CTkLabel(
                self,
                text="Waiting for driver authentication...",
                font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                text_color="#3b82f6"
            )
            self.verify_label.grid(row=0, column=0, padx=20, pady=100)

    def cleanup(self):
        """Cleanly deactivates frame and discards any pending worker callbacks."""
        self._is_active = False
        try:
            while not self._gui_queue.empty():
                self._gui_queue.get_nowait()
        except Exception:
            pass

    def _process_gui_queue(self):
        """Processes background worker callbacks safely on the main Tkinter thread."""
        if not getattr(self, "_is_active", True):
            return
            
        try:
            while True:
                func, args = self._gui_queue.get_nowait()
                try:
                    if getattr(self, "_is_active", True) and self.winfo_exists():
                        func(*args)
                except Exception as e:
                    logger.error(f"Error executing GUI task: {e}", exc_info=True)
        except queue.Empty:
            pass
        finally:
            try:
                if getattr(self, "_is_active", True) and self.winfo_exists():
                    self.after(50, self._process_gui_queue)
            except Exception:
                pass

    def run_in_background(self, task_func, on_success, on_failure=None):
        """
        Runs task_func in a background thread to keep Tkinter GUI responsive.
        Dispatches results or errors to on_success/on_failure on the main thread via thread-safe queue.
        """
        def worker():
            try:
                result = task_func()
                if on_success:
                    self._gui_queue.put((on_success, (result,)))
            except Exception as ex:
                logger.error(f"Background task failed with exception: {type(ex).__name__} - {ex}", exc_info=True)
                traceback.print_exc()
                if on_failure:
                    self._gui_queue.put((on_failure, (f"{type(ex).__name__}: {str(ex)}",)))

        threading.Thread(target=worker, daemon=True).start()

    def _start_verification(self):
        """Initiates background verification for the currently assigned driver."""
        if not self.driver_id:
            return
            
        if hasattr(self, "verify_label") and self.verify_label.winfo_exists():
            self.verify_label.configure(text=f"Verifying credentials for {self.driver_id}...")
        else:
            self.verify_label = ctk.CTkLabel(
                self,
                text=f"Verifying credentials for {self.driver_id}...",
                font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                text_color="#3b82f6"
            )
            self.verify_label.grid(row=0, column=0, padx=20, pady=100)
            
        target_id = self.driver_id
        self.run_in_background(
            lambda: check_driver_exists(target_id),
            on_success=lambda exists: self._on_driver_exists_verified(exists, target_id),
            on_failure=self._on_driver_exists_failed
        )

    def _on_driver_exists_verified(self, exists, validated_id):
        if not getattr(self, "_is_active", True) or validated_id != self.driver_id:
            return
            
        if not exists:
            self._on_driver_exists_failed(f"Driver '{validated_id}' not found in Snowflake database.")
            return
            
        try:
            # Clear initial verification label
            if hasattr(self, "verify_label") and self.verify_label.winfo_exists():
                self.verify_label.destroy()
                
            # Build UI layout if not already built
            if not hasattr(self, "sidebar") or not self.sidebar.winfo_exists():
                self.build_ui()
                self.create_widgets()
                self.show_dashboard()
                logger.info(f"UI Ready for driver: {self.driver_id}")
            else:
                self.refresh_all_data()
        except Exception as e:
            traceback.print_exc()
            logger.error(f"Driver Portal failed to build UI for driver {self.driver_id}: {e}", exc_info=True)
            messagebox.showerror("Initialization Error", f"❌ Driver Portal failed to initialize:\n{str(e)}", parent=self)

    def _on_driver_exists_failed(self, error_msg):
        if not getattr(self, "_is_active", True):
            return
        messagebox.showerror("Validation Error", f"❌ Driver validation failed:\n{error_msg}", parent=self)
        if self.controller and hasattr(self.controller, "show_login_screen"):
            self.controller.show_login_screen()

    def _resolve_logged_in_driver(self):
        """Resolves logged in driver ID from authentication service without hardcoded fallback."""
        try:
            session = get_current_session()
            if session and session.get("role") == "Driver":
                d_id = session.get("user_id")
                if d_id:
                    logger.info(f"Resolved authenticated driver ID from session: {d_id}")
                    return str(d_id).strip()
        except Exception as ex:
            traceback.print_exc()
        return ""

    def build_ui(self):
        """Converts frame column/row grid configurations and setups core layout."""
        # Sidebar remains 220 px fixed width (weight 0), main content expands (weight 1)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Sidebar Frame - gridded with sticky="nsew"
        self.sidebar = ctk.CTkFrame(self, corner_radius=0, fg_color="#0f172a", width=220)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_columnconfigure(0, weight=1)
        
        # Configure row weights on sidebar so the logout button sits at the bottom cleanly
        self.sidebar.grid_rowconfigure(0, weight=0) # Brand logo
        self.sidebar.grid_rowconfigure(1, weight=0) # Driver ID
        self.sidebar.grid_rowconfigure(2, weight=0) # Nav Dash
        self.sidebar.grid_rowconfigure(3, weight=0) # Nav Profile
        self.sidebar.grid_rowconfigure(4, weight=0) # Nav Trips
        self.sidebar.grid_rowconfigure(5, weight=1) # Spacer (takes remaining space)
        self.sidebar.grid_rowconfigure(6, weight=0) # Sign out
        
        # Content container stack - gridded with sticky="nsew"
        self.content_container = ctk.CTkFrame(self, fg_color="transparent")
        self.content_container.grid(row=0, column=1, sticky="nsew", padx=20, pady=20)
        self.content_container.grid_columnconfigure(0, weight=1)
        self.content_container.grid_rowconfigure(0, weight=1)
        
        logger.info("Sidebar Created")

    def create_widgets(self):
        """Builds all sidebar widgets, styling rules, and navigation components."""
        self._build_style()
        
        # Portal Brand Logo
        self.brand_title = ctk.CTkLabel(
            self.sidebar,
            text="DRIVE PORTAL",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#2dd4bf"
        )
        self.brand_title.grid(row=0, column=0, padx=20, pady=(25, 5), sticky="w")
        
        # Driver ID text label
        self.sidebar_driver_lbl = ctk.CTkLabel(
            self.sidebar,
            text=f"Driver ID: {self.driver_id}",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#94a3b8"
        )
        self.sidebar_driver_lbl.grid(row=1, column=0, padx=20, pady=(0, 30), sticky="w")
        
        # Navigation buttons
        self.btn_nav_dash = self._create_nav_btn("Dashboard", self.show_dashboard)
        self.btn_nav_dash.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        
        self.btn_nav_prof = self._create_nav_btn("My Profile", self.show_profile_view)
        self.btn_nav_prof.grid(row=3, column=0, padx=10, pady=5, sticky="ew")
        
        self.btn_nav_trips = self._create_nav_btn("My Assigned Trips", self.show_trips_view)
        self.btn_nav_trips.grid(row=4, column=0, padx=10, pady=5, sticky="ew")
        
        # Sign Out button - Gridded in row 6 with small pady to rest at bottom
        self.btn_nav_logout = ctk.CTkButton(
            self.sidebar,
            text="Sign Out",
            fg_color="#ef4444",
            hover_color="#dc2626",
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._trigger_logout
        )
        self.btn_nav_logout.grid(row=6, column=0, padx=15, pady=20, sticky="ew")

    def update_session_info(self, driver_id):
        """Called dynamically for ANY driver when logging into the portal."""
        clean_id = str(driver_id).strip()
        logger.info(f"Driver Portal context updated to driver: {clean_id}")
        
        # Clean up any previous session callbacks and reactivate for new driver
        self.cleanup()
        self._is_active = True
        self.driver_id = clean_id
        
        if hasattr(self, "sidebar_driver_lbl") and self.sidebar_driver_lbl.winfo_exists():
            self.sidebar_driver_lbl.configure(text=f"Driver ID: {self.driver_id}")
            self.refresh_all_data()
        else:
            # First time loading UI for this driver
            self._start_verification()

    def _build_style(self):
        """Treeview stylesheet configuration."""
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Treeview",
            background="#1e293b",
            foreground="#e2e8f0",
            rowheight=30,
            fieldbackground="#1e293b",
            borderwidth=0,
            font=("Segoe UI", 11)
        )
        style.map(
            "Treeview",
            background=[("selected", "#2dd4bf")],
            foreground=[("selected", "#0f172a")]
        )
        style.configure(
            "Treeview.Heading",
            background="#0f172a",
            foreground="#ffffff",
            relief="flat",
            font=("Segoe UI", 11, "bold")
        )
        style.map(
            "Treeview.Heading",
            background=[("active", "#1e293b")]
        )

    def _create_nav_btn(self, text, command):
        return ctk.CTkButton(
            self.sidebar,
            text=text,
            fg_color="transparent",
            hover_color="#1e293b",
            anchor="w",
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=command
        )

    def clear_content_container(self):
        """Clears all widgets from the main container and resets grid configuration weights to standard defaults."""
        if hasattr(self, "content_container") and self.content_container.winfo_exists():
            for widget in self.content_container.winfo_children():
                widget.destroy()
            # Explicitly reset all row & column weights of grid configuration
            for r in range(20):
                self.content_container.grid_rowconfigure(r, weight=0)
            for c in range(20):
                self.content_container.grid_columnconfigure(c, weight=0)

    def show_dashboard(self):
        """Builds and populates the enhanced Dashboard view with 3D KPI cards, performance chart, and clickable details."""
        self.clear_content_container()
        self.active_kpi_card = None
        self.active_kpi_category = None
        
        # Scrollable container for the dashboard to accommodate KPI cards, chart, and details on all screen sizes
        self.dash_scroll = ctk.CTkScrollableFrame(self.content_container, fg_color="transparent")
        self.dash_scroll.pack(fill="both", expand=True)
        
        # Top Header Frame
        hdr_frame = ctk.CTkFrame(self.dash_scroll, fg_color="transparent")
        hdr_frame.pack(fill="x", pady=(0, 15))
        
        title_box = ctk.CTkFrame(hdr_frame, fg_color="transparent")
        title_box.pack(side="left", fill="y")
        
        title = ctk.CTkLabel(
            title_box,
            text="Performance Dashboard",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color="#f8fafc"
        )
        title.pack(anchor="w")
        
        subtitle = ctk.CTkLabel(
            title_box,
            text=f"Live operational metrics for Driver: {self.driver_id}",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#94a3b8"
        )
        subtitle.pack(anchor="w", pady=(2, 0))
        
        refresh_btn = ctk.CTkButton(
            hdr_frame,
            text="🔄 Refresh metrics",
            fg_color="#334155",
            hover_color="#475569",
            width=145,
            height=34,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._refresh_dashboard_metrics
        )
        refresh_btn.pack(side="right", pady=5)
        
        # Notification Bar Container
        self.notification_bar = ctk.CTkFrame(self.dash_scroll, fg_color="transparent")
        self.notification_bar.pack(fill="x", pady=(0, 10))
        
        # KPI grid frame container
        self.kpi_grid = ctk.CTkFrame(self.dash_scroll, fg_color="transparent")
        self.kpi_grid.pack(fill="x", pady=(0, 15))
        self.kpi_grid.grid_columnconfigure((0, 1, 2), weight=1, uniform="kpi_cols")
        
        # Chart Card Frame
        self.chart_card = ctk.CTkFrame(self.dash_scroll, fg_color="#0f172a", corner_radius=12, border_width=1, border_color="#1e293b")
        self.chart_card.pack(fill="x", pady=(0, 15))
        
        # Clickable Detail Section Container
        self.detail_container = ctk.CTkFrame(self.dash_scroll, fg_color="transparent")
        self.detail_container.pack(fill="x", pady=(0, 10))
        
        # If cached data exists, render immediately and trigger background refresh
        if self.cached_kpis:
            self._render_kpi_grid(self.cached_kpis)
            self._render_performance_chart(self.cached_kpis)
            self.run_in_background(
                lambda: get_driver_dashboard_bundle(self.driver_id),
                on_success=self._on_dashboard_bundle_updated,
                on_failure=None
            )
        else:
            # Show loading indicator
            self.loading_lbl = ctk.CTkLabel(
                self.kpi_grid,
                text="Loading live performance metrics from Snowflake...",
                font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
                text_color="#3b82f6"
            )
            self.loading_lbl.grid(row=0, column=0, columnspan=3, pady=40)
            
            self.run_in_background(
                lambda: get_driver_dashboard_bundle(self.driver_id),
                on_success=self._on_first_dashboard_bundle_loaded,
                on_failure=self._on_kpi_load_failure
            )
            
        logger.info(f"Dashboard Created for driver: {self.driver_id}")

    def _refresh_dashboard_metrics(self):
        """Re-queries Snowflake for KPIs and trips and refreshes cards, chart, and active details."""
        logger.info(f"Refreshing dashboard metrics for driver: {self.driver_id}")
        self.run_in_background(
            lambda: get_driver_dashboard_bundle(self.driver_id),
            on_success=self._on_dashboard_bundle_updated,
            on_failure=lambda err: messagebox.showerror("Refresh Error", f"Unable to load dashboard data:\n{err}", parent=self)
        )

    def _on_first_dashboard_bundle_loaded(self, bundle):
        if hasattr(self, "loading_lbl") and self.loading_lbl.winfo_exists():
            self.loading_lbl.destroy()
            
        kpis, trips = bundle
        self.cached_kpis = kpis
        self.cached_trips = trips
        
        self._render_kpi_grid(kpis)
        self._render_performance_chart(kpis)
        self._update_dashboard_notifications()

    def _on_dashboard_bundle_updated(self, bundle):
        kpis, trips = bundle
        self.cached_kpis = kpis
        self.cached_trips = trips
        
        self._update_kpi_cards_values(kpis)
        self._render_performance_chart(kpis)
        self._update_dashboard_notifications()
        
        # If a category detail panel is currently active, refresh it
        if self.active_kpi_category:
            cat_key, cat_title, cat_color = self.active_kpi_category
            self._render_detail_section(cat_key, cat_title, cat_color)

    def _update_dashboard_notifications(self):
        if not hasattr(self, "notification_bar") or not self.notification_bar.winfo_exists():
            return
            
        for child in self.notification_bar.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
            
        if not self.cached_trips:
            return
            
        scheduled_trips = [
            t for t in self.cached_trips 
            if str(t.get("trip_status", "")).strip().title() == "Scheduled"
        ]
        
        if not scheduled_trips:
            return
            
        count = len(scheduled_trips)
        notification_title = f"🔔 {count} New Trip Assigned" if count == 1 else f"🔔 {count} New Trips Assigned"
        
        banner = ctk.CTkFrame(
            self.notification_bar, 
            fg_color="#1e1b4b", 
            border_width=1, 
            border_color="#4f46e5", 
            corner_radius=8,
            cursor="hand2"
        )
        banner.pack(fill="x", padx=2, pady=2)
        
        lbl_msg = ctk.CTkLabel(
            banner,
            text=notification_title,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#818cf8"
        )
        lbl_msg.pack(side="left", padx=15, pady=10)
        
        lbl_info = ctk.CTkLabel(
            banner,
            text="(Click to view trip information)",
            font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
            text_color="#94a3b8"
        )
        lbl_info.pack(side="left", padx=5, pady=10)
        
        # Bind click handlers
        def on_click(event):
            self._show_notification_details(scheduled_trips)
            
        banner.bind("<Button-1>", on_click)
        lbl_msg.bind("<Button-1>", on_click)
        lbl_info.bind("<Button-1>", on_click)

    def _show_notification_details(self, scheduled_trips):
        details = []
        for t in scheduled_trips:
            details.append(
                f"• Trip ID: {t.get('trip_id')}\n"
                f"  Source: {t.get('source')}\n"
                f"  Destination: {t.get('destination')}\n"
                f"  Start Date: {t.get('start_date')}\n"
                f"  End Date: {t.get('end_date') if t.get('end_date') else 'N/A'}\n"
                f"  Status: {t.get('trip_status')}"
            )
        msg_content = "\n\n".join(details)
        messagebox.showinfo(
            "New Assigned Trip Details",
            f"The following trip has been scheduled and assigned to you:\n\n{msg_content}",
            parent=self
        )

    def _on_kpi_load_failure(self, error_msg):
        if hasattr(self, "loading_lbl") and self.loading_lbl.winfo_exists():
            self.loading_lbl.destroy()
            
        error_lbl = ctk.CTkLabel(
            self.kpi_grid,
            text=f"Unable to load dashboard data: {error_msg}",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#ef4444",
            wraplength=600
        )
        error_lbl.grid(row=0, column=0, columnspan=3, pady=20)
        
        empty_kpis = {"assigned": 0, "in_progress": 0, "completed": 0, "rejected": 0, "today": 0}
        self.cached_kpis = empty_kpis
        self.cached_trips = []
        self._render_kpi_grid(empty_kpis)
        self._render_performance_chart(empty_kpis)

    def _render_kpi_grid(self, kpis):
        if not hasattr(self, "kpi_grid") or not self.kpi_grid.winfo_exists():
            return
            
        # Clean existing cards if any
        for child in self.kpi_grid.winfo_children():
            child.destroy()
            
        self.kpi_cards = {}
        
        # 1. Assigned Trips Card
        self.card_assigned = self._create_kpi_card(
            self.kpi_grid, "assigned", "Assigned Trips", str(kpis.get("assigned", 0)), "#3b82f6", row=0, col=0
        )
        self.kpi_cards["assigned"] = self.card_assigned
        
        # 2. Trips in Progress Card
        self.card_progress = self._create_kpi_card(
            self.kpi_grid, "in_progress", "Trips in Progress", str(kpis.get("in_progress", 0)), "#f59e0b", row=0, col=1
        )
        self.kpi_cards["in_progress"] = self.card_progress
        
        # 3. Completed Trips Card
        self.card_completed = self._create_kpi_card(
            self.kpi_grid, "completed", "Completed Trips", str(kpis.get("completed", 0)), "#10b981", row=0, col=2
        )
        self.kpi_cards["completed"] = self.card_completed
        
        # 4. Rejected Trips Card
        self.card_rejected = self._create_kpi_card(
            self.kpi_grid, "rejected", "Rejected Trips", str(kpis.get("rejected", 0)), "#ef4444", row=1, col=0
        )
        self.kpi_cards["rejected"] = self.card_rejected
        
        # 5. Today's Trips Card
        self.card_today = self._create_kpi_card(
            self.kpi_grid, "today", "Today's Trips", str(kpis.get("today", 0)), "#8b5cf6", row=1, col=1
        )
        self.kpi_cards["today"] = self.card_today

    def _create_kpi_card(self, parent, category_key, title, value, accent_color, row, col):
        """
        Creates an interactive KPI card with 3D hover animation and clickable category filter.
        """
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=row, column=col, padx=8, pady=8, sticky="nsew")
        cell.grid_columnconfigure(0, weight=1)
        cell.grid_rowconfigure(0, weight=1)
        
        card = ctk.CTkFrame(
            cell,
            fg_color="#0f172a",
            corner_radius=12,
            border_width=1,
            border_color="#1e293b",
            cursor="hand2"
        )
        card.grid(row=0, column=0, padx=2, pady=2, sticky="nsew")
        card.grid_columnconfigure(0, weight=1)
        
        # Title Label
        t_lbl = ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8",
            cursor="hand2"
        )
        t_lbl.grid(row=0, column=0, padx=16, pady=(14, 2), sticky="w")
        
        # Value Label
        v_lbl = ctk.CTkLabel(
            card,
            text=str(value),
            font=ctk.CTkFont(family="Segoe UI", size=28, weight="bold"),
            text_color="#f8fafc",
            cursor="hand2"
        )
        v_lbl.grid(row=1, column=0, padx=16, pady=2, sticky="w")
        
        # Interactive Hint
        hint_lbl = ctk.CTkLabel(
            card,
            text="Click to view details ➔",
            font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color="#64748b",
            cursor="hand2"
        )
        hint_lbl.grid(row=2, column=0, padx=16, pady=(0, 6), sticky="w")
        
        # Status Ribbon Accent
        ribbon = ctk.CTkFrame(card, height=4, fg_color=accent_color, corner_radius=0)
        ribbon.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        
        card._category_key = category_key
        card._title = title
        card._accent_color = accent_color
        card._v_lbl = v_lbl
        card._hint_lbl = hint_lbl
        card._ribbon = ribbon
        card._is_selected = False
        
        # 3D Hover & Click Animation
        def on_enter(event):
            if card._is_selected:
                return
            card.configure(
                fg_color="#1e293b",
                border_color=accent_color,
                border_width=2
            )
            card.grid_configure(padx=0, pady=(0, 4))
            ribbon.configure(height=6)
            hint_lbl.configure(text_color=accent_color)
            
        def on_leave(event):
            if card._is_selected:
                return
            card.configure(
                fg_color="#0f172a",
                border_color="#1e293b",
                border_width=1
            )
            card.grid_configure(padx=2, pady=2)
            ribbon.configure(height=4)
            hint_lbl.configure(text_color="#64748b")
            
        def on_click(event):
            self._on_kpi_card_clicked(category_key, title, accent_color, card)
            
        # Bind recursively to card and all child widgets
        for w in [card, t_lbl, v_lbl, hint_lbl, ribbon]:
            w.bind("<Enter>", on_enter)
            w.bind("<Leave>", on_leave)
            w.bind("<Button-1>", on_click)
            
        return card

    def _on_kpi_card_clicked(self, category_key, title, accent_color, clicked_card):
        """Handles user clicking a KPI card to display filtered trip details."""
        # Deselect previous active card
        if self.active_kpi_card and self.active_kpi_card.winfo_exists():
            self.active_kpi_card._is_selected = False
            self.active_kpi_card.configure(
                fg_color="#0f172a",
                border_color="#1e293b",
                border_width=1
            )
            self.active_kpi_card.grid_configure(padx=2, pady=2)
            if hasattr(self.active_kpi_card, "_ribbon"):
                self.active_kpi_card._ribbon.configure(height=4)
            if hasattr(self.active_kpi_card, "_hint_lbl"):
                self.active_kpi_card._hint_lbl.configure(text="Click to view details ➔", text_color="#64748b")
                
        # Activate newly clicked card
        self.active_kpi_card = clicked_card
        self.active_kpi_category = (category_key, title, accent_color)
        clicked_card._is_selected = True
        clicked_card.configure(
            fg_color="#1e293b",
            border_color=accent_color,
            border_width=2
        )
        clicked_card.grid_configure(padx=0, pady=(0, 4))
        if hasattr(clicked_card, "_ribbon"):
            clicked_card._ribbon.configure(height=6)
        if hasattr(clicked_card, "_hint_lbl"):
            clicked_card._hint_lbl.configure(text="Active category ✓", text_color=accent_color)
            
        # Render the filtered detail section
        self._render_detail_section(category_key, title, accent_color)

    def _render_performance_chart(self, kpis):
        """
        Renders a clean, dark-themed bar chart showing live trip statistics for the logged-in driver.
        """
        if not hasattr(self, "chart_card") or not self.chart_card.winfo_exists():
            return
            
        for child in self.chart_card.winfo_children():
            child.destroy()
            
        # Chart Card Title Bar
        chart_title_bar = ctk.CTkFrame(self.chart_card, fg_color="transparent")
        chart_title_bar.pack(fill="x", padx=16, pady=(14, 4))
        
        chart_title_lbl = ctk.CTkLabel(
            chart_title_bar,
            text="📊 Trip Performance Overview",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#f8fafc"
        )
        chart_title_lbl.pack(side="left")
        
        categories = ["Assigned", "In Progress", "Completed", "Rejected", "Today's"]
        counts = [
            int(kpis.get("assigned", 0)),
            int(kpis.get("in_progress", 0)),
            int(kpis.get("completed", 0)),
            int(kpis.get("rejected", 0)),
            int(kpis.get("today", 0))
        ]
        colors = ["#3b82f6", "#f59e0b", "#10b981", "#ef4444", "#8b5cf6"]
        
        try:
            fig = Figure(figsize=(7.8, 2.7), dpi=100, facecolor="#0f172a")
            ax = fig.add_subplot(111)
            ax.set_facecolor("#0f172a")
            
            bars = ax.bar(categories, counts, color=colors, width=0.52, edgecolor="#1e293b", linewidth=1.2, zorder=3)
            
            # Subtle grid lines
            ax.grid(axis="y", linestyle="--", alpha=0.25, color="#64748b", zorder=0)
            
            # Y-axis scaling
            max_val = max(counts) if max(counts) > 0 else 5
            ax.set_ylim(0, max_val + max(1, int(max_val * 0.28)))
            
            # Spines styling
            for spine in ["top", "right", "left", "bottom"]:
                ax.spines[spine].set_color("#334155")
                ax.spines[spine].set_linewidth(0.8)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            
            # Ticks styling
            ax.tick_params(axis="x", colors="#cbd5e1", labelsize=10)
            ax.tick_params(axis="y", colors="#94a3b8", labelsize=9)
            
            # Value annotation on top of each bar
            for bar in bars:
                height = bar.get_height()
                ax.annotate(
                    f"{int(height)}",
                    xy=(bar.get_x() + bar.get_width() / 2, height),
                    xytext=(0, 4),
                    textcoords="offset points",
                    ha="center",
                    va="bottom",
                    fontsize=11,
                    fontweight="bold",
                    color="#f8fafc"
                )
                
            fig.tight_layout()
            
            canvas = FigureCanvasTkAgg(fig, master=self.chart_card)
            canvas.draw()
            canvas_widget = canvas.get_tk_widget()
            canvas_widget.pack(fill="both", expand=True, padx=12, pady=(0, 12))
            self._chart_canvas = canvas
            self._chart_fig = fig
        except Exception as ex:
            logger.error(f"Error drawing trip performance chart: {ex}", exc_info=True)
            fallback_lbl = ctk.CTkLabel(
                self.chart_card,
                text="Performance Chart could not be rendered.",
                font=ctk.CTkFont(family="Segoe UI", size=12),
                text_color="#94a3b8"
            )
            fallback_lbl.pack(pady=30)

    def _render_detail_section(self, category_key, title, accent_color):
        """
        Renders the detailed trips table for the clicked KPI category.
        """
        if not hasattr(self, "detail_container") or not self.detail_container.winfo_exists():
            return
            
        for child in self.detail_container.winfo_children():
            child.destroy()
            
        trips = self.cached_trips if self.cached_trips is not None else []
        today_str = datetime.date.today().strftime("%Y-%m-%d")
        
        # Category filtering logic
        filtered_trips = []
        if category_key == "assigned":
            filtered_trips = list(trips)
        elif category_key == "in_progress":
            filtered_trips = [t for t in trips if str(t.get("trip_status", "")).strip().lower() == "in progress"]
        elif category_key == "completed":
            filtered_trips = [t for t in trips if str(t.get("trip_status", "")).strip().lower() == "completed"]
        elif category_key == "rejected":
            filtered_trips = [t for t in trips if str(t.get("trip_status", "")).strip().lower() == "rejected"]
        elif category_key == "today":
            filtered_trips = [
                t for t in trips 
                if t.get("start_date") == today_str 
                or t.get("end_date") == today_str 
                or (t.get("start_date") and t.get("end_date") and t.get("start_date") <= today_str <= t.get("end_date"))
            ]
            
        # Section Header Frame
        hdr_frame = ctk.CTkFrame(self.detail_container, fg_color="transparent")
        hdr_frame.pack(fill="x", padx=4, pady=(10, 8))
        
        title_lbl = ctk.CTkLabel(
            hdr_frame,
            text=f"📌 {title} Details ({len(filtered_trips)} Trips)",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#f8fafc"
        )
        title_lbl.pack(side="left")
        
        close_btn = ctk.CTkButton(
            hdr_frame,
            text="✕ Close Details",
            fg_color="#334155",
            hover_color="#475569",
            width=115,
            height=28,
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._close_detail_section
        )
        close_btn.pack(side="right")
        
        if not filtered_trips:
            empty_box = ctk.CTkFrame(self.detail_container, fg_color="#0f172a", corner_radius=10, border_width=1, border_color="#1e293b")
            empty_box.pack(fill="x", pady=5)
            empty_lbl = ctk.CTkLabel(
                empty_box,
                text=f"No {title.lower()} found for driver {self.driver_id}.",
                font=ctk.CTkFont(family="Segoe UI", size=13),
                text_color="#94a3b8"
            )
            empty_lbl.pack(pady=25)
            return
            
        # Table Frame
        tbl_frame = ctk.CTkFrame(self.detail_container, fg_color="#0f172a", corner_radius=10, border_width=1, border_color="#1e293b")
        tbl_frame.pack(fill="both", expand=True, pady=(0, 10))
        tbl_frame.grid_columnconfigure(0, weight=1)
        tbl_frame.grid_rowconfigure(0, weight=1)
        
        cols = ("trip_id", "truck_id", "source", "destination", "distance", "cargo_type", "start_date", "end_date", "trip_status")
        tree = ttk.Treeview(tbl_frame, columns=cols, show="headings", height=min(6, max(3, len(filtered_trips))), selectmode="browse")
        
        tree.heading("trip_id", text="Trip ID")
        tree.heading("truck_id", text="Truck ID")
        tree.heading("source", text="Source")
        tree.heading("destination", text="Destination")
        tree.heading("distance", text="Distance")
        tree.heading("cargo_type", text="Cargo Type")
        tree.heading("start_date", text="Start Date")
        tree.heading("end_date", text="End Date")
        tree.heading("trip_status", text="Status")
        
        tree.column("trip_id", width=80, anchor="center")
        tree.column("truck_id", width=80, anchor="center")
        tree.column("source", width=110, anchor="w")
        tree.column("destination", width=110, anchor="w")
        tree.column("distance", width=85, anchor="center")
        tree.column("cargo_type", width=95, anchor="center")
        tree.column("start_date", width=90, anchor="center")
        tree.column("end_date", width=90, anchor="center")
        tree.column("trip_status", width=95, anchor="center")
        
        for t in filtered_trips:
            dist_val = f"{t.get('distance', '0')} km" if t.get('distance') else "0 km"
            tree.insert("", "end", values=(
                t.get("trip_id", ""),
                t.get("truck_id", ""),
                t.get("source", ""),
                t.get("destination", ""),
                dist_val,
                t.get("cargo_type", ""),
                t.get("start_date", "") or "—",
                t.get("end_date", "") or "—",
                t.get("trip_status", "")
            ))
            
        vsb = ttk.Scrollbar(tbl_frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        
        tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        vsb.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=10)
        
        # Double-click to view complete trip modal
        def on_item_double_click(event):
            sel = tree.selection()
            if sel:
                row_vals = tree.item(sel[0], "values")
                if row_vals:
                    trip_obj = next((t for t in filtered_trips if t.get("trip_id") == row_vals[0]), None)
                    if trip_obj:
                        ViewTripDetailsWindow(self, trip_obj)
                        
        tree.bind("<Double-1>", on_item_double_click)

    def _close_detail_section(self):
        """Closes the detail section and resets active card styling."""
        if hasattr(self, "detail_container") and self.detail_container.winfo_exists():
            for child in self.detail_container.winfo_children():
                child.destroy()
                
        if self.active_kpi_card and self.active_kpi_card.winfo_exists():
            self.active_kpi_card._is_selected = False
            self.active_kpi_card.configure(
                fg_color="#0f172a",
                border_color="#1e293b",
                border_width=1
            )
            self.active_kpi_card.grid_configure(padx=2, pady=2)
            if hasattr(self.active_kpi_card, "_ribbon"):
                self.active_kpi_card._ribbon.configure(height=4)
            if hasattr(self.active_kpi_card, "_hint_lbl"):
                self.active_kpi_card._hint_lbl.configure(text="Click to view details ➔", text_color="#64748b")
                
        self.active_kpi_card = None
        self.active_kpi_category = None

    def _update_kpi_cards_values(self, kpis):
        self.cached_kpis = kpis
        if hasattr(self, "card_assigned") and self.card_assigned.winfo_exists():
            self._set_kpi_card_val(self.card_assigned, str(kpis.get("assigned", 0)))
        if hasattr(self, "card_progress") and self.card_progress.winfo_exists():
            self._set_kpi_card_val(self.card_progress, str(kpis.get("in_progress", 0)))
        if hasattr(self, "card_completed") and self.card_completed.winfo_exists():
            self._set_kpi_card_val(self.card_completed, str(kpis.get("completed", 0)))
        if hasattr(self, "card_rejected") and self.card_rejected.winfo_exists():
            self._set_kpi_card_val(self.card_rejected, str(kpis.get("rejected", 0)))
        if hasattr(self, "card_today") and self.card_today.winfo_exists():
            self._set_kpi_card_val(self.card_today, str(kpis.get("today", 0)))

    def _set_kpi_card_val(self, card_widget, value):
        if hasattr(card_widget, "_v_lbl") and card_widget._v_lbl.winfo_exists():
            card_widget._v_lbl.configure(text=str(value))
        else:
            for child in card_widget.winfo_children():
                if isinstance(child, ctk.CTkLabel) and child.cget("font").cget("size") == 28:
                    child.configure(text=str(value))

    def show_profile_view(self):
        """Builds and displays My Profile read-only details layout with query fallbacks."""
        self.clear_content_container()
        
        title = ctk.CTkLabel(
            self.content_container,
            text="Driver Profile",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color="#f8fafc"
        )
        title.pack(anchor="w", pady=(0, 20))
        
        self.profile_box = ctk.CTkFrame(self.content_container, fg_color="#0f172a", corner_radius=15, border_width=1, border_color="#1e293b")
        self.profile_box.pack(fill="both", expand=True, padx=10, pady=10)
        
        self.profile_box.grid_columnconfigure(0, weight=1)
        self.profile_box.grid_columnconfigure(1, weight=2)
        
        # Loading Indicator inside Profile Box
        self.loading_profile_lbl = ctk.CTkLabel(
            self.profile_box,
            text="Loading profile details from Snowflake...",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#3b82f6"
        )
        self.loading_profile_lbl.grid(row=0, column=0, columnspan=2, padx=20, pady=100)
        
        self.run_in_background(
            lambda: get_driver_profile(self.driver_id),
            on_success=self._render_profile_fields,
            on_failure=self._on_profile_load_failure
        )

    def _render_profile_fields(self, p):
        if not getattr(self, "_is_active", True) or not hasattr(self, "profile_box") or not self.profile_box.winfo_exists():
            return
            
        if hasattr(self, "loading_profile_lbl") and self.loading_profile_lbl.winfo_exists():
            self.loading_profile_lbl.destroy()
            
        if not p:
            p = {
                "driver_id": self.driver_id,
                "driver_name": "N/A",
                "mobile_number": "N/A",
                "email": "N/A",
                "address": "N/A",
                "driving_license_number": "N/A"
            }
            
        fields = [
            ("Driver ID:", p.get("driver_id", self.driver_id)),
            ("Driver Name:", p.get("driver_name", "N/A")),
            ("Mobile Number:", p.get("mobile_number", "N/A")),
            ("Email Address:", p.get("email", "N/A")),
            ("Residential Address:", p.get("address", "N/A")),
            ("Driving License Number:", p.get("driving_license_number", "N/A"))
        ]
        
        row_idx = 0
        for label_text, val_text in fields:
            lbl = ctk.CTkLabel(
                self.profile_box,
                text=label_text,
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                text_color="#94a3b8",
                anchor="w"
            )
            lbl.grid(row=row_idx, column=0, padx=35, pady=12, sticky="w")
            
            val = ctk.CTkLabel(
                self.profile_box,
                text=val_text,
                font=ctk.CTkFont(family="Segoe UI", size=13),
                text_color="#f8fafc",
                anchor="w"
            )
            val.grid(row=row_idx, column=1, padx=20, pady=12, sticky="w")
            row_idx += 1
            
        logger.info(f"Profile Loaded for driver: {self.driver_id}")

    def _on_profile_load_failure(self, error_msg):
        if not getattr(self, "_is_active", True) or not hasattr(self, "profile_box") or not self.profile_box.winfo_exists():
            return
            
        if hasattr(self, "loading_profile_lbl") and self.loading_profile_lbl.winfo_exists():
            self.loading_profile_lbl.destroy()
            
        error_lbl = ctk.CTkLabel(
            self.profile_box,
            text="Unable to load data from Snowflake.",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#ef4444"
        )
        error_lbl.grid(row=0, column=0, columnspan=2, padx=20, pady=30)
        
        self._render_profile_fields(None)
        messagebox.showerror("Error", f"❌ Failed to load Profile:\n{error_msg}", parent=self)

    def show_trips_view(self):
        """Displays assigned trips list with search and transition buttons inside a robust grid layout."""
        self.clear_content_container()
        
        # Configure layout row & column weights for content container grid
        self.content_container.grid_columnconfigure(0, weight=1)
        self.content_container.grid_rowconfigure(0, weight=0) # Title
        self.content_container.grid_rowconfigure(1, weight=0) # Toolbar
        self.content_container.grid_rowconfigure(2, weight=1) # Table Container (expands!)
        self.content_container.grid_rowconfigure(3, weight=0) # Button Pane / Footer Action Panel (fixed!)
        
        # Page Title
        title = ctk.CTkLabel(
            self.content_container,
            text="Assigned Shift Trips",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color="#f8fafc"
        )
        title.grid(row=0, column=0, sticky="w", pady=(0, 15))
        
        # Search & Toolbar container
        toolbar = ctk.CTkFrame(self.content_container, fg_color="#0f172a", height=55, corner_radius=8)
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        
        # Search entry
        self.search_entry = ctk.CTkEntry(
            toolbar,
            placeholder_text="Search Trip ID...",
            width=200,
            height=30,
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.search_entry.pack(side="left", padx=15, pady=12)
        
        # Search Trigger Button
        self.btn_search = ctk.CTkButton(
            toolbar,
            text="Search",
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            width=80,
            height=30,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_trip_search
        )
        self.btn_search.pack(side="left", padx=5, pady=12)
        
        # Refresh Trigger Button
        self.btn_refresh = ctk.CTkButton(
            toolbar,
            text="Refresh",
            fg_color="#334155",
            hover_color="#475569",
            width=90,
            height=30,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.refresh_all_data
        )
        self.btn_refresh.pack(side="left", padx=5, pady=12)
        
        # Treeview Table Container (takes up the expanding row 2)
        table_container = ctk.CTkFrame(self.content_container, fg_color="#0f172a", corner_radius=10)
        table_container.grid(row=2, column=0, sticky="nsew", pady=10)
        table_container.grid_columnconfigure(0, weight=1)
        table_container.grid_rowconfigure(0, weight=1)
        
        columns = ("trip_id", "truck_id", "source", "destination", "distance", "cargo_type", "start_date", "end_date", "driver_trip_salary", "trip_status")
        self.tree = ttk.Treeview(table_container, columns=columns, show="headings", selectmode="browse", height=10)
        
        # Column Headings
        self.tree.heading("trip_id", text="Trip ID")
        self.tree.heading("truck_id", text="Truck ID")
        self.tree.heading("source", text="Source")
        self.tree.heading("destination", text="Destination")
        self.tree.heading("distance", text="Distance")
        self.tree.heading("cargo_type", text="Cargo")
        self.tree.heading("start_date", text="Start Date")
        self.tree.heading("end_date", text="End Date")
        self.tree.heading("driver_trip_salary", text="Driver Trip Salary")
        self.tree.heading("trip_status", text="Status")
        
        # Columns widths
        self.tree.column("trip_id", anchor="center", width=70)
        self.tree.column("truck_id", anchor="center", width=80)
        self.tree.column("source", anchor="w", width=100)
        self.tree.column("destination", anchor="w", width=100)
        self.tree.column("distance", anchor="center", width=80)
        self.tree.column("cargo_type", anchor="center", width=90)
        self.tree.column("start_date", anchor="center", width=95)
        self.tree.column("end_date", anchor="center", width=95)
        self.tree.column("driver_trip_salary", anchor="e", width=120)
        self.tree.column("trip_status", anchor="center", width=90)
        
        self.tree.grid(row=0, column=0, padx=(15, 0), pady=15, sticky="nsew")
        
        self.scrollbar = ttk.Scrollbar(table_container, orient="vertical", command=self.tree.yview)
        self.scrollbar.grid(row=0, column=1, padx=(0, 15), pady=15, sticky="ns")
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        
        # Bind treeview selection change listener
        self.tree.bind("<<TreeviewSelect>>", self._on_trip_row_select)
        
        # Button controls footer - Row 3 (height 45, sticky="ew")
        self.btn_pane = ctk.CTkFrame(self.content_container, fg_color="transparent")
        self.btn_pane.grid(row=3, column=0, sticky="ew", pady=(10, 0))
        
        # Configure uniform columns for actions layout
        self.btn_pane.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1, uniform="btn_cols")
        self.btn_pane.grid_rowconfigure(0, weight=1)
        
        # View details
        self.btn_view = ctk.CTkButton(
            self.btn_pane,
            text="View Details",
            fg_color="#0891b2",
            hover_color="#0e7490",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_trip_view
        )
        self.btn_view.grid(row=0, column=0, padx=4, sticky="ew")
        
        # Start Trip
        self.btn_start = ctk.CTkButton(
            self.btn_pane,
            text="Start Trip",
            fg_color="#059669",
            hover_color="#047857",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_trip_start
        )
        self.btn_start.grid(row=0, column=1, padx=4, sticky="ew")
        
        # Trip Expenses
        self.btn_expenses = ctk.CTkButton(
            self.btn_pane,
            text="Trip Expenses",
            fg_color="#d97706",
            hover_color="#b45309",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_trip_expenses
        )
        self.btn_expenses.grid(row=0, column=2, padx=4, sticky="ew")
        
        # Complete Trip
        self.btn_complete = ctk.CTkButton(
            self.btn_pane,
            text="Complete Trip",
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_trip_complete
        )
        self.btn_complete.grid(row=0, column=3, padx=4, sticky="ew")
        
        # Reject Trip
        self.btn_reject = ctk.CTkButton(
            self.btn_pane,
            text="Reject Trip",
            fg_color="#ef4444",
            hover_color="#dc2626",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_trip_reject
        )
        self.btn_reject.grid(row=0, column=4, padx=4, sticky="ew")

        # Refresh List Footer Button
        self.btn_refresh_footer = ctk.CTkButton(
            self.btn_pane,
            text="Refresh List",
            fg_color="#334155",
            hover_color="#475569",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.refresh_all_data
        )
        self.btn_refresh_footer.grid(row=0, column=5, padx=4, sticky="ew")

        # Initial table list refresh
        self.refresh_trips_table()

    def _set_trip_buttons_state(self, state):
        if hasattr(self, "btn_view") and self.btn_view.winfo_exists():
            self.btn_view.configure(state=state)
        if hasattr(self, "btn_start") and self.btn_start.winfo_exists():
            self.btn_start.configure(state=state)
        if hasattr(self, "btn_expenses") and self.btn_expenses.winfo_exists():
            self.btn_expenses.configure(state=state)
        if hasattr(self, "btn_complete") and self.btn_complete.winfo_exists():
            self.btn_complete.configure(state=state)
        if hasattr(self, "btn_reject") and self.btn_reject.winfo_exists():
            self.btn_reject.configure(state=state)

    def _on_trip_row_select(self, event):
        selected = self.tree.selection()
        if not selected:
            self._set_trip_buttons_state("disabled")
            return
            
        row_vals = self.tree.item(selected[0], "values")
        if not row_vals or not row_vals[0] or row_vals[0] in ("Loading assigned trips...", "No Trips Assigned", "Unable to load data from Snowflake."):
            self._set_trip_buttons_state("disabled")
            return
            
        # View details is always available for valid trips
        if hasattr(self, "btn_view") and self.btn_view.winfo_exists():
            self.btn_view.configure(state="normal")
        
        status = str(row_vals[9]).strip().title() if len(row_vals) > 9 and row_vals[9] else ""
        
        if status in ("Completed", "Rejected"):
            # For Completed or Rejected trip: disable Start Trip, Trip Expenses, Complete Trip, and Reject Trip
            if hasattr(self, "btn_start") and self.btn_start.winfo_exists():
                self.btn_start.configure(state="disabled")
            if hasattr(self, "btn_expenses") and self.btn_expenses.winfo_exists():
                self.btn_expenses.configure(state="disabled")
            if hasattr(self, "btn_complete") and self.btn_complete.winfo_exists():
                self.btn_complete.configure(state="disabled")
            if hasattr(self, "btn_reject") and self.btn_reject.winfo_exists():
                self.btn_reject.configure(state="disabled")
        else:
            # Active / Non-completed / Non-rejected trips: restore existing button states/behavior
            if hasattr(self, "btn_expenses") and self.btn_expenses.winfo_exists():
                self.btn_expenses.configure(state="normal")
            if hasattr(self, "btn_complete") and self.btn_complete.winfo_exists():
                self.btn_complete.configure(state="normal")
                
            if status == "Scheduled":
                if hasattr(self, "btn_start") and self.btn_start.winfo_exists():
                    self.btn_start.configure(state="normal")
                if hasattr(self, "btn_reject") and self.btn_reject.winfo_exists():
                    self.btn_reject.configure(state="normal")
            else:
                # E.g., In Progress or other non-scheduled status
                if hasattr(self, "btn_start") and self.btn_start.winfo_exists():
                    self.btn_start.configure(state="disabled")
                if hasattr(self, "btn_reject") and self.btn_reject.winfo_exists():
                    self.btn_reject.configure(state="disabled")

    def refresh_trips_table(self):
        """Fetches and inserts assigned trips live from Snowflake database with background execution."""
        # Clear current treeview
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self.tree.insert("", "end", values=("Loading assigned trips...", "", "", "", "", "", "", "", "", ""))
        self._set_trip_buttons_state("disabled")
        
        self.run_in_background(
            lambda: get_assigned_trips(self.driver_id),
            on_success=self._on_trips_loaded,
            on_failure=self._on_trips_failed
        )

    def _on_trips_loaded(self, trips):
        if not getattr(self, "_is_active", True) or not hasattr(self, "tree") or not self.tree.winfo_exists():
            return
            
        # Preserve currently selected trip ID if any
        prev_selected_id = None
        selected = self.tree.selection()
        if selected:
            row_vals = self.tree.item(selected[0], "values")
            if row_vals and row_vals[0] and row_vals[0] not in ("Loading assigned trips...", "No Trips Assigned", "Unable to load data from Snowflake."):
                prev_selected_id = row_vals[0]
                
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Default all state actions to disabled until a row is selected
        self._set_trip_buttons_state("disabled")
        
        target_item = None
        if not trips:
            self.tree.insert("", "end", values=("No Trips Assigned", "", "", "", "", "", "", "", "", ""))
        else:
            for t in trips:
                t_id = t.get("trip_id", "")
                sal_val = t.get("driver_trip_salary")
                sal_str = f"₹{float(sal_val):,.2f}" if sal_val is not None and sal_val != "" else "Not Assigned"
                
                item = self.tree.insert("", "end", values=(
                    t_id,
                    t.get("truck_id", ""),
                    t.get("source", ""),
                    t.get("destination", ""),
                    t.get("distance", "0.0"),
                    t.get("cargo_type", "Other"),
                    t.get("start_date", ""),
                    t.get("end_date", ""),
                    sal_str,
                    t.get("trip_status", "Scheduled")
                ))
                if prev_selected_id and t_id == prev_selected_id:
                    target_item = item
                    
        # If there was a previously selected trip, re-select it so selection event fires and updates the buttons!
        if target_item:
            self.tree.selection_set(target_item)
            self.tree.see(target_item)
            self._on_trip_row_select(None)
        logger.info(f"Assigned Trips Loaded for driver: {self.driver_id}")

    def _on_trips_failed(self, error_msg):
        if not getattr(self, "_is_active", True) or not hasattr(self, "tree") or not self.tree.winfo_exists():
            return
            
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self._set_trip_buttons_state("disabled")
        self.tree.insert("", "end", values=("Unable to load data from Snowflake.", "", "", "", "", "", "", "", "", ""))
        messagebox.showerror("Error", f"❌ Failed to load trips:\n{error_msg}", parent=self)

    def handle_trip_search(self):
        query = self.search_entry.get().strip()
        if not query:
            self.refresh_trips_table()
            return
            
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self.tree.insert("", "end", values=("Searching assigned trips...", "", "", "", "", "", "", "", "", ""))
        self._set_trip_buttons_state("disabled")
        
        self.run_in_background(
            lambda: search_driver_trips(self.driver_id, query),
            on_success=self._on_search_results_loaded,
            on_failure=self._on_search_failed
        )

    def _on_search_results_loaded(self, results):
        if not getattr(self, "_is_active", True) or not hasattr(self, "tree") or not self.tree.winfo_exists():
            return
            
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self._set_trip_buttons_state("disabled")
        
        if not results:
            messagebox.showerror("Not Found", "❌ Trip ID not found or not assigned to you.", parent=self)
            self.refresh_trips_table()
        else:
            for t in results:
                t_id = t.get("trip_id", "")
                sal_val = t.get("driver_trip_salary")
                sal_str = f"₹{float(sal_val):,.2f}" if sal_val is not None and sal_val != "" else "Not Assigned"
                
                self.tree.insert("", "end", values=(
                    t_id,
                    t.get("truck_id", ""),
                    t.get("source", ""),
                    t.get("destination", ""),
                    t.get("distance", "0.0"),
                    t.get("cargo_type", "Other"),
                    t.get("start_date", ""),
                    t.get("end_date", ""),
                    sal_str,
                    t.get("trip_status", "Scheduled")
                ))

    def _on_search_failed(self, error_msg):
        if not getattr(self, "_is_active", True) or not hasattr(self, "tree") or not self.tree.winfo_exists():
            return
            
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._set_trip_buttons_state("disabled")
        messagebox.showerror("Error", f"❌ Search query failed:\n{error_msg}", parent=self)
        self.refresh_trips_table()

    def handle_trip_view(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Error", "⚠️ Please select a trip from the table.", parent=self)
            return
            
        trip_id = self.tree.item(selected[0], "values")[0]
        self._set_trip_buttons_state("disabled")
        
        self.run_in_background(
            lambda: get_trip_by_id(trip_id),
            on_success=self._on_trip_details_loaded,
            on_failure=self._on_trip_details_failed
        )

    def _on_trip_details_loaded(self, trip):
        self._set_trip_buttons_state("normal")
        if trip:
            ViewTripDetailsWindow(self, trip)
        else:
            messagebox.showerror("Error", "❌ Unable to load trip details.", parent=self)

    def _on_trip_details_failed(self, error_msg):
        self._set_trip_buttons_state("normal")
        messagebox.showerror("Error", f"❌ Failed to fetch trip details:\n{error_msg}", parent=self)

    def handle_trip_start(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Error", "⚠️ Please select a trip to start.", parent=self)
            return
            
        row_vals = self.tree.item(selected[0], "values")
        trip_id = row_vals[0]
        status = row_vals[9]
        
        if status != "Scheduled":
            messagebox.showerror("Status Error", f"❌ Trip status must be 'Scheduled' to start. Current status: '{status}'", parent=self)
            return
            
        confirm = messagebox.askyesno("Start Trip", f"Are you ready to start Trip '{trip_id}'?", parent=self)
        if not confirm:
            return
            
        self._set_trip_buttons_state("disabled")
        
        self.run_in_background(
            lambda: start_trip(trip_id, self.driver_id),
            on_success=self._on_trip_start_success,
            on_failure=self._on_trip_start_failed
        )

    def _on_trip_start_success(self, result):
        self._set_trip_buttons_state("disabled")
        success, msg = result
        if success:
            messagebox.showinfo("Trip Started", msg, parent=self)
            self.refresh_all_data()
        else:
            messagebox.showerror("Database Error", msg, parent=self)

    def _on_trip_start_failed(self, error_msg):
        self._set_trip_buttons_state("disabled")
        messagebox.showerror("Database Error", f"❌ Failed to start trip:\n{error_msg}", parent=self)

    def handle_trip_complete(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Required", "Please select a trip first.", parent=self)
            return
            
        row_vals = self.tree.item(selected[0], "values")
        if not row_vals or not row_vals[0] or row_vals[0] in ("Loading assigned trips...", "No Trips Assigned", "Unable to load data from Snowflake."):
            messagebox.showwarning("Selection Required", "Please select a trip first.", parent=self)
            return
            
        trip_id = str(row_vals[0]).strip()
        truck_id = str(row_vals[1]).strip()
        status = str(row_vals[9]).strip()
        
        # STEP 1: Check if trip is already completed
        if status.title() == "Completed":
            messagebox.showinfo("Trip Status", "Trip is already completed.", parent=self)
            return
            
        if status.title() == "Rejected":
            messagebox.showwarning("Trip Status", "Trip has been rejected.", parent=self)
            return
            
        # STEP 2: Check if expenses already exist for this trip in Snowflake TRIP_EXPENSES table
        def check_expense_worker():
            try:
                from trip_expences.trip_expences_service import has_expense as check_fn
                return check_fn(trip_id)
            except Exception:
                try:
                    from driver_portal.driver_portal_service import has_expense as check_fn
                    return check_fn(trip_id)
                except Exception:
                    return False
                    
        self.run_in_background(
            check_expense_worker,
            on_success=lambda exp_exists: self._on_complete_expense_checked(trip_id, truck_id, status, exp_exists),
            on_failure=lambda err: self._execute_complete_trip_prompt(trip_id)
        )

    def _on_complete_expense_checked(self, trip_id, truck_id, status, exp_exists):
        if not exp_exists:
            # STEP 3: If NO expense exists, open the existing Trip Expenses window
            trip_data = {
                "trip_id": trip_id,
                "driver_id": self.driver_id,
                "truck_id": truck_id,
                "trip_status": status
            }
            dialog_class = TripExpensesFormDialog if TripExpensesFormDialog else TripExpensesDialogWindow
            dialog_class(
                parent=self,
                trip_data=trip_data,
                run_background_callback=self.run_in_background,
                on_success_callback=lambda *args: self.refresh_all_data()
            )
        else:
            # STEP 4: If expense ALREADY EXISTS, do NOT open Trip Expenses; execute completion logic
            self._execute_complete_trip_prompt(trip_id)

    def _execute_complete_trip_prompt(self, trip_id):
        confirm = messagebox.askyesno("Complete Trip", f"Are you ready to finalize and complete Trip '{trip_id}'?", parent=self)
        if not confirm:
            return
        self._execute_complete_trip(trip_id)

    def _execute_complete_trip(self, trip_id):
        self.run_in_background(
            lambda: complete_trip(trip_id, self.driver_id),
            on_success=self._on_trip_complete_success,
            on_failure=self._on_trip_complete_failed
        )

    def _on_trip_complete_success(self, result):
        success, msg = result
        if success:
            messagebox.showinfo("Trip Completed", msg, parent=self)
            self.refresh_all_data()
        else:
            messagebox.showerror("Database Error", msg, parent=self)

    def _on_trip_complete_failed(self, error_msg):
        messagebox.showerror("Database Error", f"❌ Failed to complete trip:\n{error_msg}", parent=self)

    def handle_trip_reject(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Required", "Please select a trip first.", parent=self)
            return
            
        row_vals = self.tree.item(selected[0], "values")
        if not row_vals or not row_vals[0] or row_vals[0] in ("Loading assigned trips...", "No Trips Assigned", "Unable to load data from Snowflake."):
            messagebox.showwarning("Selection Required", "Please select a trip first.", parent=self)
            return
            
        trip_id = row_vals[0]
        status = row_vals[9]
        
        if status != "Scheduled":
            messagebox.showerror("Status Error", f"❌ Only 'Scheduled' trips can be rejected. Current status: '{status}'", parent=self)
            return
            
        RejectionDialogWindow(self, trip_id, self.driver_id, run_background_callback=self.run_in_background, on_success_callback=self.refresh_all_data)

    def handle_trip_expenses(self):
        """
        Handles Trip Expenses button action:
        ALWAYS opens the existing Trip Expenses window for the selected trip.
        """
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Required", "Please select a trip first.", parent=self)
            return
            
        row_vals = self.tree.item(selected[0], "values")
        if not row_vals or not row_vals[0] or row_vals[0] in ("Loading assigned trips...", "No Trips Assigned", "Unable to load data from Snowflake."):
            messagebox.showwarning("Selection Required", "Please select a trip first.", parent=self)
            return
            
        trip_id = str(row_vals[0]).strip()
        truck_id = str(row_vals[1]).strip()
        status = str(row_vals[9]).strip()
        
        trip_data = {
            "trip_id": trip_id,
            "driver_id": self.driver_id,
            "truck_id": truck_id,
            "trip_status": status
        }
        
        dialog_class = TripExpensesFormDialog if TripExpensesFormDialog else TripExpensesDialogWindow
        dialog_class(
            parent=self,
            trip_data=trip_data,
            run_background_callback=self.run_in_background,
            on_success_callback=lambda *args: self.refresh_all_data()
        )

    def refresh_all_data(self):
        # Performs a targeted query reload only for currently visible views
        if not getattr(self, "_is_active", True) or not self.driver_id:
            return
            
        logger.info(f"Portal Frame: Triggering refresh for driver: {self.driver_id}")
        if hasattr(self, "kpi_grid") and self.kpi_grid.winfo_exists():
            self.run_in_background(
                lambda: get_driver_kpis(self.driver_id),
                on_success=self._on_kpis_reloaded,
                on_failure=None
            )
        if hasattr(self, "tree") and self.tree.winfo_exists():
            self.refresh_trips_table()
        if hasattr(self, "profile_box") and self.profile_box.winfo_exists():
            self.run_in_background(
                lambda: get_driver_profile(self.driver_id),
                on_success=self._render_profile_fields,
                on_failure=self._on_profile_load_failure
            )

    def _on_kpis_reloaded(self, kpis):
        if not getattr(self, "_is_active", True):
            return
        self.cached_kpis = kpis
        if hasattr(self, "kpi_grid") and self.kpi_grid.winfo_exists():
            self._update_kpi_cards_values(kpis)

    def _trigger_logout(self):
        # Cleanly logs out the driver, clears session, and transitions to the Login screen.
        logger.info("Driver clicked Sign Out. Initiating clean teardown.")
        self.cleanup()
        
        try:
            clear_session()
        except Exception as ex:
            logger.error(f"Error clearing driver session: {ex}")
            
        if self.controller and hasattr(self.controller, "show_login_screen"):
            self.controller.show_login_screen()
        elif logout_user:
            logout_user(self.controller)


class DriverPortalApp(ctk.CTk):
    def __init__(self, driver_id=None):
        super().__init__()
        self.title("Logistics System - Standalone Driver Portal")
        
        # Standard window sizing and resizability
        self.geometry("1200x800")
        self.resizable(True, True)
        
        # Automatically start maximized with normal Windows title bar & window controls
        try:
            self.state("zoomed")
        except Exception:
            try:
                self.wm_state("zoomed")
            except Exception:
                pass
                
        # Clean close protocol on clicking 'X'
        self.protocol("WM_DELETE_WINDOW", self._on_window_close)
        
        # Main stack container
        self.container = ctk.CTkFrame(self, fg_color="#0b1329")
        self.container.pack(fill="both", expand=True)
        
        # Preload drivers list in background to avoid any main-thread blocking
        self._cached_drivers = ["DRV001", "DRV002", "DRV003", "DRV004", "DRV005", "DRV006", "DRV007", "DRV008"]
        self._fetch_drivers_async()
        
        if driver_id:
            self._load_portal(driver_id)
            return
            
        # Check active session first
        session = None
        try:
            session = get_current_session()
        except Exception as ex:
            traceback.print_exc()
            logger.error(f"Error checking current login session: {ex}", exc_info=True)
            
        if session and session.get("role") == "Driver" and session.get("user_id"):
            self._load_portal(session.get("user_id"))
        else:
            self._show_driver_login_dialog()

    def _fetch_drivers_async(self):
        def worker():
            try:
                d_list = get_all_drivers_list()
                if d_list:
                    self._cached_drivers = d_list
                    if hasattr(self, "combo_drivers") and self.combo_drivers.winfo_exists():
                        self.after(0, lambda: self._update_combo_values(d_list))
            except Exception as e:
                logger.error(f"Async fetch drivers error: {e}")
        threading.Thread(target=worker, daemon=True).start()

    def _update_combo_values(self, d_list):
        if hasattr(self, "combo_drivers") and self.combo_drivers.winfo_exists():
            curr = self.combo_drivers.get()
            self.combo_drivers.configure(values=d_list)
            if curr in d_list:
                self.combo_drivers.set(curr)
            elif d_list:
                self.combo_drivers.set(d_list[0])

    def _on_window_close(self):
        try:
            clear_session()
        except Exception:
            pass
        if hasattr(self, "mgmt_frame") and self.mgmt_frame:
            if hasattr(self.mgmt_frame, "cleanup"):
                self.mgmt_frame.cleanup()
            try:
                self.mgmt_frame.destroy()
            except Exception:
                pass
            self.mgmt_frame = None
        self.destroy()

    def _show_driver_login_dialog(self):
        for child in self.container.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
                
        self.login_dialog = ctk.CTkFrame(self.container, corner_radius=15, fg_color="#0f172a", width=420, height=320, border_width=1, border_color="#1e293b")
        self.login_dialog.place(relx=0.5, rely=0.5, anchor="center")
        
        lbl_title = ctk.CTkLabel(
            self.login_dialog,
            text="Driver Portal Login",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#2dd4bf"
        )
        lbl_title.pack(pady=(35, 15))
        
        lbl_select = ctk.CTkLabel(
            self.login_dialog,
            text="Select Driver ID from Snowflake:",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#94a3b8"
        )
        lbl_select.pack(pady=5)
        
        drivers = getattr(self, "_cached_drivers", ["DRV001", "DRV002", "DRV003", "DRV004", "DRV005"])
        self.combo_drivers = ctk.CTkComboBox(self.login_dialog, values=drivers, width=240, height=36, font=ctk.CTkFont(size=13))
        self.combo_drivers.pack(pady=(5, 25))
        self.combo_drivers.set(drivers[0])
        
        btn_enter = ctk.CTkButton(
            self.login_dialog,
            text="Launch Portal",
            fg_color="#0f766e",
            hover_color="#0d9488",
            width=180,
            height=38,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._on_portal_launch_submit
        )
        btn_enter.pack(pady=10)
        
        # Trigger background refresh of drivers list
        self._fetch_drivers_async()

    def _on_portal_launch_submit(self):
        driver_id = self.combo_drivers.get().strip()
        if not driver_id:
            messagebox.showerror("Selection Error", "Please select a Driver ID.")
            return
            
        if hasattr(self, "login_dialog") and self.login_dialog.winfo_exists():
            self.login_dialog.destroy()
            
        self._load_portal(driver_id)

    def _load_portal(self, driver_id):
        if hasattr(self, "mgmt_frame") and self.mgmt_frame and self.mgmt_frame.winfo_exists():
            if hasattr(self.mgmt_frame, "cleanup"):
                self.mgmt_frame.cleanup()
            self.mgmt_frame.destroy()
            self.mgmt_frame = None
            
        for child in self.container.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
                
        self.mgmt_frame = DriverPortalFrame(self.container, controller=self, driver_id=driver_id)
        self.mgmt_frame.pack(fill="both", expand=True)

    def show_login_screen(self):
        logger.info("Returning to Login Screen.")
        try:
            clear_session()
        except Exception as ex:
            logger.error(f"Error clearing session: {ex}")
            
        if hasattr(self, "mgmt_frame") and self.mgmt_frame:
            if hasattr(self.mgmt_frame, "cleanup"):
                self.mgmt_frame.cleanup()
            try:
                if self.mgmt_frame.winfo_exists():
                    self.mgmt_frame.destroy()
            except Exception:
                pass
            self.mgmt_frame = None
            
        for child in self.container.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
                
        self._show_driver_login_dialog()


if __name__ == "__main__":
    try:
        app = DriverPortalApp()
        app.mainloop()
    except Exception as e:
        traceback.print_exc()
        logger.critical(f"Driver Portal standalone crash: {e}", exc_info=True)
        sys.exit(1)
