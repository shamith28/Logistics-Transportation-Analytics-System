"""
Notification History Frame module for Logistics & Transportation Analytics System.
Renders search filters and a treeview grid of all recorded admin alerts.
"""

import os
import sys
import logging
import threading
import queue
from tkinter import ttk, messagebox
import customtkinter as ctk

from authentication.notification_service import (
    get_notifications,
    mark_as_read,
    mark_all_as_read
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class NotificationHistoryFrame(ctk.CTkFrame):
    """
    Sidebar frame component listing all notification history with module/status filters.
    """
    def __init__(self, parent):
        super().__init__(parent, corner_radius=0, fg_color="transparent")
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._is_loading = False
        self._gui_queue = queue.Queue()
        
        self._build_top_pane()
        self._build_table_pane()
        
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
        self.top_pane.grid_columnconfigure(5, weight=1)
        
        # Title
        self.lbl_title = ctk.CTkLabel(
            self.top_pane,
            text="Alert Logs",
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
            text_color="#60a5fa"
        )
        self.lbl_title.grid(row=0, column=0, padx=20, pady=15, sticky="w")
        
        # Filter Module Label
        self.lbl_mod = ctk.CTkLabel(self.top_pane, text="Module:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        self.lbl_mod.grid(row=0, column=1, padx=(10, 5), pady=15, sticky="e")
        
        self.combo_module = ctk.CTkOptionMenu(
            self.top_pane,
            values=["All", "Drivers", "Trucks", "Trips", "Expenses", "Revenue", "System"],
            width=110,
            command=lambda v: self.refresh_list()
        )
        self.combo_module.grid(row=0, column=2, padx=5, pady=15, sticky="w")
        self.combo_module.set("All")
        
        # Filter Status Label
        self.lbl_status = ctk.CTkLabel(self.top_pane, text="Status:", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        self.lbl_status.grid(row=0, column=3, padx=(10, 5), pady=15, sticky="e")
        
        self.combo_status = ctk.CTkOptionMenu(
            self.top_pane,
            values=["All", "Read", "Unread"],
            width=100,
            command=lambda v: self.refresh_list()
        )
        self.combo_status.grid(row=0, column=4, padx=5, pady=15, sticky="w")
        self.combo_status.set("All")
        
        # Right Actions Frame
        self.action_frame = ctk.CTkFrame(self.top_pane, fg_color="transparent")
        self.action_frame.grid(row=0, column=6, padx=(10, 20), pady=15, sticky="e")
        
        self.btn_mark_all = ctk.CTkButton(
            self.action_frame,
            text="Mark All Read",
            width=110,
            height=32,
            fg_color="#0f766e",
            hover_color="#0d9488",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_mark_all_read
        )
        self.btn_mark_all.pack(side="left", padx=5)
        
        self.btn_refresh = ctk.CTkButton(
            self.action_frame,
            text="Refresh",
            width=90,
            height=32,
            fg_color="#334155",
            hover_color="#475569",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.refresh_list
        )
        self.btn_refresh.pack(side="left", padx=5)

    def _build_table_pane(self):
        self.table_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f172a")
        self.table_frame.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        self.table_frame.grid_columnconfigure(0, weight=1)
        self.table_frame.grid_rowconfigure(0, weight=1)
        
        # Style setup
        style = ttk.Style()
        style.configure(
            "History.Treeview",
            background="#1e293b",
            foreground="#e2e8f0",
            rowheight=32,
            fieldbackground="#1e293b",
            font=("Segoe UI", 11)
        )
        style.map(
            "History.Treeview",
            background=[("selected", "#2563eb")],
            foreground=[("selected", "#ffffff")]
        )
        style.configure(
            "History.Treeview.Heading",
            background="#0f172a",
            foreground="#ffffff",
            relief="flat",
            font=("Segoe UI", 11, "bold")
        )
        
        cols = ("notif_id", "module", "event_type", "title", "message", "timestamp", "status")
        self.tree = ttk.Treeview(self.table_frame, columns=cols, show="headings", selectmode="browse", style="History.Treeview")
        
        self.tree.heading("notif_id", text="ID")
        self.tree.heading("module", text="Module")
        self.tree.heading("event_type", text="Event Type")
        self.tree.heading("title", text="Title")
        self.tree.heading("message", text="Details")
        self.tree.heading("timestamp", text="Timestamp")
        self.tree.heading("status", text="Status")
        
        self.tree.column("notif_id", anchor="center", width=70)
        self.tree.column("module", anchor="center", width=90)
        self.tree.column("event_type", anchor="center", width=120)
        self.tree.column("title", anchor="w", width=150)
        self.tree.column("message", anchor="w", width=380)
        self.tree.column("timestamp", anchor="center", width=180)
        self.tree.column("status", anchor="center", width=90)
        
        self.tree.grid(row=0, column=0, padx=(15, 0), pady=15, sticky="nsew")
        
        self.scrollbar = ttk.Scrollbar(self.table_frame, orient="vertical", command=self.tree.yview)
        self.scrollbar.grid(row=0, column=1, padx=(0, 15), pady=15, sticky="ns")
        self.tree.configure(yscrollcommand=self.scrollbar.set)
        
        self.tree.bind("<Double-1>", self.on_row_double_click)

    def refresh_list(self):
        if self._is_loading:
            return
        self._is_loading = True
        self.btn_refresh.configure(state="disabled")
        
        # Clear tree
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.tree.insert("", "end", values=("Loading alerts...", "", "", "", "", "", ""))
        
        mod_filter = self.combo_module.get().strip()
        status_filter = self.combo_status.get().strip()
        
        def load_worker():
            try:
                notifs = get_notifications(limit=200, module_filter=mod_filter, read_filter=status_filter)
                self._dispatch_to_main(self._on_load_success, notifs)
            except Exception as e:
                logger.error(f"Error fetching notifications for logs: {e}")
                self._dispatch_to_main(self._on_load_error, str(e))
                
        threading.Thread(target=load_worker, daemon=True).start()

    def _on_load_success(self, notifs: list[dict]):
        self._is_loading = False
        self.btn_refresh.configure(state="normal")
        
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        for n in notifs:
            status_text = "Read" if n["is_read"] else "⚫ UNREAD"
            self.tree.insert("", "end", values=(
                n["notification_id"],
                n["module_name"],
                n["event_type"],
                n["title"],
                n["message"],
                n["created_at"],
                status_text
            ))

    def _on_load_error(self, error_msg: str):
        self._is_loading = False
        self.btn_refresh.configure(state="normal")
        for item in self.tree.get_children():
            self.tree.delete(item)
        messagebox.showerror("Error", f"Failed to load notifications: {error_msg}", parent=self)

    def handle_mark_all_read(self):
        if mark_all_as_read():
            self.refresh_list()
            messagebox.showinfo("Success", "All alerts marked as read.", parent=self)
            # Update main window bell unread count
            try:
                # Update main window bell count
                parent_window = self.winfo_toplevel()
                if hasattr(parent_window, "update_bell_badge"):
                    parent_window.update_bell_badge()
            except Exception:
                pass

    def on_row_double_click(self, event):
        selected = self.tree.selection()
        if not selected:
            return
            
        item_values = self.tree.item(selected[0], "values")
        if not item_values or item_values[0] == "Loading alerts...":
            return
            
        nid = item_values[0]
        status = item_values[6]
        
        # Mark as read dynamically if unread
        if "UNREAD" in status:
            if mark_as_read(nid):
                self.refresh_list()
                # Update parent window bell badge count
                try:
                    parent_window = self.winfo_toplevel()
                    if hasattr(parent_window, "update_bell_badge"):
                        parent_window.update_bell_badge()
                except Exception:
                    pass
                    
        # Open detailed popup
        messagebox.showinfo(
            f"Alert Details - {nid}",
            f"ID: {nid}\n"
            f"Module: {item_values[1]}\n"
            f"Event Type: {item_values[2]}\n"
            f"Title: {item_values[3]}\n\n"
            f"Message:\n{item_values[4]}\n\n"
            f"Timestamp: {item_values[5]}",
            parent=self
        )
