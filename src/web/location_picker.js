// Google search results stay in this dialog. Only local road IDs and user text are submitted.
let pickerRequested=false,pickerMap,pickerMarker,pickerSearch='',pickerVersion=0;
function resetPicker(){
  pickerRequested=false;
  pickerSearch='';
  pickerVersion++;
  $('pickerCanvas').hidden=true;
  $('pickerStatus').textContent='';
  $('confirmRoad').hidden=true;
  $('applyPlace').disabled=false;
}
$('addDialog').addEventListener('close',resetPicker);

function roadPosition(key){
  const [lng,lat]=conditions.points[key];
  return {lat,lng};
}

function showRoutingPoint(){
  pickerVersion++;
  $('confirmRoad').hidden=true;
  $('applyPlace').disabled=false;
  if(!pickerRequested||!googleReady||!pickerMap)return;
  const position=roadPosition($('addRoad').value);
  pickerMap.setCenter(position);
  pickerMarker.setPosition(position);
  $('pickerStatus').textContent=tr('地図をクリックして位置を指定してください。','Click the map to choose a position.');
}

function suggestRoad(position){
  const lat=position.lat(),lng=position.lng();
  const radians=Math.PI/180;
  let nearest,minimum=Infinity;
  for(const option of $('addRoad').options){
    const p=roadPosition(option.value);
    const h=Math.sin((p.lat-lat)*radians/2)**2+
      Math.cos(lat*radians)*Math.cos(p.lat*radians)*Math.sin((p.lng-lng)*radians/2)**2;
    const meters=12742000*Math.asin(Math.sqrt(Math.min(1,h)));
    if(meters<minimum){minimum=meters;nearest=option}
  }
  if(!nearest)return;
  pickerVersion++;
  pickerMap.setCenter(position);
  pickerMarker.setPosition(position);
  $('pickerStatus').textContent=tr('指定位置から最寄りの利用可能な道路地点まで ','Nearest available routing point is ')+
    Math.round(minimum).toLocaleString()+tr(' m です。',' m away.');
  const button=$('confirmRoad');
  button.hidden=false;
  button.textContent=tr('この道路地点を使う ','Use road point ')+nearest.text;
  $('applyPlace').disabled=true;
  button.onclick=()=>{
    $('addRoad').value=nearest.value;
    $('addRoad').onchange();
    $('pickerStatus').textContent=tr('道路地点を選択しました。住所欄は手入力です。','Routing point selected. Enter the address manually.');
  };
}

function pickerReady(){
  if(!pickerRequested)return;
  if(!googleReady){
    $('pickerCanvas').hidden=true;
    $('pickerStatus').textContent=googleState==='missing'?
      tr('ブラウザキーが必要です。配送ルートの Google マップでキーを入力するか、サーバーで設定してください。',
        'Configure a browser key on the server or enter it under Delivery routes → Google Maps.'):
      $('googleStatus').textContent;
    return;
  }
  $('pickerCanvas').hidden=false;
  if(!pickerMap){
    const center=roadPosition($('addRoad').value);
    pickerMap=new google.maps.Map($('pickerCanvas'),{center,zoom:14,streetViewControl:false,
      fullscreenControl:false,clickableIcons:false,mapTypeControl:false});
    pickerMarker=new google.maps.Marker({map:pickerMap,position:center});
    pickerMap.addListener('click',event=>{if(event.latLng)suggestRoad(event.latLng)});
  }
  showRoutingPoint();
  if(!pickerSearch)return;
  const address=pickerSearch,version=++pickerVersion;
  pickerSearch='';
  $('pickerStatus').textContent=tr('住所を検索中…','Searching for the address…');
  const failed=()=>{
    if(version===pickerVersion)$('pickerStatus').textContent=tr(
      '検索できません。住所と Geocoding API の設定を確認してください。地図からも選べます。',
      'Check the address and Geocoding API settings, or click the map.');
  };
  try{
    new google.maps.Geocoder().geocode({address},(results,status)=>{
      if(version!==pickerVersion)return;
      if(status!=='OK'||!results?.length){failed();return}
      suggestRoad(results[0].geometry.location);
    });
  }catch{failed()}
}

function requestPicker(search){
  const address=$('placeAddress').value.trim();
  if(search&&!address){
    $('pickerStatus').textContent=tr('検索する住所を入力してください。','Enter an address to search.');
    $('placeAddress').focus();
    return;
  }
  pickerRequested=true;
  pickerSearch=search?address:'';
  if(googleReady)pickerReady();
  else prepareGoogleMap();
}
$('openPicker').onclick=()=>requestPicker(false);
$('searchAddress').onclick=()=>requestPicker(true);
