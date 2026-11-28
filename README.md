# Chronos-Traffic

AI-driven spatio-temporal traffic forecasting (Prophet) and road anomaly detection (CNN) for
Pakistani roads, with a public forecast dashboard and an administrator console.
Final Year Project, Bahria University Karachi Campus.

## Architecture

Chronos-Traffic is split into two independent parts that talk over HTTP:

```
 Browser
    │
    ▼
 Streamlit frontend  (Home.py, pages/, utils/)
    │   every read and write goes through utils/api_client.py
    ▼   HTTP + JSON  (admin requests carry a login token)
 FastAPI backend     (backend/)
    │   the only code that opens the database
    ▼
 SQLite database     (backend/traffic.db)
```

- **Frontend (Streamlit)** draws the pages, charts and maps, and runs the anomaly CNN on uploaded
  footage. It never opens the database and never imports from `backend/`.
- **Backend (FastAPI)** owns all data access: it reads forecasts, history and model metrics, checks
  sign-ins, and stores anomaly alerts. Its interactive API documentation is at `/docs`.
- Because the two parts only share HTTP, they can run on the same PC or on different servers.

### How a request is handled

1. A page asks for data through `utils/api_client.py`, e.g. `fetch_df("/admin/forecasts", direction_id=5)`.
2. `api_client` sends the HTTP request to `API_BASE_URL`, adding the login token for admin requests,
   and caches read-only replies for 5 minutes so reruns and page switches are instant.
3. FastAPI routes the request to the matching function in `backend/routes/`. Admin routes first check
   the token (`backend/security.py`); a missing, fake or expired token gets **401**.
4. The route queries SQLite through `backend/db.py` (read-only connections for reads, a separate
   write connection for alerts) and returns JSON. Long tables are sent as `{"columns", "rows"}`
   and compressed (gzip), and `api_client` turns them back into pandas DataFrames.
5. Errors (backend unreachable, expired session, missing data) come back as clear messages on the
   page instead of crashes; an expired session signs the admin out.

### Security

- Passwords are stored only as hashes (`pwdlib`, Argon2) and checked by `backend/auth.py`.
- `POST /login` returns a signed JWT valid for 12 hours (`backend/security.py`). Set your own
  `SECRET_KEY` environment variable on a server.
- All `/admin/*` and `/anomalies*` endpoints require that token; public endpoints only expose
  datasets, roads and stored forecasts.
- Every value that comes from a request is passed to SQL as a parameter (`?`), never pasted into the
  query text, so inputs can't inject SQL.

## API endpoints

| Method | Endpoint | Access | Used by |
|---|---|---|---|
| GET | `/health` | public | status check |
| GET | `/datasets`, `/locations`, `/directions` | public | Home, dashboards, admin selectors |
| GET | `/forecast-times`, `/forecast-dashboard` | public | Traffic Dashboard |
| POST | `/login` | public | Sign In |
| GET | `/admin/forecasts`, `/admin/busiest-roads` | admin | Admin Dashboard |
| GET | `/admin/traffic-history` | admin | Historical Analysis |
| GET | `/admin/model-metrics`, `/admin/validation`, `/admin/model-comparison` | admin | Model Performance |
| GET | `/anomalies/cameras`, `/anomalies/today`, `/anomalies?day=` | admin | Anomaly page, Admin Dashboard alerts |
| POST | `/anomalies` | admin | save a CNN detection |
| PATCH | `/anomalies/{id}` | admin | Resolve / Dismiss an alert |

## Run on your PC

```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload        # terminal 1: FastAPI on http://127.0.0.1:8000  (docs: /docs)
streamlit run Home.py                    # terminal 2: the web app
```

The frontend finds the backend through `API_BASE_URL` (default `http://127.0.0.1:8000`), set as an
environment variable or in `.streamlit/secrets.toml`.

### Building the database

`backend/traffic.db` and the `Data/` CSV files are not in the repository (too large). To build the
database from the CSVs, run from the project folder, in this order:

```bash
python -m backend.database          # create all tables
python -m backend.import_victoria   # Victoria dataset (Data/Victoria_*.csv)
python -m backend.import_karachi    # Karachi dataset (Data/Karachi_*.csv)
python -m backend.create_admin      # first admin account
python -m backend.setup_cameras     # the four Karachi road cameras
```

## Hosting online

The two parts are hosted separately and talk over HTTPS:

| Part | Host | How |
|---|---|---|
| Backend (FastAPI + database) | Railway | Built from `Dockerfile` (only `backend/` and `backend/requirements.txt`) |
| Frontend (Streamlit + CNN) | Streamlit Community Cloud | Runs `Home.py` with `requirements.txt` |

- **Database on the server:** `traffic.db` is too large for GitHub, so a compressed copy,
  `backend/traffic.db.gz` (made smaller by leaving out three unused indexes), is in the repository.
  The first time the API starts it unpacks it to `DB_PATH`. With a Railway volume mounted at `/data`
  and `DB_PATH=/data/traffic.db`, new anomaly alerts are kept across redeploys.
