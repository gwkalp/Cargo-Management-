# Cargo Route Planner

A web app that plans cargo deliveries between districts. Users enter shipments, and the app assigns them to vehicles, plans each vehicle's route on real roads and calculates the total cost (vehicle rental plus fuel). Routes are drawn on a map.

## Features

- **Two roles:** an admin manages stations and plans trips, and users create cargo requests.
- **Vehicle loading:** shipments are sorted by weight and placed with *first-fit decreasing* into the company's own three vehicles (500, 750 and 1000 kg). Shipments that don't fit go into rented small or large vehicles.
- **Two scenarios:** a limited fleet, or unlimited mode where the app rents as many vehicles as it needs.
- **Routing:** each vehicle's stop order is built with a nearest-neighbor heuristic and then improved with **2-opt**. Distances come from the **OSRM** road-routing API, with a haversine estimate as a fallback when OSRM is unreachable.
- **Cost:** rental cost per vehicle size plus fuel cost per km, both editable.
- **Map:** routes and stations on a Leaflet map, using the road geometry returned by OSRM.

## Run

```sh
pip install flask psycopg2-binary requests
python setup_db.py    # create the PostgreSQL tables
python app.py
```

Edit the database connection settings at the top of `app.py` and `setup_db.py`.

## Project structure

| File | What it does |
| --- | --- |
| `app.py` | Flask routes and JSON API |
| `logic.py` | Distances, vehicle loading, TSP + 2-opt routing, cost calculation |
| `setup_db.py` | Tables for stations, cargo requests, cargo and trips |
| `templates/`, `static/` | Admin and user panels, map |

## Stack

Python · Flask · PostgreSQL · OSRM · Leaflet · JavaScript
