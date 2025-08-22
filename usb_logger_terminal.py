import wmi
from datetime import datetime

LOG_FILE = "logged_activity.log"

def log_event(event_type, device_name, device_id):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"{timestamp} | {event_type} | Name: {device_name} | ID: {device_id}\n"
    with open(LOG_FILE, "a") as log:
        log.write(log_entry)
    print(log_entry, end="")

def main():
    c = wmi.WMI()
    print("Listening for USB events... (Press Ctrl+C to stop)")

    watcher_insert = c.watch_for(
        notification_type="Creation",
        wmi_class="Win32_PnPEntity"
    )
    watcher_remove = c.watch_for(
        notification_type="Deletion",
        wmi_class="Win32_PnPEntity"
    )
    try:
        while True:
            try:
                inserted = watcher_insert(timeout_ms=500)
                if inserted and "USB" in inserted.Caption:
                    log_event("USB Inserted", inserted.Caption, inserted.DeviceID)
            except wmi.x_wmi_timed_out:
                pass

            try:
                removed = watcher_remove(timeout_ms=500)
                if removed and "USB" in removed.Caption:
                    log_event("USB Removed", removed.Caption, removed.DeviceID)
            except wmi.x_wmi_timed_out:
                pass
    except KeyboardInterrupt:
        print("\nStopped monitoring.")

if __name__ == "__main__":
    main()