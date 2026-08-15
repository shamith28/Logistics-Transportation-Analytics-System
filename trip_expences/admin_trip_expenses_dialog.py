"""
Admin Trip Expenses Dialog Module.
Displays all submitted trip expenses from the existing Snowflake TRIP_EXPENSES table.
Allows Administrators to view expense breakdowns, filter/search by trip/driver/truck,
and open and read the actual driver-uploaded Fuel Bill PDF files.
"""

import os
import sys
import threading
import logging
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk

from trip_expences.trip_expences_service import get_all_trip_expenses, open_fuel_bill_pdf

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class AdminTripExpensesDialog(ctk.CTkToplevel):
    """
    Dedicated Admin Window for browsing all submitted Trip Expenses and viewing uploaded PDFs.
    """
    def __init__(self, parent, initial_trip_id=None):
        super().__init__(parent)
        self.parent = parent
        self.initial_trip_id = initial_trip_id
        
        self.title("Trip Expenses Directory - Admin View")
        self.geometry("1100x620")
        self.minsize(950, 520)
        self.configure(fg_color="#0b1329")
        
        # Center the dialog on screen
        self.update_idletasks()
        w = 1100
        h = 620
        x = max(0, (self.winfo_screenwidth() - w) // 2)
        y = max(0, (self.winfo_screenheight() - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        self.transient(parent)
        self.grab_set()
        
        self._current_records = []
        self._selected_record = None
        
        self._build_ui()
        self._load_expenses_async()

    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=0) # Header
        self.grid_rowconfigure(1, weight=0) # Toolbar
        self.grid_rowconfigure(2, weight=1) # Table
        self.grid_rowconfigure(3, weight=0) # Footer Action Bar
        
        # 1. Header Frame
        header_frame = ctk.CTkFrame(self, fg_color="#0f172a", corner_radius=0, height=55)
        header_frame.grid(row=0, column=0, sticky="ew", padx=0, pady=0)
        header_frame.grid_columnconfigure(0, weight=1)
        
        lbl_title = ctk.CTkLabel(
            header_frame,
            text="Admin Trip Expenses Directory",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#f8fafc"
        )
        lbl_title.pack(side="left", padx=20, pady=12)
        
        self.lbl_record_count = ctk.CTkLabel(
            header_frame,
            text="Loading records from Snowflake...",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#94a3b8"
        )
        self.lbl_record_count.pack(side="right", padx=20, pady=12)
        
        # 2. Toolbar Frame
        toolbar = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=8, height=50)
        toolbar.grid(row=1, column=0, sticky="ew", padx=15, pady=(12, 8))
        
        lbl_search = ctk.CTkLabel(
            toolbar,
            text="Search:",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        lbl_search.pack(side="left", padx=(15, 6), pady=10)
        
        self.entry_search = ctk.CTkEntry(
            toolbar,
            placeholder_text="Search Expense ID, Trip ID, Driver ID, Truck ID...",
            width=280,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12)
        )
        self.entry_search.pack(side="left", padx=5, pady=10)
        self.entry_search.bind("<Return>", lambda event: self._on_search_click())
        
        if self.initial_trip_id:
            self.entry_search.insert(0, str(self.initial_trip_id))
            
        btn_search = ctk.CTkButton(
            toolbar,
            text="Search",
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            width=80,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_search_click
        )
        btn_search.pack(side="left", padx=6, pady=10)
        
        btn_refresh = ctk.CTkButton(
            toolbar,
            text="Refresh",
            fg_color="#334155",
            hover_color="#475569",
            width=85,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_refresh_click
        )
        btn_refresh.pack(side="left", padx=6, pady=10)
        
        btn_clear = ctk.CTkButton(
            toolbar,
            text="Clear",
            fg_color="transparent",
            hover_color="#334155",
            width=65,
            height=32,
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self._on_clear_search
        )
        btn_clear.pack(side="left", padx=4, pady=10)
        
        # 3. Table Container Frame
        table_frame = ctk.CTkFrame(self, fg_color="#0f172a", corner_radius=10)
        table_frame.grid(row=2, column=0, sticky="nsew", padx=15, pady=8)
        table_frame.grid_columnconfigure(0, weight=1)
        table_frame.grid_rowconfigure(0, weight=1)
        
        columns = (
            "expense_id",
            "trip_id",
            "driver_id",
            "truck_id",
            "fuel_expense",
            "other_expense",
            "total_expense",
            "other_desc",
            "created_at",
            "fuel_bill"
        )
        
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="browse", height=12)
        
        self.tree.heading("expense_id", text="Expense ID")
        self.tree.heading("trip_id", text="Trip ID")
        self.tree.heading("driver_id", text="Driver ID")
        self.tree.heading("truck_id", text="Truck ID")
        self.tree.heading("fuel_expense", text="Fuel (₹)")
        self.tree.heading("other_expense", text="Other (₹)")
        self.tree.heading("total_expense", text="Total (₹)")
        self.tree.heading("other_desc", text="Description")
        self.tree.heading("created_at", text="Created At")
        self.tree.heading("fuel_bill", text="Fuel Bill")
        
        self.tree.column("expense_id", anchor="center", width=85)
        self.tree.column("trip_id", anchor="center", width=80)
        self.tree.column("driver_id", anchor="center", width=85)
        self.tree.column("truck_id", anchor="center", width=80)
        self.tree.column("fuel_expense", anchor="e", width=95)
        self.tree.column("other_expense", anchor="e", width=95)
        self.tree.column("total_expense", anchor="e", width=105)
        self.tree.column("other_desc", anchor="w", width=140)
        self.tree.column("created_at", anchor="center", width=145)
        self.tree.column("fuel_bill", anchor="center", width=115)
        
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(10, 0), pady=10)
        
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=10)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)
        self.tree.bind("<Double-1>", lambda event: self._on_view_pdf_click())
        
        # 4. Footer Action Bar
        footer = ctk.CTkFrame(self, fg_color="#1e293b", corner_radius=8, height=60)
        footer.grid(row=3, column=0, sticky="ew", padx=15, pady=(8, 15))
        footer.grid_columnconfigure(0, weight=1)
        
        # Selected details display
        self.lbl_selection_info = ctk.CTkLabel(
            footer,
            text="Select an expense row to view details & uploaded bill PDF.",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color="#94a3b8"
        )
        self.lbl_selection_info.pack(side="left", padx=20, pady=12)
        
        # Action Buttons on Right
        btn_close = ctk.CTkButton(
            footer,
            text="Close",
            fg_color="#334155",
            hover_color="#475569",
            width=90,
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.destroy
        )
        btn_close.pack(side="right", padx=(5, 15), pady=12)
        
        self.btn_view_pdf = ctk.CTkButton(
            footer,
            text="View PDF",
            fg_color="#0891b2",
            hover_color="#0e7490",
            width=140,
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            state="disabled",
            command=self._on_view_pdf_click
        )
        self.btn_view_pdf.pack(side="right", padx=5, pady=12)

    def _load_expenses_async(self, query=None):
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self.tree.insert("", "end", values=("Loading...", "", "", "", "", "", "", "", "", ""))
        self.btn_view_pdf.configure(state="disabled", text="View PDF")
        self.lbl_selection_info.configure(text="Loading records from Snowflake database...", text_color="#38bdf8")
        
        def worker():
            records = get_all_trip_expenses(query)
            self.after(0, lambda: self._populate_table(records))
            
        threading.Thread(target=worker, daemon=True).start()

    def _populate_table(self, records):
        if not self.winfo_exists():
            return
            
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        self._current_records = records
        self._selected_record = None
        self.btn_view_pdf.configure(state="disabled", text="View PDF")
        
        if not records:
            self.tree.insert("", "end", values=("No Records", "", "", "", "", "", "", "", "", ""))
            self.lbl_record_count.configure(text="0 records found")
            self.lbl_selection_info.configure(text="No trip expense records found.", text_color="#94a3b8")
            return
            
        self.lbl_record_count.configure(text=f"{len(records)} expense record(s) loaded")
        self.lbl_selection_info.configure(text="Select a record above to view PDF or details.", text_color="#94a3b8")
        
        for r in records:
            f_val = f"₹{r.get('fuel_expense', 0.0):,.2f}"
            o_val = f"₹{r.get('other_expense', 0.0):,.2f}"
            t_val = f"₹{r.get('total_expense', 0.0):,.2f}"
            
            b_path = r.get("fuel_bill_path", "")
            has_pdf = bool(b_path and str(b_path).strip())
            bill_status = "PDF Available" if has_pdf else "No PDF Uploaded"
            
            item_id = self.tree.insert("", "end", values=(
                r.get("expense_id", ""),
                r.get("trip_id", ""),
                r.get("driver_id", ""),
                r.get("truck_id", ""),
                f_val,
                o_val,
                t_val,
                r.get("other_expense_desc", ""),
                r.get("created_at", ""),
                bill_status
            ))
            
            # If matching initial trip ID, auto select it
            if self.initial_trip_id and r.get("trip_id", "").upper() == str(self.initial_trip_id).strip().upper():
                self.tree.selection_set(item_id)
                self.tree.see(item_id)
                self._on_tree_select(None)

    def _on_tree_select(self, event):
        selected = self.tree.selection()
        if not selected:
            self._selected_record = None
            self.btn_view_pdf.configure(state="disabled", text="View PDF")
            self.lbl_selection_info.configure(text="Select an expense row to view details.", text_color="#94a3b8")
            return
            
        row_vals = self.tree.item(selected[0], "values")
        if not row_vals or not row_vals[0] or row_vals[0] in ("Loading...", "No Records"):
            self._selected_record = None
            self.btn_view_pdf.configure(state="disabled", text="View PDF")
            return
            
        exp_id = row_vals[0]
        rec = next((r for r in self._current_records if r.get("expense_id") == exp_id), None)
        self._selected_record = rec
        
        if rec:
            trip_id = rec.get("trip_id", "")
            drv_id = rec.get("driver_id", "")
            trk_id = rec.get("truck_id", "")
            tot = f"₹{rec.get('total_expense', 0.0):,.2f}"
            b_path = rec.get("fuel_bill_path", "")
            
            if b_path:
                self.lbl_selection_info.configure(
                    text=f"Selected: {exp_id} | Trip: {trip_id} | Driver: {drv_id} | Truck: {trk_id} | Total: {tot} (PDF Attached)",
                    text_color="#2dd4bf"
                )
                self.btn_view_pdf.configure(state="normal", text="View PDF", fg_color="#0891b2", hover_color="#0e7490")
            else:
                self.lbl_selection_info.configure(
                    text=f"Selected: {exp_id} | Trip: {trip_id} | Driver: {drv_id} | Truck: {trk_id} | Total: {tot} (No PDF Uploaded)",
                    text_color="#f59e0b"
                )
                self.btn_view_pdf.configure(state="disabled", text="No PDF Uploaded")

    def _on_view_pdf_click(self):
        if not self._selected_record:
            messagebox.showwarning("Selection Required", "Please select a trip expense row from the table.", parent=self)
            return
            
        bill_path = self._selected_record.get("fuel_bill_path", "")
        if not bill_path or not str(bill_path).strip():
            messagebox.showinfo("Fuel Bill", "No PDF was uploaded for this expense record.", parent=self)
            return
            
        success, msg = open_fuel_bill_pdf(bill_path)
        if not success:
            messagebox.showerror("PDF Error", msg, parent=self)

    def _on_search_click(self):
        query = self.entry_search.get().strip()
        self._load_expenses_async(query)

    def _on_clear_search(self):
        self.entry_search.delete(0, "end")
        self._load_expenses_async(None)

    def _on_refresh_click(self):
        query = self.entry_search.get().strip()
        self._load_expenses_async(query if query else None)
