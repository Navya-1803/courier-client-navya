
from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass
class ShipmentRequest:
    order_id: str
    consignee: str
    phone: str
    pincode: str
    weight_g: int
    cod_amount: Decimal


@dataclass
class Shipment:
    awb: str
    status: str
    eta: date


@dataclass
class Tracking:
    awb: str
    status: str
    last_event: str


@dataclass
class ShipmentSummary:
    awb: str
    status: str
