import { ShoppingBag, Trash2, Minus, Plus, Clock, CheckCircle2 } from "lucide-react";
import type { Cart, Order } from "../types";

interface Props {
  cart: Cart | null;
  orders: Order[];
  busy: boolean;
  onUpdateQty: (itemId: number, qty: number) => void;
  onClearCart: () => void;
  onRequestQuote: () => void;
}

export function CartPanel({
  cart,
  orders,
  busy,
  onUpdateQty,
  onClearCart,
  onRequestQuote,
}: Props) {
  const hasItems = Boolean(cart && cart.items.length > 0);

  return (
    <aside className="flex flex-col gap-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <ShoppingBag className="h-4 w-4 text-brand-600" />
            Cart
            {cart && cart.item_count > 0 && (
              <span className="rounded-full bg-brand-100 px-2 py-0.5 text-[11px] font-bold text-brand-700">
                {cart.item_count}
              </span>
            )}
          </h2>
          {hasItems && (
            <button
              type="button"
              onClick={onClearCart}
              disabled={busy}
              className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-rose-600"
            >
              <Trash2 className="h-3.5 w-3.5" />
              Clear
            </button>
          )}
        </div>

        {!hasItems ? (
          <p className="mt-4 text-center text-xs text-slate-400">
            Your cart is empty. Add a safe dish from Genie&apos;s suggestions.
          </p>
        ) : (
          <div className="mt-3 space-y-3">
            <div className="rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-600">
              <span className="font-semibold text-slate-800">{cart?.restaurant_name}</span> (
              {cart?.restaurant_id}) · {cart?.restaurant_city}
            </div>

            <div className="max-h-60 space-y-2 overflow-y-auto pr-1 scrollbar-thin">
              {cart?.items.map((item) => (
                <div
                  key={item.id}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-2"
                >
                  <div className="min-w-0">
                    <div className="truncate text-xs font-semibold text-slate-800">
                      {item.dish_name}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      ₹{item.unit_price} each · ₹{item.line_total}
                    </div>
                  </div>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onUpdateQty(item.id, item.quantity - 1)}
                      className="rounded-md border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100"
                    >
                      <Minus className="h-3 w-3" />
                    </button>
                    <span className="w-5 text-center text-xs font-semibold">
                      {item.quantity}
                    </span>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onUpdateQty(item.id, item.quantity + 1)}
                      className="rounded-md border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100"
                    >
                      <Plus className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              ))}
            </div>

            <div className="space-y-1 border-t border-slate-100 pt-2.5 text-xs">
              <div className="flex justify-between text-slate-500">
                <span>Subtotal (dish prices only)</span>
                <span>₹{cart?.subtotal_inr.toLocaleString()}</span>
              </div>
              {cart?.eta_minutes && (
                <div className="flex items-center justify-between text-slate-500">
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    Estimated ETA
                  </span>
                  <span>~{cart.eta_minutes} min</span>
                </div>
              )}
              <div className="flex justify-between pt-1 text-sm font-bold text-slate-900">
                <span>Total</span>
                <span>₹{cart?.total_inr.toLocaleString()}</span>
              </div>
            </div>

            {cart?.requires_high_value_reconfirm && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800">
                Above ₹{cart.high_value_threshold.toLocaleString()}: second confirmation required
                at checkout.
              </div>
            )}

            <button
              type="button"
              disabled={busy}
              onClick={onRequestQuote}
              className="w-full rounded-xl bg-brand-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-brand-700 disabled:opacity-50"
            >
              Review &amp; Confirm Order
            </button>
          </div>
        )}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
          <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          Recent Orders
        </h3>
        {orders.length === 0 ? (
          <p className="mt-3 text-xs text-slate-400">No confirmed orders yet.</p>
        ) : (
          <div className="mt-2.5 max-h-64 space-y-2 overflow-y-auto pr-1 scrollbar-thin">
            {orders.map((order) => (
              <div
                key={order.id}
                className="rounded-xl border border-emerald-100 bg-emerald-50/40 p-2.5 text-xs"
              >
                <div className="flex items-center justify-between font-semibold text-slate-900">
                  <span className="font-mono text-[11px]">{order.id}</span>
                  <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] text-emerald-800">
                    {order.status}
                  </span>
                </div>
                <div className="mt-1 text-slate-600">{order.restaurant_name}</div>
                <div className="mt-1 flex justify-between text-[11px] text-slate-500">
                  <span>{order.items.reduce((s, i) => s + i.quantity, 0)} items</span>
                  <span className="font-semibold text-slate-800">
                    ₹{order.total_inr.toLocaleString()} · ~{order.eta_minutes}m
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </aside>
  );
}
