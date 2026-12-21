"""Load sample vacancies for local development: `python -m app.seed_demo`.

All names and numbers are made up (phone numbers use the unassigned 55xxx range).
Never run this against production.
"""
import psycopg

from .config import get_settings

SAMPLES = [
    ("Pune", "Baner, near Balewadi High Street", "411045", 18.5590, 73.7868, "3BHK", 1, "male", "private", 11500, 30000, "working", "any", ["wifi", "ac", "washing_machine", "cook"], "Two software engineers, quiet flat, 12 minutes to Hinjewadi Phase 1.", "Rohit"),
    ("Pune", "Viman Nagar", "411014", 18.5679, 73.9143, "2BHK", 1, "female", "sharing", 8000, 16000, "student", "veg", ["wifi", "fridge"], "Close to Symbiosis. Sharing with one MBA student.", "Priya"),
    ("Bengaluru", "HSR Layout Sector 2", "560102", 12.9116, 77.6474, "2BHK", 1, "female", "private", 14000, 40000, "working", "veg", ["wifi", "fridge", "washing_machine", "power_backup"], "Looking for a calm flatmate, I work hybrid. Gated society.", "Ananya"),
    ("Bengaluru", "Koramangala 5th Block", "560095", 12.9352, 77.6245, "4BHK", 3, "any", "private", 16500, 50000, "working", "any", ["wifi", "ac", "washing_machine", "cook", "power_backup"], "New lease, 3 of 4 rooms open. Startup folks welcome.", "Arjun"),
    ("Mumbai", "Andheri West, Lokhandwala", "400053", 19.1365, 72.8296, "2BHK", 2, "male", "sharing", 18000, 36000, "any", "nonveg_ok", ["wifi", "ac", "cook"], "One shared room with 2 beds free. 5 minute walk to the metro.", "Kunal"),
    ("Hyderabad", "Gachibowli, near DLF", "500032", 17.4401, 78.3489, "3BHK", 2, "any", "private", 9500, 20000, "working", "any", ["wifi", "parking", "gym", "power_backup"], "Gated community with pool and gym. Two rooms free.", "Sneha"),
    ("Delhi", "Laxmi Nagar", "110092", 28.6304, 77.2777, "2BHK", 1, "male", "private", 9000, 18000, "student", "any", ["wifi", "geyser"], "Near the metro station. Good for UPSC aspirants.", "Vikas"),
    ("Chennai", "OMR, Thoraipakkam", "600097", 12.9416, 80.2362, "3BHK", 1, "any", "private", 10500, 30000, "working", "nonveg_ok", ["wifi", "ac", "lift"], "10 minutes to the IT corridor. Two working flatmates.", "Karthik"),
    ("Jaipur", "Malviya Nagar", "302017", 26.8530, 75.8050, "2BHK", 1, "male", "private", 6500, 13000, "student", "veg", ["wifi", "fridge", "washing_machine"], "Near MNIT. Looking for one student flatmate.", "Aman"),
    ("Kolkata", "Salt Lake Sector V", "700091", 22.5726, 88.4339, "3BHK", 2, "female", "sharing", 7500, 15000, "working", "nonveg_ok", ["wifi", "ac", "maid"], "Walk to the IT hub. Two beds in a shared room.", "Riya"),
]


def run() -> int:
    with psycopg.connect(get_settings().database_url) as conn:
        owner = conn.execute(
            "insert into users (phone, name) values ('+915550000001', 'Demo owner') "
            "on conflict (phone) do update set name = excluded.name returning id"
        ).fetchone()[0]
        conn.execute("delete from listings where owner_id = %s", (owner,))
        for i, (city, loc, pin, lat, lng, ft, spots, g, room, rent, dep, occ, food, amen, desc, name) in enumerate(SAMPLES):
            city_id = conn.execute("select id from cities where name = %s", (city,)).fetchone()[0]
            conn.execute(
                """insert into listings (owner_id, city_id, locality, pincode, lat, lng, flat_type, spots_total,
                     spots_free, gender_pref, room_type, rent_per_person, deposit, available_from, occupation_pref,
                     food_pref, amenities, description, contact_name, contact_phone, created_at)
                   values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s, current_date + %s, %s,%s,%s,%s,%s,%s,
                     now() - make_interval(hours => %s))""",
                (owner, city_id, loc, pin, lat, lng, ft, spots, spots, g, room, rent, dep, 7 + i, occ, food,
                 amen, desc, name, f"+9155500{10000 + i}", i * 5),
            )
    return len(SAMPLES)


if __name__ == "__main__":
    print(f"seeded {run()} demo listings")
