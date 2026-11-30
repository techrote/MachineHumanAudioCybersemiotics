'use strict';
// Refs #512. Sender-local, operator-approved bounded repair; no reporter oracle.
const path=require('node:path'),A=require('./airtime-v74.cjs'),S=require('./semantic-v33.cjs'),J=require('./journal-delivery-v67.cjs');
const key=o=>`${o.p.source}:${o.g}`;
function plan(s,r,id){
 const no=reason=>({decision:'abstain',reason,id});
 if(s.pending)return no('reservation-pending');
 if(s.policy!=='dependency')return no('requires-dependency-policy');
 const o=r.offers.find(o=>key(o)===id);
 if(!o||S.contract(o.p)?.type!=='ordered'||o.p.seq<2)return no('not-ordered-dependent');
 if(o.pending!==null||o.evidence?.kind!=='report'||o.evidence.status!=='buffered')return no('no-current-buffered-report');
 const matching=r.offers.filter(x=>S.contract(x.p)?.type==='ordered'&&x.p.source===o.p.source&&x.p.actor===o.p.actor&&x.p.version===o.p.version&&x.p.seq===o.p.seq-1);
 if(matching.length!==1)return no('missing-or-ambiguous-predecessor');
 const p=matching[0],pid=key(p),jobs=s.jobs.filter(j=>j.id===pid),data=jobs.filter(j=>j.action==='data'),queries=jobs.filter(j=>j.action==='query');
 if(p.pending!==null||jobs.some(j=>j.status==='queued'))return no('predecessor-in-flight');
 if(data.length!==1||!['data-sent-unconfirmed','interrupted-unknown'].includes(data[0].status))return no('requires-one-prior-dispatch');
 let action,reason;
 if(p.evidence===null&&queries.length===0){action='query';reason='inspect-prerequisite';}
 else if(p.evidence?.kind==='absent'&&p.evidence.status==='no-exact-retained-record'&&queries.some(j=>j.status==='evidence-consumed')){action='data';reason='bounded-replay-after-absence';}
 else return no('no-eligible-prerequisite-evidence');
 const reserved=action==='data'?A.DATA:A.QUERY;
 if(s.jobs.length>=A.CAP)return no('job-capacity');
 if(action==='query'&&r.delivery.length>=J.DELIVERY_CAP)return no('delivery-backpressure');
 if(s.budget-s.spent<reserved)return no('insufficient-airtime');
 const priority=Math.max(data[0].priority,...s.jobs.filter(j=>j.id===id).map(j=>j.priority));
 return {decision:'proposal',reason,id,target:pid,action,priority,reserved,dependentChallenge:o.evidence.challenge,predecessorChallenge:p.evidence?.challenge??null,plan:[['clean','clean']],warning:'Historical reporter evidence is not proof of current truth or nonexecution; replay is limited to this synthetic exact-identity receiver.'};
}
function preview(d,id){return plan(A.load(d),J.open(path.join(d,'requester'),path.join(d,'witness')).snapshot(),id);}
function enqueue(d,id,expected){const p=preview(d,id);if(p.decision!=='proposal'||JSON.stringify(p)!==JSON.stringify(expected))return {decision:'refused',reason:'proposal-changed-or-unavailable',current:p};return {decision:'queued',proposal:p,job:A.enqueue(d,p.target,p.action,p.priority,p.plan)};}
module.exports={plan,preview,enqueue};
if(require.main===module){try{const [op,d,id]=process.argv.slice(2);if(!d||!id||!['preview','enqueue'].includes(op))throw Error('preview|enqueue DIR DEPENDENT_ID');const p=preview(d,id);console.log(JSON.stringify(op==='preview'?p:enqueue(d,id,p),null,2));}catch(e){console.error(e.message);process.exitCode=1;}}
