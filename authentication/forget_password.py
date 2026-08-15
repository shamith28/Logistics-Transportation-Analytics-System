"""
Password reset interface for Logistics and Transportation Analytics.
Uses CustomTkinter to present a modern modal popup window for resetting passwords.
"""

# pyrefly: ignore [missing-import]
import customtkinter as ctk
from tkinter import messagebox

from authentication.validation import validate_password_reset_fields
from authentication.authentication_service import reset_password


class ForgotPasswordWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)

        self.parent = parent

        self.title("Reset Password - Logistics Analytics")
        self.geometry("450x480")
        self.resizable(False, False)

        self.transient(parent)
        self.grab_set()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.main_frame = ctk.CTkFrame(self, corner_radius=15)
        self.main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        self.main_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self.main_frame,
            text="Reset Password",
            font=ctk.CTkFont(size=22, weight="bold"),
            text_color="#3b82f6"
        )
        self.title_label.grid(row=0, column=0, pady=(25, 10))

        self.sub_label = ctk.CTkLabel(
            self.main_frame,
            text="Please enter your details to set a new password.",
            font=ctk.CTkFont(size=12),
            text_color="gray"
        )
        self.sub_label.grid(row=1, column=0, pady=(0, 20))

        ctk.CTkLabel(
            self.main_frame,
            text="User ID",
            anchor="w"
        ).grid(row=2, column=0, padx=35, sticky="w")

        self.uid_entry = ctk.CTkEntry(self.main_frame)
        self.uid_entry.grid(row=3, column=0, padx=35, pady=(0, 15), sticky="ew")

        ctk.CTkLabel(
            self.main_frame,
            text="New Password",
            anchor="w"
        ).grid(row=4, column=0, padx=35, sticky="w")

        self.pass_entry = ctk.CTkEntry(
            self.main_frame,
            show="*"
        )
        self.pass_entry.grid(row=5, column=0, padx=35, pady=(0, 15), sticky="ew")

        ctk.CTkLabel(
            self.main_frame,
            text="Confirm Password",
            anchor="w"
        ).grid(row=6, column=0, padx=35, sticky="w")

        self.confirm_entry = ctk.CTkEntry(
            self.main_frame,
            show="*"
        )
        self.confirm_entry.grid(row=7, column=0, padx=35, pady=(0, 25), sticky="ew")

        self.button_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        self.button_frame.grid(row=8, column=0, padx=35, pady=(0, 20), sticky="ew")

        self.button_frame.grid_columnconfigure((0, 1), weight=1)

        ctk.CTkButton(
            self.button_frame,
            text="Cancel",
            fg_color="#ef4444",
            command=self.destroy
        ).grid(row=0, column=0, padx=(0, 10), sticky="ew")

        ctk.CTkButton(
            self.button_frame,
            text="Reset",
            fg_color="#3b82f6",
            command=self._handle_reset
        ).grid(row=0, column=1, padx=(10, 0), sticky="ew")

        self.uid_entry.focus()

    def _handle_reset(self):
        user_id = self.uid_entry.get().strip()
        new_password = self.pass_entry.get()
        confirm_password = self.confirm_entry.get()

        valid, message = validate_password_reset_fields(
            user_id,
            new_password,
            confirm_password
        )

        if not valid:
            messagebox.showerror("Validation Error", message, parent=self)
            return

        success, message = reset_password(user_id, new_password)

        if success:
            messagebox.showinfo("Success", message, parent=self)
            self.destroy()
        else:
            messagebox.showerror("Error", message, parent=self)