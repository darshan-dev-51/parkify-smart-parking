import os
import json
import math
import random
import string
from datetime import datetime, timezone
from functools import wraps

from flask import (Flask, render_template, request, redirect, url_for,
                   session, jsonify, flash)
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_sqlalchemy import SQLAlchemy

from config import config
from models import db, User, Wallet, Vehicle, ParkingSlot, ParkingRecord, Transaction

# ─────────────────────────────────────────────────────────────
#  APP FACTORY
# ─────────────────────────────────────────────────────────────
def create_app(env=None):
    app = Flask(__name__)
    env = env or os.environ.get('FLASK_ENV', 'production')
    app.config.from_object(config.get(env, config['default']))

    db.init_app(app)

    login_manager = LoginManager(app)
    login_manager.login_view = 'login'

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    with app.app_context():
        db.create_all()
        _seed_data(app)

    # Register all routes
    _register_routes(app)
    return app


# ─────────────────────────────────────────────────────────────
#  SEED DATA
# ─────────────────────────────────────────────────────────────
def _seed_data(app):
    """Create default admin + parking slots if DB is empty."""
    from config import Config

    # Default admin
    if not User.query.filter_by(email=app.config['DEFAULT_ADMIN_EMAIL']).first():
        admin = User(
            name=app.config['DEFAULT_ADMIN_NAME'],
            email=app.config['DEFAULT_ADMIN_EMAIL'],
            phone='+91-9000000001',
            role='admin',
            status='active',
        )
        admin.set_password(app.config['DEFAULT_ADMIN_PASSWORD'])
        db.session.add(admin)
        wallet = Wallet(user=admin, balance=0)
        db.session.add(wallet)
        db.session.commit()
        print(f"[Parkify] Default admin created: {app.config['DEFAULT_ADMIN_EMAIL']}")

    # Also keep the legacy demo admin that shows in the login hint
    if not User.query.filter_by(email='admin@smartpark.com').first():
        demo_admin = User(
            name='System Admin', email='admin@smartpark.com',
            phone='+91-9000000002', role='admin', status='active',
        )
        demo_admin.set_password('admin123')
        db.session.add(demo_admin)
        db.session.add(Wallet(user=demo_admin, balance=0))
        db.session.commit()

    # Demo users (match login.html hint credentials)
    demo_users_data = [
        dict(name='Aryan Mehta',  email='aryan@demo.com',  phone='+91-9812345678', password='demo123', wallet=350.0),
        dict(name='Priya Sharma', email='priya@demo.com',  phone='+91-9923456789', password='demo123', wallet=120.0),
        dict(name='Sneha Patel',  email='sneha@demo.com',  phone='+91-9145678901', password='demo123', wallet=500.0),
    ]
    for ud in demo_users_data:
        if not User.query.filter_by(email=ud['email']).first():
            u = User(name=ud['name'], email=ud['email'], phone=ud['phone'], role='user', status='active')
            u.set_password(ud['password'])
            db.session.add(u)
            db.session.flush()
            db.session.add(Wallet(user_id=u.id, balance=ud['wallet']))
    db.session.commit()

    # Demo vehicles for Aryan
    aryan = User.query.filter_by(email='aryan@demo.com').first()
    if aryan and Vehicle.query.filter_by(user_id=aryan.id).count() == 0:
        db.session.add_all([
            Vehicle(user_id=aryan.id, plate_number='MH-12-AB-1234', rfid_tag='RFID-A1B2C3',
                    vehicle_type='car',  make='Honda',  model='City',  color='White', status='active'),
            Vehicle(user_id=aryan.id, plate_number='MH-12-CD-5678', rfid_tag='RFID-D4E5F6',
                    vehicle_type='bike', make='Yamaha', model='FZ-S',  color='Black', status='active'),
        ])
        db.session.commit()
        print("[Parkify] Demo vehicles seeded for Aryan Mehta")

    # Parking slots — only 20 camera-monitored slots: A01–A10 and B01–B10 (all car type)
    if ParkingSlot.query.count() == 0:
        slots = []
        for zone, lane_num in [('A', 1), ('B', 2)]:
            for i in range(1, 11):
                num = str(i).zfill(2)
                slots.append(ParkingSlot(
                    slot_code=f'{zone}{num}',
                    zone=zone,
                    lane=lane_num,
                    slot_type='car',
                    status='available'
                ))
        db.session.add_all(slots)
        db.session.commit()
        print(f"[Parkify] {len(slots)} parking slots seeded (A01–A10, B01–B10).")
    else:
        # Remove any Zone C slots that may have been seeded previously
        removed = ParkingSlot.query.filter_by(zone='C').filter(
            ~ParkingSlot.parking_records.any()
        ).all()
        if removed:
            for s in removed:
                db.session.delete(s)
            db.session.commit()
            print(f"[Parkify] Removed {len(removed)} legacy Zone C slot(s).")
        # Fix any existing slots with wrong type (bike/suv → car)
        wrong_type = ParkingSlot.query.filter(
            ParkingSlot.zone.in_(['A', 'B']),
            ParkingSlot.slot_type != 'car'
        ).all()
        if wrong_type:
            for s in wrong_type:
                s.slot_type = 'car'
            db.session.commit()
            print(f"[Parkify] Fixed {len(wrong_type)} slot(s) to car type.")


