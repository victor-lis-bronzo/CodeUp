import fastify from "fastify";
import {
  serializerCompiler,
  validatorCompiler,
} from "fastify-type-provider-zod";
import jwt from "jsonwebtoken";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { errorHandler } from "@/errors/error-handler";
import { authenticate } from "@/middlewares/auth";
import { userRoutes } from "@/routes/user";
import { UserService } from "@/services/user";

vi.mock("@/services/user", () => ({
  UserService: { createUser: vi.fn(), updateUser: vi.fn() },
}));

const ADMIN = { id: 1, type: "ADMIN" };
const REGULAR = { id: 2, type: "REGULAR" };

// Same setup as src/app.ts, which starts the server when imported.
function send(
  method: "POST" | "PUT",
  url: string,
  user: typeof ADMIN | null,
  payload: object
) {
  const app = fastify();
  app.setErrorHandler(errorHandler);
  app.setValidatorCompiler(validatorCompiler);
  app.setSerializerCompiler(serializerCompiler);
  app.addHook("preHandler", authenticate);
  app.register(userRoutes, { prefix: "/user" });

  const token = user && jwt.sign({ user }, process.env.JWT_SECRET as string);
  return app.inject({
    method,
    url,
    payload,
    headers: token ? { authorization: `Bearer ${token}` } : {},
  });
}

const newUser = {
  name: "New",
  username: "new",
  email: "new@example.com",
  password: "test-password",
};

describe("user management permissions", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(console, "error").mockImplementation(() => {});
  });

  describe("POST /user", () => {
    it("lets an admin create users", async () => {
      const response = await send("POST", "/user/", ADMIN, newUser);

      expect(response.statusCode).toBe(201);
      expect(UserService.createUser).toHaveBeenCalledOnce();
    });

    it.each([
      ["a regular user", REGULAR, 403],
      ["an anonymous caller", null, 401],
    ])("refuses %s", async (_name, user, status) => {
      const response = await send("POST", "/user/", user, newUser);

      expect(response.statusCode).toBe(status);
      expect(UserService.createUser).not.toHaveBeenCalled();
    });
  });

  describe("PUT /user/:id", () => {
    it("lets an admin change userType and isActive of any user", async () => {
      const changes = { userType: "ADMIN", isActive: false };
      const response = await send("PUT", "/user/2", ADMIN, changes);

      expect(response.statusCode).toBe(204);
      expect(UserService.updateUser).toHaveBeenCalledWith(
        2,
        expect.objectContaining(changes)
      );
    });

    it("lets a regular user update their own profile", async () => {
      const response = await send("PUT", "/user/2", REGULAR, { name: "Me" });

      expect(response.statusCode).toBe(204);
      expect(UserService.updateUser).toHaveBeenCalledWith(
        2,
        expect.objectContaining({ name: "Me" })
      );
    });

    it.each([
      ["another user's profile", "/user/3", { name: "Someone" }],
      ["their own userType", "/user/2", { userType: "ADMIN" }],
      ["their own isActive", "/user/2", { name: "Me", isActive: false }],
    ])("refuses a regular user changing %s", async (_name, url, changes) => {
      const response = await send("PUT", url, REGULAR, changes);

      expect(response.statusCode).toBe(403);
      expect(UserService.updateUser).not.toHaveBeenCalled();
    });

    it("refuses an anonymous caller", async () => {
      const response = await send("PUT", "/user/2", null, { name: "Me" });

      expect(response.statusCode).toBe(401);
      expect(UserService.updateUser).not.toHaveBeenCalled();
    });
  });
});
