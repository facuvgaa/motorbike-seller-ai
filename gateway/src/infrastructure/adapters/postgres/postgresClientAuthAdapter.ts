import crypto from "node:crypto";
import { Pool } from "pg";

import type { ClientUserRecord } from "../../../domain/models/auth.js";
import type { ClientAuthRepositoryPort } from "../../../domain/ports/authPorts.js";

/** Conecta EXCLUSIVAMENTE a `clients_auth_db` (puerto 5433) — aislada de closers y catálogo. */
export class PostgresClientAuthAdapter implements ClientAuthRepositoryPort {
  private readonly pool: Pool;

  constructor(connectionString: string) {
    this.pool = new Pool({ connectionString });
  }

  async initSchema(): Promise<void> {
    await this.pool.query(`
      CREATE TABLE IF NOT EXISTS client_users (
        id TEXT PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        dni TEXT,
        phone TEXT,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
      );
    `);
  }

  async findByEmail(email: string): Promise<ClientUserRecord | null> {
    const res = await this.pool.query(
      `SELECT id, email, full_name, dni, phone, password_hash, created_at
       FROM client_users WHERE LOWER(email) = LOWER($1) LIMIT 1`,
      [email]
    );
    if (res.rowCount === 0) return null;
    const r = res.rows[0];
    return {
      id: r.id,
      email: r.email,
      fullName: r.full_name,
      dni: r.dni,
      phone: r.phone,
      passwordHash: r.password_hash,
      createdAt: new Date(r.created_at).toISOString(),
    };
  }

  async create(input: {
    email: string;
    fullName: string;
    passwordHash: string;
    dni?: string;
    phone?: string;
  }): Promise<ClientUserRecord> {
    const id = crypto.randomUUID();
    const res = await this.pool.query(
      `INSERT INTO client_users (id, email, full_name, dni, phone, password_hash)
       VALUES ($1, LOWER($2), $3, $4, $5, $6)
       RETURNING id, email, full_name, dni, phone, password_hash, created_at`,
      [
        id,
        input.email.trim(),
        input.fullName.trim(),
        input.dni?.trim() || null,
        input.phone?.trim() || null,
        input.passwordHash,
      ]
    );
    const r = res.rows[0];
    return {
      id: r.id,
      email: r.email,
      fullName: r.full_name,
      dni: r.dni,
      phone: r.phone,
      passwordHash: r.password_hash,
      createdAt: new Date(r.created_at).toISOString(),
    };
  }

  async close(): Promise<void> {
    await this.pool.end();
  }
}
