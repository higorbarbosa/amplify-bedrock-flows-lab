import React, {useState, useEffect, useRef} from 'react'
import {createRoot} from 'react-dom/client'
import {Amplify} from 'aws-amplify'
import {signIn, signOut, fetchAuthSession} from 'aws-amplify/auth'
import {post} from 'aws-amplify/api'
import './style.css'

const demo = 'Freezer 3 started beeping again. The display has read −8 °C since 2 pm. It happened yesterday too, then stopped on its own.'
const labels = {store:'Store', equipment:'Equipment', summary:'Issue summary', question:'Follow-up question'}
const empty = {store:'', equipment:'', summary:'', question:''}

async function configure(){
  const cfg = await (await fetch('/config.json',{cache:'no-store'})).json()
  Amplify.configure({
    Auth:{Cognito:{userPoolId:cfg.pool,userPoolClientId:cfg.client}},
    API:{REST:{desk:{endpoint:cfg.api}}}
  })
}

function SignIn({onLogin}){
  const [message,setMessage]=useState('')
  async function login(event){
    event.preventDefault()
    const fields=new FormData(event.currentTarget)
    setMessage('Signing in…')
    try {
      const {isSignedIn}=await signIn({username:fields.get('user'),password:fields.get('password')})
      if(!isSignedIn) throw Error()
      onLogin(true)
    } catch {setMessage('Sign-in failed. Check the lab username and password.')}
  }
  return <form className="panel login" onSubmit={login}>
    <small>Store operations</small><h1>Sign in</h1>
    <p>Use your temporary account to prepare a maintenance request.</p>
    <label>Username<input name="user" required autoComplete="username"/></label>
    <label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
    <button>Sign in</button><p role="status">{message}</p>
  </form>
}

function Desk(){
  const [text,edit]=useState('')
  const [draft,set]=useState(empty)
  const [busy,wait]=useState(false)
  const [error,fail]=useState('')
  const [notice,tell]=useState('')
  const [ready,mark]=useState(false)
  const source=useRef(null)
  const first=useRef(null)
  function change(value){
    edit(value); fail(''); tell(''); mark(false)
  }
  async function generate(e){
    e.preventDefault()
    if(busy) return
    if(!text.trim()){fail('Enter a report before generating a draft.');source.current.focus();return}
    wait(true);fail('');tell('Preparing a draft. Please wait.')
    try{
      const token=(await fetchAuthSession()).tokens?.idToken
      if(!token) throw Error()
      const {body}=await post({apiName:'desk',path:'/tickets',options:{
        headers:{Authorization:token.toString(),'Content-Type':'application/json'},
        body:{report:text.trim()}
      }}).response
      const result=await body.json()
      set(result);mark(true)
      tell(result.question?'Draft ready. Review the follow-up question.':'Draft ready. Review all fields.')
    }catch{
      tell('');fail('Could not generate a draft. Check your session or try again. Your text is still here.')
    }finally{wait(false)}
  }
  async function copy(){
    try{
      await navigator.clipboard.writeText(Object.entries(labels).map(([k,v])=>v+': '+draft[k]).join('\n'))
      tell('Draft copied. No ticket has been submitted.')
    }catch{fail('Copy unavailable. Select the field values and copy them manually.')}
  }
  return <main>
    <small>Store operations</small><h1>New maintenance request</h1>
    <p>Describe what happened, then check the details before sharing them with maintenance.</p>
    <div className="grid">
      <form className="panel" onSubmit={generate}>
        <h2>Incident report</h2>
        <label htmlFor="report">What happened?</label>
        <textarea id="report" aria-describedby="hint" aria-invalid={!text.trim()&&!!error} value={text} ref={source} readOnly={busy}
          maxLength={600} onChange={e=>change(e.target.value)} placeholder="Include the equipment, store and time if known."/>
        <div className="row"><span id="hint">Use fictional details only.</span><span>{text.length} / 600</span></div>
        <div className="actions"><button aria-disabled={busy}>{busy?'Generating…':'Generate draft'}</button>
        <button type="button" className="secondary" disabled={busy} onClick={()=>{change(demo);source.current.focus()}}>Use example</button></div>
        <p role="alert">{error}</p><p role="status">{notice}</p>
        <button className="link" type="button" disabled={busy} onClick={()=>{
          set(empty);mark(true);fail('');tell('Manual entry. Fill in the draft on the right.')
          requestAnimationFrame(()=>first.current?.focus())
        }}>Fill in manually</button>
      </form>
      <section className="panel" aria-labelledby="title">
        <h2 id="title">Review draft</h2>
        {!ready?<p className="empty">Your draft will appear here. You can edit each field before copying it.</p>:
        <><div className="pair">{Object.entries(labels).map(([k,label])=>
           <label key={k}>{label}
             {k==='summary'||k==='question'?<textarea rows={k==='summary'?3:2} value={draft[k]} readOnly={busy}
               onChange={e=>set({...draft,[k]:e.target.value})}/>:
               <input ref={k==='store'?first:null} value={draft[k]} readOnly={busy} onChange={e=>set({...draft,[k]:e.target.value})}/>}
           </label>)}</div>
        <button className="secondary" disabled={busy||!draft.summary.trim()} onClick={copy}>Copy draft</button></>}
      </section>
    </div>
  </main>
}

function App(){
  const [logged,login]=useState(null)
  useEffect(()=>{configure().then(fetchAuthSession.bind(null,{})).then(s=>login(!!s.tokens)).catch(()=>login('error'))},[])
  return <><header><div><b>Maintenance desk</b>{logged===true&&<button className="link" onClick={async()=>{await signOut();login(false)}}>Sign out</button>}</div></header>
    {logged===true?<Desk/>:logged===false?<SignIn onLogin={login}/>:<p role="status">{logged===null?'Loading…':'Check config.json and reload.'}</p>}</>
}
createRoot(document.getElementById('root')).render(<App/>)
