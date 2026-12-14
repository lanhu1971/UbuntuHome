// Load Leaflet locally. Only a selected map requests remote raster tiles.
const mapViews=new Map();
const tileURL='https://tile.openstreetmap.org/{z}/{x}/{y}.png';
let leafletReady;
function loadLeaflet(){
  if(!leafletReady){
    leafletReady=Promise.all(['css','js'].map(ext=>new Promise((resolve,reject)=>{
      const el=document.createElement(ext==='js'?'script':'link');
      if(ext==='js')el.src='/leaflet.js';
      else {el.rel='stylesheet';el.href='/leaflet.css'}
      el.onload=resolve;
      el.onerror=reject;
      document.head.append(el);
    })));
  }
  return leafletReady;
}

function mapData(id){
  const lines=[],pins=[];
  const ll=p=>[p.lat,p.lon];
  const add=(p,label,c,kind='point')=>pins.push({at:ll(p),label,c,kind});
  let demo;
  if(id==='flow'){
    const r=networkResult,d=networkInput;
    demo=networkModel.sample;
    if(!r.costs)return null;
    // Synthetic Osaka-area positions for the bundled example only.
    const coords=[
      [[34.733,135.438],[34.678,135.448],[34.626,135.437]],
      [[34.718,135.506],[34.662,135.514],[34.615,135.523]],
      [[34.701,135.588],[34.638,135.578]]
    ];
    const groups=[d.factories,d.distribution_centers,d.customers];
    const open=[r.open_factories,r.open_distribution_centers];
    const positions=groups.map((rows,k)=>{
      const byId=new Map();
      rows.forEach((p,i)=>{
        const active=k===2||open[k].includes(p.id);
        const at=demo?coords[k][i]:ll(p);
        byId.set(p.id,at);
        if(active||!$('hideClosed').checked){
          pins.push({at,label:p.id+(active?'':tr(' 未開設',' Closed')),c:active?color(k):'#64748b',kind:['F','DC','C'][k]});
        }
      });
      return byId;
    });
    const peak=Math.max(...r.inbound.concat(r.outbound).map(l=>l.quantity));
    [r.inbound,r.outbound].forEach((legs,k)=>{
      for(const l of legs){
        const a=positions[k].get(k?l.dc_id:l.factory_id);
        const b=positions[k+1].get(k?l.customer_id:l.dc_id);
        lines.push({path:[a,b],c:color(k),width:2+6*l.quantity/peak,qty:fmt(l.quantity)});
      }
    });
  }else if(id==='allocation'){
    demo=facility.sample;
    const result=solution();
    if(!result.assignments)return null;
    const opened=new Set(result.facilities.map(f=>f.facility_id));
    for(const site of facility.sites){
      if(selectedSite!==null&&site.id!==selectedSite)continue;
      add(site,siteName(site.id),opened.has(site.id)?siteColor(site.id):'#8491a2',opened.has(site.id)?'◆':'◇');
    }
    for(const row of result.assignments){
      if(selectedSite!==null&&row.facility_id!==selectedSite)continue;
      const customer=customersById.get(row.customer_id),site=sitesById.get(row.facility_id);
      lines.push({path:[ll(site),ll(customer)],c:siteColor(site.id),width:3});
      add(customer,customer.id,siteColor(site.id));
    }
  }else{
    demo=sample;
    const depots=new Map();
    plans[current].plan.routes.forEach((r,i)=>{
      if(focusIndex>=0&&focusIndex!==i)return;
      const path=r.road_segments?r.road_segments.flat().map(([x,y])=>[y,x]):r.stops.map(ll);
      if(path.length>1)lines.push({path,c:color(i),width:5});
      r.stops.forEach((s,j)=>{
        if(!j||j===r.stops.length-1)depots.set(s.node_id,s);
        else add(s,stopName(s),color(i),String(j));
      });
    });
    for(const s of depots.values())add(s,stopName(s),'#102640','◆');
  }
  const bounds=pins.map(p=>p.at).concat(lines.flatMap(l=>l.path));
  if(!bounds.length||bounds.some(([lat,lon])=>!Number.isFinite(lat)||!Number.isFinite(lon)||
      Math.abs(lat)>85.05112878||Math.abs(lon)>180))return null;
  return {lines,pins,bounds,demo};
}

