# ==== CLIENT.PY (runs on your computer to control the remote computer) ====

# client.py
import socket
import base64
import os
from PIL import Image
import io
import time
import sys
# Add GUI-related imports
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
# Add simple dialog for inputs
from tkinter import simpledialog
# New imports for dialogs, icons, and thread-safe logging
from tkinter import filedialog
from PIL import ImageTk, Image
import queue
# Ensure assets are available
import sys, os
# Add: subprocess and Qt bindings (PySide6/PyQt5) with fallback
import subprocess
try:
    from PySide6 import QtWidgets, QtGui, QtCore
    QT_BINDING = "PySide6"
except Exception:
    try:
        from PyQt5 import QtWidgets, QtGui, QtCore
        QT_BINDING = "PyQt5"
    except Exception:
        QtWidgets = None
        QtGui = None
        QtCore = None
        QT_BINDING = None

# Replace: fragile assets import with robust fallback
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")
if ASSETS_DIR not in sys.path:
    sys.path.append(ASSETS_DIR)
ICON_FILES = {}
def _noop_assets(_): pass
try:
    from assets.icons import ensure_assets, ICON_FILES as _ICON_FILES
    ICON_FILES = _ICON_FILES
except Exception:
    try:
        from icons import ensure_assets, ICON_FILES as _ICON_FILES
        ICON_FILES = _ICON_FILES
    except Exception:
        ensure_assets = _noop_assets

class RemoteAccessClient:
    def __init__(self, host='127.0.0.1', port=4444):
        self.host = host
        self.port = port
        self.client_socket = None
        self.buffer_size = 8192  # Increased buffer size
        self.current_dir = "."  # Track current directory for browse command
        self.recv_timeout = 10  # seconds
        # New: directories for saving files
        self.download_dir = os.path.join(os.path.dirname(__file__), "downloads")
        self.screenshot_dir = os.path.join(os.path.dirname(__file__), "screenshots")
        os.makedirs(self.download_dir, exist_ok=True)
        os.makedirs(self.screenshot_dir, exist_ok=True)
    
    def connect(self):
        """Connect to the remote server"""
        try:
            self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # Short connect timeout to avoid UI freeze
            self.client_socket.settimeout(5)
            self.client_socket.connect((self.host, self.port))
            # Set a reasonable recv timeout for subsequent reads
            self.client_socket.settimeout(self.recv_timeout)
            print(f"[+] Connected to {self.host}:{self.port}")
            return True
        except Exception as e:
            print(f"[!] Connection failed: {e}")
            return False
    
    def send_command(self, command):
        """Send a command to the server and get the response"""
        try:
            if not self.client_socket:
                return b"Error: Not connected"
            # small send timeout
            self.client_socket.settimeout(5)
            self.client_socket.send(command.encode('utf-8'))
            # restore recv timeout
            self.client_socket.settimeout(self.recv_timeout)
            return self.receive_data()
        except Exception as e:
            return f"Error sending command: {str(e)}"
    
    def receive_data(self):
        """Receive data with proper size handling"""
        try:
            # First receive the data size (4 bytes)
            size_bytes = self.client_socket.recv(4)
            if not size_bytes:
                return b"Connection closed by server"
            data_size = int.from_bytes(size_bytes, byteorder='big')
            if data_size <= 0:
                return b""
            # Now receive the actual data with timeout-aware loop
            data = b""
            bytes_received = 0
            start = time.time()
            while bytes_received < data_size:
                try:
                    chunk = self.client_socket.recv(min(self.buffer_size, data_size - bytes_received))
                    if not chunk:
                        # server closed or no more data
                        break
                    data += chunk
                    bytes_received += len(chunk)
                except socket.timeout:
                    # If we've been waiting too long, abort to keep UI responsive
                    if time.time() - start > self.recv_timeout:
                        return f"Error receiving data: timed out after {self.recv_timeout}s".encode('utf-8')
                    # brief yield before next attempt
                    time.sleep(0.05)
            return data
        except socket.timeout:
            return f"Error receiving data: timed out".encode('utf-8')
        except Exception as e:
            return f"Error receiving data: {str(e)}".encode('utf-8')
    
    def save_screenshot(self, data):
        """Save a screenshot from received data"""
        try:
            # Check if it's image data (should start with IMAGE: prefix)
            if not data.startswith(b"IMAGE:"):
                if data.startswith(b"Error"):
                    return data.decode('utf-8')
                return "Received invalid image data"
            
            # Strip the prefix
            img_data = data[6:]  # Remove "IMAGE:" prefix
            
            # Decode base64 data
            img_bytes = base64.b64decode(img_data)
            
            # Create image from bytes
            image = Image.open(io.BytesIO(img_bytes))
            # Ensure PIL does not try to do lazy loading later
            image.load()
            
            # Save image
            filename = f"screenshot_{int(time.time())}.png"
            out_path = os.path.join(self.screenshot_dir, filename)
            image.save(out_path)
            return f"Screenshot saved as {out_path}"
        except Exception as e:
            return f"Error processing screenshot: {str(e)}"

    def handle_file_download(self, data, suggested_name=None, directory=None):
        """Handle downloaded file from server"""
        try:
            # Check if it's file data (should start with FILE: prefix)
            if not data.startswith(b"FILE:"):
                if data.startswith(b"Error"):
                    return data.decode('utf-8')
                return "Received invalid file data"
                
            # Strip the prefix
            file_data = data[5:]  # Remove "FILE:" prefix
            # Choose save directory and name
            directory = directory or self.download_dir
            os.makedirs(directory, exist_ok=True)
            base = suggested_name or f"downloaded_file_{int(time.time())}"
            filename = os.path.join(directory, base)
            with open(filename, "wb") as f:
                f.write(file_data)
            return f"File saved as {filename} ({len(file_data)} bytes)"
        except Exception as e:
            return f"Error processing file: {str(e)}"

    def create_file_interactive(self):
        """Interactive file creation"""
        print("\n=== Create New File ===")
        filepath = input("Enter file path (on remote system): ")
        print("Enter file content (type 'EOF' on a new line when done):")
        
        lines = []
        while True:
            line = input()
            if line == "EOF":
                break
            lines.append(line)
        
        content = "\n".join(lines)
        
        # Encode content in base64 to handle special characters
        encoded_content = base64.b64encode(content.encode('utf-8')).decode('utf-8')
        command = f"createfile:{filepath}:{encoded_content}"
        
        return command
    
    def update_file_interactive(self):
        """Interactive file update"""
        print("\n=== Update Existing File ===")
        filepath = input("Enter file path (on remote system): ")
        print("Enter new content (type 'EOF' on a new line when done):")
        
        lines = []
        while True:
            line = input()
            if line == "EOF":
                break
            lines.append(line)
        
        content = "\n".join(lines)
        
        # Encode content in base64
        encoded_content = base64.b64encode(content.encode('utf-8')).decode('utf-8')
        command = f"updatefile:{filepath}:{encoded_content}"
        
        return command
    
    def process_response(self, command, response):
        """Process the response based on command type"""
        if command == "screenshot":
            return self.save_screenshot(response)
        elif command.startswith("download:"):
            # Pass through the suggested filename and destination
            remote_path = command[9:].strip()
            suggested = os.path.basename(remote_path) if remote_path else None
            return self.handle_file_download(response, suggested_name=suggested, directory=self.download_dir)
        else:
            # For text responses
            try:
                return response.decode('utf-8')
            except:
                return f"Received binary data ({len(response)} bytes)"

    def close(self):
        """Close the connection"""
        if self.client_socket:
            try:
                self.client_socket.send("exit".encode('utf-8'))
                self.client_socket.close()
                print("[*] Connection closed")
            except:
                pass

