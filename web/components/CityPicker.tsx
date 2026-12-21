"use client";
import { useEffect, useState } from "react";
import { api, City } from "@/lib/api";

/** Searchable list of Indian cities from the API. `allowAll` adds an "All India" option. */
export default function CityPicker({
  id, value, onChange, allowAll = false, required = false,
}: { id: string; value: number | ""; onChange: (c: City | null) => void; allowAll?: boolean; required?: boolean }) {
  const [cities, setCities] = useState<City[]>([]);
  useEffect(() => { api<City[]>("/cities").then(setCities).catch(() => setCities([])); }, []);
  const byState = [...cities].sort((a, b) => a.tier - b.tier || a.name.localeCompare(b.name));
  return (
    <select id={id} value={value} required={required} onChange={(e) => onChange(cities.find((c) => c.id === Number(e.target.value)) ?? null)}>
      <option value="">{allowAll ? "All India" : "Choose a city"}</option>
      <optgroup label="Metros">
        {byState.filter((c) => c.tier === 1).map((c) => <option key={c.id} value={c.id}>{c.name}{allowAll && c.active_listings ? ` (${c.active_listings})` : ""}</option>)}
      </optgroup>
      <optgroup label="Other cities">
        {byState.filter((c) => c.tier !== 1).map((c) => <option key={c.id} value={c.id}>{c.name}, {c.state}{allowAll && c.active_listings ? ` (${c.active_listings})` : ""}</option>)}
      </optgroup>
    </select>
  );
}
