import math
import requests

# --- AYARLAR ---
OSRM_BASE_URL = "http://localhost:5000"
RENTAL_COST_SMALL = 200  # Küçük araç (500kg)
RENTAL_COST_LARGE = 350  # Büyük araç (1000kg+)
FUEL_COST_PER_KM = 1 

# Kocaeli İlçeleri (Başlangıç)
DISTRICTS = {
    "Basiskele": {"lat": 40.7123, "lng": 29.9326},
    "Cayirova": {"lat": 40.8175, "lng": 29.3739},
    "Darica": {"lat": 40.7739, "lng": 29.4003},
    "Derince": {"lat": 40.7561, "lng": 29.8306},
    "Dilovasi": {"lat": 40.7875, "lng": 29.5461},
    "Gebze": {"lat": 40.8028, "lng": 29.4307},
    "Golcuk": {"lat": 40.7169, "lng": 29.8214},
    "Izmit": {"lat": 40.7654, "lng": 29.9408},
    "Kandira": {"lat": 41.0700, "lng": 30.1506},
    "Karamursel": {"lat": 40.6919, "lng": 29.6167},
    "Kartepe": {"lat": 40.7533, "lng": 30.0211},
    "Korfez": {"lat": 40.7719, "lng": 29.7369},
    "Kocaeli Universitesi": {"lat": 40.8222, "lng": 29.9217}
}

class DistanceManager:
    def __init__(self):
        self.matrix = {}

    def add_station(self, name, lat, lng):
        DISTRICTS[name] = {"lat": lat, "lng": lng}
        if name in self.matrix: del self.matrix[name]

    def get_osrm_distance(self, loc1_name, loc2_name):
        if loc1_name == loc2_name: return 0
        
        if loc1_name in self.matrix and loc2_name in self.matrix[loc1_name]:
            return self.matrix[loc1_name][loc2_name]

        loc1, loc2 = DISTRICTS.get(loc1_name), DISTRICTS.get(loc2_name)
        if not loc1 or not loc2: return 999 # Hata durumunda uzak mesafe

        url = f"{OSRM_BASE_URL}/route/v1/driving/{loc1['lng']},{loc1['lat']};{loc2['lng']},{loc2['lat']}?overview=false"
        
        try:
            resp = requests.get(url, timeout=2)
            if resp.status_code == 200:
                dist_km = resp.json()['routes'][0]['distance'] / 1000
                if loc1_name not in self.matrix: self.matrix[loc1_name] = {}
                self.matrix[loc1_name][loc2_name] = dist_km
                return dist_km
        except: pass
            
        return self.haversine(loc1, loc2) * 1.5

    def haversine(self, loc1, loc2):
        R = 6371
        dlat, dlon = math.radians(loc2['lat'] - loc1['lat']), math.radians(loc2['lng'] - loc1['lng'])
        a = math.sin(dlat/2)**2 + math.cos(math.radians(loc1['lat'])) * math.cos(math.radians(loc2['lat'])) * math.sin(dlon/2)**2
        return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

