"""
Auto Clicker for Windows
Records mouse clicks and movements, then replays the sequence at a set interval.

Dependencies:
    pip install pynput

Run:
    python autoclicker.py

Author: Hubert Jabloniec
"""

import threading
import time
import tkinter as tk
from tkinter import messagebox

try:
    from pynput import mouse
    from pynput.mouse import Button, Controller
except ImportError:
    raise SystemExit(
        "Missing dependency 'pynput'. Install it with:\n\n    pip install pynput\n"
    )


class AutoClicker:
    def __init__(self, root):
        self.root = root
        self.root.title("Auto Clicker")
        self.root.geometry("360x420")
        self.root.resizable(False, False)

        # State
        self.events = []            # recorded events: (delay, type, data)
        self.recording = False
        self.replaying = False
        self.record_listener = None
        self.replay_thread = None
        self.replay_stop = threading.Event()
        self.mouse_ctrl = Controller()
        self._last_event_time = None

        self._build_ui()

    # ---------- UI ----------
    def _build_ui(self):
        pad = {"padx": 10, "pady": 6}

        title = tk.Label(self.root, text="Auto Clicker", font=("Segoe UI", 16, "bold"))
        title.pack(pady=(14, 4))

        # Recording controls
        rec_frame = tk.LabelFrame(self.root, text="Recording", font=("Segoe UI", 10))
        rec_frame.pack(fill="x", **pad)

        self.record_btn = tk.Button(
            rec_frame, text="● Record", width=14, command=self.start_recording,
            bg="#e74c3c", fg="white", font=("Segoe UI", 10, "bold")
        )
        self.record_btn.grid(row=0, column=0, padx=8, pady=8)

        self.stop_record_btn = tk.Button(
            rec_frame, text="■ Stop Record", width=14, command=self.stop_recording,
            state="disabled", font=("Segoe UI", 10)
        )
        self.stop_record_btn.grid(row=0, column=1, padx=8, pady=8)

        # Frequency
        freq_frame = tk.LabelFrame(self.root, text="Replay Interval", font=("Segoe UI", 10))
        freq_frame.pack(fill="x", **pad)

        tk.Label(freq_frame, text="Repeat every").grid(row=0, column=0, padx=(8, 4), pady=8)
        self.freq_var = tk.StringVar(value="5")
        self.freq_entry = tk.Entry(freq_frame, textvariable=self.freq_var, width=8, justify="center")
        self.freq_entry.grid(row=0, column=1, padx=4, pady=8)
        tk.Label(freq_frame, text="seconds").grid(row=0, column=2, padx=(4, 8), pady=8)

        # Playback controls
        play_frame = tk.LabelFrame(self.root, text="Playback", font=("Segoe UI", 10))
        play_frame.pack(fill="x", **pad)

        self.start_btn = tk.Button(
            play_frame, text="▶ Start", width=14, command=self.start_replay,
            bg="#27ae60", fg="white", font=("Segoe UI", 10, "bold")
        )
        self.start_btn.grid(row=0, column=0, padx=8, pady=8)

        self.stop_btn = tk.Button(
            play_frame, text="■ Stop", width=14, command=self.stop_replay,
            state="disabled", font=("Segoe UI", 10)
        )
        self.stop_btn.grid(row=0, column=1, padx=8, pady=8)

        # Status
        self.status_var = tk.StringVar(value="Ready. Record a sequence to begin.")
        status = tk.Label(
            self.root, textvariable=self.status_var, fg="#555",
            wraplength=330, justify="center", font=("Segoe UI", 9)
        )
        status.pack(pady=(10, 6))

        self.count_var = tk.StringVar(value="Recorded events: 0")
        tk.Label(self.root, textvariable=self.count_var, fg="#888",
                 font=("Segoe UI", 9)).pack()

    # ---------- Recording ----------
    def start_recording(self):
        if self.replaying:
            messagebox.showwarning("Busy", "Stop playback before recording.")
            return
        self.events = []
        self.recording = True
        self._last_event_time = time.time()

        self.record_btn.config(state="disabled")
        self.stop_record_btn.config(state="normal")
        self.start_btn.config(state="disabled")
        self.status_var.set("Recording... move the mouse and click. Press Stop Record when done.")

        # Listen for both movement and clicks
        self.record_listener = mouse.Listener(
            on_click=self._on_click,
            on_move=self._on_move
        )
        self.record_listener.start()

    def _time_delta(self):
        now = time.time()
        delta = now - self._last_event_time
        self._last_event_time = now
        return delta

    def _on_move(self, x, y):
        if not self.recording:
            return
        # Throttle moves so we don't store thousands of points
        self.events.append((self._time_delta(), "move", (x, y)))
        self._update_count()

    def _on_click(self, x, y, button, pressed):
        if not self.recording:
            return
        self.events.append((self._time_delta(), "click", (x, y, button, pressed)))
        self._update_count()

    def _update_count(self):
        self.root.after(0, lambda: self.count_var.set(f"Recorded events: {len(self.events)}"))

    def stop_recording(self):
        self.recording = False
        if self.record_listener:
            self.record_listener.stop()
            self.record_listener = None

        self.record_btn.config(state="normal")
        self.stop_record_btn.config(state="disabled")
        self.start_btn.config(state="normal" if self.events else "disabled")
        self.status_var.set(f"Saved {len(self.events)} events. Set an interval and press Start.")

    # ---------- Playback ----------
    def start_replay(self):
        if not self.events:
            messagebox.showwarning("No recording", "Record a sequence first.")
            return
        try:
            interval = float(self.freq_var.get())
            if interval < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid interval", "Enter a valid number of seconds.")
            return

        self.replaying = True
        self.replay_stop.clear()

        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.record_btn.config(state="disabled")
        self.status_var.set(f"Replaying every {interval}s. Press Stop to end.")

        self.replay_thread = threading.Thread(
            target=self._replay_loop, args=(interval,), daemon=True
        )
        self.replay_thread.start()

    def _replay_loop(self, interval):
        cycle = 0
        while not self.replay_stop.is_set():
            cycle += 1
            self.root.after(0, lambda c=cycle: self.status_var.set(
                f"Replaying (cycle {c}). Press Stop to end."))
            self._play_once()
            if self.replay_stop.is_set():
                break
            # Wait the interval, but stay responsive to Stop
            waited = 0.0
            step = 0.05
            while waited < interval and not self.replay_stop.is_set():
                time.sleep(step)
                waited += step

        self.root.after(0, self._replay_finished_ui)

    def _play_once(self):
        for delay, etype, data in self.events:
            if self.replay_stop.is_set():
                return
            # Reproduce original timing between events
            if delay > 0:
                waited = 0.0
                step = 0.02
                while waited < delay and not self.replay_stop.is_set():
                    time.sleep(min(step, delay - waited))
                    waited += step
            if etype == "move":
                x, y = data
                self.mouse_ctrl.position = (x, y)
            elif etype == "click":
                x, y, button, pressed = data
                self.mouse_ctrl.position = (x, y)
                if pressed:
                    self.mouse_ctrl.press(button)
                else:
                    self.mouse_ctrl.release(button)

    def _replay_finished_ui(self):
        self.replaying = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.record_btn.config(state="normal")
        self.status_var.set("Stopped. Ready.")

    def stop_replay(self):
        self.replay_stop.set()
        self.status_var.set("Stopping...")


def main():
    root = tk.Tk()
    AutoClicker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
