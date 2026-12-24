import { FastifyTypedInstance } from "@/types/fastify";
import { getUsers } from "./get-all";
import { getUserById } from "./get-by-id";
import { getUserByUsername } from "./get-by-username";
import { createUser } from "./create";
import { updateUser } from "./update";
import { CheckIsAdmin } from "@/middlewares/check-is-admin";

export async function userRoutes(app: FastifyTypedInstance) {
  app.register(getUsers);
  app.register(getUserById);
  app.register(getUserByUsername);
  // Regular users can update their own profile; the route checks what they send.
  app.register(updateUser);

  app.register((adminApp) => {
    adminApp.addHook("preHandler", CheckIsAdmin);
    adminApp.register(createUser);
  });
}
