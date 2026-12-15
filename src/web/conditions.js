const editColumns = {
  vehicles: {start_depot_id:['出発センター','Start depot'], end_depot_id:['帰着センター','Return depot'],
    capacity:['積載容量','Capacity'], fixed_cost:['固定費','Fixed cost'],
    cost_per_driving_minute:['走行単価','Rate / min']},
  nodes: {selected:['対象','Include'], demand:['需要','Demand'], service_time:['作業（分）','Service (min)'],
    tw_start:['開始 HH:MM','From HH:MM'], tw_end:['終了 HH:MM','Until HH:MM']}
};
const editMessages={
  ready:['条件を変更して再計算できます。','Edit inputs and recalculate.'],
  dirty:['未反映の変更があります。下の結果は前回の計算です。','Unsaved changes. Results below are from the last solve.'],
  busy:['OR-Tools で計算中です（約20秒）…','Solving with OR-Tools (about 20 seconds)…'],
  empty:['配送先を1件以上選んでください。','Select at least one stop.'],
  window:['終了時刻は開始時刻以降にしてください。','End time must be at or after start time.'],
  400:['入力値と時間帯を確認してください。','Check input values and time windows.'],
  409:['別の計算が進行中です。少し待って再試行してください。','Another solve is running. Try again shortly.'],
  422:['実行可能解が見つかりません。積載容量や時間帯を見直してください。','No feasible plan found. Check capacity and time windows.'],
  failed:['再計算できません。サーバーを確認してください。','Recalculation failed. Check the server.']
};
let editState='ready';
const editRows={nodes:[],vehicles:[]};

function editStatus(key){
  editState=key;
  const error=!['ready','dirty','busy'].includes(key);
  $('editStatus').classList.toggle('error',error);
  $('editStatus').textContent=tr(...editMessages[key])+
    (error?tr(' 表示結果は変更されていません。',' Previous results retained.'):'');
}

function depotOptions(select,value){
  select.replaceChildren();
  if(select===$('allDepots')){
    const mixed=new Option(tr('車両別に指定','Individual assignments'),'');
    mixed.disabled=true;
    select.add(mixed);
  }
  for(const depot of conditions.depots){
    const name=stopName({...depot,node_id:depot.id});
    select.add(new Option(name+' · '+clock(depot.tw_start)+'–'+clock(depot.tw_end),depot.id));
  }
  select.value=value;
  select.disabled=conditions.depots.length===1;
}

function refreshSelection(){
  const depots=new Set(editRows.vehicles.flatMap(r=>[r.start_depot_id.value,r.end_depot_id.value]));
  $('allDepots').value=depots.size===1?[...depots][0]:'';
  const selected=editRows.nodes.filter(row=>row.selected.checked);
  for(const [i,row] of editRows.nodes.entries()){
    for(const key of ['demand','service_time','tw_start','tw_end']){
      row[key].disabled=!row.selected.checked||(key==='demand'&&conditions.nodes[i].paired!==null);
    }
  }
  $('allStops').checked=selected.length===editRows.nodes.length;
  $('allStops').indeterminate=selected.length>0&&!$('allStops').checked;
  const demand=sum(selected.map(r=>Number(r.demand.value)));
  const capacity=sum(editRows.vehicles.map(r=>Number(r.capacity.value)));
  $('editTotals').textContent=deliveries(selected.length)+tr(' ・ 需要 ',' · Demand ')+fmt(demand)+
    tr(' / 総容量 ',' / Capacity ')+fmt(capacity);
}

function updateEditorLanguage(){
  depotOptions($('allDepots'),'');
  for(const row of editRows.vehicles){
    for(const select of [row.start_depot_id,row.end_depot_id])depotOptions(select,select.value);
  }
  $('baseline').href='/'+tr('#ja','#en');
  for(const group of ['vehicles','nodes']){
    const fleet=group==='vehicles';
    const table=$(fleet?'vehicleInputs':'nodeInputs');
    const labels=Object.values(editColumns[group]).map(pair=>tr(...pair));
    const cells=table.tHead.rows[0].cells;
    cells[0].textContent=fleet?tr('車両','Vehicle'):tr('配送先','Stop');
    labels.forEach((text,i)=>cells[i+1].textContent=text);
    conditions[group].forEach((item,i)=>{
      const name=fleet?vehicleName({...item,vehicle_id:item.id}):stopName({...item,node_id:item.id});
      table.tBodies[0].rows[i].cells[0].textContent=name;
      Object.values(editRows[group][i]).forEach((input,j)=>input.setAttribute('aria-label',name+' '+labels[j]));
    });
  }
  refreshSelection();
  editStatus(editState);
}

