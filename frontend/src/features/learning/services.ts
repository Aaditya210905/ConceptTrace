import { api } from "@/lib/api-client";
import { demo, ensureGuest } from "@/lib/auth";
import type {
  ChatReply,
  LessonContent,
  Plan,
  Report,
  Simulation,
} from "./types";
export async function get<T>(path: string) {
  return (await api.get<T>("/learning/" + path)).data;
}
export async function post<T>(path: string, body: object = {}) {
  return (await api.post<T>("/learning/" + path, body)).data;
}
export async function bootstrap() {
  await ensureGuest();
  if (!demo)
    return {
      reports: [] as Report[],
      provider: process.env.NEXT_PUBLIC_LEARNING_PROVIDER || "configured model",
      voice: true,
    };
  return get<{ reports: Report[]; provider: string; voice: boolean }>(
    "demo/reports",
  );
}
export const start = (id: string) => post<Plan>("start", { diagnosis_id: id });
export const lessonContent = (id: string) => get<LessonContent>("lesson/" + id);
export const config = (concept: string) =>
  get<Simulation>("simulation/" + concept);
export const ask = (
  lesson_id: string,
  message: string,
  mode: string,
  use_ai: boolean,
) => post<ChatReply>("tutor/chat", { lesson_id, message, mode, use_ai });
