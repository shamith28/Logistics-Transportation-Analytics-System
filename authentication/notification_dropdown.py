"""
Dropdown Modal Window for Admin Notifications.
Displays recent alerts with mark-as-read actions.
"""

import logging
import customtkinter as ctk
from tkinter import messagebox
from authentication.notification_service import (
    get_notifications,
    mark_as_read,
    mark_all_as_read
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class NotificationDropdown(ctk.CTkToplevel):
    """
    Floating notifications dialog styled to match the dark slate theme.
    """
    def __init__(self, parent, bell_button, on_close_callback=None):
        super().__init__(parent)
        self.bell_button = bell_button
        self.on_close_callback = on_close_callback
        
        self.title("Notifications")
        self.geometry("360x480")
        self.resizable(False, False)
        
        # Make modal-like transient
        self.transient(parent)
        self.grab_set()
        
        # Position dropdown relative to the bell button
        try:
            bx = bell_button.winfo_rootx()
            by = bell_button.winfo_rooty()
            bh = bell_button.winfo_height()
            # Position below the button, offset to align right edge
            self.geometry(f"360x480+{bx - 320 + bell_button.winfo_width()}+{by + bh + 5}")
        except Exception:
            pass  # Fallback to default placement if rootx fails
            
        self.configure(fg_color="#0f172a") # Slate-900
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._build_header()
        self._build_list_container()
        self._build_footer()
        
        # Load data
        self.refresh_list()
        
        # Close on focus out
        self.bind("<FocusOut>", self._on_focus_out)
        
    def _on_focus_out(self, event):
        # Only close if focus moved to a window that is not this dialog or its children
        try:
            focus_owner = self.focus_get()
            if focus_owner and not focus_owner.winfo_containing(focus_owner.winfo_rootx(), focus_owner.winfo_rooty()) == self:
                self.close_dropdown()
        except Exception:
            pass

    def _build_header(self):
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        self.header_frame.grid_columnconfigure(0, weight=1)
        
        self.lbl_title = ctk.CTkLabel(
            self.header_frame,
            text="Recent Alerts",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#60a5fa"
        )
        self.lbl_title.grid(row=0, column=0, sticky="w")
        
        self.btn_mark_all = ctk.CTkButton(
            self.header_frame,
            text="Mark all read",
            width=90,
            height=24,
            fg_color="transparent",
            hover_color="#1e293b",
            text_color="#94a3b8",
            font=ctk.CTkFont(family="Segoe UI", size=11, underline=True),
            command=self.handle_mark_all_read
        )
        self.btn_mark_all.grid(row=0, column=1, sticky="e")

    def _build_list_container(self):
        self.list_frame = ctk.CTkScrollableFrame(self, fg_color="#1e293b", corner_radius=10)
        self.list_frame.grid(row=1, column=0, padx=15, pady=5, sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)

    def _build_footer(self):
        self.footer_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.footer_frame.grid(row=2, column=0, padx=15, pady=(10, 15), sticky="ew")
        self.footer_frame.grid_columnconfigure(0, weight=1)
        
        self.btn_history = ctk.CTkButton(
            self.footer_frame,
            text="View Notification History",
            fg_color="#334155",
            hover_color="#475569",
            height=34,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.handle_view_history
        )
        self.btn_history.grid(row=0, column=0, sticky="ew")

    def refresh_list(self):
        # Clear list frame
        for widget in self.list_frame.winfo_children():
            widget.destroy()
            
        notifs = get_notifications(limit=15)
        
        if not notifs:
            lbl_empty = ctk.CTkLabel(
                self.list_frame,
                text="No notifications logged.",
                font=ctk.CTkFont(family="Segoe UI", size=12, slant="italic"),
                text_color="#64748b"
            )
            lbl_empty.pack(pady=40)
            return
            
        for n in notifs:
            item_frame = ctk.CTkFrame(
                self.list_frame,
                fg_color="#0f172a" if n["is_read"] else "#1e3a8a",  # Highlights unread as dark blue
                corner_radius=8,
                border_width=1,
                border_color="#334155" if n["is_read"] else "#3b82f6"
            )
            item_frame.pack(fill="x", pady=4, ipady=2)
            item_frame.grid_columnconfigure(0, weight=1)
            
            # Category Badge
            badge_color = {
                "Drivers": "#10b981",
                "Trucks": "#f59e0b",
                "Trips": "#3b82f6",
                "Expenses": "#2dd4bf",
                "Revenue": "#eab308"
            }.get(n["module_name"], "#64748b")
            
            lbl_badge = ctk.CTkLabel(
                item_frame,
                text=n["module_name"].upper(),
                font=ctk.CTkFont(family="Segoe UI", size=9, weight="bold"),
                text_color=badge_color,
                anchor="w"
            )
            lbl_badge.grid(row=0, column=0, padx=10, pady=(6, 2), sticky="w")
            
            # Timestamp
            lbl_time = ctk.CTkLabel(
                item_frame,
                text=n["created_at"],
                font=ctk.CTkFont(family="Segoe UI", size=9),
                text_color="#64748b",
                anchor="e"
            )
            lbl_time.grid(row=0, column=1, padx=10, pady=(6, 2), sticky="e")
            
            # Title
            lbl_item_title = ctk.CTkLabel(
                item_frame,
                text=n["title"],
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color="#ffffff",
                anchor="w"
            )
            lbl_item_title.grid(row=1, column=0, columnspan=2, padx=10, pady=2, sticky="w")
            
            # Message
            lbl_msg = ctk.CTkLabel(
                item_frame,
                text=n["message"],
                font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color="#94a3b8",
                wraplength=310,
                justify="left",
                anchor="w"
            )
            lbl_msg.grid(row=2, column=0, columnspan=2, padx=10, pady=(2, 6), sticky="w")
            
            # Bind click to mark read
            if not n["is_read"]:
                item_frame.bind("<Button-1>", lambda e, nid=n["notification_id"]: self.handle_mark_read(nid))
                lbl_badge.bind("<Button-1>", lambda e, nid=n["notification_id"]: self.handle_mark_read(nid))
                lbl_time.bind("<Button-1>", lambda e, nid=n["notification_id"]: self.handle_mark_read(nid))
                lbl_item_title.bind("<Button-1>", lambda e, nid=n["notification_id"]: self.handle_mark_read(nid))
                lbl_msg.bind("<Button-1>", lambda e, nid=n["notification_id"]: self.handle_mark_read(nid))

    def handle_mark_read(self, notification_id: str):
        if mark_as_read(notification_id):
            self.refresh_list()
            if self.on_close_callback:
                self.on_close_callback()

    def handle_mark_all_read(self):
        if mark_all_as_read():
            self.refresh_list()
            if self.on_close_callback:
                self.on_close_callback()
            messagebox.showinfo("Notifications", "All notifications marked as read.", parent=self)

    def handle_view_history(self):
        # Close dropdown first
        self.close_dropdown()
        
        # Switch sidebar tab in login.py container
        try:
            parent_frame = self.master
            # Locate root window or frame with select_frame_by_name
            current = parent_frame
            while current:
                if hasattr(current, "select_frame_by_name"):
                    current.select_frame_by_name("Notification History")
                    break
                current = getattr(current, "master", None)
        except Exception as ex:
            logger.error(f"Failed to navigate to history: {ex}")

    def close_dropdown(self):
        self.grab_release()
        self.destroy()
