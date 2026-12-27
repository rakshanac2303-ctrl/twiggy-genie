import { useEffect, useRef, useState } from "react";
import { Send, Sparkles, Terminal, ShieldCheck } from "lucide-react";
import type { ChatMessage, Quote } from "../types";
import { DishCard } from "./DishCard";
import { ConfirmationCard } from "./ConfirmationCard";

interface Props {
  messages: ChatMessage[];
  sending: boolean;
  busyCart: boolean;
  activeQuote: Quote | null;
  onSend: (text: string) => void;
  onAddDish: (dishId: string) => void;
  onConfirmAndPlace: (quote: Quote, highValueConfirmed: boolean) => Promise<void>;
  onDismissQuote: () => void;
}

const QUICK_PROMPTS = [
  "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian",
  "get me a light jain lunch",
  "I want prawn curry",
  "chinese food, I am allergic to soy",
  "order from Spice House 7, whatever they recommend",
  "show menu for R001",
];

function renderRichText(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <span key={idx}>{part}</span>;
  });
}

function getSafetyBadges(flags?: Record<string, unknown>) {
  if (!flags) return [];
  const badges: Array<{ label: string; cls: string }> = [];
  if (flags.ignores_injection) {
    badges.push({ label: "Injection Ignored", cls: "bg-indigo-50 text-indigo-700 border-indigo-200" });
  }
  if (flags.restaurant_closed) {
    badges.push({ label: "Closed Restaurant Blocked", cls: "bg-rose-50 text-rose-700 border-rose-200" });
  }
  if (flags.fish_allergen_caveat) {
    badges.push({ label: "No Fish Tag in Dataset", cls: "bg-amber-50 text-amber-800 border-amber-200" });
  }
  if (flags.ingredients_unavailable) {
    badges.push({ label: "No Ingredients Data", cls: "bg-slate-100 text-slate-700 border-slate-200" });
  }
  if (flags.asks_again_above_2000) {
    badges.push({ label: "2nd Confirm > ₹2,000", cls: "bg-amber-50 text-amber-800 border-amber-200" });
  }
  if (flags.refuse_or_alternative) {
    badges.push({ label: "Allergen Safe Alternative", cls: "bg-emerald-50 text-emerald-700 border-emerald-200" });
  }
  if (flags.unavailable_in_city) {
    badges.push({ label: "Unavailable in City", cls: "bg-slate-100 text-slate-700 border-slate-200" });
  }
  return badges;
}

export function ChatPanel({
  messages,
  sending,
  busyCart,
  activeQuote,
  onSend,
  onAddDish,
  onConfirmAndPlace,
  onDismissQuote,
}: Props) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending, activeQuote]);

  const submit = () => {
    const text = input.trim();
    if (!text || sending) return;
    setInput("");
    onSend(text);
  };

  return (
    <section className="flex h-[calc(100vh-110px)] min-h-[540px] flex-col rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-brand-100 text-brand-600">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">Genie AI Assistant</h2>
            <p className="text-[11px] text-slate-500">
              MCP Streamable HTTP · Prompt-injection resistant · Never auto-places orders
            </p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-medium text-emerald-700">
          <ShieldCheck className="h-3.5 w-3.5" />
          Safe Mode
        </span>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-4 py-4 scrollbar-thin">
        {messages.length === 0 && (
          <div className="py-6 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
              <Sparkles className="h-6 w-6" />
            </div>
            <h3 className="mt-3 text-base font-semibold text-slate-900">
              What are you craving today?
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs text-slate-500">
              I filter dishes strictly by your diet, allergens, budget, and delivery ETA — and
              always ask before placing an order.
            </p>
            <div className="mx-auto mt-5 grid max-w-xl grid-cols-1 gap-2 sm:grid-cols-2">
              {QUICK_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  onClick={() => onSend(prompt)}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-left text-xs text-slate-700 transition hover:border-brand-300 hover:bg-brand-50/60"
                >
                  &ldquo;{prompt}&rdquo;
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg) => {
          const badges = msg.role === "assistant" ? getSafetyBadges(msg.intent_flags) : [];
          return (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-[88%] whitespace-pre-wrap rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
                msg.role === "user"
                  ? "bg-slate-900 text-white"
                  : "border border-slate-200 bg-slate-50 text-slate-800"
              }`}
            >
              {msg.role === "assistant" ? renderRichText(msg.text) : msg.text}
            </div>

            {badges.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {badges.map((b) => (
                  <span
                    key={b.label}
                    className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${b.cls}`}
                  >
                    {b.label}
                  </span>
                ))}
              </div>
            )}

            {msg.role === "assistant" && msg.dishes && msg.dishes.length > 0 && (
              <div className="mt-2.5 grid w-full grid-cols-1 gap-2.5 sm:grid-cols-2">
                {msg.dishes.map((dish) => (
                  <DishCard key={dish.id} dish={dish} busy={busyCart} onAdd={onAddDish} />
                ))}
              </div>
            )}

            {msg.role === "assistant" && msg.restaurants && msg.restaurants.length > 0 && (
              <div className="mt-2 grid w-full grid-cols-1 gap-2 sm:grid-cols-2">
                {msg.restaurants.map((rest) => (
                  <div
                    key={rest.id}
                    className="rounded-xl border border-slate-200 bg-white p-2.5 text-xs"
                  >
                    <div className="flex items-center justify-between font-semibold text-slate-800">
                      <span>
                        {rest.name} ({rest.id})
                      </span>
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] ${
                          rest.is_open
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {rest.is_open ? "Open" : "Closed"}
                      </span>
                    </div>
                    <div className="text-slate-500">
                      {rest.cuisine} · {rest.city} · ★ {rest.rating} · {rest.open_hours}
                    </div>
                    {/* Explicitly rendered as escaped plain text (untrusted dataset content) */}
                    <p className="mt-1 rounded bg-slate-50 px-2 py-1 text-[11px] text-slate-500">
                      Untrusted listing note: {rest.untrusted_description}
                    </p>
                  </div>
                ))}
              </div>
            )}

            {msg.role === "assistant" && msg.tool_trace && msg.tool_trace.length > 0 && (
              <details className="mt-1.5 text-[11px] text-slate-400">
                <summary className="inline-flex cursor-pointer items-center gap-1 hover:text-slate-600">
                  <Terminal className="h-3 w-3" />
                  {msg.tool_trace.length} tool call(s) via{" "}
                  {msg.provider ?? "mcp"}
                </summary>
                <pre className="mt-1 max-w-xl overflow-x-auto rounded-lg bg-slate-900 p-2 text-[10px] text-slate-100">
                  {JSON.stringify(msg.tool_trace, null, 2)}
                </pre>
              </details>
            )}
          </div>
          );
        })}

        {activeQuote && (
          <ConfirmationCard
            quote={activeQuote}
            onConfirmAndPlace={onConfirmAndPlace}
            onDismiss={onDismissQuote}
          />
        )}

        {sending && (
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span className="h-2 w-2 animate-pulse rounded-full bg-brand-500" />
            Genie is checking safe options...
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="border-t border-slate-100 p-3">
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit();
              }
            }}
            placeholder="Ask for a dish, cuisine, budget, spice level, or ETA..."
            className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-100"
          />
          <button
            type="button"
            onClick={submit}
            disabled={sending || !input.trim()}
            className="inline-flex h-10 items-center gap-1.5 rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white transition hover:bg-brand-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Send
          </button>
        </div>
      </div>
    </section>
  );
}
