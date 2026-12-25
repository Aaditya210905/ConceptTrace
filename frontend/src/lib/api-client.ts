import axios from "axios";
import { baseURL, authorize, guestKey } from "./session";

export const api = axios.create({
  baseURL,
  timeout: 60000,
});
api.interceptors.request.use(async (config) => {
  if (process.env.NEXT_PUBLIC_LEARNING_DEMO !== "true" || !config.url?.startsWith("/learning/")) {
    if (config.url !== "/diagnosis/subjects") config.headers.Authorization = await authorize();
    return config;
  }
  const token = localStorage.getItem("ct.token");
  if (token) config.headers.Authorization = "Bearer " + token;
  return config;
});
api.interceptors.response.use(undefined, (error) => {
  if (error.response?.status === 401 && !error.config?.url?.startsWith("/learning/demo/"))
    sessionStorage.removeItem(guestKey);
  return Promise.reject(error);
});

export function describe(error: unknown) {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail;
    if (typeof detail === "string") return detail;
    if (error.response?.status === 422)
      return "Check your answer and try again.";
    if (!error.response)
      return "The learning API is unavailable. Check your connection and try again.";
  }
  return "We couldn’t load this step. Please try again.";
}
