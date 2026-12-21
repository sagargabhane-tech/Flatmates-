import Link from "next/link";
import { Listing, rupees } from "@/lib/api";
import { ago, fmtDate, FOOD, GENDER, OCC, ROOM } from "@/lib/labels";

export default function ListingCard({ l }: { l: Listing }) {
  return (
    <Link href={`/listings/${l.id}`} className={`card${l.is_boosted ? " boost" : ""}`}>
      {l.photos[0] && <img className="thumb" src={l.photos[0]} alt={`${l.flat_type} in ${l.locality}`} loading="lazy" />}
      <div className="head">
        <div>
          <h3>{l.flat_type.replace("BHK", " BHK")} · {l.city}</h3>
          <div className="muted small">
            {l.locality}
            {l.distance_m != null && ` · ${(l.distance_m / 1000).toFixed(1)} km away`}
          </div>
        </div>
        <div className="spots"><b>{l.spots_free}</b><small>spot{l.spots_free > 1 ? "s" : ""} free</small></div>
      </div>
      <div className="rent">
        {rupees(l.rent_per_person)} <small>/ person / month{l.deposit ? ` · deposit ${rupees(l.deposit)}` : ""}</small>
      </div>
      <div className="chips">
        {l.is_boosted && <span className="chip hot">Featured</span>}
        <span className="chip dark">{GENDER[l.gender_pref]}</span>
        <span className="chip">{ROOM[l.room_type]}</span>
        {l.occupation_pref !== "any" && <span className="chip">{OCC[l.occupation_pref]}</span>}
        {l.food_pref !== "any" && <span className="chip">{FOOD[l.food_pref]}</span>}
        <span className="chip">From {fmtDate(l.available_from)}</span>
      </div>
      <div className="muted small">Posted {ago(l.created_at)} by {l.contact_name}</div>
    </Link>
  );
}
