import { chromium } from '../../frontend/node_modules/@playwright/test/index.mjs'
import { mockApi, makeLot, makeBids, lotId, OWN_ALIAS, OTHER_ALIAS } from '../../frontend/e2e/support/mockApi.ts'
import { spawn } from 'node:child_process'
import fs from 'node:fs/promises'
import path from 'node:path'
const root=path.resolve(import.meta.dirname, '../..')
const out=process.env.ATRIO_VISUAL_OUTPUT
if (!out) throw Error('Set ATRIO_VISUAL_OUTPUT to an output directory')
const source=process.env.ATRIO_VISUAL_COMMIT
const snapshot=process.env.ATRIO_VISUAL_SNAPSHOT
if (!source || !snapshot) throw Error('Set ATRIO_VISUAL_COMMIT and ATRIO_VISUAL_SNAPSHOT')
const port=process.env.ATRIO_VISUAL_PORT ?? '4199'
const base='http://127.0.0.1:'+port
const art=[
 ['Quarto em Arles','Vincent van Gogh','1888','van-gogh-quarto.jpg'],
 ['Nenúfares','Claude Monet','1906','monet-nenufares.jpg'],
 ['Duas irmãs (no terraço)','Pierre-Auguste Renoir','1881','renoir-duas-irmas.jpg'],
 ['Uma tarde de domingo na Grande Jatte','Georges Seurat','1884–86','seurat-grande-jatte.jpg'],
 ['Rua de Paris em dia chuvoso','Gustave Caillebotte','1877','caillebotte-rua-chuvosa.jpg'],
 ['O banho da criança','Mary Cassatt','1893','cassatt-banho-da-crianca.jpg'],
 ['Baía de Marselha','Paul Cézanne','1885','cezanne-baia-de-marselha.jpg'],
]
const ids=[1,2,3,101,102,103,201]
function makeDemo() {
 return ids.map((n,i)=>{
  const phase=i<3?'live':i<6?'scheduled':'ended'
  const [title,artist,date]=art[i]
  return makeLot(n,phase,{title,artist_display:artist,date_display:date,external_id:27000+i,
   image_url:'/api/catalog/images/atrio-art-'+i,starting_bid_cents:i===6?180000:180000+i*10000,current_bid_cents:i===0?182000:i===6?181000:null,
   starts_at:phase==='ended'?'2026-10-23T12:00:00Z':phase==='scheduled'?'2026-10-26T15:00:00Z':'2026-10-25T12:00:00Z',
   ends_at:phase==='ended'?'2026-10-25T13:00:00Z':phase==='scheduled'?'2026-10-27T18:00:00Z':'2026-10-25T18:00:00Z',
   settlement_status:phase==='ended'?'settled':'pending'})
 })
}
const lots=makeDemo(), live=lots[0], ended=lots[6], winner=makeBids(2,180000,[OTHER_ALIAS,OWN_ALIAS])
const liveBids=makeBids(3,180000,[OTHER_ALIAS,OWN_ALIAS])
const liveRoom={as_of:'2026-10-25T14:30:00.123456Z',phase:'live',ends_at:live.ends_at,
 current_bid_cents:182000,minimum_next_bid_cents:183000,bid_count:3,bids:[...liveBids].reverse(),
 settlement_status:'pending',settlement:null}
const settled={outcome:'sold',winner_alias:OWN_ALIAS,final_amount_cents:181000,bid_count:2,final_hash:'a'.repeat(64),settled_at:'2026-10-25T13:00:00.123456Z'}
const endedRoom={as_of:'2026-10-25T14:30:00.123456Z',phase:'ended',ends_at:ended.ends_at,current_bid_cents:181000,
 minimum_next_bid_cents:null,bid_count:2,bids:[...winner].reverse(),settlement_status:'settled',settlement:settled}
const receipt={lot_id:ended.id,title:ended.title,artist_display:ended.artist_display,image_url:ended.image_url,
 winner_alias:OWN_ALIAS,winning_bid_sequence:2,final_amount_cents:181000,settled_at:settled.settled_at,bid_count:2,final_hash:settled.final_hash}
