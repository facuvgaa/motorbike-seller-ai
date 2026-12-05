import crypto from "node:crypto";
import { Pool } from "pg";

import type { CloserRole, CloserUserRecord } from "../../../domain/models/auth.js";
import type { CloserAuthRepositoryPort } from "../../../domain/ports/authPorts.js";
import { hashPassword } from "../auth/passwordHasher.js";

/** Conecta EXCLUSIVAMENTE a `closers_auth_db` (puerto 5434) — aislada de clientes. */
export class PostgresCloserAuthAdapter implements CloserAuthRepositoryPort {
  private readonly pool: Pool;

  constructor(connectionString: string) {
    this.pool = new Pool({ connectionString });
  }

  async initSchemaAndSeed(
    defaultEmail: string,
    defaultPassword: string,
    defaultName: string
  ): Promise<void> {
    await this.pool.query(`
      CREATE TABLE IF NOT EXISTS closer_users (
        id TEXT PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'CLOSER',
        active BOOLEAN NOT NULL DEFAULT TRUE,
        password_hash TEXT NOT NULL,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
      );
    `);

    const existing = await this.findByEmail(defaultEmail);
    if (!existing) {
      const passwordHash = await hashPassword(defaultPassword);
      await this.create({
        email: defaultEmail,
        fullName: defaultName,
        passwordHash,
        role: "SUPERVISOR",
      });
    }
  }

  async findByEmail(email: string): Promise<CloserUserRecord | null> {
    const res = await this.pool.query(
      `SELECT id, email, full_name, role, active, password_hash, created_at
       FROM closer_users WHERE LOWER(email) = LOWER($1) LIMIT 1`,
      [email]
    );
    if (res.rowCount === 0) return null;
    const r = res.rows[0];
    return {
      id: r.id,
      email: r.email,
      fullName: r.full_name,
      role: r.role as CloserRole,
      active: Boolean(r.active),
      passwordHash: r.password_hash,
      createdAt: new Date(r.created_at).toISOString(),
    };
  }

  async create(input: {
    email: string;
    fullName: string;
    passwordHash: string;
    role: CloserRole;
  }): Promise<CloserUserRecord> {
    const id = crypto.randomUUID();
    const res = await this.pool.query(
      `INSERT INTO closer_users (id, email, full_name, role, active, password_hash)
       VALUES ($1, LOWER($2), $3, $4, TRUE, $5)
       RETURNING id, email, full_name, role, active, password_hash, created_at`,
      [id, input.email.trim(), input.fullName.trim(), input.role, input.passwordHash]
    );
    const r = res.rows[0];
    return {
      id: r.id,
      email: r.email,
      fullName: r.full_name,
      role: r.role as CloserRole,
      active: Boolean(r.active),
      passwordHash: r.password_hash,
      createdAt: new Date(r.created_at).toISOString(),
    };
  }

  async close(): Promise<void> {
    await this.pool.end();
  }
}
