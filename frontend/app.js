'use strict';
const $ = s => document.querySelector(s);
const html = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const modal = $('#modal');
const state = {
  workspace: localStorage.getItem('jb.workspace') || 'demo', page: 'inbox', stage: 'check',
  query: '', selected: null, choice: null, ledger: 'active', caseId: null,
};
let data, demoOnly, toastTimer, uploadFiles = [];
const demo = () => state.workspace === 'demo';
const stages = {check:'待核验', review:'待复核', active:'待办理', done:'已办结', excluded:'无需跟进', filed:'已归档'};
const pages = {inbox:'收件核验', calendar:'期限台账', folder:'案件卷宗'};
const short = d => d?.slice(5).replace('-', '.') || '—';
const diff = (d1,d2) => (Date.parse(d1)-Date.parse(d2))/86400000;
const caseOf = t => data.cases.find(c => c.id === t.case_id);
const task = () => data.tasks.find(t => t.id === state.selected);
const party = c => c.parties.map(p => p.name).join(' 诉 ') || c.case_number || c.name;
const title = c => c.cause || party(c);
const matching = c => [c.cause,c.case_number,c.name,party(c), ...data.documents.filter(d=>d.case_id===c.id).map(d=>d.filename)]
  .join(' ').toLowerCase().includes(state.query.trim().toLowerCase());
const byStage = stage => data.tasks.filter(t => t.stage === stage);
const tag = (label, color='') => `<span class="tag ${color}">${html(label)}</span>`;
const btn = (action, text, symbol='', cls='light', attrs='') =>
  `<button type="button" class="${cls}" data-act="${action}" ${attrs}>${symbol?icon(symbol):''}${text}</button>`;
const source = (id,label='查看原文') => btn('doc',label,'file','link',`data-id="${id}"`);
const empty = (txt,extra='') => `<div class="empty">${icon('inbox',36)}<p>${txt}</p>${extra}</div>`;
const search = () => `<label class="search">${icon('search')}<input type="search" id="query" value="${html(state.query)}" placeholder="搜索案号、当事人或案由" aria-label="搜索案件"></label>`;
function notify(text) {
  clearTimeout(toastTimer);
  $('#toast').textContent = text;
  $('#toast').hidden = false;
  toastTimer = setTimeout(()=>$('#toast').hidden=true,3500);
}