const audit={lot_id:ended.id,as_of:'2026-10-25T14:30:00.123456Z',integrity:'verified',phase:'ended',settlement_status:'settled',
 settlement:settled,bid_count:2,final_hash:settled.final_hash,bids:winner.map((b,i)=>({...b,canonical_version:1,
 previous_hash:i?'b'.repeat(64):'0'.repeat(64),current_hash:i?'a'.repeat(64):'b'.repeat(64)}))}
const artworks=lots.map(l=>({...l,image_id:'atrio-image-'+l.external_id}))
const myLots=lots.map((l,i)=>({id:l.id,title:l.title,artist_display:l.artist_display,starts_at:l.starts_at,ends_at:l.ends_at,
 phase:l.phase,bid_count:i===0?3:i===6?2:0,cancelled_at:null,...(i===6?{settlement:{outcome:settled.outcome,winner_alias:settled.winner_alias,final_amount_cents:settled.final_amount_cents,bid_count:settled.bid_count,settled_at:settled.settled_at}}:{})}))
const scenarios=[
 ['vitrine','Vitrine',null,'/','01-desktop/vitrine.png','02-mobile/vitrine.png','vitrine.png'],
 ['sala-ao-vivo','Sala ao vivo','BIDDER','/lots/'+live.id,'01-desktop/sala-ao-vivo.png','02-mobile/sala-ao-vivo.png','sala-ao-vivo.png'],
 ['sala-encerrada','Sala encerrada','BIDDER','/lots/'+ended.id,'01-desktop/sala-encerrada.png','02-mobile/sala-encerrada.png',null],
 ['carteira','Carteira','BIDDER','/bidder/wallet','01-desktop/carteira.png','02-mobile/carteira.png','carteira.png'],
 ['meus-arremates','Meus arremates','BIDDER','/bidder/wins','01-desktop/arremates.png','02-mobile/arremates.png',null],
 ['meus-lotes','Meus lotes','AUCTIONEER','/auctioneer/lots','01-desktop/meus-lotes.png','02-mobile/meus-lotes.png','meus-lotes.png'],
 ['criar-lote-catalogo','Criar lote - catálogo','AUCTIONEER','/auctioneer/lots/new','01-desktop/criar-lote-catalogo.png','02-mobile/criar-lote-catalogo.png',null],
 ['criar-lote-formulario','Criar lote - formulário','AUCTIONEER','/auctioneer/lots/new','05-estados/1440/formulario-lote.png','05-estados/390/formulario-lote.png',null],
 ['criar-lote-revisao','Criar lote - revisão','AUCTIONEER','/auctioneer/lots/new','05-estados/1440/revisao-lote.png','05-estados/390/revisao-lote.png',null],
 ['login','Login',null,'/login','01-desktop/login.png','02-mobile/login.png',null],
 ['cadastro','Cadastro',null,'/register','01-desktop/cadastro.png','02-mobile/cadastro.png',null],
 ['comprovante','Comprovante',null,'/lots/'+ended.id+'/receipt','01-desktop/comprovante.png','02-mobile/comprovante.png',null],
 ['auditoria','Auditoria pública',null,'/lots/'+ended.id+'/audit','01-desktop/auditoria.png','02-mobile/auditoria.png',null],
 ['lance-incerto','Recuperação de lance incerto','BIDDER','/lots/'+live.id,'05-estados/1440/lance-incerto.png','05-estados/390/lance-incerto.png',null],
 ['deposito-incerto','Recuperação de depósito incerto','BIDDER','/bidder/wallet','05-estados/1440/deposito-incerto.png','05-estados/390/deposito-incerto.png',null],
]
const server=spawn(process.execPath,['node_modules/vite/bin/vite.js','preview','--host','127.0.0.1','--port',port,'--strictPort'],{cwd:snapshot+'/frontend',stdio:['ignore','pipe','pipe']})
let serverLog='';server.stdout.on('data',d=>serverLog+=d);server.stderr.on('data',d=>serverLog+=d)
let browser
await fs.mkdir(out, {recursive:true})
const manifest=await fs.readFile(out+'/manifesto.json','utf8').then(JSON.parse).catch(()=>[])
try {
 for(let i=0;i<100;i++){try{const r=await fetch(base);if(r.ok)break}catch{};if(server.exitCode!==null)throw Error(serverLog);await new Promise(r=>setTimeout(r,200))}
 browser=await chromium.launch()
 for(const [size,width,height] of [['desktop',1440,900],['mobile',390,844]]) for(const theme of ['claro','escuro']){
  const group=size+'-'+theme
  await fs.mkdir(out+'/png/'+group,{recursive:true})

  for(const [slug,label,role,url,oldDesktop,oldMobile,oldDark] of scenarios){
   if(process.env.ONLY && !process.env.ONLY.split(',').includes(slug))continue
   const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:1,locale:'pt-BR',timezoneId:'America/Sao_Paulo',reducedMotion:'reduce'})
   await context.addInitScript(t=>localStorage.setItem('atrio-theme',t),theme==='claro'?'light':'dark')
   await context.route('**/*',route=>{
    const u=new URL(route.request().url())
    return u.origin===base?route.continue():route.abort('blockedbyclient')
   })
   const page=await context.newPage()
   // Congela a apresentação temporal antes de carregar cada cenário.
   await page.clock.install({time:new Date('2026-10-25T14:30:00Z')})
   await page.clock.pauseAt(new Date('2026-10-25T14:30:01Z'))
   const errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')console.log('console',m.text())});page.on('requestfailed',r=>console.log('failed',r.url(),r.failure()))
   await mockApi(page,{lots,session:role,myLots,rooms:{[live.id]:{bids:liveBids},[ended.id]:{bids:winner}},wallet:{total:1200000,committed:181000}})
   await page.route('**/api/lots/mine',r=>r.fulfill({json:{as_of:'2026-10-25T14:30:00.123456Z',total_received_cents:181000,
    items:myLots.map((l,i)=>{const {current_bid_cents,...lot}=lots[i];return {...lot,...l,created_at:l.starts_at,image_id:'2d484387-2509-5e8e-2c43-22f9981972eb',
    settlement_status:l.settlement?'settled':'pending',settlement:l.settlement??null}})}}))
   await page.route('**/api/catalog/images/**',async route=>{
    const n=Number(new URL(route.request().url()).pathname.split('atrio-art-')[1])
    return route.fulfill({path:root+'/ux-designs/casa-de-leiloes/art/'+art[Number.isInteger(n)&&art[n]?n:0][3],contentType:'image/jpeg'})
   })
   await page.route('**/api/catalog/artworks?*',r=>r.fulfill({json:{items:artworks}}))
   await page.route('**/api/catalog/artworks/*',r=>{
    const id=Number(new URL(r.request().url()).pathname.split('/').at(-1))
    return r.fulfill({json:artworks.find(a=>a.external_id===id)??artworks[0]})
   })
   await page.route('**/api/me/wins',r=>r.fulfill({json:{as_of:'2026-10-25T14:30:00Z',items:[
    {lot_id:ended.id,title:ended.title,artist_display:ended.artist_display,image_url:ended.image_url,phase:'ended',
     settlement_status:'settled',result:'won',winner_alias:OWN_ALIAS,final_amount_cents:181000,settled_at:settled.settled_at,bid_count:2},
    {lot_id:live.id,title:live.title,artist_display:live.artist_display,image_url:live.image_url,phase:'live',
     settlement_status:'pending',result:null,winner_alias:null,final_amount_cents:null,settled_at:null,bid_count:3}
   ]}}))
   await page.route('**/api/lots/'+ended.id+'/receipt',r=>r.fulfill({json:receipt}))
   await page.route('**/api/lots/'+ended.id+'/audit',r=>r.fulfill({json:audit}))
   await page.route('**/api/lots/'+ended.id+'/bids',r=>r.fulfill({json:endedRoom}))
   await page.route('**/api/lots/'+live.id+'/bids',r=>r.request().method()==='POST'&&slug==='lance-incerto'
      ?r.fulfill({status:503,json:{code:'internal_error'}}):r.fallback())
   await page.route('**/api/lots/'+live.id+'/bids/operations/*',r=>r.fulfill({status:404,json:{code:'not_found'}}))
   if(slug==='deposito-incerto') await page.route('**/api/wallet/deposit',r=>r.fulfill({status:503,json:{code:'internal_error'}}))
   await page.routeWebSocket('**/ws/lots/*',socket=>{
    socket.onMessage(data=>{try{const msg=JSON.parse(String(data));if(msg.type==='ping')socket.send(JSON.stringify({type:'pong',id:msg.id}))}catch{}})
    if(!socket.url().includes(ended.id))socket.send(JSON.stringify({type:'room_snapshot',lot_id:live.id,room:liveRoom}))
   })
   await page.goto(base+url,{waitUntil:'domcontentloaded'})
   const wait=async selector=>page.locator(selector).first().waitFor({state:'visible',timeout:15000})
   if(slug==='vitrine'){try{await wait('.featured')}catch(e){console.log('BODY',await page.locator('body').innerText(),errors,'SERVER',serverLog.slice(-2000));throw e}}
   if(slug==='sala-ao-vivo'||slug==='lance-incerto'){await wait('.bid-form');await page.getByText('Sala conectada',{exact:false}).first().waitFor()}
   if(slug==='sala-encerrada'){await wait('.bid-settlement-notice');await page.getByText('Você arrematou esta obra!',{exact:true}).waitFor()}
   if(slug==='carteira'||slug==='deposito-incerto')await wait('.wallet-deposit')
   if(slug==='meus-arremates')await wait('.my-win')
   if(slug==='meus-lotes')await wait('.lot-row')
   if(slug.startsWith('criar-lote')){
    await wait('.catalog')
    if(slug!=='criar-lote-catalogo'){
     await page.getByLabel('Termo de busca').fill('Van Gogh')
     await page.getByRole('button',{name:'Buscar',exact:true}).click()
     await page.getByRole('button',{name:/Quarto em Arles/}).first().click()
     await page.getByRole('button',{name:'Criar lote com esta obra'}).click()
     await wait('.lot-form')
     if(slug==='criar-lote-revisao'){
      await page.getByLabel('Lance inicial',{exact:true}).fill('1.800,00')
      await page.getByLabel('Incremento mínimo',{exact:true}).fill('10,00')
      await page.getByLabel('Término',{exact:true}).fill('2099-01-02T12:00')
      await page.getByRole('button',{name:'Revisar lote'}).click()
      await page.getByRole('heading',{name:'Revise o lote'}).waitFor()
     }
    }
   }
   if(slug==='login')await wait('.login-section')
   if(slug==='cadastro')await wait('.register-section')
   if(slug==='comprovante')await wait('.receipt-details')
   if(slug==='auditoria')await wait('.audit-events')
   if(slug==='lance-incerto'){
    await page.getByLabel('Valor do lance').fill('1.830,00')
    await page.getByRole('button',{name:'Dar lance',exact:true}).click()
    await page.getByRole('button',{name:'Consultar lance'}).waitFor()
   }
   if(slug==='deposito-incerto'){
    await page.getByLabel('Valor do depósito').fill('100,00')
    await page.getByRole('button',{name:'Depositar'}).click()
    await page.getByRole('button',{name:'Verificar depósito'}).waitFor()
   }
   const heightToCapture=await page.evaluate(()=>document.documentElement.scrollHeight)
   for(let y=0;y<heightToCapture;y+=700){
    await page.evaluate(position=>window.scrollTo(0,position),y)
    await page.waitForTimeout(70)
   }
   await page.evaluate(async()=>{
    await document.fonts.ready
    await Promise.all([...document.images].map(i=>i.decode().catch(()=>{})))
    window.scrollTo(0,0)
    if(document.activeElement instanceof HTMLElement)document.activeElement.blur()
   })
   await page.waitForTimeout(150)
   if(errors.length)throw Error(slug+' page errors '+errors.join('; '))
   const file='png/'+group+'/'+slug+'.png'
   await page.screenshot({path:out+'/'+file,fullPage:true,animations:'disabled'})
   const entry={slug,label,group,width,height,theme,file,url,sourceCommit:source,fixtureVersion:'atrio-visual-v1',clock:'2026-10-25T14:30:01Z',locale:'pt-BR',timezone:'America/Sao_Paulo',reducedMotion:'reduce',deviceScaleFactor:1}; const index=manifest.findIndex(e=>e.slug===slug&&e.group===group); if(index>=0)manifest[index]=entry;else manifest.push(entry)
   await fs.writeFile(out+'/manifesto.json',JSON.stringify(manifest,null,2))
   console.log(group,slug,'OK')
   await context.close()
  }
 }
}finally{await browser?.close();server.kill();console.log('Vite encerrado')}