# ─────────────────────────────────────────────────────────────
#  DECORATORS
# ─────────────────────────────────────────────────────────────
def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role != role:
                if current_user.role == 'admin':
                    return redirect(url_for('admin_dashboard'))
                return redirect(url_for('user_dashboard'))
            return f(*args, **kwargs)
        return decorated
    return decorator


# ─────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────
def calc_rate(vehicle_type, app_cfg):
    rates = {
        'car':  app_cfg.get('RATE_CAR',  30),
        'bike': app_cfg.get('RATE_BIKE', 15),
        'suv':  app_cfg.get('RATE_SUV',  50),
    }
    return rates.get(vehicle_type, 30)


def _gen_rfid():
    return 'RFID-' + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))


# ─────────────────────────────────────────────────────────────
#  ROUTES
# ─────────────────────────────────────────────────────────────
def _register_routes(app):

    # ── LANDING ──────────────────────────────────────────────
    @app.route('/')
    def index():
        return render_template('index.html')

    # ── AUTH ─────────────────────────────────────────────────
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('admin_dashboard') if current_user.role == 'admin' else url_for('user_dashboard'))

        if request.method == 'POST':
            data  = request.get_json(silent=True) or {}
            email = data.get('email') or request.form.get('email', '').strip()
            pwd   = data.get('password') or request.form.get('password', '')

            user = User.query.filter_by(email=email).first()
            if not user or not user.check_password(pwd):
                return jsonify({'success': False, 'message': 'Invalid email or password'}), 401
            if user.status == 'inactive':
                return jsonify({'success': False, 'message': 'Account deactivated. Contact admin.'}), 403

            login_user(user, remember=True)
            redirect_url = url_for('admin_dashboard') if user.role == 'admin' else url_for('user_dashboard')
            return jsonify({
                'success': True,
                'message': f'Welcome back, {user.name}!',
                'redirect': redirect_url,
                'user': {
                    'id': user.id, 'name': user.name, 'email': user.email,
                    'role': user.role, 'avatar': user.avatar,
                }
            })

        return render_template('login.html')

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('admin_dashboard') if current_user.role == 'admin' else url_for('user_dashboard'))

        if request.method == 'POST':
            data     = request.get_json(silent=True) or {}
            name     = (data.get('name')     or request.form.get('name',     '')).strip()
            email    = (data.get('email')    or request.form.get('email',    '')).strip()
            phone    = (data.get('phone')    or request.form.get('phone',    '')).strip()
            password = (data.get('password') or request.form.get('password', ''))
            role     = (data.get('role')     or request.form.get('role',     'user')).strip()
            admin_key= (data.get('admin_key')or request.form.get('admin_key',''))

            if not all([name, email, password]):
                return jsonify({'success': False, 'message': 'All fields are required'}), 400
            if len(password) < 6:
                return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400
            if User.query.filter_by(email=email).first():
                return jsonify({'success': False, 'message': 'Email already registered'}), 400

            if role == 'admin':
                if not admin_key:
                    return jsonify({'success': False, 'message': 'Admin access key required'}), 403
                if admin_key != app.config['ADMIN_ACCESS_KEY']:
                    return jsonify({'success': False, 'message': 'Invalid admin access key'}), 403

            user = User(name=name, email=email, phone=phone, role=role, status='active')
            user.set_password(password)
            db.session.add(user)
            db.session.flush()   # get user.id before commit

            wallet = Wallet(user_id=user.id, balance=0.0)
            db.session.add(wallet)
            db.session.commit()

            login_user(user, remember=True)
            redirect_url = url_for('admin_dashboard') if role == 'admin' else url_for('user_dashboard')
            return jsonify({
                'success': True,
                'message': f'Account created! Welcome to Parkify, {name}!',
                'redirect': redirect_url,
            })

        return render_template('register.html')

    @app.route('/logout')
    @login_required
    def logout():
        logout_user()
        return redirect(url_for('login'))

    # ── USER PAGES ───────────────────────────────────────────
    @app.route('/user-dashboard')
    @login_required
    @role_required('user')
    def user_dashboard():
        return render_template('user/user-dashboard.html')

    @app.route('/user/vehicles')
    @login_required
    @role_required('user')
    def user_vehicles():
        return render_template('user/vehicles.html')

    @app.route('/user/wallet')
    @login_required
    @role_required('user')
    def user_wallet():
        return render_template('user/wallet.html')

    @app.route('/user/history')
    @login_required
    @role_required('user')
    def user_history():
        return render_template('user/history.html')

    @app.route('/user/settings')
    @login_required
    @role_required('user')
    def user_settings():
        return render_template('user/settings.html')

    # ── ADMIN PAGES ──────────────────────────────────────────
    @app.route('/admin-dashboard')
    @login_required
    @role_required('admin')
    def admin_dashboard():
        return render_template('admin/admin-dashboard.html')

    @app.route('/admin/users')
    @login_required
    @role_required('admin')
    def admin_users():
        return render_template('admin/admin-users.html')

    @app.route('/admin/vehicles')
    @login_required
    @role_required('admin')
    def admin_vehicles_page():
        return render_template('admin/admin-vehicles.html')

    @app.route('/admin/parking')
    @login_required
    @role_required('admin')
    def admin_parking():
        return render_template('admin/admin-parking.html')

    @app.route('/admin/wallet')
    @login_required
    @role_required('admin')
    def admin_wallet():
        return render_template('admin/admin-wallet.html')

    @app.route('/admin/reports')
    @login_required
    @role_required('admin')
    def admin_reports():
        return render_template('admin/admin-reports.html')

    @app.route('/admin/settings')
    @login_required
    @role_required('admin')
    def admin_settings():
        return render_template('admin/admin-settings.html')

    # ─────────────────────────────────────────────────────────
    #  API — SESSION / PROFILE
    # ─────────────────────────────────────────────────────────
    @app.route('/api/session')
    @login_required
    def api_session():
        """Return current user session data (called by JS common.js)."""
        return jsonify({
            'id':     current_user.id,
            'name':   current_user.name,
            'email':  current_user.email,
            'role':   current_user.role,
            'phone':  current_user.phone or '',
            'avatar': current_user.avatar,
            'wallet': current_user.wallet.balance if current_user.wallet else 0,
        })

    # ─────────────────────────────────────────────────────────
    #  API — DASHBOARD DATA
    # ─────────────────────────────────────────────────────────
    @app.route('/api/user/dashboard')
    @login_required
    @role_required('user')
    def api_user_dashboard():
        uid = current_user.id
        vehicles = Vehicle.query.filter_by(user_id=uid).all()
        balance  = current_user.wallet.balance if current_user.wallet else 0
        avail    = ParkingSlot.query.filter_by(status='available').count()
        completed= ParkingRecord.query.join(Vehicle).filter(
            Vehicle.user_id == uid, ParkingRecord.status == 'completed').count()

        # Active session
        active_record = (
            ParkingRecord.query.join(Vehicle)
            .filter(Vehicle.user_id == uid, ParkingRecord.status == 'active')
            .first()
        )
        active = None
        if active_record:
            elapsed = (datetime.utcnow() - active_record.entry_time).total_seconds() / 3600
            rate    = calc_rate(active_record.vehicle.vehicle_type, app.config)
            active  = {
                **active_record.to_dict(),
                'elapsed_hours': round(elapsed, 3),
                'est_charge':    round(elapsed * rate),
                'rate':          rate,
            }

        # Recent history (5 latest completed)
        recent = (
            ParkingRecord.query.join(Vehicle)
            .filter(Vehicle.user_id == uid, ParkingRecord.status == 'completed')
            .order_by(ParkingRecord.exit_time.desc())
            .limit(5).all()
        )

        # Wallet sparkline (last 7 transactions)
        txs = (Transaction.query
               .filter_by(user_id=uid)
               .order_by(Transaction.timestamp.desc())
               .limit(7).all())
        txs.reverse()

        return jsonify({
            'wallet':       balance,
            'vehicles':     len(vehicles),
            'available_slots': avail,
            'total_sessions':  completed,
            'active_session':  active,
            'recent_history':  [r.to_dict() for r in recent],
            'wallet_trend':    [t.to_dict() for t in txs],
        })

    @app.route('/api/admin/dashboard')
    @login_required
    @role_required('admin')
    def api_admin_dashboard():
        users    = User.query.filter_by(role='user').count()
        vehicles = Vehicle.query.count()
        slots    = ParkingSlot.query.all()
        occupied = sum(1 for s in slots if s.status == 'occupied')
        revenue  = db.session.query(db.func.sum(Transaction.amount)).filter_by(tx_type='debit').scalar() or 0

        # Recent activity
        recent_records = (
            ParkingRecord.query.order_by(ParkingRecord.entry_time.desc()).limit(6).all()
        )
        activity = []
        for r in recent_records:
            u = r.vehicle.user if r.vehicle else None
            activity.append({
                'user_name':  u.name if u else 'Unknown',
                'user_avatar':u.avatar if u else '?',
                'plate':      r.vehicle.plate_number if r.vehicle else '—',
                'slot_code':  r.slot.slot_code if r.slot else '—',
                'status':     r.status,
                'time':       r.entry_time.isoformat() if r.entry_time else None,
                'exit_time':  r.exit_time.isoformat() if r.exit_time else None,
            })

        # Revenue last 7 days
        from sqlalchemy import func, cast, Date
        revenue_by_day = []
        for i in range(6, -1, -1):
            from datetime import timedelta
            day = datetime.utcnow().date() - timedelta(days=i)
            amt = db.session.query(func.sum(Transaction.amount)).filter(
                Transaction.tx_type == 'debit',
                func.date(Transaction.timestamp) == day
            ).scalar() or 0
            revenue_by_day.append({'date': str(day), 'amount': amt})

        slot_preview = [{'code': s.slot_code, 'status': s.status} for s in slots[:20]]

        return jsonify({
            'total_users':    users,
            'total_vehicles': vehicles,
            'occupied':       occupied,
            'total_slots':    len(slots),
            'revenue':        revenue,
            'occupancy_pct':  round((occupied / len(slots) * 100) if slots else 0),
            'recent_activity':activity,
            'revenue_chart':  revenue_by_day,
            'slot_preview':   slot_preview,
        })

    # ─────────────────────────────────────────────────────────
    #  API — VEHICLES
    # ─────────────────────────────────────────────────────────
    @app.route('/api/vehicles', methods=['GET'])
    @login_required
    def api_get_vehicles():
        if current_user.role == 'admin':
            vehicles = Vehicle.query.all()
        else:
            vehicles = Vehicle.query.filter_by(user_id=current_user.id).all()
        return jsonify([v.to_dict() for v in vehicles])

    @app.route('/api/vehicles', methods=['POST'])
    @login_required
    @role_required('user')
    def api_add_vehicle():
        data  = request.get_json() or {}
        plate = (data.get('plate') or '').strip().upper()
        make  = (data.get('make')  or '').strip()
        model = (data.get('model') or '').strip()
        vtype = (data.get('type')  or 'car').strip()
        color = (data.get('color') or '').strip()
        rfid  = (data.get('rfid')  or _gen_rfid()).strip()

        if not plate:
            return jsonify({'success': False, 'message': 'Plate number required'}), 400
        if Vehicle.query.filter_by(plate_number=plate).first():
            return jsonify({'success': False, 'message': 'Vehicle with this plate already exists'}), 400

        v = Vehicle(
            user_id=current_user.id,
            plate_number=plate, rfid_tag=rfid,
            vehicle_type=vtype, make=make, model=model, color=color,
        )
        db.session.add(v)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Vehicle added!', 'vehicle': v.to_dict()})

    @app.route('/api/vehicles/<int:vid>', methods=['PUT'])
    @login_required
    def api_update_vehicle(vid):
        v = Vehicle.query.get_or_404(vid)
        if current_user.role != 'admin' and v.user_id != current_user.id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        data = request.get_json() or {}
        v.plate_number = (data.get('plate') or v.plate_number).strip().upper()
        v.make         = data.get('make',  v.make)
        v.model        = data.get('model', v.model)
        v.vehicle_type = data.get('type',  v.vehicle_type)
        v.color        = data.get('color', v.color)
        v.rfid_tag     = data.get('rfid',  v.rfid_tag)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Vehicle updated!', 'vehicle': v.to_dict()})

    @app.route('/api/vehicles/<int:vid>', methods=['DELETE'])
    @login_required
    def api_delete_vehicle(vid):
        v = Vehicle.query.get_or_404(vid)
        if current_user.role != 'admin' and v.user_id != current_user.id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        db.session.delete(v)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Vehicle removed.'})

    # ─────────────────────────────────────────────────────────
    #  API — WALLET / TRANSACTIONS
    # ─────────────────────────────────────────────────────────
    @app.route('/api/wallet')
    @login_required
    def api_wallet():
        wallet = current_user.wallet
        return jsonify({'balance': wallet.balance if wallet else 0})

    @app.route('/api/wallet/topup', methods=['POST'])
    @login_required
    @role_required('user')
    def api_topup():
        data   = request.get_json() or {}
        amount = float(data.get('amount', 0))
        method = data.get('method', 'UPI')
        if amount < 10:
            return jsonify({'success': False, 'message': 'Minimum top-up is ₹10'}), 400

        wallet = current_user.wallet
        if not wallet:
            wallet = Wallet(user_id=current_user.id, balance=0)
            db.session.add(wallet)
        wallet.balance += amount

        tx = Transaction(
            user_id=current_user.id, amount=amount, tx_type='credit',
            method=method, description='Wallet Top-up', balance=wallet.balance
        )
        db.session.add(tx)
        db.session.commit()
        return jsonify({'success': True, 'message': f'₹{amount:.0f} added to wallet!', 'balance': wallet.balance})

    @app.route('/api/transactions')
    @login_required
    def api_transactions():
        if current_user.role == 'admin':
            txs = Transaction.query.order_by(Transaction.timestamp.desc()).all()
        else:
            txs = Transaction.query.filter_by(user_id=current_user.id)\
                                   .order_by(Transaction.timestamp.desc()).all()
        return jsonify([t.to_dict() for t in txs])

    # ─────────────────────────────────────────────────────────
    #  API — PARKING SLOTS
    # ─────────────────────────────────────────────────────────
    @app.route('/api/slots')
    @login_required
    def api_slots():
        zone  = request.args.get('zone',  'all')
        stype = request.args.get('type',  'all')
        query = ParkingSlot.query
        if zone  != 'all': query = query.filter_by(zone=zone)
        if stype != 'all': query = query.filter_by(slot_type=stype)
        slots = query.all()
        return jsonify([s.to_dict() for s in slots])

    @app.route('/api/slots', methods=['POST'])
    @login_required
    @role_required('admin')
    def api_add_slot():
        data      = request.get_json() or {}
        slot_code = (data.get('slot_code') or '').strip().upper()
        zone      = (data.get('zone') or 'A').strip().upper()
        slot_type = (data.get('type') or 'car').strip()
        if not slot_code:
            return jsonify({'success': False, 'message': 'Slot code required'}), 400
        if ParkingSlot.query.filter_by(slot_code=slot_code).first():
            return jsonify({'success': False, 'message': 'Slot code already exists'}), 400
        s = ParkingSlot(slot_code=slot_code, zone=zone, slot_type=slot_type, status='available')
        db.session.add(s)
        db.session.commit()
        return jsonify({'success': True, 'slot': s.to_dict()})

    @app.route('/api/slots/<int:sid>', methods=['PUT'])
    @login_required
    @role_required('admin')
    def api_update_slot(sid):
        s    = ParkingSlot.query.get_or_404(sid)
        data = request.get_json() or {}
        s.slot_type = data.get('type',   s.slot_type)
        s.status    = data.get('status', s.status)
        s.zone      = data.get('zone',   s.zone)
        db.session.commit()
        return jsonify({'success': True, 'slot': s.to_dict()})

    @app.route('/api/slots/<int:sid>', methods=['DELETE'])
    @login_required
    @role_required('admin')
    def api_delete_slot(sid):
        s = ParkingSlot.query.get_or_404(sid)
        if s.status == 'occupied':
            return jsonify({'success': False, 'message': 'Cannot delete an occupied slot'}), 400
        db.session.delete(s)
        db.session.commit()
        return jsonify({'success': True})

    # ─────────────────────────────────────────────────────────
    #  API — PARKING ENTRY / EXIT
    # ─────────────────────────────────────────────────────────
    @app.route('/api/parking/book', methods=['POST'])
    @login_required
    @role_required('user')
    def api_book_slot():
        """User books a slot (entry)."""
        data       = request.get_json() or {}
        slot_code  = (data.get('slot_id') or '').strip()  # frontend sends slot_id = slot_code
        vehicle_id = int(data.get('vehicle_id', 0))

        # Check no active session
        active = (ParkingRecord.query.join(Vehicle)
                  .filter(Vehicle.user_id == current_user.id, ParkingRecord.status == 'active')
                  .first())
        if active:
            return jsonify({'success': False, 'message': 'You already have an active session!'}), 400

        # Get vehicle
        vehicle = Vehicle.query.get(vehicle_id)
        if not vehicle or vehicle.user_id != current_user.id:
            return jsonify({'success': False, 'message': 'Invalid vehicle'}), 400

        # Get slot
        slot = ParkingSlot.query.filter_by(slot_code=slot_code, status='available').first()
        if not slot:
            return jsonify({'success': False, 'message': 'Slot not available'}), 400

        # Check wallet has minimum balance
        wallet  = current_user.wallet
        min_bal = calc_rate(vehicle.vehicle_type, app.config)  # at least 1 hr worth
        if (wallet.balance if wallet else 0) < min_bal:
            return jsonify({'success': False, 'message': f'Insufficient wallet balance. Minimum ₹{min_bal} required.'}), 400

        # Create record
        record = ParkingRecord(vehicle_id=vehicle.id, slot_id=slot.id, status='active')
        db.session.add(record)
        slot.status = 'occupied'
        db.session.commit()

        return jsonify({'success': True, 'message': f'Slot {slot_code} booked! Session started.', 'record': record.to_dict()})

    @app.route('/api/parking/checkout', methods=['POST'])
    @login_required
    @role_required('user')
    def api_checkout():
        """User checks out (exit)."""
        data      = request.get_json() or {}
        record_id = int(data.get('session_id', 0))

        record = ParkingRecord.query.get(record_id)
        if not record or record.status != 'active':
            return jsonify({'success': False, 'message': 'No active session found'}), 400
        if record.vehicle.user_id != current_user.id:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403

        exit_time = datetime.utcnow()
        duration  = (exit_time - record.entry_time).total_seconds() / 3600
        rate      = calc_rate(record.vehicle.vehicle_type, app.config)
        charge    = max(1, round(duration * rate))  # minimum ₹1

        wallet = current_user.wallet
        if not wallet or wallet.balance < charge:
            # Deduct whatever is there
            charge = min(charge, wallet.balance if wallet else 0)

        record.exit_time = exit_time
        record.duration  = round(duration, 3)
        record.amount    = charge
        record.status    = 'completed'

        # Free slot
        record.slot.status = 'available'

        # Deduct wallet
        if wallet:
            wallet.balance = max(0, wallet.balance - charge)
            new_balance = wallet.balance
        else:
            new_balance = 0

        # Transaction
        tx = Transaction(
            user_id=current_user.id, amount=charge, tx_type='debit',
            method='Wallet', description=f'Parking {record.slot.slot_code}',
            balance=new_balance
        )
        db.session.add(tx)
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Checkout successful! Charged: ₹{charge}',
            'charge':  charge,
            'duration': round(duration, 2),
            'record':  record.to_dict(),
        })

    # RFID / plate entry (admin-side or kiosk)
    @app.route('/api/parking/entry', methods=['POST'])
    @login_required
    @role_required('admin')
    def api_admin_entry():
        data  = request.get_json() or {}
        ident = (data.get('rfid') or data.get('plate') or '').strip()
        if not ident:
            return jsonify({'success': False, 'message': 'RFID or plate required'}), 400

        vehicle = Vehicle.query.filter(
            (Vehicle.rfid_tag == ident) | (Vehicle.plate_number == ident.upper())
        ).first()
        if not vehicle:
            return jsonify({'success': False, 'message': 'Vehicle not found'}), 404

        # Check no active session
        active = ParkingRecord.query.filter_by(vehicle_id=vehicle.id, status='active').first()
        if active:
            return jsonify({'success': False, 'message': 'Vehicle already parked'}), 400

        # Assign first available slot
        slot = ParkingSlot.query.filter_by(status='available').first()
        if not slot:
            return jsonify({'success': False, 'message': 'No slots available'}), 400

        record = ParkingRecord(vehicle_id=vehicle.id, slot_id=slot.id, status='active')
        db.session.add(record)
        slot.status = 'occupied'
        db.session.commit()
        return jsonify({'success': True, 'message': f'Entry recorded. Slot {slot.slot_code} assigned.', 'record': record.to_dict()})

    @app.route('/api/parking/exit', methods=['POST'])
    @login_required
    @role_required('admin')
    def api_admin_exit():
        data  = request.get_json() or {}
        ident = (data.get('rfid') or data.get('plate') or '').strip()
        if not ident:
            return jsonify({'success': False, 'message': 'RFID or plate required'}), 400

        vehicle = Vehicle.query.filter(
            (Vehicle.rfid_tag == ident) | (Vehicle.plate_number == ident.upper())
        ).first()
        if not vehicle:
            return jsonify({'success': False, 'message': 'Vehicle not found'}), 404

        record = ParkingRecord.query.filter_by(vehicle_id=vehicle.id, status='active').first()
        if not record:
            return jsonify({'success': False, 'message': 'No active session for this vehicle'}), 404

        exit_time = datetime.utcnow()
        duration  = (exit_time - record.entry_time).total_seconds() / 3600
        rate      = calc_rate(vehicle.vehicle_type, app.config)
        charge    = max(1, round(duration * rate))

        record.exit_time = exit_time
        record.duration  = round(duration, 3)
        record.amount    = charge
        record.status    = 'completed'
        record.slot.status = 'available'

        wallet = vehicle.user.wallet
        if wallet:
            wallet.balance = max(0, wallet.balance - charge)
            new_balance = wallet.balance
        else:
            new_balance = 0

        tx = Transaction(
            user_id=vehicle.user_id, amount=charge, tx_type='debit',
            method='Wallet', description=f'Parking {record.slot.slot_code}',
            balance=new_balance
        )
        db.session.add(tx)
        db.session.commit()
        return jsonify({'success': True, 'message': f'Exit recorded. Charged ₹{charge}', 'charge': charge})

    # ─────────────────────────────────────────────────────────
    #  API — PARKING HISTORY / RECORDS
    # ─────────────────────────────────────────────────────────
    @app.route('/api/parking/history')
    @login_required
    def api_parking_history():
        status = request.args.get('status', 'all')
        if current_user.role == 'admin':
            q = ParkingRecord.query
        else:
            q = ParkingRecord.query.join(Vehicle).filter(Vehicle.user_id == current_user.id)
        if status != 'all':
            q = q.filter(ParkingRecord.status == status)
        records = q.order_by(ParkingRecord.entry_time.desc()).all()
        return jsonify([r.to_dict() for r in records])

    @app.route('/api/parking/active')
    @login_required
    def api_active_session():
        if current_user.role == 'admin':
            records = ParkingRecord.query.filter_by(status='active').all()
            result  = []
            for r in records:
                d = r.to_dict()
                elapsed = (datetime.utcnow() - r.entry_time).total_seconds() / 3600
                d['elapsed_hours'] = round(elapsed, 3)
                d['est_charge']    = round(elapsed * calc_rate(r.vehicle.vehicle_type, app.config))
                result.append(d)
            return jsonify(result)
        else:
            record = (ParkingRecord.query.join(Vehicle)
                      .filter(Vehicle.user_id == current_user.id, ParkingRecord.status == 'active')
                      .first())
            if not record:
                return jsonify(None)
            d = record.to_dict()
            elapsed = (datetime.utcnow() - record.entry_time).total_seconds() / 3600
            d['elapsed_hours'] = round(elapsed, 3)
            d['est_charge']    = round(elapsed * calc_rate(record.vehicle.vehicle_type, app.config))
            return jsonify(d)

    # ─────────────────────────────────────────────────────────
    #  API — ADMIN USER MANAGEMENT
    # ─────────────────────────────────────────────────────────
    @app.route('/api/admin/users')
    @login_required
    @role_required('admin')
    def api_admin_users():
        users = User.query.filter(User.role == 'user').all()
        result = []
        for u in users:
            d    = u.to_dict()
            d['vehicle_count']  = Vehicle.query.filter_by(user_id=u.id).count()
            d['session_count']  = ParkingRecord.query.join(Vehicle).filter(
                Vehicle.user_id == u.id, ParkingRecord.status == 'completed').count()
            d['total_spent']    = db.session.query(db.func.sum(Transaction.amount)).filter_by(
                user_id=u.id, tx_type='debit').scalar() or 0
            result.append(d)
        return jsonify(result)

    @app.route('/api/admin/users/<int:uid>/toggle', methods=['POST'])
    @login_required
    @role_required('admin')
    def api_toggle_user(uid):
        u = User.query.get_or_404(uid)
        u.status = 'inactive' if u.status == 'active' else 'active'
        db.session.commit()
        return jsonify({'success': True, 'status': u.status})

    @app.route('/api/admin/users/<int:uid>', methods=['DELETE'])
    @login_required
    @role_required('admin')
    def api_delete_user(uid):
        u = User.query.get_or_404(uid)
        db.session.delete(u)
        db.session.commit()
        return jsonify({'success': True})

    # ─────────────────────────────────────────────────────────
    #  API — PROFILE UPDATE / PASSWORD CHANGE
    # ─────────────────────────────────────────────────────────
    @app.route('/api/user/profile', methods=['PUT'])
    @login_required
    def api_update_profile():
        data  = request.get_json() or {}
        name  = (data.get('name')  or '').strip()
        phone = (data.get('phone') or '').strip()
        if name:
            current_user.name  = name
        if phone:
            current_user.phone = phone
        db.session.commit()
        return jsonify({'success': True, 'message': 'Profile updated!'})

    @app.route('/api/user/password', methods=['PUT'])
    @login_required
    def api_change_password():
        data    = request.get_json() or {}
        cur_pwd = data.get('current_password', '')
        new_pwd = data.get('new_password', '')
        if not current_user.check_password(cur_pwd):
            return jsonify({'success': False, 'message': 'Current password is incorrect'}), 400
        if len(new_pwd) < 6:
            return jsonify({'success': False, 'message': 'Password must be at least 6 characters'}), 400
        current_user.set_password(new_pwd)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Password changed!'})

    # ─────────────────────────────────────────────────────────
    #  API — ADMIN REPORTS
    # ─────────────────────────────────────────────────────────
    @app.route('/api/admin/reports')
    @login_required
    @role_required('admin')
    def api_reports():
        from datetime import timedelta
        days   = int(request.args.get('days', 30))
        since  = datetime.utcnow() - timedelta(days=days)

        total_revenue = db.session.query(db.func.sum(Transaction.amount)).filter(
            Transaction.tx_type == 'debit',
            Transaction.timestamp >= since
        ).scalar() or 0

        total_sessions = ParkingRecord.query.filter(
            ParkingRecord.status == 'completed',
            ParkingRecord.exit_time >= since
        ).count()

        # Daily breakdown
        from sqlalchemy import func
        daily = db.session.query(
            func.date(Transaction.timestamp).label('day'),
            func.sum(Transaction.amount).label('total')
        ).filter(
            Transaction.tx_type == 'debit',
            Transaction.timestamp >= since
        ).group_by(func.date(Transaction.timestamp)).order_by('day').all()

        return jsonify({
            'total_revenue':  total_revenue,
            'total_sessions': total_sessions,
            'daily': [{'date': str(r.day), 'amount': r.total} for r in daily],
        })

    # ─────────────────────────────────────────────────────────
    #  API — ADMIN SETTINGS
    # ─────────────────────────────────────────────────────────
    @app.route('/api/admin/settings', methods=['GET'])
    @login_required
    @role_required('admin')
    def api_get_settings():
        return jsonify({
            'rate_car':   app.config.get('RATE_CAR',  30),
            'rate_bike':  app.config.get('RATE_BIKE', 15),
            'rate_suv':   app.config.get('RATE_SUV',  50),
            'admin_key':  '*** hidden ***',
        })


    # ==========================================================
    #  IOT ENDPOINTS — Gate Entry, Slot Status, Lane Rec, Camera
    # ==========================================================

    @app.route('/gate/entry', methods=['POST'])
    def gate_entry():
    #// """IoT Gate: RFID + plate check → deduct entry fee → open gate."""//
        data = request.get_json(silent=True) or {}
        rfid_id = str(data.get('rfid_id', '')).strip()
        vehicle_number = str(data.get('vehicle_number', '')).strip().upper().replace(' ', '')

        if not rfid_id or not vehicle_number:
            return jsonify({'status': 'denied', 'message': 'rfid_id and vehicle_number required'}), 400

        # Find vehicle by RFID tag or plate number
        vehicle = Vehicle.query.filter(
            (Vehicle.rfid_tag == rfid_id) |
            (Vehicle.rfid_tag == f'RFID-{rfid_id}') |
            (Vehicle.plate_number == vehicle_number)
        ).first()

        if not vehicle:
            return jsonify({'status': 'denied', 'message': 'Vehicle not registered'}), 403

        user = vehicle.user
        if not user or user.status == 'inactive':
            return jsonify({'status': 'denied', 'message': 'User account inactive'}), 403

        # Cross-check plate
        plate_clean = vehicle_number.replace('-', '').replace(' ', '').upper()
        veh_plate = vehicle.plate_number.replace('-', '').replace(' ', '').upper()
        if plate_clean != veh_plate:
            return jsonify({'status': 'denied', 'message': 'Vehicle mismatch'}), 403

        # ───────── ENTRY FEE LOGIC ─────────
        if vehicle.vehicle_type == "bike":
            ENTRY_FEE = 20
        else:
            ENTRY_FEE = 50

        wallet = user.wallet
        if not wallet or wallet.balance < ENTRY_FEE:
            return jsonify({
                'status': 'denied',
                'message': 'Insufficient wallet balance'
            }), 403

        # Deduct fee
        wallet.balance -= ENTRY_FEE

        # Save transaction
        tx = Transaction(
            user_id=user.id,
            amount=ENTRY_FEE,
            tx_type='debit',
            method='Wallet',
            description='Parking Entry Fee',
            balance=wallet.balance
        )
        db.session.add(tx)

        # ── Nearest available slot — only camera-monitored slots (A01–A10, B01–B10) ──
        # These 20 slots are the only ones visible to the AI detection camera.
        CAMERA_SLOTS = (
            [f'A{str(i).zfill(2)}' for i in range(1, 11)] +
            [f'B{str(i).zfill(2)}' for i in range(1, 11)]
        )
        slot = (
            ParkingSlot.query
            .filter(
                ParkingSlot.slot_code.in_(CAMERA_SLOTS),
                ParkingSlot.status == 'available'
            )
            .order_by(ParkingSlot.lane.asc(), ParkingSlot.slot_code.asc())
            .first()
        )
        recommended_slot = 'FULL'
        recommended_zone = None
        if slot:
            slot.status = 'occupied'
            db.session.add(ParkingRecord(vehicle_id=vehicle.id, slot_id=slot.id, status='active'))
            recommended_slot = slot.slot_code
            recommended_zone = slot.zone

        db.session.commit()

        # Gate opens
        return jsonify({
            'status':           'gate_opened',
            'message':          f'Welcome {user.name}! Gate opened.',
            'user':             user.name,
            'vehicle':          vehicle.plate_number,
            'rfid':             vehicle.rfid_tag,
            'entry_fee':        ENTRY_FEE,
            'balance':          wallet.balance,
            'recommended_slot': recommended_slot,
            'zone':             recommended_zone,
        })


    @app.route('/slots/status', methods=['GET'])
    def slots_status():
        """IoT: Return all slot statuses for display board."""
        slots = ParkingSlot.query.order_by(ParkingSlot.lane, ParkingSlot.slot_code).all()
        return jsonify([{
            'slot_id':   s.id,
            'slot_code': s.slot_code,
            'lane':      s.lane,
            'zone':      s.zone,
            'type':      s.slot_type,
            'status':    'empty' if s.status == 'available' else s.status,
        } for s in slots])

    @app.route('/lanes/recommendation', methods=['GET'])
    def lanes_recommendation():
        """IoT: Recommend lanes with most empty slots."""
        from sqlalchemy import func
        rows = db.session.query(
            ParkingSlot.lane,
            func.count(ParkingSlot.id).label('empty_slots')
        ).filter(
            ParkingSlot.status == 'available'
        ).group_by(ParkingSlot.lane).order_by(db.desc('empty_slots')).all()

        return jsonify([{'lane': r.lane, 'empty_slots': r.empty_slots} for r in rows])

    @app.route('/camera/slot-update', methods=['POST'])
    def camera_slot_update():
        """IoT Camera: Update slot status from physical sensor."""
        data    = request.get_json(silent=True) or {}
        slot_id = data.get('slot_id')
        status  = data.get('status', '').lower()

        if not slot_id or status not in ('empty', 'occupied', 'available', 'maintenance'):
            return jsonify({'success': False, 'message': 'slot_id and valid status required'}), 400

        slot = ParkingSlot.query.get(slot_id)
        if not slot:
            return jsonify({'success': False, 'message': f'Slot {slot_id} not found'}), 404

        # Normalise: "empty" → "available"
        slot.status = 'available' if status == 'empty' else status
        db.session.commit()

        return jsonify({
            'success':   True,
            'message':   f'Slot {slot.slot_code} updated to {slot.status}',
            'slot_code': slot.slot_code,
            'status':    slot.status,
        })

    # Simulation helper — GET version for easy browser testing
    @app.route('/camera/slot-update/<int:slot_id>/<string:status>', methods=['GET'])
    def camera_slot_update_get(slot_id, status):
        """Quick GET for IoT simulation (same logic as POST)."""
        status = status.lower()
        if status not in ('empty','occupied','available','maintenance'):
            return jsonify({'success':False,'message':'Invalid status'}), 400
        slot = ParkingSlot.query.get(slot_id)
        if not slot:
            return jsonify({'success':False,'message':'Slot not found'}), 404
        slot.status = 'available' if status=='empty' else status
        db.session.commit()
        return jsonify({'success':True,'message':f'Slot {slot.slot_code} → {slot.status}','slot_code':slot.slot_code,'status':slot.status})

    @app.route('/gate/recommend', methods=['POST'])
    def gate_recommend():
        """IoT Camera: Receive nearest-slot recommendation for an incoming vehicle."""
        data             = request.get_json(silent=True) or {}
        vehicle_type     = str(data.get('vehicle_type', 'car')).strip().lower()
        recommended_slot = str(data.get('recommended_slot', '')).strip()

        if not recommended_slot:
            return jsonify({'success': False, 'message': 'recommended_slot required'}), 400

        # Optionally look up the slot for extra detail
        slot = ParkingSlot.query.filter_by(slot_code=recommended_slot).first()
        return jsonify({
            'success':          True,
            'vehicle_type':     vehicle_type,
            'recommended_slot': recommended_slot,
            'zone':             slot.zone      if slot else None,
            'slot_type':        slot.slot_type if slot else None,
            'status':           slot.status    if slot else None,
            'message':          f'Recommended {recommended_slot} for {vehicle_type}',
        })

    # Error handlers
    @app.errorhandler(404)
    def not_found(e):
        return jsonify({'error': 'Not found'}), 404

    @app.errorhandler(500)
    def server_error(e):
        return jsonify({'error': 'Server error'}), 500


# ─────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────
app = create_app()

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=(os.environ.get('FLASK_ENV') == 'development'))