async function api(route, body, space=state.workspace) {
  const headers = {'X-Workspace':space};
  const options = {headers};
  if (body !== undefined) {
    options.method='POST';
    if (body instanceof FormData) options.body = body;
    else {headers['Content-Type']='application/json'; options.body=JSON.stringify(body);}
  }
  const res = await fetch('/api/'+route, options);
  if (res.ok && route.endsWith('/calendar')) return res.blob();
  const result = await res.json();
  if (!res.ok) throw Error(typeof result.detail === 'string' ? result.detail : '请核对输入内容及长度');
  return result;
}
function resetView(page='inbox') {
  Object.assign(state,{page,selected:null,choice:null,query:'',caseId:null,stage:'check',ledger:'active'});
}
async function refresh() {
  data = await api('workbench');
  state.choice=null;
  render();
}
function render() {
  const urgent=byStage('active').filter(t=>t.days_left<=3||t.record.recheck).length;
  $('#nav').innerHTML = Object.entries(pages).map(([key,label])=>btn('nav',label+
    (key==='calendar'&&urgent?`<b class="urgent" title="已到期、三天内到期或有新回证">${urgent}</b>`:''),key,
    key===state.page?'current':'',`data-page="${key}"${key===state.page?' aria-current="page"':''}`)).join('');
  $('#tools').innerHTML = btn('help','<span>使用说明</span>','help','quiet','aria-label="使用说明"') +
    btn('space',(demo()?'演示工作区':'本地工作区')+icon('down',14),demo()?'monitor':'shield','space');
  const d = new Date(data.today+'T00:00:00');
  $('#heading').innerHTML = `<div class="flex"><h1>${pages[state.page]}</h1>
    <span class="date">${icon('calendar',16)}${demo()?'演示日 · ':''}${d.getFullYear()} 年 ${d.getMonth()+1} 月 ${d.getDate()} 日　星期${'日一二三四五六'[d.getDay()]}</span></div>
    ${demoOnly ? btn('space','重置演示','refresh') : btn('upload','导入文书','upload','primary')}`;
  $('#footer').innerHTML = `<span>${icon('shield',15)}${demo()?'虚构案卷 · 演示日期固定':'本地工作区 · 原文保存在本机'}　</span>
    <span>期限试算仅供核验，请以有效送达凭证与法院通知为准。</span>`;
  if (state.page==='calendar') renderLedger();
  else if (state.page==='folder') renderCases();
  else renderInbox();
}
function renderInbox() {
  const items = byStage(state.stage).filter(t=>matching(caseOf(t)));
  if (!items.some(t=>t.id===state.selected)) {
    state.selected=items[0]?.id;
    state.choice=null;
  }
  const selected = task();
  $('#content').innerHTML = `<div class="split">
    <aside class="panel queue"><div class="tabs">
    ${['check','review'].map(k=>btn('stage',`${stages[k]} <b>${byStage(k).length}</b>`,'',state.stage===k?'chosen':'',`data-stage="${k}"`)).join('')}
    </div><div class="find">${search()}</div><div class="list">
    ${items.map(renderRow).join('')||empty(state.query?'没有匹配的收件':'本组已处理完毕')}
    </div></aside>
    <section class="panel details" id="details">${selected?detail(selected):empty(state.query?'试试其他案号或姓名':'暂无'+stages[state.stage]+'事项',
      byStage(state.stage==='check'?'review':'check').length?btn('stage','切换到'+(state.stage==='check'?'待复核':'待核验'),'right','light',`data-stage="${state.stage==='check'?'review':'check'}"`):btn('nav','查看期限台账','calendar','light','data-page="calendar"'))}</section></div>`;
}
function renderRow(t) {
  const c = caseOf(t);
  const chip = t.stage==='review'?tag('待复核','purple'):t.choices.length>1?tag('多份凭证','orange'):
    !t.choices.length?tag(t.days?'缺送达凭证':'缺指定日期','red'):tag('待确认','blue');
  const symbol = t.days?'scales':t.rule_key==='hearing'?'calendar':'file';
  return `<button class="row ${t.id===state.selected?'selected':''}" data-act="select" data-id="${t.id}">
    <span class="spread"><strong>${html(title(c))}</strong>${chip}</span>
    <span class="party">${html(c.parties.length?party(c):t.filename)}</span>
    <span class="meta">${icon(symbol,15)}${t.doc_type} <i></i> ${html(c.case_number||'待核案号')}</span></button>`;
}
function hero(t) {
  const c=caseOf(t);
  return `<div class="hero"><div class="flex"><h2>${html(title(c))}</h2>${tag(t.doc_type,'blue')}</div>
    <div class="sub">${html(c.case_number||'未识别案号')} <i></i> ${html(t.court||'法院待核实')}</div>
    <div class="flex">${source(t.id,'文书原文')}${btn('history','操作记录','history','quiet',`data-id="${t.id}"`)}</div></div>`;
}
function role(t,c) {
  return caseOf(t).parties.find(p=>p.name===c.recipient)?.role || '';
}
function detail(t) {
  if(t.stage!=='check') return hero(t)+recordPanel(t);
  const list=t.choices;
  const c=state.choice;
  const heading=t.days?'选择我方受送达人':t.rule_key==='hearing'?'核对开庭日期':'核对举证截止日期';
  return hero(t)+`<div class="body">
    ${t.record.last_note?`<div class="tip">${icon('history')}上次处理意见　${html(t.record.last_note)}</div>`:''}
    <div class="spread"><h3>${heading}</h3>${btn('manual','手动补录','edit','link')}</div>
    <div class="cards">${list.map((item,i)=>card(t,item,i)).join('')}${c&&!c.source?card(t,c,-1):''}</div>
    ${!list.length&&!c?`<div class="missing">${icon('alert',24)}<div><strong>${t.days?'缺少可匹配的送达凭证':'未找到明确的指定日期'}</strong>
    <p>${t.days?'落款日不能代替送达日。请导入同案、同文书的送达回证，或依据已核实的凭证补录。':'请核实法院通知后补录日期，系统不会采用其他日期推算。'}</p>
    ${btn('manual','补录核验依据','plus','light')}</div></div>`:''}
    ${list.length||c?comparison(t,c):''}
  </div>
  <div class="actions"><span class="status">${icon('info',16)}${!c?(t.days?'请选择我方凭证后提交':'请选择日期后提交'):'复核通过后进入期限台账'}</span>
    ${btn('exclude','无需跟进','','quiet')}${btn('submit','提交复核 '+icon('arrow',16),'','primary',c&&c.verified_calendar?'':'disabled')}</div>`;
}
function card(t,c,i) {
  const current=c===state.choice;
  const label=t.days?(c.recipient||'受送达人待补充'):t.label;
  const r=role(t,c);
  return `<div class="credential ${current?'picked':''}">
    <button class="pick" data-act="pick" data-idx="${i}" aria-pressed="${current}">
      <span class="flex"><span class="radio"></span><strong>${html(label)}</strong>${r?tag(r):''}</span>
      <span class="signed">${t.days?'签收日':'指定日'} <b>${c.anchor}</b></span></button>
    ${c.source?source(c.source,t.days?'查凭证':'查原文'):btn('manual','补录','edit','link')}</div>`;
}
function comparison(t, choice) {
  const list=choice&&!choice.source?[choice]:t.choices;
  const diffRange = key => {
    const sorted = list.map(c=>c[key]).sort();
    return diff(sorted.at(-1),sorted[0]);
  };
  const showChart = t.days && list.length>1 && list.every(c=>c.verified_calendar) &&
    diffRange('anchor')<35 && list.every(c=>c.anchor.slice(0,4)===c.due.slice(0,4));
  const delta=diffRange('due');
  return `<div class="compare">
    <div class="spread"><h3>${t.days? (t.rule_key==='defense'?'答辩期':'上诉期')+'试算':'指定日期核验'}${t.days?tag(t.days+' 日','blue'):''}</h3>
      ${btn('basis','计算依据','book','quiet')}</div>
    ${showChart?chart(t,list):list.map(c=>`<div class="calc ${c===choice?'picked':''}"><strong>${html(c.recipient || c.filename)}</strong>
      <p>${html(c.excerpt)}</p><b>${c.due}</b> <span>${t.days?'试算末日':'原日提醒'}</span>
      <p>${html(c.calculation)}</p></div>`).join('')}
    ${showChart&&delta?`<div class="tip">${icon('alert',17)}<span>签收日期相差 <b>${diffRange('anchor')}</b> 天，预计届满日相差 <b>${delta}</b> 天。请按我方受送达人核对凭证。</span></div>`:''}
    ${choice&&showChart?`<div class="explain">${icon('check',16)}${html(choice.calculation)}</div>`:''}
    </div>`;
}
function chart(t, list) {
  const first=list[0].anchor;
  const length=Math.max(...list.map(c=>diff(c.due,first)));
  const at=d=>diff(d,first)/length*100;
  const period=list.find(c=>c.shift);
  const multiple=list.filter(c=>c.shift).length>1;
  const shade=period&&!multiple?`<div class="shade" style="left:${at(period.nominal)}%;width:${period.shift*100/length}%"></div>`:'';
  return `<div class="graph">
    <div class="legend"><span class="key">签收日 → 预计届满日</span><span><i></i>法定期间</span>${period?'<span><i class="dash"></i>休假顺延</span>':''}</div>
    <div class="tracks">${shade}
    ${list.map((c,i)=>`<button class="track ${state.choice===c?'picked':''}" data-act="pick" data-idx="${i}" title="${html(c.calculation)}" aria-label="${html(c.recipient)} 签收日 ${c.anchor} 预计届满日 ${c.due}">
       <span class="who">${html(role(t,c)||'凭证 '+(i+1))}</span>
       <span class="span" style="left:${at(c.anchor)}%;width:${100*t.days/length}%"><b>${short(c.anchor)}</b></span>
       ${c.shift?`<span class="extra" style="left:${at(c.nominal)}%;width:${100*c.shift/length}%">${c.shift/length>.15?'+'+c.shift+' 天':''}</span>`:''}
       <span class="end ${c.shift?'extended':''}" style="left:${at(c.due)}%"><b>${short(c.due)}</b></span>
    </button>`).join('')}</div></div>`;
}

