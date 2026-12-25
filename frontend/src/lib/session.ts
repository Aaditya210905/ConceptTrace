import axios from "axios"
import { createClient } from "@supabase/supabase-js"

export const baseURL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1"
let supabase: ReturnType<typeof createClient> | null | undefined
export const guestKey = "ct.guest"
let signingIn: Promise<string> | undefined

async function identity(): Promise<string> {
  if (supabase === undefined) {
    const { data } = await axios.get<{url?: string; publishable_key?: string}>(
      baseURL + "/auth/config", {timeout: 10000}
    )
    supabase = data.url && data.publishable_key ? createClient(data.url, data.publishable_key) : null
  }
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

export function authorize() {
  signingIn ??= identity().finally(() => { signingIn = undefined })
  return signingIn.then(token => "Bearer " + token)
}
