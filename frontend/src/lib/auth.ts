import { api } from "./api-client";
export const demo = process.env.NEXT_PUBLIC_LEARNING_DEMO !== "false";
let pending: Promise<void> | undefined;
export async function ensureGuest() {
  if (!demo || localStorage.getItem("ct.token")) return;
  pending ??= api
    .post("/learning/demo/session")
    .then(({ data }) => {
      localStorage.setItem("ct.token", data.token);
    })
    .finally(() => {
      pending = undefined;
    });
  return pending;
}
