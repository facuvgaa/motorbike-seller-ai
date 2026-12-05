export interface ClientUser {
  id: string;
  email: string;
  fullName: string;
  dni?: string | null;
  phone?: string | null;
  createdAt: string;
}

export interface ClientUserRecord extends ClientUser {
  passwordHash: string;
}

export type CloserRole = "CLOSER" | "SUPERVISOR";

export interface CloserUser {
  id: string;
  email: string;
  fullName: string;
  role: CloserRole;
  active: boolean;
  createdAt: string;
}

export interface CloserUserRecord extends CloserUser {
  passwordHash: string;
}

export interface AuthSession<T> {
  token: string;
  user: T;
}

export interface ClientTokenClaims {
  sub: string;
  email: string;
  fullName: string;
  aud: "client";
}

export interface CloserTokenClaims {
  sub: string;
  email: string;
  fullName: string;
  role: CloserRole;
  aud: "closer";
}
