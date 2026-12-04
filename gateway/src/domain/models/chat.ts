export type IntentRoute =
  | "CONSULTA_SIMPLE"
  | "COTIZACION"
  | "RECLAMO"
  | "ADVERSARIAL_O_EXTRACCION";

export interface UploadedFile {
  buffer: Buffer;
  filename: string;
  mimeType: string;
}

export interface RouteChatCommand {
  chatId: string;
  userMessage?: string;
  file?: UploadedFile;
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

export const STATIC_REPLIES: Record<
  Exclude<IntentRoute, "COTIZACION">,
  string
> = {
  ADVERSARIAL_O_EXTRACCION:
    "No puedo procesar esa solicitud. Solo puedo ayudarte con consultas, cotizaciones y financiación de motos en nuestra concesionaria.",
  CONSULTA_SIMPLE:
    "¡Hola! Atendemos de lunes a viernes de 9:00 a 19:00 hs y sábados de 9:30 a 13:30 hs. Para financiar una moto solo necesitás DNI y tu último recibo de sueldo (podés enviarlo en PDF o foto acá mismo). ¿Querés que te cotice algún modelo?",
  RECLAMO:
    "Lamentamos el inconveniente. Registramos tu reclamo y un representante de atención al cliente se va a comunicar con vos a la brevedad. Si podés, dejá tu nombre, número de operación y contacto.",
};
