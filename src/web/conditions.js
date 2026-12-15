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
  updateAddTools();
  editStatus(editState);
}

function appendInputRow(body,group,item){
  const keys=Object.keys(editColumns[group]);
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
}

function populateEditor(){
  for(const group of ['vehicles','nodes']){
    const table=$(group==='vehicles'?'vehicleInputs':'nodeInputs');
    table.replaceChildren();
    const head=table.createTHead().insertRow();
    const keys=Object.keys(editColumns[group]);
    for(let i=0;i<=keys.length;i++)head.append(document.createElement('th'));
    const body=table.createTBody();
    editRows[group]=conditions[group].map(item=>appendInputRow(body,group,item));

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
  conditions.points??={};
  conditions.additions??=[];
}
const originalInputs=structuredClone(conditions);
let adding,editingPlace=null;
function updateAddTools(){
  const full=conditions.additions.length>=100;
  const places=[...conditions.depots,...conditions.nodes];
  const target=$('locationTarget'),previous=target.value;
  target.replaceChildren();
  for(const place of places){
    const prefix=conditions.depots.includes(place)?tr('拠点','Depot'):tr('配送先','Stop');
    target.add(new Option(prefix+' · '+stopName({...place,node_id:place.id})+(place.address?' · '+place.address:''),place.id));
  }
  if(previous)target.value=previous;
  if(target.selectedIndex<0)target.selectedIndex=0;
  const used=new Set(places.map(p=>p.road));
  const free=Object.keys(conditions.points).some(k=>!used.has(k));
  $('addVehicle').disabled=full;
  $('addStop').disabled=$('addDepot').disabled=full||!free;
  $('addHint').textContent=full?tr('追加は合計100件までです。','Limit of 100 additions reached.'):
    free?tr('追加後に2案を再計算してください。','Recalculate both plans after adding items.'):
    tr('地点追加には空き地点のある座標付き道路網が必要です。','Adding places requires a road network with unused georeferenced points.');
}

function chooseRoad(){
  const select=$('addRoad'),map=$('placeMap');
  select.replaceChildren();
  map.replaceChildren();
  const used=new Set([...conditions.depots,...conditions.nodes].filter(p=>p!==editingPlace).map(p=>p.road));
  const points=Object.entries(conditions.points);
  const xs=points.map(([,p])=>p[0]),ys=points.map(([,p])=>p[1]);
  const minX=Math.min(...xs),maxY=Math.max(...ys);
  const width=Math.max(...xs)-minX,height=maxY-Math.min(...ys);
  const circles=new Map();
  for(const [key,[lon,lat]] of points){
    const circle=document.createElementNS('http://www.w3.org/2000/svg','circle');
    circle.setAttribute('cx',width?16+448*(lon-minX)/width:240);
    circle.setAttribute('cy',height?16+216*(maxY-lat)/height:124);
    circle.setAttribute('r',points.length>300?4:8);
    map.append(circle);
    if(used.has(key)){
      circle.classList.add('used');
      continue;
    }
    select.add(new Option(key+' · '+lat.toFixed(5)+', '+lon.toFixed(5),key));
    circles.set(key,circle);
    circle.onclick=()=>{select.value=key;select.onchange()};
  }
  if(editingPlace)select.value=editingPlace.road;
  select.onchange=()=>{
    showRoutingPoint();
    map.querySelector('.picked')?.classList.remove('picked');
    circles.get(select.value)?.classList.add('picked');
  };
  select.onchange();
}

function openAddition(kind,place=null){
  adding=kind;
  editingPlace=place;
  resetPicker();
  $('placeAddress').value=place?.address||'';
  $('applyPlace').textContent=place?tr('変更を反映','Apply changes'):tr('追加','Add');
  $('addName').parentElement.hidden=Boolean(place);
  $('addName').disabled=Boolean(place);
  $('placeHours').hidden=Boolean(place);
  $('roadOptions').hidden=!Object.keys(conditions.points).length;
  const vehicle=kind==='vehicle',depot=kind==='depot';
  $('addTitle').textContent=vehicle?tr('車両追加','Add vehicle'):depot?tr('拠点追加','Add depot'):tr('配送先追加','Add stop');
  $('addHelp').textContent=vehicle?tr('容量と費用の初期値は前回の計画の1台目と同じです。追加後に変更できます。','Capacity and rates default to the first vehicle in the last plan. Adjust them after adding.'):
    depot?tr('営業時間を指定し、追加後に出発・帰着センターとして選択してください。','Set opening hours, then assign the depot to vehicles.'):
    tr('作業開始時間帯を指定し、追加後に需要・作業時間を変更できます。','Set the service window, then adjust demand and service time.');
  $('addError').textContent=$('addName').value='';
  $('placeOptions').hidden=vehicle;
  $('addStart').disabled=$('addEnd').disabled=vehicle;
  $('addStart').value='08:00';
  $('addEnd').value='17:00';
  if(place){
    $('addTitle').textContent=stopName({...place,node_id:place.id})+tr(' ・ 住所と位置',' · Address and location');
    $('addHelp').textContent=$('roadOptions').hidden?tr('行列のみの場合は住所だけ変更できます。','Only the address is editable without road points.'):'';
  }
  if(!vehicle&&!$('roadOptions').hidden)chooseRoad();
  $('addDialog').showModal();
}

function addItem(event){
  event.preventDefault();
  const address=$('placeAddress').value.trim();
  if(editingPlace){
    editingPlace.address=address;
    if(!$('roadOptions').hidden)editingPlace.road=$('addRoad').value;
    const spec=conditions.additions.find(a=>a.kind!=='vehicle'&&a.name===editingPlace.name);
    if(spec)spec.road=editingPlace.road;
    updateAddTools();
    editStatus('dirty');
    $('addDialog').close();
    return;
  }
  const name=$('addName').value.trim(),fleet=conditions.vehicles;
  const places=[...conditions.depots,...conditions.nodes];
  const vehicle=adding==='vehicle';
  if(!name||(vehicle?fleet:places).some(item=>item.name===name)){
    $('addError').textContent=tr('重複しない名称を入力してください。','Enter a unique name.');
    return;
  }
  const addition={name,kind:adding};
  if(vehicle){
    const depot=Number($('allDepots').value||editRows.vehicles[0].start_depot_id.value);
    fleet.push({...fleet[0],id:Math.max(...fleet.map(v=>v.id))+1,name,
      start_depot_id:depot,end_depot_id:depot});
  }else{
    const start=$('addStart').valueAsNumber/60000,end=$('addEnd').valueAsNumber/60000;
    if(start>end){
      $('addError').textContent=tr(...editMessages.window);
      return;
    }
    Object.assign(addition,{road:$('addRoad').value,start,end});
    const item={name,address,road:addition.road,id:Math.max(...places.map(p=>p.id))+1,tw_start:start,tw_end:end};
    if(adding==='depot')conditions.depots.push(item);
    else conditions.nodes.push({...item,selected:true,demand:1,service_time:10,paired:null});
  }
  conditions.additions.push(addition);
  if(adding!=='depot'){
    const group=vehicle?'vehicles':'nodes';
    const body=$(vehicle?'vehicleInputs':'nodeInputs').tBodies[0];
    editRows[group].push(appendInputRow(body,group,conditions[group].at(-1)));
  }
  updateEditorLanguage();
  editStatus('dirty');
  $('addDialog').close();
  const target=vehicle?editRows.vehicles.at(-1).capacity:adding==='depot'?$('allDepots'):editRows.nodes.at(-1).demand;
  target.focus();
}

if(conditions){
  $('editLocation').onclick=()=>{
    const place=[...conditions.depots,...conditions.nodes].find(p=>p.id===Number($('locationTarget').value));
    openAddition('edit',place);
  };
  $('addVehicle').onclick=()=>openAddition('vehicle');
  $('addDepot').onclick=()=>openAddition('depot');
  $('addStop').onclick=()=>openAddition('stop');
  $('cancelAdd').onclick=()=>$('addDialog').close();
  $('addForm').onsubmit=addItem;
  $('editor').hidden=false;
  $('runNote').hidden=!location.search.startsWith('?run=');
  populateEditor();
  $('undoEdits').onclick=()=>{Object.assign(conditions,structuredClone(originalInputs));populateEditor()};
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
        body:JSON.stringify({nodes,vehicles,additions:conditions.additions,
          locations:[...conditions.depots,...conditions.nodes].map(({id,address,road})=>({id,address,road}))})});
      if(!response.ok)return editStatus(editMessages[response.status]?response.status:'failed');
      const {path}=await response.json();
      location.assign(path+(current?'#cost-':'#')+tr('ja','en'));
    }catch{editStatus('failed')}
    finally{$('editFields').disabled=false}
  };
}
