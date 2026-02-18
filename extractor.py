import os
import json
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import pytesseract

# CONFIGURATION
IMAGE_DIR = "./data/raw"
OUTPUT_FILE = "./data/ground_truth.json"

class LabelerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("KYC Ground Truth Generator")
        self.images = [f for f in os.listdir(IMAGE_DIR) if f.lower().endswith(('png', 'jpg', 'jpeg'))]
        self.current_idx = 0
        self.results = {}

        # UI Setup
        self.img_label = tk.Label(root)
        self.img_label.pack(side="left")

        self.form_frame = tk.Frame(root)
        self.form_frame.pack(side="right", padx=20)

        tk.Label(self.form_frame, text="Name:").grid(row=0, column=0)
        self.name_entry = tk.Entry(self.form_frame)
        self.name_entry.grid(row=0, column=1)

        tk.Label(self.form_frame, text="DOB:").grid(row=1, column=0)
        self.dob_entry = tk.Entry(self.form_frame)
        self.dob_entry.grid(row=1, column=1)

        tk.Label(self.form_frame, text="ID Number:").grid(row=2, column=0)
        self.id_entry = tk.Entry(self.form_frame)
        self.id_entry.grid(row=2, column=1)

        self.save_btn = tk.Button(self.form_frame, text="Save & Next", command=self.save_data)
        self.save_btn.grid(row=3, columnspan=2, pady=10)

        self.load_image()

    def load_image(self):
        if self.current_idx >= len(self.images):
            self.finish()
            return

        img_path = os.path.join(IMAGE_DIR, self.images[self.current_idx])
        img = Image.open(img_path)
        img.thumbnail((500, 500))
        self.photo = ImageTk.PhotoImage(img)
        self.img_label.config(image=self.photo)

        # Optional: Auto-suggest using Tesseract
        raw_text = pytesseract.image_to_string(img)
        print(f"Pre-scanning {self.images[self.current_idx]}...")
        # Clear entries for next image
        self.name_entry.delete(0, tk.END)
        self.dob_entry.delete(0, tk.END)
        self.id_entry.delete(0, tk.END)

    def save_data(self):
        filename = self.images[self.current_idx]
        self.results[filename] = {
            "name": self.name_entry.get(),
            "dob": self.dob_entry.get(),
            "id_number": self.id_entry.get()
        }
        self.current_idx += 1
        self.load_image()

    def finish(self):
        with open(OUTPUT_FILE, 'w') as f:
            json.dump(self.results, f, indent=4)
        print(f"Done! Ground truth saved to {OUTPUT_FILE}")
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = LabelerApp(root)
    root.mainloop()