function recordPanel(t) {
  const r=t.record;
  const active=t.stage==='active', review=t.stage==='review';
  return `<div class="body">
    ${r.recheck?`<div class="tip">${icon('alert')}发现新增回证，请退回核验后再办理。</div>`:''}
    <div class="spread"><h3>${html(t.label)} ${tag(stages[t.stage],'blue')}</h3>${btn('print','交接单','print','quiet')}</div>
    <div class="calc"><span>${review?'试算日期':'提醒日期'}　</span><b>${r.due||'未登记'}</b>
      ${r.calculation?`<p>${html(r.calculation)}</p>`:''}</div>
    <dl>
    ${r.owner?`<dt>经办人</dt><dd>${html(r.owner)}</dd><dt>复核律师</dt><dd>${html(r.reviewer)}</dd>`:''}
    ${r.recipient?`<dt>我方受送达人</dt><dd>${html(r.recipient)}</dd>`:''}
    ${r.anchor?`<dt>${t.days?'送达日期':'指定日期'}</dt><dd>${r.anchor}</dd>
      <dt>核验凭证</dt><dd>${r.source?source(r.source,html(r.filename)):'人工补录'}<p>${html(r.excerpt)}</p></dd>`:''}
    ${r.last_note?`<dt>处理记录</dt><dd>${html(r.last_note)}</dd>`:''}
    </dl></div>
    <div class="actions">
    ${review||active?btn('return','退回核验','','quiet'):btn('reopen','重新核验','refresh')}
    ${review?btn('approve','复核通过','check','primary'):''}
    ${active&&!r.recheck?btn('ics','导出日历','calendar')+btn('complete','登记办结','check','primary'):''}
    </div>`;
}
function ledgerStatus(t) {
  if(t.stage!=='active') return tag(stages[t.stage]);
  const n=t.days_left;
  return t.record.recheck?tag('有新回证','red'):tag(n===0?'今天到期':n<0?`已过 ${-n} 天`:`剩 ${n} 天`,
      n<=3?'red':n<=7?'orange':'blue');
}
function renderLedger() {
  const all=byStage(state.ledger).filter(t=>matching(caseOf(t))).sort((a,b)=>a.days_left-b.days_left);
  const t=all.find(t=>t.id===state.selected)||all[0];
  state.selected=t?.id;
  $('#content').innerHTML=`<div class="split"><aside class="panel queue">
    <div class="tabs">${['active','done','excluded'].map(k=>btn('ledger',stages[k]+` <b>${byStage(k).length}</b>`,'',state.ledger===k?'chosen':'',`data-stage="${k}"`)).join('')}</div>
    <div class="find">${search()}</div><div class="list">${all.map(a=>`<button data-act="select" data-id="${a.id}" class="row ${a===t?'selected':''}">
    <span class="spread"><strong>${a.record.due||'未登记'} · ${a.label}</strong>${ledgerStatus(a)}</span>
    <span class="party">${html(party(caseOf(a)))}</span><span class="meta">${html(caseOf(a).case_number)}</span></button>`).join('')||empty('本组暂无事项')}</div></aside>
    <section id="details" class="panel details">${t?detail(t):empty('复核通过的事项会按日期排列在这里')}</section></div>`;
}
function renderCases() {
  const list=data.cases.filter(matching);
  const c=list.find(c=>c.id===state.caseId)||list[0];
  state.caseId=c?.id;
  $('#content').innerHTML=`<div class="split">
    <aside class="panel queue"><div class="find">${search()}</div><div class="list">
    ${list.map(item=>`<button class="row ${item===c?'selected':''}" data-act="case" data-id="${item.id}"><span class="spread">
      <strong>${html(title(item))}</strong>${tag(data.documents.filter(d=>d.case_id===item.id).length+' 份','blue')}</span>
      <span class="party">${html(party(item))}</span><span class="meta">${html(item.case_number||'未识别案号')}</span></button>`).join('')||empty('没有匹配的案件')}
    </div></aside><section id="details" class="panel details">
    ${c?`<div class="hero"><h2>${html(title(c))}</h2><p>${html(party(c))}</p>${html(c.case_number||'未识别案号')}</div>
      <div class="body"><h3>卷内文书</h3>
      ${data.documents.filter(d=>d.case_id===c.id).map(d=>`<div class="docrow spread">
         <div>${source(d.id,html(d.filename))}<p>${html(d.doc_type)} · ${html(d.court||'法院待核实')}</p></div>
         ${d.rule_key?btn('goto',stages[d.stage]+icon('right',15),'','quiet',`data-id="${d.id}"`):tag('已归档')}</div>`).join('')}
      <p class="muted">仅已识别且适用的文书进入核验。回证供同案核对，归档材料仍请人工检查。</p></div>`:empty('暂无卷宗')}
    </section></div>`;
}

