export const AMENITIES: Record<string, string> = {
  wifi: "Wi-Fi", ac: "AC", washing_machine: "Washing machine", fridge: "Fridge", cook: "Cook",
  maid: "Maid", parking: "Parking", gym: "Gym", power_backup: "Power backup", lift: "Lift",
  furnished: "Furnished", geyser: "Geyser",
};
export const GENDER: Record<string, string> = { male: "Male only", female: "Female only", any: "Anyone" };
export const ROOM: Record<string, string> = { private: "Private room", sharing: "Sharing room" };
export const OCC: Record<string, string> = { working: "Working professional", student: "Student", any: "Anyone" };
export const FOOD: Record<string, string> = { any: "Any food", veg: "Veg only", nonveg_ok: "Non-veg OK" };
export const FLAT_TYPES = ["1BHK", "2BHK", "3BHK", "4BHK", "5BHK+"];

export function fmtDate(d: string | null) {
  if (!d) return "Now";
  const [y, m, day] = d.slice(0, 10).split("-").map(Number);
  const dt = new Date(y, m - 1, day);
  return dt <= new Date() ? "Now" : dt.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export function ago(iso: string) {
  const h = Math.floor((Date.now() - new Date(iso).getTime()) / 3.6e6);
  if (h < 1) return "just now";
  if (h < 24) return `${h}h ago`;
  const d = Math.floor(h / 24);
  return d === 1 ? "yesterday" : `${d} days ago`;
}
