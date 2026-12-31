import React,{useState} from 'react'
import {createRoot} from 'react-dom/client'
import Composer from './features/Composer'
import {Editor} from './features/Editor'
import {Brand,CopyButton} from './components/Common'
import {checklist} from './lib/api'
import example from './example.json'
function extract({text,manual,title,client}){
if(!manual&&text.trim()===example.sources[0].text)return {...structuredClone(example),title,client}
const source={id:'origin',date:new Date().toISOString(),text}
const d={...example,title,client,items:[],sources:[source],cards:[],budget:null,answers:{},mode:manual?'Manual':'Limited analysis'}
if(manual)return d
const ask=(question,item='')=>d.cards.push({question,item,id:crypto.randomUUID(),reason:'Clarify the scope before committing.',kind:'text'})
for(const m of text.matchAll(/[^.!?\n]+[.!?]?/g)){
const quote=m[0].trim();if(!quote)continue
const start=Array.from(text.slice(0,m.index+m[0].indexOf(quote))).length
const classification=/\b(if|maybe|unless)\b/i.test(quote)?'Unclear':/\b(no|without|exclude|not|never|don.t)\b/i.test(quote)?'Excluded':'Unclear'
const id=crypto.randomUUID()
d.items.push({id,title:quote.slice(0,500),detail:'',section:'Deliverables',classification,verification:'Needs review',origin:'Original message',previous:[],done:false,evidence:{message:'origin',start,end:start+Array.from(quote).length,quote}})
if(classification==='Unclear')ask(/quickly|asap/i.test(quote)?'What date do you need it live?':'What needs to be included for “'+quote.slice(0,100)+'”?',id)
}
ask('What must work for you to approve the first version?')
return d}
function App(){
const [draft,set]=useState(null),[tab,select]=useState(0)
const screens=['queue-1440','project-analysis-1440','project-review-1440','client','project-brief-1440']
if(!draft)return <><Composer signed={false} busy={false} start={data=>{set(extract(data));scrollTo(0,0)}}/><section id="tour" className="tour"><h2>Explore the workspace</h2><p>Sample screens from the full app. Accounts and live collaboration are unavailable in this browser demo.</p>{['Projects','Analysis','Prepare review','Client view','Brief'].map((t,i)=><button key={t} aria-pressed={tab===i} onClick={()=>select(i)}>{t}</button>)}<img src={'/'+screens[tab]+'.png'} alt="BriefReady example workspace screen"/><button className="primary" onClick={()=>scrollTo(0,0)}>Back to the request</button></section></>
const active=draft.cards.map(c=>c.id)
const p={draft,state:{active,pending:active.filter(k=>!draft.answers[k]),total:null,days:0,over:0,unknown:[],conflicts:[]}}
return <><header className="workspaceTop"><div className="row"><Brand/><small>Temporary demo · Changes stay in this tab</small><CopyButton label="Copy checklist" value={checklist(draft)}/><button onClick={()=>set(null)}>New request</button></div><h1>{draft.title}</h1></header><main className="work"><Editor p={p} busy={false} write={async(_,a)=>{set(a.draft);return p}}/></main></>}
createRoot(document.querySelector('#root')).render(<App/>)
