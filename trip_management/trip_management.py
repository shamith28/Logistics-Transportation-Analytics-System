import os
import sys
import logging
import calendar
import threading
from datetime import datetime, date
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
    from trip_management.validation import validate_trip_profile
    from trip_management.trip_service import (
        get_all_trips,
        get_trip_by_id,
        add_trip,
        update_trip,
        delete_trip,
        search_trips,
        get_available_drivers,
        get_available_trucks,
        get_trips_bundle
    )
except (ModuleNotFoundError, ImportError):
    from validation import validate_trip_profile
    from trip_service import (
        get_all_trips,
        get_trip_by_id,
        add_trip,
        update_trip,
        delete_trip,
        search_trips,
        get_available_drivers,
        get_available_trucks,
        get_trips_bundle
    )

# Import Trip Expences service and Admin Dialog
try:
    from trip_expences.trip_expences_service import get_trip_expenses_for_admin, open_fuel_bill_pdf
    try:
        from trip_expences.admin_trip_expenses_dialog import AdminTripExpensesDialog
    except (ModuleNotFoundError, ImportError):
        from trip_expences.admin_trip_expences_dialog import AdminTripExpensesDialog
except (ModuleNotFoundError, ImportError):
    try:
        from trip_expences_service import get_trip_expenses_for_admin, open_fuel_bill_pdf
        try:
            from admin_trip_expenses_dialog import AdminTripExpensesDialog
        except (ModuleNotFoundError, ImportError):
            from admin_trip_expences_dialog import AdminTripExpensesDialog
    except Exception:
        get_trip_expenses_for_admin = None
        open_fuel_bill_pdf = None
        AdminTripExpensesDialog = None

# Import Financial and Notification Services
try:
    from authentication.financial_service import save_trip_revenue, get_trip_revenue
    from authentication.notification_service import create_notification
except ImportError:
    import sys
    sys.path.append(os.path.join(PROJECT_ROOT, "authentication"))
    from financial_service import save_trip_revenue, get_trip_revenue
    from notification_service import create_notification

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Configure CustomTkinter default themes
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class DatePickerDialog(ctk.CTkToplevel):
    """
    A modern, styled modal calendar date picker pop-up dialog.
    Allows user to browse months/years and select a date in YYYY-MM-DD format.
    """
    def __init__(self, parent, target_entry=None, initial_date=None, on_select=None):
        super().__init__(parent)
        self.target_entry = target_entry
        self.on_select = on_select
        
        self.title("Select Date")
        self.geometry("340x380")
        self.resizable(False, False)
        
        # Modal configuration
        self.transient(parent)
        self.grab_set()
        
        # Determine initial view date
        today = date.today()
        if initial_date:
            try:
                dt = datetime.strptime(str(initial_date).strip(), "%Y-%m-%d").date()
                self.selected_year = dt.year
                self.selected_month = dt.month
                self.selected_day = dt.day
            except Exception:
                self.selected_year = today.year
                self.selected_month = today.month
                self.selected_day = today.day
        else:
            self.selected_year = today.year
            self.selected_month = today.month
            self.selected_day = today.day
            
        self.current_year = self.selected_year
        self.current_month = self.selected_month
        
        self._build_ui()
        self._render_calendar()
        
        # Center over parent
        self.update_idletasks()
        try:
            px = parent.winfo_rootx() + (parent.winfo_width() - 340) // 2
            py = parent.winfo_rooty() + (parent.winfo_height() - 380) // 2
            self.geometry(f"+{max(0, px)}+{max(0, py)}")
        except Exception:
            pass

    def _build_ui(self):
        self.configure(fg_color="#0f172a")
        
        # Header frame: Prev Month, Month Year Label, Next Month
        self.header_frame = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=8)
        self.header_frame.pack(fill="x", padx=12, pady=(12, 6))
        
        self.btn_prev = ctk.CTkButton(
            self.header_frame, text="◀", width=36, height=30,
            fg_color="#334155", hover_color="#475569",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._prev_month
        )
        self.btn_prev.pack(side="left", padx=6, pady=6)
        
        self.lbl_month_year = ctk.CTkLabel(
            self.header_frame, text="",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#60a5fa"
        )
        self.lbl_month_year.pack(side="left", expand=True, pady=6)
        
        self.btn_next = ctk.CTkButton(
            self.header_frame, text="▶", width=36, height=30,
            fg_color="#334155", hover_color="#475569",
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self._next_month
        )
        self.btn_next.pack(side="right", padx=6, pady=6)
        
        # Day names header
        self.days_header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.days_header_frame.pack(fill="x", padx=12, pady=2)
        for i in range(7):
            self.days_header_frame.grid_columnconfigure(i, weight=1, uniform="cal_col")
            
        day_names = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]
        for idx, name in enumerate(day_names):
            lbl = ctk.CTkLabel(
                self.days_header_frame, text=name,
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color="#94a3b8" if idx < 5 else "#f87171"
            )
            lbl.grid(row=0, column=idx, pady=2)
            
        # Calendar Grid Frame
        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True, padx=12, pady=4)
        for i in range(7):
            self.grid_frame.grid_columnconfigure(i, weight=1, uniform="cal_col")
            
        # Bottom controls: Today & Cancel
        self.bottom_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.bottom_frame.pack(fill="x", padx=12, pady=(4, 12))
        
        self.btn_today = ctk.CTkButton(
            self.bottom_frame, text="Today", width=80, height=28,
            fg_color="#0f766e", hover_color="#0d9488",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._select_today
        )
        self.btn_today.pack(side="left", padx=4)
        
        self.btn_cancel = ctk.CTkButton(
            self.bottom_frame, text="Cancel", width=80, height=28,
            fg_color="#334155", hover_color="#475569",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self.destroy
        )
        self.btn_cancel.pack(side="right", padx=4)

    def _render_calendar(self):
        for widget in self.grid_frame.winfo_children():
            widget.destroy()
            
        month_name = calendar.month_name[self.current_month]
        self.lbl_month_year.configure(text=f"{month_name} {self.current_year}")
        
        cal = calendar.monthcalendar(self.current_year, self.current_month)
        today = date.today()
        
        for r_idx, week in enumerate(cal):
            self.grid_frame.grid_rowconfigure(r_idx, weight=1)
            for c_idx, day_num in enumerate(week):
                if day_num == 0:
                    lbl_empty = ctk.CTkLabel(self.grid_frame, text="")
                    lbl_empty.grid(row=r_idx, column=c_idx, padx=2, pady=2, sticky="nsew")
                else:
                    day_date = date(self.current_year, self.current_month, day_num)
                    is_past = day_date < today
                    
                    if is_past:
                        btn = ctk.CTkButton(
                            self.grid_frame,
                            text=str(day_num),
                            width=32,
                            height=28,
                            fg_color="#0f172a",
                            hover_color="#0f172a",
                            text_color="#475569",
                            state="disabled",
                            font=ctk.CTkFont(family="Segoe UI", size=11),
                            corner_radius=6
                        )
                    else:
                        is_today = (day_date == today)
                        is_selected = (self.current_year == self.selected_year and self.current_month == self.selected_month and day_num == self.selected_day)
                        
                        if is_selected:
                            fg = "#2563eb"
                            hover = "#1d4ed8"
                            text_color = "#ffffff"
                        elif is_today:
                            fg = "#0f766e"
                            hover = "#0d9488"
                            text_color = "#ffffff"
                        else:
                            fg = "#1e293b"
                            hover = "#334155"
                            text_color = "#f8fafc"
                            
                        btn = ctk.CTkButton(
                            self.grid_frame,
                            text=str(day_num),
                            width=32,
                            height=28,
                            fg_color=fg,
                            hover_color=hover,
                            text_color=text_color,
                            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold" if (is_selected or is_today) else "normal"),
                            corner_radius=6,
                            command=lambda d=day_num: self._choose_day(d)
                        )
                    btn.grid(row=r_idx, column=c_idx, padx=2, pady=2, sticky="nsew")

    def _prev_month(self):
        if self.current_month == 1:
            self.current_month = 12
            self.current_year -= 1
        else:
            self.current_month -= 1
        self._render_calendar()

    def _next_month(self):
        if self.current_month == 12:
            self.current_month = 1
            self.current_year += 1
        else:
            self.current_month += 1
        self._render_calendar()

    def _choose_day(self, day_num):
        chosen_date_str = f"{self.current_year:04d}-{self.current_month:02d}-{day_num:02d}"
        if self.target_entry:
            curr_state = self.target_entry.cget("state")
            if curr_state == "disabled":
                self.target_entry.configure(state="normal")
                self.target_entry.delete(0, "end")
                self.target_entry.insert(0, chosen_date_str)
                self.target_entry.configure(state="disabled")
            else:
                self.target_entry.delete(0, "end")
                self.target_entry.insert(0, chosen_date_str)
        if self.on_select:
            self.on_select(chosen_date_str)
        self.destroy()

    def _select_today(self):
        today = date.today()
        self.current_year = today.year
        self.current_month = today.month
        self._choose_day(today.day)


