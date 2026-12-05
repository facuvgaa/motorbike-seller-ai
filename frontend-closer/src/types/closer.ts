export interface CloserUser {
  id: string;
  email: string;
  fullName: string;
  role: "CLOSER" | "SUPERVISOR";
  active: boolean;
}

export interface CloserSession {
  token: string;
  user: CloserUser;
}

export interface BitacoraMessage {
  role: "user" | "assistant";
  content: string;
  created_at?: string | null;
}

export interface AiSummary {
  headline: string;
  bullet_points: string[];
  risk_flags: string[];
  recommended_action: "APPROVE" | "REVIEW_CAREFULLY" | "REJECT";
}

export interface BitacoraEntry {
  code: string;
  status: string;
  chat_id: string;
  motorbike_id: number;
  motorbike_label: string;
  financing_plan_name?: string | null;
  installments?: number | null;
  list_price_ars?: number | null;
  registration_total_ars?: number | null;
  on_road_price_ars?: number | null;
  include_registration_in_financing: boolean;
  down_payment_ars?: number | null;
  total_cash_upfront_ars?: number | null;
  monthly_installment_ars?: number | null;
  net_salary_ars?: number | null;
  customer_accepted: boolean;
  stock_reserved: boolean;
  customer_name?: string | null;
  customer_dni?: string | null;
  customer_contact?: string | null;
  document_s3_url?: string | null;
  document_presigned_url?: string | null;
  observations?: string | null;
  reviewed_by?: string | null;
  human_notes?: string | null;
  created_at?: string | null;
  reviewed_at?: string | null;
  messages: BitacoraMessage[];
  ai_summary?: AiSummary | null;
}
