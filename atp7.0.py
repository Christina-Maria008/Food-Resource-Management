import math
import tkinter as tk
from dataclasses import dataclass, field
from tkinter import messagebox, ttk
from typing import Dict, List, Optional, Tuple


# Reference origin: Thiruvananthapuram City Center (8.4855° N, 76.9492° E) -> (0.0, 0.0) km
ORIGIN_LAT = 8.4855
ORIGIN_LON = 76.9492

# Approximate (lat, lon) coordinates for the requested localities in Thiruvananthapuram district
LOCATION_COORDS: Dict[str, Tuple[float, float]] = {
    "Varkala": (8.7333, 76.7167),
    "Neyyattinkara": (8.3985, 77.0859),
    "Nedumangad": (8.6027, 77.0014),
    "Attingal": (8.6985, 76.8138),
    "Alamcode": (8.5030, 76.9520),
    "Kattakada": (8.5025, 77.0748),
    "Kilimanoor": (8.7707, 76.8836),
    "Kaniyapuram": (8.5840, 76.8519),
    "Kalliyoor": (8.4327, 77.0000),
    "Kudappanakkunnu": (8.5514, 76.9608),
    "Vattiyoorkavu": (8.5239, 76.9871),
    "Venganoor": (8.3964, 77.0034),
    "Sreekaryam": (8.5488, 76.9173),
    "Uliyazhathura": (8.5817, 76.9224),
    "Veiloor": (8.6264, 76.8288),
    "Pallippuram": (8.6000, 76.8500),
}


def latlon_to_xy_km(lat: float, lon: float) -> Tuple[float, float]:
    """Convert (lat, lon) to local (X_km East/West, Y_km North/South) from ORIGIN."""
    x_km = (lon - ORIGIN_LON) * 111.32 * math.cos(math.radians(ORIGIN_LAT))
    y_km = (lat - ORIGIN_LAT) * 110.57
    return round(x_km, 2), round(y_km, 2)


LOCALITY_GRID_KM: Dict[str, Tuple[float, float]] = {
    place: latlon_to_xy_km(lat, lon) for place, (lat, lon) in LOCATION_COORDS.items()
}


@dataclass
class FoodDonor:
    name: str
    donor_type: str  # "Hotel" or "Hostel"
    food_item: str
    quantity_kg: float
    x: float
    y: float
    remaining_kg: float = field(init=False)

    def __post_init__(self):
        self.remaining_kg = self.quantity_kg


@dataclass
class RecipientHome:
    name: str
    home_type: str  # "Orphanage" or "Old Age Home"
    needed_kg: float
    x: float
    y: float
    remaining_needed_kg: float = field(init=False)

    def __post_init__(self):
        self.remaining_needed_kg = self.needed_kg


@dataclass
class DeliveryTeam:
    team_name: str
    x: float
    y: float
    status: str = "Available"


@dataclass
class AllocationRecord:
    donor_name: str
    recipient_name: str
    team_name: str
    food_item: str
    delivered_kg: float
    total_distance: float
    donor_xy: Tuple[float, float]
    rec_xy: Tuple[float, float]


