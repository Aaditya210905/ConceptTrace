import { chromium } from '@playwright/test'
import assert from 'node:assert/strict'

const browser=await chromium.launch({channel:process.env.E2E_BROWSER || 'chrome'})
try {
  const page=await browser.newPage({viewport:{width:1320,height:900}})
  page.setDefaultTimeout(30000)
  page.on('pageerror',e=>console.error(e.message))
  page.on('requestfailed',req=>console.error(req.url(),req.failure()))
  const button = name=>page.getByRole('button',{name,exact:true})
  const live = process.env.SMOKE_LIVE === '1'
  let catalogRequests = 0
  page.on('request',req=>{if(new URL(req.url()).pathname.endsWith('/topics')) catalogRequests++})
  if(!live){
    let available = false
    await page.route('**/diagnosis/subjects',route=>{
      const ai_provider = available ? 'Test provider' : null
      if(new URL(page.url()).pathname==='/diagnose') available = true
      return route.fulfill({json:[{id:'custom',ai_provider,max_questions:11,generation_timeout_seconds:50}],headers:{'access-control-allow-origin':'*'}})
    })
  }
  await page.goto(process.env.E2E_URL || 'http://localhost:3000/')
  if(!live) await page.getByText(/Up to 11 questions/).waitFor()
  assert.equal(await page.getByText('Try demo').count(),0)
  await page.locator('main').getByRole('link',{name:'Start diagnosis'}).click()
  const topic = page.getByRole('textbox',{name:'Topic',exact:true})
  const create = button('Create assessment with AI')
  await topic.waitFor()
  assert.equal(await topic.inputValue(),'')
  assert.equal(await page.getByText(/Built-in maths|Fraction Comparison|Any topic/i).count(),0)
  const text = 'How does recursion work in Python?'
  if(!live){
    await topic.fill(text)
    await page.getByText(/up to 11 questions/).waitFor()
    await button('Check again').waitFor()
    assert.ok(await create.isDisabled())
    await button('Check again').click()
    await page.getByText(/^AI receives your topic/).waitFor()
    assert.equal(await topic.inputValue(),text)
  }
  await topic.fill('   ')
  await page.locator('#generation-info').waitFor()
  assert.equal(await page.getByRole('checkbox').count(),0)
  assert.ok(await create.isDisabled())
  await topic.fill(text)
  assert.ok(await create.isEnabled())
  assert.equal(catalogRequests,0)
  if(!live){
    await page.goto(new URL('/diagnose?demo=1',page.url()).href)
    await topic.waitFor()
    assert.equal(await topic.inputValue(),'')
    assert.equal(await page.getByText(/Built-in maths|Fraction Comparison/i).count(),0)
    console.log('Passed free topic entry, provider recovery and legacy demo link.')
  } else {
    const session = page.waitForRequest(req=>new URL(req.url()).pathname.endsWith('/diagnosis/sessions'))
    await create.click()
    const payload = (await session).postDataJSON()
    assert.equal(payload.subject_id,'custom')
    assert.equal(payload.consent,true)
    assert.equal(payload.topic,text)
    assert.ok(!('topic_id' in payload))
    const progress = page.getByText(/^Question \d+ of up to \d+$/)
    await progress.waitFor({timeout:650000})
    const budget = Number((await progress.innerText()).split(' ').pop())
    let answered = 0
    while(answered < budget){
      if(answered===1) await page.reload()
      await progress.waitFor()
      if(await page.locator('.answer button').count()) await page.locator('.answer button').first().click()
      else await page.getByLabel('Your answer').fill('1')
      await button('I’m unsure').click()
      const response = page.waitForResponse('**/diagnosis/assessment/*/answer')
      await button('Submit answer').click()
      answered++
      if((await (await response).json()).state==='ready_for_report') break
      await page.getByText('Question '+(answered+1)+' of up to '+budget).waitFor()
    }
    await page.getByText(new RegExp('of '+answered+' graded answers correct')).waitFor()
    const url=page.url()
    await page.reload()
    await page.locator('.react-flow__node').first().waitFor()
    assert.ok(await page.locator('.react-flow__node').count()>=2)
    assert.equal(await page.getByText(/Need more evidence/).count(),0)
    await page.waitForTimeout(500)
    const link=page.getByRole('link',{name:'Start Personalized Learning'})
    assert.equal(await link.getAttribute('href'),'/learn/roadmap?diagnosisId='+new URL(url).searchParams.get('diagnosisId'))
    await page.setViewportSize({width:375,height:800})
    await page.waitForTimeout(300)
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    console.log('Passed guest, assessment, reload, report, graph, handoff URL and mobile width.')
  }
} finally {
  await browser.close()
}
