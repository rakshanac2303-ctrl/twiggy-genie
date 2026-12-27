export type DietType = "veg" | "jain" | "egg" | "nonveg";
export type VegType = "veg" | "egg" | "nonveg";

export interface Metadata {
  cities: string[];
  cuisines: string[];
  allergens: string[];
  total_restaurants: number;
  open_restaurants: number;
  total_dishes: number;
  high_value_threshold_inr: number;
  ingredients_available: boolean;
  eta_formula: string;
  pricing_note: string;
  allergen_note: string;
}

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  untrusted_description: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  eta_minutes?: number | null;
  distance_km?: number | null;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  restaurant_name?: string | null;
  city?: string | null;
  cuisine?: string | null;
  restaurant_is_open?: boolean | null;
  name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  eta_minutes?: number | null;
  distance_km?: number | null;
}

export interface Profile {
  id: string;
  diet: DietType;
  allergens: string[];
  city: string;
  delivery_address: string;
  lat?: number | null;
  lng?: number | null;
  budget?: number | null;
  updated_at?: string;
}

export interface CartItem {
  id: number;
  dish_id: string;
  dish_name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  unit_price: number;
  quantity: number;
  line_total: number;
  prep_minutes: number;
}

export interface Cart {
  user_id: string;
  restaurant_id: string | null;
  restaurant_name: string | null;
  restaurant_city: string | null;
  restaurant_is_open: boolean | null;
  items: CartItem[];
  subtotal_inr: number;
  total_inr: number;
  item_count: number;
  eta_minutes: number | null;
  high_value_threshold: number;
  requires_high_value_reconfirm: boolean;
}

export interface Quote {
  confirmation_token: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  delivery_address: string;
  subtotal_inr: number;
  total_inr: number;
  eta_minutes: number;
  distance_km: number;
  items: CartItem[];
  warnings: string[];
  requires_confirmation: boolean;
  requires_high_value_reconfirm: boolean;
  high_value_threshold: number;
  expires_at: string;
}

export interface OrderItem {
  dish_id: string;
  dish_name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface Order {
  id: string;
  user_id: string;
  restaurant_id: string;
  restaurant_name: string;
  idempotency_key: string;
  subtotal_inr: number;
  total_inr: number;
  eta_minutes: number;
  delivery_address: string;
  status: string;
  high_value_reconfirmed: boolean;
  created_at: string;
  items: OrderItem[];
}

export interface ChatResponse {
  reply: string;
  provider: string;
  intent_flags: Record<string, unknown>;
  recommended_dishes: Dish[];
  restaurants: Restaurant[];
  pending_quote: Quote | null;
  cart: Cart | null;
  tool_trace: Array<Record<string, unknown>>;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  provider?: string;
  dishes?: Dish[];
  restaurants?: Restaurant[];
  pending_quote?: Quote | null;
  intent_flags?: Record<string, unknown>;
  tool_trace?: Array<Record<string, unknown>>;
  timestamp: string;
}