function createView(id){
  const diagram=id==='flow'?$('flow').parentElement:$(id);
  const bar=document.createElement('div'),box=document.createElement('div');
  bar.className='mapbar controls';
  bar.innerHTML='<button></button><button>OpenStreetMap</button><small role="status"></small>';
  box.className='geo';
  box.hidden=true;
  diagram.before(bar,box);
  const [off,on,hint]=bar.children;
  const state={id,box,diagram,off,on,hint,active:false,google:false};
  if(id==='plot'){
    state.googleButton=document.createElement('button');
    state.googleButton.id='googleBackground';
    hint.before(state.googleButton);
    state.googleButton.onclick=()=>{state.google=true;state.active=false;syncMap(id)};
  }
  off.onclick=()=>{state.google=false;state.active=false;syncMap(id)};
  on.onclick=()=>{state.google=false;state.active=true;syncMap(id)};
  return state;
}

async function syncMap(id){
  if(location.protocol==='file:'&&id!=='plot')return;
  if(!mapViews.has(id))mapViews.set(id,createView(id));
  const view=mapViews.get(id);
  const {box,diagram,off,on,hint}=view;
  const data=mapData(id);
  if(!data)view.active=false;
  off.textContent=tr('模式図','Diagram');
  on.hidden=location.protocol==='file:';
  on.disabled=!data;
  on.setAttribute('aria-pressed',view.active);
  off.setAttribute('aria-pressed',!view.active&&!view.google);
  box.hidden=!view.active;
  diagram.style.display=view.active||(view.google&&googleReady)?'none':'';
  if(id==='plot'){
    for(const key of ['plus','minus','reset'])$(key).hidden=view.active||view.google;
    view.googleButton.textContent=tr('Google マップ','Google Maps');
    view.googleButton.setAttribute('aria-pressed',view.google);
    $('googlePreview').hidden=!view.google;
    if(view.google){
      hint.textContent=sample?tr('仮の位置・実経路ではありません','Demo locations · Illustrative paths'):
        tr('計算済み経路を表示','Planned routes');
      if(googleReady)drawGoogleTrips();else prepareGoogleMap();
      return;
    }
    if(on.hidden){hint.textContent='';return}
    if(!view.active){hint.textContent=tr('外部地図は表示範囲を送信します。Google は課金の可能性があります。','External maps share the area. Google may charge for loads.');return}
  }
  hint.textContent=!data?tr('座標または解が不足しています','Missing coordinates or solution'):
    !view.active?tr('地図選択時に表示範囲を OSM に送信','Map tiles reveal the viewed area to OSM'):
    (data.demo?tr('仮の位置・実経路ではありません','Demo locations · Illustrative paths'):
    tr('表示中の範囲を OSM から取得','Tiles provided by OSM'));
  if(!view.active)return;
  const version=view.version=(view.version||0)+1;
  try{await loadLeaflet()}catch{
    hint.textContent=tr('地図を読み込めません。模式図に切り替えてください','Map unavailable. Select Diagram.');
    return;
  }
  if(!view.active||view.version!==version||!box.clientWidth)return;
  if(!view.map){
    view.map=L.map(box,{scrollWheelZoom:false,zoomSnap:0.25,maxZoom:19});
    view.overlay=L.layerGroup().addTo(view.map);
    L.tileLayer(tileURL,{maxZoom:19,keepBuffer:0,
      attribution:'<a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>'
    }).on('tileerror',()=>{
      if(view.active)hint.textContent=tr('背景地図の取得に失敗しました','Some map tiles could not load');
    }).addTo(view.map);
  }
  const {map,overlay}=view;
  map.invalidateSize({pan:false});
  overlay.clearLayers();
  map.fitBounds(data.bounds,{padding:[42,46],maxZoom:16,animate:false});
  for(const {path,c,width,qty} of data.lines){
    L.polyline(path,{color:'white',weight:width+3,interactive:false}).addTo(overlay);
    const line=L.polyline(path,{color:c,weight:width,opacity:.93}).addTo(overlay);
    if(qty)line.bindTooltip(qty,{permanent:true,direction:'center',className:'qty'});
  }
  for(const {at,c,label,kind} of data.pins){
    const marker=kind==='point'?L.circleMarker(at,{radius:7,color:'white',weight:2,fillColor:c,fillOpacity:1}):
      L.marker(at,{icon:L.divIcon({className:'',iconSize:[28,28],
        html:'<span class="marker" style="background:'+c+';height:28px">'+kind+'</span>'})});
    const text=document.createElement('span');
    text.textContent=label;
    marker.addTo(overlay).bindTooltip(text,{direction:'top',offset:[0,-10],permanent:data.pins.length<25});
  }
}
