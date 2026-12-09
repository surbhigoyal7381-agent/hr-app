(function(){
/* Slice 095 prototype v3. One global: LN. Every name and figure is Sample. */
var SMP='<span class="smp">Sample</span>';
var CFG={method:'flat',rate:12,maxM:12,cap:30,perMonth:1,advWhileLoan:true,openLoans:1,hrNA:true,reasons:'Medical\nAccident\nDeath in family',docs:'Security cheques and signed bond'};
var LA=25000,LASK=30000;
var EMP='Ramesh Kumar',APPR='Anil Mehta',HRN='Kavita Joshi',BASE=20000;
var st={who:'e',scr:'e_panel',kind:'',reason:'',amt:'',months:'6',err:{},dlg:null,advUsed:false,loanOpen:false,noSal:false,
 sent:null,docC:false,docB:false,paid:false,ded:false,ret:false,hbal:2,aDone:'',aMonths:'6',aAmtIn:'30000',declNote:'',slipOK:false,slipDone:false,hkind:'loan',dedFrom:'Jan 2027',copied:false,na:'',naNote:''};

function R(n){return '₹'+Math.round(n).toLocaleString('en-IN')}
function plan(P,n){var r=CFG.rate/100,emi,total;
 if(CFG.method==='flat'){emi=Math.round((P+P*r*n/12)/n)}
 else{var m=r/12;emi=m?Math.round(P*m/(1-Math.pow(1+m,-n))):Math.round(P/n)}
 total=emi*n;return{emi:emi,total:total,intr:total-P}}
function capAmt(){return Math.round(BASE*CFG.cap/100)}
function chip(k,t){return '<span class="chip '+k+'">'+t+'</span>'}
function methodWords(P,n){var p=plan(P,n);
 return CFG.method==='flat'
  ?CFG.rate+'% a year on '+R(P)+' for '+n+' months is '+R(p.intr)+'. ('+R(P)+' + '+R(p.intr)+') ÷ '+n+' = '+R(p.emi)+' a month.'
  :'Interest is charged each month on what you still owe, at '+CFG.rate+'% a year. That gives '+R(p.emi)+' a month, rounded to whole rupees. In all you pay back '+R(p.total)+', which is '+R(P)+' plus '+R(p.intr)+' interest.'}
function mname(i){var a=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];return a[i%12]+' '+(2027+Math.floor(i/12))}
function tbar(t,back){return '<div class="topbar">'+(back?'<button class="back" onclick="LN.go(\''+back+'\')">&larr; Back</button>':'')+'<b>'+t+'</b></div>'}
function dk(path,who){return '<div class="dk"><span>Desk › '+path+'</span><span>Signed in as '+who+SMP+'</span></div>'}


function naWho(){return st.na==='emp'?EMP:HRN+' (HR), for '+EMP}
function naStrip(){if(!st.na)return '';return '<div class="callout" role="status"><b>Not accepted</b> by '+naWho()+', 9 Dec 2026, 6:05 pm.<div>Note: "'+st.naNote+'"</div><div class="notes">This request is closed, like a declined one. Nothing is paid or taken from salary. It does not count as an advance this month or as an open loan.</div></div>'}
function eNAAct(){return '<div class="acts"><button class="btn o" onclick="LN.open(\'na_emp\')">Not accepting this</button></div><div class="notes">You can do this until HR pays you. After that it cannot be changed. You do not have to do anything to accept: if you say nothing, HR goes ahead.</div>'}
function eNA(title){var own=st.na==='emp';return detailTop(title,chip('c-n','Not accepted'))+'<p>'+(own?'You marked this as not accepted':'<b>'+HRN+'</b> in HR marked this as not accepted for you')+' on 9 Dec 2026, 6:05 pm.</p><div class="callout"><b>'+(own?'Your note':'Note')+':</b> "'+st.naNote+'"</div><p><b>Nothing will be paid or taken from your salary.</b> You can ask again.</p>'+(own?'':'<p class="sub">If this is wrong, tell an HR Manager.</p>')+'<p class="sub">This does not count as an advance this month or as an open loan.</p><div class="acts"><button class="btn" onclick="LN.go(\'e_panel\')">Ask again</button></div></div></div>'}
function hNAbtn(){if(!CFG.hrNA)return '<div class="sub">Only the employee can mark this as not accepted. (Company setting: HR may not mark it for them.)</div>';return '<div class="acts" style="justify-content:flex-start"><button class="btn o" onclick="LN.open(\'na_hr\')">Mark as not accepted</button></div><div class="sub">Possible until you pay. Use it when the employee tells you they do not want it.</div>'}
function hNA(){var hasD=st.docC||st.docB;return dk('Employee Advance › EA-0012',HRN+', HR Manager')+'<div class="pg"><div class="g2"><div class="card"><h3>Ramesh Kumar'+SMP+' '+chip('c-n','Not accepted')+'</h3><div class="g2"><div><div class="fl">Approved amount</div><div class="ro">'+R(LA)+' (asked '+R(LASK)+')</div></div><div><div class="fl">Reason</div><div class="ro">Medical</div></div></div></div><div class="card"><h3>Checklist</h3>'+naStrip()+'<p><b>No payment can be made</b> on a request that is not accepted, and no deduction can be created.</p>'+(hasD?'<div class="callout w"><b>You hold security documents for this request.</b> Return them to the employee.<div class="rad"><input type="checkbox" id="rt" '+(st.ret?'checked':'')+' onchange="LN.tick(\'ret\',this.checked)"><label for="rt">Security documents returned</label></div></div>':'')+'</div></div></div>'}
var S={m:[['m_home','Home and menu: the count'],['m_list','Approvals page: Advances and loans'],['m_over','Row: advance over the limit (decline only)'],['m_race','Row: limit dropped while the page was open'],['m_decline','Row: decline, reason box open'],['m_done','After Approve: toast, row gone'],['m_gone','Somebody got there first'],['m_own','Approver with their own request'],['m_empty','Page clear (empty state)']],

e:[['e_panel','Advance or loan: start'],['e_adv','Advance: form'],['e_adv_over','Advance: over the limit (refusal)'],['e_adv_used','Advance: already asked this month'],['e_nosal','Advance: no salary on file'],['e_loan','Loan: form'],['e_loan_open','Loan: already has an open loan'],['e_failed','Send: connection dropped'],['e_noappr','No approver named'],['e_waiting','Request: waiting for approval'],['e_declined','Request: declined, with note'],['e_docs','Loan: approved with a lower amount'],['e_docs_m','Loan: approved with other months'],['e_advlow','Advance: approved with a lower amount'],['e_na','Request: not accepted, marked by the employee'],['e_na_hr','Request: not accepted, marked by HR for the employee'],['e_repaying','Loan: approved and repaying'],['e_closed','Loan: fully paid'],['e_advdone','Advance: approved and deducted']],
a:[['a_list','Waiting for my decision (list)'],['a_form','Loan request: decide'],['a_adv','Advance request: decide'],['a_over','Advance: over the limit (decline only)'],['a_self','My own request'],['a_na','Record: not accepted by the employee'],['a_na_hr','Record: not accepted, marked by HR']],
h:[['h_loan','Loan checklist (fresh)'],['h_live','Loan: deduction running'],['h_closed','Loan: fully paid, cheques to return'],['h_adv','Advance checklist'],['h_na','Not accepted by the employee (documents were received)'],['h_na_hr','Not accepted, marked by HR for the employee']],
s:[['s_company','Company: Advances and loans'],['s_noappr','Company: nobody is a Loan Approver']],
p:[['p_bad','Slip does not match the report'],['p_ok','Slip and report agree']],
n:[['n_list','The four notices']]};
var DESKWHO={a:1,h:1,s:1,p:1};

function fill(){var w=st.who,s=document.getElementById('scr');s.innerHTML=S[w].map(function(x){return '<option value="'+x[0]+'">'+x[1]+'</option>'}).join('');}
function setDev(d){document.getElementById('dev').value=d;document.getElementById('app').className=d==='phone'?'phone':''}
function go(k){
 st.scr=k;st.dlg=null;st.err={};st.na='';st.naNote='';
 var NAS={e_na:'emp',e_na_hr:'hr',a_na:'emp',a_na_hr:'hr',h_na:'emp',h_na_hr:'hr'};
 if(NAS[k]){st.na=NAS[k];st.naNote=st.na==='emp'?'The amount is lower than I need. I will manage another way.':'Ramesh phoned HR on 9 Dec and said he does not want it.';if(k.charAt(0)==='a'){st.aDone='ok';st.aAmtIn='25000';st.aMonths='6'}if(k==='h_na'){st.hkind='loan';st.docC=true;st.docB=true;st.paid=false;st.ded=false;st.ret=false}if(k==='h_na_hr'){st.hkind='loan';st.docC=false;st.docB=false;st.paid=false;st.ded=false;st.ret=false}}

 if(k==='e_panel'){st.kind='';st.amt='';st.reason='';st.months='6'}
 if(k==='e_adv'){st.kind='advance';st.amt='';st.reason='';st.advUsed=false;st.noSal=false}
 if(k==='e_adv_over'){st.kind='advance';st.amt='8000';st.advUsed=false;st.noSal=false;st.reason=st.reason||'Medical';st.err.amt=overMsg()}
 if(k==='e_adv_used'){st.kind='';st.advUsed=true}
 if(k==='e_nosal'){st.kind='';st.noSal=true;st.advUsed=false}
 if(k==='e_loan'){st.kind='loan';st.amt='';st.reason='';st.months='6';st.loanOpen=false;st.advUsed=false;st.noSal=false}
 if(k==='e_loan_open'){st.kind='';st.loanOpen=true}
 if(k==='e_failed'){st.kind='loan';st.amt='30000';st.months='6';st.reason='Medical'}
 if(k==='e_waiting'&&!st.sent)st.sent={kind:'loan',amt:30000,months:6,reason:'Medical'};
 if(k==='a_form'){st.aDone='';st.aMonths='6';st.aAmtIn='30000'}
 if(k==='a_adv'){st.aDone='';st.aAmtIn='4500'}
 if(k==='a_over'){st.aDone='';st.aAmtIn='4500'}
 if(k==='h_loan'){st.hkind='loan';st.docC=false;st.docB=false;st.paid=false;st.ded=false;st.ret=false;st.hbal=0}
 if(k==='h_live'){st.hkind='loan';st.docC=true;st.docB=true;st.paid=true;st.ded=true;st.ret=false;st.hbal=2}
 if(k==='h_closed'){st.hkind='loan';st.docC=true;st.docB=true;st.paid=true;st.ded=true;st.ret=false;st.hbal=6}
 if(k==='h_adv'){st.hkind='adv';st.paid=false;st.ded=false}
 if(k==='p_bad'){st.slipOK=false;st.slipDone=false}
 if(k==='p_ok'){st.slipOK=true;st.slipDone=false}
 if(k.indexOf('m_')===0)mPreset(k);
 document.getElementById('scr').value=k;draw();window.scrollTo(0,0)}
function draw(){var f=V[st.scr];
 var b='<div class="banner" role="note">Sample: every name and figure on this page is invented. Today in this prototype is 8 Dec 2026. '+(st.who==='a'?'BACKUP surface: the main place to decide is the Approvals page in the portal. Both use the same server rules. ':'')+(DESKWHO[st.who]?'Desk screens use the portal colours here; Frappe\'s own form frame will look different. The words, order and buttons are what is drawn.':'')+'</div>';
 document.getElementById('wrap').innerHTML=b+f()+(st.dlg?DLG[st.dlg]():'');}
function who(){var w=document.getElementById('who').value;st.who=w;fill();var first=S[w][0][0];setDev(w==='e'||w==='m'?'phone':'desk');go(first)}

/* ---------- EMPLOYEE ---------- */
function advAvail(){if(st.advUsed)return{ok:false,why:'<b>Not available this month.</b> You asked for an advance on 3 Dec 2026. The company allows '+CFG.perMonth+' a month. You can ask again from 1 Jan 2027.'};
 if(st.loanOpen&&!CFG.advWhileLoan)return{ok:false,why:'<b>Not available while you have an open loan.</b> You still owe '+R(21200)+'. The last EMI is in Jun 2027.'};
 if(st.noSal)return{ok:false,why:'<b>We cannot work out your limit yet.</b> Your salary details are not on file. Nothing is wrong with your account. An HR Manager needs to add them first. <div class="acts" style="justify-content:flex-start"><button class="btn o" onclick="LN.copyHR()">Copy a message for an HR Manager</button></div><div id="cp" class="notes" role="status">'+(st.copied?'Copied. Send it to an HR Manager: "My advance limit cannot be worked out. Please add my salary details."':'')+'</div>'};
 return{ok:true}}
function loanAvail(){if(CFG.maxM<2)return{ok:false,off:true};
 if(st.loanOpen)return{ok:false,why:'<b>Not available: you already have an open loan.</b> The company allows '+CFG.openLoans+' at a time. You still owe '+R(21200)+'. The last EMI is in Jun 2027. <div class="acts" style="justify-content:flex-start"><button class="btn o" onclick="LN.go(\'e_repaying\')">See your loan</button></div>'};
 return{ok:true}}
function optCard(id,title,body,av){
 if(!av.ok)return '<div class="opt off" role="group" aria-label="'+title+', not available"><b>'+title+'</b> '+chip('c-n','Not available')+'<div class="sub" style="margin-top:4px">'+av.why+'</div></div>';
 var sel=st.kind===id;return '<button class="opt'+(sel?' on':'')+'" role="radio" aria-checked="'+sel+'" onclick="LN.pick(\''+id+'\')"><b>'+title+'</b><div class="sub">'+body+'</div></button>'}
function overMsg(){return R(Number(st.amt)||8000)+' is over your limit of '+R(capAmt())+'. Ask for '+R(capAmt())+' or less.'}
function liveHTML(){var a=Number(st.amt),m=Number(st.months);
 if(st.kind==='advance'){
  if(st.amt==='')return '<div class="sub">Your limit this month: <b>'+R(capAmt())+'</b> ('+CFG.cap+'% of your monthly pay). Type an amount.</div>';
  if(a>capAmt())return '<div class="err" role="alert">'+overMsg()+'</div>';
  return '<div class="live"><b>You ask for '+R(a)+'.</b> It is taken from your December 2026 salary, in one go. No interest. On your salary slip it shows as "Advance Recovery".</div>'}
 if(st.kind==='loan'){
  if(st.amt===''||st.months==='')return '<div class="sub">Type an amount and the number of months to see what you will pay each month.</div>';
  if(!(m>=2&&m<=CFG.maxM))return '<div class="err" role="alert">Loans run for 2 to '+CFG.maxM+' months. Choose a number from 2 to '+CFG.maxM+'.</div>';
  var p=plan(a,m);
  return '<div class="live"><b>If approved as asked: '+R(p.emi)+' a month for '+m+' months.</b><br>The first one comes off your January 2027 salary. You pay back '+R(p.total)+' in all: '+R(a)+' plus '+(p.intr?R(p.intr)+' interest ('+CFG.rate+'% a year).':'no interest.')+'</div>'+
   '<details><summary>How is '+R(p.emi)+' worked out?</summary><div class="sub">'+methodWords(a,m)+' On your salary slip it shows as "Loan EMI".</div></details>'}
 return ''}
function reasonField(){var rs=CFG.reasons.split('\n').filter(function(x){return x.trim()});
 if(!rs.length)return '<label class="f" for="why">Reason</label><textarea id="why" oninput="LN.st.reason=this.value">'+st.reason+'</textarea><div class="notes">Write only what you are happy to share. Only Management and HR Managers can read this. Your manager and the store HR cannot.</div>';
 return '<label class="f" for="why">Reason</label><select class="in" id="why" onchange="LN.st.reason=this.value"><option value="">Choose a reason</option>'+rs.map(function(r){return '<option'+(st.reason===r?' selected':'')+'>'+r+'</option>'}).join('')+'</select><div class="notes">Only Management and HR Managers can read this. Your manager and the store HR cannot.</div>'+(st.err.why?'<div class="err" role="alert">'+st.err.why+'</div>':'')}
function formBlock(){if(!st.kind)return '';
 var h='<div class="card"><h3>'+(st.kind==='advance'?'Your advance':'Your loan')+'</h3>'+reasonField()+
 '<label class="f" for="amt">Amount (₹)</label><input id="amt" inputmode="numeric" value="'+st.amt+'" oninput="LN.onIn(\'amt\',this.value)" aria-describedby="liveBox">';
 if(st.kind==='loan')h+='<label class="f" for="mon">Months to pay back (2 to '+CFG.maxM+')</label><input id="mon" inputmode="numeric" value="'+st.months+'" oninput="LN.onIn(\'months\',this.value)" aria-describedby="liveBox">';
 h+='<div id="liveBox" aria-live="polite">'+liveHTML()+'</div>'+(st.err.amt&&st.scr!=='e_adv_over'?'':'')+
 (st.kind==='loan'?'<div class="callout" style="margin-top:10px"><b>Before the money is paid</b>, you give HR: '+CFG.docs.toLowerCase()+'. They are returned when the loan is fully paid.<details><summary>What happens if I leave the company?</summary><div class="sub">If you leave, the balance is deducted from your final settlement. If that is not enough, the security cheques will be used.</div></details><div class="rv"><b>Review note, not on screen:</b> those two sentences are the policy\'s own words. Showing them to the employee needs your yes and counsel (C-4).</div></div>':'')+
 '<div class="acts"><button class="btn o" onclick="LN.go(\'e_panel\')">Cancel</button><button class="btn" onclick="LN.send()">Send to Management</button></div></div>';return h}
function ePanel(){var aa=advAvail(),la=loanAvail(),h=tbar('Advance or loan');
 h+='<div class="pg"><div class="sub">Ask the company for money in an emergency. Management decides.</div>';
 if(st.scr==='e_noappr')return h+'<div class="card"><h3>You cannot send a request right now</h3><p>The company has not named anyone to approve advances and loans, so a request would wait with nobody to decide it. This is not about you. Please ask an HR Manager.</p><div class="acts" style="justify-content:flex-start"><button class="btn o" onclick="LN.copyHR()">Copy a message for an HR Manager</button></div><div id="cp" class="notes" role="status">'+(st.copied?'Copied. Send it to an HR Manager: "I tried to ask for an advance. The portal says nobody is named to approve. Please give someone the Loan Approver role."':'')+'</div></div></div>';
 if(la.off){st.kind='advance';h+=(aa.ok?'':'<div class="card">'+aa.why+'</div>')}
 else h+='<div class="card" role="radiogroup" aria-label="What do you need?"><h3>What do you need?</h3>'+
  optCard('advance','Advance','Up to '+R(capAmt())+' this month. Taken in one go from this month\'s salary. No interest.',aa)+
  optCard('loan','Loan','Pay it back over 2 to '+CFG.maxM+' months. '+(CFG.rate?CFG.rate+'% a year interest.':'No interest.')+' You give security documents first.',la)+'</div>';
 if(st.kind==='advance'&&!aa.ok)st.kind='';
 h+=formBlock();
 h+='<div class="sec-divider"><b>Your requests</b></div><div class="card">'+(st.sent?'<div class="rowx"><b>'+(st.sent.kind==='loan'?'Loan':'Advance')+' '+R(st.sent.amt)+'</b> '+chip('c-a','Waiting for approval')+'<div class="sub">Sent 8 Dec 2026</div><div class="acts" style="margin-top:6px"><button class="btn o" onclick="LN.go(\'e_waiting\')">Open</button></div></div><hr style="border:0;border-top:1px solid var(--border)">':'')+'<b>Advance '+R(3000)+'</b> '+chip('c-g','Deducted')+SMP+'<div class="sub">Sent 4 Aug 2026. Taken from your August 2026 salary.</div></div>';
 return h+'</div>'}
function detailTop(title,chipHTML){return tbar('Your request','e_panel')+'<div class="pg"><div class="card"><h3>'+title+' '+chipHTML+SMP+'</h3>'}
var V={
e_panel:ePanel,e_adv:ePanel,e_adv_over:ePanel,e_adv_used:ePanel,e_nosal:ePanel,e_loan:ePanel,e_loan_open:ePanel,e_noappr:ePanel,
e_failed:function(){return ePanel().replace('<div class="pg">','<div class="pg"><div class="callout e" role="alert"><b>Not sent.</b> Your connection dropped. What you typed is still on this screen. It may have gone through, so check "Your requests" before you send again.<div class="acts"><button class="btn o" onclick="LN.go(\'e_waiting\')">Check your requests</button><button class="btn" onclick="LN.send()">Try again</button></div></div>')},
e_waiting:function(){var s=st.sent||{kind:'loan',amt:30000,months:6},p=s.kind==='loan'?plan(s.amt,s.months):null;
 return detailTop((s.kind==='loan'?'Loan ':'Advance ')+R(s.amt),chip('c-a','Waiting for approval'))+
 '<p>You asked on 8 Dec 2026.'+(p?' If approved as asked: <b>'+R(p.emi)+' a month for '+s.months+' months</b>. You pay back '+R(p.total)+' in all.':' It would be taken from your December 2026 salary, in one go.')+'</p>'+
 '<ol class="sub"><li><b>Sent</b> to Management on 8 Dec 2026.</li><li>Management decides. For a loan they may change the number of months, and the page will say so.</li><li>'+(p?'HR then asks you for your security documents and pays you by bank transfer.':'HR pays you by bank transfer. The advance is taken from your salary.')+'</li></ol><p class="sub">You will see the answer on this page. You will get a notice when it arrives.</p></div></div>'},
e_declined:function(){return detailTop('Loan '+R(30000),chip('c-n','Declined'))+'<p>You asked for <b>'+R(30000)+'</b> on 8 Dec 2026. '+APPR+' declined it on 9 Dec 2026.</p><div class="callout"><b>Note from '+APPR+':</b> "Please ask for an advance of up to '+R(capAmt())+' first. We can look at a loan again after the festival bonus."</div><p class="sub">Nothing will be taken from your salary. You can ask again whenever you want.</p><div class="acts"><button class="btn" onclick="LN.go(\'e_panel\')">Ask again</button></div></div></div>'},
e_docs:function(){var a=plan(LA,6);if(st.na)return eNA('Loan '+R(LA));return detailTop('Loan '+R(LA),chip('c-g','Approved'))+
 '<div class="callout w"><b>You asked for '+R(LASK)+'. '+APPR+' approved '+R(LA)+'.</b> That makes your EMI <b>'+R(a.emi)+' a month</b> for 6 months. You pay back '+R(a.total)+' in all. If you do not want it on these terms, tell an HR Manager before the money is paid.</div>'+
 '<ol style="padding-left:20px"><li><b>Approved</b> by '+APPR+' on 9 Dec 2026.</li><li><b>Next: give HR your '+CFG.docs.toLowerCase()+'.</b> HR pays you after that.</li><li>HR pays you '+R(LA)+' by bank transfer.</li><li>Your EMI starts with your January 2027 salary.</li></ol>'+eNAAct()+'</div></div>'},
e_docs_m:function(){var a=plan(30000,8);if(st.na)return eNA('Loan '+R(30000));return detailTop('Loan '+R(30000),chip('c-g','Approved'))+
 '<div class="callout w"><b>You asked for 6 months. '+APPR+' approved 8 months.</b> That makes your EMI <b>'+R(a.emi)+' a month</b> for 8 months. You pay back '+R(a.total)+' in all. If you do not want it on these terms, tell an HR Manager before the money is paid.</div>'+
 '<ol style="padding-left:20px"><li><b>Approved</b> by '+APPR+' on 9 Dec 2026.</li><li><b>Next: give HR your '+CFG.docs.toLowerCase()+'.</b> HR pays you after that.</li><li>HR pays you by bank transfer.</li><li>Your EMI starts with your January 2027 salary.</li></ol>'+eNAAct()+'</div></div>'},
e_advlow:function(){if(st.na)return eNA('Advance '+R(4000));return detailTop('Advance '+R(4000),chip('c-g','Approved'))+'<div class="callout w"><b>You asked for '+R(5000)+'. '+APPR+' approved '+R(4000)+'.</b> If you do not want it on these terms, tell an HR Manager before the money is paid.</div><p>HR pays you '+R(4000)+' by bank transfer. <b>'+R(4000)+' is then taken in one go from your December 2026 salary.</b> No interest. On your salary slip it shows as "Advance Recovery".</p>'+eNAAct()+'</div></div>'},
e_na:function(){return eNA('Loan '+R(LA))},e_na_hr:function(){return eNA('Loan '+R(LA))},
e_repaying:function(){var p=plan(LA,6),e=p.emi,rows='';for(var i=0;i<6;i++){var done=i<2,due=i===2;rows+='<tr><td>'+mname(i)+'</td><td>'+R(e)+'</td><td>'+chip(done?'c-g':due?'c-a':'c-n',done?'Taken from your salary':due?'Due this month':'Will be taken from your salary')+'</td></tr>'}
 return tbar('Your request','e_panel')+'<div class="pg"><div class="card"><h3>Loan '+R(LA)+' '+chip('c-g','Repaying')+SMP+'</h3><div class="big">'+R(e)+' a month</div>'+
 '<div class="prog" role="img" aria-label="2 of 6 EMIs paid"><i style="width:33%"></i></div><p><b>2 of 6 paid.</b> Still to pay back: <b>'+R(p.total-2*e)+'</b>. As on 10 Mar 2027'+SMP+'.</p>'+
 '<table><tr><th>Salary month</th><th>EMI</th><th>What happens</th></tr>'+rows+'</table>'+
 '<details open><summary>Why '+R(e)+'?</summary><div class="sub">'+methodWords(LA,6)+' In all you pay back '+R(p.total)+'. On your salary slip it shows as "Loan EMI".</div></details>'+
 '<p class="notes">"Not accepting this" is closed: the money was paid on 10 Dec 2026. If something is wrong, tell an HR Manager.</p><p class="notes">A month counts as paid when it is over. If your salary slip shows something different, tell an HR Manager.</p>'+
 '<div class="callout"><b>Your '+CFG.docs.toLowerCase()+':</b> held by HR since 10 Dec 2026. They are returned when the loan is fully paid.</div></div></div>'},
e_closed:function(){var p=plan(LA,6);return tbar('Your request','e_panel')+'<div class="pg"><div class="card"><h3>Loan '+R(LA)+' '+chip('c-g','Fully paid')+SMP+'</h3><p><b>6 of 6 paid.</b> You paid back '+R(p.total)+' in all. Nothing more is taken from your salary.</p><div class="callout g"><b>Your '+CFG.docs.toLowerCase()+' have been returned</b> on 2 Jul 2027'+SMP+'.</div><p class="sub">If they have not reached you, tell an HR Manager.</p></div></div>'},
e_advdone:function(){return detailTop('Advance '+R(5000),chip('c-g','Deducted'))+'<p>'+APPR+' approved it on 8 Dec 2026. HR paid you on 9 Dec 2026 by bank transfer.</p><div class="live"><b>'+R(5000)+' is taken in one go from your December 2026 salary.</b> No interest. On your salary slip it shows as "Advance Recovery".</div><p class="sub">You asked for '+R(5000)+'. Your limit this month was '+R(capAmt())+'.</p><p class="notes">"Not accepting this" is closed: the money has been paid. If something is wrong, tell an HR Manager.</p></div></div>'}
};

/* ---------- APPROVER (Desk) ---------- */
function listRow(n,t,r,a,m,c,go){return '<tr><td>'+n+SMP+'</td><td>'+t+'</td><td>'+r+'</td><td>'+a+'</td><td>'+m+'</td><td>8 Dec 2026</td><td>'+chip('c-a','Waiting for your decision')+'</td><td>'+(go?'<button class="btn o" onclick="LN.go(\''+go+'\')">Open</button>':'')+'</td></tr>'}
V.a_list=function(){return dk('Employee Advance › List',APPR+', Loan Approver')+'<div class="pg"><div class="card"><h3>Requests waiting for your decision</h3><div class="sub">Saved filter: waiting for a decision, not declined. 2 requests.</div><div class="scroll"><table><tr><th>Employee</th><th>Type</th><th>Reason</th><th>Amount</th><th>Months</th><th>Asked</th><th>Status</th><th></th></tr>'+
 listRow('Ramesh Kumar','Loan','Medical',R(30000),'6','', 'a_form')+listRow('Meena Joshi','Advance','Accident',R(4500),'1','','a_adv')+'</table></div></div><div class="callout">You see the reason and the amount. You never see anyone\'s pay. Their line manager does not see these requests.</div></div>'};
var AP={a_na:null,a_na_hr:null,a_form:{kind:'loan',name:'Ramesh Kumar',first:'Ramesh',asked:30000,reason:'Medical',lim:null,ref:'EA-0012'},
 a_adv:{kind:'advance',name:'Meena Joshi',first:'Meena',asked:4500,reason:'Accident',lim:6000,ref:'EA-0013'},
 a_over:{kind:'advance',name:'Meena Joshi',first:'Meena',asked:4500,reason:'Accident',lim:3000,ref:'EA-0014'}};
AP.a_na=AP.a_na_hr=AP.a_form;
function apc(){return AP[st.scr]}
function aAmt(){return Number(st.aAmtIn)||0}
function aProblem(){var c=apc(),a=aAmt(),m=Number(st.aMonths);
 if(!(a>0))return {t:'zero',w:'Enter an amount above ₹0, in whole rupees.'};
 if(a>c.asked)return {t:'more',w:'You cannot approve more than was asked. '+c.first+' asked for '+R(c.asked)+'. Enter '+R(c.asked)+' or less.'};
 if(c.kind==='loan'&&!(m>=2&&m<=CFG.maxM))return {t:'months',w:'Loans run for 2 to '+CFG.maxM+' months. Choose a number from 2 to '+CFG.maxM+'.'};
 return null}
function aOver(){var c=apc();return c.lim!==null&&c.asked>c.lim}
function aChecks(){var c=apc(),over=aOver();return '<h3>Checks</h3><div class="rad"><span class="'+(over?'':'ok')+'">'+(over?'✖':'✔')+'</span> '+chip(over?'c-r':'c-g',over?'Over the company limit':'Within the company limit')+'</div>'+(c.kind==='loan'?'<div class="rad"><span class="ok">✔</span> No other open loan</div>':'<div class="rad"><span class="ok">✔</span> First advance this month</div>')+(over?'<div class="notes"><b>You can only decline this request.</b> The company limit has changed since it was asked, so it cannot be approved here. The limit itself is not shown.'+'<details><summary>Why can I not lower the amount?</summary><div class="sub">A smaller figure that fits would tell you the limit, and the limit is worked out from pay. Approvers never see pay.</div></details></div>':'')+'<div class="notes">Pay is never shown here. The limit is worked out on the server from it.</div>'}
function aLive(){var c=apc(),a=aAmt(),pr=aProblem();
 if(pr)return '<div class="err" role="alert">'+pr.w+'</div>';
 var ch=a!==c.asked,h='';
 if(c.kind==='loan'){var m=Number(st.aMonths),p=plan(a,m);h='<div class="live"><b>EMI '+R(p.emi)+' a month for '+m+' months.</b> Total to pay back '+R(p.total)+' ('+R(p.intr)+' interest, '+CFG.rate+'% a year, '+(CFG.method==='flat'?'flat':'reducing balance')+').'}
 else h='<div class="live"><b>'+R(a)+' is taken in one go</b> from the December 2026 salary. No interest.';
 if(ch)h+=' <b>'+c.first+' asked for '+R(c.asked)+'.</b> '+c.first+' will be told you approved less.';
 if(c.kind==='loan'&&Number(st.aMonths)!==6)h+=' <b>'+c.first+' asked for 6 months.</b> '+c.first+' will be told you changed it.';
 return h+'</div>'}
function aActs(){if(st.aDone||st.na)return '';var pr=aProblem(),over=aOver();
 return '<div class="acts"><button class="btn d" onclick="LN.open(\'decline\')">Decline</button>'+(pr||over?'':'<button class="btn" onclick="LN.approve()">Approve '+R(aAmt())+'</button>')+'</div>'}
function aStrip(){var c=apc(),a=aAmt();return naStrip()+(st.aDone==='ok'?'<div class="callout g" role="status"><b>Approved '+R(a)+(a!==c.asked?' (asked '+R(c.asked)+')':'')+'</b> by '+APPR+' on 8 Dec 2026, 4:12 pm. The employee can see it now. An HR Manager will '+(c.kind==='loan'?'collect the documents and pay it.':'pay it.')+'</div>':st.aDone==='no'?'<div class="callout" role="status"><b>Declined</b> by '+APPR+' on 8 Dec 2026, 4:12 pm. The employee will read your note.</div>':'')}
function aRefresh(){var x=document.getElementById('aLive');if(x)x.innerHTML=aLive();x=document.getElementById('aChecks');if(x)x.innerHTML=aChecks();x=document.getElementById('aActs');if(x)x.innerHTML=aActs()}
function aForm(){var c=apc(),ch=aAmt()!==c.asked&&aAmt()>0;
 return dk('Employee Advance › '+c.ref,APPR+', Loan Approver')+'<div class="pg">'+aStrip()+(st.scr==='a_over'?'<div class="callout w"><b>The company limit has changed since this was asked.</b> You can only decline it.</div>':'')+
 '<div class="card"><h3>'+c.name+SMP+'</h3><div class="g2"><div><div class="fl">Type</div><div class="ro">'+(c.kind==='loan'?'Loan':'Advance')+'</div></div><div><div class="fl">Reason</div><div class="ro">'+c.reason+'</div></div>'+
 '<div><label class="fl" for="aa">'+(aOver()?'Amount (as asked)':'Amount (you may change this)')+'</label><input id="aa" inputmode="numeric" value="'+st.aAmtIn+'" '+(st.aDone||aOver()?'disabled ':'')+'oninput="LN.onIn(\'aAmtIn\',this.value)"><div class="notes" id="aAsk">'+(ch?c.first+' asked for <b>'+R(c.asked)+'</b>.':'Asked: '+R(c.asked)+'. You can approve this or less, never more.')+'</div></div>'+
 (c.kind==='loan'?'<div><label class="fl" for="am">Months (you may change this)</label><input id="am" inputmode="numeric" value="'+st.aMonths+'" '+(st.aDone||aOver()?'disabled ':'')+'oninput="LN.onIn(\'aMonths\',this.value)"></div>':'<div><div class="fl">Taken from</div><div class="ro">December 2026 salary, in one go</div></div>')+
 '</div><div id="aLive" aria-live="polite">'+aLive()+'</div></div><div class="card" id="aChecks">'+aChecks()+'</div><div id="aActs">'+aActs()+'</div></div>'}
V.a_form=V.a_adv=V.a_over=V.a_na=V.a_na_hr=aForm;
V.a_self=function(){return dk('Employee Advance › EA-0015',APPR+', Loan Approver')+'<div class="pg"><div class="card"><h3>You cannot approve your own request</h3><p>This request is yours. Another person with the Loan Approver role has to decide it.</p><div class="notes">If you are the only Loan Approver, ask an HR Manager to give the role to a second person. <b>This is shown to the person who raised it, in place of the Approve button.</b></div></div></div>'};

/* ---------- HR (Desk) ---------- */
function stepRow(n,done,title,body){return '<div class="step"><div class="num'+(done?' done':'')+'" aria-label="'+(done?'Done':'Step '+n)+'">'+(done?'✔':n)+'</div><div><b>'+title+'</b>'+body+'</div></div>'}
V.h_loan=V.h_live=V.h_closed=function(){if(st.na)return hNA();var p=plan(LA,6),docs=st.docC&&st.docB,bal=p.total-st.hbal*p.emi,last=st.scr==='h_closed';
 var s=stepRow(1,true,'Approved','<div class="sub">By '+APPR+' on 9 Dec 2026. Reason: Medical. Amount: ₹25,000 (asked ₹30,000). Months: 6 (as asked).</div>');
 s+=stepRow(2,docs,'Documents received','<div class="rad"><input type="checkbox" id="dc" '+(st.docC?'checked':'')+' onchange="LN.tick(\'docC\',this.checked)"><label for="dc">Security cheques received</label></div><div class="rad"><input type="checkbox" id="db" '+(st.docB?'checked':'')+' onchange="LN.tick(\'docB\',this.checked)"><label for="db">Signed bond received</label></div>'+(docs?'<div class="sub">Both received on 10 Dec 2026. The employee can see this.</div>':'<div class="sub">'+CFG.docs+'. No cheque numbers are kept here.</div>'));
 s+=stepRow(3,st.paid,'Pay by bank transfer',(st.paid?'<div class="sub">Paid '+R(LA)+' on 10 Dec 2026 by bank transfer.</div>':docs?'<div class="acts" style="justify-content:flex-start"><button class="btn" onclick="LN.setf(\'paid\')">Make payment</button></div>':'<div class="sub">Tick the cheques and the signed bond first.</div>')+(st.paid?'<div class="sub">Not accepting is closed: this was paid.</div>':hNAbtn()));
 s+=stepRow(4,st.ded,'Take the EMI from salary',st.ded?'<div class="sub">Deduction created: "Loan EMI" '+R(p.emi)+' a month, Jan 2027 to Jun 2027. <a href="#" onclick="return false">Open the deduction</a></div>':st.paid?'<div class="acts" style="justify-content:flex-start"><button class="btn" onclick="LN.open(\'ded\')">Create deduction</button></div>':'<div class="sub">Available after the payment.</div>');
 s+=stepRow(5,st.ret,'Return the cheques',last?'<div class="rad"><input type="checkbox" id="rt" '+(st.ret?'checked':'')+' onchange="LN.tick(\'ret\',this.checked)"><label for="rt">Security cheques returned</label></div><div class="sub">The last EMI is paid. The employee sees "returned" once you tick this.</div>':'<div class="sub">Appears when the last EMI is paid (Jun 2027).</div>');
 return dk('Employee Advance › EA-0012',HRN+', HR Manager')+'<div class="pg"><div class="g2"><div class="card"><h3>Ramesh Kumar'+SMP+' '+chip(last?'c-g':'c-a',last?'Fully paid':st.ded?'Repaying':'Approved')+'</h3><div class="g2"><div><div class="fl">Approved amount</div><div class="ro">'+R(LA)+' (asked '+R(LASK)+')</div></div><div><div class="fl">EMI</div><div class="ro">'+R(p.emi)+' x 6 months</div></div><div><div class="fl">Total to pay back</div><div class="ro">'+R(p.total)+'</div></div><div><div class="fl">Balance today (as on '+(last?'10 Jul 2027':st.hbal?'10 Mar 2027':'10 Dec 2026')+')</div><div class="ro"><b>'+R(bal)+'</b></div></div></div>'+
 '<details style="margin-top:8px"><summary>If this person is leaving</summary><div class="sub">1. Type the balance, <b>'+R(bal)+'</b>, into the Full and Final Statement as a deduction. 2. Stop the monthly deduction: set its <b>To</b> date to the last salary month, then save that month\'s salary slip again. <b>Do not tick "Disabled"</b>: a slip already saved keeps the deduction.</div></details></div>'+
 '<div class="card"><h3>Checklist</h3>'+s+'</div></div></div>'};
V.h_na=V.h_na_hr=function(){return hNA()};
V.h_adv=function(){if(st.na)return hNA();var s=stepRow(1,true,'Approved','<div class="sub">By '+APPR+' on 8 Dec 2026. Reason: Accident. Amount: ₹4,000 (asked ₹5,000).</div>')+
 stepRow(2,st.paid,'Pay by bank transfer',(st.paid?'<div class="sub">Paid '+R(4000)+' on 9 Dec 2026 by bank transfer.</div>':'<div class="acts" style="justify-content:flex-start"><button class="btn" onclick="LN.setf(\'paid\')">Make payment</button></div>')+(st.paid?'<div class="sub">Not accepting is closed: this was paid.</div>':hNAbtn()))+
 stepRow(3,st.ded,'Take it from salary',st.ded?'<div class="sub">Deduction created: "Advance Recovery" '+R(4000)+', December 2026 salary, one time.</div>':st.paid?'<div class="acts" style="justify-content:flex-start"><button class="btn" onclick="LN.open(\'ded\')">Create deduction</button></div>':'<div class="sub">Available after the payment.</div>');
 return dk('Employee Advance › EA-0016',HRN+', HR Manager')+'<div class="pg"><div class="g2"><div class="card"><h3>Ramesh Kumar'+SMP+' '+chip(st.ded?'c-g':'c-a',st.ded?'Deducted':'Approved')+'</h3><div class="g2"><div><div class="fl">Approved amount</div><div class="ro">'+R(4000)+' (asked '+R(5000)+')</div></div><div><div class="fl">Reason</div><div class="ro">Accident</div></div></div><div class="notes">An advance has no security documents and no interest.</div></div><div class="card"><h3>Checklist</h3>'+s+'</div></div></div>'};

/* ---------- SETTINGS (Desk) ---------- */
function sEx(){var p=plan(30000,6);return 'With these numbers: a '+R(30000)+' loan over 6 months costs <b>'+R(p.emi)+' a month</b> ('+R(p.total)+' in all). A person with '+R(BASE)+' monthly pay can ask for an advance of up to <b>'+R(capAmt())+'</b>.'}
V.s_company=V.s_noappr=function(){var na=st.scr==='s_noappr';
 return dk('Company › Delta Traders › Advances and loans',HRN+', HR Manager')+'<div class="pg"><div class="card"><h3>Advances and loans'+SMP+'</h3><div class="notes">These numbers are for this company only. Leave a number blank or at 0 where the rule does not apply.</div>'+
 (na?'<div class="callout e" role="alert" style="margin-top:8px"><b>Nobody is a Loan Approver yet.</b> Employees cannot send a request until someone is. Add the role <b>Loan Approver</b> to the Role Profile of the people who approve.</div>':'<div class="callout" style="margin-top:8px"><b>Who approves:</b> everyone with the role <b>Loan Approver</b>. Add the role to a Role Profile, not to one user, or the next save of that user removes it. Here: the "Management" profile.</div>')+
 '<div class="g2"><div><label class="f" for="s1">Allowed reasons (one on each line)</label><textarea id="s1" oninput="LN.cfg(\'reasons\',this.value)">'+CFG.reasons+'</textarea><div class="notes">Leave blank to let employees write their own words.</div></div>'+
 '<div><label class="f" for="s9">Documents needed before a loan is paid</label><input id="s9" value="'+CFG.docs+'" oninput="LN.cfg(\'docs\',this.value)"><div class="notes">Blank means none. HR ticks "received" and "returned" on the loan.</div></div>'+
 '<div><label class="f" for="s2">Advance limit (% of monthly pay)</label><input id="s2" inputmode="numeric" value="'+CFG.cap+'" oninput="LN.cfg(\'cap\',this.value)"><div class="notes">The base pay on the latest salary structure. 0 means no limit.</div></div>'+
 '<div><label class="f" for="s3">Advances allowed in one month</label><input id="s3" inputmode="numeric" value="'+CFG.perMonth+'" oninput="LN.cfg(\'perMonth\',this.value)"><div class="notes">0 means no limit.</div></div>'+
 '<div><div class="rad" style="margin-top:28px"><input type="checkbox" id="s4" '+(CFG.advWhileLoan?'checked':'')+' onchange="LN.cfg(\'advWhileLoan\',this.checked)"><label for="s4">Allow an advance while a loan is open</label></div><div class="rv"><b>Review note:</b> DTC has not given this value. Ticked here only as a sample.</div></div>'+
 '<div><div class="rad" style="margin-top:28px"><input type="checkbox" id="s10" '+(CFG.hrNA?'checked':'')+' onchange="LN.cfg(\'hrNA\',this.checked)"><label for="s10">HR may mark a request as not accepted for the employee</label></div><div class="notes">Untick it and only the employee can say they do not want an approved advance or loan.</div></div>'+
 '<div><label class="f" for="s5">Loan interest (% a year)</label><input id="s5" inputmode="numeric" value="'+CFG.rate+'" oninput="LN.cfg(\'rate\',this.value)"><div class="notes">0 is allowed.</div></div>'+
 '<div><label class="f" for="s6">Interest method</label><select class="in" id="s6" onchange="LN.cfg(\'method\',this.value)"><option value="flat"'+(CFG.method==='flat'?' selected':'')+'>Flat</option><option value="reducing"'+(CFG.method==='reducing'?' selected':'')+'>Reducing balance</option></select><div class="notes">Flat: interest on the whole amount for the whole time. Reducing balance: interest on what is still owed. <div class="rv"><b>Review note:</b> DTC has not given this value.</div></div></div>'+
 '<div><label class="f" for="s7">Loan maximum months</label><input id="s7" inputmode="numeric" value="'+CFG.maxM+'" oninput="LN.cfg(\'maxM\',this.value)"><div class="notes">0 or 1 means loans are not offered. <div class="rv"><b>Review note:</b> DTC has not given this value. 12 is a sample.</div></div></div>'+
 '<div><label class="f" for="s8">Open loans at one time</label><input id="s8" inputmode="numeric" value="'+CFG.openLoans+'" oninput="LN.cfg(\'openLoans\',this.value)"><div class="notes">0 means no limit.</div></div></div>'+
 '<div class="live" id="sEx" aria-live="polite">'+sEx()+'</div>'+
 '<div class="notes" style="margin-top:8px">A change applies to new requests. A loan already approved keeps its EMI. A request still waiting is checked against these numbers when it is approved. Payment by cash is switched off in Mode of Payment, not here.</div>'+
 '<div class="acts"><button class="btn" onclick="LN.save()">Save</button></div><div id="sv" class="notes" role="status"></div></div></div>'};

/* ---------- PAYROLL ---------- */
V.p_bad=V.p_ok=function(){var ok=st.slipOK,e=5000;
 return dk('Salary Slip › Sal-Slip-0042',HRN+', HR Manager')+'<div class="pg">'+(st.slipDone?'<div class="callout g" role="status"><b>Slip submitted.</b></div>':'')+'<div class="g2"><div class="card"><h3>Salary slip: Ramesh Kumar, December 2026'+SMP+'</h3><table><tr><th>Deductions</th><th>Amount</th></tr><tr><td>Absence and late marks</td><td>'+R(0)+'</td></tr>'+(ok?'<tr><td>Advance Recovery</td><td>'+R(e)+'</td></tr>':'')+'</table><div class="sub">'+(ok?'Saved again on 29 Dec 2026, after the deduction was created.':'Saved on 20 Dec 2026, before the deduction was created.')+'</div></div>'+
 '<div class="card"><h3>Report: Salary Components and Workings</h3><div class="scroll"><table><tr><th>Employee</th><th>Other deductions</th></tr><tr><td>Ramesh Kumar</td><td><b>'+R(e)+'</b></td></tr></table></div><div class="sub">Both read the deduction through the same function.</div></div></div>'+
 '<div class="acts"><button class="btn" onclick="LN.submitSlip()">Submit</button></div></div>'};
V.n_list=function(){var rows=[['A request is sent','Everyone with the role Loan Approver','"A request for an advance or a loan is waiting for your decision."'],['Approved','The employee','"Your advance or loan request was approved. Open it to see what happens next."'],['Declined','The employee','"Your advance or loan request was declined. Open it to read the note."'],['A loan is approved','HR Managers','"A loan was approved. Please collect the documents and pay it."'],['Marked not accepted by the employee','Everyone with Loan Approver, and HR Managers','"An approved advance or loan was marked not accepted. Nothing will be paid. Open it to read the note."'],['Marked not accepted by the employee','The employee','"Your advance or loan request was marked not accepted. Nothing will be paid or taken from your salary."'],['Marked not accepted by HR for the employee','Everyone with Loan Approver, and HR Managers (not the person who marked it)','"An approved advance or loan was marked not accepted by HR. Nothing will be paid. Open it to read the note."'],['Marked not accepted by HR for the employee','The employee','"HR marked your advance or loan request as not accepted. Nothing will be paid or taken from your salary. If this is wrong, tell an HR Manager."']];
 return tbar('The notices')+'<div class="pg"><div class="card scroll"><table><tr><th>When</th><th>Who gets it</th><th>Exact words</th></tr>'+rows.map(function(r){return '<tr><td>'+r[0]+'</td><td>'+r[1]+'</td><td>'+r[2]+'</td></tr>'}).join('')+'</table></div><div class="callout">No notice carries an amount, a reason, a name or the note. The note is read on the record. They show on lock screens and shared phones. Where they appear (the bell, an email) is for Surbhi to decide.</div></div>'};


/* ---------- APPROVALS PAGE (portal, main surface) ---------- */
var MR={r1:{k:'loan',name:'Ramesh Kumar',first:'Ramesh',asked:30000,askM:6,reason:'Medical',lim:null},
        r2:{k:'advance',name:'Meena Joshi',first:'Meena',asked:4500,askM:1,reason:'Accident',lim:6000}};
var M={rows:['r1','r2'],amt:{r1:'30000',r2:'4500'},mon:{r1:'6',r2:'1'},rs:'',toast:'',terr:false,goneNext:false,err:{}};
function mPreset(k){M.rows=['r1','r2'];M.amt={r1:'30000',r2:'4500'};M.mon={r1:'6',r2:'1'};M.rs='';M.toast='';M.terr=false;M.goneNext=false;M.raceNext=false;M.err={};MR.r2.lim=6000;
 if(k==='m_over'){MR.r2.lim=3000}
 if(k==='m_race'){M.raceNext=true}
 if(k==='m_decline'){M.rs='r1'}
 if(k==='m_done'){M.rows=['r2'];M.toast='Approved. Ramesh\'s loan of '+R(25000)+' goes to HR.'}
 if(k==='m_gone'){M.goneNext=true}
 if(k==='m_empty'){M.rows=[]}
 if(k==='m_own'){M.rows=['r1']}}
function mAmt(id){return Number(M.amt[id])||0}
function mProblem(id){var c=MR[id],a=mAmt(id),m=Number(M.mon[id]);
 if(!(a>0))return 'Enter an amount above ₹0, in whole rupees.';
 if(a>c.asked)return 'You cannot approve more than was asked. '+c.first+' asked for '+R(c.asked)+'. Enter '+R(c.asked)+' or less.';
 if(c.k==='loan'&&!(m>=2&&m<=CFG.maxM))return 'Loans run for 2 to '+CFG.maxM+' months. Choose a number from 2 to '+CFG.maxM+'.';return ''}
function mOver(id){var c=MR[id];return c.lim!==null&&c.asked>c.lim}
function mLive(id){var c=MR[id],a=mAmt(id),pr=mProblem(id);if(pr)return '<div class="err" role="alert">'+pr+'</div>';
 var h=c.k==='loan'?'<b>EMI '+R(plan(a,Number(M.mon[id])).emi)+' a month for '+M.mon[id]+' months.</b> Total '+R(plan(a,Number(M.mon[id])).total)+'.':'<b>'+R(a)+' is taken in one go</b> from the December 2026 salary.';
 if(a!==c.asked)h+=' '+c.first+' asked for '+R(c.asked)+'.';if(c.k==='loan'&&Number(M.mon[id])!==c.askM)h+=' '+c.first+' asked for '+c.askM+' months.';
 return '<div class="notes" aria-live="polite">'+h+'</div>'}
function mChip(id){var o=mOver(id);return chip(o?'c-r':'c-g',o?'Over the company limit':'Within the company limit')}
function mAx(id){var pr=mProblem(id),o=mOver(id);
 return '<div class="ax"><button class="btn o" onclick="LN.mNo(\''+id+'\')">Decline</button>'+(pr||o?'':'<button class="btn" onclick="LN.mOk(\''+id+'\')">Approve '+R(mAmt(id))+'</button>')+'</div>'}
function mRow(id){var c=MR[id];
 return '<div class="it" data-id="'+id+'"><div class="fx"><div class="l1">'+c.name+SMP+' · '+(c.k==='loan'?'Loan':'Advance')+' · '+c.reason+'</div><div class="l2">Asked '+R(c.asked)+(c.k==='loan'?' over '+c.askM+' months':'')+' · <span id="mc-'+id+'">'+mChip(id)+'</span></div></div>'+
 (M.rs===id?'<div class="rs"><label for="rs-'+id+'">Why are you declining? '+c.first+' will read this.</label><textarea id="rs-'+id+'" maxlength="140"></textarea><div class="err" role="alert" id="re-'+id+'">'+(M.err[id]||'')+'</div><div class="ax"><button class="lk" onclick="LN.mCancel()">Cancel</button><button class="btn" onclick="LN.mSend(\''+id+'\')">Send decline</button></div></div>':
 (mOver(id)?'<div class="fx" style="flex:1 1 100%"><b>You can only decline this request.</b> The company limit has changed since it was asked, so it cannot be approved here.'+'<details><summary>Why can I not lower the amount?</summary><div class="sub">A smaller figure that fits would tell you the limit, and the limit is worked out from pay. Approvers never see pay.</div></details></div><div id="ms-'+id+'" style="flex:1 1 100%">'+mAx(id)+'</div>':'<div class="ed"><div><label for="ma-'+id+'">Amount (₹)</label><input id="ma-'+id+'" inputmode="numeric" value="'+M.amt[id]+'" oninput="LN.mIn(\''+id+'\',\'amt\',this.value)"></div>'+(c.k==='loan'?'<div><label for="mm-'+id+'">Months</label><input id="mm-'+id+'" inputmode="numeric" value="'+M.mon[id]+'" oninput="LN.mIn(\''+id+'\',\'mon\',this.value)"></div>':'')+'</div><div class="fx" id="ml-'+id+'">'+mLive(id)+'</div><div id="ms-'+id+'" style="flex:1 1 100%">'+mAx(id)+'</div>'))+'</div>'}
function mGroup(){var n=M.rows.length;return '<section class="apg" aria-labelledby="g-adv"><div class="gh"><h2 id="g-adv">Advances and loans</h2><span class="pill">'+n+'</span></div>'+M.rows.map(mRow).join('')+(st.scr==='m_own'?'<div class="it"><div class="l2">Your own request is not here. Another Loan Approver decides it.</div></div>':'')+'</section>'}
function mTop(n){return '<div class="topbar"><b>Approvals</b>'+(n?'<span class="badge" aria-label="'+n+' waiting">'+n+'</span>':'')+'</div>'}
function mToast(){return M.toast?'<div class="toast'+(M.terr?' err':'')+'" role="status">'+M.toast+'</div>':''}
function mPage(){var n=M.rows.length;
 var sub=n?n+' waiting for you.':'Nothing is waiting for you.';
 var body=n?mGroup():'<div class="card" style="text-align:center"><div style="font-size:24px" aria-hidden="true">✔</div><h3>Nothing is waiting for you.</h3><p class="sub">Attendance fixes, leave, expenses, advances and loans, goal updates and policies that need you will appear here. The number on the Approvals menu item goes away when this page is clear.</p></div>';
 return mTop(n)+'<div class="pg"><div class="sub" role="status">'+sub+'</div>'+body+
 (st.scr==='m_gone'?'<div class="rv"><b>Review note, not on screen:</b> another approver approved Ramesh\'s loan, then Ramesh marked it not accepted. Press Approve on his row to see what you get.</div>':'')+
 (st.scr==='m_over'?'<div class="rv"><b>Review note, not on screen:</b> the company limit has fallen since Meena asked. There is no way to lower the amount to fit: trying amounts would let an approver find the limit, and so the pay (security review QS-2).</div>':'')+(st.scr==='m_race'?'<div class="rv"><b>Review note, not on screen:</b> the limit fell after this page loaded. Press Approve on either row: the server refuses and the row becomes decline-only. No "checking" state is drawn: the chip is for the amount as asked and does not move when you type.</div>':'')+'</div>'+mToast()}
V.m_list=V.m_over=V.m_race=V.m_decline=V.m_done=V.m_gone=V.m_own=V.m_empty=mPage;
V.m_home=function(){return '<div class="topbar"><b>Home</b></div><div class="pg"><div class="card"><h3>Needs you</h3>'+
 '<div class="it" style="border-top:0;padding-left:0;padding-right:0"><div class="fx"><div class="l1">Ramesh Kumar'+SMP+'</div><div class="l2">Loan request · '+R(30000)+' · 6 months</div></div><button class="btn o" onclick="LN.go(\'m_list\')">Review</button></div>'+
 '<div class="it" style="padding-left:0;padding-right:0"><div class="fx"><div class="l1">Meena Joshi'+SMP+'</div><div class="l2">Advance request · '+R(4500)+'</div></div><button class="btn o" onclick="LN.go(\'m_list\')">Review</button></div></div>'+
 '<div class="card"><h3>Menu</h3><div class="rad">Approvals <span class="badge" aria-label="2 waiting">2</span></div><div class="notes">The number counts advances and loans with everything else you decide. A CXO who holds Loan Approver sees one line, "Advances and loans: 2".</div></div>'+
 '<div class="rv"><b>Review note, not on screen:</b> Home shows the name, type and amount, never the reason.</div></div>'};
function mIn(id,f,v){v=v.replace(/[^0-9]/g,'');(f==='amt'?M.amt:M.mon)[id]=v;
 var i=document.getElementById(f==='amt'?'ma-'+id:'mm-'+id);if(i&&i.value!==v)i.value=v;
 document.getElementById('ml-'+id).innerHTML=mLive(id);document.getElementById('ms-'+id).innerHTML=mAx(id);document.getElementById('mc-'+id).innerHTML=mChip(id)}
function mDrop(id){M.rows=M.rows.filter(function(x){return x!==id});M.rs='';draw()}
function mOk(id){var c=MR[id];if(mProblem(id)||mOver(id))return;
 if(M.raceNext){M.raceNext=false;c.lim=1;M.toast='This can no longer be approved. The company limit changed after you opened this page. You can still decline it.';M.terr=true;draw();return}
 if(M.goneNext){M.toast='This has already been decided: Anil Mehta approved it and '+c.first+' then marked it not accepted. Nothing was changed.';M.terr=false;mDrop(id);return}
 M.toast='Approved. '+c.first+'\'s '+(c.k==='loan'?'loan':'advance')+' of '+R(mAmt(id))+' goes to HR.';M.terr=false;mDrop(id)}
function mNo(id){M.rs=id;M.err={};draw();var t=document.getElementById('rs-'+id);if(t)t.focus()}
function mCancel(){M.rs='';draw()}
function mSend(id){var t=document.getElementById('rs-'+id);if(!t.value.trim()){document.getElementById('re-'+id).textContent='Write a short reason first.';t.focus();return}
 M.toast='Declined. '+MR[id].first+' will see your reason.';M.terr=false;mDrop(id)}

/* ---------- dialogs ---------- */
var DLG={
na_emp:function(){var l=st.scr==='e_advlow'?'advance':'loan';return '<div class="sheetbg" onclick="if(event.target===this)LN.open(null)"><div class="sheet" role="dialog" aria-modal="true" aria-labelledby="dt"><h3 id="dt" style="margin:0">Not accepting this '+l+'?</h3><div class="sub">You are saying you do not want this '+l+' on these terms. <b>Nothing will be paid or taken from your salary.</b> Management and the HR Managers will get a notice, and so will you. You can ask again.</div><label class="f" for="nn">Your note (Management and HR Managers will read it)</label><textarea id="nn" oninput="LN.st.naNote=this.value">'+st.naNote+'</textarea><div class="notes">Say why, in a few words. For example: the amount is lower than I need.</div>'+(st.err.note?'<div class="err" role="alert">'+st.err.note+'</div>':'')+'<div class="acts"><button class="btn o" onclick="LN.open(null)">Go back</button><button class="btn d" onclick="LN.markNA(\'emp\')">Mark as not accepted</button></div></div></div>'},
na_hr:function(){return '<div class="sheetbg" onclick="if(event.target===this)LN.open(null)"><div class="sheet" role="dialog" aria-modal="true" aria-labelledby="dt"><h3 id="dt" style="margin:0">Mark as not accepted, for the employee</h3><div class="sub">Use this when Ramesh Kumar tells you he does not want it. <b>No payment or deduction can be made after this.</b> The approvers, the HR Managers and the employee get a notice.</div><label class="f" for="nn">Note (required)</label><textarea id="nn" oninput="LN.st.naNote=this.value">'+st.naNote+'</textarea><div class="notes">Say how you were told. For example: Ramesh phoned on 9 Dec.</div>'+(st.err.note?'<div class="err" role="alert">'+st.err.note+'</div>':'')+'<div class="callout">Recorded as: marked by '+HRN+' (HR), for Ramesh Kumar, 9 Dec 2026, 6:05 pm.</div><div class="acts"><button class="btn o" onclick="LN.open(null)">Go back</button><button class="btn d" onclick="LN.markNA(\'hr\')">Mark as not accepted</button></div></div></div>'},
decline:function(){return '<div class="sheetbg" onclick="if(event.target===this)LN.open(null)"><div class="sheet" role="dialog" aria-modal="true" aria-labelledby="dt"><h3 id="dt" style="margin:0">Decline this request</h3><div class="sub">The employee will read your note. Say what they can do next.</div><label class="f" for="dn">Note for the employee</label><textarea id="dn" oninput="LN.st.declNote=this.value">'+st.declNote+'</textarea>'+(st.err.note?'<div class="err" role="alert">'+st.err.note+'</div>':'')+'<div class="acts"><button class="btn o" onclick="LN.open(null)">Cancel</button><button class="btn d" onclick="LN.decline()">Decline request</button></div></div></div>'},
ded:function(){var loan=st.hkind==='loan',p=plan(LA,6);return '<div class="sheetbg" onclick="if(event.target===this)LN.open(null)"><div class="sheet" role="dialog" aria-modal="true" aria-labelledby="dt"><h3 id="dt" style="margin:0">Create the deduction</h3><table><tr><td>Employee</td><td>Ramesh Kumar'+SMP+'</td></tr><tr><td>Salary component</td><td>'+(loan?'Loan EMI':'Advance Recovery')+'</td></tr><tr><td>Amount</td><td><b>'+(loan?R(p.emi)+' every month':R(4000)+' once')+'</b></td></tr><tr><td>'+(loan?'First salary month':'Salary month')+'</td><td>'+(loan?'<select class="in" aria-label="First salary month" onchange="LN.st.dedFrom=this.value"><option>Jan 2027</option><option>Feb 2027</option></select>':'December 2026')+'</td></tr>'+(loan?'<tr><td>Last salary month</td><td>Jun 2027 (6 months)</td></tr>':'')+'</table><div class="notes">The salary slip and the Salary Components and Workings report will both show '+(loan?R(p.emi):R(4000))+' under advances and loans for '+(loan?'these months':'that month')+'. It is not reduced for absence days.</div><div class="acts"><button class="btn o" onclick="LN.open(null)">Cancel</button><button class="btn" onclick="LN.mkded()">Create deduction</button></div></div></div>'},
slip:function(){return '<div class="sheetbg"><div class="sheet" role="alertdialog" aria-modal="true" aria-labelledby="dt"><h3 id="dt" style="margin:0">This slip does not match the report</h3><p style="margin:0">Ramesh Kumar, December 2026.</p><table><tr><td>Advances and loans on this slip</td><td><b>'+R(0)+'</b></td></tr><tr><td>In the Salary Components and Workings report</td><td><b>'+R(5000)+'</b> (Advance Recovery)</td></tr><tr><td>Difference</td><td><b>'+R(5000)+'</b></td></tr></table><p style="margin:0">The slip was probably saved before the deduction was created. Save this slip again, then submit it.</p><div class="notes">If the two still differ after you save it again, do not submit. Tell your system administrator. Code for HR: SLIP-REPORT-MISMATCH.</div><div class="acts"><button class="btn o" onclick="LN.open(null)">Close</button><button class="btn" onclick="LN.resave()">Save this slip again</button></div></div></div>'}
};

/* ---------- actions ---------- */
function pick(k){st.kind=k;st.err={};if(k==='advance'&&!st.amt)st.amt='';draw();var el=document.getElementById('why');if(el)el.focus()}
function onIn(f,v){v=v.replace(/[^0-9]/g,'');if(f==='aMonths')st.aMonths=v;else st[f]=v;
 if(f==='aMonths'||f==='aAmtIn'){if(f==='aAmtIn'){var k=document.getElementById('aAsk'),c=apc();if(k)k.innerHTML=(aAmt()!==c.asked&&aAmt()>0)?c.first+' asked for <b>'+R(c.asked)+'</b>.':'Asked: '+R(c.asked)+'. You can approve this or less, never more.'}aRefresh();return}
 var b=document.getElementById('liveBox');if(b)b.innerHTML=liveHTML();var i=document.getElementById(f==='amt'?'amt':'mon');if(i&&i.value!==v)i.value=v}
function send(){var a=Number(st.amt),m=Number(st.months),ok=true;st.err={};
 if(!st.reason.trim()){st.err.why=CFG.reasons.trim()?'Choose a reason from the list.':'Say in a few words why you need it.';ok=false}
 if(!(a>0)){st.err.amt='Enter how much you need, in whole rupees.';ok=false}
 if(st.kind==='advance'&&a>capAmt()){st.err.amt=overMsg();ok=false}
 if(st.kind==='loan'&&!(m>=2&&m<=CFG.maxM)){st.err.amt='Loans run for 2 to '+CFG.maxM+' months. Choose a number from 2 to '+CFG.maxM+'.';ok=false}
 if(!ok){draw();var b=document.getElementById('liveBox');if(b&&st.err.amt)b.innerHTML='<div class="err" role="alert">'+st.err.amt+'</div>';var el=document.getElementById(st.err.why?'why':(st.kind==='loan'&&st.err.amt&&st.err.amt.indexOf('Loans')===0?'mon':'amt'));if(el)el.focus();return}
 st.sent={kind:st.kind,amt:a,months:m,reason:st.reason};go('e_waiting')}
function approve(){if(aProblem()||aOver()){aRefresh();return}st.aDone='ok';draw()}
function decline(){if(!st.declNote.trim()){st.err.note='Write a note. The employee will read it.';draw();var e=document.getElementById('dn');if(e)e.focus();return}st.aDone='no';st.dlg=null;st.err={};draw()}
function resave(){st.slipOK=true;st.dlg=null;draw()}
function submitSlip(){if(!st.slipOK){st.dlg='slip';draw();return}st.slipDone=true;draw()}
function open(k){st.dlg=k;st.err={};draw();var d=document.querySelector('.sheet textarea,.sheet button');if(d)d.focus()}
function markNA(w){if(!st.naNote.trim()){st.err.note=w==='emp'?'Write a note. Management and HR Managers will read it.':'Write a note. Say how you were told.';draw();var e=document.getElementById('nn');if(e)e.focus();return}st.na=w;st.dlg=null;st.err={};draw()}
function tick(f,v){st[f]=v;if(f==='ret'){}draw()}
function setf(f){st[f]=true;draw()}
function mkded(){st.ded=true;st.dlg=null;draw()}
function cfg(k,v){if(['cap','perMonth','rate','maxM','openLoans'].indexOf(k)>=0)v=Number(String(v).replace(/[^0-9]/g,''))||0;CFG[k]=v;var e=document.getElementById('sEx');if(e)e.innerHTML=sEx();if(k==='method'||k==='advWhileLoan'){}}
function save(){var e=document.getElementById('sv');if(e)e.textContent='Saved. New requests use these numbers. Open the employee screens to see them.'}
function copyHR(){st.copied=true;draw()}
document.addEventListener('keydown',function(e){if(e.key==='Escape'&&st.dlg&&st.dlg!=='slip'){st.dlg=null;draw()}});
document.getElementById('who').addEventListener('change',who);
document.getElementById('scr').addEventListener('change',function(){go(this.value)});
document.getElementById('dev').addEventListener('change',function(){setDev(this.value);draw()});
document.getElementById('thm').addEventListener('change',function(){document.documentElement.setAttribute('data-theme',this.value)});
window.LN={mIn:mIn,mOk:mOk,mNo:mNo,mCancel:mCancel,mSend:mSend,markNA:markNA,st:st,go:go,pick:pick,onIn:onIn,send:send,approve:approve,decline:decline,resave:resave,submitSlip:submitSlip,open:open,tick:tick,setf:setf,mkded:mkded,cfg:cfg,save:save,copyHR:copyHR};
fill();setDev('phone');go('e_panel');
})();
