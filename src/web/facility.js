// Both models are solved before the page is served, including offline snapshots.
let medianMode=false, selectedSite=null;
const sitesById=new Map(facility.sites.map((s,i)=>[s.id,{...s,index:i}]));
const customersById=new Map(facility.customers.map(c=>[c.id,c]));
const siteNames={West:'西拠点',North:'北拠点',Central:'中央拠点',East:'東拠点',South:'南拠点'};
const siteName=id=>facility.sample&&!english?siteNames[id]:id;
const siteColor=id=>color(sitesById.get(id).index);
for(const {p} of facility.median)$('pCount').add(new Option(p,p));
$('pCount').value=facility.p;

function solution(){
  return medianMode?facility.median[$('pCount').selectedIndex]:facility.capacitated;
}
function switchModel(median){
  medianMode=median;
  selectedSite=null;
  renderFacility();
}
$('capacitated').onclick=()=>switchModel(false);
$('median').onclick=()=>switchModel(true);
$('pCount').onchange=()=>switchModel(true);
$('showSites').onclick=()=>switchModel(medianMode);
$('facilitySave').onclick=()=>downloadJSON(solution(),'facility-'+solution().mode+'.json');

function renderFacility(){
  const result=solution();
  const solved=!!result.assignments;
  const open=new Map((result.facilities||[]).map(f=>[f.facility_id,f]));
  const records=(result.assignments||[]).filter(a=>selectedSite===null||a.facility_id===selectedSite);
  const status={
    OPTIMAL:tr('最適性を証明済み','Proven optimal'),
    FEASIBLE:tr('実行可能解・最適性未証明','Feasible · Optimality not proven'),
    INFEASIBLE:tr('実行不可能','Infeasible'),
    UNKNOWN:tr('解を確認できません','No solution confirmed')
  };
  $('facilityStatus').textContent=(facility.sample?tr('合成データ','Demo data'):tr('指定シナリオ','Custom scenario'))+
    ' / '+(status[result.status]||result.status);
  $('capacitated').setAttribute('aria-pressed',!medianMode);
  $('median').setAttribute('aria-pressed',medianMode);
  $('pControl').hidden=!medianMode;
  $('facilityNote').textContent=medianMode
    ?tr('P-Median は開設数を固定し、輸送費を最小化します。容量と固定費は考慮しません。',
        'P-Median minimizes transport cost for a fixed number of sites. Capacity and fixed costs are excluded.')
    :tr('容量の範囲内で、固定費と輸送費の合計を最小化します。各顧客の需要は1拠点に割り当てます。',
        'Minimize fixed and transport costs subject to capacity. Each customer is served by one site.');
  $('facilityMetrics').innerHTML=[
    [tr('開設拠点','Open sites'),open.size+' / '+facility.sites.length],
    [tr('輸送費','Transport cost'),result.transport_cost],
    [tr('固定費','Fixed cost'),medianMode?tr('対象外','Excluded'):result.fixed_cost],
    [tr('目的関数値','Objective value'),result.total_cost]
  ].map(([label,value])=>'<article><div class="muted">'+label+'</div><div class="value">'+
    (solved?fmt(value):'—')+'</div></article>').join('');
  $('demand').textContent=tr('総需要 ','Total demand ')+fmt(sum(facility.customers.map(c=>c.demand)));
  $('siteList').replaceChildren();
  for(const site of facility.sites){
    const active=open.get(site.id);
    const item=document.createElement('button');
    item.className='vehicle'+(selectedSite===site.id?' selected':'');
    item.style.setProperty('--c',active?siteColor(site.id):'#96a5b5');
    item.disabled=!active;
    item.setAttribute('aria-pressed',selectedSite===site.id);
    const capacity=medianMode?'':' / '+fmt(site.capacity);
    const info=active?tr('配分需要 ','Assigned ')+fmt(active.assigned_demand)+capacity:
      solved?tr('未開設','Closed'):'—';
    item.innerHTML='<div class="row"><span><i class="dot"></i>'+esc(siteName(site.id))+
      '</span><small>'+info+'</small></div>';
    if(!medianMode){
      const rate=active&&site.capacity?active.assigned_demand/site.capacity:0;
      item.innerHTML+='<div class="line"><small>'+tr('固定費 ','Fixed ')+fmt(site.fixed_cost)+
        '</small><div class="track"><div style="width:'+100*rate+'%"></div></div></div>';
    }
    item.onclick=()=>{selectedSite=selectedSite===site.id?null:site.id;renderFacility()};
    $('siteList').append(item);
  }
  $('allocationScope').textContent=selectedSite===null?tr('全拠点','All sites'):siteName(selectedSite);
  $('assignmentRows').innerHTML=records.map(a=>'<tr><td>'+esc(a.customer_id)+
    '</td><td><i class="dot" style="--c:'+siteColor(a.facility_id)+'"></i>'+esc(siteName(a.facility_id))+
    '</td><td>'+fmt(a.demand)+'</td><td>'+fmt(a.transport_cost/a.demand)+'</td><td>'+
    fmt(a.transport_cost)+'</td></tr>').join('');
  drawAllocations(open,records,solved);
  syncMap('allocation');
}

function drawAllocations(open,records,solved){
  const points=facility.sites.concat(facility.customers);
  const xs=points.map(p=>p.lon),ys=points.map(p=>p.lat);
  const cx=(Math.min(...xs)+Math.max(...xs))/2,cy=(Math.min(...ys)+Math.max(...ys))/2;
  const aspect=Math.cos(cy*Math.PI/180);
  const scale=Math.min(650/Math.max(.0001,(Math.max(...xs)-Math.min(...xs))*aspect),
                       325/Math.max(.0001,Math.max(...ys)-Math.min(...ys)));
  const xy=p=>[400+(p.lon-cx)*aspect*scale,210-(p.lat-cy)*scale];
  const lines=[],pins=[];
  for(const a of records){
    const start=xy(sitesById.get(a.facility_id)),end=xy(customersById.get(a.customer_id));
    const c=siteColor(a.facility_id);
    lines.push('<polyline points="'+start+' '+end+'" stroke="'+c+'" stroke-opacity=".6" stroke-width="3"/>');
    pins.push('<g transform="translate('+end+')"><circle r="9" fill="'+c+'" stroke="white" stroke-width="2"/>'+
      '<text y="25">'+esc(a.customer_id)+'</text></g>');
  }
  for(const site of facility.sites){
    const active=open.has(site.id),c=active?siteColor(site.id):'#8999ac';
    const faded=selectedSite!==null&&selectedSite!==site.id;
    pins.push('<g transform="translate('+xy(site)+')" opacity="'+(faded ? 0.4 : 1)+'">'+
      '<path d="M0 -14 L14 0 0 14 -14 0Z" fill="'+(active?c:'white')+'" stroke="'+c+'" stroke-width="3"/>'+
      '<text y="-22" stroke="white" stroke-width="4" paint-order="stroke">'+esc(siteName(site.id))+'</text></g>');
  }
  $('allocation').setAttribute('aria-label',tr('拠点と顧客の割り当て','Facility and customer assignments'));
  $('allocation').innerHTML=solved?lines.concat(pins).join(''):
    '<text x="400" y="210">'+tr('表示できる割り当てがありません','No assignments available')+'</text>';
}
