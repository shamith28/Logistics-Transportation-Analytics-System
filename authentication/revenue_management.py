"""
Revenue Management Frame and Dialog module for Logistics & Transportation Analytics System.
Displays all completed trips and allows Administrators to record or edit client transportation revenues.
"""

import os
import sys
import logging
import threading
import queue
import datetime
from tkinter import ttk, messagebox
import customtkinter as ctk

from authentication.financial_service import (
    get_trip_financial_details,
    get_trip_revenue,
    save_trip_revenue
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class RevenueManagementFrame(ctk.CTkFrame):
    """
    Main Sidebar Frame component for Revenue Management.
    Lists all Completed trips and manages Add/Edit Revenue dialog flow.
    """
    def __init__(self, parent, controller=None):
        super().__init__(parent, corner_radius=0, fg_color="transparent")
        self.controller = controller
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._is_loading = False
        self._gui_queue = queue.Queue()
        
        self._build_top_pane()
        self._build_table_pane()
        self._build_bottom_pane()
        
        # Start queue processing
        self._process_gui_queue()
        
        # Initial list load
        self.refresh_list()
        
    def _process_gui_queue(self):
        try:
            while True:
                func, args = self._gui_queue.get_nowait()
                try:
                    func(*args)
                except Exception as e:
                    logger.error(f"Error executing GUI task: {e}")
        except queue.Empty:
            pass
        finally:
            if self.winfo_exists():
                self.after(50, self._process_gui_queue)

    def _dispatch_to_main(self, func, *args):
        self._gui_queue.put((func, args))

    def _build_top_pane(self):
        self.top_pane = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f172a", height=65)
        self.top_pane.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        
        # Column configuration
        self.top_pane.grid_columnconfigure(3, weight=1)
        
        # Icon / Title Label
        self.title_label = ctk.CTkLabel(
            self.top_pane,
            text="💰 Revenue Management",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#60a5fa"
        )
        self.title_label.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Search label
        self.search_label = ctk.CTkLabel(
            self.top_pane,
            text="Trip ID:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.search_label.grid(row=0, column=1, padx=(10, 5), pady=15, sticky="e")
        
        # Search Entry
        self.search_entry = ctk.CTkEntry(
            self.top_pane,
            width=150,
            height=32,
            placeholder_text="Filter Trip ID...",
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.search_entry.grid(row=0, column=2, padx=5, pady=15, sticky="w")
        self.search_entry.bind("<KeyRelease>", lambda e: self._on_search_key())
        
        # Top-right refresh button
        self.btn_refresh = ctk.CTkButton(
            self.top_pane,
            text="Refresh",
            width=90,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.refresh_list
        )
        self.btn_refresh.grid(row=0, column=4, padx=20, pady=15, sticky="e")

    def _build_table_pane(self):
        self.table_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f172a")
        self.table_frame.grid(row=1, column=0, padx=15, pady=(0, 10), sticky="nsew")
        
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(0, weight=1)
        
        # Styling Setup
        style = ttk.Style()
        style.configure(
            "Revenue.Treeview",
            background="#1e293b",
            foreground="#e2e8f0",
            rowheight=32,
            fieldbackground="#1e293b",
            font=("Segoe UI", 11)
        )
        style.map(
            "Revenue.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "#ffffff")]
        )
        style.configure(
            "Revenue.Treeview.Heading",
            background="#0f172a",
            foreground="#ffffff",
            relief="flat",
            font=("Segoe UI", 11, "bold")
        )
        
        # Grid Headers
        cols = ("trip_id", "driver_id", "source", "destination", "status", "revenue", "expenses", "salary", "profit", "rev_status", "action")
        self.tree = ttk.Treeview(self.table_frame, columns=cols, show="headings", selectmode="browse", style="Revenue.Treeview")
        
        self.tree.heading("trip_id", text="Trip ID")
        self.tree.heading("driver_id", text="Driver ID")
        self.tree.heading("source", text="Source")
        self.tree.heading("destination", text="Destination")
        self.tree.heading("status", text="Trip Status")
        self.tree.heading("revenue", text="Revenue")
        self.tree.heading("expenses", text="Expenses")
        self.tree.heading("salary", text="Driver Salary")
        self.tree.heading("profit", text="Profit")
        self.tree.heading("rev_status", text="Revenue Status")
        self.tree.heading("action", text="Action")
        
        self.tree.column("trip_id", anchor="center", width=70)
        self.tree.column("driver_id", anchor="center", width=75)
        self.tree.column("source", anchor="w", width=110)
        self.tree.column("destination", anchor="w", width=110)
        self.tree.column("status", anchor="center", width=80)
        self.tree.column("revenue", anchor="e", width=90)
        self.tree.column("expenses", anchor="e", width=90)
        self.tree.column("salary", anchor="e", width=90)
        self.tree.column("profit", anchor="e", width=90)
        self.tree.column("rev_status", anchor="center", width=110)
        self.tree.column("action", anchor="center", width=100)
        
        self.tree.grid(row=0, column=0, padx=15, pady=15, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.handle_record_revenue())
        
        # Scrollbars
        vsb = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        vsb.grid(row=0, column=1, sticky="ns", pady=15)
        self.tree.configure(yscrollcommand=vsb.set)

    def _build_bottom_pane(self):
        self.bottom_pane = ctk.CTkFrame(self, fg_color="transparent")
        self.bottom_pane.grid(row=2, column=0, padx=15, pady=(0, 15), sticky="ew")
        
        self.btn_action = ctk.CTkButton(
            self.bottom_pane,
            text="💰 Record / Edit Revenue",
            width=180,
            height=36,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.handle_record_revenue
        )
        self.btn_action.pack(side="left", padx=5)
        
        self.lbl_info = ctk.CTkLabel(
            self.bottom_pane,
            text="💡 Tip: Double-click any row to record or modify revenue details.",
            font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
            text_color="#64748b"
        )
        self.lbl_info.pack(side="right", padx=10)

    def _on_search_key(self):
        # Trigger quick search filtering
        self.refresh_list()

    def refresh_list(self):
        if self._is_loading:
            return
        self._is_loading = True
        self.btn_refresh.configure(state="disabled")
        self.btn_action.configure(state="disabled")
        
        # Show loading indicator row in table
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.tree.insert("", "end", values=("Loading completed trips from Snowflake...", "", "", "", "", "", "", "", "", "", ""))
        
        def worker():
            try:
                trips = get_trip_financial_details()
                # Enforce COMPLETED status filter
                completed = [t for t in trips if t.get("status", "").upper() == "COMPLETED"]
                self._dispatch_to_main(self._update_ui_list, completed)
            except Exception as e:
                logger.error(f"Error fetching completed trips: {e}")
                self._dispatch_to_main(self._update_ui_list, [])

        threading.Thread(target=worker, daemon=True).start()

    def _update_ui_list(self, trips):
        self._is_loading = False
        self.btn_refresh.configure(state="normal")
        self.btn_action.configure(state="normal")
        
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        search_query = self.search_entry.get().strip().upper()
        if search_query:
            trips = [t for t in trips if search_query in t["trip_id"].upper()]
            
        if not trips:
            self.tree.insert("", "end", values=("No completed trips available", "", "", "", "", "", "", "", "", "", ""))
            return
            
        for t in trips:
            trip_id = t["trip_id"]
            driver_id = t["driver_id"]
            source = t["source"]
            destination = t["destination"]
            status = t["status"]
            revenue_val = t["revenue"]
            expenses_val = t["expenses"]
            salary_val = t.get("driver_trip_salary", 0.0) or 0.0
            
            # Formatting Display Fields
            rev_str = f"₹{revenue_val:,.2f}" if revenue_val is not None else "₹0.00"
            exp_str = f"₹{expenses_val:,.2f}"
            sal_str = f"₹{salary_val:,.2f}"
            
            # Profit logic: profit = revenue - expenses - driver_salary
            actual_revenue = revenue_val if revenue_val is not None else 0.0
            profit_val = actual_revenue - expenses_val - salary_val
            prof_str = f"₹{profit_val:,.2f}"
            
            if revenue_val is not None:
                rev_status = "Revenue Recorded"
                action_text = "Edit Revenue"
            else:
                rev_status = "Revenue Pending"
                action_text = "Add Revenue"
                
            self.tree.insert("", "end", values=(
                trip_id,
                driver_id,
                source,
                destination,
                status,
                rev_str,
                exp_str,
                sal_str,
                prof_str,
                rev_status,
                action_text
            ))

    def handle_record_revenue(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("Selection Required", "Please select a completed trip row to manage revenue.", parent=self)
            return
            
        values = self.tree.item(selected[0], "values")
        trip_id = values[0]
        
        if not trip_id or trip_id.startswith("No completed trips") or trip_id.startswith("Loading completed"):
            return
            
        # Fetch current revenue details to support view/edit operations
        def fetch_task():
            try:
                rev_data = get_trip_revenue(trip_id)
                self._dispatch_to_main(self._open_dialog, trip_id, rev_data)
            except Exception as e:
                logger.error(f"Failed to query current revenue: {e}")
                self._dispatch_to_main(self._open_dialog, trip_id, None)
                
        threading.Thread(target=fetch_task, daemon=True).start()

    def _open_dialog(self, trip_id, rev_data):
        current_amount = None
        current_desc = ""
        if rev_data:
            current_amount = rev_data.get("revenue_amount")
            current_desc = rev_data.get("description", "")
            
        RecordRevenueDialog(self, trip_id, current_amount, current_desc, self.refresh_list)


class RecordRevenueDialog(ctk.CTkToplevel):
    """
    Transient dialog modal for entering/editing client revenue against a completed TRIP_ID.
    """
    def __init__(self, parent, trip_id, current_amount=None, current_desc="", on_save_callback=None):
        super().__init__(parent)
        self.parent = parent
        self.trip_id = trip_id
        self.current_amount = current_amount
        self.current_desc = current_desc
        self.on_save_callback = on_save_callback
        
        self.title("💰 Record Revenue" if current_amount is None else "📝 Edit Revenue")
        self.geometry("460x360")
        self.resizable(False, False)
        self.configure(fg_color="#0b1329")
        
        # Center Window
        self.update_idletasks()
        w, h = 460, 360
        x = max(0, (self.winfo_screenwidth() - w) // 2)
        y = max(0, (self.winfo_screenheight() - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        self.transient(parent)
        self.grab_set()
        
        self._build_ui()
        
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        
        # 1. Header Title
        lbl_title = ctk.CTkLabel(
            self,
            text="Record Trip Revenue" if self.current_amount is None else "Edit Trip Revenue",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#f8fafc"
        )
        lbl_title.grid(row=0, column=0, pady=(25, 15), sticky="w", padx=30)
        
        # 2. Form Container Frame
        form_frame = ctk.CTkFrame(self, fg_color="transparent")
        form_frame.grid(row=1, column=0, sticky="nsew", padx=30)
        form_frame.grid_columnconfigure(1, weight=1)
        
        # Trip ID (Prefilled & Read-only)
        lbl_trip = ctk.CTkLabel(form_frame, text="Trip ID:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        lbl_trip.grid(row=0, column=0, padx=(0, 10), pady=10, sticky="e")
        
        self.entry_trip = ctk.CTkEntry(form_frame, height=32, font=ctk.CTkFont(size=12))
        self.entry_trip.insert(0, self.trip_id)
        self.entry_trip.configure(state="disabled")
        self.entry_trip.grid(row=0, column=1, pady=10, sticky="ew")
        
        # Revenue Date
        lbl_date = ctk.CTkLabel(form_frame, text="Revenue Date:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        lbl_date.grid(row=1, column=0, padx=(0, 10), pady=10, sticky="e")
        
        self.entry_date = ctk.CTkEntry(form_frame, placeholder_text="YYYY-MM-DD", height=32, font=ctk.CTkFont(size=12))
        self.entry_date.insert(0, datetime.date.today().strftime("%Y-%m-%d"))
        self.entry_date.grid(row=1, column=1, pady=10, sticky="ew")
        
        # Revenue Amount
        lbl_amount = ctk.CTkLabel(form_frame, text="Revenue Amount:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        lbl_amount.grid(row=2, column=0, padx=(0, 10), pady=10, sticky="e")
        
        self.entry_amount = ctk.CTkEntry(form_frame, placeholder_text="Enter amount (₹)...", height=32, font=ctk.CTkFont(size=12))
        if self.current_amount is not None:
            self.entry_amount.insert(0, f"{self.current_amount:.2f}")
        self.entry_amount.grid(row=2, column=1, pady=10, sticky="ew")
        
        # Description
        lbl_desc = ctk.CTkLabel(form_frame, text="Description:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        lbl_desc.grid(row=3, column=0, padx=(0, 10), pady=10, sticky="e")
        
        self.entry_desc = ctk.CTkEntry(form_frame, placeholder_text="Customer description...", height=32, font=ctk.CTkFont(size=12))
        self.entry_desc.insert(0, self.current_desc)
        self.entry_desc.grid(row=3, column=1, pady=10, sticky="ew")
        
        # 3. Actions Button Frame
        actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        actions_frame.grid(row=2, column=0, pady=(25, 20), sticky="ew", padx=30)
        
        self.btn_save = ctk.CTkButton(
            actions_frame,
            text="Save Revenue",
            fg_color="#10b981",
            hover_color="#059669",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            height=34,
            width=110,
            command=self.handle_save
        )
        self.btn_save.pack(side="right", padx=5)
        
        self.btn_cancel = ctk.CTkButton(
            actions_frame,
            text="Cancel",
            fg_color="#475569",
            hover_color="#334155",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            height=34,
            width=80,
            command=self.destroy
        )
        self.btn_cancel.pack(side="right", padx=5)

    def handle_save(self):
        amount_str = self.entry_amount.get().strip()
        date_str = self.entry_date.get().strip()
        desc_str = self.entry_desc.get().strip()
        
        # 1. Validation Checks
        if not amount_str:
            messagebox.showerror("Validation Error", "Revenue Amount cannot be blank.", parent=self)
            return
            
        try:
            amount = float(amount_str)
            if amount < 0:
                raise ValueError()
        except ValueError:
            messagebox.showerror("Validation Error", "Revenue Amount must be a valid positive number.", parent=self)
            return
            
        if not date_str:
            messagebox.showerror("Validation Error", "Revenue Date cannot be blank.", parent=self)
            return
            
        try:
            # Enforce valid date format matching existing pattern
            datetime.datetime.strptime(date_str, "%Y-%m-%d")
        except ValueError:
            messagebox.showerror("Validation Error", "Revenue Date must match format YYYY-MM-DD.", parent=self)
            return
            
        # 2. Database Save (Committing on background thread to prevent GUI lockup)
        self.btn_save.configure(state="disabled")
        
        def save_task():
            try:
                success, msg, action = save_trip_revenue(self.trip_id, amount, date_str, desc_str)
                if success:
                    # Notify main thread to finalize
                    self.parent.after(0, lambda: self._on_save_success(msg))
                else:
                    self.parent.after(0, lambda: self._on_save_failure(msg))
            except Exception as e:
                logger.error(f"Save operation crashed: {e}")
                self.parent.after(0, lambda: self._on_save_failure(f"Database save error: {e}"))
                
        threading.Thread(target=save_task, daemon=True).start()

    def _on_save_success(self, message):
        self.btn_save.configure(state="normal")
        messagebox.showinfo("Success", message, parent=self)
        if self.on_save_callback:
            self.on_save_callback()
        self.destroy()

    def _on_save_failure(self, message):
        self.btn_save.configure(state="normal")
        messagebox.showerror("Error", message, parent=self)
