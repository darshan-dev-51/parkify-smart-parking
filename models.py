from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# ─────────────────────────────────────────────────────────────
#  USER
# ─────────────────────────────────────────────────────────────
class User(UserMixin, db.Model):
    __tablename__ = 'users'

    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(120), nullable=False)
    email      = db.Column(db.String(150), unique=True, nullable=False)
    phone      = db.Column(db.String(20),  nullable=True)
    password   = db.Column(db.String(256), nullable=False)
    role       = db.Column(db.String(20),  nullable=False, default='user')   # 'user' | 'admin'
    status     = db.Column(db.String(20),  nullable=False, default='active') # 'active' | 'inactive'
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # relationships
    wallet       = db.relationship('Wallet',      back_populates='user', uselist=False, cascade='all, delete-orphan')
    vehicles     = db.relationship('Vehicle',     back_populates='user', cascade='all, delete-orphan')
    transactions = db.relationship('Transaction', back_populates='user', cascade='all, delete-orphan')

    def set_password(self, raw):
        self.password = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password, raw)

    @property
    def avatar(self):
        return self.name[0].upper() if self.name else '?'

    def to_dict(self):
        return {
            'id':         self.id,
            'name':       self.name,
            'email':      self.email,
            'phone':      self.phone or '',
            'role':       self.role,
            'status':     self.status,
            'avatar':     self.avatar,
            'wallet':     self.wallet.balance if self.wallet else 0,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# ─────────────────────────────────────────────────────────────
#  WALLET
# ─────────────────────────────────────────────────────────────
class Wallet(db.Model):
    __tablename__ = 'wallets'

    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey('users.id'), unique=True, nullable=False)
    balance    = db.Column(db.Float, nullable=False, default=0.0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', back_populates='wallet')

    def to_dict(self):
        return {'id': self.id, 'user_id': self.user_id, 'balance': self.balance}


# ─────────────────────────────────────────────────────────────
#  VEHICLE
# ─────────────────────────────────────────────────────────────
class Vehicle(db.Model):
    __tablename__ = 'vehicles'

    id           = db.Column(db.Integer, primary_key=True)
    user_id      = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    plate_number = db.Column(db.String(30), unique=True, nullable=False)
    rfid_tag     = db.Column(db.String(50), nullable=True)
    vehicle_type = db.Column(db.String(20), nullable=False, default='car')  # car|bike|suv
    make         = db.Column(db.String(60), nullable=True)
    model        = db.Column(db.String(60), nullable=True)
    color        = db.Column(db.String(40), nullable=True)
    status       = db.Column(db.String(20), nullable=False, default='active')
    created_at   = db.Column(db.DateTime, default=datetime.utcnow)

    user            = db.relationship('User',          back_populates='vehicles')
    parking_records = db.relationship('ParkingRecord', back_populates='vehicle')

    def to_dict(self):
        return {
            'id':           self.id,
            'user_id':      self.user_id,
            'plate':        self.plate_number,
            'rfid':         self.rfid_tag or '',
            'type':         self.vehicle_type,
            'make':         self.make or '',
            'model':        self.model or '',
            'color':        self.color or '',
            'status':       self.status,
            'created_at':   self.created_at.isoformat() if self.created_at else None,
        }


# ─────────────────────────────────────────────────────────────
#  PARKING SLOT
# ─────────────────────────────────────────────────────────────
class ParkingSlot(db.Model):
    __tablename__ = 'parking_slots'

    id         = db.Column(db.Integer, primary_key=True)
    slot_code  = db.Column(db.String(10), unique=True, nullable=False)   # e.g. 'A01'
    zone       = db.Column(db.String(5),  nullable=False, default='A')
    lane       = db.Column(db.Integer,    nullable=False, default=1)     # lane number (1,2,3...)
    slot_type  = db.Column(db.String(20), nullable=False, default='car') # car|bike|suv
    status     = db.Column(db.String(20), nullable=False, default='available')
                 # available | occupied | reserved | maintenance

    parking_records = db.relationship('ParkingRecord', back_populates='slot')

    def to_dict(self):
        active = next((r for r in self.parking_records if r.status == 'active'), None)
        return {
            'id':          self.id,
            'slot_code':   self.slot_code,
            'zone':        self.zone,
            'lane':        self.lane,
            'type':        self.slot_type,
            'status':      self.status,
            'vehicle_id':  active.vehicle_id if active else None,
            'reserved_by': active.vehicle.user_id if (active and active.vehicle) else None,
            'reserved_at': active.entry_time.isoformat() if (active and active.entry_time) else None,
        }


# ─────────────────────────────────────────────────────────────
#  PARKING RECORD
# ─────────────────────────────────────────────────────────────
class ParkingRecord(db.Model):
    __tablename__ = 'parking_records'

    id         = db.Column(db.Integer, primary_key=True)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicles.id'),      nullable=False)
    slot_id    = db.Column(db.Integer, db.ForeignKey('parking_slots.id'), nullable=False)
    entry_time = db.Column(db.DateTime, default=datetime.utcnow)
    exit_time  = db.Column(db.DateTime, nullable=True)
    duration   = db.Column(db.Float,   nullable=True)   # hours
    amount     = db.Column(db.Float,   nullable=False, default=0.0)
    status     = db.Column(db.String(20), nullable=False, default='active') # active|completed

    vehicle = db.relationship('Vehicle',     back_populates='parking_records')
    slot    = db.relationship('ParkingSlot', back_populates='parking_records')

    def to_dict(self):
        return {
            'id':          self.id,
            'vehicle_id':  self.vehicle_id,
            'slot_id':     self.slot_id,
            'slot_code':   self.slot.slot_code if self.slot else '',
            'plate':       self.vehicle.plate_number if self.vehicle else '',
            'user_id':     self.vehicle.user_id if self.vehicle else None,
            'entry_time':  self.entry_time.isoformat() if self.entry_time else None,
            'exit_time':   self.exit_time.isoformat()  if self.exit_time  else None,
            'duration':    round(self.duration, 2) if self.duration else None,
            'amount':      self.amount,
            'status':      self.status,
        }


# ─────────────────────────────────────────────────────────────
#  TRANSACTION
# ─────────────────────────────────────────────────────────────
class Transaction(db.Model):
    __tablename__ = 'transactions'

    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount      = db.Column(db.Float,   nullable=False)
    tx_type     = db.Column(db.String(10),  nullable=False)  # credit | debit
    method      = db.Column(db.String(40),  nullable=True, default='Wallet')
    description = db.Column(db.String(200), nullable=True)
    timestamp   = db.Column(db.DateTime, default=datetime.utcnow)
    balance     = db.Column(db.Float, nullable=False, default=0.0)  # balance after tx

    user = db.relationship('User', back_populates='transactions')

    def to_dict(self):
        return {
            'id':          self.id,
            'user_id':     self.user_id,
            'amount':      self.amount,
            'type':        self.tx_type,
            'method':      self.method or 'Wallet',
            'desc':        self.description or '',
            'date':        self.timestamp.isoformat() if self.timestamp else None,
            'balance':     self.balance,
        }
