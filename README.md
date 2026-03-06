# 🅿 Parkify — Smart Parking Management System

A full-stack smart parking web application built with Flask + SQLAlchemy, 
featuring a complete UI for user & admin management, wallet system, parking slots, and auto-billing.

---

## 🚀 Quick Start (Local)

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
python app.py
```

Open: http://localhost:5000

---

## 🔐 Default Credentials

| Role  | Email                  | Password  |
|-------|------------------------|-----------|
| Admin | admin@parkify.com      | admin123  |
| Admin | admin@smartpark.com    | admin123  |

Register new users at `/register`.  
Use admin key `parkify@admin` when registering as admin.

---

## 🌐 Deploy on Render (Free)

### Option A: One-Click with render.yaml

1. Push this project to GitHub
2. Go to [render.com](https://render.com) → **New → Blueprint**
3. Connect your repo → Render reads `render.yaml` automatically
4. Click **Apply** — done!

Your app will be live at: `https://parkify.onrender.com`

### Option B: Manual Web Service

1. Go to [render.com](https://render.com) → **New → Web Service**
2. Connect your GitHub repo
3. Set these values:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`
4. Add Environment Variables:
   ```
   FLASK_ENV=production
   SECRET_KEY=<any-long-random-string>
   ADMIN_ACCESS_KEY=parkify@admin
   ```
5. Click **Deploy Web Service**

> ⚠️ **SQLite Note:** Render's free tier filesystem resets on redeploy.
> For persistent data, add a PostgreSQL database on Render and set `DATABASE_URL`.

### With PostgreSQL (Recommended for Production)

1. Render → **New → PostgreSQL** → create DB → copy **Internal Database URL**
2. In your Web Service → Environment → add:
   ```
   DATABASE_URL=<your-postgres-internal-url>
   ```
3. That's it! SQLAlchemy auto-migrates on startup.

---

## 📁 Project Structure

```
parkify/
├── app.py              # Flask app, all routes, API endpoints
├── models.py           # SQLAlchemy database models
├── config.py           # Configuration (dev/prod)
├── requirements.txt    # Python dependencies
├── Procfile            # Gunicorn start command for Render
├── render.yaml         # One-click Render deployment config
│
├── static/
│   ├── css/            # landing.css, auth.css, dashboard.css, admin.css
│   ├── js/             # common.js, auth.js, user.js, admin.js,
│   │                   # wallet.js, parking.js, reports.js
│   │                   # backend_bridge.js  ← connects frontend to backend
│   └── images/
│
├── templates/
│   ├── index.html      # Landing page
│   ├── login.html      # Login page
│   ├── register.html   # Register page
│   ├── user/
│   │   ├── user-dashboard.html
│   │   ├── vehicles.html
│   │   ├── wallet.html
│   │   ├── parking-slots.html
│   │   ├── history.html
│   │   └── settings.html
│   └── admin/
│       ├── admin-dashboard.html
│       ├── admin-users.html
│       ├── admin-vehicles.html
│       ├── admin-parking.html
│       ├── admin-wallet.html
│       ├── admin-reports.html
│       └── admin-settings.html
│
└── database.db         # SQLite DB (auto-created on first run)
```

---

## 🛠️ How It Works

The original frontend used **localStorage** for all data storage. 

`backend_bridge.js` is a thin compatibility layer that:
- Intercepts all `localStorage` / `sessionStorage` reads & writes
- Routes them to the real Flask REST API
- Patches key functions (`saveVehicle`, `checkoutSession`, `logout`, etc.)
- Keeps the original UI 100% intact with zero design changes

### API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/login` | Login → JSON |
| POST | `/register` | Register → JSON |
| GET | `/logout` | Logout & redirect |
| GET | `/api/session` | Current user info |
| GET/POST | `/api/vehicles` | List / add vehicles |
| PUT/DELETE | `/api/vehicles/<id>` | Update / delete vehicle |
| GET | `/api/wallet` | Wallet balance |
| POST | `/api/wallet/topup` | Add funds |
| GET | `/api/transactions` | Transaction history |
| GET | `/api/slots` | All parking slots |
| POST | `/api/parking/book` | Book a slot (entry) |
| POST | `/api/parking/checkout` | Checkout (exit) |
| GET | `/api/parking/history` | Parking records |
| GET | `/api/admin/dashboard` | Admin stats |
| GET | `/api/admin/users` | All users |
| POST | `/api/admin/users/<id>/toggle` | Activate/deactivate |
| POST | `/api/parking/entry` | RFID/plate entry (admin) |
| POST | `/api/parking/exit` | RFID/plate exit (admin) |

---

## 💰 Pricing Rates

| Vehicle | Rate |
|---------|------|
| Car     | ₹30/hr |
| Bike    | ₹15/hr |
| SUV     | ₹50/hr |

Rates configurable via environment variables: `RATE_CAR`, `RATE_BIKE`, `RATE_SUV`

---

## 🏗️ Tech Stack

- **Backend:** Python 3.11, Flask 3.0, Flask-Login, Flask-SQLAlchemy
- **Database:** SQLite (dev) / PostgreSQL (prod)
- **Frontend:** Pure HTML/CSS/JS (no React/Vue) — original Parkify UI
- **Deployment:** Gunicorn on Render.com
