import type {
  AuthSession,
  ClientUser,
  CloserRole,
  CloserUser,
} from "../../domain/models/auth.js";
import type {
  ClientAuthRepositoryPort,
  CloserAuthRepositoryPort,
  TokenServicePort,
} from "../../domain/ports/authPorts.js";
import {
  hashPassword,
  verifyPassword,
} from "../../infrastructure/adapters/auth/passwordHasher.js";

export class AuthError extends Error {
  constructor(
    public readonly statusCode: number,
    message: string
  ) {
    super(message);
  }
}

export class ClientAuthUseCase {
  constructor(
    private readonly repo: ClientAuthRepositoryPort,
    private readonly tokens: TokenServicePort
  ) {}

  async register(input: {
    email: string;
    password: string;
    fullName: string;
    dni?: string;
    phone?: string;
  }): Promise<AuthSession<ClientUser>> {
    if (!input.email?.includes("@") || !input.password || input.password.length < 6) {
      throw new AuthError(400, "Email válido y contraseña de al menos 6 caracteres requeridos");
    }
    if (!input.fullName?.trim()) {
      throw new AuthError(400, "El nombre completo es obligatorio");
    }

    const existing = await this.repo.findByEmail(input.email);
    if (existing) {
      throw new AuthError(409, "Ya existe una cuenta de cliente con ese email");
    }

    const passwordHash = await hashPassword(input.password);
    const created = await this.repo.create({
      email: input.email,
      fullName: input.fullName,
      passwordHash,
      dni: input.dni,
      phone: input.phone,
    });

    const user: ClientUser = {
      id: created.id,
      email: created.email,
      fullName: created.fullName,
      dni: created.dni,
      phone: created.phone,
      createdAt: created.createdAt,
    };
    const token = this.tokens.signClient({
      sub: user.id,
      email: user.email,
      fullName: user.fullName,
    });
    return { token, user };
  }

  async login(email: string, password: string): Promise<AuthSession<ClientUser>> {
    const record = await this.repo.findByEmail(email || "");
    if (!record || !(await verifyPassword(password || "", record.passwordHash))) {
      throw new AuthError(401, "Credenciales inválidas");
    }

    const user: ClientUser = {
      id: record.id,
      email: record.email,
      fullName: record.fullName,
      dni: record.dni,
      phone: record.phone,
      createdAt: record.createdAt,
    };
    const token = this.tokens.signClient({
      sub: user.id,
      email: user.email,
      fullName: user.fullName,
    });
    return { token, user };
  }
}

export class CloserAuthUseCase {
  constructor(
    private readonly repo: CloserAuthRepositoryPort,
    private readonly tokens: TokenServicePort
  ) {}

  async login(email: string, password: string): Promise<AuthSession<CloserUser>> {
    const record = await this.repo.findByEmail(email || "");
    if (
      !record ||
      !record.active ||
      !(await verifyPassword(password || "", record.passwordHash))
    ) {
      throw new AuthError(401, "Credenciales de closer inválidas");
    }

    const user: CloserUser = {
      id: record.id,
      email: record.email,
      fullName: record.fullName,
      role: record.role,
      active: record.active,
      createdAt: record.createdAt,
    };
    const token = this.tokens.signCloser({
      sub: user.id,
      email: user.email,
      fullName: user.fullName,
      role: user.role,
    });
    return { token, user };
  }

  async registerCloser(input: {
    email: string;
    password: string;
    fullName: string;
    role?: CloserRole;
  }): Promise<CloserUser> {
    if (!input.email?.includes("@") || !input.password || input.password.length < 8) {
      throw new AuthError(400, "Email válido y contraseña de al menos 8 caracteres requeridos");
    }
    const existing = await this.repo.findByEmail(input.email);
    if (existing) {
      throw new AuthError(409, "Ya existe un closer con ese email");
    }
    const passwordHash = await hashPassword(input.password);
    const created = await this.repo.create({
      email: input.email,
      fullName: input.fullName,
      passwordHash,
      role: input.role ?? "CLOSER",
    });
    return {
      id: created.id,
      email: created.email,
      fullName: created.fullName,
      role: created.role,
      active: created.active,
      createdAt: created.createdAt,
    };
  }
}