def euclidean_distance(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.hypot(x2 - x1, y2 - y1)


class FoodResourceApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Food Resource & Surplus Allocation System")
        self.root.geometry("1240x780")
        self.root.minsize(1020, 680)

        self.donors: List[FoodDonor] = []
        self.recipients: List[RecipientHome] = []
        self.teams: List[DeliveryTeam] = []
        self.allocations: List[AllocationRecord] = []

        self.selected_location_var = tk.StringVar(value="Sreekaryam")
        self.active_target_var = tk.StringVar(value="Donor")  # "Donor", "Recipient", or "Team"

        # Grid viewport bounds in km (centered around Thiruvananthapuram region)
        self.x_min, self.x_max = -30.0, 20.0
        self.y_min, self.y_max = -15.0, 35.0

        self._build_ui()
        self._apply_selected_location_to_active_form()
        self._refresh_all_views()

    def _build_ui(self):
        style = ttk.Style()
        style.theme_use("clam")

        header = ttk.Frame(self.root, padding=(16, 10))
        header.pack(fill=tk.X)

        ttk.Label(
            header,
            text="Food Resource Management & Nearby Delivery Allocation",
            font=("Segoe UI", 15, "bold"),
        ).pack(side=tk.LEFT)

        ttk.Button(
            header,
            text="Run Auto-Allocation",
            command=self.allocate_resources,
        ).pack(side=tk.RIGHT, padx=(8, 0))

        ttk.Button(
            header,
            text="Release All Teams",
            command=self.release_all_teams,
        ).pack(side=tk.RIGHT)

        # --- Location Selector Bar ---
        loc_bar = ttk.LabelFrame(self.root, text="Location Selector (2D km Grid)", padding=(12, 8))
        loc_bar.pack(fill=tk.X, padx=16, pady=(0, 6))

        ttk.Label(loc_bar, text="Select Location:").pack(side=tk.LEFT, padx=(0, 6))
        self.location_combo = ttk.Combobox(
            loc_bar,
            textvariable=self.selected_location_var,
            values=list(LOCALITY_GRID_KM.keys()),
            state="readonly",
            width=20,
        )
        self.location_combo.pack(side=tk.LEFT)
        self.location_combo.bind("<<ComboboxSelected>>", self._on_location_changed)

        self.coord_readout_var = tk.StringVar()
        ttk.Label(loc_bar, textvariable=self.coord_readout_var, font=("Segoe UI", 9, "bold")).pack(
            side=tk.LEFT, padx=(14, 14)
        )

        ttk.Label(loc_bar, text="Fill into:").pack(side=tk.LEFT, padx=(0, 4))
        ttk.Combobox(
            loc_bar,
            textvariable=self.active_target_var,
            values=["Donor", "Recipient", "Team"],
            state="readonly",
            width=11,
        ).pack(side=tk.LEFT)

        ttk.Button(
            loc_bar,
            text="Use Selected Location (X, Y)",
            command=self._apply_selected_location_to_active_form,
        ).pack(side=tk.LEFT, padx=(8, 0))

        # --- Main Notebook ---
        notebook = ttk.Notebook(self.root, padding=10)
        notebook.pack(fill=tk.BOTH, expand=True)

        self.tab_entries = ttk.Frame(notebook, padding=8)
        self.tab_map = ttk.Frame(notebook, padding=8)
        self.tab_teams = ttk.Frame(notebook, padding=8)
        self.tab_allocations = ttk.Frame(notebook, padding=8)

        notebook.add(self.tab_entries, text="1. Enter Food & Home Needs")
        notebook.add(self.tab_map, text="2. 2D km Grid Map")
        notebook.add(self.tab_teams, text="3. Delivery Teams")
        notebook.add(self.tab_allocations, text="4. Allocations & Dispatch")

        self._build_entries_tab()
        self._build_map_tab()
        self._build_teams_tab()
        self._build_allocations_tab()

        self.status_var = tk.StringVar(
            value="Select a locality or click the 2D km grid to set (X, Y) coordinates, then add entries."
        )
        status_bar = ttk.Label(
            self.root,
            textvariable=self.status_var,
            relief=tk.SUNKEN,
            anchor=tk.W,
            padding=(12, 5),
        )
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def _build_entries_tab(self):
        top_pane = ttk.Frame(self.tab_entries)
        top_pane.pack(fill=tk.X)
        top_pane.columnconfigure(0, weight=1)
        top_pane.columnconfigure(1, weight=1)

        # --- Donor Form (Hotels & Hostels) ---
        donor_box = ttk.LabelFrame(
            top_pane, text="Excess Food from Hotel / Hostel", padding=10
        )
        donor_box.grid(row=0, column=0, sticky="nsew", padx=(0, 8), pady=(0, 10))

        self.donor_name_var = tk.StringVar()
        self.donor_type_var = tk.StringVar(value="Hotel")
        self.donor_food_var = tk.StringVar()
        self.donor_qty_var = tk.StringVar()
        self.donor_x_var = tk.StringVar()
        self.donor_y_var = tk.StringVar()

        self._add_labeled_entry(donor_box, "Name:", self.donor_name_var, 0, 0)
        ttk.Label(donor_box, text="Type:").grid(row=0, column=2, sticky=tk.W, padx=(10, 4))
        ttk.Combobox(
            donor_box,
            textvariable=self.donor_type_var,
            values=["Hotel", "Hostel"],
            state="readonly",
            width=12,
        ).grid(row=0, column=3, sticky=tk.W)

        self._add_labeled_entry(donor_box, "Food Item:", self.donor_food_var, 1, 0)
        self._add_labeled_entry(donor_box, "Excess (kg):", self.donor_qty_var, 1, 2)

        self._add_labeled_entry(donor_box, "X (km):", self.donor_x_var, 2, 0)
        self._add_labeled_entry(donor_box, "Y (km):", self.donor_y_var, 2, 2)

        btn_row_d = ttk.Frame(donor_box)
        btn_row_d.grid(row=3, column=0, columnspan=4, sticky=tk.E, pady=(8, 0))
        ttk.Button(
            btn_row_d, text="Delete Selected", command=self.delete_selected_donor
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            btn_row_d, text="Submit Excess Food", command=self.add_donor
        ).pack(side=tk.LEFT)

        # --- Recipient Form (Orphanage / Old Age Home) ---
        rec_box = ttk.LabelFrame(
            top_pane, text="Food Needed by Orphanage / Old Age Home", padding=10
        )
        rec_box.grid(row=0, column=1, sticky="nsew", padx=(8, 0), pady=(0, 10))

        self.rec_name_var = tk.StringVar()
        self.rec_type_var = tk.StringVar(value="Orphanage")
        self.rec_qty_var = tk.StringVar()
        self.rec_x_var = tk.StringVar()
        self.rec_y_var = tk.StringVar()

        self._add_labeled_entry(rec_box, "Home Name:", self.rec_name_var, 0, 0)
        ttk.Label(rec_box, text="Type:").grid(row=0, column=2, sticky=tk.W, padx=(10, 4))
        ttk.Combobox(
            rec_box,
            textvariable=self.rec_type_var,
            values=["Orphanage", "Old Age Home"],
            state="readonly",
            width=14,
        ).grid(row=0, column=3, sticky=tk.W)

        self._add_labeled_entry(rec_box, "Needed (kg):", self.rec_qty_var, 1, 0)
        self._add_labeled_entry(rec_box, "X (km):", self.rec_x_var, 2, 0)
        self._add_labeled_entry(rec_box, "Y (km):", self.rec_y_var, 2, 2)

        btn_row_r = ttk.Frame(rec_box)
        btn_row_r.grid(row=3, column=0, columnspan=4, sticky=tk.E, pady=(8, 0))
        ttk.Button(
            btn_row_r, text="Delete Selected", command=self.delete_selected_recipient
        ).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Button(
            btn_row_r, text="Submit Food Request", command=self.add_recipient
        ).pack(side=tk.LEFT)

        # --- Tables ---
        tables_pane = ttk.Frame(self.tab_entries)
        tables_pane.pack(fill=tk.BOTH, expand=True)
        tables_pane.columnconfigure(0, weight=1)
        tables_pane.columnconfigure(1, weight=1)
        tables_pane.rowconfigure(0, weight=1)

        donor_table_frame = ttk.LabelFrame(
            tables_pane, text="Submitted Excess Food (Hotels & Hostels)", padding=6
        )
        donor_table_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        self.donor_tree = ttk.Treeview(
            donor_table_frame,
            columns=("name", "type", "food", "rem", "loc"),
            show="headings",
            height=9,
        )
        for col, text, w in [
            ("name", "Name", 140),
            ("type", "Type", 75),
            ("food", "Food Item", 110),
            ("rem", "Left (kg)", 85),
            ("loc", "(X, Y) km", 90),
        ]:
            self.donor_tree.heading(col, text=text)
            self.donor_tree.column(col, width=w, anchor=tk.CENTER if col != "name" else tk.W)
        self.donor_tree.pack(fill=tk.BOTH, expand=True)

        rec_table_frame = ttk.LabelFrame(
            tables_pane, text="Submitted Food Needs (Orphanages & Old Age Homes)", padding=6
        )
        rec_table_frame.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        self.rec_tree = ttk.Treeview(
            rec_table_frame,
            columns=("name", "type", "rem", "loc"),
            show="headings",
            height=9,
        )
        for col, text, w in [
            ("name", "Home Name", 160),
            ("type", "Type", 105),
            ("rem", "Needed (kg)", 95),
            ("loc", "(X, Y) km", 90),
        ]:
            self.rec_tree.heading(col, text=text)
            self.rec_tree.column(col, width=w, anchor=tk.CENTER if col != "name" else tk.W)
        self.rec_tree.pack(fill=tk.BOTH, expand=True)

    def _build_map_tab(self):
        top_info = ttk.Frame(self.tab_map)
        top_info.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(
            top_info,
            text="2D km Grid (Origin (0, 0) = Thiruvananthapuram City Center; +X = East, +Y = North). Click any point on the grid to set coordinates.",
        ).pack(side=tk.LEFT)

        self.grid_canvas = tk.Canvas(
            self.tab_map, bg="#f8fafc", highlightthickness=1, highlightbackground="#cbd5e1"
        )
        self.grid_canvas.pack(fill=tk.BOTH, expand=True)
        self.grid_canvas.bind("<Configure>", lambda _e: self._draw_grid_map())
        self.grid_canvas.bind("<Button-1>", self._on_canvas_click)

        legend = ttk.Frame(self.tab_map)
        legend.pack(fill=tk.X, pady=(6, 0))
        ttk.Label(legend, text="● Blue: Selected Locality   •   ● Grey: Other Localities   •   ■ Green: Donor (Hotel/Hostel)   •   ▲ Red: Home   •   ◆ Purple: Delivery Team").pack(
            side=tk.LEFT
        )

    def _build_teams_tab(self):
        add_frame = ttk.LabelFrame(self.tab_teams, text="Register Delivery Team", padding=10)
        add_frame.pack(fill=tk.X, pady=(0, 10))

        self.team_name_var = tk.StringVar()
        self.team_x_var = tk.StringVar()
        self.team_y_var = tk.StringVar()

        self._add_labeled_entry(add_frame, "Team Name:", self.team_name_var, 0, 0)
        self._add_labeled_entry(add_frame, "X (km):", self.team_x_var, 0, 2)
        self._add_labeled_entry(add_frame, "Y (km):", self.team_y_var, 0, 4)

        ttk.Button(add_frame, text="Add Team", command=self.add_team).grid(
            row=0, column=6, padx=(12, 0)
        )
        ttk.Button(
            add_frame, text="Mark Available", command=self.mark_selected_team_available
        ).grid(row=0, column=7, padx=(6, 0))
        ttk.Button(
            add_frame, text="Delete Selected", command=self.delete_selected_team
        ).grid(row=0, column=8, padx=(6, 0))

        self.team_tree = ttk.Treeview(
            self.tab_teams,
            columns=("name", "loc", "status"),
            show="headings",
        )
        for col, text, w in [
            ("name", "Team Name", 200),
            ("loc", "Current Location (X, Y) km", 180),
            ("status", "Status", 130),
        ]:
            self.team_tree.heading(col, text=text)
            self.team_tree.column(col, width=w, anchor=tk.CENTER)
        self.team_tree.pack(fill=tk.BOTH, expand=True)

    def _build_allocations_tab(self):
        info_bar = ttk.Frame(self.tab_allocations)
        info_bar.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(
            info_bar,
            text="Allocations match each home to the nearest hotel/hostel with surplus food and dispatch the closest available delivery team.",
        ).pack(side=tk.LEFT)

        ttk.Button(
            info_bar, text="Allocate Now", command=self.allocate_resources
        ).pack(side=tk.RIGHT)

        self.alloc_tree = ttk.Treeview(
            self.tab_allocations,
            columns=("donor", "recipient", "team", "food", "qty", "dist"),
            show="headings",
        )
        headings = [
            ("donor", "Pickup (Hotel/Hostel)", 190),
            ("recipient", "Drop-off (Home)", 200),
            ("team", "Delivery Team", 130),
            ("food", "Food Item", 140),
            ("qty", "Delivered (kg)", 105),
            ("dist", "Est. Route (km)", 115),
        ]
        for col, text, w in headings:
            self.alloc_tree.heading(col, text=text)
            self.alloc_tree.column(
                col, width=w, anchor=tk.CENTER if col in ("qty", "dist", "team") else tk.W
            )

        self.alloc_tree.pack(fill=tk.BOTH, expand=True)

    def _on_location_changed(self, _event=None):
        self._apply_selected_location_to_active_form()
        self._draw_grid_map()

    def _apply_selected_location_to_active_form(self):
        place = self.selected_location_var.get()
        x_km, y_km = LOCALITY_GRID_KM[place]
        self.coord_readout_var.set(f"{place}: X = {x_km:+.2f} km, Y = {y_km:+.2f} km")
        self._set_coords_for_target(x_km, y_km)
        self.status_var.set(f"Selected {place} at ({x_km:+.2f}, {y_km:+.2f}) km.")

    def _set_coords_for_target(self, x_km: float, y_km: float):
        target = self.active_target_var.get()
        if target == "Donor":
            self.donor_x_var.set(f"{x_km:.2f}")
            self.donor_y_var.set(f"{y_km:.2f}")
        elif target == "Recipient":
            self.rec_x_var.set(f"{x_km:.2f}")
            self.rec_y_var.set(f"{y_km:.2f}")
        elif target == "Team":
            self.team_x_var.set(f"{x_km:.2f}")
            self.team_y_var.set(f"{y_km:.2f}")

    def _km_to_canvas(self, x_km: float, y_km: float, width: int, height: int) -> Tuple[float, float]:
        pad = 45
        usable_w = max(width - 2 * pad, 10)
        usable_h = max(height - 2 * pad, 10)
        cx = pad + ((x_km - self.x_min) / (self.x_max - self.x_min)) * usable_w
        cy = height - pad - ((y_km - self.y_min) / (self.y_max - self.y_min)) * usable_h
        return cx, cy

    def _canvas_to_km(self, cx: float, cy: float, width: int, height: int) -> Tuple[float, float]:
        pad = 45
        usable_w = max(width - 2 * pad, 10)
        usable_h = max(height - 2 * pad, 10)
        x_km = self.x_min + ((cx - pad) / usable_w) * (self.x_max - self.x_min)
        y_km = self.y_min + ((height - pad - cy) / usable_h) * (self.y_max - self.y_min)
        return round(x_km, 2), round(y_km, 2)

    def _on_canvas_click(self, event):
        w = self.grid_canvas.winfo_width()
        h = self.grid_canvas.winfo_height()
        x_km, y_km = self._canvas_to_km(event.x, event.y, w, h)

        # Snap to nearest locality if clicked within 1.5 km
        closest_place = None
        closest_dist = 1.5
        for place, (px, py) in LOCALITY_GRID_KM.items():
            d = euclidean_distance(x_km, y_km, px, py)
            if d < closest_dist:
                closest_dist = d
                closest_place = place

        if closest_place:
            self.selected_location_var.set(closest_place)
            x_km, y_km = LOCALITY_GRID_KM[closest_place]
            self.coord_readout_var.set(f"{closest_place}: X = {x_km:+.2f} km, Y = {y_km:+.2f} km")
            self.status_var.set(f"Picked locality {closest_place} ({x_km:+.2f}, {y_km:+.2f}) km.")
        else:
            self.coord_readout_var.set(f"Custom Grid Point: X = {x_km:+.2f} km, Y = {y_km:+.2f} km")
            self.status_var.set(f"Picked custom grid coordinates ({x_km:+.2f}, {y_km:+.2f}) km.")

        self._set_coords_for_target(x_km, y_km)
        self._draw_grid_map()

    def _draw_grid_map(self):
        c = self.grid_canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w < 100 or h < 100:
            return

        # 5 km grid lines
        for gx in range(int(self.x_min), int(self.x_max) + 1, 5):
            px, _ = self._km_to_canvas(gx, 0, w, h)
            is_zero = gx == 0
            c.create_line(
                px, 25, px, h - 25,
                fill="#475569" if is_zero else "#e2e8f0",
                width=2 if is_zero else 1,
            )
            c.create_text(px, h - 12, text=f"{gx} km", fill="#334155", font=("Segoe UI", 8))

        for gy in range(int(self.y_min), int(self.y_max) + 1, 5):
            _, py = self._km_to_canvas(0, gy, w, h)
            is_zero = gy == 0
            c.create_line(
                35, py, w - 20, py,
                fill="#475569" if is_zero else "#e2e8f0",
                width=2 if is_zero else 1,
            )
            c.create_text(18, py, text=f"{gy}", fill="#334155", font=("Segoe UI", 8))

        # Plot allocation lines
        for alloc in self.allocations:
            dx, dy = self._km_to_canvas(alloc.donor_xy[0], alloc.donor_xy[1], w, h)
            rx, ry = self._km_to_canvas(alloc.rec_xy[0], alloc.rec_xy[1], w, h)
            c.create_line(dx, dy, rx, ry, fill="#d97706", width=2, dash=(5, 3))

        # Plot all selectable localities
        selected = self.selected_location_var.get()
        for place, (lx, ly) in LOCALITY_GRID_KM.items():
            px, py = self._km_to_canvas(lx, ly, w, h)
            is_sel = place == selected
            r = 7 if is_sel else 4
            fill = "#2563eb" if is_sel else "#64748b"
            c.create_oval(px - r, py - r, px + r, py + r, fill=fill, outline="#0f172a", width=1.5 if is_sel else 1)
            c.create_text(
                px,
                py - (12 if is_sel else 9),
                text=place,
                fill="#1d4ed8" if is_sel else "#334155",
                font=("Segoe UI", 9 if is_sel else 8, "bold" if is_sel else "normal"),
            )

        # Plot Donors (green squares)
        for d in self.donors:
            px, py = self._km_to_canvas(d.x, d.y, w, h)
            c.create_rectangle(px - 6, py - 6, px + 6, py + 6, fill="#16a34a", outline="#052e16")
            c.create_text(px + 8, py, text=f"{d.name} ({d.remaining_kg:.0f}kg)", anchor=tk.W, fill="#15803d", font=("Segoe UI", 8, "bold"))

        # Plot Recipients (red triangles)
        for r in self.recipients:
            px, py = self._km_to_canvas(r.x, r.y, w, h)
            c.create_polygon(px, py - 7, px - 6, py + 5, px + 6, py + 5, fill="#dc2626", outline="#450a0a")
            c.create_text(px + 8, py + 2, text=f"{r.name} ({r.remaining_needed_kg:.0f}kg)", anchor=tk.W, fill="#b91c1c", font=("Segoe UI", 8, "bold"))

        # Plot Teams (purple diamonds)
        for t in self.teams:
            px, py = self._km_to_canvas(t.x, t.y, w, h)
            c.create_polygon(px, py - 7, px + 6, py, px, py + 7, px - 6, py, fill="#7c3aed", outline="#2e1065")
            c.create_text(px + 8, py - 6, text=f"{t.team_name} [{t.status}]", anchor=tk.W, fill="#6d28d9", font=("Segoe UI", 8))

    @staticmethod
    def _add_labeled_entry(
        parent: ttk.Frame, label: str, var: tk.StringVar, row: int, col: int
    ):
        ttk.Label(parent, text=label).grid(
            row=row, column=col, sticky=tk.W, padx=(0 if col == 0 else 10, 4), pady=3
        )
        ttk.Entry(parent, textvariable=var, width=14).grid(
            row=row, column=col + 1, sticky=tk.W, pady=3
        )

    @staticmethod
    def _parse_positive_float(raw: str, field_name: str) -> Optional[float]:
        try:
            val = float(raw.strip())
            if val <= 0:
                raise ValueError
            return val
        except ValueError:
            messagebox.showerror("Invalid Input", f"{field_name} must be a positive number.")
            return None

    @staticmethod
    def _parse_float(raw: str, field_name: str) -> Optional[float]:
        try:
            return float(raw.strip())
        except ValueError:
            messagebox.showerror("Invalid Input", f"{field_name} must be a valid number.")
            return None

    def add_donor(self):
        name = self.donor_name_var.get().strip()
        food = self.donor_food_var.get().strip()
        if not name or not food:
            messagebox.showerror("Missing Input", "Please enter the hotel/hostel name and food item.")
            return
        qty = self._parse_positive_float(self.donor_qty_var.get(), "Excess quantity")
        x = self._parse_float(self.donor_x_var.get(), "X (km)")
        y = self._parse_float(self.donor_y_var.get(), "Y (km)")
        if None in (qty, x, y):
            return

        self.donors.append(FoodDonor(name, self.donor_type_var.get(), food, qty, x, y))
        self.donor_name_var.set("")
        self.donor_food_var.set("")
        self.donor_qty_var.set("")
        self._refresh_all_views()
        self.status_var.set(f"Added {qty:.1f} kg of {food} from {name} at ({x:+.2f}, {y:+.2f}) km.")

    def add_recipient(self):
        name = self.rec_name_var.get().strip()
        if not name:
            messagebox.showerror("Missing Input", "Please enter the orphanage or old-age home name.")
            return
        qty = self._parse_positive_float(self.rec_qty_var.get(), "Needed quantity")
        x = self._parse_float(self.rec_x_var.get(), "X (km)")
        y = self._parse_float(self.rec_y_var.get(), "Y (km)")
        if None in (qty, x, y):
            return

        self.recipients.append(RecipientHome(name, self.rec_type_var.get(), qty, x, y))
        self.rec_name_var.set("")
        self.rec_qty_var.set("")
        self._refresh_all_views()
        self.status_var.set(f"Added food request of {qty:.1f} kg for {name} at ({x:+.2f}, {y:+.2f}) km.")

    def add_team(self):
        name = self.team_name_var.get().strip()
        if not name:
            messagebox.showerror("Missing Input", "Please enter a delivery team name.")
            return
        x = self._parse_float(self.team_x_var.get(), "X (km)")
        y = self._parse_float(self.team_y_var.get(), "Y (km)")
        if None in (x, y):
            return

        self.teams.append(DeliveryTeam(name, x, y, "Available"))
        self.team_name_var.set("")
        self._refresh_all_views()
        self.status_var.set(f"Registered delivery team {name} at ({x:+.2f}, {y:+.2f}) km.")

    def delete_selected_donor(self):
        selected = self.donor_tree.selection()
        if not selected:
            messagebox.showinfo("Select Row", "Select a hotel/hostel entry to delete.")
            return
        del self.donors[int(selected[0])]
        self._refresh_all_views()

    def delete_selected_recipient(self):
        selected = self.rec_tree.selection()
        if not selected:
            messagebox.showinfo("Select Row", "Select a home requirement entry to delete.")
            return
        del self.recipients[int(selected[0])]
        self._refresh_all_views()

    def delete_selected_team(self):
        selected = self.team_tree.selection()
        if not selected:
            messagebox.showinfo("Select Row", "Select a delivery team to delete.")
            return
        del self.teams[int(selected[0])]
        self._refresh_all_views()

    def mark_selected_team_available(self):
        selected = self.team_tree.selection()
        if not selected:
            messagebox.showinfo("Select Team", "Select a delivery team first.")
            return
        idx = int(selected[0])
        self.teams[idx].status = "Available"
        self._refresh_all_views()
        self.status_var.set(f"{self.teams[idx].team_name} is now Available.")

    def release_all_teams(self):
        for team in self.teams:
            team.status = "Available"
        self._refresh_all_views()
        self.status_var.set("All delivery teams marked Available.")

    def allocate_resources(self):
        if not self.donors or not self.recipients or not self.teams:
            messagebox.showwarning(
                "Incomplete Data",
                "Enter at least one hotel/hostel surplus entry, one home request, and one delivery team first.",
            )
            return

        created_count = 0
        for rec in self.recipients:
            while rec.remaining_needed_kg > 1e-6:
                available_donors = [d for d in self.donors if d.remaining_kg > 1e-6]
                if not available_donors:
                    break

                nearest_donor = min(
                    available_donors,
                    key=lambda d: euclidean_distance(rec.x, rec.y, d.x, d.y),
                )

                free_teams = [t for t in self.teams if t.status == "Available"]
                if not free_teams:
                    messagebox.showwarning(
                        "No Available Teams",
                        "All delivery teams are currently assigned. Add or release a team to allocate remaining requests.",
                    )
                    self._refresh_all_views()
                    return

                nearest_team = min(
                    free_teams,
                    key=lambda t: euclidean_distance(t.x, t.y, nearest_donor.x, nearest_donor.y),
                )

                transfer_kg = min(rec.remaining_needed_kg, nearest_donor.remaining_kg)
                total_dist = euclidean_distance(
                    nearest_team.x, nearest_team.y, nearest_donor.x, nearest_donor.y
                ) + euclidean_distance(nearest_donor.x, nearest_donor.y, rec.x, rec.y)

                nearest_donor.remaining_kg -= transfer_kg
                rec.remaining_needed_kg -= transfer_kg
                nearest_team.status = "Assigned"
                nearest_team.x, nearest_team.y = rec.x, rec.y

                self.allocations.append(
                    AllocationRecord(
                        donor_name=f"{nearest_donor.name} ({nearest_donor.donor_type})",
                        recipient_name=f"{rec.name} ({rec.home_type})",
                        team_name=nearest_team.team_name,
                        food_item=nearest_donor.food_item,
                        delivered_kg=round(transfer_kg, 2),
                        total_distance=round(total_dist, 2),
                        donor_xy=(nearest_donor.x, nearest_donor.y),
                        rec_xy=(rec.x, rec.y),
                    )
                )
                created_count += 1

        self._refresh_all_views()
        self.status_var.set(f"Completed {created_count} delivery allocation(s).")

    def _refresh_all_views(self):
        for tree in (self.donor_tree, self.rec_tree, self.alloc_tree, self.team_tree):
            tree.delete(*tree.get_children())

        for idx, d in enumerate(self.donors):
            self.donor_tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(d.name, d.donor_type, d.food_item, f"{d.remaining_kg:.1f}", f"({d.x:+.1f}, {d.y:+.1f})"),
            )

        for idx, r in enumerate(self.recipients):
            self.rec_tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(r.name, r.home_type, f"{r.remaining_needed_kg:.1f}", f"({r.x:+.1f}, {r.y:+.1f})"),
            )

        for idx, a in enumerate(self.allocations):
            self.alloc_tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(a.donor_name, a.recipient_name, a.team_name, a.food_item, f"{a.delivered_kg:.1f}", f"{a.total_distance:.1f}"),
            )

        for idx, t in enumerate(self.teams):
            self.team_tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(t.team_name, f"({t.x:+.1f}, {t.y:+.1f})", t.status),
            )

        self._draw_grid_map()


if __name__ == "__main__":
    root = tk.Tk()
    app = FoodResourceApp(root)
    root.mainloop()