"""Illustrative demo data for the NER network.

Hub coordinates are real district-headquarter locations (approximate). Corridor lengths,
speeds, slopes and susceptibility values are ILLUSTRATIVE placeholders so the platform is
demonstrable out of the box. In production load them from OpenStreetMap / OSRM (length,
geometry), a DEM (slope), PWD / BRO asset registers (road & bridge condition) and
landslide-susceptibility layers (Bhuvan / GSI).
"""

# code, name, district, state, lng, lat, is_depot
HUBS = [
    ("GHY", "Guwahati", "Kamrup Metropolitan", "Assam", 91.7362, 26.1445, True),
    ("SHL", "Shillong", "East Khasi Hills", "Meghalaya", 91.8933, 25.5788, False),
    ("TZP", "Tezpur", "Sonitpur", "Assam", 92.7926, 26.6528, False),
    ("JRH", "Jorhat", "Jorhat", "Assam", 94.2037, 26.7509, False),
    ("DIB", "Dibrugarh", "Dibrugarh", "Assam", 94.9120, 27.4728, False),
    ("SLC", "Silchar", "Cachar", "Assam", 92.7789, 24.8333, False),
    ("DMP", "Dimapur", "Dimapur", "Nagaland", 93.7267, 25.9044, True),
    ("KOH", "Kohima", "Kohima", "Nagaland", 94.1086, 25.6751, False),
    ("IMF", "Imphal", "Imphal West", "Manipur", 93.9368, 24.8170, False),
    ("UKH", "Ukhrul", "Ukhrul", "Manipur", 94.3667, 25.1167, False),
    ("CCP", "Churachandpur", "Churachandpur", "Manipur", 93.6833, 24.3333, False),
    ("AZL", "Aizawl", "Aizawl", "Mizoram", 92.7176, 23.7271, False),
    ("AGT", "Agartala", "West Tripura", "Tripura", 91.2868, 23.8315, False),
    ("ITN", "Itanagar", "Papum Pare", "Arunachal Pradesh", 93.6053, 27.0844, False),
    ("BMD", "Bomdila", "West Kameng", "Arunachal Pradesh", 92.4159, 27.2645, False),
    ("TWG", "Tawang", "Tawang", "Arunachal Pradesh", 91.8594, 27.5860, False),
    ("GTK", "Gangtok", "Gangtok", "Sikkim", 88.6065, 27.3389, False),
    ("SLG", "Siliguri", "Darjeeling", "West Bengal", 88.3953, 26.7271, True),
]

