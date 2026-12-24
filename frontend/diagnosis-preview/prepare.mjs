// Isolated Next shell for testing before the shared frontend lands.
import { cpSync, mkdirSync, writeFileSync } from 'node:fs'
mkdirSync('.run/src/app', {recursive:true})
for (const folder of ['app/diagnose', 'features/diagnosis']) {
  cpSync('../src/' + folder, '.run/src/' + folder, {recursive:true})
}
writeFileSync('.run/src/app/layout.tsx', `
export const metadata = {title: "ConceptTrace AI · Diagnosis"}
export default function Layout({children}:{children: React.ReactNode}) {
  return <html lang="en"><body style={{margin:0}}>{children}</body></html>
}`)
writeFileSync('.run/src/app/page.tsx', 'export {default} from "../features/diagnosis/components/Landing"')
writeFileSync('.run/next.config.mjs', 'export default {devIndicators:false}')
writeFileSync('.run/tsconfig.json', JSON.stringify({compilerOptions:{
  target:'ES2020', lib:['dom','dom.iterable','esnext'], strict:true,
  module:'esnext',moduleResolution:'bundler',jsx:'react-jsx', skipLibCheck:true, noEmit:true,
  esModuleInterop:true,isolatedModules:true,plugins:[{name:"next"}]
}}))