- **Backend settings (Railway variables):** `SECRET_KEY` (any long random text), `DB_PATH`.
- **Frontend setting (Streamlit secrets):** `API_BASE_URL = "https://<your-api>.up.railway.app"`.
  When it isn't localhost, the anomaly page lists the camera folders in dropdowns instead of opening a
  Windows file window.

## Project structure

```
Chronos-Traffic-Project/
├── Home.py                  landing page: choose a dataset
├── pages/                   Streamlit pages
├── utils/                   frontend helpers (no database access)
├── backend/                 FastAPI app, database schema and data scripts
│   └── routes/              API endpoints, one file per area
├── Models/                  anomaly CNN
├── camera/                  the 4 road cameras: camera001_Karsaz_Rd/, ... (demo images and videos)
├── Assets/styles/           CSS (one file per page + shared files)
├── Assets/icons/            images
├── static/fonts/            Plus Jakarta Sans (served locally, works offline)
├── .streamlit/config.toml   theme, hidden default navigation, static file serving
├── Dockerfile               backend server image (Railway)
└── requirements.txt
```

### Pages (`pages/`)

| File | Who | What it shows |
|---|---|---|
| `Home.py` | public | Dataset picker, system overview |
| `1_Traffic_Dashboard.py` | public | 6-hour forecast panel, 7-day outlook, map |
| `6_Sign_In.py` | public | Administrator sign-in |
| `7_Admin_Dashboard.py` | admin | KPIs, forecast chart, map, live anomaly alerts |
| `2_Historical_Analysis.py` | admin | Recorded traffic: daily pattern, hourly profile, long-term trend, records |
| `3_Model_Performance.py` | admin | Prophet accuracy: MAE, RMSE, R², actual vs predicted, road comparison |
| `4_Road_Anomaly_Detection.py` | admin | Classify camera images / videos with the CNN, anomaly history |
| `5_About.py` | — | About page (to be updated) |

### Frontend helpers (`utils/`)

| Module | Purpose |
|---|---|
| `api_client.py` | The only link to the backend: `fetch` / `fetch_df` (cached), `get`, `post`, `patch`, `login` |
| `anomaly_store.py` | Anomaly alerts through the API: save, today's alerts, history, resolve / dismiss |
| `anomaly_model.py` | Loads the CNN, classifies an image or a video, class colours and labels |
| `config.py` | Paths, `API_BASE_URL`, Karachi time, theme colours, constants |
| `formatting.py` | Number, time and congestion-level formatting |
| `styles.py` | Loads the CSS files |
| `ui.py` | Page setup, header, divider, footer, icons, dropdowns, chart styling, stat cards |
| `forecast_ui.py` | Forecast picker, 6-hour panel, 7-day outlook, map (both dashboards) |
| `admin_ui.py` | Admin page setup, header, dataset/location/direction selectors, KPI cards |
| `admin_nav.py` | Admin access check and sidebar |

### Backend (`backend/`)

| File | Purpose |
|---|---|
| `main.py` | Creates the FastAPI app, adds gzip, plugs in the route files |
| `db.py` | The only place the API opens the database (read-only and write connections) |
| `security.py` | Login tokens (JWT): created at sign-in, checked on every admin request |
| `auth.py` | Password check (hashed passwords) |
| `routes/public.py` | Datasets, roads, directions, forecasts, health check |
| `routes/auth.py` | `POST /login` |
| `routes/admin.py` | Admin Dashboard, Historical Analysis and Model Performance data |
| `routes/anomalies.py` | Cameras, saving detections, alerts, resolve / dismiss |
| `database.py` | Database schema (creates every table and index) |
| `import_victoria.py`, `import_karachi.py` | Load each dataset's CSV files into the database |
| `import_common.py` | Helpers shared by the two import scripts |
| `create_admin.py` | Creates the first administrator account |
| `setup_cameras.py` | Registers the four Karachi road cameras |
| `requirements.txt` | The few packages the backend needs on a server |
| `traffic.db.gz` | Compressed database, unpacked on the server's first start |

### Anomaly detection model (`Models/`)

- `traffic_anomaly_detection.keras`: MobileNetV2 fine-tuned to classify a road scene as
  **accident**, **flooded road** or **normal traffic** (96.1% test accuracy, 96.3% macro F1).
- `class_names.json`: the class order the model was trained with.

The model runs in the frontend (`utils/anomaly_model.py`), loaded once and kept in memory.
Each folder in `camera/` stands for one road camera (`camera001_Karsaz_Rd` = camera 1, Karsaz Rd).
On your PC, **Choose Image / Video** opens that folder in a Windows file window. On the hosted app
(no screen on the server) the page lists the same folders itself: pick a **Camera**, then one of
its **Footage** files; an examiner can also upload their own image, logged under the chosen camera.
Videos are sampled at 4 frames per second. Only the result (camera, class, confidence) is sent to
the backend to be stored as an alert. Normal traffic is not logged, and the same camera and class
within 10 minutes is not saved twice.

### Styles (`Assets/styles/`)

Every page loads `main.css` (theme, fonts, shared components) plus its own file. Admin pages also
load `admin.css` (shared admin components and sidebar), and both dashboards load
`forecast_panels.css`. The top of `main.css` lists which page loads what and what each colour means.