function openModal(title, content, wide=false) {
  modal.className=wide?'wide':'';
  modal.innerHTML=`<div class="modalhead spread"><h2 id="modalTitle">${html(title)}</h2>
    ${btn('close','','close','quiet','aria-label="关闭"')}</div><div class="modalbody">${content}<div id="error" role="alert"></div></div>`;
  if(!modal.open) modal.showModal();
  modal.scrollTop=0;
}
const field=(name,label,placeholder='',value='',extra='')=>`<label class="field">${label}<input name="${name}" placeholder="${html(placeholder)}" value="${html(value)}" required maxlength="30" ${extra}></label>`;
const note=(label,ph,value='')=>`<label class="field">${label}<textarea required name="note" maxlength="400" placeholder="${html(ph)}">${html(value)}</textarea></label>`;
const form=(kind,content,submit)=>`<form data-form="${kind}">${content}<div class="actions">${btn('close','取消','','quiet')}<button type="submit" class="primary">${submit}</button></div></form>`;

function manual(t) {
  const c=state.choice&&!state.choice.source?state.choice:{};
  openModal('补录核验依据',form('manual',`<p>${html(title(caseOf(t)))} · ${t.label}</p>
    ${t.days?field('recipient','我方受送达人','请与凭证姓名一致',c.recipient,'maxlength="80"'):''}
    ${field('anchor',t.days?'我方实际送达日':'法院指定日期','',c.anchor,`type="date" min="1900-01-01" max="${t.days?data.today:'2099-12-31'}"`)}
    ${note('原始凭证及位置','例如：纸质送达回证第 2 页，本人签收。请勿填判决书落款日。',c.note)}
    <p class="muted">补录将标明来源，提交复核后保留记录。</p>`,'查看试算'));
}
function attestation(t) {
  if(!t.days) return '我已核对法院通知中的日期、时间及变更情况';
  const scope=t.rule_key==='defense'?'我方为收到起诉状副本的被告':'属于可上诉的一审裁判';
  return `我已核实系境内普通民事程序，${scope}，已核对我方受送达人和实际送达日`;
}
const summary = (t,r)=>`<div class="calc"><strong>${html(title(caseOf(t)))} · ${t.label}</strong>
    <p>${html(r.recipient)}　${html(r.excerpt)}</p><b>${r.due}</b><p>${html(r.calculation)}</p></div>`;
