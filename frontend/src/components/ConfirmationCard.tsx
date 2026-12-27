import { useState } from "react";
import { AlertTriangle, CheckCircle2, MapPin, Clock, ShieldCheck } from "lucide-react";
import type { Quote } from "../types";

interface Props {
  quote: Quote;
  onConfirmAndPlace: (quote: Quote, highValueConfirmed: boolean) => Promise<void>;
  onDismiss: () => void;
}

export function ConfirmationCard({ quote, onConfirmAndPlace, onDismiss }: Props) {
  const [step, setStep] = useState<"initial" | "hv_reconfirm" | "submitting">("initial");

  const handlePrimaryClick = async () => {
    if (quote.requires_high_value_reconfirm && step === "initial") {
      setStep("hv_reconfirm");
      return;
    }
    setStep("submitting");
    try {
      await onConfirmAndPlace(quote, quote.requires_high_value_reconfirm);
    } catch {
      setStep(quote.requires_high_value_reconfirm ? "hv_reconfirm" : "initial");
    }
  };

  return (
    <div className="rounded-2xl border-2 border-brand-300 bg-brand-50/60 p-4 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h4 className="flex items-center gap-1.5 text-sm font-bold text-slate-900">
            <ShieldCheck className="h-4 w-4 text-brand-600" />
            Confirm Your Order
          </h4>
          <p className="text-xs text-slate-600">
            {quote.restaurant_name} ({quote.restaurant_id}) · Token{" "}
            <span className="font-mono">{quote.confirmation_token}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs text-slate-500 hover:text-slate-700"
        >
          Cancel
        </button>
      </div>

      <div className="mt-3 space-y-1.5 rounded-xl bg-white p-3 text-xs">
        {quote.items.map((item) => (
          <div key={item.id} className="flex items-center justify-between">
            <span className="text-slate-700">
              {item.quantity} × {item.dish_name}
            </span>
            <span className="font-medium text-slate-900">₹{item.line_total}</span>
          </div>
        ))}
        <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-2 text-sm font-bold text-slate-900">
          <span>Authoritative Total</span>
          <span>₹{quote.total_inr.toLocaleString()}</span>
        </div>
      </div>

      <div className="mt-2.5 flex flex-wrap gap-4 text-xs text-slate-600">
        <span className="flex items-center gap-1">
          <Clock className="h-3.5 w-3.5 text-slate-400" />
          ETA ~{quote.eta_minutes} min ({quote.distance_km} km)
        </span>
        <span className="flex items-center gap-1">
          <MapPin className="h-3.5 w-3.5 text-slate-400" />
          {quote.delivery_address}
        </span>
      </div>

      {quote.warnings.length > 0 && (
        <div className="mt-3 space-y-1 rounded-xl border border-amber-300 bg-amber-50 p-2.5 text-xs text-amber-900">
          {quote.warnings.map((w, idx) => (
            <div key={idx} className="flex items-start gap-1.5">
              <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <span>{w}</span>
            </div>
          ))}
        </div>
      )}

      {step === "hv_reconfirm" && (
        <div className="mt-3 rounded-xl border border-rose-300 bg-rose-50 p-2.5 text-xs font-medium text-rose-800">
          Second confirmation required: total ₹{quote.total_inr.toLocaleString()} exceeds ₹
          {quote.high_value_threshold.toLocaleString()}. Click again to confirm placing this
          high-value order.
        </div>
      )}

      <button
        type="button"
        disabled={step === "submitting"}
        onClick={handlePrimaryClick}
        className={`mt-3 flex w-full items-center justify-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold text-white transition disabled:opacity-60 ${
          step === "hv_reconfirm"
            ? "bg-rose-600 hover:bg-rose-700"
            : "bg-brand-600 hover:bg-brand-700"
        }`}
      >
        <CheckCircle2 className="h-4 w-4" />
        {step === "submitting"
          ? "Placing Order..."
          : step === "hv_reconfirm"
            ? `Yes, Confirm High-Value Order (₹${quote.total_inr.toLocaleString()})`
            : quote.requires_high_value_reconfirm
              ? "Continue to High-Value Re-confirm"
              : `Confirm & Place Order (₹${quote.total_inr.toLocaleString()})`}
      </button>
    </div>
  );
}
