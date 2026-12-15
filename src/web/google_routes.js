// Share an endpoint between chunks to preserve stop order on mobile browsers.
function directions(stops){
  const coordinate=s=>s.lat+','+s.lon;
  const parts=[];
  for(let first=0;first<stops.length-1;first+=4){
    const chunk=stops.slice(first,first+5);
    const url=new URL('https://www.google.com/maps/dir/');
    url.search=new URLSearchParams({
      api:'1',travelmode:'driving',origin:coordinate(chunk[0]),destination:coordinate(chunk.at(-1))
    });
    if(chunk.length>2)url.searchParams.set('waypoints',chunk.slice(1,-1).map(coordinate).join('|'));
    parts.push({url,first,last:first+chunk.length-1});
  }
  return parts;
}

let googleMap,overlays=[],googleReady=false;
function visibleTrips(){
  return plans[current].plan.routes.map((route,i)=>({route,i})).filter(({route,i})=>
    (focusIndex<0||i===focusIndex)&&(route.stops.length>2||route.distance_m>0));
}
function visitLabel(route,index){
  const name=stopName(route.stops[index]);
  if(index===0||index===route.stops.length-1)return 'D · '+name;
  const number=english?index+'. ':String(index).replace(/[0-9]/g,n=>String.fromCharCode(0xff10+Number(n)))+'．';
  return number+name;
}

function renderVisitNames(){
  const list=$('visitNames');
  list.replaceChildren();
  for(const {route,i} of visibleTrips()){
    const line=document.createElement('p');
    const vehicle=document.createElement('strong');
    vehicle.textContent=vehicleName(route);
    vehicle.style.color=color(i);
    line.append(vehicle);
    route.stops.slice(1,-1).forEach((stop,index)=>{
      const label=document.createElement('span');
      label.textContent=visitLabel(route,index+1);
      line.append(label);
    });
    list.append(line);
  }
}

