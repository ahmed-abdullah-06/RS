# ============================================================
#  R.S. - Red Shirt AI Assistant
#  tray.py — System tray icon & background runner
#  Run with: pythonw tray.py  (no terminal window)
#       or : python tray.py   (with terminal, for testing)
# ============================================================

import pystray
from pystray import MenuItem as item
from PIL import Image, ImageDraw
import threading
import subprocess
import sys
import os
import requests
import webbrowser
import time

# ── Flask server URL ─────────────────────────────────────────
SERVER_URL = "http://localhost:5000"

# ── Global variables ─────────────────────────────────────────
server_process = None
tray_icon      = None


# ============================================================
#  CREATE RS TRAY ICON
# ============================================================

def create_icon():
    """Creates a red circle icon — RGB mode for Windows compatibility"""
    img  = Image.new("RGB", (64, 64), (20, 20, 20))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4,  4,  60, 60], fill=(220, 30, 30))
    draw.ellipse([18, 18, 46, 46], fill=(160,  0,  0))
    draw.ellipse([22, 22, 42, 42], fill=(220, 30, 30))
    return img


# ============================================================
#  START FLASK SERVER
# ============================================================

def start_server():
    """Starts RS Flask server silently in background"""
    global server_process
    try:
        rs_dir      = os.path.dirname(os.path.abspath(__file__))
        server_path = os.path.join(rs_dir, "server.py")

        # pythonw = no console window at all
        python_exe = sys.executable.replace("python.exe", "pythonw.exe")
        if not os.path.exists(python_exe):
            python_exe = sys.executable  # fallback to python.exe

        server_process = subprocess.Popen(
            [python_exe, server_path],
            cwd              = rs_dir,
            stdout           = subprocess.PIPE,
            stderr           = subprocess.PIPE,
            creationflags    = subprocess.CREATE_NO_WINDOW
        )
        print("✅ RS server started")
    except Exception as e:
        print(f"❌ Server error: {e}")


# ============================================================
#  SERVER CHECK
# ============================================================

def is_server_running():
    try:
        r = requests.get(f"{SERVER_URL}/ping", timeout=2)
        return r.status_code == 200
    except:
        return False


# ============================================================
#  QUICK COMMAND SENDER
# ============================================================

def send_command(command):
    try:
        requests.post(f"{SERVER_URL}/chat",
                      json={"message": command}, timeout=5)
    except:
        pass


# ============================================================
#  MENU ACTIONS
# ============================================================

def open_dashboard(icon, i):
    webbrowser.open(f"{SERVER_URL}/mobile")

def open_mobile(icon, i):
    webbrowser.open(f"{SERVER_URL}/mobile")

def quick_time(icon, i):
    send_command("time")

def quick_browser(icon, i):
    send_command("open chrome")

def restart_server(icon, i):
    global server_process
    if server_process:
        server_process.kill()
    threading.Thread(target=start_server, daemon=True).start()
    icon.title = "RS - Restarting..."
    time.sleep(3)
    icon.title = "RS - Red Shirt AI" if is_server_running() else "RS - Offline"

def check_status(icon, i):
    if is_server_running():
        icon.title = "RS - Online ✅"
    else:
        icon.title = "RS - Offline ❌"

def quit_rs(icon, i):
    global server_process
    if server_process:
        server_process.kill()
    icon.stop()


# ============================================================
#  BUILD MENU
# ============================================================

def build_menu():
    return pystray.Menu(
        item("🔴 RS — Red Shirt AI",   lambda i, it: None, enabled=False),
        pystray.Menu.SEPARATOR,
        item("📊 Open Dashboard",      open_dashboard),
        item("📱 Mobile Control",      open_mobile),
        pystray.Menu.SEPARATOR,
        item("⚡ Quick: Time",          quick_time),
        item("🌐 Quick: Open Browser",  quick_browser),
        pystray.Menu.SEPARATOR,
        item("🔄 Restart Server",      restart_server),
        item("📡 Check Status",        check_status),
        pystray.Menu.SEPARATOR,
        item("❌ Quit RS",              quit_rs),
    )


# ============================================================
#  MAIN
# ============================================================

def run_tray():
    """Starts RS tray — call this to launch RS"""
    global tray_icon

    print("🔴 Starting RS...")

    # Start server in background
    threading.Thread(target=start_server, daemon=True).start()
    time.sleep(3)

    status = "✅ Online" if is_server_running() else "⚠️  Starting..."
    print(f"   Server: {status}")

    # Build and run tray
    tray_icon = pystray.Icon(
        name  = "RS_RedShirt",
        icon  = create_icon(),
        title = "RS - Red Shirt AI",
        menu  = build_menu()
    )

    print("✅ RS running in system tray")
    print("   Right-click red icon in taskbar tray")
    print("   If hidden: click ^ arrow in taskbar")

    tray_icon.run()  # Blocks here — this is correct for tray apps


# ============================================================
#  ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_tray()