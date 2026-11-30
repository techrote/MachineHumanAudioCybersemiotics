'use strict';
// Refs #512. Sender-local post-replay confirmation; no reporter oracle.
const path=require('node:path'),A=require('./airtime-v74.cjs'),S=require('./semantic-v33.cjs'),J=require('./journal-delivery-v67.cjs');
const key=o=>`${o.p.source}:${o.g}`;
function plan(s,r,id){
 const no=reason=>({decision:'abstain',reason,id});
 if(s.pending)return no('reservation-pending');
 if(s.policy!=='dependency')return no('requires-dependency-policy');
 const o=r.offers.find(x=>key(x)===id);
 if(!o||S.contract(o.p)?.type!=='ordered'||o.p.seq<2)return no('not-ordered-dependent');
 if(o.pending!==null)return no('dependent-challenge-pending');
 if(o.evidence?.kind!=='report'||o.evidence.status!=='buffered')return no('no-buffered-history');
 const pred=r.offers.filter(x=>S.contract(x.p)?.type==='ordered'&&x.p.source===o.p.source&&x.p.actor===o.p.actor&&x.p.version===o.p.version&&x.p.seq===o.p.seq-1);
 if(pred.length!==1)return no('missing-or-ambiguous-predecessor');
 const p=pred[0],pj=s.jobs.filter(j=>j.id===key(p)),oj=s.jobs.filter(j=>j.id===id),data=pj.filter(j=>j.action==='data'),pq=pj.filter(j=>j.action==='query'),oq=oj.filter(j=>j.action==='query');
 if(p.pending!==null||[...pj,...oj].some(j=>j.status==='queued'))return no('related-job-pending');
 if(p.evidence?.kind!=='absent'||p.evidence.status!=='no-exact-retained-record')return no('no-prerequisite-absence-history');
 if(data.length!==2||pq.length!==1||oq.length!==1||pq[0].status!=='evidence-consumed'||oq[0].status!=='evidence-consumed'||data.some(j=>j.status!=='data-sent-unconfirmed')||data[0].n>=pq[0].n||Math.max(pq[0].n,oq[0].n)>=data[1].n)return no('requires-bounded-replay-history');
 if(s.jobs.length>=A.CAP)return no('job-capacity');
 if(r.delivery.length>=J.DELIVERY_CAP)return no('delivery-backpressure');
 if(s.budget-s.spent<A.QUERY)return no('insufficient-airtime');
 return {decision:'proposal',reason:'refresh-dependent-after-replay-dispatch',id,target:id,action:'query',priority:Math.max(...oj.map(j=>j.priority)),reserved:A.QUERY,remaining:s.budget-s.spent,alternativeDataSlots:Math.floor((s.budget-s.spent)/A.DATA),dependentChallenge:o.evidence.challenge,predecessorChallenge:p.evidence.challenge,replayJob:data[1].n,plan:[['clean','clean']],warning:'Dispatch is not proof of execution. A fresh challenge retrieves a new historical assertion, not independently verified current truth. This proposal does not confirm the predecessor.'};
}
function preview(d,id){return plan(A.load(d),J.open(path.join(d,'requester'),path.join(d,'witness')).snapshot(),id);}
function enqueue(d,id,expected){const p=preview(d,id);if(p.decision!=='proposal'||JSON.stringify(p)!==JSON.stringify(expected))return {decision:'refused',reason:'proposal-changed-or-unavailable',current:p};return {decision:'queued',proposal:p,job:A.enqueue(d,p.target,p.action,p.priority,p.plan)};}
module.exports={plan,preview,enqueue};
if(require.main===module){try{const [op,d,id]=process.argv.slice(2);if(!d||!id||op!=='preview')throw Error('preview DIR DEPENDENT_ID');console.log(JSON.stringify(preview(d,id),null,2));}catch(e){console.error(e.message);process.exitCode=1;}}
