import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';

const labels = {verified:'已验证', refuted:'已否证', open:'待研究', blocked:'受阻', paused:'已暂停',
  budget_exhausted:'预算耗尽', checkpoint:'已保存检查点', active:'进行中', closed:'已闭合', pruned:'已剪枝'};
const label = key => labels[key] || key;
async function api(path, body) {
  const response = await fetch('/api/missions'+path, body === undefined ? {} : {
    method:'POST', headers:{'Content-Type':'application/json','X-MathForge':'workbench'}, body:JSON.stringify(body)
  });
  const result = await response.json();
  if (!response.ok) throw Error(result.detail || response.statusText);
  return result;
}

function Graph({data}) {
  return data.claims.map(c => <article className="panel" id={'claim-'+c.id} key={c.id}>
    <div className="row"><small>命题 {c.id}</small><span className="pill">{label(c.status)}</span></div>
    <h2><code>∀ n : Nat, {c.expr}</code></h2>
    {data.routes.filter(r=>r.parent===c.id).map(r=><div className="edge" key={r.id}>
      <small>路线 {r.id}</small>　{r.kind} · {label(r.status)}
      {r.children.length>0 && <p>需要同时成立　{r.children.map((id,index)=><React.Fragment key={index}>
        {index>0 && ' + '}<a href={'#claim-'+id}>C{id}</a></React.Fragment>)}</p>}
    </div>)}
  </article>);
}
function Certificates({data}) {
  const certified=data.claims.filter(c=>c.cert);
  return certified.length ? certified.map(c=><details key={c.id} open={c.id===data.mission.root}>
    <summary>命题 {c.id} · {label(c.status)} · <code>{c.expr}</code></summary>
    <p>{c.cert.toolchain} · {c.cert.clean_runs.length} 次干净编译</p>
    <p>传递公理　{c.cert.axioms.join(', ') || '无'}</p>
    <small>SHA-256　<code>{c.cert.source_hash}</code></small><pre>{c.cert.source}</pre>
    <pre>{c.cert.clean_runs.join('\n')}</pre>
  </details>) : <p className="empty">尚无已验证证书。</p>;
}
function Activity({data}) {
  const [cut,setCut]=useState('');
  const events=data.events.filter(e=>!cut || e.seq<=Number(cut)).slice().reverse();
  return <><label>回溯至事件 <input type="number" value={cut} placeholder={'最新 · '+data.events.at(-1)?.seq}
    onChange={e=>setCut(e.target.value)}/></label><table className="events"><thead><tr>
    <th>序号</th><th>状态变化</th><th>记录</th></tr></thead><tbody>{events.map(e=><tr key={e.seq}>
    <td>{e.seq}</td><td>{e.kind}</td><td>{e.payload}</td></tr>)}</tbody></table></>;
}
function Controls({data,send}) {
  const [proof,setProof]=useState('{"tactic":"omega"}'), [extra,setExtra]=useState(0);
  const [prio,setPrio]=useState(4), [tid,setTid]=useState(''), [cid,setCid]=useState(String(data.mission.root));
  const queue=data.tasks.filter(t=>t.status==='queued'), routes=data.routes.filter(r=>r.status==='pruned');
  return <div className="controls"><section className="panel"><h2>运行控制</h2>
    <label>增加任务预算<input type="number" min="0" value={extra} onChange={e=>setExtra(e.target.value)}/></label>
    <div className="row"><button className="action" onClick={()=>send('pause',{})}>暂停</button>
    <button className="action" disabled={data.running} onClick={()=>send('resume',{extra:Number(extra)})}>恢复运行</button></div>
    </section>{queue.length>0 && <section className="panel"><h2>队列优先级</h2>
    <label>任务<select value={tid||queue[0].id} onChange={e=>setTid(e.target.value)}>{queue.map(t=><option key={t.id} value={t.id}>{t.id} · {t.stage}</option>)}</select></label>
    <label>优先级<input type="number" value={prio} onChange={e=>setPrio(e.target.value)}/></label>
    <button className="action" onClick={()=>send('priority',{task:tid||queue[0].id,priority:prio})}>保存优先级</button></section>}
    {routes.length>0 && <section className="panel"><h2>路线审批</h2>{routes.map(r=><button className="action" key={r.id} onClick={()=>send('approve',{route:r.id})}>重新开启路线 {r.id}</button>)}</section>}
    <section className="panel"><h2>导入候选证明</h2><label>命题<select value={cid} onChange={e=>setCid(e.target.value)}>{data.claims.map(c=><option key={c.id} value={c.id}>{c.id} · {c.expr}</option>)}</select></label>
    <label>证明 JSON<textarea value={proof} onChange={e=>setProof(e.target.value)}/></label>
    <button className="action" onClick={()=>send('proof',()=>({claim:Number(cid),proof:JSON.parse(proof)}))}>提交验证队列</button></section></div>;
}
function App() {
  const [list,setList]=useState([]), [id,setId]=useState(''), [data,setData]=useState(null);
  const [query,setQuery]=useState(''), [tab,setTab]=useState('依赖图'), [error,setError]=useState(''),[feedback,setFeedback]=useState('');
  useEffect(()=>{
    let alive=true, timer;
    async function poll(){
      try {
        const entries=await api('');
        if (!alive) return;
        setList(entries);
        const current=id||entries[0]?.id;
        if(current && !id) {setId(current);return;}
        if(current){const snap=await api('/'+current); if(alive)setData(snap);}
      } catch(e){if(alive)setError(e.message);}
      finally {if(alive)timer=setTimeout(poll,1600);}
    }
    poll();return ()=>{alive=false;clearTimeout(timer);};
  },[id]);
  async function send(action,body){
    try{setError('');await api('/'+id+'/'+action,typeof body==='function'?body():body);setFeedback('操作已记录');}
    catch(e){setFeedback('');setError(e.message);}
  }
  return <><header><strong><i>∑</i>MathForge</strong><span>数学研究工作台</span></header><div className="layout">
    <aside><h2>研究任务 · {list.length}</h2><input aria-label="搜索任务" placeholder="搜索任务或 ID" value={query} onChange={e=>setQuery(e.target.value)}/>
    {list.filter(m=>(m.title+m.id).toLowerCase().includes(query.toLowerCase())).map(m=><button key={m.id} className={m.id===id?'active':''} onClick={()=>{setId(m.id);setData(null);setFeedback('');setError('');}}>
      {m.title}<small>{label(m.stopped && m.status==='open'?'paused':m.status)} · {m.adapter}</small></button>)}</aside>
    <main>{error && <p role="alert" className="error">{error}</p>}{feedback && <p role="status">{feedback}</p>}
    {data ? <><small>{data.mission.id}</small><h1>{data.mission.title}</h1><div className="stats"><span className="pill">{label(data.summary.state)}</span>
      <span>任务预算　{data.mission.spent} / {data.mission.budget}</span><span>执行器　{data.mission.adapter}</span><span>命题　{data.claims.length}</span></div>
      <nav>{['依赖图','证书','活动记录','任务控制'].map(t=><button key={t} className={tab===t?'active':''} onClick={()=>setTab(t)}>{t}</button>)}</nav>
      {tab==='依赖图'?<Graph data={data}/>:tab==='证书'?<Certificates data={data}/>:tab==='活动记录'?<Activity key={id} data={data}/>:<Controls key={id} data={data} send={send}/>}
    </>:<p className="empty">{list.length?'正在读取研究记录…':'此工作区尚无任务。使用 mathforge mission create 创建研究任务。'}</p>}</main>
    </div></>;
}
createRoot(document.getElementById('root')).render(<App/>);
