import type {
  ClientTokenClaims,
  ClientUserRecord,
  CloserRole,
  CloserTokenClaims,
  CloserUserRecord,
} from "../models/auth.js";

export interface ClientAuthRepositoryPort {
  findByEmail(email: string): Promise<ClientUserRecord | null>;
  create(input: {
    email: string;
    fullName: string;
    passwordHash: string;
    dni?: string;
    phone?: string;
  }): Promise<ClientUserRecord>;
}

export interface CloserAuthRepositoryPort {
  findByEmail(email: string): Promise<CloserUserRecord | null>;
  create(input: {
    email: string;
    fullName: string;
    passwordHash: string;
    role: CloserRole;
  }): Promise<CloserUserRecord>;
}

export interface TokenServicePort {
  signClient(claims: Omit<ClientTokenClaims, "aud">): string;
  verifyClient(token: string): ClientTokenClaims;
  signCloser(claims: Omit<CloserTokenClaims, "aud">): string;
  verifyCloser(token: string): CloserTokenClaims;
}