function submitModal(t) {
  const c=state.choice;
  openModal('提交律师复核',form('submit',summary(t,c)+
    (t.days&&!c.recipient?field('recipient','我方受送达人','依据凭证填写姓名'):'')+
    `<div class="cards">${field('owner','经办人','姓名',demo()?'小林':'')}${field('reviewer','复核律师','姓名',demo()?'顾律师':'')}</div>
    <label class="tick"><input type="checkbox" required name="verified">${attestation(t)}</label>`,'确认提交'));
}
const verbs={approve:'复核通过',return:'退回核验',exclude:'无需跟进',reopen:'重新核验',complete:'登记办结'};
function decisionModal(t,kind) {
  const review=t.stage==='review';
  const sampleName=review?t.record.reviewer:(t.record.owner||'小林');
  openModal(verbs[kind],form(kind,`${kind==='approve'?summary(t,t.record):`<p>${html(title(caseOf(t)))} · ${t.label}</p>`}
    ${field('actor',review?'复核律师署名':'操作人署名',review?'请输入 '+t.record.reviewer:'请输入姓名',demo()?sampleName:'')}
    ${kind==='approve'?`<label class="tick"><input type="checkbox" required>${attestation(t)}，确认登记此提醒</label>`:note(kind==='complete'?'办理结果':'操作原因',kind==='complete'?'填写提交方式、时间或回执编号':'请记录原因，便于交接追溯')}
    ${kind==='return'&&t.stage==='active'?'<p class="tip">退回后提醒将移出待办理台账，请及时重核并更新个人日历。</p>':''}
    <p class="muted">本机署名仅记录操作，未验证身份。</p>`,verbs[kind]));
}
async function documentModal(id,history) {
  const d=await api('documents/'+id);
  const dates=d.fields.dates;
  const body=d.fields.raw_text;
  const chunks=[];
  let pos=0;
  for(const e of dates) {
    const i=body.indexOf(e.raw,pos);
    if(i<0||!e.raw)continue;
    chunks.push(html(body.slice(pos,i)),`<mark title="${html(e.label)}">${html(e.raw)}</mark>`);
    pos=i+e.raw.length;
  }
  chunks.push(html(body.slice(pos)));
  openModal(history?'操作记录':d.filename,history?d.history.map(h=>`<div class="entry"><strong>${html(h.action)}</strong>
    <time>${html(h.at)}</time><p>${html(h.note)}</p></div>`).join(''):
    `<div class="flex">${tag(d.doc_type,'blue')}${html(d.fields.case_number)}</div>
    <p class="muted">以下为提取文本，标记识别到的日期。请对照原始文书核实。</p>
    <pre>${chunks.join('')}</pre>`,true);
}
function help(basis=false) {
  openModal(basis?'计算依据与适用范围':'使用说明',`<article>
    ${basis?'':`<h3>民事诉讼收件与交接</h3><p>助理导入文书及同案回证，选择我方受送达人，核实日期并提交。律师切换到「待复核」，对照原文后通过或退回。已确认事项可在「期限台账」导出日历、打印交接单、登记办结。</p>
    ${demo()?'<p class="tip">演示中请代理周予安。切换两份凭证，比对预计届满日，再提交顾律师复核。</p>':''}`}
    <h3>仅适用境内普通民事程序</h3>
    <p>按各方实际送达日分别核验。判决书上诉期 15 日，可上诉裁定 10 日，被告收到起诉状副本的答辩期 15 日。送达当日不计，期间内照常计日，末日遇休假顺延。开庭和举证按法院明确指定的日期提醒，请另核具体时刻。</p>
    <p>调休表覆盖 2025–2027 年。小额一审终审、境内无住所、特殊送达等情况须另行判断。无法识别或仅归档的文书仍须逐件核查。</p>
    <p>参见 <a target="_blank" rel="noopener" href="https://ipc.court.gov.cn/zh-cn/news/view-6231.html">《民事诉讼法》</a> 第 85、87、128、157、171 条，
    <a target="_blank" rel="noopener" href="https://www.hshfy.sh.cn/shfy/web/xxnr.jsp?pa=aaWQ9MTAyMDUwMjk3MyZ4aD0xJmxtZG09emdmMDEPdcssz">司法解释</a>第 244 条及
    <a target="_blank" rel="noopener" href="https://www.beijing.gov.cn/cs/gncs/zcwj/202603/t20260327_4568275.html">2026 年放假安排</a>。</p>
    <p class="muted">本机单人工作台，署名不代表身份认证。日历为单次导出，修改后请手动更新。</p></article>`);
}
function spaces() {
  openModal('工作区',`<article><h3>演示工作区</h3><p>使用虚构的上海民事案卷，演示日期固定为 2026 年 9 月 24 日。重置仅清除演示操作。</p>
    ${demo()?btn('reset','重新开始演示','refresh'):btn('switch','进入演示','monitor')}
    ${demoOnly?'':`<h3>本地工作区</h3><p>文书文本保存在本机数据库，与演示隔离。仅在可信设备使用，请先对材料脱敏。</p>
    ${demo()?btn('switch','进入本地工作区','shield','primary'):tag('当前使用','blue')}`}</article>`);
}

