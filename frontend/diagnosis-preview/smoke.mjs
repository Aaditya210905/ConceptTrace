import { chromium } from 'playwright'
import assert from 'node:assert/strict'

const browser=await chromium.launch({channel:process.env.BROWSER_CHANNEL || undefined})
try {
  const page=await browser.newPage({viewport:{width:1320,height:900}})
  page.setDefaultTimeout(10000)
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
      available = true
      return route.fulfill({json:[{id:'custom',ai_provider}],headers:{'access-control-allow-origin':'*'}})
    })
  }
  await page.goto(process.env.PREVIEW_URL || 'http://localhost:3000/')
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
    const session = page.waitForRequest('**/diagnosis/sessions')
    await create.click()
    const payload = (await session).postDataJSON()
    assert.equal(payload.subject_id,'custom')
    assert.equal(payload.consent,true)
    assert.equal(payload.topic,text)
    assert.ok(!('topic_id' in payload))
    for(let i=0;i<7;i++){
      await page.getByText('Question '+(i+1)+' of up to 12').waitFor({timeout:i===0?180000:15000})
      if(i===1) await page.reload()
      await page.locator('.answer button').first().click()
      await button('I’m unsure').click()
      await button('Submit answer').click()
    }
    await page.getByText(/of 7 graded answers correct/).waitFor()
    const url=page.url()
    await page.reload()
    await page.locator('.react-flow__node').first().waitFor()
    assert.equal(await page.locator('.react-flow__node').count(),3)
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