# New: GUI wrapper around RemoteAccessClient
class RemoteAccessGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Remote Access Client (Educational)")
        self.client = None
        self.current_dir = "."
        # Ensure clean shutdown
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        # Prepare logging queue
        self.log_queue = queue.Queue()
        self._icons = {}
        # Apply dark theme (from assets/theme.json if present)
        self._apply_dark_theme()
        # Build assets and load icons
        self._prepare_assets_and_icons()
        self._build_ui()
        # Start queue processor
        self._start_log_queue_processor()

    def _load_theme_from_file(self):
        theme_path = os.path.join(os.path.dirname(__file__), "assets", "theme.json")
        if not os.path.isfile(theme_path):
            return None
        try:
            import json
            with open(theme_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def _apply_dark_theme(self):
        palette = self._load_theme_from_file() or {}
        # Dark palette with overrides from theme.json
        self.colors = {
            "bg": palette.get("bg", "#1e1e1e"),
            "fg": palette.get("fg", "#e0e0e0"),
            "muted": palette.get("muted", "#b0b0b0"),
            "accent": palette.get("accent", "#3a86ff"),
            "accent2": palette.get("accent2", "#00c2a8"),
            "error": palette.get("error", "#ff5c8a"),
            "panel": palette.get("panel", "#252526"),
            "border": palette.get("border", "#3c3c3c"),
            "btn_bg": palette.get("btn_bg", "#2d2d30"),
            "entry_bg": palette.get("entry_bg", "#2a2a2a"),
            "text_bg": palette.get("text_bg", "#1b1b1b"),
            "text_sel": palette.get("text_sel", "#3a3a3a"),
        }
        self.root.configure(bg=self.colors["bg"])
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except:
            pass

        # General styles
        style.configure("TLabel", background=self.colors["panel"], foreground=self.colors["fg"])
        style.configure("TFrame", background=self.colors["panel"])
        style.configure("TLabelframe", background=self.colors["panel"], foreground=self.colors["fg"], bordercolor=self.colors["border"])
        style.configure("TLabelframe.Label", background=self.colors["panel"], foreground=self.colors["muted"])
        style.configure("TButton", background=self.colors["btn_bg"], foreground=self.colors["fg"], bordercolor=self.colors["border"])
        style.map("TButton", background=[("active", self.colors["accent"])])
        style.configure("Accent.TButton", background=self.colors["accent"], foreground="#ffffff")
        style.map("Accent.TButton", background=[("active", self.colors["accent2"])])
        style.configure("Danger.TButton", background=self.colors["error"], foreground="#ffffff")
        style.map("Danger.TButton", background=[("active", "#ff2d68")])
        style.configure("TEntry", fieldbackground=self.colors["entry_bg"], foreground=self.colors["fg"], bordercolor=self.colors["border"])
        style.configure("Status.TLabel", background=self.colors["bg"], foreground=self.colors["muted"])
        style.configure("Header.TLabel", background=self.colors["panel"], foreground=self.colors["fg"], font=("Segoe UI", 11, "bold"))

    def _prepare_assets_and_icons(self):
        try:
            ensure_assets(os.path.join(os.path.dirname(__file__), "assets"))
            # Load icons
            def load_icon(name):
                path = ICON_FILES.get(name)
                if path and os.path.isfile(path):
                    img = Image.open(path).resize((18, 18), Image.LANCZOS)
                    return ImageTk.PhotoImage(img)
                return None
            names = ["connect", "disconnect", "folder", "download", "read", "delete",
                     "create", "update", "keypress", "cmd", "send", "info"]
            for n in names:
                self._icons[n] = load_icon(n)
        except Exception:
            # Icons optional; continue without
            pass

    def _build_ui(self):
        # Menu bar
        menubar = tk.Menu(self.root, tearoff=0, bg=self.colors["panel"], fg=self.colors["fg"], activebackground=self.colors["accent"], activeforeground="#fff")
        file_menu = tk.Menu(menubar, tearoff=0, bg=self.colors["panel"], fg=self.colors["fg"], activebackground=self.colors["accent"], activeforeground="#fff")
        file_menu.add_command(label="Connect", command=self.connect)
        file_menu.add_command(label="Disconnect", command=self.disconnect)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_menu)
        help_menu = tk.Menu(menubar, tearoff=0, bg=self.colors["panel"], fg=self.colors["fg"], activebackground=self.colors["accent"], activeforeground="#fff")
        help_menu.add_command(label="About", command=lambda: messagebox.showinfo("About", "Remote Access Client GUI\nEducational use only."))
        menubar.add_cascade(label="Help", menu=help_menu)
        self.root.config(menu=menubar)

        # Connection frame
        conn_frame = ttk.LabelFrame(self.root, text="Connection")
        conn_frame.pack(fill="x", padx=10, pady=10)
        ttk.Label(conn_frame, text="Host").grid(row=0, column=0, padx=6, pady=6, sticky="e")
        ttk.Label(conn_frame, text="Port").grid(row=0, column=2, padx=6, pady=6, sticky="e")
        self.host_var = tk.StringVar(value="127.0.0.1")
        self.port_var = tk.StringVar(value="4444")
        host_entry = ttk.Entry(conn_frame, textvariable=self.host_var, width=24)
        port_entry = ttk.Entry(conn_frame, textvariable=self.port_var, width=10)
        host_entry.grid(row=0, column=1, padx=6, pady=6)
        port_entry.grid(row=0, column=3, padx=6, pady=6)
        self.connect_btn = ttk.Button(conn_frame, text="Connect", style="Accent.TButton", command=self.connect)
        self.disconnect_btn = ttk.Button(conn_frame, text="Disconnect", style="Danger.TButton", command=self.disconnect, state="disabled")
        self.connect_btn.grid(row=0, column=4, padx=6, pady=6)
        self.disconnect_btn.grid(row=0, column=5, padx=6, pady=6)

        # Quick actions
        actions = ttk.LabelFrame(self.root, text="Quick Actions")
        actions.pack(fill="x", padx=10, pady=6)
        btns = [
            ("Sys Info", lambda: self.run_cmd("sysinfo")),
            ("Processes", lambda: self.run_cmd("processes")),
            ("Screenshot", lambda: self.run_cmd("screenshot")),
            ("Net Info", lambda: self.run_cmd("netinfo")),
            ("Hardware", lambda: self.run_cmd("hardware")),
        ]
        for i, (label, cmd) in enumerate(btns):
            ttk.Button(actions, text=label, command=cmd).grid(row=0, column=i, padx=4, pady=6, sticky="ew")

        # Files & Navigation
        file_nav = ttk.LabelFrame(self.root, text="Files & Navigation")
        file_nav.pack(fill="x", padx=10, pady=6)
        ttk.Button(file_nav, text="Browse Path", command=self._browse_path, image=self._icons.get("folder"), compound="left").grid(row=0, column=0, padx=4, pady=6)
        ttk.Button(file_nav, text="List All (Path)", command=self._listall_path, image=self._icons.get("info"), compound="left").grid(row=0, column=1, padx=4, pady=6)
        ttk.Button(file_nav, text="Download File", command=self._download_file, image=self._icons.get("download"), compound="left").grid(row=0, column=2, padx=4, pady=6)
        ttk.Button(file_nav, text="Read File", command=self._read_file, image=self._icons.get("read"), compound="left").grid(row=0, column=3, padx=4, pady=6)
        ttk.Button(file_nav, text="Delete File", command=self._delete_file, image=self._icons.get("delete"), compound="left").grid(row=0, column=4, padx=4, pady=6)
        ttk.Button(file_nav, text="Create File", command=self._create_file, image=self._icons.get("create"), compound="left").grid(row=0, column=5, padx=4, pady=6)
        ttk.Button(file_nav, text="Update File", command=self._update_file, image=self._icons.get("update"), compound="left").grid(row=0, column=6, padx=4, pady=6)

        # Interaction
        interact = ttk.LabelFrame(self.root, text="Interaction")
        interact.pack(fill="x", padx=10, pady=6)
        ttk.Button(interact, text="Send Keypress", command=self._keypress, image=self._icons.get("keypress"), compound="left").grid(row=0, column=0, padx=4, pady=6)
        ttk.Button(interact, text="Run Shell Cmd", command=self._cmd_shell, image=self._icons.get("cmd"), compound="left").grid(row=0, column=1, padx=4, pady=6)
        ttk.Button(interact, text="Browse .", command=lambda: self.run_cmd("browse:.")).grid(row=0, column=2, padx=4, pady=6)
        ttk.Button(interact, text="List All .", command=lambda: self.run_cmd("listall:.")).grid(row=0, column=3, padx=4, pady=6)

        # Command input
        cmd_frame = ttk.LabelFrame(self.root, text="Command")
        cmd_frame.pack(fill="x", padx=10, pady=6)
        self.cmd_var = tk.StringVar()
        cmd_entry = ttk.Entry(cmd_frame, textvariable=self.cmd_var)
        cmd_entry.pack(side="left", fill="x", expand=True, padx=6, pady=6)
        send_btn = ttk.Button(cmd_frame, text="Send", style="Accent.TButton", command=self.send_input_command)
        if self._icons.get("send"):
            send_btn.config(image=self._icons["send"], compound="left")
        send_btn.pack(side="left", padx=6)

        # Output area + toolbar
        out_frame = ttk.LabelFrame(self.root, text="Output")
        out_frame.pack(fill="both", expand=True, padx=10, pady=10)
        toolbar = ttk.Frame(out_frame)
        toolbar.pack(fill="x", padx=6, pady=(6, 0))
        ttk.Button(toolbar, text="Clear", command=self._clear_output).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Save...", command=self._save_output).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Set Download Dir...", command=self._set_download_dir).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Set Screenshot Dir...", command=self._set_screenshot_dir).pack(side="left", padx=3)
        ttk.Button(toolbar, text="Open Folder", command=self._open_download_dir).pack(side="left", padx=3)

        self.output = scrolledtext.ScrolledText(out_frame, wrap="word", height=20, bg=self.colors["text_bg"], fg=self.colors["fg"], insertbackground=self.colors["fg"])
        self.output.tag_configure("info", foreground=self.colors["muted"])
        self.output.pack(fill="both", expand=True, padx=6, pady=6)
        self._log("Ready. Enter host and port, then Connect.", tag="info")

        # Status bar
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill="x", padx=10, pady=(0, 8))
        self.status_label = ttk.Label(status_frame, text="Disconnected", style="Status.TLabel")
        self.status_label.pack(side="left")
        # Command history
        self.history = []
        self.history_idx = -1
        self.output.bind("<Control-s>", lambda e: (self._save_output(), "break"))

    def _queue_log(self, text, tag=None):
        self.log_queue.put((text, tag))

    def _start_log_queue_processor(self):
        def process():
            try:
                while True:
                    text, tag = self.log_queue.get_nowait()
                    self._log(text, tag=tag)
            except queue.Empty:
                pass
            finally:
                self.root.after(50, process)
        self.root.after(50, process)

    def _log(self, text, tag=None):
        # UI thread only
        self.output.insert("end", text + "\n", tag if tag else ())
        self.output.see("end")

    def _set_connected(self, connected: bool):
        self.connect_btn.config(state="disabled" if connected else "normal")
        self.disconnect_btn.config(state="normal" if connected else "disabled")
        self.status_label.config(text=f"{'Connected' if connected else 'Disconnected'}")

    def connect(self):
        host = self.host_var.get().strip()
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("Error", "Port must be an integer")
            return

        self.client = RemoteAccessClient(host, port)
        ok = self.client.connect()
        if ok:
            self._queue_log(f"[+] Connected to {self.host_var.get().strip()}:{self.port_var.get().strip()}", tag="info")
            self._set_connected(True)
        else:
            self.client = None
            self._log("[!] Connection failed")

    def disconnect(self):
        if self.client:
            try:
                self.client.close()
            except:
                pass
            self.client = None
        self._set_connected(False)
        self._queue_log("[*] Disconnected", tag="info")

    def send_input_command(self):
        cmd = self.cmd_var.get().strip()
        if not cmd:
            return
        self.run_cmd(cmd)

    def run_cmd(self, command):
        if not self.client:
            messagebox.showwarning("Not connected", "Please connect first.")
            return
        self._queue_log(f"> {command}")
        def worker():
            try:
                # Special handling for browse to track current_dir in GUI
                if command.startswith("browse:"):
                    path = command[7:]
                    if not path:
                        command_to_send = f"browse:{self.current_dir}"
                    elif not os.path.isabs(path) and path != ".":
                        command_to_send = f"browse:{os.path.join(self.current_dir, path) if self.current_dir != '.' else path}"
                    else:
                        command_to_send = command
                else:
                    command_to_send = command

                data = self.client.send_command(command_to_send)
                result = self.client.process_response(command_to_send, data)
                # Update current_dir on successful browse
                if command.startswith("browse:") and not str(result).startswith("Error"):
                    path = command[7:]
                    if path == "..":
                        self.current_dir = os.path.dirname(self.current_dir) if self.current_dir != "." else "."
                    elif path and path != ".":
                        self.current_dir = path if os.path.isabs(path) else os.path.join(self.current_dir, path)
                self._queue_log(result if isinstance(result, str) else str(result))
            except Exception as e:
                self._queue_log(f"Error: {e}")
        threading.Thread(target=worker, daemon=True).start()

    def _on_close(self):
        # Graceful disconnect to unblock any recv
        try:
            self.disconnect()
        except:
            pass
        try:
            self.root.destroy()
        except:
            pass

    # Helpers to prompt for input and dispatch commands covering server1.py features
    def _browse_path(self):
        path = simpledialog.askstring("Browse", "Enter path to browse (use '.' for current):", parent=self.root)
        if path is None:
            return
        self.run_cmd(f"browse:{path}")

    def _listall_path(self):
        path = simpledialog.askstring("List All", "Enter path to list recursively:", parent=self.root)
        if path is None:
            return
        self.run_cmd(f"listall:{path}")

    def _download_file(self):
        path = simpledialog.askstring("Download", "Enter file path to download:", parent=self.root)
        if path is None:
            return
        self.run_cmd(f"download:{path}")

    def _read_file(self):
        path = simpledialog.askstring("Read File", "Enter file path to read:", parent=self.root)
        if path is None:
            return
        self.run_cmd(f"readfile:{path}")

    def _delete_file(self):
        path = simpledialog.askstring("Delete File", "Enter file path to delete:", parent=self.root)
        if path is None:
            return
        self.run_cmd(f"deletefile:{path}")

    def _create_file(self):
        filepath = simpledialog.askstring("Create File", "Enter file path to create (remote):", parent=self.root)
        if not filepath:
            return
        content = self._multiline_dialog("Create File Content")
        if content is None:
            return
        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        self.run_cmd(f"createfile:{filepath}:{encoded}")

    def _update_file(self):
        filepath = simpledialog.askstring("Update File", "Enter existing file path to update (remote):", parent=self.root)
        if not filepath:
            return
        content = self._multiline_dialog("Update File Content")
        if content is None:
            return
        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        self.run_cmd(f"updatefile:{filepath}:{encoded}")

    def _keypress(self):
        key = simpledialog.askstring("Keypress", "Enter key or combination (e.g., enter, ctrl+c):", parent=self.root)
        if not key:
            return
        self.run_cmd(f"keypress:{key}")

    def _cmd_shell(self):
        cmd = self._multiline_dialog("Shell Command (one-liners supported)")
        if cmd is None:
            return
        # compress multiline to single line for shell if needed
        cmd_line = " ".join(line.strip() for line in cmd.splitlines() if line.strip())
        if not cmd_line:
            return
        self.run_cmd(f"cmd:{cmd_line}")

    def _multiline_dialog(self, title):
        # Simple Toplevel with Text for multiline input
        dlg = tk.Toplevel(self.root)
        dlg.title(title)
        dlg.transient(self.root)
        dlg.grab_set()
        text = tk.Text(dlg, width=80, height=20)
        text.pack(fill="both", expand=True, padx=8, pady=8)
        result = {"val": None}
        def on_ok():
            result["val"] = text.get("1.0", "end-1c")
            dlg.destroy()
        def on_cancel():
            result["val"] = None
            dlg.destroy()
        btn_frame = ttk.Frame(dlg)
        btn_frame.pack(fill="x", padx=8, pady=8)
        ttk.Button(btn_frame, text="OK", command=on_ok).pack(side="right", padx=4)
        ttk.Button(btn_frame, text="Cancel", command=on_cancel).pack(side="right", padx=4)
        dlg.wait_window()
        return result["val"]

    # New helpers: output and directories
    def _clear_output(self):
        self.output.delete("1.0", "end")

    def _save_output(self):
        path = filedialog.asksaveasfilename(title="Save Output", defaultextension=".txt",
                                            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.output.get("1.0", "end-1c"))
            self._queue_log(f"Output saved to {path}", tag="info")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save: {e}")

    def _set_download_dir(self):
        d = filedialog.askdirectory(title="Select Download Directory", initialdir=self.client.download_dir if self.client else os.getcwd())
        if not d:
            return
        if self.client:
            self.client.download_dir = d
        self._queue_log(f"Download directory set to: {d}", tag="info")

    def _set_screenshot_dir(self):
        d = filedialog.askdirectory(title="Select Screenshot Directory", initialdir=self.client.screenshot_dir if self.client else os.getcwd())
        if not d:
            return
        if self.client:
            self.client.screenshot_dir = d
        self._queue_log(f"Screenshot directory set to: {d}", tag="info")

    def _open_download_dir(self):
        d = self.client.download_dir if self.client else os.getcwd()
        try:
            if sys.platform.startswith("win"):
                os.startfile(d)
            elif sys.platform == "darwin":
                subprocess.call(["open", d])
            else:
                subprocess.call(["xdg-open", d])
        except Exception as e:
            self._queue_log(f"Error opening folder: {e}", tag="info")

