import axios from "axios";
export const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1",
  timeout: 60000,
});
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("ct.token");
  if (token) config.headers.Authorization = "Bearer " + token;
  return config;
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
