import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL || undefined})
try {
  const page=await browser.newPage({viewport:{width:1320,height:900}})
  page.setDefaultTimeout(10000)
  page.on('pageerror',e=>console.error(e.message))
  page.on('requestfailed',req=>console.error(req.url(),req.failure()))
  const button = name=>page.getByRole('button',{name,exact:true})
  await page.goto('http://127.0.0.1:3000/')
  await page.waitForTimeout(500)
  await page.screenshot({path:'landing.png'})
  await page.getByRole('link',{name:'Try demo'}).click()
  await button('Begin as guest').click()
  const choices=[
    ['3/8','The larger denominator always wins.'],
    ['1/8','A larger denominator always makes a larger fraction.'],
    ['1/9','A larger denominator always makes a larger fraction.'],
    ['5/8','With equal pieces, more pieces give a larger amount.'],
    ['4/7','With equal pieces, more pieces give a larger amount.'],
    ['No','Each share must be the same size.'],
    ['5 and 5 cm','Each share must be the same size.'],
    ['3/5','I compared both amounts using equal-sized parts.'],
    ['4/7','I compared both amounts using equal-sized parts.']
  ]
  for (const [i,[answer,reason]] of choices.entries()){
    await button(answer).waitFor()
    if(i===1) await page.reload()
    await button(answer).click()
    await button(reason).click()
    await button('Submit answer').click()
  }
  await page.getByText('Start with unit fractions').waitFor()
  await page.getByText('66.67%',{exact:true}).waitFor()
  const url=page.url()
  await page.reload()
  await page.locator('.react-flow__node').first().waitFor()
  assert.equal(await page.locator('.react-flow__node').count(),4)
  assert.equal(await page.getByText(/Need more evidence/).count(),0)
  await page.waitForTimeout(500)
  await page.screenshot({path:'report.png',fullPage:true})
  const link=page.getByRole('link',{name:'Start Personalized Learning'})
  assert.equal(await link.getAttribute('href'),'/learn/roadmap?diagnosisId='+new URL(url).searchParams.get('diagnosisId'))
  await page.setViewportSize({width:375,height:800})
  await page.waitForTimeout(300)
  assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  console.log('Passed guest, assessment, reload, report, graph, handoff URL and mobile width.')
} finally {
  await browser.close()
}
