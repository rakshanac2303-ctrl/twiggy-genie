import { useCallback, useEffect, useState } from "react";
import { Sparkles, AlertCircle } from "lucide-react";
import { api } from "./api/client";
import type { Cart, ChatMessage, Metadata, Order, Profile, Quote } from "./types";
import { ProfilePanel } from "./components/ProfilePanel";
import { ChatPanel } from "./components/ChatPanel";
import { CartPanel } from "./components/CartPanel";

const USER_ID = "demo-user";

export default function App() {
  const [metadata, setMetadata] = useState<Metadata | null>(null);
  const [profile, setProfile] = useState<Omit<Profile, "id" | "updated_at">>({
    diet: "veg",
    allergens: ["peanut"],
    city: "Bengaluru",
    delivery_address: "",
    budget: null,
  });
  const [cart, setCart] = useState<Cart | null>(null);
  const [orders, setOrders] = useState<Order[]>([]);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeQuote, setActiveQuote] = useState<Quote | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);
  const [profileDirty, setProfileDirty] = useState(false);
  const [sending, setSending] = useState(false);
  const [busyCart, setBusyCart] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [provider, setProvider] = useState<string>("");

  const flashError = (err: unknown) => {
    const msg = err instanceof Error ? err.message : "Something went wrong.";
    setToast(msg);
    setTimeout(() => setToast(null), 5000);
  };

  const refreshAll = useCallback(async () => {
    try {
      const [h, m, p, c, o] = await Promise.all([
        api.health(),
        api.metadata(),
        api.getProfile(USER_ID),
        api.getCart(USER_ID),
        api.listOrders(USER_ID),
      ]);
      setProvider(h.llm_provider);
      setMetadata(m);
      setProfile({
        diet: p.diet,
        allergens: p.allergens,
        city: p.city,
        delivery_address: p.delivery_address,
        lat: p.lat,
        lng: p.lng,
        budget: p.budget ?? null,
      });
      setCart(c);
      setOrders(o);
      setProfileDirty(false);
    } catch (err) {
      flashError(err);
    }
  }, []);

  useEffect(() => {
    void refreshAll();
  }, [refreshAll]);

  const handleSaveProfile = async () => {
    setSavingProfile(true);
    try {
      const saved = await api.saveProfile(USER_ID, profile);
      setProfile({
        diet: saved.diet,
        allergens: saved.allergens,
        city: saved.city,
        delivery_address: saved.delivery_address,
        lat: saved.lat,
        lng: saved.lng,
        budget: saved.budget ?? null,
      });
      setProfileDirty(false);
      setToast("Safety profile updated.");
      setTimeout(() => setToast(null), 2500);
    } catch (err) {
      flashError(err);
    } finally {
      setSavingProfile(false);
    }
  };

  const handleSend = async (text: string) => {
    const userMsg: ChatMessage = {
      id: `u-${Date.now()}`,
      role: "user",
      text,
      timestamp: new Date().toISOString(),
    };
    const historyPayload = messages.slice(-8).map((m) => ({ role: m.role, text: m.text }));
    setMessages((prev) => [...prev, userMsg]);
    setSending(true);
    try {
      // Ensure any toggled diet/allergen profile edits reach the backend DB before chat runs.
      if (profileDirty) {
        const saved = await api.saveProfile(USER_ID, profile);
        setProfile({
          diet: saved.diet,
          allergens: saved.allergens,
          city: saved.city,
          delivery_address: saved.delivery_address,
          lat: saved.lat,
          lng: saved.lng,
          budget: saved.budget ?? null,
        });
        setProfileDirty(false);
      }
      const res = await api.sendChat(USER_ID, text, historyPayload);
      const botMsg: ChatMessage = {
        id: `a-${Date.now()}`,
        role: "assistant",
        text: res.reply,
        provider: res.provider,
        dishes: res.recommended_dishes,
        restaurants: res.restaurants,
        pending_quote: res.pending_quote,
        intent_flags: res.intent_flags,
        tool_trace: res.tool_trace,
        timestamp: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, botMsg]);
      if (res.cart) setCart(res.cart);
      if (res.pending_quote) setActiveQuote(res.pending_quote);
    } catch (err) {
      flashError(err);
    } finally {
      setSending(false);
    }
  };

  const handleAddDish = async (dishId: string) => {
    setBusyCart(true);
    try {
      const updated = await api.addToCart(USER_ID, dishId, 1);
      setCart(updated);
      setActiveQuote(null);
    } catch (err) {
      flashError(err);
    } finally {
      setBusyCart(false);
    }
  };

  const handleUpdateQty = async (itemId: number, qty: number) => {
    setBusyCart(true);
    try {
      const updated = await api.updateCartItem(USER_ID, itemId, qty);
      setCart(updated);
      setActiveQuote(null);
    } catch (err) {
      flashError(err);
    } finally {
      setBusyCart(false);
    }
  };

  const handleClearCart = async () => {
    setBusyCart(true);
    try {
      const updated = await api.clearCart(USER_ID);
      setCart(updated);
      setActiveQuote(null);
    } catch (err) {
      flashError(err);
    } finally {
      setBusyCart(false);
    }
  };

  const handleRequestQuote = async () => {
    setBusyCart(true);
    try {
      const quote = await api.quoteOrder(USER_ID, profile.delivery_address);
      setActiveQuote(quote);
    } catch (err) {
      flashError(err);
    } finally {
      setBusyCart(false);
    }
  };

  const handleConfirmAndPlace = async (quote: Quote, highValueConfirmed: boolean) => {
    const cfm = await api.confirmQuote(USER_ID, quote.confirmation_token, highValueConfirmed);
    if (!cfm.ready_to_place) {
      throw new Error("Additional high-value confirmation required.");
    }
    const order = await api.placeOrder(
      USER_ID,
      quote.confirmation_token,
      `ui-${quote.confirmation_token}`
    );
    setActiveQuote(null);
    const [updatedCart, updatedOrders] = await Promise.all([
      api.getCart(USER_ID),
      api.listOrders(USER_ID),
    ]);
    setCart(updatedCart);
    setOrders(updatedOrders);
    setMessages((prev) => [
      ...prev,
      {
        id: `o-${Date.now()}`,
        role: "assistant",
        text: `Order confirmed! ${order.id} from ${order.restaurant_name} for ₹${order.total_inr.toLocaleString()}. Estimated arrival in ~${order.eta_minutes} minutes.`,
        timestamp: new Date().toISOString(),
      },
    ]);
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-900">Twiggy Genie</h1>
              <p className="text-xs text-slate-500">
                FastAPI Commerce · MCP Streamable HTTP · Safe AI Ordering
              </p>
            </div>
          </div>
          {provider && (
            <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[11px] font-medium text-slate-600">
              Agent: {provider}
            </span>
          )}
        </div>
      </header>

      {toast && (
        <div className="mx-auto mt-3 max-w-7xl px-4">
          <div className="flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-900">
            <AlertCircle className="h-4 w-4 shrink-0 text-amber-600" />
            {toast}
          </div>
        </div>
      )}

      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-4 px-4 py-4 lg:grid-cols-[260px_1fr_300px]">
        <ProfilePanel
          profile={profile}
          metadata={metadata}
          saving={savingProfile}
          onChange={(next) => {
            setProfile(next);
            setProfileDirty(true);
          }}
          onSave={handleSaveProfile}
        />
        <ChatPanel
          messages={messages}
          sending={sending}
          busyCart={busyCart}
          activeQuote={activeQuote}
          onSend={handleSend}
          onAddDish={handleAddDish}
          onConfirmAndPlace={handleConfirmAndPlace}
          onDismissQuote={() => setActiveQuote(null)}
        />
        <CartPanel
          cart={cart}
          orders={orders}
          busy={busyCart}
          onUpdateQty={handleUpdateQty}
          onClearCart={handleClearCart}
          onRequestQuote={handleRequestQuote}
        />
      </main>
    </div>
  );
}