async function uploadModal() {
  const cases=demo()?await api('cases',undefined,'local'):data.cases;
  uploadFiles=[];
  openModal('导入文书',form('upload',`<p>材料将导入<b>本地工作区</b>，请先脱敏。${demo()?'完成后自动切换工作区。':''}</p>
    <label id="drop">${icon('upload',28)}<strong>选择或拖入文书及回证</strong>
    <small>文字版 PDF、TXT、MD、CSV · 每份不超过 10 MB</small>
    <input type="file" id="files" multiple accept=".pdf,.txt,.md,.csv"></label>
    <div id="filelist"></div>
    <label class="field">或粘贴一份文书原文<textarea name="text" placeholder="请包含标题、案号及签收或开庭信息"></textarea></label>
    <label class="field">归入案件<select name="caseId"><option value="">自动匹配，未匹配时新建案件</option>
    ${cases.map(c=>`<option value="${c.id}">${html(c.case_number||c.name)}　${html(c.cause)}</option>`).join('')}</select></label>
    <small>缺案号的回证请指定所属案件。扫描件请先识别文字。</small>`,'解析并归案'));
  const showFiles = files=>{
    uploadFiles=Array.from(files);
    $('#filelist').textContent=uploadFiles.map(f=>f.name).join('、');
  };
  $('#files').onchange=e=>showFiles(e.target.files);
  $('#drop').ondragover=e=>e.preventDefault();
  $('#drop').ondrop=e=>{e.preventDefault();showFiles(e.dataTransfer.files);};
}
async function importFiles(values) {
  const files=[...uploadFiles];
  if(values.text.trim()) files.push(new File([values.text],'粘贴文书.txt',{type:'text/plain'}));
  if(!files.length) throw Error('请选择文件或粘贴文书');
  const results=[];
  for(const file of files) {
    const fd=new FormData();
    fd.append('file',file);
    if(values.caseId) fd.append('case_id',values.caseId);
    try {
      const result=await api('documents',fd,'local');
      results.push({file:file.name,doc:result.document,
        text:(result.duplicate?'已跳过重复文书':result.document.doc_type+' · '+stages[result.document.stage])+
        '　'+(result.case.case_number||result.case.name)});
    } catch(err) {results.push({file:file.name,text:err.message});}
  }
  const imported=results.find(row=>row.doc);
  const errors=results.filter(row=>!row.doc);
  if(!imported) throw Error(errors.map(r=>r.file+' · '+r.text).join('；'));
  state.workspace='local';
  localStorage.setItem('jb.workspace','local');
  resetView();
  await refresh();
  const ids=results.filter(row=>row.doc).map(row=>row.doc.case_id);
  const next=data.tasks.find(t=>ids.includes(t.case_id)&&t.stage==='check');
  if(next) state.selected=next.id;
  else {state.page='folder';state.caseId=imported.doc.case_id;}
  render();
  openModal('导入结果',results.map(r=>`<div class="entry">${tag(r.doc?'已处理':'失败',r.doc?'blue':'red')} ${html(r.file)}<p>${html(r.text)}</p></div>`).join('')+
    `<p class="muted">请核对识别类型与案号。仅归档材料不生成提醒。</p>${btn('close','查看工作区','right','primary')}`);
}

