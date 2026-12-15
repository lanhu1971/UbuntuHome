let {input:networkInput,result:networkResult}=networkModel;
const dcFilter=$('dcFilter');
dcFilter.add(new Option('',''));
for(const id of networkResult.open_distribution_centers||[])dcFilter.add(new Option(id,id));
dcFilter.onchange=renderLegs;
$('hideClosed').onchange=renderNetwork;
$('networkSave').onclick=()=>downloadJSON(networkResult,'two-echelon.json');

function renderLegs(){
  const rows=[];
  for(const incoming of [true,false]){
    const costs=incoming?networkInput.inbound_unit_cost:networkInput.outbound_unit_cost;
    for(const leg of incoming?networkResult.inbound:networkResult.outbound){
      if(dcFilter.value&&dcFilter.value!==leg.dc_id)continue;
      const a=incoming?leg.factory_id:leg.dc_id,b=incoming?leg.dc_id:leg.customer_id;
      rows.push('<tr><td>'+esc(a)+'</td><td>'+esc(b)+'</td><td>'+fmt(leg.quantity)+
        '</td><td>'+fmt(costs[a][b])+'</td><td>'+fmt(costs[a][b]*leg.quantity)+'</td></tr>');
    }
  }
  $('legs').innerHTML=rows.join('');
}

function renderNetwork(){
  if(conditions)refreshNetworkEditor();
  const r=networkResult,d=networkInput;
  const solved=!!r.costs;
  const status={OPTIMAL:tr('最適性を証明済み','Proven optimal'),FEASIBLE:tr('実行可能解・最適性未証明','Feasible · Optimality not proven'),
    INFEASIBLE:tr('実行不可能','Infeasible')};
  $('networkStatus').textContent=(networkModel.sample?tr('合成データ','Demo data'):tr('指定シナリオ','Custom scenario'))+
    ' / '+(status[r.status]||r.status);
  dcFilter.options[0].text=tr('すべて','All');
  dcFilter.disabled=$('hideClosed').disabled=!solved;
  const metrics=[
    [tr('開設工場','Open factories'),solved?r.open_factories.length+' / '+d.factories.length:'—'],
    [tr('開設 DC','Open DCs'),solved?r.open_distribution_centers.length+' / '+d.distribution_centers.length:'—'],
    [tr('総需要','Total demand'),fmt(sum(d.customers.map(c=>c.demand)))],
    [tr('総費用','Total cost'),solved?fmt(r.total_cost):'—']];
  $('networkMetrics').innerHTML=metrics.map(([label,n])=>
    '<article><div class="muted">'+label+'</div><div class="value">'+n+'</div></article>').join('');
  $('flow').setAttribute('aria-label',tr('工場から DC、顧客への出荷量','Shipments from factories through DCs to customers'));
  if(!solved){
    $('breakdown').textContent=tr('表示できる出荷計画がありません','No shipment plan available');
    return;
  }
  const costs=[
    [tr('工場固定費','Factory fixed costs'),r.costs.factory_fixed],
    [tr('DC 固定費','DC fixed costs'),r.costs.dc_fixed],
    [tr('工場 → DC 輸送費','Inbound transport'),r.costs.inbound_transport],
    [tr('DC → 顧客 輸送費','Outbound transport'),r.costs.outbound_transport]];
  $('breakdown').innerHTML=costs.map(([label,n],i)=>
    '<div class="row"><span>'+label+'</span><b>'+fmt(n)+'</b></div><div class="track"><div style="--c:'+
    color(i)+';width:'+(r.total_cost?100*n/r.total_cost:0)+'%"></div></div>').join('');
  drawFlow();
  renderLegs();
  syncMap('flow');
}

