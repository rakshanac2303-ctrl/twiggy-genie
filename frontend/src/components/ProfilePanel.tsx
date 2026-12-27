import { ShieldAlert, MapPin, Wallet, Utensils } from "lucide-react";
import type { DietType, Metadata, Profile } from "../types";

interface Props {
  profile: Omit<Profile, "id" | "updated_at">;
  metadata: Metadata | null;
  saving: boolean;
  onChange: (next: Omit<Profile, "id" | "updated_at">) => void;
  onSave: () => void;
}

const DIETS: Array<{ value: DietType; label: string }> = [
  { value: "veg", label: "Veg" },
  { value: "jain", label: "Jain" },
  { value: "egg", label: "Egg" },
  { value: "nonveg", label: "Non-Veg" },
];

export function ProfilePanel({ profile, metadata, saving, onChange, onSave }: Props) {
  const cities = metadata?.cities ?? [
    "Bengaluru",
    "Chennai",
    "Delhi",
    "Hyderabad",
    "Mumbai",
    "Pune",
  ];
  const allergens = metadata?.allergens ?? [
    "dairy",
    "egg",
    "gluten",
    "peanut",
    "shellfish",
    "soy",
    "tree_nut",
  ];

  const toggleAllergen = (code: string) => {
    const exists = profile.allergens.includes(code);
    onChange({
      ...profile,
      allergens: exists
        ? profile.allergens.filter((a) => a !== code)
        : [...profile.allergens, code].sort(),
    });
  };

  return (
    <aside className="flex flex-col gap-5 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
      <div>
        <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <Utensils className="h-4 w-4 text-brand-600" />
          Safety Profile
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Enforced server-side on every search and cart addition.
        </p>
      </div>

      <div className="space-y-2">
        <label className="text-xs font-medium text-slate-700">Diet</label>
        <div className="grid grid-cols-2 gap-1.5">
          {DIETS.map((d) => {
            const active = profile.diet === d.value;
            return (
              <button
                key={d.value}
                type="button"
                onClick={() => onChange({ ...profile, diet: d.value })}
                className={`rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                  active
                    ? "border-brand-600 bg-brand-50 text-brand-700"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {d.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="space-y-2">
        <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
          <ShieldAlert className="h-3.5 w-3.5 text-rose-500" />
          Allergens to Exclude
        </label>
        <div className="flex flex-wrap gap-1.5">
          {allergens.map((code) => {
            const active = profile.allergens.includes(code);
            return (
              <button
                key={code}
                type="button"
                onClick={() => toggleAllergen(code)}
                className={`rounded-full border px-2.5 py-1 text-xs font-medium capitalize transition ${
                  active
                    ? "border-rose-500 bg-rose-50 text-rose-700"
                    : "border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100"
                }`}
              >
                {code.replace("_", " ")}
              </button>
            );
          })}
        </div>
        <p className="text-[11px] leading-snug text-slate-400">
          Dataset tracks 7 allergen tags. No &quot;fish&quot; tag or ingredient list exists in v1.
        </p>
      </div>

      <div className="space-y-1.5">
        <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
          <MapPin className="h-3.5 w-3.5 text-slate-400" />
          City
        </label>
        <select
          value={profile.city}
          onChange={(e) => onChange({ ...profile, city: e.target.value })}
          className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-800 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
        >
          {cities.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <label className="text-xs font-medium text-slate-700">Delivery Address</label>
        <input
          type="text"
          value={profile.delivery_address}
          placeholder="e.g. 12 MG Road, Bengaluru"
          onChange={(e) => onChange({ ...profile, delivery_address: e.target.value })}
          className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
        />
      </div>

      <div className="space-y-1.5">
        <label className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
          <Wallet className="h-3.5 w-3.5 text-slate-400" />
          Optional Budget (₹)
        </label>
        <input
          type="number"
          min={1}
          value={profile.budget ?? ""}
          placeholder="No cap"
          onChange={(e) =>
            onChange({
              ...profile,
              budget: e.target.value ? Number(e.target.value) : null,
            })
          }
          className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
        />
      </div>

      <button
        type="button"
        onClick={onSave}
        disabled={saving}
        className="w-full rounded-xl bg-slate-900 px-3 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
      >
        {saving ? "Saving..." : "Apply Safety Profile"}
      </button>

      {metadata && (
        <div className="rounded-xl bg-slate-50 p-2.5 text-[11px] leading-relaxed text-slate-500">
          <div className="font-medium text-slate-700">Dataset Coverage</div>
          <div>
            {metadata.open_restaurants}/{metadata.total_restaurants} open restaurants ·{" "}
            {metadata.total_dishes.toLocaleString()} dishes
          </div>
          <div className="mt-1">
            High-value re-confirm above ₹{metadata.high_value_threshold_inr.toLocaleString()}
          </div>
        </div>
      )}
    </aside>
  );
}