# code, name, hub_a, hub_b, length_km, base_speed_kmph, slope_deg, landslide_susceptibility(0-1),
# flood_prone, road_condition(0-1), bridge_condition(0-1; 1 = no vulnerable bridge), traffic_index(0-1)
CORRIDORS = [
    ("GHY-SHL", "Guwahati – Shillong", "GHY", "SHL", 100, 45, 6, 0.45, 0, 0.80, 0.85, 0.60),
    ("GHY-TZP", "Guwahati – Tezpur", "GHY", "TZP", 175, 50, 2, 0.05, 1, 0.75, 0.80, 0.40),
    ("GHY-DMP", "Guwahati – Dimapur", "GHY", "DMP", 380, 55, 2, 0.10, 1, 0.80, 0.85, 0.50),
    ("GHY-SLG", "Guwahati – Siliguri", "GHY", "SLG", 455, 55, 1, 0.05, 1, 0.80, 0.80, 0.70),
    ("GHY-ITN", "Guwahati – Itanagar", "GHY", "ITN", 380, 45, 4, 0.30, 1, 0.65, 0.70, 0.30),
    ("TZP-ITN", "Tezpur – Itanagar", "TZP", "ITN", 185, 42, 4, 0.30, 1, 0.65, 0.70, 0.30),
    ("TZP-BMD", "Tezpur – Bomdila", "TZP", "BMD", 155, 32, 9, 0.70, 0, 0.60, 0.70, 0.20),
    ("BMD-TWG", "Bomdila – Tawang", "BMD", "TWG", 180, 25, 10, 0.80, 0, 0.55, 0.75, 0.15),
    ("TZP-JRH", "Tezpur – Jorhat", "TZP", "JRH", 190, 50, 2, 0.05, 1, 0.75, 0.75, 0.40),
    ("DMP-JRH", "Dimapur – Jorhat", "DMP", "JRH", 190, 50, 3, 0.15, 1, 0.75, 0.80, 0.40),
    ("JRH-DIB", "Jorhat – Dibrugarh", "JRH", "DIB", 140, 55, 1, 0.05, 1, 0.80, 0.80, 0.50),
    ("DMP-KOH", "Dimapur – Kohima", "DMP", "KOH", 74, 35, 9, 0.60, 0, 0.70, 0.80, 0.70),
    ("KOH-IMF", "Kohima – Imphal", "KOH", "IMF", 140, 32, 9, 0.75, 0, 0.60, 0.70, 0.50),
    ("IMF-SLC", "Imphal – Silchar", "IMF", "SLC", 330, 30, 11, 0.85, 0, 0.50, 0.60, 0.55),
    ("IMF-UKH", "Imphal – Ukhrul", "IMF", "UKH", 85, 30, 9, 0.70, 0, 0.55, 0.70, 0.20),
    ("IMF-CCP", "Imphal – Churachandpur", "IMF", "CCP", 63, 35, 6, 0.50, 0, 0.65, 0.75, 0.40),
    ("SHL-SLC", "Shillong – Silchar", "SHL", "SLC", 340, 38, 8, 0.65, 0, 0.70, 0.75, 0.45),
    ("SLC-AZL", "Silchar – Aizawl", "SLC", "AZL", 180, 32, 9, 0.70, 0, 0.65, 0.75, 0.35),
    ("SLC-AGT", "Silchar – Agartala", "SLC", "AGT", 340, 45, 3, 0.15, 1, 0.70, 0.75, 0.45),
    ("SLG-GTK", "Siliguri – Gangtok", "SLG", "GTK", 115, 30, 11, 0.85, 0, 0.60, 0.70, 0.50),
]

# corridor code, position along the corridor (0-1), type, severity 1-5, description, reporter, hours ago
INCIDENTS = [
    ("KOH-IMF", 0.35, "landslide", 5, "Large landslide has buried the carriageway; traffic halted in both directions.", "PWD Senapati", 6),
    ("TZP-BMD", 0.60, "road_damage", 3, "One lane caved in after overnight rain; alternate one-way traffic.", "BRO Bhalukpong", 20),
    ("GHY-DMP", 0.50, "flood", 2, "Waterlogging near a culvert; vehicles moving slowly.", "District EOC Nagaon", 10),
    ("SHL-SLC", 0.70, "bridge_issue", 3, "Cracks on bridge approach; heavy vehicles being diverted.", "PWD Jowai", 30),
]

# plate, driver, cargo, priority, origin, destination, initial progress (0-1)
VEHICLES = [
    ("AS01 GC 4821", "R. Das", "medicines", "critical", "GHY", "IMF", 0.20),
    ("AS01 HD 1175", "M. Choudhury", "food", "high", "GHY", "AZL", 0.10),
    ("AS03 TC 9034", "P. Gogoi", "agricultural", "high", "TZP", "GHY", 0.35),
    ("AS01 KB 2260", "S. Borah", "construction", "normal", "GHY", "TWG", 0.15),
    ("WB74 MD 3308", "T. Sherpa", "medicines", "critical", "SLG", "GTK", 0.30),
    ("NL01 FD 7719", "V. Angami", "food", "high", "DMP", "KOH", 0.40),
    ("MN01 AG 5502", "L. Singh", "agricultural", "high", "IMF", "GHY", 0.10),
    ("AS11 SC 6643", "A. Nath", "construction", "normal", "SLC", "AGT", 0.30),
    ("AS03 JR 3186", "K. Saikia", "food", "normal", "JRH", "DIB", 0.50),
]
