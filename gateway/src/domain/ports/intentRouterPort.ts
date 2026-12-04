import type { IntentRoute } from "../models/chat.js";

export interface IntentRouterPort {
  /** Clasifica el mensaje del usuario usando el modelo `qwen-router` fine-tuneado. */
  classify(message: string): Promise<IntentRoute>;
}
