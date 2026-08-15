"""
Main Login Screen and View Orchestrator for Logistics & Transportation Analytics.
Uses CustomTkinter to deliver a modern, high-fidelity, role-based desktop UI.
"""

import os
import sys
import logging
# pyrefly: ignore [missing-import]
from PIL import Image

# Ensure the project root is in the path for proper module discovery
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.append(PROJECT_ROOT)

# pyrefly: ignore [missing-import]
import customtkinter as ctk
from tkinter import messagebox

# Import module components
import queue
import threading
import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from authentication.admin_dashboard_service import get_admin_dashboard_data
from authentication.validation import validate_login_fields
from authentication.authentication_service import authenticate_user, get_current_session
from authentication.forget_password import ForgotPasswordWindow
from authentication.logout import logout_user

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

_DASHBOARD_CACHE = None

# Configure CustomTkinter default themes
ctk.set_appearance_mode("dark")  # Modes: "System", "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue", "green", "dark-blue"


class LoginFrame(ctk.CTkFrame):
    """
    Split-pane Login UI containing brand graphics (left) and interactive form fields (right).
    """
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        # Grid Configuration: Two equal height columns
        self.grid_columnconfigure(0, weight=4, minsize=380)  # Brand panel
        self.grid_columnconfigure(1, weight=5, minsize=420)  # Form panel
        self.grid_rowconfigure(0, weight=1)
        
        # Create left branding panel and right entry panel
        self._build_brand_panel()
        self._build_form_panel()
        
    def _build_brand_panel(self):
        # Beautiful deep slate blue panel
        self.brand_frame = ctk.CTkFrame(self, corner_radius=15, fg_color="#0f172a") # Slate-900
        self.brand_frame.grid(row=0, column=0, padx=(10, 5), pady=10, sticky="nsew")
        self.brand_frame.grid_columnconfigure(0, weight=1)
        self.brand_frame.grid_rowconfigure((0, 1, 2, 3), weight=1)
        
        # Load Company Logo
        logo_path = os.path.join(PROJECT_ROOT, "assets", "logo.png")
        logo_loaded = False
        
        if os.path.exists(logo_path):
            try:
                raw_img = Image.open(logo_path)
                # Resize and convert to CTkImage
                self.logo_image = ctk.CTkImage(
                    light_image=raw_img,
                    dark_image=raw_img,
                    size=(160, 160)
                )
                self.logo_label = ctk.CTkLabel(self.brand_frame, image=self.logo_image, text="")
                self.logo_label.grid(row=1, column=0, pady=(30, 10))
                logo_loaded = True
            except Exception as e:
                logger.error(f"Failed to render logo image: {e}")
                
        if not logo_loaded:
            # Fallback canvas illustration of a logistics vector (if Pillow loading failed)
            self.fallback_canvas = ctk.CTkCanvas(
                self.brand_frame, 
                width=160, 
                height=160, 
                bg="#0f172a", 
                highlightthickness=0
            )
            self.fallback_canvas.grid(row=1, column=0, pady=(30, 10))
            # Draw a stylized truck and gear design
            self.fallback_canvas.create_oval(20, 20, 140, 140, outline="#3b82f6", width=4)
            self.fallback_canvas.create_rectangle(45, 75, 115, 110, fill="#3b82f6", outline="")
            self.fallback_canvas.create_polygon(95, 60, 125, 75, 125, 95, 95, 95, fill="#60a5fa", outline="")
            self.fallback_canvas.create_oval(55, 105, 75, 125, fill="#1e293b", outline="#3b82f6", width=2)
            self.fallback_canvas.create_oval(95, 105, 115, 125, fill="#1e293b", outline="#3b82f6", width=2)
            
        # Project Title & Welcome text
        self.brand_title = ctk.CTkLabel(
            self.brand_frame,
            text="LOGISTIC GATEWAY",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold"),
            text_color="#60a5fa"
        )
        self.brand_title.grid(row=2, column=0, sticky="n", pady=(10, 0))
        
        self.brand_desc = ctk.CTkLabel(
            self.brand_frame,
            text="Transportation & Logistics\nAnalytics System v1.0",
            font=ctk.CTkFont(family="Segoe UI", size=14),
            text_color="#94a3b8"
        )
        self.brand_desc.grid(row=2, column=0, sticky="n", pady=(45, 10))
        
        # Bottom branding footer
        self.brand_footer = ctk.CTkLabel(
            self.brand_frame,
            text="Secure Enterprise Access Portal",
            font=ctk.CTkFont(family="Segoe UI", size=11, slant="italic"),
            text_color="#64748b"
        )
        self.brand_footer.grid(row=3, column=0, sticky="s", pady=25)
        
    def _build_form_panel(self):
        # Clean interactive panel
        self.form_frame = ctk.CTkFrame(self, corner_radius=15)
        self.form_frame.grid(row=0, column=1, padx=(5, 10), pady=10, sticky="nsew")
        self.form_frame.grid_columnconfigure(0, weight=1)
        
        # Welcome message
        self.welcome_label = ctk.CTkLabel(
            self.form_frame,
            text="Account Login",
            font=ctk.CTkFont(family="Segoe UI", size=24, weight="bold")
        )
        self.welcome_label.grid(row=0, column=0, pady=(40, 5), sticky="ew")
        
        self.subtitle_label = ctk.CTkLabel(
            self.form_frame,
            text="Please select your portal and enter credentials",
            font=ctk.CTkFont(family="Segoe UI", size=13),
            text_color="gray"
        )
        self.subtitle_label.grid(row=1, column=0, pady=(0, 30), sticky="ew")
        
        # Role/Login Type Selector (using ctk.CTkSegmentedButton for a high-end feel)
        self.role_label = ctk.CTkLabel(
            self.form_frame,
            text="LOGIN TYPE",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            anchor="w"
        )
        self.role_label.grid(row=2, column=0, padx=45, pady=(5, 5), sticky="w")
        
        self.role_selector = ctk.CTkSegmentedButton(
            self.form_frame,
            values=["Administrator", "Driver"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            height=35,
            command=self._on_role_change
        )
        self.role_selector.grid(row=3, column=0, padx=45, pady=(0, 20), sticky="ew")
        self.role_selector.set("Administrator")
        
        # User ID Input
        self.uid_label = ctk.CTkLabel(
            self.form_frame,
            text="ADMINISTRATOR ID",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            anchor="w"
        )
        self.uid_label.grid(row=4, column=0, padx=45, pady=(5, 5), sticky="w")
        
        self.uid_entry = ctk.CTkEntry(
            self.form_frame,
            placeholder_text="Enter Admin ID",
            height=40,
            font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.uid_entry.grid(row=5, column=0, padx=45, pady=(0, 20), sticky="ew")
        
        # Password Input
        self.pwd_label = ctk.CTkLabel(
            self.form_frame,
            text="PASSWORD",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            anchor="w"
        )
        self.pwd_label.grid(row=6, column=0, padx=45, pady=(5, 5), sticky="w")
        
        self.pwd_entry = ctk.CTkEntry(
            self.form_frame,
            placeholder_text="Enter password",
            show="*",
            height=40,
            font=ctk.CTkFont(family="Segoe UI", size=13)
        )
        self.pwd_entry.grid(row=7, column=0, padx=45, pady=(0, 10), sticky="ew")
        
        # Options Frame (Show/Hide Password & Forgot Password)
        self.opts_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.opts_frame.grid(row=8, column=0, padx=45, pady=(0, 30), sticky="ew")
        
        self.show_pwd_cb = ctk.CTkCheckBox(
            self.opts_frame,
            text="Show Password",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            command=self._toggle_password_visibility
        )
        self.show_pwd_cb.pack(side="left")
        
        self.forgot_pwd_btn = ctk.CTkButton(
            self.opts_frame,
            text="Forgot Password?",
            fg_color="transparent",
            text_color="#3b82f6",
            hover=False,
            width=100,
            font=ctk.CTkFont(family="Segoe UI", size=12, underline=True),
            command=self._open_forgot_password
        )
        self.forgot_pwd_btn.pack(side="right")
        
        # Buttons Row
        self.btn_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.btn_frame.grid(row=9, column=0, padx=45, pady=(0, 40), sticky="ew")
        self.btn_frame.grid_columnconfigure((0, 1), weight=1, uniform="bottom_buttons")
        
        # Exit Button
        self.exit_btn = ctk.CTkButton(
            self.btn_frame,
            text="Exit Application",
            fg_color="#ef4444",
            hover_color="#dc2626",
            height=40,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self.controller.quit
        )
        self.exit_btn.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        
        # Login Button
        self.login_btn = ctk.CTkButton(
            self.btn_frame,
            text="Secure Login",
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            height=40,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._handle_login
        )
        self.login_btn.grid(row=0, column=1, padx=(10, 0), sticky="ew")
        
    def _on_role_change(self, selected_role):
        # Update user interface labels dynamically
        if selected_role == "Administrator":
            self.uid_label.configure(text="ADMINISTRATOR ID")
            self.uid_entry.configure(placeholder_text="Enter Admin ID")
        else:
            self.uid_label.configure(text="DRIVER ID")
            self.uid_entry.configure(placeholder_text="Enter Driver ID")
            
    def _toggle_password_visibility(self):
        if self.show_pwd_cb.get() == 1:
            self.pwd_entry.configure(show="")
        else:
            self.pwd_entry.configure(show="*")
            
    def _open_forgot_password(self):
        # Open the popup to reset the password
        logger.info("Opening Forgot Password modal.")
        ForgotPasswordWindow(self)
        
    def _handle_login(self):
        user_id = self.uid_entry.get()
        password = self.pwd_entry.get()
        selected_role = self.role_selector.get()
        
        # 1. Validation
        is_valid, err_msg = validate_login_fields(user_id, password)
        if not is_valid:
            messagebox.showerror("Validation Error", err_msg, parent=self)
            return
            
        # 2. Authentication Service lookup
        success, message = authenticate_user(user_id, password, selected_role)
        if not success:
            messagebox.showerror("Login Failed", message, parent=self)
            return
            
        # 3. Successful login - alert and redirect
        messagebox.showinfo("Success", message, parent=self)
        
        # Clear fields before redirect
        self.uid_entry.delete(0, "end")
        self.pwd_entry.delete(0, "end")
        self.show_pwd_cb.deselect()
        self.pwd_entry.configure(show="*")
        
        # Dispatch to dashboard
        if selected_role == "Administrator":
            self.controller.show_admin_dashboard(user_id)
        else:
            self.controller.show_driver_portal(user_id)


class AdminDashboardFrame(ctk.CTkFrame):
    """
    Core Administrator View Orchestrator. Renders a unified sidebar navigation
    panel and dynamically hosts sub-management components (Driver, Truck, Trip modules).
    """
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        # Grid Configuration: Sidebar (left) and Main content container (right)
        self.grid_columnconfigure(0, weight=0, minsize=240)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        
        self.active_nav_btn = None
        self.active_frame = None
        self.loaded_frames = {}
        
        self._build_sidebar()
        
        # Right Main Container
        self.main_container = ctk.CTkFrame(self, fg_color="#0b1329")
        self.main_container.grid(row=0, column=1, sticky="nsew", padx=0, pady=0)
        
        # Initialize database tables asynchronously on startup
        try:
            from authentication.notification_service import initialize_notifications_db
            from authentication.financial_service import initialize_financial_db
            threading.Thread(target=initialize_notifications_db, daemon=True).start()
            threading.Thread(target=initialize_financial_db, daemon=True).start()
        except Exception as e:
            logger.error(f"Error initializing DB schemas: {e}")
            
        # Load the Home view on startup without querying Snowflake automatically
        self.show_dashboard_view(auto_fetch=False)

    def _build_sidebar(self):
        self.sidebar = ctk.CTkFrame(self, fg_color="#0f172a", corner_radius=0)
        self.sidebar.grid(row=0, column=0, sticky="nsew", padx=0, pady=0)
        
        # Sidebar Logo / Branding Title
        lbl_logo = ctk.CTkLabel(
            self.sidebar,
            text="🚛 LOGISTICS ADMIN",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#60a5fa"
        )
        lbl_logo.pack(padx=20, pady=(35, 10), anchor="w")
        
        lbl_sub = ctk.CTkLabel(
            self.sidebar,
            text="Control Centre Portal",
            font=ctk.CTkFont(family="Segoe UI", size=11, slant="italic"),
            text_color="#64748b"
        )
        lbl_sub.pack(padx=20, pady=(0, 35), anchor="w")
        
        # Navigation Options configuration
        self.nav_buttons = {}
        options = [
            ("🏠 Dashboard", self.show_dashboard_view),
            ("👨✈️ Driver Management", self.show_driver_management),
            ("🚛 Truck Management", self.show_truck_management),
            ("🛣 Trip Management", self.show_trip_management),
            ("💰 Trip Expenses", self.show_trip_expenses),
            ("💰 Revenue Management", self.show_revenue_management),
            ("🔔 Notification History", self.show_notification_history),
            ("🚪 Sign Out", self._trigger_logout)
        ]
        
        for text, command in options:
            btn = ctk.CTkButton(
                self.sidebar,
                text=text,
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
                anchor="w",
                fg_color="transparent",
                hover_color="#1e293b",
                height=40,
                text_color="#cbd5e1",
                command=command
            )
            btn.pack(fill="x", padx=15, pady=6)
            self.nav_buttons[text] = btn

    def _update_nav_highlight(self, selected_text):
        for text, btn in self.nav_buttons.items():
            if text == selected_text:
                btn.configure(fg_color="#2563eb", text_color="#ffffff")
                self.active_nav_btn = btn
            else:
                btn.configure(fg_color="transparent", text_color="#cbd5e1")

    def _clear_active_frame(self):
        # Kept for compatibility, but we use hide/show caching now
        if self.active_frame:
            self.active_frame.pack_forget()
        self.active_frame = None

    def _switch_to_frame(self, name, creator_fn):
        # Hide the current active frame (do NOT destroy it)
        if self.active_frame:
            self.active_frame.pack_forget()
            
        # Load or create
        if name not in self.loaded_frames:
            try:
                frame = creator_fn()
                self.loaded_frames[name] = frame
            except Exception as e:
                logger.error(f"Failed to create frame {name}: {e}", exc_info=True)
                messagebox.showerror("Error", f"Could not load module {name}:\n{e}", parent=self)
                return None
        else:
            frame = self.loaded_frames[name]
            
        self.active_frame = frame
        self.active_frame.pack(fill="both", expand=True)
        return frame

    def show_dashboard_view(self, auto_fetch=True):
        self._update_nav_highlight("🏠 Dashboard")
        frame = self._switch_to_frame("Dashboard", lambda: AdminHomeDashboardView(self.main_container, controller=self.controller, auto_fetch=auto_fetch))
        if frame and auto_fetch:
            frame.fetch_data_async(background_refresh=True)
            if hasattr(frame, "update_bell_badge"):
                frame.update_bell_badge()

    def show_driver_management(self):
        self._update_nav_highlight("👨✈️ Driver Management")
        try:
            from driver_management.driver_management import DriverManagementFrame
            frame = self._switch_to_frame("DriverManagement", lambda: DriverManagementFrame(self.main_container, controller=self.controller))
            if frame and hasattr(frame, "refresh_list"):
                frame.refresh_list()
        except Exception as e:
            logger.error(f"Failed to load DriverManagementFrame: {e}", exc_info=True)
            messagebox.showerror("Error", f"Could not load Driver Management module:\n{e}", parent=self)

    def show_truck_management(self):
        self._update_nav_highlight("🚛 Truck Management")
        try:
            from truck_management.truck_management import TruckManagementFrame
            frame = self._switch_to_frame("TruckManagement", lambda: TruckManagementFrame(self.main_container, controller=self.controller))
            if frame and hasattr(frame, "refresh_list"):
                frame.refresh_list()
        except Exception as e:
            logger.error(f"Failed to load TruckManagementFrame: {e}", exc_info=True)
            messagebox.showerror("Error", f"Could not load Truck Management module:\n{e}", parent=self)

    def show_trip_management(self):
        self._update_nav_highlight("🛣 Trip Management")
        try:
            from trip_management.trip_management import TripManagementFrame
            frame = self._switch_to_frame("TripManagement", lambda: TripManagementFrame(self.main_container, controller=self.controller))
            if frame and hasattr(frame, "refresh_list"):
                frame.refresh_list()
        except Exception as e:
            logger.error(f"Failed to load TripManagementFrame: {e}", exc_info=True)
            messagebox.showerror("Error", f"Could not load Trip Management module:\n{e}", parent=self)

    def show_trip_expenses(self):
        # Open as a transient dialog on top of the dashboard, keeping active frame intact
        try:
            from trip_expences.admin_trip_expenses_dialog import AdminTripExpensesDialog
            AdminTripExpensesDialog(self)
        except Exception as e:
            logger.error(f"Failed to open AdminTripExpensesDialog: {e}", exc_info=True)
            messagebox.showerror("Error", f"Could not load Trip Expenses Directory dialog:\n{e}", parent=self)

    def show_revenue_management(self):
        self._update_nav_highlight("💰 Revenue Management")
        try:
            from authentication.revenue_management import RevenueManagementFrame
            frame = self._switch_to_frame("RevenueManagement", lambda: RevenueManagementFrame(self.main_container, controller=self.controller))
            if frame and hasattr(frame, "refresh_list"):
                frame.refresh_list()
        except Exception as e:
            logger.error(f"Failed to load RevenueManagementFrame: {e}", exc_info=True)
            messagebox.showerror("Error", f"Could not load Revenue Management module:\n{e}", parent=self)


    def show_notification_history(self):
        self._update_nav_highlight("🔔 Notification History")
        try:
            from authentication.notification_history import NotificationHistoryFrame
            frame = self._switch_to_frame("NotificationHistory", lambda: NotificationHistoryFrame(self.main_container))
            if frame and hasattr(frame, "refresh_list"):
                frame.refresh_list()
        except Exception as e:
            logger.error(f"Failed to load NotificationHistoryFrame: {e}", exc_info=True)
            messagebox.showerror("Error", f"Could not load Notification History module:\n{e}", parent=self)

    def select_frame_by_name(self, name):
        if name == "Notification History":
            self.show_notification_history()
        elif name == "Dashboard":
            self.show_dashboard_view()
        elif name == "Revenue Management":
            self.show_revenue_management()

    def update_session_info(self, user_id):
        # Admin Portal displays logged-in Admin session
        logger.info(f"Admin Session updated: {user_id}")

    def load_dashboard_data_async(self):
        dashboard_frame = self.loaded_frames.get("Dashboard")
        if dashboard_frame and isinstance(dashboard_frame, AdminHomeDashboardView):
            global _DASHBOARD_CACHE
            if _DASHBOARD_CACHE is not None:
                if hasattr(dashboard_frame, "loading_lbl") and dashboard_frame.loading_lbl.winfo_exists():
                    dashboard_frame.loading_lbl.destroy()
                dashboard_frame._render_dashboard(_DASHBOARD_CACHE)
                dashboard_frame.fetch_data_async(background_refresh=True)
            else:
                dashboard_frame.fetch_data_async(background_refresh=False)

    def _trigger_logout(self):
        global _DASHBOARD_CACHE
        _DASHBOARD_CACHE = None
        # Clean up and destroy cached frames on logout to free up connection/GUI resources
        for name, frame in list(self.loaded_frames.items()):
            try:
                if hasattr(frame, "cleanup"):
                    frame.cleanup()
                frame.destroy()
            except Exception as e:
                logger.error(f"Error destroying cached frame {name} on logout: {e}")
        self.loaded_frames.clear()
        self.active_frame = None
        logout_user(self.controller)


class CTkTooltip:
    """
    Lightweight popup tooltip window styled matching CustomTkinter theme,
    using standard tk.Toplevel to avoid rendering and focus bugs.
    """
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tooltip_window = None
        self.widget.bind("<Enter>", self.show_tooltip)
        self.widget.bind("<Leave>", self.hide_tooltip)
        self.widget.bind("<ButtonPress>", self.hide_tooltip)

    def show_tooltip(self, event=None):
        if self.tooltip_window or not self.text:
            return
            
        x = self.widget.winfo_rootx() + 15
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 10
        
        # Use standard tk.Toplevel for stability and zero overhead
        self.tooltip_window = tk.Toplevel(self.widget)
        self.tooltip_window.withdraw()
        self.tooltip_window.overrideredirect(True)
        self.tooltip_window.configure(bg="#0f172a")
        self.tooltip_window.attributes("-topmost", True)
        
        inner_frame = tk.Frame(
            self.tooltip_window,
            bg="#1e293b",
            highlightthickness=1,
            highlightbackground="#3b82f6"
        )
        inner_frame.pack(padx=1, pady=1)
        
        lbl = tk.Label(
            inner_frame,
            text=self.text,
            font=("Segoe UI", 9, "bold"),
            fg="#f8fafc",
            bg="#1e293b",
            padx=8,
            pady=4
        )
        lbl.pack()
        
        self.tooltip_window.geometry(f"+{x}+{y}")
        self.tooltip_window.deiconify()

    def hide_tooltip(self, event=None):
        if self.tooltip_window:
            try:
                self.tooltip_window.destroy()
            except Exception:
                pass
            self.tooltip_window = None


class AdminHomeDashboardView(ctk.CTkScrollableFrame):
    """
    Comprehensive dashboard view hosting operational stats, interactive KPI cards,
    and Matplotlib analytics charts directly sourced from Snowflake.
    """
    def __init__(self, parent, controller=None, auto_fetch=True):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        self._gui_queue = queue.Queue()
        self._is_active = True
        self._polling_after_id = None
        self._is_loading = False
        
        # Grid Configuration for the scrollable panel
        self.grid_columnconfigure(0, weight=1)
        
        self.kpi_configs = [
            ("total_drivers", "👨✈️ TOTAL DRIVERS", "Total Fleet Drivers", "Currently registered fleet drivers", "#3b82f6", 0, 0),
            ("total_trucks", "🚚 TOTAL TRUCKS", "Total Fleet Trucks", "Total registered fleet vehicles", "#06b6d4", 0, 1),
            ("total_trips", "🛣 TOTAL TRIPS", "Total Registered Trips", "Overall logged operations and routes", "#8b5cf6", 0, 2),
            ("total_expenses", "💰 TOTAL EXPENSES", "Total Logged Costs", "Accumulated fuel and other operational charges", "#f43f5e", 0, 3),
            ("active_trips", "⚡ ACTIVE TRIPS", "Trips In Progress", "Trips currently in progress", "#f59e0b", 1, 0),
            ("completed_trips", "✅ COMPLETED TRIPS", "Finished Operations", "Successfully completed trips", "#10b981", 1, 1),
            ("scheduled_trips", "📅 SCHEDULED TRIPS", "Trips Awaiting Dispatch", "Trips waiting for schedule dispatch date", "#6366f1", 1, 2),
            ("rejected_trips", "❌ REJECTED TRIPS", "Declined Requests", "Trips rejected or cancelled", "#ef4444", 1, 3),
            ("total_revenue", "💵 TOTAL REVENUE", "Total Recorded Revenue", "Accumulated actual recorded revenues from completed trips", "#eab308", 2, 0),
            ("net_profit", "📈 NET PROFIT", "Net Profit Margin", "Net company profit (Total Revenue - Total Expenses)", "#10b981", 2, 1),
            ("profit_margin", "📊 PROFIT MARGIN", "Overall Profit Margin", "Percentage of revenue converted to net profit", "#2dd4bf", 2, 2),
            ("avg_revenue", "💰 AVG REVENUE/TRIP", "Average Trip Revenue", "Average actual revenue recorded per trip", "#a855f7", 2, 3),
        ]
        
        self._build_header()
        
        # KPI grid frame container
        self.kpi_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.kpi_frame.pack(fill="x", padx=20, pady=(0, 15))
        self.kpi_frame.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="kpis")
        
        self.kpi_labels = {}
        for key, label, desc, tooltip, color, r, c in self.kpi_configs:
            card, val_lbl = self._create_kpi_card(self.kpi_frame, label, "Loading...", desc, tooltip, color)
            card.grid(row=r, column=c, padx=8, pady=8, sticky="nsew")
            self.kpi_labels[key] = val_lbl
            
        # Charts Panel frame container
        self.charts_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.charts_frame.pack(fill="both", expand=True, padx=20, pady=(0, 15))
        self.charts_frame.grid_rowconfigure((0, 1, 2, 3), weight=1)
        self.charts_frame.grid_columnconfigure((0, 1), weight=1, uniform="charts")
        
        self.chart_cards = {}
        self.chart_loaders = {}
        self.figures = {}
        self.axes = {}
        self.canvases = {}
        self.tooltips = {}
        self.pbs = {}
        self.pb_vals = {}
        
        chart_configs = [
            ("chart1", 0, 0, "TRIP STATUS DISTRIBUTION"),
            ("chart2", 0, 1, "TRIPS BY DRIVER"),
            ("chart3", 1, 0, "TRIPS BY TRUCK"),
            ("chart4", 1, 1, "MONTHLY TRIP TREND"),
            ("perf", 2, 0, "TRIP PERFORMANCE"),
            ("exp", 2, 1, "EXPENSE OVERVIEW"),
            ("chart5", 3, 0, "REVENUE VS EXPENSES VS PROFIT"),
            ("chart6", 3, 1, "MONTHLY FINANCIAL TRENDS"),
        ]
        
        bg_col = "#0f172a"
        for key, r, c, title in chart_configs:
            card = ctk.CTkFrame(self.charts_frame, fg_color=bg_col, border_width=1, border_color="#1e293b", corner_radius=12)
            card.grid(row=r, column=c, padx=8, pady=8, sticky="nsew")
            self.chart_cards[key] = card
            
            lbl_title = ctk.CTkLabel(card, text=title, font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"), text_color="#cbd5e1")
            lbl_title.pack(anchor="w", padx=15, pady=(12, 2))
            
            # Pre-build canvas and figures once to prevent thread blocking and memory inflation
            if key in ["chart1", "chart2", "chart3", "chart4", "chart5", "chart6"]:
                lbl_tooltip = ctk.CTkLabel(card, text="💡 Hover to see details", font=ctk.CTkFont(size=11, slant="italic"), text_color="#64748b")
                lbl_tooltip.pack(side="bottom", pady=(0, 10))
                self.tooltips[key] = lbl_tooltip
                
                fig = Figure(figsize=(4, 3.2), dpi=100)
                ax = fig.add_subplot(111)
                
                fig.patch.set_facecolor(bg_col)
                ax.set_facecolor(bg_col)
                ax.spines["bottom"].set_color("#334155")
                ax.spines["top"].set_color("#334155")
                ax.spines["left"].set_color("#334155")
                ax.spines["right"].set_color("#334155")
                ax.tick_params(colors="#94a3b8", labelsize=9)
                ax.xaxis.label.set_color("#94a3b8")
                ax.yaxis.label.set_color("#94a3b8")
                ax.set_title(title, color="#cbd5e1", fontsize=11, fontweight="bold", pad=10)
                ax.text(0, 0, "Awaiting Snowflake intelligence...", color="#64748b", ha="center", va="center")
                
                canvas = FigureCanvasTkAgg(fig, card)
                canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=(10, 2))
                canvas.draw()
                
                self.figures[key] = fig
                self.axes[key] = ax
                self.canvases[key] = canvas
                
            elif key == "perf":
                lbl_sub = ctk.CTkLabel(card, text="Analytical operational success rate", font=ctk.CTkFont(family="Segoe UI", size=10, slant="italic"), text_color="#64748b")
                lbl_sub.pack(anchor="w", padx=15, pady=(0, 10))
                
                self.pbs["comp"], self.pb_vals["comp"] = self._build_perf_bar_layout(card, "Completion Rate", "0.0%", 0.0, "#10b981")
                self.pbs["act"], self.pb_vals["act"] = self._build_perf_bar_layout(card, "Active Rate", "0.0%", 0.0, "#f59e0b")
                self.pbs["rej"], self.pb_vals["rej"] = self._build_perf_bar_layout(card, "Rejection Rate", "0.0%", 0.0, "#ef4444")
                
            elif key == "exp":
                lbl_sub = ctk.CTkLabel(card, text="Cost metrics breakdown summary", font=ctk.CTkFont(family="Segoe UI", size=10, slant="italic"), text_color="#64748b")
                lbl_sub.pack(anchor="w", padx=15, pady=(0, 10))
                
                self.pbs["share"], self.pb_vals["share"] = self._build_perf_bar_layout(card, "Fuel Share of Expenses", "0.0%", 0.0, "#06b6d4")
                
                # Details grid box
                detail_frame = ctk.CTkFrame(card, fg_color="transparent")
                detail_frame.pack(fill="x", padx=15, pady=(8, 12))
                detail_frame.grid_columnconfigure((0, 1), weight=1)
                
                fuel_box = ctk.CTkFrame(detail_frame, fg_color="#1e293b", corner_radius=6, border_width=1, border_color="#334155")
                fuel_box.grid(row=0, column=0, padx=(0, 5), pady=0, sticky="nsew")
                ctk.CTkLabel(fuel_box, text="⚡ Fuel Costs", font=ctk.CTkFont(size=10, weight="bold"), text_color="#94a3b8").pack(anchor="w", padx=10, pady=(6, 2))
                self.pb_vals["fuel_cost"] = ctk.CTkLabel(fuel_box, text="$0.00", font=ctk.CTkFont(size=13, weight="bold"), text_color="#f8fafc")
                self.pb_vals["fuel_cost"].pack(anchor="w", padx=10, pady=(0, 6))
                
                other_box = ctk.CTkFrame(detail_frame, fg_color="#1e293b", corner_radius=6, border_width=1, border_color="#334155")
                other_box.grid(row=0, column=1, padx=(5, 0), pady=0, sticky="nsew")
                ctk.CTkLabel(other_box, text="📦 Other Costs", font=ctk.CTkFont(size=10, weight="bold"), text_color="#94a3b8").pack(anchor="w", padx=10, pady=(6, 2))
                self.pb_vals["other_cost"] = ctk.CTkLabel(other_box, text="$0.00", font=ctk.CTkFont(size=13, weight="bold"), text_color="#f8fafc")
                self.pb_vals["other_cost"].pack(anchor="w", padx=10, pady=(0, 6))
                
            # Floating processing loaders at card boundaries
            lbl_load = ctk.CTkLabel(card, text="Gathering Snowflake intelligence...", font=ctk.CTkFont(family="Segoe UI", size=10, slant="italic"), text_color="#3b82f6")
            lbl_load.place(relx=1.0, rely=0.0, x=-15, y=10, anchor="ne")
            self.chart_loaders[key] = lbl_load
            
        # Start queue processing
        self._process_gui_queue()
        
        # Load caching logic if auto_fetch is enabled
        if auto_fetch:
            global _DASHBOARD_CACHE
            if _DASHBOARD_CACHE is not None:
                self._render_dashboard(_DASHBOARD_CACHE)
                self.fetch_data_async(background_refresh=True)
            else:
                self.fetch_data_async(background_refresh=False)

    def _build_perf_bar_layout(self, parent, label_text, val_text, fraction, color):
        row_frame = ctk.CTkFrame(parent, fg_color="transparent")
        row_frame.pack(fill="x", padx=15, pady=4)
        
        lbl_lbl = ctk.CTkLabel(row_frame, text=label_text, font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), text_color="#cbd5e1")
        lbl_lbl.pack(side="left")
        
        lbl_val = ctk.CTkLabel(row_frame, text=val_text, font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"), text_color=color)
        lbl_val.pack(side="right")
        
        pb = ctk.CTkProgressBar(parent, height=6, progress_color=color, fg_color="#334155", corner_radius=3)
        pb.set(fraction)
        pb.pack(fill="x", padx=15, pady=(0, 8))
        return pb, lbl_val

    def _build_header(self):
        self.hdr_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.hdr_frame.pack(fill="x", padx=20, pady=(20, 15))
        
        title_box = ctk.CTkFrame(self.hdr_frame, fg_color="transparent")
        title_box.pack(side="left", fill="y")
        
        lbl_title = ctk.CTkLabel(
            title_box,
            text="DASHBOARD OVERVIEW",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color="#f8fafc"
        )
        lbl_title.pack(anchor="w")
        
        lbl_sub = ctk.CTkLabel(
            title_box,
            text="Real-time Logistics Operations Summary",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#94a3b8"
        )
        lbl_sub.pack(anchor="w", pady=(2, 0))
        
        self.refresh_btn = ctk.CTkButton(
            self.hdr_frame,
            text="🔄 Refresh Dashboard",
            fg_color="#1e293b",
            hover_color="#334155",
            border_width=1,
            border_color="#334155",
            width=170,
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self.fetch_data_async
        )
        self.refresh_btn.pack(side="right", pady=5)
        
        # Bell Icon Button
        self.bell_btn = ctk.CTkButton(
            self.hdr_frame,
            text="🔔 0",
            fg_color="#1e293b",
            hover_color="#334155",
            border_width=1,
            border_color="#334155",
            width=80,
            height=36,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._handle_bell_click
        )
        self.bell_btn.pack(side="right", padx=(0, 10), pady=5)
        
        # Start notification polling
        self._start_notification_polling()

    def _handle_bell_click(self):
        try:
            from authentication.notification_dropdown import NotificationDropdown
            dropdown = NotificationDropdown(self, self.bell_btn, on_close_callback=self.update_bell_badge)
            dropdown.focus()
        except Exception as e:
            logger.error(f"Error launching notification dropdown: {e}")

    def update_bell_badge(self):
        def worker():
            try:
                from authentication.notification_service import get_unread_count
                count = get_unread_count()
                self._dispatch_to_main(self._update_bell_badge_value, count)
            except Exception as e:
                logger.error(f"Error updating bell badge asynchronously: {e}")
        threading.Thread(target=worker, daemon=True).start()

    def _start_notification_polling(self):
        if not self._is_active:
            return
            
        # Cancel any pending after callbacks to be absolutely safe
        if self._polling_after_id is not None:
            try:
                self.after_cancel(self._polling_after_id)
            except Exception:
                pass
                
        def poll_worker():
            try:
                from authentication.notification_service import get_unread_count
                count = get_unread_count()
                self._dispatch_to_main(self._update_bell_badge_value, count)
            except Exception as e:
                logger.error(f"Error polling notifications: {e}")
                
        threading.Thread(target=poll_worker, daemon=True).start()
        
        # Schedule next poll in 10 seconds
        self._polling_after_id = self.after(10000, self._start_notification_polling)

    def _update_bell_badge_value(self, count):
        if hasattr(self, "bell_btn") and self.bell_btn.winfo_exists():
            self.bell_btn.configure(text=f"🔔 {count}")
            if count > 0:
                self.bell_btn.configure(fg_color="#1e3a8a", border_color="#3b82f6")
            else:
                self.bell_btn.configure(fg_color="#1e293b", border_color="#334155")

    def _dispatch_to_main(self, func, *args):
        self._gui_queue.put((func, args))

    def _process_gui_queue(self):
        if not self._is_active:
            return
            
        try:
            while True:
                task = self._gui_queue.get_nowait()
                # Support both callbacks and dashboard data payloads
                if len(task) == 2 and callable(task[0]):
                    func, args = task
                    try:
                        func(*args)
                    except Exception as e:
                        logger.error(f"Error executing GUI callback: {e}")
                else:
                    if len(task) == 3:
                        msg_type, payload, bg_refresh = task
                    else:
                        msg_type, payload = task
                        bg_refresh = False
                        
                    self.refresh_btn.configure(state="normal", text="🔄 Refresh Dashboard")
                    self._is_loading = False
                    
                    global _DASHBOARD_CACHE
                    if msg_type == "SUCCESS":
                        _DASHBOARD_CACHE = payload
                        self._render_dashboard(payload)
                    else:
                        if bg_refresh:
                            logger.error(f"Background refresh failed: {payload}")
                        else:
                            self._render_error(payload)
                            
                self._gui_queue.task_done()
        except queue.Empty:
            pass
        finally:
            if self.winfo_exists():
                self.after(50, self._process_gui_queue)

    def fetch_data_async(self, background_refresh=False):
        if self._is_loading:
            return
        self._is_loading = True
        
        if not background_refresh:
            self.refresh_btn.configure(state="disabled", text="⚡ Loading stats...")
            self.reset_loaders()
        else:
            self.refresh_btn.configure(state="disabled", text="🔄 Refreshing...")
            
        def worker():
            try:
                data = get_admin_dashboard_data()
                # Fetch financial stats from Snowflake
                try:
                    from authentication.financial_service import get_financial_dashboard_stats
                    fin_stats = get_financial_dashboard_stats()
                    data["fin"] = fin_stats
                except Exception as fe:
                    logger.error(f"Error fetching financial stats for dashboard: {fe}")
                    data["fin"] = {}
                self._gui_queue.put(("SUCCESS", data, background_refresh))
            except Exception as ex:
                self._gui_queue.put(("ERROR", str(ex), background_refresh))
                
        threading.Thread(target=worker, daemon=True).start()

    def reset_loaders(self):
        # Set KPI labels back to loading state
        for key in self.kpi_labels:
            if self.kpi_labels[key].winfo_exists():
                self.kpi_labels[key].configure(text="Loading...", text_color="#f8fafc")
                
        # Show loading labels inside chart cards
        for key in self.chart_loaders:
            if self.chart_loaders[key] and self.chart_loaders[key].winfo_exists():
                self.chart_loaders[key].configure(text="Gathering Snowflake intelligence...", text_color="#3b82f6")
                self.chart_loaders[key].place(relx=1.0, rely=0.0, x=-15, y=10, anchor="ne")

    def _render_dashboard(self, data):
        kpis = data["kpis"]
        fin = data.get("fin", {
            "total_revenue": 0.0,
            "total_expenses": 0.0,
            "net_profit": 0.0,
            "avg_revenue": 0.0,
            "profit_margin": 0.0
        })
        
        mapping = {
            "total_drivers": f"{kpis['total_drivers']}",
            "total_trucks": f"{kpis['total_trucks']}",
            "total_trips": f"{kpis['total_trips']}",
            "total_expenses": f"₹{kpis['total_expenses']:,.2f}",
            "active_trips": f"{kpis['active_trips']}",
            "completed_trips": f"{kpis['completed_trips']}",
            "scheduled_trips": f"{kpis['scheduled_trips']}",
            "rejected_trips": f"{kpis['rejected_trips']}",
            "total_revenue": f"₹{fin['total_revenue']:,.2f}",
            "net_profit": f"₹{fin['net_profit']:,.2f}",
            "profit_margin": f"{fin['profit_margin']:.1f}%",
            "avg_revenue": f"₹{fin['avg_revenue']:,.2f}",
        }
        
        for key, val_str in mapping.items():
            if key in self.kpi_labels and self.kpi_labels[key].winfo_exists():
                self.kpi_labels[key].configure(text="0")
                self._animate_count_up(self.kpi_labels[key], val_str)
                
        # Hide processing loaders
        for key in self.chart_loaders:
            if self.chart_loaders[key] and self.chart_loaders[key].winfo_exists():
                try:
                    self.chart_loaders[key].place_forget()
                except Exception:
                    pass
                
        # Render charts panel
        self._render_charts(data)

    def _render_error(self, err_msg):
        # Update KPI labels to N/A
        for key in self.kpi_labels:
            if self.kpi_labels[key].winfo_exists():
                self.kpi_labels[key].configure(text="N/A", text_color="#ef4444")
                
        # Update Chart loaders to error state
        for key in self.chart_loaders:
            if self.chart_loaders[key] and self.chart_loaders[key].winfo_exists():
                self.chart_loaders[key].configure(text="⚠️ Connection Error", text_color="#ef4444")
                self.chart_loaders[key].place(relx=1.0, rely=0.0, x=-15, y=10, anchor="ne")
                
        logger.error(f"Dashboard data loading failure: {err_msg}")
        messagebox.showwarning("Connection Warning", "The application was unable to fetch the latest analytics from Snowflake.\nYou can continue using the system, or click 'Refresh Dashboard' to retry.", parent=self)

    def _create_kpi_card(self, parent, label, val, desc, tooltip_text, accent_color):
        # 3D Depth border styling card
        card = ctk.CTkFrame(
            parent, 
            fg_color="#1e293b", 
            border_width=1, 
            border_color="#334155", 
            corner_radius=10,
            height=110
        )
        card.pack_propagate(False)
        card.grid_propagate(False)
        
        # Left Accent strip
        accent_strip = ctk.CTkFrame(card, width=4, fg_color=accent_color, corner_radius=2)
        accent_strip.place(x=6, y=10, relheight=0.7)
        
        # Content container inside the card for 3D parallax translation
        content_frame = ctk.CTkFrame(card, fg_color="transparent")
        content_frame.place(relx=0.5, rely=0.5, anchor="center")
        
        lbl_name = ctk.CTkLabel(
            content_frame,
            text=label,
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            text_color="#94a3b8"
        )
        lbl_name.pack(anchor="center", pady=(0, 2))
        
        lbl_val = ctk.CTkLabel(
            content_frame,
            text="0",
            font=ctk.CTkFont(family="Segoe UI", size=22, weight="bold"),
            text_color="#f8fafc"
        )
        lbl_val.pack(anchor="center", pady=2)
        
        lbl_desc = ctk.CTkLabel(
            content_frame,
            text=desc,
            font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color="#64748b"
        )
        lbl_desc.pack(anchor="center", pady=(2, 0))
        
        # Count-up animation
        self._animate_count_up(lbl_val, val)
        
        # Setup Tooltip
        CTkTooltip(card, tooltip_text)
        
        # 3D Motion Parallax & Elevation Animation
        def on_motion(event):
            w = card.winfo_width()
            h = card.winfo_height()
            if w <= 1 or h <= 1:
                return
            dx = event.x - (w / 2)
            dy = event.y - (h / 2)
            
            max_offset = 6  # Pixels of translation
            offset_x = (dx / (w / 2)) * max_offset
            offset_y = (dy / (h / 2)) * max_offset
            
            content_frame.place_configure(x=offset_x, y=offset_y)
            card.configure(fg_color="#334155", border_width=2, border_color=accent_color)
            lbl_name.configure(text_color="#cbd5e1")
            accent_strip.configure(width=6)
            
        def on_leave(event):
            content_frame.place_configure(x=0, y=0)
            card.configure(fg_color="#1e293b", border_width=1, border_color="#334155")
            lbl_name.configure(text_color="#94a3b8")
            accent_strip.configure(width=4)
            
        # Bind events
        card.bind("<Motion>", on_motion)
        card.bind("<Leave>", on_leave)
        
        # Bind child elements coordinates for child-to-parent motion redirection
        def make_child_motion(child):
            return lambda event: on_motion(type('FakeEvent', (), {
                'x': event.x + child.winfo_x() + content_frame.winfo_x(),
                'y': event.y + child.winfo_y() + content_frame.winfo_y()
            }))
            
        for child in (lbl_name, lbl_val, lbl_desc):
            child.bind("<Motion>", make_child_motion(child))
            child.bind("<Leave>", on_leave)
            
        return card, lbl_val

    def _animate_count_up(self, lbl, target_str):
        if not lbl.winfo_exists():
            return
            
        is_currency_usd = target_str.startswith("$")
        is_currency_inr = target_str.startswith("₹")
        is_pct = target_str.endswith("%")
        
        clean_str = target_str.replace("$", "").replace("₹", "").replace(",", "").replace("%", "")
        
        try:
            target_val = float(clean_str)
        except ValueError:
            lbl.configure(text=target_str)
            return
            
        steps = 15
        delay_ms = 25
        
        def run_step(current_step):
            if not lbl.winfo_exists():
                return
            if not self._is_active:
                return
                
            fraction = current_step / steps
            current_val = target_val * fraction
            
            if target_val.is_integer() and not is_pct:
                val_text = f"{int(current_val)}"
            else:
                val_text = f"{current_val:.1f}"
                
            if is_currency_usd:
                lbl.configure(text=f"${val_text}")
            elif is_currency_inr:
                if target_val.is_integer():
                    lbl.configure(text=f"₹{int(current_val):,}")
                else:
                    lbl.configure(text=f"₹{current_val:,.1f}")
            elif is_pct:
                lbl.configure(text=f"{val_text}%")
            else:
                lbl.configure(text=val_text)
                
            if current_step < steps:
                lbl.after(delay_ms, lambda: run_step(current_step + 1))
            else:
                # Apply absolute exact final string
                lbl.configure(text=target_str)
                
        run_step(0)

    def _render_charts(self, data):
        bg_col = "#0f172a"
        kpis = data["kpis"]
        
        # Helper: Matplotlib dark theme configuration
        def setup_dark_ax(fig, ax, title):
            fig.patch.set_facecolor(bg_col)
            ax.set_facecolor(bg_col)
            ax.spines["bottom"].set_color("#334155")
            ax.spines["top"].set_color("#334155")
            ax.spines["left"].set_color("#334155")
            ax.spines["right"].set_color("#334155")
            ax.tick_params(colors="#94a3b8", labelsize=9)
            ax.xaxis.label.set_color("#94a3b8")
            ax.yaxis.label.set_color("#94a3b8")
            ax.set_title(title, color="#cbd5e1", fontsize=11, fontweight="bold", pad=10)

        # Clear loaders if they exist
        for key in self.chart_loaders:
            if self.chart_loaders[key] and self.chart_loaders[key].winfo_exists():
                try:
                    self.chart_loaders[key].place_forget()
                except Exception:
                    pass

        # ----------------------------------------------------
        # Chart 1: Donut (Trip Status Distribution)
        # ----------------------------------------------------
        fig1 = self.figures["chart1"]
        ax1 = self.axes["chart1"]
        canvas1 = self.canvases["chart1"]
        lbl_tooltip1 = self.tooltips["chart1"]
        
        statuses = ["Completed", "Scheduled", "Active", "Rejected"]
        vals = [kpis["completed_trips"], kpis["scheduled_trips"], kpis["active_trips"], kpis["rejected_trips"]]
        colors1 = ["#10b981", "#6366f1", "#f59e0b", "#ef4444"]
        
        def draw_donut(fraction):
            ax1.clear()
            if sum(vals) > 0:
                ax1.axis("on")
                setup_dark_ax(fig1, ax1, "TRIP STATUS DISTRIBUTION")
                anim_vals = [v * fraction for v in vals]
                pie_res = ax1.pie(
                    anim_vals, 
                    labels=statuses if fraction >= 0.9 else None, 
                    autopct="%1.0f%%" if fraction >= 0.9 else None, 
                    startangle=90, 
                    colors=colors1,
                    textprops=dict(color="#cbd5e1", fontsize=8),
                    wedgeprops=dict(width=0.4, edgecolor="#0f172a")
                )
                try:
                    wedges, texts, autotexts = pie_res
                    for at in autotexts:
                        at.set_color("#ffffff")
                        at.set_fontsize(8)
                except ValueError:
                    wedges, texts = pie_res
                ax1.text(0, 0, f"TOTAL\n{int(sum(vals) * fraction)}", color="#f8fafc", ha="center", va="center", fontsize=10, fontweight="bold")
            else:
                ax1.axis("off")
                ax1.text(0.5, 0.5, "No trip status data available", color="#94a3b8", ha="center", va="center", fontsize=11, slant="italic")
                
        def on_pie_hover(event):
            try:
                if not canvas1.get_tk_widget().winfo_exists() or sum(vals) == 0:
                    return
                for i, wedge in enumerate(ax1.patches):
                    contained, _ = wedge.contains(event)
                    if contained:
                        total = sum(vals)
                        pct = (vals[i] / total) * 100 if total > 0 else 0
                        lbl_tooltip1.configure(
                            text=f"📍 {statuses[i]}: {vals[i]} trips ({pct:.1f}%)",
                            text_color=colors1[i]
                        )
                        return
            except Exception:
                pass
            lbl_tooltip1.configure(text="💡 Hover over a wedge to see details", text_color="#64748b")

        # Growth animation steps
        def animate_donut(step=1):
            try:
                if not canvas1.get_tk_widget().winfo_exists():
                    return
                if step > 10:
                    draw_donut(1.0)
                    canvas1.draw()
                    if not hasattr(self, "_donut_connected"):
                        fig1.canvas.mpl_connect("motion_notify_event", on_pie_hover)
                        self._donut_connected = True
                    return
                draw_donut(step / 10)
                canvas1.draw()
                canvas1.get_tk_widget().after(15, lambda: animate_donut(step + 1))
            except Exception as e:
                logger.error(f"Error in donut animation: {e}")
            
        animate_donut()

        # ----------------------------------------------------
        # Chart 2: Trips by Driver (Horizontal Bar Chart)
        # ----------------------------------------------------
        fig2 = self.figures["chart2"]
        ax2 = self.axes["chart2"]
        canvas2 = self.canvases["chart2"]
        lbl_tooltip2 = self.tooltips["chart2"]
        drivers_data = data.get("trips_by_driver", [])
        
        if drivers_data:
            drv_ids = [d["driver_id"] for d in drivers_data]
            drv_counts = [d["count"] for d in drivers_data]
        else:
            drv_ids, drv_counts = [], []
            
        def draw_driver(fraction):
            ax2.clear()
            if drv_counts:
                ax2.axis("on")
                setup_dark_ax(fig2, ax2, "TRIPS BY DRIVER")
                anim_counts = [c * fraction for c in drv_counts]
                bars = ax2.barh(drv_ids, anim_counts, color="#3b82f6", height=0.5)
                ax2.set_xlabel("Trips Count", fontsize=9)
                ax2.set_ylabel("Driver ID", fontsize=9)
                if fraction >= 0.9:
                    for bar in bars:
                        w = bar.get_width()
                        ax2.annotate(f"{int(w)}",
                                    xy=(w, bar.get_y() + bar.get_height() / 2),
                                    xytext=(3, 0),
                                    textcoords="offset points",
                                    ha="left", va="center", color="#94a3b8", fontsize=8)
            else:
                ax2.axis("off")
                ax2.text(0.5, 0.5, "No driver trip data available", color="#94a3b8", ha="center", va="center", fontsize=11, slant="italic")
                
        def on_driver_hover(event):
            try:
                if not canvas2.get_tk_widget().winfo_exists() or not drv_counts:
                    return
                for i, bar in enumerate(ax2.containers[0].patches):
                    contained, _ = bar.contains(event)
                    if contained:
                        lbl_tooltip2.configure(
                            text=f"👤 Driver ID: {drv_ids[i]} | Load: {drv_counts[i]} trips",
                            text_color="#60a5fa"
                        )
                        return
            except Exception:
                pass
            lbl_tooltip2.configure(text="💡 Hover over a bar to see details", text_color="#64748b")

        def animate_driver(step=1):
            try:
                if not canvas2.get_tk_widget().winfo_exists():
                    return
                if step > 10:
                    draw_driver(1.0)
                    canvas2.draw()
                    if not hasattr(self, "_driver_connected"):
                        fig2.canvas.mpl_connect("motion_notify_event", on_driver_hover)
                        self._driver_connected = True
                    return
                draw_driver(step / 10)
                canvas2.draw()
                canvas2.get_tk_widget().after(15, lambda: animate_driver(step + 1))
            except Exception as e:
                logger.error(f"Error in driver chart animation: {e}")
            
        animate_driver()

        # ----------------------------------------------------
        # Chart 3: Trips by Truck (Vertical Bar Chart)
        # ----------------------------------------------------
        fig3 = self.figures["chart3"]
        ax3 = self.axes["chart3"]
        canvas3 = self.canvases["chart3"]
        lbl_tooltip3 = self.tooltips["chart3"]
        trucks_data = data.get("trips_by_truck", [])
        
        if trucks_data:
            trk_ids = [t["truck_id"] for t in trucks_data]
            trk_counts = [t["count"] for t in trucks_data]
        else:
            trk_ids, trk_counts = [], []
            
        def draw_truck(fraction):
            ax3.clear()
            if trk_counts:
                ax3.axis("on")
                setup_dark_ax(fig3, ax3, "TRIPS BY TRUCK")
                anim_counts = [c * fraction for c in trk_counts]
                bars = ax3.bar(trk_ids, anim_counts, color="#06b6d4", width=0.5)
                ax3.set_xlabel("Truck ID", fontsize=9)
                ax3.set_ylabel("Trips Count", fontsize=9)
                if fraction >= 0.9:
                    for bar in bars:
                        h = bar.get_height()
                        ax3.annotate(f"{int(h)}",
                                    xy=(bar.get_x() + bar.get_width() / 2, h),
                                    xytext=(0, 3),
                                    textcoords="offset points",
                                    ha="center", va="bottom", color="#94a3b8", fontsize=8)
            else:
                ax3.axis("off")
                ax3.text(0.5, 0.5, "No truck assignment data available", color="#94a3b8", ha="center", va="center", fontsize=11, slant="italic")
                
        def on_truck_hover(event):
            try:
                if not canvas3.get_tk_widget().winfo_exists() or not trk_counts:
                    return
                for i, bar in enumerate(ax3.containers[0].patches):
                    contained, _ = bar.contains(event)
                    if contained:
                        lbl_tooltip3.configure(
                            text=f"🚛 Truck ID: {trk_ids[i]} | Load: {trk_counts[i]} trips",
                            text_color="#2dd4bf"
                        )
                        return
            except Exception:
                pass
            lbl_tooltip3.configure(text="💡 Hover over a column to see details", text_color="#64748b")

        def animate_truck(step=1):
            try:
                if not canvas3.get_tk_widget().winfo_exists():
                    return
                if step > 10:
                    draw_truck(1.0)
                    canvas3.draw()
                    if not hasattr(self, "_truck_connected"):
                        fig3.canvas.mpl_connect("motion_notify_event", on_truck_hover)
                        self._truck_connected = True
                    return
                draw_truck(step / 10)
                canvas3.draw()
                canvas3.get_tk_widget().after(15, lambda: animate_truck(step + 1))
            except Exception as e:
                logger.error(f"Error in truck chart animation: {e}")
            
        animate_truck()

        # ----------------------------------------------------
        # Chart 4: Monthly Trip Trend (Line/Area Chart)
        # ----------------------------------------------------
        fig4 = self.figures["chart4"]
        ax4 = self.axes["chart4"]
        canvas4 = self.canvases["chart4"]
        lbl_tooltip4 = self.tooltips["chart4"]
        trend = data.get("monthly_trend", [])
        
        if trend:
            months = [t["month"] for t in trend]
            counts = [t["count"] for t in trend]
        else:
            months, counts = [], []
            
        def draw_trend(fraction):
            ax4.clear()
            if counts:
                ax4.axis("on")
                setup_dark_ax(fig4, ax4, "MONTHLY TRIP TREND")
                limit = max(1, int(len(months) * fraction))
                sliced_months = months[:limit]
                sliced_counts = counts[:limit]
                
                ax4.plot(sliced_months, sliced_counts, marker="o", color="#8b5cf6", linewidth=2, markersize=5)
                ax4.fill_between(sliced_months, sliced_counts, color="#8b5cf6", alpha=0.15)
                
                if fraction >= 0.9:
                    for i, c in enumerate(sliced_counts):
                        ax4.annotate(f"{int(c)}",
                                    xy=(sliced_months[i], sliced_counts[i]),
                                    xytext=(0, 5),
                                    textcoords="offset points",
                                    ha="center", va="bottom", color="#94a3b8", fontsize=8)
            else:
                ax4.axis("off")
                ax4.text(0.5, 0.5, "No monthly trip trend data available", color="#94a3b8", ha="center", va="center", fontsize=11, slant="italic")
                
        def on_trend_hover(event):
            try:
                if not canvas4.get_tk_widget().winfo_exists() or not counts or event.xdata is None:
                    return
                closest_idx = int(round(event.xdata))
                if 0 <= closest_idx < len(months):
                    lbl_tooltip4.configure(
                        text=f"📅 Month: {months[closest_idx]} | Total Trips: {counts[closest_idx]}",
                        text_color="#c084fc"
                    )
                    return
            except Exception:
                pass
            lbl_tooltip4.configure(text="💡 Hover over markers to see monthly details", text_color="#64748b")

        def animate_trend(step=1):
            try:
                if not canvas4.get_tk_widget().winfo_exists():
                    return
                if step > 10:
                    draw_trend(1.0)
                    canvas4.draw()
                    if not hasattr(self, "_trend_connected"):
                        fig4.canvas.mpl_connect("motion_notify_event", on_trend_hover)
                        self._trend_connected = True
                    return
                draw_trend(step / 10)
                canvas4.draw()
                canvas4.get_tk_widget().after(15, lambda: animate_trend(step + 1))
            except Exception as e:
                logger.error(f"Error in trend chart animation: {e}")
            
        animate_trend()

        # ----------------------------------------------------
        # Visual Card 5: Trip Performance progress metrics
        # ----------------------------------------------------
        total_trips = kpis["total_trips"]
        
        f_comp = kpis["completed_trips"] / total_trips if total_trips > 0 else 0.0
        self.pbs["comp"].set(f_comp)
        self.pb_vals["comp"].configure(text=f"{f_comp*100:.1f}%")
        
        f_act = kpis["active_trips"] / total_trips if total_trips > 0 else 0.0
        self.pbs["act"].set(f_act)
        self.pb_vals["act"].configure(text=f"{f_act*100:.1f}%")
        
        f_rej = kpis["rejected_trips"] / total_trips if total_trips > 0 else 0.0
        self.pbs["rej"].set(f_rej)
        self.pb_vals["rej"].configure(text=f"{f_rej*100:.1f}%")

        # ----------------------------------------------------
        # Visual Card 6: Expense Overview costs comparison
        # ----------------------------------------------------
        exp_fuel = data["expenses_breakdown"]["fuel"]
        exp_other = data["expenses_breakdown"]["other"]
        exp_total = data["expenses_breakdown"]["total"]
        
        f_share = exp_fuel / exp_total if exp_total > 0 else 0.0
        self.pbs["share"].set(f_share)
        self.pb_vals["share"].configure(text=f"{f_share*100:.1f}%")
        
        self.pb_vals["fuel_cost"].configure(text=f"${exp_fuel:,.2f}")
        self.pb_vals["other_cost"].configure(text=f"${exp_other:,.2f}")

        # ----------------------------------------------------
        # Chart 5: Revenue vs Expenses vs Profit (Grouped Bar Chart)
        # ----------------------------------------------------
        fig5 = self.figures["chart5"]
        ax5 = self.axes["chart5"]
        canvas5 = self.canvases["chart5"]
        lbl_tooltip5 = self.tooltips["chart5"]
        
        fin = data.get("fin", {})
        combined_trend = fin.get("monthly_combined_trend", [])
        
        if combined_trend:
            fin_months = [t["month"] for t in combined_trend]
            fin_revs = [t["revenue"] for t in combined_trend]
            fin_exps = [t["expense"] for t in combined_trend]
            fin_profs = [t["profit"] for t in combined_trend]
        else:
            fin_months, fin_revs, fin_exps, fin_profs = [], [], [], []
            
        import numpy as np
        
        def draw_revenue_vs_expenses(fraction):
            ax5.clear()
            if fin_months:
                ax5.axis("on")
                setup_dark_ax(fig5, ax5, "REVENUE VS EXPENSES VS PROFIT")
                x = np.arange(len(fin_months))
                width = 0.25
                
                anim_revs = [r * fraction for r in fin_revs]
                anim_exps = [e * fraction for e in fin_exps]
                anim_profs = [p * fraction for p in fin_profs]
                
                rects1 = ax5.bar(x - width, anim_revs, width, label="Revenue", color="#eab308")
                rects2 = ax5.bar(x, anim_exps, width, label="Expenses", color="#2dd4bf")
                rects3 = ax5.bar(x + width, anim_profs, width, label="Net Profit", color="#10b981")
                
                ax5.set_xticks(x)
                ax5.set_xticklabels(fin_months)
                ax5.legend(facecolor=bg_col, edgecolor="#334155", labelcolor="#cbd5e1", fontsize=8)
            else:
                ax5.axis("off")
                ax5.text(0.5, 0.5, "No financial data available", color="#94a3b8", ha="center", va="center", fontsize=11, slant="italic")
                
        def on_fin_bar_hover(event):
            try:
                if not canvas5.get_tk_widget().winfo_exists() or not combined_trend:
                    return
                for container in ax5.containers:
                    for bar_idx, bar in enumerate(container.patches):
                        contained, _ = bar.contains(event)
                        if contained:
                            m = fin_months[bar_idx]
                            val = container.datavalues[bar_idx]
                            label = container.get_label()
                            lbl_tooltip5.configure(
                                text=f"💵 {m} | {label}: ₹{val:,.2f}",
                                text_color="#eab308" if label=="Revenue" else ("#2dd4bf" if label=="Expenses" else "#10b981")
                            )
                            return
            except Exception:
                pass
            lbl_tooltip5.configure(text="💡 Hover over a bar to see details", text_color="#64748b")
            
        def animate_fin_bars(step=1):
            try:
                if not canvas5.get_tk_widget().winfo_exists():
                    return
                if step > 10:
                    draw_revenue_vs_expenses(1.0)
                    canvas5.draw()
                    if not hasattr(self, "_fin_bars_connected"):
                        fig5.canvas.mpl_connect("motion_notify_event", on_fin_bar_hover)
                        self._fin_bars_connected = True
                    return
                draw_revenue_vs_expenses(step / 10)
                canvas5.draw()
                canvas5.get_tk_widget().after(15, lambda: animate_fin_bars(step + 1))
            except Exception as e:
                logger.error(f"Error in financial bar chart animation: {e}")
            
        animate_fin_bars()

        # ----------------------------------------------------
        # Chart 6: Monthly Financial Trends (Multi-line Area Chart)
        # ----------------------------------------------------
        fig6 = self.figures["chart6"]
        ax6 = self.axes["chart6"]
        canvas6 = self.canvases["chart6"]
        lbl_tooltip6 = self.tooltips["chart6"]
        
        def draw_financial_line(fraction):
            ax6.clear()
            if fin_months:
                ax6.axis("on")
                setup_dark_ax(fig6, ax6, "MONTHLY FINANCIAL TRENDS")
                limit = max(1, int(len(fin_months) * fraction))
                sliced_months = fin_months[:limit]
                sliced_revs = fin_revs[:limit]
                sliced_exps = fin_exps[:limit]
                sliced_profs = fin_profs[:limit]
                
                ax6.plot(sliced_months, sliced_revs, marker="o", color="#eab308", label="Revenue", linewidth=2, markersize=4)
                ax6.plot(sliced_months, sliced_exps, marker="s", color="#2dd4bf", label="Expenses", linewidth=2, markersize=4)
                ax6.plot(sliced_months, sliced_profs, marker="^", color="#10b981", label="Net Profit", linewidth=2, markersize=4)
                
                ax6.fill_between(sliced_months, sliced_revs, color="#eab308", alpha=0.05)
                ax6.fill_between(sliced_months, sliced_exps, color="#2dd4bf", alpha=0.05)
                ax6.fill_between(sliced_months, sliced_profs, color="#10b981", alpha=0.05)
                
                ax6.legend(facecolor=bg_col, edgecolor="#334155", labelcolor="#cbd5e1", fontsize=8)
            else:
                ax6.axis("off")
                ax6.text(0.5, 0.5, "No financial trend data available", color="#94a3b8", ha="center", va="center", fontsize=11, slant="italic")
                
        def on_fin_line_hover(event):
            try:
                if not canvas6.get_tk_widget().winfo_exists() or not fin_months or event.xdata is None:
                    return
                closest_idx = int(round(event.xdata))
                if 0 <= closest_idx < len(fin_months):
                    m = fin_months[closest_idx]
                    lbl_tooltip6.configure(
                        text=f"📅 {m} | Rev: ₹{fin_revs[closest_idx]:,.2f} | Exp: ₹{fin_exps[closest_idx]:,.2f} | Profit: ₹{fin_profs[closest_idx]:,.2f}",
                        text_color="#eab308"
                    )
                    return
            except Exception:
                pass
            lbl_tooltip6.configure(text="💡 Hover over markers to see monthly details", text_color="#64748b")
            
        def animate_fin_lines(step=1):
            try:
                if not canvas6.get_tk_widget().winfo_exists():
                    return
                if step > 10:
                    draw_financial_line(1.0)
                    canvas6.draw()
                    if not hasattr(self, "_fin_lines_connected"):
                        fig6.canvas.mpl_connect("motion_notify_event", on_fin_line_hover)
                        self._fin_lines_connected = True
                    return
                draw_financial_line(step / 10)
                canvas6.draw()
                canvas6.get_tk_widget().after(15, lambda: animate_fin_lines(step + 1))
            except Exception as e:
                logger.error(f"Error in financial line chart animation: {e}")
            
        animate_fin_lines()

    def cleanup(self):
        self._is_active = False
        if self._polling_after_id is not None:
            try:
                self.after_cancel(self._polling_after_id)
            except Exception:
                pass
            self._polling_after_id = None
        # Safely release Matplotlib resources on cleanup to prevent memory leaks and thread blocks
        try:
            import matplotlib.pyplot as plt
            for i in range(1, 7):
                if hasattr(self, f"fig{i}"):
                    plt.close(getattr(self, f"fig{i}"))
        except Exception:
            pass


class DriverPortalFrame(ctk.CTkFrame):
    """
    Displays dispatch and route tracking options, with a Sign Out option.
    """
    def __init__(self, parent, controller):
        super().__init__(parent, fg_color="transparent")
        self.controller = controller
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        # Header Area
        self.header_frame = ctk.CTkFrame(self, corner_radius=10, fg_color="#0f766e", height=80) # Teal-700
        self.header_frame.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="ew")
        self.header_frame.grid_columnconfigure(0, weight=1)
        
        self.welcome_label = ctk.CTkLabel(
            self.header_frame,
            text="DRIVER DISPATCH PORTAL",
            font=ctk.CTkFont(family="Segoe UI", size=20, weight="bold"),
            text_color="#ffffff"
        )
        self.welcome_label.grid(row=0, column=0, padx=20, pady=(15, 5), sticky="w")
        
        self.session_label = ctk.CTkLabel(
            self.header_frame,
            text="Active Driver ID: driver1",
            font=ctk.CTkFont(family="Segoe UI", size=12),
            text_color="#99f6e4"
        )
        self.session_label.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="w")
        
        # Logout Button in Header
        self.logout_btn = ctk.CTkButton(
            self.header_frame,
            text="Sign Out",
            fg_color="#ef4444",
            hover_color="#dc2626",
            width=100,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._trigger_logout
        )
        self.logout_btn.grid(row=0, column=1, rowspan=2, padx=20, pady=20, sticky="e")
        
        # Content Panel
        self.content_frame = ctk.CTkFrame(self, corner_radius=10)
        self.content_frame.grid(row=1, column=0, padx=15, pady=(5, 15), sticky="nsew")
        self.content_frame.grid_columnconfigure((0, 1), weight=1, uniform="driver_cols")
        self.content_frame.grid_rowconfigure(0, weight=1)
        
        # Left Panel - Route Details
        self.left_box = ctk.CTkFrame(self.content_frame, fg_color="#1e293b", corner_radius=8)
        self.left_box.grid(row=0, column=0, padx=(20, 10), pady=20, sticky="nsew")
        self.left_box.grid_columnconfigure(0, weight=1)
        
        self.route_title = ctk.CTkLabel(
            self.left_box, 
            text="Current Shift Route Details", 
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#2dd4bf"
        )
        self.route_title.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="w")
        
        # Route Information Items
        self._add_route_item(self.left_box, 1, "Assigned Vehicle:", "Semi-Truck #409 (Volvo FH16)")
        self._add_route_item(self.left_box, 2, "Assigned Trailer:", "Refrigerated Van (Ref-982)")
        self._add_route_item(self.left_box, 3, "Starting Hub:", "Chicago Logistics Hub - Gate 4")
        self._add_route_item(self.left_box, 4, "Destination:", "Dallas Fulfillment Depot")
        self._add_route_item(self.left_box, 5, "Est. Distance:", "960 Miles (approx 15.5 hours)")
        self._add_route_item(self.left_box, 6, "Cargo Weight:", "38,400 lbs (Class 1 cargo)")
        
        # Right Panel - Dispatch Checklist
        self.right_box = ctk.CTkFrame(self.content_frame, fg_color="#1e293b", corner_radius=8)
        self.right_box.grid(row=0, column=1, padx=(10, 20), pady=20, sticky="nsew")
        self.right_box.grid_columnconfigure(0, weight=1)
        
        self.checklist_title = ctk.CTkLabel(
            self.right_box,
            text="Pre-Trip Safety Checklist",
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"),
            text_color="#2dd4bf"
        )
        self.checklist_title.grid(row=0, column=0, padx=15, pady=(15, 10), sticky="w")
        
        # Checkboxes for driver pre-trip validation
        self.chk1 = ctk.CTkCheckBox(self.right_box, text="Pre-Trip Inspection Completed", font=ctk.CTkFont(family="Segoe UI", size=12))
        self.chk1.grid(row=1, column=0, padx=20, pady=10, sticky="w")
        
        self.chk2 = ctk.CTkCheckBox(self.right_box, text="Log Book & ELD Synchronized", font=ctk.CTkFont(family="Segoe UI", size=12))
        self.chk2.grid(row=2, column=0, padx=20, pady=10, sticky="w")
        
        self.chk3 = ctk.CTkCheckBox(self.right_box, text="Trailer Temperature Set (-5 °F)", font=ctk.CTkFont(family="Segoe UI", size=12))
        self.chk3.grid(row=3, column=0, padx=20, pady=10, sticky="w")
        
        self.chk4 = ctk.CTkCheckBox(self.right_box, text="Manifest Signed and Cargo Secure", font=ctk.CTkFont(family="Segoe UI", size=12))
        self.chk4.grid(row=4, column=0, padx=20, pady=10, sticky="w")
        
        self.dispatch_btn = ctk.CTkButton(
            self.right_box,
            text="Initiate Trip (Mock Active)",
            fg_color="#0f766e",
            hover_color="#0d9488",
            height=35,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_dispatch_initiate
        )
        self.dispatch_btn.grid(row=5, column=0, padx=20, pady=25, sticky="ew")
        
    def _add_route_item(self, parent, row, label_text, val_text):
        lbl = ctk.CTkLabel(parent, text=label_text, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"), text_color="#94a3b8")
        lbl.grid(row=row, column=0, padx=15, pady=4, sticky="w")
        val = ctk.CTkLabel(parent, text=val_text, font=ctk.CTkFont(family="Segoe UI", size=12))
        val.grid(row=row, column=0, padx=(150, 15), pady=4, sticky="w")
        
    def _on_dispatch_initiate(self):
        # Validate that checklist is checked
        if not (self.chk1.get() and self.chk2.get() and self.chk3.get() and self.chk4.get()):
            messagebox.showwarning("Incomplete Checklist", "Please check all pre-trip safety boxes before initializing dispatcher routes.", parent=self)
        else:
            messagebox.showinfo("Trip Initiated", "Checklist validated. Your route is active and dispatch has been notified. Safe travels!", parent=self)

    def update_session_info(self, driver_id):
        self.session_label.configure(text=f"Active Driver ID: {driver_id}")
        
    def _trigger_logout(self):
        logout_user(self.controller)


class LogisticSystemApp(ctk.CTk):
    """
    Main controller window managing sub-views (Login screen, Admin Dashboard, Driver Portal).
    """
    def __init__(self):
        super().__init__()
        
        self.title("Logistic & Transportation Analytics System - Secure Portal")
        self.geometry("900x600")
        self.resizable(False, False)
        
        # Center the window on the monitor
        self.update_idletasks()
        width = self.winfo_width()
        height = self.winfo_height()
        x = (self.winfo_screenwidth() // 2) - (width // 2)
        y = (self.winfo_screenheight() // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        
        # Frame Container where the view templates are stacked on top of each other
        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(side="top", fill="both", expand=True)
        self.container.grid_columnconfigure(0, weight=1)
        self.container.grid_rowconfigure(0, weight=1)
        
        self.frames = {}
        
        # Initialize different views
        for FrameClass in (LoginFrame, AdminDashboardFrame, DriverPortalFrame):
            frame = FrameClass(parent=self.container, controller=self)
            self.frames[FrameClass.__name__] = frame
            frame.grid(row=0, column=0, sticky="nsew")
            
        # Display the login screen on application startup
        self.show_login_screen()
        
    def show_login_screen(self):
        """Displays the main login panel."""
        logger.info("Transitioning to Login screen.")
        self.resizable(False, False)
        self.geometry("900x600")
        
        self.update_idletasks()
        w = 900
        h = 600
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        frame = self.frames["LoginFrame"]
        frame.tkraise()
        
    def show_admin_dashboard(self, user_id):
        """Transition to Administrator dashboard view."""
        logger.info(f"Transitioning to Admin Dashboard for user: {user_id}")
        self.resizable(True, True)
        self.geometry("1250x820")
        
        self.update_idletasks()
        w = 1250
        h = 820
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        
        frame = self.frames["AdminDashboardFrame"]
        frame.update_session_info(user_id)
        frame.tkraise()
        if hasattr(frame, "load_dashboard_data_async"):
            frame.load_dashboard_data_async()
            
    def show_driver_portal(self, driver_id):
        """Transition to Driver portal view."""
        logger.info(f"Transitioning to Driver Portal for user: {driver_id}")
        frame = self.frames["DriverPortalFrame"]
        frame.update_session_info(driver_id)
        frame.tkraise()


if __name__ == "__main__":
    try:
        app = LogisticSystemApp()
        app.mainloop()
    except Exception as e:
        logger.critical(f"Unhandled app exception occurred: {e}", exc_info=True)
        sys.exit(1)