class RecordRevenueDialog(ctk.CTkToplevel):
    """
    A modern, styled modal dialog to record or update trip revenue.
    """
    def __init__(self, parent, trip_id, current_revenue=None, current_date=None, current_desc=None, on_success=None):
        super().__init__(parent)
        self.trip_id = trip_id
        self.on_success = on_success
        
        self.title(f"Record Revenue - {trip_id}")
        self.geometry("400x380")
        self.resizable(False, False)
        
        self.transient(parent)
        self.grab_set()
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=2)
        
        # Header
        self.lbl_title = ctk.CTkLabel(
            self,
            text=f"RECORD REVENUE: {trip_id}",
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="#eab308"
        )
        self.lbl_title.grid(row=0, column=0, columnspan=2, pady=15, sticky="ew")
        
        # Field 1: Amount
        self.lbl_amount = ctk.CTkLabel(self, text="Revenue Amount (₹):", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        self.lbl_amount.grid(row=1, column=0, padx=20, pady=10, sticky="w")
        
        self.entry_amount = ctk.CTkEntry(self, height=32)
        self.entry_amount.grid(row=1, column=1, padx=20, pady=10, sticky="ew")
        if current_revenue is not None:
            self.entry_amount.insert(0, f"{current_revenue:.2f}")
            
        # Field 2: Date
        self.lbl_date = ctk.CTkLabel(self, text="Revenue Date:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        self.lbl_date.grid(row=2, column=0, padx=20, pady=10, sticky="w")
        
        self.date_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.date_frame.grid(row=2, column=1, padx=20, pady=10, sticky="ew")
        self.date_frame.grid_columnconfigure(0, weight=1)
        
        self.entry_date = ctk.CTkEntry(self.date_frame, height=32)
        self.entry_date.grid(row=0, column=0, padx=(0, 5), sticky="ew")
        self.entry_date.insert(0, current_date if current_date else date.today().strftime("%Y-%m-%d"))
        
        self.btn_date_picker = ctk.CTkButton(
            self.date_frame,
            text="📅",
            width=36,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            command=self.open_date_picker
        )
        self.btn_date_picker.grid(row=0, column=1, sticky="e")
        
        # Field 3: Description
        self.lbl_desc = ctk.CTkLabel(self, text="Description:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        self.lbl_desc.grid(row=3, column=0, padx=20, pady=10, sticky="w")
        
        self.entry_desc = ctk.CTkEntry(self, height=32)
        self.entry_desc.grid(row=3, column=1, padx=20, pady=10, sticky="ew")
        if current_desc:
            self.entry_desc.insert(0, current_desc)
            
        # Save Button
        self.btn_save = ctk.CTkButton(
            self,
            text="Save Revenue",
            fg_color="#eab308",
            hover_color="#ca8a04",
            text_color="#0f172a",
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.handle_save
        )
        self.btn_save.grid(row=4, column=0, columnspan=2, padx=20, pady=25, sticky="ew")
        
    def open_date_picker(self):
        DatePickerDialog(self, target_entry=self.entry_date, initial_date=self.entry_date.get().strip())
        
    def handle_save(self):
        amount_str = self.entry_amount.get().strip()
        date_str = self.entry_date.get().strip()
        desc = self.entry_desc.get().strip()
        
        if not amount_str:
            messagebox.showerror("Error", "❌ Please enter a revenue amount.", parent=self)
            return
            
        try:
            amount = float(amount_str)
            if amount < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "❌ Revenue amount must be a non-negative number.", parent=self)
            return
            
        if not date_str:
            messagebox.showerror("Error", "❌ Please enter a revenue date.", parent=self)
            return
            
        try:
            datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Error", "❌ Invalid date format. Use YYYY-MM-DD.", parent=self)
            return
            
        success, msg, action = save_trip_revenue(self.trip_id, amount, date_str, desc)
        if success:
            messagebox.showinfo("Success", msg, parent=self)
            try:
                # Log notification ONLY after Snowflake commit succeeds!
                parent_frame = self.master
                driver_id = getattr(parent_frame, "selected_driver_id", "")
                truck_id = getattr(parent_frame, "selected_truck_id", "")
                
                event_t = "Revenue Added" if action == "INSERT" else "Revenue Updated"
                title_t = "Revenue Added" if action == "INSERT" else "Revenue Updated"
                msg_t = f"Admin recorded ₹{amount:,.2f} revenue for Trip {self.trip_id}." if action == "INSERT" else f"Admin updated revenue to ₹{amount:,.2f} for Trip {self.trip_id}."
                
                create_notification(
                    event_type=event_t,
                    title=title_t,
                    message=msg_t,
                    module_name="Revenue",
                    record_id=self.trip_id,
                    driver_id=driver_id,
                    truck_id=truck_id,
                    trip_id=self.trip_id
                )
            except Exception as ne:
                logger.error(f"Notification error: {ne}")
                
            if self.on_success:
                self.on_success()
            self.destroy()
        else:
            messagebox.showerror("Error", msg, parent=self)


class ViewTripWindow(ctk.CTkToplevel):
    """
    A read-only detail popup window that summarizes a trip's current details and associated expenses.
    """
    def __init__(self, parent, trip):
        super().__init__(parent)
        
        self.title(f"Trip Details - {trip['trip_id']}")
        self.geometry("500x720")
        self.resizable(False, False)
        
        # Keep window on top (modal behavior)
        self.transient(parent)
        self.grab_set()
        
        # Configure layout grids
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        # Main Frame (Scrollable)
        self.main_frame = ctk.CTkScrollableFrame(self, corner_radius=15, fg_color="#0f172a")  # Slate-900
        self.main_frame.grid(row=0, column=0, padx=15, pady=15, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)
        self.main_frame.grid_columnconfigure(1, weight=2)
        
        # Title Label
        self.title_label = ctk.CTkLabel(
            self.main_frame,
            text=f"TRIP DETAILS: {trip['trip_id']}",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#60a5fa"
        )
        self.title_label.grid(row=0, column=0, columnspan=2, pady=(15, 15), sticky="ew")
        
        # Fields layout
        row_idx = 1
        salary_val = trip.get("driver_trip_salary")
        salary_str = f"₹{float(salary_val):,.2f}" if salary_val is not None and salary_val != "" else "₹0.00"
        
        fields = [
            ("Trip ID:", trip["trip_id"]),
            ("Driver ID:", trip["driver_id"]),
            ("Truck ID:", trip["truck_id"]),
            ("Source:", trip["source"]),
            ("Destination:", trip["destination"]),
            ("Distance:", f"{trip['distance']} KM"),
            ("Cargo Type:", trip["cargo_type"]),
            ("Start Date:", trip["start_date"] if trip["start_date"] else "N/A"),
            ("End Date:", trip["end_date"] if trip["end_date"] else "N/A"),
            ("Trip Status:", trip["trip_status"]),
            ("Driver Salary:", salary_str)
        ]
        
        for lbl_txt, val_txt in fields:
            lbl = ctk.CTkLabel(
                self.main_frame,
                text=lbl_txt,
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color="#94a3b8",
                anchor="w"
            )
            lbl.grid(row=row_idx, column=0, padx=20, pady=4, sticky="w")
            
            val = ctk.CTkLabel(
                self.main_frame,
                text=val_txt,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                text_color="#f8fafc",
                anchor="w"
            )
            val.grid(row=row_idx, column=1, padx=10, pady=4, sticky="w")
            
            # Highlight status color
            if lbl_txt == "Trip Status:":
                status_colors = {
                    "Scheduled": "#f59e0b",     # Amber
                    "In Progress": "#3b82f6",   # Blue
                    "Completed": "#10b981",     # Green
                    "Cancelled": "#ef4444",     # Red
                    "Rejected": "#ef4444"
                }
                val.configure(text_color=status_colors.get(val_txt, "#ffffff"), font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"))
                
            row_idx += 1
            
        # --- TRIP EXPENCES SECTION ---
        row_idx += 1
        exp_header = ctk.CTkLabel(
            self.main_frame,
            text="TRIP EXPENCES",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#2dd4bf"
        )
        exp_header.grid(row=row_idx, column=0, columnspan=2, pady=(18, 8), sticky="w", padx=20)
        row_idx += 1
        
        # Load expenses from Snowflake
        exp_data = None
        if get_trip_expenses_for_admin:
            try:
                exp_data = get_trip_expenses_for_admin(trip["trip_id"])
            except Exception as ex:
                logger.error(f"Error loading expenses in ViewTripWindow: {ex}")
                
        if exp_data:
            fuel_exp = exp_data.get("fuel_expense", 0.0)
            other_exp = exp_data.get("other_expense", 0.0)
            total_exp = exp_data.get("total_expense", 0.0)
            bill_path = exp_data.get("fuel_bill_path", "")
            
            exp_fields = [
                ("Fuel Expense:", f"₹{fuel_exp:,.2f}"),
                ("Other Expense:", f"₹{other_exp:,.2f}"),
                ("Total Expense:", f"₹{total_exp:,.2f}")
            ]
            for e_lbl, e_val in exp_fields:
                lbl = ctk.CTkLabel(
                    self.main_frame,
                    text=e_lbl,
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                    text_color="#94a3b8",
                    anchor="w"
                )
                lbl.grid(row=row_idx, column=0, padx=20, pady=4, sticky="w")
                
                val = ctk.CTkLabel(
                    self.main_frame,
                    text=e_val,
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold" if e_lbl == "Total Expense:" else "normal"),
                    text_color="#2dd4bf" if e_lbl == "Total Expense:" else "#f8fafc",
                    anchor="w"
                )
                val.grid(row=row_idx, column=1, padx=10, pady=4, sticky="w")
                row_idx += 1
                
            # Fuel Bill Open Button
            lbl_b = ctk.CTkLabel(
                self.main_frame,
                text="Fuel Bill:",
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color="#94a3b8",
                anchor="w"
            )
            lbl_b.grid(row=row_idx, column=0, padx=20, pady=6, sticky="w")
            
            if bill_path:
                btn_open_bill = ctk.CTkButton(
                    self.main_frame,
                    text="Open Fuel Bill",
                    fg_color="#0891b2",
                    hover_color="#0e7490",
                    height=30,
                    width=130,
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                    command=lambda p=bill_path: self._open_bill(p)
                )
                btn_open_bill.grid(row=row_idx, column=1, padx=10, pady=6, sticky="w")
            else:
                lbl_no_bill = ctk.CTkLabel(
                    self.main_frame,
                    text="No fuel bill uploaded for this trip.",
                    font=ctk.CTkFont(family="Segoe UI", size=12),
                    text_color="#64748b"
                )
                lbl_no_bill.grid(row=row_idx, column=1, padx=10, pady=6, sticky="w")
            row_idx += 1
        else:
            lbl_no_exp = ctk.CTkLabel(
                self.main_frame,
                text="No expenses submitted for this trip.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color="#94a3b8"
            )
            lbl_no_exp.grid(row=row_idx, column=0, columnspan=2, padx=20, pady=6, sticky="w")
            row_idx += 1
            
        # --- TRIP FINANCE SECTION ---
        exp_total_val = 0.0
        if exp_data:
            exp_total_val = exp_data.get("total_expense", 0.0)
            
        rev_data = None
        try:
            rev_data = get_trip_revenue(trip["trip_id"])
        except Exception as rex:
            logger.error(f"Error loading revenue in ViewTripWindow: {rex}")
            
        fin_header = ctk.CTkLabel(
            self.main_frame,
            text="TRIP FINANCE",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#eab308"
        )
        fin_header.grid(row=row_idx, column=0, columnspan=2, pady=(18, 8), sticky="w", padx=20)
        row_idx += 1
        
        if rev_data:
            rev_amount = rev_data.get("revenue_amount", 0.0)
            salary_val = float(trip.get("driver_trip_salary")) if trip.get("driver_trip_salary") is not None and trip.get("driver_trip_salary") != "" else 0.0
            net_profit = rev_amount - exp_total_val - salary_val
            fin_fields = [
                ("Revenue Amount:", f"₹{rev_amount:,.2f}"),
                ("Net Profit:", f"₹{net_profit:,.2f}"),
                ("Description:", rev_data.get("description", ""))
            ]
            for f_lbl, f_val in fin_fields:
                lbl = ctk.CTkLabel(
                    self.main_frame,
                    text=f_lbl,
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                    text_color="#94a3b8",
                    anchor="w"
                )
                lbl.grid(row=row_idx, column=0, padx=20, pady=4, sticky="w")
                
                val = ctk.CTkLabel(
                    self.main_frame,
                    text=f_val,
                    font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold" if f_lbl == "Net Profit:" else "normal"),
                    text_color="#10b981" if (f_lbl == "Net Profit:" and net_profit >= 0) else ("#ef4444" if f_lbl == "Net Profit:" else "#f8fafc"),
                    anchor="w"
                )
                val.grid(row=row_idx, column=1, padx=10, pady=4, sticky="w")
                row_idx += 1
        else:
            lbl_no_rev = ctk.CTkLabel(
                self.main_frame,
                text="Revenue: Not Recorded",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color="#94a3b8"
            )
            lbl_no_rev.grid(row=row_idx, column=0, columnspan=2, padx=20, pady=4, sticky="w")
            row_idx += 1
            
            lbl_no_prof = ctk.CTkLabel(
                self.main_frame,
                text="Net Profit: Not Available",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic", weight="bold"),
                text_color="#94a3b8"
            )
            lbl_no_prof.grid(row=row_idx, column=0, columnspan=2, padx=20, pady=4, sticky="w")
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
        self.close_button.grid(row=row_idx, column=0, columnspan=2, pady=(25, 15), padx=20, sticky="ew")

    def _open_bill(self, bill_path):
        if open_fuel_bill_pdf:
            success, msg = open_fuel_bill_pdf(bill_path)
            if not success:
                messagebox.showwarning("Fuel Bill", msg, parent=self)
        else:
            messagebox.showinfo("Fuel Bill Path", f"Bill Path: {bill_path}", parent=self)


import queue

class TripManagementFrame(ctk.CTkFrame):
    """
    Main Trip Management layout frame. Contains Search Bar, Treeview Table,
    and Form Editor for trips. All database operations run in background threads
    and communicate safely with the UI via a thread-safe queue.
    """
    def __init__(self, parent, controller=None):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # State references
        self.selected_trip_id = None
        self._is_loading = False
        self._is_submitting = False
        self._current_trips_cache = {}
        self.current_fuel_bill_path = ""
        self._gui_queue = queue.Queue()
        
        self._build_style()
        self._build_search_bar()
        self._build_main_split_layout()
        
        # Start queue processing loop on the main Tkinter thread
        self._process_gui_queue()
        
        # Asynchronously populate initial list after window is mapped
        self._dispatch_to_main(self.refresh_list)
        
    def _process_gui_queue(self):
        """Processes callbacks from background worker threads safely on the main UI thread."""
        try:
            while True:
                func, args = self._gui_queue.get_nowait()
                try:
                    func(*args)
                except Exception as e:
                    logger.error(f"Error executing GUI task: {e}", exc_info=True)
        except queue.Empty:
            pass
        finally:
            try:
                if self.winfo_exists():
                    self.after(50, self._process_gui_queue)
            except Exception:
                pass

    def _dispatch_to_main(self, func, *args):
        """Thread-safe method to dispatch execution to the main UI thread."""
        self._gui_queue.put((func, args))
        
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
            background=[("selected", "#2563eb")],  # Blue-600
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
            background=[("active", "#1e3a8a")]  # Dark Blue
        )

    def _build_search_bar(self):
        """Builds the top toolbar panel with search criteria controls."""
        self.top_pane = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f172a", height=65)  # Slate-900
        self.top_pane.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        self.top_pane.grid_columnconfigure(3, weight=1)
        
        # Section Title
        self.title_label = ctk.CTkLabel(
            self.top_pane,
            text="Trip Directory",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#60a5fa"
        )
        self.title_label.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Search criteria label
        self.search_label = ctk.CTkLabel(
            self.top_pane,
            text="Search by Trip ID:",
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
        self.search_entry.bind("<Return>", lambda e: self.handle_search())
        
        # Status Filter frame container next to search entry
        self.status_filter_frame = ctk.CTkFrame(self.top_pane, fg_color="transparent")
        self.status_filter_frame.grid(row=0, column=3, padx=15, pady=15, sticky="w")
        
        self.status_filter_label = ctk.CTkLabel(
            self.status_filter_frame,
            text="Trip Status:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.status_filter_label.pack(side="left", padx=(0, 5))
        
        self.status_filter_menu = ctk.CTkOptionMenu(
            self.status_filter_frame,
            values=["All", "Scheduled", "In Progress", "Completed", "Rejected"],
            width=130,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=lambda v: self.handle_search()
        )
        self.status_filter_menu.pack(side="left", padx=5)
        self.status_filter_menu.set("All")
        
        # Toolbar actions frame
        self.search_btns = ctk.CTkFrame(self.top_pane, fg_color="transparent")
        self.search_btns.grid(row=0, column=4, padx=(10, 20), pady=15, sticky="e")
        
        # Search Button
        self.search_btn = ctk.CTkButton(
            self.search_btns,
            text="Search",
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
            text="Refresh",
            width=110,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_refresh
        )
        self.refresh_btn.pack(side="left", padx=5)
        
        # Trip Expences Button (Admin Read-Only View of All Submitted Expenses)
        self.btn_expenses = ctk.CTkButton(
            self.search_btns,
            text="Trip Expences",
            width=120,
            height=32,
            fg_color="#0891b2",
            hover_color="#0e7490",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.open_admin_trip_expenses
        )
        self.btn_expenses.pack(side="left", padx=5)

    def _build_main_split_layout(self):
        """Constructs the two-column split layout for Table (left) and Form (right)."""
        self.split_container = ctk.CTkFrame(self, fg_color="transparent")
        self.split_container.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        
        # Table (left) gets more space than Form (right)
        self.split_container.grid_columnconfigure(0, weight=5, minsize=500)
        self.split_container.grid_columnconfigure(1, weight=3, minsize=380)
        self.split_container.grid_rowconfigure(0, weight=1)
        
        # Left Panel (Table container)
        self.table_frame = ctk.CTkFrame(self.split_container, corner_radius=10, fg_color="#0f172a")
        self.table_frame.grid(row=0, column=0, padx=(0, 10), pady=0, sticky="nsew")
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(0, weight=1)
        
        self._build_treeview_table()
        
        # Right Panel (Form Editor container)
        self.form_frame = ctk.CTkScrollableFrame(self.split_container, corner_radius=10, label_text="Trip Details Profile", label_font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), label_text_color="#60a5fa")
        self.form_frame.grid(row=0, column=1, padx=(10, 0), pady=0, sticky="nsew")
        self.form_frame.grid_columnconfigure(0, weight=1)
        self.form_frame.grid_columnconfigure(1, weight=1)
        
        self._build_editor_form()

    def _build_treeview_table(self):
        """Builds the styled table listing all trip columns."""
        columns = ("trip_id", "driver_id", "truck_id", "source", "destination", "distance", "cargo_type", "start_date", "end_date", "trip_status", "actions")
        
        self.tree = ttk.Treeview(self.table_frame, columns=columns, show="headings", selectmode="browse")
        
        # Headings
        self.tree.heading("trip_id", text="Trip ID")
        self.tree.heading("driver_id", text="Driver ID")
        self.tree.heading("truck_id", text="Truck ID")
        self.tree.heading("source", text="Source")
        self.tree.heading("destination", text="Destination")
        self.tree.heading("distance", text="Distance")
        self.tree.heading("cargo_type", text="Cargo")
        self.tree.heading("start_date", text="Start Date")
        self.tree.heading("end_date", text="End Date")
        self.tree.heading("trip_status", text="Status")
        self.tree.heading("actions", text="Actions")
        
        # Column formatting
        self.tree.column("trip_id", anchor="center", width=70)
        self.tree.column("driver_id", anchor="center", width=80)
        self.tree.column("truck_id", anchor="center", width=80)
        self.tree.column("source", anchor="w", width=100)
        self.tree.column("destination", anchor="w", width=100)
        self.tree.column("distance", anchor="center", width=70)
        self.tree.column("cargo_type", anchor="center", width=80)
        self.tree.column("start_date", anchor="center", width=95)
        self.tree.column("end_date", anchor="center", width=95)
        self.tree.column("trip_status", anchor="center", width=90)
        self.tree.column("actions", anchor="center", width=80)
        
        # Grid Treeview & Scrollbar
        self.tree.grid(row=0, column=0, padx=(15, 0), pady=15, sticky="nsew")
        
        self.scrollbar = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        self.scrollbar.grid(row=0, column=1, padx=(0, 15), pady=15, sticky="ns")
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        
        self.tree.bind("<<TreeviewSelect>>", self.on_row_select)

    def _build_editor_form(self):
        """Constructs fields, placeholders and controls in the scrollable panel."""
        row_idx = 0
        
        # --- Field 1: Trip ID (Auto-Generated) ---
        self.lbl_id = self._create_form_label("Trip ID (Auto)", row_idx, 0)
        self.entry_id = ctk.CTkEntry(self.form_frame, height=32, state="disabled")
        self.entry_id.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 2: Driver ID (ComboBox) ---
        self.lbl_driver = self._create_form_label("Driver ID *", row_idx, 0)
        self.entry_driver = ctk.CTkComboBox(self.form_frame, values=[], height=32, state="readonly")
        self.entry_driver.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 3: Truck ID (ComboBox) ---
        self.lbl_truck = self._create_form_label("Truck ID *", row_idx, 0)
        self.entry_truck = ctk.CTkComboBox(self.form_frame, values=[], height=32, state="readonly")
        self.entry_truck.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 4: Source (Required) ---
        self.lbl_source = self._create_form_label("Source *", row_idx, 0)
        self.entry_source = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_source.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 5: Destination (Required) ---
        self.lbl_dest = self._create_form_label("Destination *", row_idx, 0)
        self.entry_dest = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_dest.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 6: Distance (Required) ---
        self.lbl_distance = self._create_form_label("Distance (KM) *", row_idx, 0)
        self.entry_distance = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_distance.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Field 7: Cargo Type (Required) ---
        self.lbl_cargo = self._create_form_label("Cargo Type *", row_idx, 0)
        self.menu_cargo = ctk.CTkOptionMenu(
            self.form_frame,
            values=["Food", "Electronics", "Furniture", "Steel", "Cement", "Medicine", "Textiles", "Other"],
            height=32
        )
        self.menu_cargo.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.menu_cargo.set("Food")
        row_idx += 1
        
        # --- Field 8: Start Date (Required with Calendar Picker) ---
        self.lbl_start = self._create_form_label("Start Date *", row_idx, 0)
        self.start_date_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.start_date_frame.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.start_date_frame.grid_columnconfigure(0, weight=1)
        
        self.entry_start = ctk.CTkEntry(self.start_date_frame, height=32)
        self.entry_start.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        self.entry_start.bind("<Button-1>", lambda e: self.open_start_date_picker())
        
        self.btn_cal_start = ctk.CTkButton(
            self.start_date_frame,
            text="📅",
            width=36,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(size=14),
            command=self.open_start_date_picker
        )
        self.btn_cal_start.grid(row=0, column=1, sticky="e")
        row_idx += 1
        
        # --- Field 9: End Date (Required with Calendar Picker) ---
        self.lbl_end = self._create_form_label("End Date *", row_idx, 0)
        self.end_date_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.end_date_frame.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.end_date_frame.grid_columnconfigure(0, weight=1)
        
        self.entry_end = ctk.CTkEntry(self.end_date_frame, height=32)
        self.entry_end.grid(row=0, column=0, padx=(0, 6), sticky="ew")
        self.entry_end.bind("<Button-1>", lambda e: self.open_end_date_picker())
        
        self.btn_cal_end = ctk.CTkButton(
            self.end_date_frame,
            text="📅",
            width=36,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(size=14),
            command=self.open_end_date_picker
        )
        self.btn_cal_end.grid(row=0, column=1, sticky="e")
        row_idx += 1
        
        # --- Field 10: Trip Status (Required) ---
        self.lbl_status = self._create_form_label("Trip Status *", row_idx, 0)
        self.menu_status = ctk.CTkOptionMenu(
            self.form_frame,
            values=["Scheduled", "In Progress", "Completed", "Cancelled"],
            height=32
        )
        self.menu_status.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        self.menu_status.set("Scheduled")
        row_idx += 1
        
        # --- Field 11: Driver Trip Salary ---
        self.lbl_salary = self._create_form_label("Driver Trip Salary (₹) *", row_idx, 0)
        self.entry_salary = ctk.CTkEntry(self.form_frame, height=32)
        self.entry_salary.grid(row=row_idx, column=1, padx=10, pady=6, sticky="ew")
        row_idx += 1
        
        # --- Action Buttons Layout Grid ---
        self.actions_pane = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.actions_pane.grid(row=row_idx, column=0, columnspan=2, padx=10, pady=(20, 10), sticky="ew")
        self.actions_pane.grid_columnconfigure((0, 1), weight=1, uniform="ctrl_buttons")
        row_idx += 1
        
        # Add Trip Button
        self.btn_add = ctk.CTkButton(
            self.actions_pane,
            text="Add Trip",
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
        
        # Delete Trip Button
        self.btn_delete = ctk.CTkButton(
            self.actions_pane,
            text="Delete Trip",
            fg_color="#ef4444",        # Red-500
            hover_color="#dc2626",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_delete
        )
        self.btn_delete.grid(row=1, column=0, padx=(0, 5), pady=5, sticky="ew")
        
        # View Details Button
        self.btn_view = ctk.CTkButton(
            self.actions_pane,
            text="View Trip",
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
        row_idx += 1
        
        # --- SECTION: TRIP EXPENCES (Admin Visibility) ---
        self.exp_frame = ctk.CTkFrame(self.form_frame, corner_radius=10, fg_color="#0f172a", border_width=1, border_color="#334155")
        self.exp_frame.grid(row=row_idx, column=0, columnspan=2, padx=10, pady=(5, 20), sticky="ew")
        self.exp_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.lbl_exp_header = ctk.CTkLabel(
            self.exp_frame,
            text="TRIP EXPENCES",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#2dd4bf"
        )
        self.lbl_exp_header.grid(row=0, column=0, columnspan=2, padx=15, pady=(12, 6), sticky="w")
        
        self.lbl_exp_status = ctk.CTkLabel(
            self.exp_frame,
            text="No expenses submitted for this trip.",
            font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
            text_color="#94a3b8"
        )
        self.lbl_exp_status.grid(row=1, column=0, columnspan=2, padx=15, pady=4, sticky="w")
        
        self.lbl_exp_fuel = ctk.CTkLabel(
            self.exp_frame,
            text="Fuel Expense: ₹0.00",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#e2e8f0"
        )
        self.lbl_exp_fuel.grid(row=2, column=0, columnspan=2, padx=15, pady=2, sticky="w")
        
        self.lbl_exp_other = ctk.CTkLabel(
            self.exp_frame,
            text="Other Expense: ₹0.00",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#e2e8f0"
        )
        self.lbl_exp_other.grid(row=3, column=0, columnspan=2, padx=15, pady=2, sticky="w")
        
        self.lbl_exp_total = ctk.CTkLabel(
            self.exp_frame,
            text="Total Expense: ₹0.00",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color="#2dd4bf"
        )
        self.lbl_exp_total.grid(row=4, column=0, columnspan=2, padx=15, pady=(2, 8), sticky="w")
        
        self.btn_open_fuel_bill = ctk.CTkButton(
            self.exp_frame,
            text="Open Fuel Bill",
            fg_color="#0891b2",
            hover_color="#0e7490",
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            state="disabled",
            command=self._handle_admin_open_bill
        )
        self.btn_open_fuel_bill.grid(row=5, column=0, columnspan=2, padx=15, pady=(4, 15), sticky="ew")
        row_idx += 1
        
        # --- SECTION: TRIP FINANCE (Admin Revenue Entry) ---
        self.rev_frame = ctk.CTkFrame(self.form_frame, corner_radius=10, fg_color="#0f172a", border_width=1, border_color="#334155")
        self.rev_frame.grid(row=row_idx, column=0, columnspan=2, padx=10, pady=(5, 20), sticky="ew")
        self.rev_frame.grid_columnconfigure((0, 1), weight=1)
        
        self.lbl_rev_header = ctk.CTkLabel(
            self.rev_frame,
            text="TRIP FINANCE",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color="#eab308"
        )
        self.lbl_rev_header.grid(row=0, column=0, columnspan=2, padx=15, pady=(12, 6), sticky="w")
        
        self.lbl_rev_status = ctk.CTkLabel(
            self.rev_frame,
            text="Revenue: Not Recorded",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#e2e8f0"
        )
        self.lbl_rev_status.grid(row=1, column=0, columnspan=2, padx=15, pady=2, sticky="w")
        
        self.lbl_rev_expenses = ctk.CTkLabel(
            self.rev_frame,
            text="Total Expenses: ₹0.00",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#e2e8f0"
        )
        self.lbl_rev_expenses.grid(row=2, column=0, columnspan=2, padx=15, pady=2, sticky="w")
        
        self.lbl_rev_salary = ctk.CTkLabel(
            self.rev_frame,
            text="Driver Salary: ₹0.00",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#e2e8f0"
        )
        self.lbl_rev_salary.grid(row=3, column=0, columnspan=2, padx=15, pady=2, sticky="w")
        
        self.lbl_rev_profit = ctk.CTkLabel(
            self.rev_frame,
            text="Net Profit: Not Available",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#e2e8f0"
        )
        self.lbl_rev_profit.grid(row=4, column=0, columnspan=2, padx=15, pady=(2, 8), sticky="w")
        
        self.btn_record_revenue = ctk.CTkButton(
            self.rev_frame,
            text="Record Revenue",
            fg_color="#eab308",
            hover_color="#ca8a04",
            text_color="#0f172a",
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._handle_record_revenue
        )
        self.btn_record_revenue.grid(row=5, column=0, columnspan=2, padx=15, pady=(4, 15), sticky="ew")

    def open_start_date_picker(self):
        """Opens the date picker dialog for Start Date."""
        if self.entry_start.cget("state") == "disabled":
            return
        DatePickerDialog(self, target_entry=self.entry_start, initial_date=self.entry_start.get().strip())

    def open_end_date_picker(self):
        """Opens the date picker dialog for End Date."""
        if self.entry_end.cget("state") == "disabled":
            return
        DatePickerDialog(self, target_entry=self.entry_end, initial_date=self.entry_end.get().strip())

    def _create_form_label(self, text, row, col):
        lbl = ctk.CTkLabel(
            self.form_frame,
            text=text,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            anchor="w"
        )
        lbl.grid(row=row, column=col, padx=10, pady=6, sticky="w")
        return lbl

    def populate_expenses(self, trip_id: str | None):
        """Asynchronously fetches and renders Trip Expences details for the selected trip."""
        self.current_fuel_bill_path = ""
        if not trip_id:
            self.lbl_exp_status.configure(text="Select a trip to view expenses.", text_color="#94a3b8")
            self.lbl_exp_fuel.configure(text="Fuel Expense: ₹0.00")
            self.lbl_exp_other.configure(text="Other Expense: ₹0.00")
            self.lbl_exp_total.configure(text="Total Expense: ₹0.00")
            self.btn_open_fuel_bill.configure(state="disabled", text="Open Fuel Bill")
            return
            
        self.lbl_exp_status.configure(text="Loading expenses...", text_color="#94a3b8")
        
        def exp_worker():
            exp = None
            if get_trip_expenses_for_admin:
                try:
                    exp = get_trip_expenses_for_admin(trip_id)
                except Exception as e:
                    logger.error(f"Error fetching trip expenses for admin: {e}", exc_info=True)
            self._dispatch_to_main(self._render_expenses, exp, trip_id)
            
        threading.Thread(target=exp_worker, daemon=True).start()

    def _render_expenses(self, exp: dict | None, trip_id: str):
        # Prevent race condition if user has selected a different trip in the meantime
        if self.selected_trip_id != trip_id:
            return
            
        if exp:
            f_val = exp.get("fuel_expense", 0.0)
            o_val = exp.get("other_expense", 0.0)
            t_val = exp.get("total_expense", 0.0)
            b_path = exp.get("fuel_bill_path", "")
            self.current_fuel_bill_path = b_path
            
            self.lbl_exp_status.configure(text=f"Expense ID: {exp.get('expense_id', 'N/A')}", text_color="#60a5fa")
            self.lbl_exp_fuel.configure(text=f"Fuel Expense: ₹{f_val:,.2f}")
            self.lbl_exp_other.configure(text=f"Other Expense: ₹{o_val:,.2f}")
            self.lbl_exp_total.configure(text=f"Total Expense: ₹{t_val:,.2f}")
            
            if b_path:
                self.btn_open_fuel_bill.configure(state="normal", text="Open Fuel Bill")
            else:
                self.btn_open_fuel_bill.configure(state="disabled", text="No Fuel Bill Uploaded")
        else:
            self.current_fuel_bill_path = ""
            self.lbl_exp_status.configure(text="No expenses submitted for this trip.", text_color="#94a3b8")
            self.lbl_exp_fuel.configure(text="Fuel Expense: ₹0.00")
            self.lbl_exp_other.configure(text="Other Expense: ₹0.00")
            self.lbl_exp_total.configure(text="Total Expense: ₹0.00")
            self.btn_open_fuel_bill.configure(state="disabled", text="Open Fuel Bill")

    def _handle_admin_open_bill(self):
        if not self.current_fuel_bill_path:
            messagebox.showinfo("Fuel Bill", "No fuel bill uploaded for this trip.", parent=self)
            return
            
        if open_fuel_bill_pdf:
            success, msg = open_fuel_bill_pdf(self.current_fuel_bill_path)
            if not success:
                messagebox.showwarning("Fuel Bill Error", msg, parent=self)
        else:
            messagebox.showinfo("Fuel Bill", f"Path: {self.current_fuel_bill_path}", parent=self)

    def populate_finance(self, trip_id: str | None):
        """Asynchronously fetches and renders Trip Finance details for the selected trip."""
        if not trip_id:
            self.lbl_rev_status.configure(text="Revenue: Not Recorded")
            if hasattr(self, "lbl_rev_expenses"):
                self.lbl_rev_expenses.configure(text="Total Expenses: ₹0.00")
            if hasattr(self, "lbl_rev_salary"):
                self.lbl_rev_salary.configure(text="Driver Salary: ₹0.00")
            self.lbl_rev_profit.configure(text="Net Profit: Not Available", text_color="#94a3b8")
            self.btn_record_revenue.configure(state="disabled")
            return
            
        self.btn_record_revenue.configure(state="normal")
        
        def fin_worker():
            rev = None
            exp = None
            try:
                rev = get_trip_revenue(trip_id)
                if get_trip_expenses_for_admin:
                    exp = get_trip_expenses_for_admin(trip_id)
            except Exception as e:
                logger.error(f"Error fetching trip finance for admin: {e}")
            self._dispatch_to_main(self._render_finance, rev, exp, trip_id)
            
        threading.Thread(target=fin_worker, daemon=True).start()

    def _render_finance(self, rev: dict | None, exp: dict | None, trip_id: str):
        if self.selected_trip_id != trip_id:
            return
            
        exp_total = exp.get("total_expense", 0.0) if exp else 0.0
        
        # Get driver salary from cached trip details
        cached_trip = self._current_trips_cache.get(trip_id)
        driver_salary = 0.0
        if cached_trip:
            try:
                sal_val = cached_trip.get("driver_trip_salary")
                driver_salary = float(sal_val) if sal_val is not None and str(sal_val).strip() != "" else 0.0
            except ValueError:
                driver_salary = 0.0
                
        self.lbl_rev_expenses.configure(text=f"Total Expenses: ₹{exp_total:,.2f}")
        self.lbl_rev_salary.configure(text=f"Driver Salary: ₹{driver_salary:,.2f}")
        
        if rev:
            rev_amount = rev.get("revenue_amount", 0.0)
            net_profit = rev_amount - exp_total - driver_salary
            self.lbl_rev_status.configure(text=f"Revenue: ₹{rev_amount:,.2f}")
            self.lbl_rev_profit.configure(
                text=f"Net Profit: ₹{net_profit:,.2f}",
                text_color="#10b981" if net_profit >= 0 else "#ef4444"
            )
        else:
            self.lbl_rev_status.configure(text="Revenue: Not Recorded")
            self.lbl_rev_profit.configure(text="Net Profit: Not Available", text_color="#94a3b8")

    def _handle_record_revenue(self):
        if not self.selected_trip_id:
            messagebox.showwarning("Revenue Warning", "Please select a trip first.", parent=self)
            return
            
        rev_amount = None
        rev_date = None
        rev_desc = None
        try:
            rev = get_trip_revenue(self.selected_trip_id)
            if rev:
                rev_amount = rev.get("revenue_amount")
                rev_date = rev.get("revenue_date")
                rev_desc = rev.get("description")
        except Exception as e:
            logger.error(f"Error fetching existing revenue: {e}")
            
        dialog = RecordRevenueDialog(
            self,
            trip_id=self.selected_trip_id,
            current_revenue=rev_amount,
            current_date=rev_date,
            current_desc=rev_desc,
            on_success=lambda: self.populate_finance(self.selected_trip_id)
        )
        dialog.focus()

    def populate_form(self, trip):
        """Populates form controls with the values of the selected trip and enforces completed lock."""
        self.clear_form(clear_table_selection=False)
        
        self.selected_trip_id = trip["trip_id"]
        status = str(trip.get("trip_status", "")).strip().title()
        is_completed = (status == "Completed")
        
        # Update trip ID
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, "end")
        self.entry_id.insert(0, trip["trip_id"])
        self.entry_id.configure(state="disabled")
        
        # Populate entries
        self.entry_source.delete(0, "end")
        self.entry_source.insert(0, trip.get("source", "") or "")
        
        self.entry_dest.delete(0, "end")
        self.entry_dest.insert(0, trip.get("destination", "") or "")
        
        self.entry_distance.delete(0, "end")
        self.entry_distance.insert(0, str(trip.get("distance", "")) if trip.get("distance") is not None else "")
        
        self.entry_start.delete(0, "end")
        self.entry_start.insert(0, str(trip.get("start_date", "") or ""))
        
        self.entry_end.delete(0, "end")
        self.entry_end.insert(0, str(trip.get("end_date", "") or ""))
        
        # Set ComboBox / OptionMenu values
        self.entry_driver.set(trip.get("driver_id", "") or "")
        self.entry_truck.set(trip.get("truck_id", "") or "")
        self.menu_cargo.set(trip.get("cargo_type", "Food") or "Food")
        self.menu_status.set(trip.get("trip_status", "Scheduled") or "Scheduled")
        
        self.entry_salary.delete(0, "end")
        sal = trip.get("driver_trip_salary")
        self.entry_salary.insert(0, f"{float(sal):.2f}" if sal is not None and sal != "" else "0.00")
        
        # Lock form and disable Add Trip / Update Details if trip status is Completed or In Progress
        if status in ("In Progress", "Completed"):
            self.entry_source.configure(state="disabled")
            self.entry_dest.configure(state="disabled")
            self.entry_distance.configure(state="disabled")
            self.entry_start.configure(state="disabled")
            self.btn_cal_start.configure(state="disabled")
            self.entry_end.configure(state="disabled")
            self.btn_cal_end.configure(state="disabled")
            self.entry_driver.configure(state="disabled")
            self.entry_truck.configure(state="disabled")
            self.menu_cargo.configure(state="disabled")
            self.menu_status.configure(state="disabled")
            self.entry_salary.configure(state="disabled")
            self.btn_update.configure(state="disabled")
            self.btn_add.configure(state="disabled")
        else:
            self.entry_source.configure(state="normal")
            self.entry_dest.configure(state="normal")
            self.entry_distance.configure(state="normal")
            self.entry_start.configure(state="normal")
            self.btn_cal_start.configure(state="normal")
            self.entry_end.configure(state="normal")
            self.btn_cal_end.configure(state="normal")
            self.entry_driver.configure(state="readonly")
            self.entry_truck.configure(state="readonly")
            self.menu_cargo.configure(state="normal")
            self.menu_status.configure(state="normal")
            self.entry_salary.configure(state="normal")
            self.btn_update.configure(state="normal")
            self.btn_add.configure(state="normal")

    def clear_form(self, clear_table_selection=True):
        """Clears all form controls and resets options to default."""
        self.selected_trip_id = None
        
        if clear_table_selection:
            # Clear treeview selection highlight
            for item in self.tree.selection():
                self.tree.selection_remove(item)
                
        # Re-enable inputs before clearing
        self.entry_source.configure(state="normal")
        self.entry_dest.configure(state="normal")
        self.entry_distance.configure(state="normal")
        self.entry_start.configure(state="normal")
        self.btn_cal_start.configure(state="normal")
        self.entry_end.configure(state="normal")
        self.btn_cal_end.configure(state="normal")
        self.entry_driver.configure(state="readonly")
        self.entry_truck.configure(state="readonly")
        self.menu_cargo.configure(state="normal")
        self.menu_status.configure(state="normal")
        self.entry_salary.configure(state="normal")
        self.btn_update.configure(state="normal")
        self.btn_add.configure(state="normal")
        
        # Clear fields
        self.entry_id.configure(state="normal")
        self.entry_id.delete(0, "end")
        self.entry_id.configure(state="disabled")
        
        self.entry_source.delete(0, "end")
        self.entry_dest.delete(0, "end")
        self.entry_distance.delete(0, "end")
        self.entry_start.delete(0, "end")
        self.entry_end.delete(0, "end")
        self.entry_salary.delete(0, "end")
        
        self.entry_driver.set("")
        self.entry_truck.set("")
        
        # Reset default choices
        self.menu_cargo.set("Food")
        self.menu_status.set("Scheduled")
        
        # Reset expense section
        self.populate_expenses(None)
        self.populate_finance(None)

    def collect_form_data(self) -> dict:
        """Extracts data values from editor fields into a dictionary."""
        return {
            "driver_id": self.entry_driver.get().strip(),
            "truck_id": self.entry_truck.get().strip(),
            "source": self.entry_source.get().strip(),
            "destination": self.entry_dest.get().strip(),
            "distance": self.entry_distance.get().strip(),
            "cargo_type": self.menu_cargo.get().strip(),
            "start_date": self.entry_start.get().strip(),
            "end_date": self.entry_end.get().strip(),
            "trip_status": self.menu_status.get().strip(),
            "driver_trip_salary": self.entry_salary.get().strip()
        }

    # --- Event Handlers ---
    
    def on_row_select(self, event):
        selected_items = self.tree.selection()
        if not selected_items:
            return
            
        item_id = selected_items[0]
        row_values = self.tree.item(item_id, "values")
        if not row_values or row_values[0] in ("Loading trips...", "Searching trips..."):
            return
            
        trip_id = row_values[0]
        
        # Use cached dictionary or build from row values for instant UI response
        if trip_id in self._current_trips_cache:
            trip = self._current_trips_cache[trip_id]
        else:
            trip = {
                "trip_id": row_values[0],
                "driver_id": row_values[1],
                "truck_id": row_values[2],
                "source": row_values[3],
                "destination": row_values[4],
                "distance": row_values[5],
                "cargo_type": row_values[6],
                "start_date": row_values[7],
                "end_date": row_values[8],
                "trip_status": row_values[9],
                "driver_trip_salary": "0.00"
            }
            self._current_trips_cache[trip_id] = trip
            
        self.populate_form(trip)
        self.populate_expenses(trip_id)
        self.populate_finance(trip_id)

    def handle_refresh(self):
        self.search_entry.delete(0, "end")
        if hasattr(self, "status_filter_menu"):
            self.status_filter_menu.set("All")
        self.clear_form()
        self.refresh_list()
        logger.info("Trip refresh triggered.")

    def handle_search(self):
        query_id = self.search_entry.get().strip()
        # If search field is empty, simply show all trips without error or freezing
        if not query_id:
            self.refresh_list()
            return
            
        if self._is_loading:
            return
            
        self._is_loading = True
        self.search_btn.configure(state="disabled")
        
        # Show searching state in tree
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.tree.insert("", "end", values=("Searching trips...", "", "", "", "", "", "", "", "", "", ""))
        
        def search_worker():
            try:
                results = search_trips(query_id)
                self._dispatch_to_main(self._on_search_success, results)
            except Exception as e:
                logger.error(f"Search error: {e}", exc_info=True)
                self._dispatch_to_main(self._on_search_error, str(e))
                
        threading.Thread(target=search_worker, daemon=True).start()

    def _on_search_success(self, results: list[dict]):
        self._is_loading = False
        self.search_btn.configure(state="normal")
        
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        status_filter = self.status_filter_menu.get() if hasattr(self, "status_filter_menu") else "All"
        filtered_results = []
        for t in results:
            self._current_trips_cache[t["trip_id"]] = t
            if status_filter != "All" and t["trip_status"] != status_filter:
                continue
            filtered_results.append(t)
            
        if not filtered_results:
            messagebox.showerror("Not Found", "❌ Trip ID not found matching the selected status filter.", parent=self)
        else:
            for t in filtered_results:
                self.tree.insert("", "end", values=(
                    t["trip_id"],
                    t["driver_id"],
                    t["truck_id"],
                    t["source"],
                    t["destination"],
                    t["distance"],
                    t["cargo_type"],
                    t["start_date"],
                    t["end_date"],
                    t["trip_status"],
                    "View/Edit"
                ))
            children = self.tree.get_children()
            if children:
                self.tree.selection_set(children[0])

    def _on_search_error(self, error_msg: str):
        self._is_loading = False
        self.search_btn.configure(state="normal")
        for item in self.tree.get_children():
            self.tree.delete(item)
        messagebox.showerror("Search Error", "Unable to search trips. Please check the database connection and try again.", parent=self)

    def refresh_list(self):
        """Asynchronously reloads the Treeview table with all records and updates available drivers & trucks."""
        if self._is_loading:
            return
            
        self._is_loading = True
        self.refresh_btn.configure(state="disabled")
        
        # Display non-blocking loading state
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.tree.insert("", "end", values=("Loading trips...", "", "", "", "", "", "", "", "", "", ""))
        
        def load_worker():
            try:
                trips, drivers, trucks = get_trips_bundle()
                self._dispatch_to_main(self._on_refresh_success, trips, drivers, trucks)
            except Exception as e:
                logger.error(f"Error loading trips bundle: {e}", exc_info=True)
                self._dispatch_to_main(self._on_refresh_error, str(e))
                
        threading.Thread(target=load_worker, daemon=True).start()

    def _on_refresh_success(self, trips: list[dict], drivers: list[str], trucks: list[str]):
        self._is_loading = False
        self.refresh_btn.configure(state="normal")
        
        # Clear loading row
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Update cache & tree rows
        self._current_trips_cache.clear()
        status_filter = self.status_filter_menu.get() if hasattr(self, "status_filter_menu") else "All"
        filtered_trips = []
        for t in trips:
            self._current_trips_cache[t["trip_id"]] = t
            
            if status_filter != "All" and t["trip_status"] != status_filter:
                continue
                
            filtered_trips.append(t)
            self.tree.insert("", "end", values=(
                t["trip_id"],
                t["driver_id"],
                t["truck_id"],
                t["source"],
                t["destination"],
                t["distance"],
                t["cargo_type"],
                t["start_date"],
                t["end_date"],
                t["trip_status"],
                "View/Edit"
            ))
            
        # Update dropdowns
        self.entry_driver.configure(values=drivers)
        self.entry_truck.configure(values=trucks)
        logger.info(f"Loaded {len(trips)} (filtered to {len(filtered_trips)}) trips, {len(drivers)} available drivers, {len(trucks)} available trucks.")

    def _on_refresh_error(self, error_msg: str):
        self._is_loading = False
        self.refresh_btn.configure(state="normal")
        for item in self.tree.get_children():
            self.tree.delete(item)
        messagebox.showerror("Connection Error", "Unable to load trips. Please check the database connection and try again.", parent=self)

    def handle_add(self):
        if self.btn_add.cget("state") == "disabled":
            return
            
        if self.selected_trip_id:
            cached_trip = self._current_trips_cache.get(self.selected_trip_id)
            if cached_trip and str(cached_trip.get("trip_status", "")).strip().title() == "Completed":
                return

        form_data = self.collect_form_data()
        
        # Validate data
        is_valid, err_msg = validate_trip_profile(form_data)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        if self._is_submitting:
            return
            
        self._is_submitting = True
        self.btn_add.configure(state="disabled")
        
        def add_worker():
            try:
                success, message, new_id = add_trip(form_data)
                self._dispatch_to_main(self._on_add_finished, success, message, new_id)
            except Exception as e:
                logger.error(f"Async add_trip error: {e}", exc_info=True)
                self._dispatch_to_main(self._on_add_finished, False, f"❌ Failed to add trip: {e}", "")
                
        threading.Thread(target=add_worker, daemon=True).start()

    def _on_add_finished(self, success: bool, message: str, new_id: str):
        self._is_submitting = False
        self.btn_add.configure(state="normal")
        
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            self.clear_form()
        else:
            messagebox.showerror("Database Error", message, parent=self)

    def handle_update(self):
        if not self.selected_trip_id:
            messagebox.showwarning("Selection Error", "⚠️ Please select a trip from the list to update.", parent=self)
            return
            
        # Check if existing trip status prevents editing/updating
        cached_trip = self._current_trips_cache.get(self.selected_trip_id)
        if cached_trip:
            status = str(cached_trip.get("trip_status", "")).strip().title()
            if status in ("In Progress", "Completed"):
                messagebox.showerror("Update Prohibited", "This trip cannot be edited because it is In Progress or Completed.", parent=self)
                return
            
        form_data = self.collect_form_data()
        
        # Validate data
        is_valid, err_msg = validate_trip_profile(form_data)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        if self._is_submitting:
            return
            
        self._is_submitting = True
        self.btn_update.configure(state="disabled")
        target_trip_id = self.selected_trip_id
        
        def update_worker():
            try:
                success, message = update_trip(target_trip_id, form_data)
                self._dispatch_to_main(self._on_update_finished, success, message, target_trip_id, form_data)
            except Exception as e:
                logger.error(f"Async update_trip error: {e}", exc_info=True)
                self._dispatch_to_main(self._on_update_finished, False, f"❌ Failed to update trip: {e}", target_trip_id, form_data)
                
        threading.Thread(target=update_worker, daemon=True).start()

    def _on_update_finished(self, success: bool, message: str, trip_id: str, form_data: dict):
        self._is_submitting = False
        self.btn_update.configure(state="normal")
        
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            
            # Update cache & re-populate to reflect updated lock if status became Completed
            updated_dict = {**form_data, "trip_id": trip_id}
            self._current_trips_cache[trip_id] = updated_dict
            if self.selected_trip_id == trip_id:
                self.populate_form(updated_dict)
        else:
            if "Completed trips cannot be edited or updated." in message:
                messagebox.showwarning("Update Prohibited", message, parent=self)
            else:
                messagebox.showerror("Database Error", message, parent=self)

    def handle_delete(self):
        if not self.selected_trip_id:
            messagebox.showwarning("Selection Error", "⚠️ Please select a trip from the list to delete.", parent=self)
            return
            
        confirm = messagebox.askyesno(
            "Confirm Delete",
            f"Are you sure you want to permanently delete Trip '{self.selected_trip_id}'?",
            parent=self
        )
        if not confirm:
            return
            
        if self._is_submitting:
            return
            
        self._is_submitting = True
        self.btn_delete.configure(state="disabled")
        target_id = self.selected_trip_id
        
        def delete_worker():
            try:
                success, message = delete_trip(target_id)
                self._dispatch_to_main(self._on_delete_finished, success, message)
            except Exception as e:
                logger.error(f"Async delete_trip error: {e}", exc_info=True)
                self._dispatch_to_main(self._on_delete_finished, False, f"❌ Failed to delete trip: {e}")
                
        threading.Thread(target=delete_worker, daemon=True).start()

    def _on_delete_finished(self, success: bool, message: str):
        self._is_submitting = False
        self.btn_delete.configure(state="normal")
        
        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.refresh_list()
            self.clear_form()
        else:
            messagebox.showerror("Database Error", message, parent=self)

    def handle_view_details(self):
        target_id = self.selected_trip_id
        
        # If no selected item via form reference, check active row select in treeview
        if not target_id:
            selected_items = self.tree.selection()
            if selected_items:
                row_values = self.tree.item(selected_items[0], "values")
                if row_values and row_values[0] not in ("Loading trips...", "Searching trips..."):
                    target_id = row_values[0]
                    
        if not target_id:
            messagebox.showwarning("Selection Error", "⚠️ Please select a trip from the list to view.", parent=self)
            return
            
        if target_id in self._current_trips_cache:
            trip = self._current_trips_cache[target_id]
            ViewTripWindow(self, trip)
        else:
            trip = get_trip_by_id(target_id)
            if trip:
                self._current_trips_cache[target_id] = trip
                ViewTripWindow(self, trip)
            else:
                messagebox.showerror("Error", "❌ Trip ID not found.", parent=self)

    def open_admin_trip_expenses(self):
        """Opens the dedicated Admin Read-Only Trip Expences Dialog."""
        if AdminTripExpensesDialog:
            # Pre-filter with selected trip ID if one is selected
            selected_trip = self.selected_trip_id if self.selected_trip_id else None
            dialog = AdminTripExpensesDialog(self, initial_trip_id=selected_trip)
            dialog.focus()
        else:
            messagebox.showerror("Error", "Admin Trip Expences module could not be loaded.", parent=self)


class TripManagementApp(ctk.CTk):
    """
    Main application wrapper when executing Trip Management standalone.
    """
    def __init__(self):
        super().__init__()
        self.title("Logistics Analytics System - Trip Management")
        self.geometry("1100(" + "x700)")  # Format safely as 1100x700
        self.geometry("1100x700")
        
        # Center the window
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        # Load frame
        self.mgmt_frame = TripManagementFrame(self)
        self.mgmt_frame.pack(fill="both", expand=True, padx=10, pady=10)


if __name__ == "__main__":
    try:
        app = TripManagementApp()
        app.mainloop()
    except Exception as e:
        logger.critical(f"Trip Management standalone crash: {e}", exc_info=True)
        sys.exit(1)
