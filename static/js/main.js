let map;
let layers = [];

function initMap() {
    map = L.map('map').setView([40.7654, 29.9408], 10);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png').addTo(map);

    refreshStations();
}

// İstasyonları Çek ve Haritaya/Selectlere Koy
function refreshStations() {
    fetch('/api/get_stations').then(r=>r.json()).then(stations => {
        // Önce selectleri temizle
        const s1 = document.getElementById('startPoint');
        const s2 = document.getElementById('endPoint');
        if(s1) { s1.innerHTML = ''; s2.innerHTML = ''; }

        for (const [name, loc] of Object.entries(stations)) {
            // Haritaya Pin Ekle
            L.marker([loc.lat, loc.lng]).addTo(map).bindPopup(`<b>${name}</b>`);
            
            // Selectlere Ekle
            if(s1) {
                s1.add(new Option(name, name));
                s2.add(new Option(name, name));
            }
        }
    });
}

// --- İSTASYON EKLEME ---
async function addNewStation() {
    const name = document.getElementById('newStName').value;
    const lat = document.getElementById('newStLat').value;
    const lng = document.getElementById('newStLng').value;

    if(!name || !lat || !lng) { alert("Tüm alanları doldurun!"); return; }

    const res = await fetch('/api/add_station', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({name, lat, lng})
    });
    const json = await res.json();
    
    if(json.status === 'success') {
        alert(json.message);
        refreshStations(); // Haritayı güncelle
    } else {
        alert("Hata: " + json.message);
    }
}

// --- SENARYO YÖNETİMİ ---
async function loadScenario(id) {
    const res = await fetch(`/api/load_scenario/${id}`, {method:'POST'});
    const data = await res.json();
    if(data.status === 'success') {
        alert(`Senaryo ${id} Yüklendi. Şimdi 'Rotayı Hesapla' butonuna basın.`);
        document.getElementById('statsTable').innerHTML = `<tr><td colspan="5">Veri Hazır (${data.data.length} kargo). Hesaplama bekliyor...</td></tr>`;
    }
}

async function calculateRoutes() {
    const unlimited = document.getElementById('unlimitedMode').checked;
    document.getElementById('statsTable').innerHTML = `<tr><td colspan="5">Hesaplanıyor (OSRM)...</td></tr>`;

    const res = await fetch('/api/calculate', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ unlimited: unlimited })
    });
    
    const json = await res.json();
    if(json.error) { alert(json.error); return; }
    
    drawResults(json.data);
}

function drawResults(data) {
    const tbody = document.getElementById('statsTable');
    tbody.innerHTML = '';
    
    // Tabloyu Doldur (YENİ: İçerik Sütunu)
    data.vehicles.forEach(v => {
        const row = `<tr>
            <td><b>${v.vehicle_id}</b></td>
            <td>${v.capacity} kg</td>
            <td>${v.filled} kg (${v.occupancy})</td>
            <td>${v.total_km} km / <b>${v.cost} TL</b></td>
            <td style="font-size:12px;">${v.contents}</td>
        </tr>`;
        tbody.innerHTML += row;
    });
    
    document.getElementById('scenarioInfo').textContent = `Toplam Maliyet: ${data.total_cost} TL`;

    // Haritayı Çiz
    layers.forEach(l => map.removeLayer(l));
    layers = [];
    
    const colors = ['blue', 'red', 'green', 'orange', 'purple', 'black'];
    data.vehicles.forEach((v, i) => {
        const color = colors[i % colors.length];
        v.segments.forEach(geo => {
            const line = L.geoJSON(geo, {style: { color: color, weight: 5, opacity: 0.8 }}).addTo(map);
            layers.push(line);
        });
    });
}

// --- KARŞILAŞTIRMA (ÖZET TABLO) ---
async function compareScenarios() {
    const div = document.getElementById('comparisonArea');
    const tbody = document.querySelector('#compTable tbody');
    div.style.display = 'block';
    tbody.innerHTML = '<tr><td colspan="5">Tüm senaryolar hesaplanıyor...</td></tr>';

    const res = await fetch('/api/compare_scenarios');
    const json = await res.json();
    
    tbody.innerHTML = '';
    json.data.forEach(s => {
        tbody.innerHTML += `<tr>
            <td>Senaryo ${s.id}</td>
            <td>${s.total_cargo}</td>
            <td>${s.total_weight} kg</td>
            <td>${s.vehicle_count}</td>
            <td><b>${s.total_cost} TL</b></td>
        </tr>`;
    });
}

// --- MANUEL TEST ---
async function testRoute() {
    const start = document.getElementById('startPoint').value;
    const end = document.getElementById('endPoint').value;
    const res = await fetch(`/api/get_route_shape?start=${start}&end=${end}`);
    const json = await res.json();
    
    if(json.status === 'success') {
        const line = L.geoJSON(json.data.geometry, {style:{color:'blue'}}).addTo(map);
        layers.push(line);
        map.fitBounds(line.getBounds());
        document.getElementById('routeInfo').textContent = `${json.data.distance_km} km`;
    }
}

function clearMap() {
    layers.forEach(l => map.removeLayer(l));
    layers = [];
    document.getElementById('routeInfo').textContent = '';
}

async function resetPool() {
    if(!confirm("Mevcut kargolar silinecek ve sıfırdan başlanacak. Emin misin?")) return;

    const res = await fetch('/api/reset_pool', {method:'POST'});
    const json = await res.json();
    
    if(json.status === 'success') {
        alert(json.message);
        document.getElementById('statsTable').innerHTML = `<tr><td colspan="5">Havuz boş. Kullanıcı panelinden veri bekleniyor...</td></tr>`;
        // Haritayı da temizle
        clearMap(); 
    } else {
        alert("Hata: " + json.message);
    }
}

async function importRequests() {
    const res = await fetch('/api/import_requests', {method:'POST'});
    const json = await res.json();
    
    if(json.status === 'success') {
        alert(json.message + " Şimdi 'Rotayı Hesapla' butonuna basabilirsin.");
    } else {
        alert("Hata: " + json.message);
    }
}