class Optimizer:
    def __init__(self):
        self.dm = DistanceManager()
        # Sabit Filo
        self.fixed_fleet = [
            {'id': 'Arac-1', 'capacity': 500, 'rental_cost': 0},
            {'id': 'Arac-2', 'capacity': 750, 'rental_cost': 0},
            {'id': 'Arac-3', 'capacity': 1000, 'rental_cost': 0}
        ]

    def get_route_geometry(self, start_name, end_name):
        loc1, loc2 = DISTRICTS.get(start_name), DISTRICTS.get(end_name)
        if not loc1 or not loc2: return None
        url = f"{OSRM_BASE_URL}/route/v1/driving/{loc1['lng']},{loc1['lat']};{loc2['lng']},{loc2['lat']}?overview=full&geometries=geojson"
        try:
            r = requests.get(url, timeout=5)
            if r.status_code == 200:
                d = r.json()['routes'][0]
                return {"geometry": d['geometry'], "distance_km": round(d['distance']/1000, 2)}
        except: return None

    def solve_scenario(self, shipments, unlimited_mode=False, fuel_cost=1, rental_cost_small=200, rental_cost_large=350):
        # 1. Gelen parametreleri değişkenlere alalım
        FUEL_COST_PER_KM = float(fuel_cost)
        RENTAL_COST_SMALL = float(rental_cost_small)
        RENTAL_COST_LARGE = float(rental_cost_large)

        # 2. Kargoları Ağırlığa Göre Sırala
        sorted_shipments = sorted(shipments, key=lambda x: x['weight'], reverse=True)
        
        # 3. Filoyu Hazırla
        fleet = [v.copy() for v in self.fixed_fleet]
        for v in fleet: v.update({'load': [], 'current_weight': 0})
        
        unassigned = []

        # 4. Yükleme Mantığı
        for item in sorted_shipments:
            placed = False
            
            # A) Mevcut Sabit Filoyu Dene
            for vehicle in fleet:
                if vehicle['current_weight'] + item['weight'] <= vehicle['capacity']:
                    vehicle['load'].append(item)
                    vehicle['current_weight'] += item['weight']
                    placed = True
                    break
            
            # B) Sığmadıysa Kiralama Yap (Sınırsız Mod Açıksa)
            if not placed and unlimited_mode:
                item_weight = item['weight']
                
                # Dinamik Araç Seçimi (Fiyatlar parametreden geliyor)
                if item_weight <= 500:
                    cap = 500
                    cost = RENTAL_COST_SMALL 
                    v_type = "Kiralik-Panelvan"
                elif item_weight <= 1000:
                    cap = 1000
                    cost = RENTAL_COST_LARGE
                    v_type = "Kiralik-Kamyon"
                else:
                    # Çok büyük yükler için özel TIR
                    cap = item_weight 
                    cost = RENTAL_COST_LARGE * 1.5
                    v_type = "Kiralik-TIR"

                new_v = {
                    'id': f'{v_type}-{len(fleet)+1}', 
                    'capacity': cap, 
                    'rental_cost': cost, 
                    'load': [item], 
                    'current_weight': item_weight
                }
                fleet.append(new_v)
                placed = True
            
            if not placed: 
                unassigned.append(item)

        # 5. Rota ve Maliyet Hesaplama
        results = []
        total_system_cost = 0

        for v in fleet:
            if not v['load']: continue # Boş araçları atla
            
            destinations = list(set([i['district'] for i in v['load']]))
            route_names, total_km = self.calculate_tsp(destinations)
            
            # Dinamik Yakıt Maliyeti (Parametreden gelen fuel_cost ile çarpılır)
            cost = (total_km * FUEL_COST_PER_KM) + v['rental_cost']
            total_system_cost += cost
            
            full_geometry = []
            for i in range(len(route_names)-1):
                geo = self.get_route_geometry(route_names[i], route_names[i+1])
                if geo: full_geometry.append(geo['geometry'])

            cargo_contents = ", ".join([f"{i['district']} ({i['weight']}kg)" for i in v['load']])

            results.append({
                'vehicle_id': v['id'],
                'capacity': v['capacity'],
                'filled': v['current_weight'],
                'route_path': route_names,
                'total_km': round(total_km, 2),
                'cost': round(cost, 2),
                'occupancy': f"%{round(v['current_weight']/v['capacity']*100)}",
                'segments': full_geometry,
                'contents': cargo_contents
            })

        return {"vehicles": results, "unassigned": unassigned, "total_cost": round(total_system_cost, 2)}
    
    def calculate_tsp(self, destinations):
        """ TSP: Nearest Neighbor + 2-Opt """
        start_node = "Kocaeli Universitesi"
        
        # Eğer gidilecek yer yoksa
        if not destinations: return [start_node, start_node], 0

        current = start_node 
        unvisited = [d for d in destinations if d != start_node]
        
        path = [start_node]
        
        while unvisited:
            nearest = min(unvisited, key=lambda x: self.dm.get_osrm_distance(current, x))
            current = nearest
            path.append(nearest)
            unvisited.remove(nearest)
            
        path.append(start_node)
        optimized_path = self.apply_two_opt(path)
        
        total_dist = 0
        for i in range(len(optimized_path)-1):
            total_dist += self.dm.get_osrm_distance(optimized_path[i], optimized_path[i+1])
            
        return optimized_path, total_dist

    def apply_two_opt(self, path):
        best_path = path[:]
        improved = True
        
        def get_path_dist(p):
            d = 0
            for i in range(len(p)-1):
                d += self.dm.get_osrm_distance(p[i], p[i+1])
            return d
        
        count = 0
        max_iter = 50 
        
        while improved and count < max_iter:
            improved = False
            current_best = get_path_dist(best_path)
            
            for i in range(1, len(best_path) - 2):
                for j in range(i + 1, len(best_path) - 1):
                    if j - i == 1: continue
                    new_path = best_path[:]
                    new_path[i:j] = best_path[j-1:i-1:-1]
                    new_dist = get_path_dist(new_path)
                    
                    if new_dist < current_best:
                        best_path = new_path
                        improved = True
                        break 
                if improved: break
            count += 1
            
        return best_path