// Keep the objective and vehicle in the local fragment, never the key or stop names.
function openTripView(){
  const match=location.hash.match(/^#trip-([01])-(\d+)-(ja|en)$/);
  const route=match&&plans[+match[1]].plan.routes[+match[2]];
  const wasTrip=document.body.classList.contains('tripView');
  document.body.classList.toggle('tripView',!!route);
  if(!route){
    if(wasTrip){
      focusIndex=-1;
      mapViews.get('plot').off.click();
    }
    return false;
  }
  current=+match[1];
  focusIndex=+match[2];
  $('language').href=location.hash.slice(0,-2)+tr('en','ja');
  document.title=vehicleName(route)+' | SCM Console';
  $('tripTitle').textContent=vehicleName(route)+' · '+(route.distance_m/1000).toFixed(2)+' km';
  const list=$('tripStops');
  list.replaceChildren();
  route.stops.forEach((s,index)=>{
    const item=document.createElement('li');
    const time=document.createElement('small');
    const action=index===0?tr('出発','Start'):index===route.stops.length-1?tr('帰着','Return'):tr('到着','Arrival');
    time.textContent=action+' '+clock(index===0?s.end_min:s.arrival_min);
    item.append(visitLabel(route,index),time);
    list.append(item);
  });
  render();
  if(!mapViews.get('plot').google)$('googleBackground').click();
  return true;
}

function showGoogleRoutes(){
  const trips=visibleTrips(),{plan,kml}=plans[current];
  $('googleScope').textContent=$(current?'cost':'time').textContent+(sample?tr(' ・ 合成データ（実走行用ではありません）',' · Demo only, not for navigation'):'');
  $('googleCredit').textContent=plan.road_attribution||'';
  const list=$('googleLinks');
  list.replaceChildren();
  for(const {route,i} of trips){
    const row=document.createElement('div');
    row.className='row googleRow';
    const name=document.createElement('strong');
    name.textContent=vehicleName(route)+' · '+(route.distance_m/1000).toFixed(2)+' km';
    name.style.color=color(i);
    const links=document.createElement('div');
    links.className='tripParts';
    const named=document.createElement('a');
    named.href='#trip-'+current+'-'+i+tr('-ja','-en');
    named.target='_blank';
    named.rel='noopener';
    named.className='namedTrip';
    named.textContent=tr('道順を開く（拠点・配送先名付き） ↗','Open directions with stop names ↗');
    const parts=directions(route.stops);
    parts.forEach(({url,first,last},j)=>{
      const link=document.createElement('a');
      link.href=url.href;
      link.target='_blank';
      link.rel='noopener noreferrer';
      const start=visitLabel(route,first),end=visitLabel(route,last);
      const number=parts.length>1?' '+(j+1)+' / '+parts.length:'';
      link.textContent=tr('Google で再検索','Recalculate in Google Maps')+number+'　'+start+' → '+end+' ↗';
      const part=document.createElement('div');
      part.append(link);
      const via=route.stops.slice(first+1,last).map((_,k)=>visitLabel(route,first+1+k));
      if(via.length){
        const detail=document.createElement('small');
        detail.textContent=tr('経由地　','Via　')+via.join(' → ');
        part.append(detail);
      }
      links.append(part);
    });
    const save=document.createElement('button');
    save.textContent='↓ KML';
    save.onclick=()=>{
      const a=document.createElement('a');
      a.href=URL.createObjectURL(new Blob([kml[i]],{type:'application/vnd.google-earth.kml+xml'}));
      a.download='vehicle-'+route.vehicle_id+'.kml';
      a.click();
      setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    row.append(name,named,save,links);
    list.append(row);
  }
  if(!trips.length)list.textContent=tr('選択した車両には配送経路がありません。','No trip for this vehicle.');
  if(!$('googleDialog').open)$('googleDialog').showModal();
}

function drawGoogleTrips(){
  const canvas=$('googleCanvas');
  const trips=visibleTrips();
  canvas.hidden=false;
  for(const overlay of overlays)overlay.setMap(null);
  overlays=[];
  if(!trips.length){
    const depot=plans[current].plan.routes[focusIndex<0?0:focusIndex].stops[0];
    if(!googleMap)googleMap=new google.maps.Map(canvas,{streetViewControl:false,maxZoom:18});
    googleMap.setCenter({lat:depot.lat,lng:depot.lon});
    googleMap.setZoom(14);
    $('googleStatus').textContent=tr('選択した車両には配送経路がありません。','No trip for this vehicle.');
    return;
  }
  if(!googleMap)googleMap=new google.maps.Map(canvas,{streetViewControl:false,maxZoom:18});
  const bounds=new google.maps.LatLngBounds();
  for(const {route,i} of trips){
    const path=route.road_segments?route.road_segments.flat().map(([lng,lat])=>({lat,lng})):
      route.stops.map(({lat,lon})=>({lat,lng:lon}));
    path.forEach(p=>bounds.extend(p));
    overlays.push(new google.maps.Polyline({map:googleMap,path,strokeColor:color(i),strokeWeight:5,
      icons:[{icon:{path:google.maps.SymbolPath.FORWARD_CLOSED_ARROW,scale:2},offset:'30px',repeat:'95px'}]}));
    route.stops.forEach((stop,j)=>{
      const position={lat:stop.lat,lng:stop.lon};
      bounds.extend(position);
      const depot=j===0||j===route.stops.length-1;
      overlays.push(new google.maps.Marker({map:googleMap,position,title:visitLabel(route,j),
        label:{text:visitLabel(route,j),color:'#102640',
          fontSize:'12px',fontWeight:'600',className:'tripLabel'},
        icon:{path:google.maps.SymbolPath.CIRCLE,scale:7,labelOrigin:new google.maps.Point(0,-3),fillColor:depot?'#102640':color(i),
          fillOpacity:1,strokeColor:'white',strokeWeight:2}}));
    });
  }
  googleMap.fitBounds(bounds,{left:80,right:80,top:55,bottom:40});
  $('googleStatus').textContent=tr('D は拠点、数字は訪問順です。道路形状のない区間は直線です。',
    'D marks depots. Numbers indicate visit order. Legs without road geometry use straight lines.');
}
$('googleRoutes').onclick=showGoogleRoutes;
$('closeGoogle').onclick=()=>$('googleDialog').close();

let googleState='idle';
function googleMessage(){
  const messages={
    loading:tr('Google マップを読み込んでいます…','Loading Google Maps…'),
    missing:tr('自動表示には .env の GOOGLE_MAPS_BROWSER_KEY を設定して再起動してください。下の入力欄からも接続できます。',
      'Set GOOGLE_MAPS_BROWSER_KEY in .env and restart for automatic loading, or enter a browser key below.'),
    auth:tr('Google の認証に失敗しました。Maps JavaScript API、請求設定、許可サイトを確認してください。',
      'Google authentication failed. Check Maps JavaScript API, billing and allowed websites.'),
    error:tr('地図を読み込めません。接続を確認してください。','Map loading failed. Check your connection.')
  };
  $('googleStatus').textContent=messages[googleState]||'';
  if(typeof pickerReady==="function")pickerReady();
  $('googleForm').hidden=googleState!=='missing';
  $('googleNotice').hidden=googleReady;
  $('retryGoogle').hidden=!['auth','error'].includes(googleState);
}
async function prepareGoogleMap(){
  if(googleState!=='idle'){googleMessage();return}
  googleState='loading';
  googleMessage();
  let key='';
  if(location.protocol==='http:'&&location.hostname==='127.0.0.1'){
    try{
      const response=await fetch('/maps-config',{headers:{'X-SCM-Map':'browser'},cache:'no-store'});
      if(response.ok)key=(await response.json()).key;
    }catch{/* Manual key entry remains available. */}
  }
  if((typeof pickerRequested==='undefined'||!pickerRequested)&&($('googlePreview').hidden||$('vrpView').hidden)){googleState='idle';return}
  if(key)loadGoogleMap(key);
  else{googleState='missing';googleMessage()}
}
function loadGoogleMap(key){
  googleState='loading';
  googleMessage();
  const script=document.createElement('script');
  const timer=setTimeout(()=>failure('error'),20000);
  function failure(reason){
    clearTimeout(timer);
    googleReady=false;
    googleState=reason;
    $('googleCanvas').hidden=true;
    if(!$('googlePreview').hidden)$('plot').style.display='';
    googleMessage();
  }
  window.gm_authFailure=()=>failure('auth');
  script.onerror=()=>failure('error');
  window.initScmMap=()=>{
    clearTimeout(timer);
    if(googleState!=='loading')return;
    googleState='ready';
    googleReady=true;
    googleMessage();
    if(!$('googlePreview').hidden&&!$('vrpView').hidden)syncMap('plot');
  };
  script.src='https://maps.googleapis.com/maps/api/js?loading=async&callback=initScmMap&key='+encodeURIComponent(key);
  document.head.append(script);
}
$('retryGoogle').onclick=()=>location.reload();
$('googleForm').onsubmit=e=>{
  e.preventDefault();
  const input=e.target.querySelector('input');
  const key=input.value.trim();
  input.value='';
  if(key)loadGoogleMap(key);
};