async function printSheet(t) {
  const c=caseOf(t),r=t.record;
  const d=await api('documents/'+t.id);
  $('#paper').innerHTML=`<h1>民事诉讼期限交接单${demo()?' · 虚构演示':''}</h1>
    <h2>${html(title(c))}　${html(c.case_number)}</h2><p>${html(t.court)}　${html(party(c))}</p>
    <h3>${stages[t.stage]} · ${t.label}　${r.due||''}</h3>
    <p>来源文书　${html(t.filename)}</p><p>受送达人　${html(r.recipient||'—')}</p>
    <p>依据　${html(r.filename)}　${html(r.excerpt)}</p><p>${html(r.calculation)}</p>
    <p>经办人　${html(r.owner)}　　　复核律师　${html(r.reviewer)}</p>
    ${r.recheck?'<p>有新回证，须重新核对。</p>':''}<h3>操作记录</h3>
    ${d.history.map(h=>`<p>${html(h.at)}　${html(h.action)}　${html(h.note)}</p>`).join('')}
    <hr>案案通 · 本机记录，仅供交接。请以原始文书和实际送达情况为准。`;
  window.print();
  $('#paper').replaceChildren();
}

async function click(b) {
  const a=b.dataset.act;
  const id=Number(b.dataset.id);
  const t=task();
  if(a==='close') return modal.close();
  if(a==='space') return spaces();
  if(a==='help'||a==='basis') return help(a==='basis');
  if(a==='upload') return uploadModal();
  if(a==='doc'||a==='history') return documentModal(id,a==='history');
  if(a==='switch'||a==='reset'){
    if(a==='reset') await api('demo/reset',{});
    else state.workspace=demo()?'local':'demo';
    localStorage.setItem('jb.workspace',state.workspace);
    modal.close();
    resetView();
    return refresh();
  }
  if(a==='reload')return refresh();
  if(a==='manual')return manual(t);
  if(a==='submit')return submitModal(t);
  if(a in verbs)return decisionModal(t,a);
  if(a==='print')return printSheet(t);
  if(a==='ics'){
    const url=URL.createObjectURL(await api(`tasks/${t.id}/calendar`));
    const link=document.createElement('a');
    link.href=url;link.download=`案案通-${t.id}.ics`;link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    return notify('已导出全天提醒，日期变更后需更新个人日历');
  }
  if(a==='pick'){
    const i=Number(b.dataset.idx);
    if(i<0)return manual(t);
    state.choice=t.choices[i];
    $('#details').innerHTML=detail(t);
    return;
  }
  state.choice=null;
  if(a==='nav'){resetView(b.dataset.page);window.scrollTo(0,0);return refresh();}
  if(a==='stage'){state.stage=b.dataset.stage;state.query='';}
  if(a==='ledger'){state.ledger=b.dataset.stage;state.query='';}
  if(a==='select')state.selected=id;
  if(a==='case')state.caseId=id;
  if(a==='goto'){
    const row=data.tasks.find(t=>t.id===id);
    resetView(['check','review'].includes(row.stage)?'inbox':'calendar');
    state.ledger=state.stage=row.stage;
    state.selected=id;
  }
  const scroll=$('.list')?.scrollTop;
  render();
  if(['select','case','goto'].includes(a)){
    $('.list').scrollTop=scroll;
    if(innerWidth<=840)$('#details').scrollIntoView({behavior:'smooth'});
  }
}
async function send(formEl) {
  const kind=formEl.dataset.form;
  const v=Object.fromEntries(new FormData(formEl));
  if(kind==='upload')return importFiles(v);
  const t=task(),path='tasks/'+t.id+'/';
  if(kind==='manual') {
    state.choice=await api(path+'preview',{...v,version:t.version});
    modal.close();render();return;
  }
  if(kind==='submit'){
    const c=state.choice;
    await api(path+'submit',{version:t.version,anchor:c.anchor,recipient:c.recipient,source:c.source,
      note:c.note,...v,verified:!!v.verified});
    state.stage='review';
  } else {
    await api(path+'decision',{version:t.version,action:kind,...v});
    const stage={approve:'active',complete:'done',exclude:'excluded',return:'check',reopen:'check'}[kind];
    resetView(stage==='check'?'inbox':'calendar');
    state.ledger=stage;
    state.selected=t.id;
  }
  modal.close();
  await refresh();
  window.scrollTo(0,0);
  notify(({submit:'已提交，请由指定律师复核',approve:'已通过复核，提醒已入账',return:'已退回核验',
    exclude:'已标记为无需跟进',complete:'已登记办结',reopen:'已重新进入核验队列'})[kind]);
}
function onError(e){
  if(modal.open) $('#error').textContent=e.message;
  else notify(e.message);
}
document.addEventListener('click',e=>{
  const b=e.target.closest('button[data-act]');
  if(b) click(b).catch(onError);
});
document.addEventListener('input',e=>{
  if(e.target.id!=='query'||e.isComposing)return;
  const cursor=e.target.selectionStart;
  state.query=e.target.value;
  render();
  $('#query').focus();
  $('#query').setSelectionRange(cursor,cursor);
});
modal.addEventListener('submit',async e=>{
  e.preventDefault();
  const b=e.target.querySelector('[type=submit]');
  b.disabled=true;
  try {await send(e.target);} catch(err){onError(err);} finally {b.disabled=false;}
});
async function start() {
  demoOnly=(await api('health')).demo_only;
  if(demoOnly) state.workspace='demo';
  await refresh();
}
start().catch(err=>{
  $('#content').innerHTML=empty('工作区加载失败 · '+html(err.message),btn('reload','重试','refresh'));
});
