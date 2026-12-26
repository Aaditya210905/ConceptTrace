import Link from "next/link"
import { Network } from "lucide-react"
import type { ReactNode } from "react"
import "../diagnosis.css"

export default function Shell({children,home=false}:{children:ReactNode;home?:boolean}) {
  return <div className="ct"><header><nav>
    <Link className="brand" href="/"><span><Network size={21}/></span>ConceptTrace <small>AI</small></Link>
    <div className="navlinks">
      {home && <a href="#process">How it works</a>}
      <Link href="/learn">My learning</Link>
      <Link href="/diagnose" className="outline">{home ? "Start diagnosis" : "New diagnosis"}</Link>
    </div>
  </nav></header>{children}</div>
}