# Qt worker to run commands off the UI thread
class CommandWorker(QtCore.QObject if QtWidgets else object):
    # Signals emitted to the UI
    finished = QtCore.Signal(str) if QtWidgets else None
    started = QtCore.Signal(str) if QtWidgets else None
    error = QtCore.Signal(str) if QtWidgets else None

    def __init__(self, client, command, current_dir):
        if not QtWidgets:
            return
        super().__init__()
        self.client = client
        self.command = command
        self.current_dir = current_dir

    def _resolve_command(self, command):
        # Mirror browse logic from Tkinter version
        if command.startswith("browse:"):
            path = command[7:]
            if not path:
                return f"browse:{self.current_dir}"
            elif not os.path.isabs(path) and path != ".":
                return f"browse:{os.path.join(self.current_dir, path) if self.current_dir != '.' else path}"
        return command

    # Remove decorator to avoid errors when Qt isn't available
    def run(self):
        try:
            cmd_to_send = self._resolve_command(self.command)
            data = self.client.send_command(cmd_to_send)
            result = self.client.process_response(cmd_to_send, data)
            self.finished.emit(result if isinstance(result, str) else str(result))
        except Exception as e:
            self.error.emit(f"Error: {e}")

# Dark-themed Qt MainWindow
class RemoteAccessWindow(QtWidgets.QMainWindow if QtWidgets else object):
    def __init__(self):
        if not QtWidgets:
            return
        super().__init__()
        self.setWindowTitle("Remote Access Client (Qt) - Educational")
        self.resize(1000, 700)
        self.client = None
        self.current_dir = "."
        self._setup_dark_palette()
        self._build_ui()

    def _setup_dark_palette(self):
        QtWidgets.QApplication.setStyle("Fusion")
        palette = QtGui.QPalette()
        bg = QtGui.QColor("#111317")
        panel = QtGui.QColor("#1a1d22")
        text = QtGui.QColor("#e6e6e6")
        disabled = QtGui.QColor("#808080")
        palette.setColor(QtGui.QPalette.Window, bg)
        palette.setColor(QtGui.QPalette.WindowText, text)
        palette.setColor(QtGui.QPalette.Base, QtGui.QColor("#121417"))
        palette.setColor(QtGui.QPalette.AlternateBase, panel)
        palette.setColor(QtGui.QPalette.ToolTipBase, panel)
        palette.setColor(QtGui.QPalette.ToolTipText, text)
        palette.setColor(QtGui.QPalette.Text, text)
        palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.Text, disabled)
        palette.setColor(QtGui.QPalette.Button, panel)
        palette.setColor(QtGui.QPalette.ButtonText, text)
        palette.setColor(QtGui.QPalette.Disabled, QtGui.QPalette.ButtonText, disabled)
        palette.setColor(QtGui.QPalette.BrightText, QtGui.QColor("#ff5c8a"))
        palette.setColor(QtGui.QPalette.Highlight, QtGui.QColor("#3a86ff"))
        palette.setColor(QtGui.QPalette.HighlightedText, QtGui.QColor("#ffffff"))
        self.setPalette(palette)

    def _build_ui(self):
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        vbox = QtWidgets.QVBoxLayout(central)

        # Connection panel
        conn_group = QtWidgets.QGroupBox("Connection")
        grid = QtWidgets.QGridLayout(conn_group)
        self.host_edit = QtWidgets.QLineEdit("127.0.0.1")
        self.port_edit = QtWidgets.QLineEdit("4444")
        self.connect_btn = QtWidgets.QPushButton("Connect")
        self.disconnect_btn = QtWidgets.QPushButton("Disconnect")
        self.disconnect_btn.setEnabled(False)
        grid.addWidget(QtWidgets.QLabel("Host"), 0, 0)
        grid.addWidget(self.host_edit, 0, 1)
        grid.addWidget(QtWidgets.QLabel("Port"), 0, 2)
        grid.addWidget(self.port_edit, 0, 3)
        grid.addWidget(self.connect_btn, 0, 4)
        grid.addWidget(self.disconnect_btn, 0, 5)
        vbox.addWidget(conn_group)

        # Quick actions
        quick = QtWidgets.QGroupBox("Quick Actions")
        qgrid = QtWidgets.QGridLayout(quick)
        self._add_action_button(qgrid, 0, 0, "Sys Info", lambda: self.run_cmd("sysinfo"))
        self._add_action_button(qgrid, 0, 1, "Processes", lambda: self.run_cmd("processes"))
        self._add_action_button(qgrid, 0, 2, "Screenshot", lambda: self.run_cmd("screenshot"))
        self._add_action_button(qgrid, 0, 3, "Net Info", lambda: self.run_cmd("netinfo"))
        self._add_action_button(qgrid, 0, 4, "Hardware", lambda: self.run_cmd("hardware"))
        vbox.addWidget(quick)

        # Files & Navigation
        files = QtWidgets.QGroupBox("Files & Navigation")
        fgrid = QtWidgets.QGridLayout(files)
        self._add_action_button(fgrid, 0, 0, "Browse Path", self._browse_path)
        self._add_action_button(fgrid, 0, 1, "List All (Path)", self._listall_path)
        self._add_action_button(fgrid, 0, 2, "Download File", self._download_file)
        self._add_action_button(fgrid, 0, 3, "Read File", self._read_file)
        self._add_action_button(fgrid, 0, 4, "Delete File", self._delete_file)
        self._add_action_button(fgrid, 0, 5, "Create File", self._create_file)
        self._add_action_button(fgrid, 0, 6, "Update File", self._update_file)
        self._add_action_button(fgrid, 1, 0, "Browse .", lambda: self.run_cmd("browse:."))
        self._add_action_button(fgrid, 1, 1, "List All .", lambda: self.run_cmd("listall:."))
        vbox.addWidget(files)

        # Command input
        cmd_group = QtWidgets.QGroupBox("Command")
        chbox = QtWidgets.QHBoxLayout(cmd_group)
        self.cmd_edit = QtWidgets.QLineEdit()
        self.send_btn = QtWidgets.QPushButton("Send")
        chbox.addWidget(self.cmd_edit, 1)
        chbox.addWidget(self.send_btn)
        vbox.addWidget(cmd_group)

        # Output + toolbar
        out_group = QtWidgets.QGroupBox("Output")
        out_v = QtWidgets.QVBoxLayout(out_group)
        tool = QtWidgets.QHBoxLayout()
        self.clear_btn = QtWidgets.QPushButton("Clear")
        self.save_btn = QtWidgets.QPushButton("Save...")
        self.set_dl_btn = QtWidgets.QPushButton("Set Download Dir...")
        self.set_ss_btn = QtWidgets.QPushButton("Set Screenshot Dir...")
        self.open_folder_btn = QtWidgets.QPushButton("Open Folder")
        tool.addWidget(self.clear_btn)
        tool.addWidget(self.save_btn)
        tool.addWidget(self.set_dl_btn)
        tool.addWidget(self.set_ss_btn)
        tool.addWidget(self.open_folder_btn)
        tool.addStretch()
        self.output = QtWidgets.QPlainTextEdit()
        self.output.setReadOnly(True)
        out_v.addLayout(tool)
        out_v.addWidget(self.output)
        vbox.addWidget(out_group)

        # Status bar
        self.status = QtWidgets.QStatusBar()
        self.setStatusBar(self.status)
        self._set_connected(False)

        # Wire signals
        self.connect_btn.clicked.connect(self.connect)
        self.disconnect_btn.clicked.connect(self.disconnect)
        self.send_btn.clicked.connect(self._send_input_command)
        self.clear_btn.clicked.connect(lambda: self.output.clear())
        self.save_btn.clicked.connect(self._save_output)
        self.set_dl_btn.clicked.connect(self._set_download_dir)
        self.set_ss_btn.clicked.connect(self._set_screenshot_dir)
        self.open_folder_btn.clicked.connect(self._open_download_dir)
        # Shortcuts
        QtWidgets.QShortcut(QtGui.QKeySequence("Ctrl+S"), self, self._save_output)

    def _add_action_button(self, layout, r, c, text, slot):
        btn = QtWidgets.QPushButton(text)
        btn.clicked.connect(slot)
        layout.addWidget(btn, r, c)
        return btn

    def _log(self, text):
        self.output.appendPlainText(text)
        self.output.verticalScrollBar().setValue(self.output.verticalScrollBar().maximum())

    def _set_connected(self, connected: bool):
        self.connect_btn.setEnabled(not connected)
        self.disconnect_btn.setEnabled(connected)
        self.status.showMessage("Connected" if connected else "Disconnected")

    def connect(self):
        host = self.host_edit.text().strip()
        try:
            port = int(self.port_edit.text().strip())
        except ValueError:
            QtWidgets.QMessageBox.critical(self, "Error", "Port must be an integer")
            return
        self.client = RemoteAccessClient(host, port)
        ok = self.client.connect()
        if ok:
            self._log(f"[+] Connected to {host}:{port}")
            self._set_connected(True)
        else:
            self.client = None
            self._log("[!] Connection failed")

    def disconnect(self):
        if self.client:
            try:
                self.client.close()
            except:
                pass
            self.client = None
        self._set_connected(False)
        self._log("[*] Disconnected")

    def _send_input_command(self):
        cmd = self.cmd_edit.text().strip()
        if not cmd:
            return
        self.run_cmd(cmd)

    # Command runners and prompts
    def run_cmd(self, command):
        if not self.client:
            QtWidgets.QMessageBox.warning(self, "Not connected", "Please connect first.")
            return
        self._log(f"> {command}")
        # Create worker and thread
        thread = QtCore.QThread(self)
        worker = CommandWorker(self.client, command, self.current_dir)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(lambda result: self._on_command_result(command, result, thread, worker))
        worker.error.connect(lambda err: self._on_command_result(command, err, thread, worker))
        thread.start()

    def _on_command_result(self, command, result, thread, worker):
        self._log(result)
        # Update current_dir on successful browse
        if command.startswith("browse:") and not str(result).startswith("Error"):
            path = command[7:]
            if path == "..":
                self.current_dir = os.path.dirname(self.current_dir) if self.current_dir != "." else "."
            elif path and path != ".":
                self.current_dir = path if os.path.isabs(path) else os.path.join(self.current_dir, path)
        thread.quit()
        thread.wait()
        worker.deleteLater()

    def _browse_path(self):
        path, ok = QtWidgets.QInputDialog.getText(self, "Browse", "Enter path to browse (use '.' for current):")
        if ok and path:
            self.run_cmd(f"browse:{path}")

    def _listall_path(self):
        path, ok = QtWidgets.QInputDialog.getText(self, "List All", "Enter path to list recursively:")
        if ok and path:
            self.run_cmd(f"listall:{path}")

    def _download_file(self):
        path, ok = QtWidgets.QInputDialog.getText(self, "Download", "Enter file path to download:")
        if ok and path:
            self.run_cmd(f"download:{path}")

    def _read_file(self):
        path, ok = QtWidgets.QInputDialog.getText(self, "Read File", "Enter file path to read:")
        if ok and path:
            self.run_cmd(f"readfile:{path}")

    def _delete_file(self):
        path, ok = QtWidgets.QInputDialog.getText(self, "Delete File", "Enter file path to delete:")
        if ok and path:
            self.run_cmd(f"deletefile:{path}")

    def _create_file(self):
        filepath, ok = QtWidgets.QInputDialog.getText(self, "Create File", "Enter file path to create (remote):")
        if not ok or not filepath:
            return
        content = self._multiline_dialog("Create File Content")
        if content is None:
            return
        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        self.run_cmd(f"createfile:{filepath}:{encoded}")

    def _update_file(self):
        filepath, ok = QtWidgets.QInputDialog.getText(self, "Update File", "Enter existing file path to update (remote):")
        if not ok or not filepath:
            return
        content = self._multiline_dialog("Update File Content")
        if content is None:
            return
        encoded = base64.b64encode(content.encode("utf-8")).decode("utf-8")
        self.run_cmd(f"updatefile:{filepath}:{encoded}")

    def _keypress(self):
        key, ok = QtWidgets.QInputDialog.getText(self, "Keypress", "Enter key or combination (e.g., enter, ctrl+c):")
        if not ok or not key:
            return
        self.run_cmd(f"keypress:{key}")

    def _cmd_shell(self):
        cmd = self._multiline_dialog("Shell Command (one-liners supported)")
        if cmd is None:
            return
        cmd_line = " ".join(line.strip() for line in cmd.splitlines() if line.strip())
        if not cmd_line:
            return
        self.run_cmd(f"cmd:{cmd_line}")

    def _multiline_dialog(self, title):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle(title)
        layout = QtWidgets.QVBoxLayout(dlg)
        text = QtWidgets.QTextEdit()
        layout.addWidget(text)
        btns = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        layout.addWidget(btns)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            return text.toPlainText()
        return None

    # Output & directories helpers
    def _save_output(self):
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Save Output", "", "Text Files (*.txt);;All Files (*.*)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.output.toPlainText())
            self._log(f"Output saved to {path}")
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "Error", f"Failed to save: {e}")

    def _set_download_dir(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Download Directory", self.client.download_dir if self.client else os.getcwd())
        if not d:
            return
        if self.client:
            self.client.download_dir = d
        self._log(f"Download directory set to: {d}")

    def _set_screenshot_dir(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Screenshot Directory", self.client.screenshot_dir if self.client else os.getcwd())
        if not d:
            return
        if self.client:
            self.client.screenshot_dir = d
        self._log(f"Screenshot directory set to: {d}")

    def _open_download_dir(self):
        d = self.client.download_dir if self.client else os.getcwd()
        try:
            if sys.platform.startswith("win"):
                os.startfile(d)
            elif sys.platform == "darwin":
                subprocess.call(["open", d])
            else:
                subprocess.call(["xdg-open", d])
        except Exception as e:
            self._log(f"Error opening folder: {e}")

def main():
    # Prefer Qt GUI; fallback to existing Tkinter GUI if Qt is not available
    if QtWidgets:
        app = QtWidgets.QApplication(sys.argv)
        win = RemoteAccessWindow()
        win.show()
        sys.exit(app.exec_() if QT_BINDING == "PyQt5" else app.exec())
    else:
        root = tk.Tk()
        RemoteAccessGUI(root)
        root.mainloop()

if __name__ == "__main__":
    main()