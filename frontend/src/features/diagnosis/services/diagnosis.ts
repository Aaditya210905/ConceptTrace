import axios from "axios"
import { api as client } from "../../../lib/api-client"

export async function request<T>(path:string, body?:object, timeout=20000):Promise<T> {
  try {
    const result = await client.request<T>({timeout, url:"/diagnosis/"+path, data:body, method:body?"POST":"GET"})
    return result.data
  } catch (e) {
    if (axios.isAxiosError(e)) {
      const detail = e.response?.data?.detail
      if (typeof detail==="string") throw new Error(detail)
      if (e.response?.status===422) throw new Error("Check your answer and try again.")
      if (!e.response) throw new Error("Can’t reach the diagnosis API. Check the connection and retry.")
    }
    throw new Error("Unable to load this session. Please try again.")
  }
}
