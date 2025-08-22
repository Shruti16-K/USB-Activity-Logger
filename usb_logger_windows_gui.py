import pythoncom
import wmi
from datetime import datetime
import tkinter as tk
from tkinter import scrolledtext, filedialog
import threading
import csv
import queue

LOG_FILE = "usb_activity_windows.log"
CSV_FILE = "usb_activity_windows.csv"

# Fresh session: clear old logs and write CSV header
open(LOG_FILE, "w", encoding="utf-8").close()
with open(CSV_FILE, "w", newline="", encoding="utf-8") as cf:
    csv.writer(cf).writerow(["Timestamp", "Event", "DeviceName", "DeviceID"])
    
monitoring = False
worker = None
message_queue = queue.Queue()

def push_gui(msg: str):
    message_queue.put(msg if msg.endswith("\n") else (msg + "\n"))

def log_event(event_type, device_name, device_id):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] | {event_type} | {device_name} | {device_id}\n"

    # Write to .log file
    with open(LOG_FILE, "a", encoding="utf-8") as lf:
        lf.write(line)

    # Write to .csv file
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as cf:
        csv.writer(cf).writerow([ts, event_type, device_name, device_id])

    push_gui(line.rstrip())

def monitor_usb():
    """Runs in background thread; posts messages to queue; handles COM cleanly."""
    pythoncom.CoInitialize()
    try:
        c = wmi.WMI()

        # Watch entity creation/deletion directly so we get Caption/DeviceID without extra queries
        watcher_insert = c.watch_for(notification_type="Creation", wmi_class="Win32_PnPEntity")
        watcher_remove = c.watch_for(notification_type="Deletion", wmi_class="Win32_PnPEntity")

        while monitoring:
            try:
                ins = watcher_insert(timeout_ms=500)
                if ins:
                    # Only log USB-class devices
                    name = getattr(ins, "Caption", "") or ""
                    devid = getattr(ins, "DeviceID", "") or ""
                    pnpid = getattr(ins, "PNPDeviceID", "") or ""
                    if pnpid.startswith("USB\\") or "USB" in name.upper():
                        log_event("USB Inserted", name, devid)
            except wmi.x_wmi_timed_out:
                pass
            except Exception as e:
                push_gui(f"Error(insert): {e}")

            try:
                rem = watcher_remove(timeout_ms=500)
                if rem:
                    name = getattr(rem, "Caption", "") or ""
                    devid = getattr(rem, "DeviceID", "") or ""
                    pnpid = getattr(rem, "PNPDeviceID", "") or ""
                    if pnpid.startswith("USB\\") or "USB" in name.upper():
                        # We still have the properties on the event object, so no query-after-removal
                        log_event("USB Removed", name, devid)
            except wmi.x_wmi_timed_out:
                pass
            except Exception as e:
                push_gui(f"Error(remove): {e}")
    finally:
        pythoncom.CoUninitialize()

def start_monitoring(gui_output):
    global monitoring, worker
    if monitoring:
        push_gui("Already monitoring.")
        return
    monitoring = True
    worker = threading.Thread(target=monitor_usb, daemon=True)
    worker.start()
    gui_output.insert(tk.END, "Monitoring started...\n")
    gui_output.see(tk.END)

def stop_monitoring(gui_output):
    global monitoring, worker
    if not monitoring:
        gui_output.insert(tk.END, "Monitoring already stopped.\n")
        gui_output.see(tk.END)
        return
    monitoring = False
    if worker and worker.is_alive():
        worker.join(timeout=2.0)
    gui_output.insert(tk.END, "Monitoring stopped.\n")
    gui_output.see(tk.END)

def export_logs():
    from tkinter import messagebox
    path = filedialog.asksaveasfilename(defaultextension=".log",
                                        filetypes=[("Log Files", "*.log"), ("All Files", "*.*")])
    if path:
        try:
            with open(LOG_FILE, "r", encoding="utf-8") as src, open(path, "w", encoding="utf-8") as dst:
                dst.write(src.read())
            messagebox.showinfo("Export", "Logs exported successfully.")
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

# Update the GUI with messages from the queue
def update_gui(gui_output):
    try:
        while True:
            msg = message_queue.get_nowait()
            gui_output.insert(tk.END, msg + ("\n" if not msg.endswith("\n") else ""))
            gui_output.see(tk.END)
    except queue.Empty:
        pass
    gui_output.after(300, update_gui, gui_output)

# Build the GUI
def build_gui():
    root = tk.Tk()
    root.title("USB Activity Logger")
    root.geometry("820x480")

    output = scrolledtext.ScrolledText(root, wrap=tk.WORD, width=100, height=22)
    output.pack(padx=10, pady=10, fill="both", expand=True)

    btns = tk.Frame(root)
    btns.pack(pady=6)

    tk.Button(btns, text="Start Monitoring", command=lambda: start_monitoring(output)).grid(row=0, column=0, padx=6)
    tk.Button(btns, text="Stop Monitoring", command=lambda: stop_monitoring(output)).grid(row=0, column=1, padx=6)
    tk.Button(btns, text="Export Logs", command=export_logs).grid(row=0, column=2, padx=6)

    def on_close():
        stop_monitoring(output)
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    update_gui(output)
    root.mainloop()

# Start the GUI
if __name__ == "__main__":
    build_gui()