function populateEditor(){
  for(const group of ['vehicles','nodes']){
    const table=$(group==='vehicles'?'vehicleInputs':'nodeInputs');
    table.replaceChildren();
    const head=table.createTHead().insertRow();
    const keys=Object.keys(editColumns[group]);
    for(let i=0;i<=keys.length;i++)head.append(document.createElement('th'));
    const body=table.createTBody();
    editRows[group]=conditions[group].map(item=>{
      const row=body.insertRow(),fields={};
      row.insertCell();
      for(const key of keys){
        const depot=key.endsWith('_depot_id');
        const input=document.createElement(depot?'select':'input');
        if(depot){
          depotOptions(input,item[key]);
        }else if(key==='selected'){
          input.type='checkbox';
          input.checked=item.selected;
          input.oninput=()=>{
            const other=conditions.nodes.findIndex(n=>n.id===item.paired);
            if(other>=0)editRows.nodes[other].selected.checked=input.checked;
          };
        }else{
          input.required=true;
          if(key.startsWith('tw_')){
            input.pattern='([01][0-9]|2[0-3]):[0-5][0-9]|24:00';
            input.placeholder='08:00';
            input.value=clock(item[key]);
          }else{
            input.type='number';
            input.min=0;
            input.max=key==='service_time'?1440:1000000000;
            input.value=item[key];
          }
        }
        fields[key]=input;
        row.insertCell().append(input);
      }
      return fields;
    });
  }
  editState='ready';
  updateEditorLanguage();
}

function readEdits(group){
  return editRows[group].map(row=>{
    const values={};
    for(const [key,input] of Object.entries(row)){
      if(key.endsWith('_depot_id'))values[key]=Number(input.value);
      else if(key==='selected')values[key]=input.checked;
      else if(key.startsWith('tw_')){
        const [h,m]=input.value.split(':').map(Number);
        values[key]=h*60+m;
      }else values[key]=input.valueAsNumber;
    }
    return values;
  });
}

if(conditions){
  $('editor').hidden=false;
  $('runNote').hidden=!location.search.startsWith('?run=');
  populateEditor();
  $('undoEdits').onclick=populateEditor;
  $('allDepots').oninput=()=>{
    for(const row of editRows.vehicles){
      row.start_depot_id.value=row.end_depot_id.value=$('allDepots').value;
    }
  };
  $('allStops').oninput=()=>{
    for(const row of editRows.nodes)row.selected.checked=$('allStops').checked;
  };
  $('editForm').oninput=()=>{refreshSelection();editStatus('dirty')};
  $('editForm').onsubmit=async event=>{
    event.preventDefault();
    const nodes=readEdits('nodes'),vehicles=readEdits('vehicles');
    if(!nodes.some(n=>n.selected))return editStatus('empty');
    const bad=nodes.findIndex(n=>n.selected&&n.tw_start>n.tw_end);
    if(bad>=0){
      editRows.nodes[bad].tw_end.focus();
      return editStatus('window');
    }
    nodes.forEach((node,i)=>{
      if(!node.selected){
        for(const key of Object.keys(node))if(key!=='selected')node[key]=conditions.nodes[i][key];
      }
    });
    $('editFields').disabled=true;
    editStatus('busy');
    try{
      const response=await fetch('/solve',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({nodes,vehicles})});
      if(!response.ok)return editStatus(editMessages[response.status]?response.status:'failed');
      const {path}=await response.json();
      location.assign(path+(current?'#cost-':'#')+tr('ja','en'));
    }catch{editStatus('failed')}
    finally{$('editFields').disabled=false}
  };
}