function drawFlow(){
  const r=networkResult,d=networkInput;
  const groups=[d.factories,d.distribution_centers,d.customers];
  const open=[new Set(r.open_factories),new Set(r.open_distribution_centers)];
  const visible=groups.map((group,k)=>group.filter(p=>!$('hideClosed').checked||k===2||open[k].has(p.id)));
  const height=54+Math.max(...visible.map(g=>g.length))*104;
  const columns=[100,410,720],titles=[tr('工場','Factories'),tr('物流センター','Distribution centers'),tr('顧客','Customers')];
  const boxes=[],links=[],labels=[];
  const positions=visible.map((group,k)=>{
    boxes.push('<text class="strong" x="'+columns[k]+'" y="31">'+titles[k]+'</text>');
    const index=new Map();
    group.forEach((p,i)=>{
      const y=50+(i+.5)*(height-54)/group.length;
      index.set(p.id,y);
      const active=k===2||open[k].has(p.id);
      const col=active?color(k):'#acb7c4';
      const quantity=k===2?p.demand:sum(r.inbound.filter(l=>(k===0?l.factory_id:l.dc_id)===p.id).map(l=>l.quantity));
      const note=!active?tr('未開設','Closed'):k===2?tr('需要 ','Demand ')+fmt(quantity):
        tr('出荷 ','Flow ')+fmt(quantity)+(p.capacity!=null?' / '+fmt(p.capacity):'');
      boxes.push('<g transform="translate('+columns[k]+' '+y+')"><rect x="-82" y="-34" width="164" height="68" rx="10" stroke="'+col+
        '" stroke-width="2" fill="'+(active?col+'0d':'#f2f4f7')+'"/><text class="strong" y="-5">'+esc(p.id)+
        '</text><text y="18">'+note+'</text></g>');
    });
    return index;
  });
  const peak=Math.max(...r.inbound.concat(r.outbound).map(l=>l.quantity));
  [r.inbound,r.outbound].forEach((legs,k)=>{
    for(const l of legs){
      const a=positions[k].get(k?l.dc_id:l.factory_id),b=positions[k+1].get(k?l.customer_id:l.dc_id);
      const x=columns[k]+82,z=columns[k+1]-82,mid=(x+z)/2;
      links.push('<path d="M'+x+' '+a+' C'+mid+' '+a+' '+mid+' '+b+' '+(z-9)+' '+b+
        '" fill="none" stroke="'+color(k)+'" opacity=".7" stroke-width="'+(2+9*l.quantity/peak)+'"/>'+
        '<path d="M'+z+' '+b+' l-11 -7 v14Z" fill="'+color(k)+'"/>');
      labels.push('<text x="'+mid+'" y="'+((a+b)/2+5)+'" stroke="white" stroke-width="6" paint-order="stroke">'+fmt(l.quantity)+'</text>');
    }
  });
  $('flow').setAttribute('viewBox','0 0 820 '+height);
  $('flow').innerHTML=links.concat(labels,boxes).join('');
}

const quantityGroups=['factories','distribution_centers','customers'];
const quantityRows={};
let networkState='ready';

function populateNetworkEditor(source){
  $('networkTables').replaceChildren();
  for(const group of quantityGroups){
    const section=document.createElement('div');
    section.innerHTML='<h3></h3><div class="scroll"><table><thead><tr></tr></thead><tbody></tbody></table></div>';
    $('networkTables').append(section);
    const fields=group==='customers'?['demand']:['capacity','fixed_shipment'];
    const table=section.querySelector('table');
    const head=table.tHead.rows[0];
    for(let i=0;i<fields.length+2;i++)head.append(document.createElement('th'));
    quantityRows[group]=source[group].map(item=>{
      const row=table.tBodies[0].insertRow();
      row.insertCell().textContent=item.id;
      const inputs={};
      for(const key of fields){
        const input=document.createElement('input');
        input.type='number';
        input.min=0;
        input.max=1e12;
        input.step='any';
        input.required=key==='demand'||(group==='factories'&&key==='capacity');
        input.value=item[key]??'';
        row.insertCell().append(input);
        inputs[key]=input;
      }
      row.insertCell();
      return inputs;
    });
  }
  refreshNetworkEditor();
}

function readQuantities(){
  return Object.fromEntries(quantityGroups.map(group=>[group,quantityRows[group].map(row=>
    Object.fromEntries(Object.entries(row).map(([key,input])=>[key,input.value===''?null:input.valueAsNumber]))
  )]));
}

