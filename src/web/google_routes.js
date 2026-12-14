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
    links.className='controls';
    const parts=directions(route.stops);
    parts.forEach(({url,first,last},j)=>{
      const link=document.createElement('a');
      link.href=url.href;
      link.target='_blank';
      link.rel='noopener noreferrer';
      link.textContent=tr('道順','Directions')+' '+(parts.length>1?(j+1)+' / '+parts.length:'');
      link.title=stopName(route.stops[first])+' → '+stopName(route.stops[last]);
      links.append(link);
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
    links.append(save);
    row.append(name,links);
    list.append(row);
  }
  if(!trips.length)list.textContent=tr('選択した車両には配送経路がありません。','No trip for this vehicle.');
  $('googlePreview').hidden=!trips.length;
  if(!$('googleDialog').open)$('googleDialog').showModal();
  if(googleReady&&$('googlePreview').open&&trips.length)drawGoogleTrips();
}

function drawGoogleTrips(){
  const canvas=$('googleCanvas');
  canvas.hidden=false;
  if(!googleMap)googleMap=new google.maps.Map(canvas,{streetViewControl:false,maxZoom:18});
  for(const overlay of overlays)overlay.setMap(null);
  overlays=[];
  const bounds=new google.maps.LatLngBounds();
  for(const {route,i} of visibleTrips()){
    const path=route.road_segments?route.road_segments.flat().map(([lng,lat])=>({lat,lng})):
      route.stops.map(({lat,lon})=>({lat,lng:lon}));
    path.forEach(p=>bounds.extend(p));
    overlays.push(new google.maps.Polyline({map:googleMap,path,strokeColor:color(i),strokeWeight:5,
      icons:[{icon:{path:google.maps.SymbolPath.FORWARD_CLOSED_ARROW,scale:2},offset:'30px',repeat:'95px'}]}));
    route.stops.forEach((stop,j)=>{
      const position={lat:stop.lat,lng:stop.lon};
      bounds.extend(position);
      const depot=j===0||j===route.stops.length-1;
      overlays.push(new google.maps.Marker({map:googleMap,position,title:stopName(stop),
        label:{text:depot?'D':String(j),color:'white'},
        icon:{path:google.maps.SymbolPath.CIRCLE,scale:13,fillColor:depot?'#102640':color(i),
          fillOpacity:1,strokeColor:'white',strokeWeight:2}}));
    });
  }
  googleMap.fitBounds(bounds,45);
  $('googleStatus').textContent=tr('D は拠点、数字は訪問順です。道路形状のない区間は直線です。',
    'D marks depots. Numbers indicate visit order. Legs without road geometry use straight lines.');
}
$('googleRoutes').onclick=showGoogleRoutes;
$('closeGoogle').onclick=()=>$('googleDialog').close();
$('googlePreview').ontoggle=()=>{
  if(googleReady&&$('googlePreview').open&&$('googleDialog').open)drawGoogleTrips();
};
$('googleForm').onsubmit=e=>{
  e.preventDefault();
  const input=e.target.querySelector('input');
  if(!input.value.trim())return;
  const script=document.createElement('script');
  const failure=()=>{
    googleReady=false;
    $('googleCanvas').hidden=true;
    $('googleStatus').textContent=tr('接続できません。キーと参照元の設定を確認し、ページを再読み込みしてください。',
      'Connection failed. Check the key and referrer settings, then reload the page.');
  };
  window.gm_authFailure=failure;
  script.onerror=failure;
  window.initScmMap=()=>{
    googleReady=true;
    if($('googleDialog').open&&$('googlePreview').open)drawGoogleTrips();
  };
  script.src='https://maps.googleapis.com/maps/api/js?loading=async&callback=initScmMap&key='+encodeURIComponent(input.value.trim());
  input.value='';
  e.target.hidden=true;
  $('googleStatus').textContent=tr('読み込み中…','Loading…');
  document.head.append(script);
};
