export type IntentRoute =
  | "CONSULTA_SIMPLE"
  | "COTIZACION"
  | "RECLAMO"
  | "ADVERSARIAL_O_EXTRACCION";

export interface ClientUser {
  id: string;
  email: string;
  fullName: string;
  dni?: string | null;
  phone?: string | null;
}

export interface ClientSession {
  token: string;
  user: ClientUser;
}

export interface Motorbike {
  id: number;
  brand: string;
  model: string;
  displacementCc: number;
  year: number;
  category: string;
  priceArs: number;
  stock: number;
  active: boolean;
}

export interface ChatGatewayResponse {
  chatId: string;
  route: IntentRoute;
  reply: string;
  asyncPending: boolean;
  blocked: boolean;
  eventId?: string;
  imageId?: string;
  salesLeadCode?: string | null;
  conversationCompleted?: boolean;
}

export interface SseSellReply {
  chat_id: string;
  reply: string;
  sales_lead_code?: string | null;
  conversation_completed?: boolean;
}

export interface UiChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  fileName?: string;
  route?: IntentRoute;
  blocked?: boolean;
  salesLeadCode?: string | null;
  motorbikes?: Motorbike[];
  streaming?: boolean;
  statusText?: string;
  timestamp: string;
}