function networkFeedback(){
  const edits=readQuantities();
  const demand=sum(edits.customers.map(row=>row.demand));
  $('networkTotals').textContent=tr('入力総需要 ','Input demand ')+fmt(demand);
  const messages={
    ready:['',''],
    dirty:['未反映の変更があります。結果は前回の計算です。','Pending edits. Results show the last solve.'],
    busy:['SCIP で計算中…','Solving with SCIP…'],
    done:['再計算しました。','Results updated.'],
    empty:['総需要を正の値にしてください。','Total demand must be positive.'],
    invalid:['入力値を確認してください。','Check input values.'],
    conflict:['出荷上限・指定出荷量と顧客需要が両立しません。','Shipment limits or fixed quantities conflict with demand.'],
    unavailable:['実行可能解を確認できませんでした。','No feasible solution was confirmed.'],
    locked:['別の計算が進行中です。少し待って再試行してください。','Another solve is running. Try again shortly.'],
    failed:['再計算できません。サーバーを確認してください。','Recalculation failed. Check the server.']
  };
  const error=!['ready','dirty','busy','done'].includes(networkState);
  $('networkMessage').classList.toggle('error',error);
  $('networkMessage').textContent=tr(...messages[networkState])+
    (error?tr(' 表示結果は変更されていません。',' Displayed results are unchanged.'):'');
}

function refreshNetworkEditor(){
  const titles=[tr('工場','Factories'),tr('物流センター','Distribution centers'),tr('顧客','Customers')];
  quantityGroups.forEach((group,index)=>{
    const section=$('networkTables').children[index];
    section.querySelector('h3').textContent=titles[index];
    const labels=index===2?[tr('需要','Demand')]:[tr('出荷上限','Capacity'),tr('指定出荷量','Fixed shipment')];
    const headings=['ID',...labels,tr('計算済み出荷量','Solved shipment')];
    section.querySelectorAll('th').forEach((th,i)=>th.textContent=headings[i]);
    const totals=new Map();
    const legs=index===0?networkResult.inbound:networkResult.outbound;
    const idKey=['factory_id','dc_id','customer_id'][index];
    for(const leg of legs||[])totals.set(leg[idKey],(totals.get(leg[idKey])||0)+leg.quantity);
    quantityRows[group].forEach((row,i)=>{
      const id=networkInput[group][i].id;
      Object.entries(row).forEach(([key,input],j)=>{
        input.setAttribute('aria-label',titles[index]+' '+id+' '+labels[j]);
        if(!input.required)input.placeholder=key==='capacity'?tr('総需要','Demand'):tr('自動','Auto');
      });
      section.querySelector('tbody').rows[i].cells[headings.length-1].textContent=
        networkResult.costs?fmt(totals.get(id)||0):'—';
    });
  });
  networkFeedback();
}

if(conditions){
  $('networkEditor').hidden=false;
  populateNetworkEditor(networkInput);
  $('networkUndo').onclick=()=>{networkState='ready';populateNetworkEditor(networkInput)};
  $('networkReset').onclick=()=>{networkState='dirty';populateNetworkEditor(networkModel.input)};
  $('networkForm').oninput=()=>{networkState='dirty';networkFeedback()};
  $('networkForm').onsubmit=async event=>{
    event.preventDefault();
    const edits=readQuantities();
    if(!edits.customers.some(row=>row.demand>0)){
      networkState='empty';
      networkFeedback();
      return;
    }
    $('networkFields').disabled=true;
    networkState='busy';
    networkFeedback();
    try{
      const response=await fetch('/network/solve',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify(edits)});
      if(!response.ok){
        networkState=response.status===409?'locked':response.status===400?'invalid':'failed';
        return;
      }
      const {input,result}=await response.json();
      if(!result.costs){
        networkState=result.status==='INFEASIBLE'?'conflict':'unavailable';
        return;
      }
      networkInput=input;
      networkResult=result;
      const selected=dcFilter.value;
      dcFilter.options.length=1;
      for(const id of result.open_distribution_centers)dcFilter.add(new Option(id,id));
      dcFilter.value=result.open_distribution_centers.includes(selected)?selected:'';
      networkState='done';
      renderNetwork();
    }catch{networkState='failed'}
    finally{
      $('networkFields').disabled=false;
      networkFeedback();
    }
  };
}
