import test from 'node:test'
import assert from 'node:assert/strict'
import {JSDOM} from 'jsdom'
import {readFileSync} from 'node:fs'
import {registerHooks} from 'node:module'
import {transformSync} from 'esbuild'
import axios from 'axios'
import React from 'react'

const dom = new JSDOM('<main id="root"></main>', {url:'http://localhost:5173'})
const {window} = dom
Object.assign(globalThis,{window,document:window.document,localStorage:window.localStorage,
  IS_REACT_ACT_ENVIRONMENT:true})
// A browser may return a promise. React must never receive it as effect cleanup.
let scrolls=0
window.HTMLElement.prototype.scrollIntoView=()=>{scrolls++;return Promise.resolve()}
const hooks=registerHooks({load(url,context,next) {
  if (url.endsWith('.css')) return {format:'module',source:'',shortCircuit:true}
  if (!url.endsWith('/main.jsx')) return next(url,context)
  const code=transformSync(readFileSync(new URL(url),'utf8'),{
    loader:'jsx',format:'esm',define:{'import.meta.env.VITE_API_URL':'""'}
  }).code
  return {format:'module',source:code,shortCircuit:true}
}})

const turns=[]
const evidence={chunk_id:'0123456789abcdef',filename:'sample_1.pdf',document_id:'sample_1',
  section_number:'1',page_number:1,page_end:2,preview_page:2,excerpt:'Test excerpt'}
let fixture
let pause
axios.defaults.adapter=async config=>{
  if(config.url==='/chat'){
    const data=JSON.parse(config.data)
    turns.push(data)
    if(pause)await pause
    if(fixture)return {status:200,data:fixture}
    return {status:200,data:{answer:'Test response',mode:'rag',sources:[evidence]}}
  }
  return {status:200,data:config.url==='/documents'?[]:{}}
}
const $=selector=>document.querySelector(selector)
const button=text=>Array.from(document.querySelectorAll('button')).find(b=>b.textContent.includes(text))
const click=async b=>{assert.ok(b);await React.act(async()=>{b.click()})}

test('React interactions with isolated HTTP fixtures',async t=>{
  // Mount the production component once. The server response is the only fixture.
  const timer=globalThis.setInterval
  globalThis.setInterval=(...args)=>timer(...args).unref()
  localStorage.chats=JSON.stringify([{id:crypto.randomUUID(),title:'Interrupted',turns:[{question:'Retry this'}]}])
  try {
    await React.act(async()=>{await import('./src/main.jsx')})
    await t.test('restored pending request can be retried',async()=>{
      assert.match($('.answer').textContent,/interrupted/)
      await click(button('Retry'))
      assert.equal(turns.at(-1).question,'Retry this')
      assert.match($('.answer').textContent,/Test response/)
    })
    await t.test('six topic clicks and new sessions survive effect cleanup',async()=>{
      const sessions=new Set()
      for(let i=0;i<6;i++){
        await click(button('New chat'))
        const cards=document.querySelectorAll('.topic')
        assert.equal(cards.length,6)
        const prompt=cards[i].querySelector('p').textContent
        await click(cards[i])
        assert.equal(turns.at(-1).question,prompt)
        assert.deepEqual(turns.at(-1).history,[])
        sessions.add(turns.at(-1).session_id)
        assert.equal($('.bubble').textContent,prompt)
        assert.ok($('.answer') && $('details'))
      }
      assert.equal(sessions.size,6)
      assert.ok(scrolls>6)
    })
    await t.test('source expands and PDF link targets the supporting page',async()=>{
      await click($('summary'))
      assert.equal($('details').open,true)
      assert.match($('details a').href,/sample_1\?pdf=true#page=2$/)
    })
    await t.test('sequential messages use the active session and opaque history',async()=>{
      const sid=turns.at(-1).session_id
      for (const value of ['What about national holidays?','What is the minimum FD amount?']) {
        const area=$('textarea')
        await React.act(async()=>{
          Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype,'value').set.call(area,value)
          area.dispatchEvent(new window.Event('input',{bubbles:true}))
        })
        await click($('button[aria-label="Send"]'))
        assert.equal(turns.at(-1).question,value)
        assert.equal(turns.at(-1).session_id,sid)
        assert.deepEqual(turns.at(-1).history.at(-1).chunk_ids,[evidence.chunk_id])
      }
    })
    await t.test('an in-flight turn is persisted for reload recovery',async()=>{
      let finish
      pause=new Promise(resolve=>{finish=resolve})
      await click(button('New chat'))
      await click($('.topic'))
      const pending=JSON.parse(localStorage.chats)[0].turns[0]
      assert.ok(pending.question && !pending.answer)
      await React.act(async()=>{finish();await pause})
      pause=null
      assert.ok($('.answer'))
    })
    await t.test('official fallback shows a single excerpt and respects cooldown',async()=>{
      fixture={answer:'Test excerpt',mode:'retrieval',retry_after:.4,
        sources:[{...evidence,excerpt:'Test excerpt\n• Rule\nRate | Term\n8% | 1 year'}]}
      await click(button('New chat'))
      await click($('.topic'))
      assert.match($('.answer').textContent,/temporarily unavailable/)
      assert.equal($('.answer').textContent.split('Test excerpt').length,2)
      assert.equal($('.answer table').rows.length,2)
      assert.match($('details a').href,/#page=2$/)
      assert.equal(button('Retry').disabled,true)
      const count=turns.length
      await click(button('Retry'))
      assert.equal(turns.length,count)
      await React.act(async()=>{await new Promise(resolve=>setTimeout(resolve,650))})
      fixture=null
      await click(button('Retry'))
      assert.equal(turns.length,count+1)
      assert.equal($('.answer').textContent,'Test response')
    })
    await t.test('multi-part excerpts link repeated sources and label missing evidence',async()=>{
      fixture={answer:'Evidence',mode:'retrieval',sources:[evidence],part_sources:[evidence.chunk_id,null,evidence.chunk_id]}
      await click(button('New chat'))
      await click($('.topic'))
      assert.match($('.answer').textContent,/No supporting information/)
      assert.match($('.answer').textContent,/See the excerpt for question 1/)
      assert.equal(document.querySelectorAll('details').length,1)
      fixture=null
    })
    await t.test('theme, rename, navigation, history and delete remain usable',async()=>{
      await click(button('Dark mode'))
      assert.ok($('.night'))
      window.prompt=()=> 'Renamed'
      window.confirm=()=>true
      await click($('button[title="Rename"]'))
      assert.ok(button('Renamed'))
      const search=$('input[placeholder="Search conversations"]')
      const filter=async value=>React.act(async()=>{
        Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,'value').set.call(search,value)
        search.dispatchEvent(new window.Event('input',{bubbles:true}))
      })
      await filter('unrelated title')
      assert.equal(button('Renamed'),undefined)
      await filter('RENAME')
      assert.ok(button('Renamed'))
      await filter('')
      await click(button('Knowledge base'))
      assert.equal($('h1').textContent,'Knowledge base')
      await click(button('Evaluation'))
      assert.equal($('h1').textContent,'Evaluation')
      await click(button('Renamed'))
      await click($('button[title="Delete"]'))
      assert.equal(button('Renamed'),undefined)
    })
  }finally{
    hooks.deregister()
    globalThis.setInterval=timer
    window.close()
  }
})
