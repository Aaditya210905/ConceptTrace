import axios from "axios"
import { createClient } from "@supabase/supabase-js"

const baseURL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"
const url = process.env.NEXT_PUBLIC_SUPABASE_URL
const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
const supabase = url && key ? createClient(url, key) : null
const guestKey = "ct.guest"
let signingIn: Promise<string> | undefined

async function identity(): Promise<string> {
  if (supabase) {
    const session = (await supabase.auth.getSession()).data.session
    if (session) return session.access_token
    const { data, error } = await supabase.auth.signInAnonymously()
    if (error || !data.session) throw new Error("Unable to start a guest session.")
    return data.session.access_token
  }
  const previous = sessionStorage.getItem(guestKey)
  if (previous) return previous
  const { data } = await axios.post(baseURL + "/auth/guest", {}, {timeout:10000})
  sessionStorage.setItem(guestKey, data.access_token)
  return data.access_token
}

// Replace this adapter with the shared authenticated Axios instance at integration.
const client = axios.create({baseURL, timeout:20000})
client.interceptors.request.use(async config => {
  if (!["/diagnosis/topics", "/diagnosis/subjects"].includes(config.url || "")) {
    signingIn ??= identity().finally(() => { signingIn = undefined })
    config.headers.Authorization = "Bearer " + await signingIn
  }
  return config
})

export async function request<T>(path:string, body?:object, timeout=20000):Promise<T> {
  try {
    const result = await client.request<T>({timeout, url:"/diagnosis/"+path, data:body, method:body?"POST":"GET"})
    return result.data
  } catch (e) {
    if (axios.isAxiosError(e)) {
      if (e.response?.status===401) sessionStorage.removeItem(guestKey)
      const detail = e.response?.data?.detail
      if (typeof detail==="string") throw new Error(detail)
      if (e.response?.status===422) throw new Error("Check your answer and try again.")
      if (!e.response) throw new Error("Can’t reach the diagnosis API. Check the connection and retry.")
    }
    throw new Error("Unable to load this session. Please try again.")
  }
}
