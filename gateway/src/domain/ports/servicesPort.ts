import type { UploadedFile } from "../models/chat.js";

export interface VisionIngestResult {
  status: string;
  event_id: string;
  image_id: string;
}

export interface SellReplyResult {
  chat_id: string;
  reply: string;
  sales_lead_code?: string | null;
  conversation_completed?: boolean;
}

export interface VisionServicePort {
  ingest(
    chatId: string,
    file: UploadedFile,
    userMessage?: string
  ): Promise<VisionIngestResult>;
}

export interface SellServicePort {
  chat(chatId: string, userMessage: string): Promise<SellReplyResult>;
  closeConversation(chatId: string): Promise<unknown>;
  listConversations(limit?: number): Promise<unknown>;
}

export interface BitacoraServicePort {
  listEntries(statusFilter?: string): Promise<unknown>;
  getEntryDetail(code: string, includeAiSummary?: boolean): Promise<unknown>;
  reviewEntry(
    code: string,
    payload: { decision: "APPROVE" | "REJECT"; reviewed_by: string; human_notes?: string }
  ): Promise<unknown>;
}

export interface CatalogServicePort {
  searchMotorbikes(params: Record<string, string>): Promise<unknown>;
}
