import { Clock, Flame, Plus, Star } from "lucide-react";
import type { Dish } from "../types";

interface Props {
  dish: Dish;
  onAdd: (dishId: string) => void;
  busy?: boolean;
}

const VEG_STYLE: Record<string, { label: string; cls: string }> = {
  veg: { label: "VEG", cls: "border-emerald-600 text-emerald-700 bg-emerald-50" },
  egg: { label: "EGG", cls: "border-amber-600 text-amber-700 bg-amber-50" },
  nonveg: { label: "NON-VEG", cls: "border-rose-600 text-rose-700 bg-rose-50" },
};

export function DishCard({ dish, onAdd, busy }: Props) {
  const badge = VEG_STYLE[dish.veg_type] ?? VEG_STYLE.veg;
  const closed = dish.restaurant_is_open === false;

  return (
    <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-3 transition hover:border-brand-300 hover:shadow-sm">
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className={`rounded border px-1.5 py-0.5 text-[10px] font-bold ${badge.cls}`}>
              {badge.label}
            </span>
            {dish.jain_friendly && (
              <span className="rounded border border-teal-500 bg-teal-50 px-1.5 py-0.5 text-[10px] font-semibold text-teal-700">
                JAIN
              </span>
            )}
            <span className="text-[10px] font-mono text-slate-400">{dish.id}</span>
          </div>
          <span className="flex items-center gap-0.5 text-xs font-semibold text-slate-700">
            <Star className="h-3 w-3 fill-amber-400 text-amber-400" />
            {dish.rating.toFixed(1)}
          </span>
        </div>

        <h4 className="mt-1.5 text-sm font-semibold text-slate-900">{dish.name}</h4>
        <p className="text-xs text-slate-500">
          {dish.restaurant_name ?? dish.restaurant_id}
          {dish.cuisine ? ` · ${dish.cuisine}` : ""}
          {closed ? " (CLOSED)" : ""}
        </p>

        <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
          <span className="flex items-center gap-0.5">
            <Flame className="h-3 w-3 text-orange-500" />
            Spice {dish.spice_level}/5
          </span>
          <span className="flex items-center gap-0.5">
            <Clock className="h-3 w-3 text-slate-400" />
            {dish.eta_minutes ? `${dish.eta_minutes} min ETA` : `${dish.prep_minutes}m prep`}
          </span>
        </div>

        {dish.allergens.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1">
            {dish.allergens.map((a) => (
              <span
                key={a}
                className="rounded-full bg-rose-50 px-2 py-0.5 text-[10px] font-medium capitalize text-rose-700"
              >
                {a.replace("_", " ")}
              </span>
            ))}
          </div>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5">
        <span className="text-sm font-bold text-slate-900">₹{dish.price}</span>
        <button
          type="button"
          disabled={busy || closed}
          onClick={() => onAdd(dish.id)}
          className="inline-flex items-center gap-1 rounded-lg bg-brand-600 px-2.5 py-1.5 text-xs font-semibold text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          <Plus className="h-3.5 w-3.5" />
          {closed ? "Closed" : "Add"}
        </button>
      </div>
    </div>
  );
}
