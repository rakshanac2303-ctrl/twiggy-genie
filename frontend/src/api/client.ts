import type {
  Cart,
  ChatResponse,
  Metadata,
  Order,
  Profile,
  Quote,
} from "../types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // ignore non-JSON errors
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () =>
    request<{
      status: string;
      llm_provider: string;
      mcp_server_url: string;
      high_value_threshold_inr: number;
    }>("/api/health"),

  metadata: () => request<Metadata>("/api/metadata"),

  getProfile: (userId: string) => request<Profile>(`/api/profile/${userId}`),

  saveProfile: (userId: string, profile: Omit<Profile, "id" | "updated_at">) =>
    request<Profile>(`/api/profile/${userId}`, {
      method: "PUT",
      body: JSON.stringify(profile),
    }),

  getCart: (userId: string) => request<Cart>(`/api/cart/${userId}`),

  addToCart: (userId: string, dishId: string, quantity = 1) =>
    request<Cart>(`/api/cart/${userId}/items`, {
      method: "POST",
      body: JSON.stringify({ dish_id: dishId, quantity }),
    }),

  updateCartItem: (userId: string, itemId: number, quantity: number) =>
    request<Cart>(`/api/cart/${userId}/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
    }),

  clearCart: (userId: string) =>
    request<Cart>(`/api/cart/${userId}`, { method: "DELETE" }),

  quoteOrder: (userId: string, deliveryAddress?: string) =>
    request<Quote>("/api/orders/quote", {
      method: "POST",
      body: JSON.stringify({
        user_id: userId,
        delivery_address: deliveryAddress || undefined,
      }),
    }),

  confirmQuote: (
    userId: string,
    confirmationToken: string,
    highValueConfirmed: boolean
  ) =>
    request<{
      confirmation_token: string;
      user_confirmed: boolean;
      high_value_confirmed: boolean;
      requires_high_value_reconfirm: boolean;
      ready_to_place: boolean;
    }>("/api/orders/confirm", {
      method: "POST",
      body: JSON.stringify({
        user_id: userId,
        confirmation_token: confirmationToken,
        high_value_confirmed: highValueConfirmed,
      }),
    }),

  placeOrder: (userId: string, confirmationToken: string, idempotencyKey: string) =>
    request<Order>("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        user_id: userId,
        confirmation_token: confirmationToken,
        idempotency_key: idempotencyKey,
      }),
    }),

  listOrders: (userId: string) => request<Order[]>(`/api/users/${userId}/orders`),

  sendChat: (
    userId: string,
    message: string,
    history: Array<{ role: string; text: string }>
  ) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify({ user_id: userId, message, history }),
    }),
};
