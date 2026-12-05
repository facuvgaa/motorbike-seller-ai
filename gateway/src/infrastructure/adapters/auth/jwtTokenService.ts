import jwt from "jsonwebtoken";

import type {
  ClientTokenClaims,
  CloserTokenClaims,
} from "../../../domain/models/auth.js";
import type { TokenServicePort } from "../../../domain/ports/authPorts.js";

/**
 * Emite y verifica JWTs con secretos y audiencias completamente aislados
 * entre Clientes (`aud: "client"`) y Closers (`aud: "closer"`).
 */
export class JwtTokenService implements TokenServicePort {
  constructor(
    private readonly clientSecret: string,
    private readonly closerSecret: string,
    private readonly expiresInSeconds: number = 60 * 60 * 12
  ) {
    if (clientSecret === closerSecret) {
      throw new Error(
        "CLIENT_JWT_SECRET y CLOSER_JWT_SECRET deben ser secretos distintos"
      );
    }
  }

  signClient(claims: Omit<ClientTokenClaims, "aud">): string {
    return jwt.sign(claims, this.clientSecret, {
      audience: "client",
      expiresIn: this.expiresInSeconds,
    });
  }

  verifyClient(token: string): ClientTokenClaims {
    const decoded = jwt.verify(token, this.clientSecret, {
      audience: "client",
    }) as jwt.JwtPayload;
    return {
      sub: String(decoded.sub),
      email: String(decoded.email),
      fullName: String(decoded.fullName),
      aud: "client",
    };
  }

  signCloser(claims: Omit<CloserTokenClaims, "aud">): string {
    return jwt.sign(claims, this.closerSecret, {
      audience: "closer",
      expiresIn: this.expiresInSeconds,
    });
  }

  verifyCloser(token: string): CloserTokenClaims {
    const decoded = jwt.verify(token, this.closerSecret, {
      audience: "closer",
    }) as jwt.JwtPayload;
    return {
      sub: String(decoded.sub),
      email: String(decoded.email),
      fullName: String(decoded.fullName),
      role: decoded.role as CloserTokenClaims["role"],
      aud: "closer",
    };
  }
}
