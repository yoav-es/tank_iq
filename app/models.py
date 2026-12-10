# app/models.py
"""
TankIQ Models Module

This module defines the Pydantic models used for request validation,
database responses, and statistical aggregations. It ensures consistent
schemas across API endpoints and enforces data integrity.
"""

import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    field_validator,
    model_validator,
)

from app.energy import ENERGY_TYPES, MAX_AMOUNT, MAX_PRICE_PER_UNIT, Energy

# --- Input limits ---
# Generous upper bounds for a private car: they reject typos and abuse
# (e.g. an odometer reading typed into "distance"), not real fill-ups.
# Amounts and prices have a limit per kind of car too (app/energy.py).
MAX_DISTANCE_KM = 5000.0  # far beyond any single tank's range
MAX_ODOMETER_KM = 2_000_000.0  # well past the highest readings of real cars
MAX_NOTES_LENGTH = 500

# Exactly YYYY-MM-DD. date.fromisoformat alone also accepts "20241101" and other
# ISO forms (Python 3.11+), which SQLite's date functions cannot group by month.
_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# An exact decimal number (amounts and prices): read exactly from the request,
# kept as Decimal for storage and sums, and sent back as an ordinary JSON number,
# since the browser reads every number as a float anyway.
Exact = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]
# Input is kept to a millionth of a unit: finer digits are only conversion noise
# (10 US gallons are 37.85411784 L, and the browser adds float error to that).
EXACT_PLACES = Decimal("0.000001")


def _tidy(value: Decimal) -> Decimal:
    """Kept to a millionth, without trailing zeros: 7.7 stays 7.7, not 7.700000,
    so it is stored and exported as written (40, not 4E+1, for whole numbers)."""
    value = value.quantize(EXACT_PLACES)
    return value.quantize(Decimal(1)) if value == value.to_integral_value() else value.normalize()


# --- 1. Shared Fields ---
class FuelEntryFields(BaseModel):
    """
    Fields common to all entries (fill-ups and charges), without input validation.

    `amount` and `price_per_unit` are in the car's base unit: litres for a
    fuel car, kWh for an electric one (see app/energy.py).
    """

    date: str
    amount: Exact
    price_per_unit: Exact
    distance: float
    notes: str | None = None
    # The odometer reading at this fill-up (km), when the user gave one
    odometer: float | None = None


# --- 1b. Validated Input Base ---
class FuelEntryBase(FuelEntryFields):
    """
    Fuel entry fields with input validation, for data coming from clients.
    Responses use FuelEntryDB, which skips these checks, so rows saved under
    older, looser rules can always be read back.
    """

    # Reject NaN and Infinity: Python's JSON parser accepts them, they pass every
    # range check (all comparisons with NaN are False) and break storage and stats.
    model_config = ConfigDict(allow_inf_nan=False)

    # Optional on input: when it is left out, the service works it out from the
    # odometer reading and the previous one (see EntryService).
    distance: float | None = None

    @field_validator("date")
    @classmethod
    def validate_date_format(cls, value: str) -> str:
        """
        Validate that the date is a real calendar date in YYYY-MM-DD format,
        and not in the future. One day of slack covers time zones ahead of
        the server's (a fill-up just after midnight in Israel is still
        "yesterday" in UTC).
        """
        if not _DATE_PATTERN.match(value):
            raise ValueError("Date must be in YYYY-MM-DD format.")
        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError("Date must be in YYYY-MM-DD format.") from exc
        if parsed > date.today() + timedelta(days=1):
            raise ValueError("Date cannot be in the future.")
        return value

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value: Decimal) -> Decimal:
        """
        Ensure the amount is greater than zero and within the largest limit of
        any kind of car (the car's own limit is checked by EntryService).
        """
        if value <= 0:
            raise ValueError("The amount must be greater than zero.")
        if value > MAX_AMOUNT:
            raise ValueError(f"The amount cannot exceed {MAX_AMOUNT:g}.")
        return _tidy(value)

    @field_validator("price_per_unit")
    @classmethod
    def validate_price(cls, value: Decimal) -> Decimal:
        """
        Ensure price_per_unit is non-negative and within a realistic range.
        """
        if value < 0:
            raise ValueError("Value must be non-negative.")
        if value > MAX_PRICE_PER_UNIT:
            raise ValueError(f"The price per unit cannot exceed {MAX_PRICE_PER_UNIT:g}.")
        return _tidy(value)

    @field_validator("distance")
    @classmethod
    def validate_distance(cls, value: float | None) -> float | None:
        """
        Ensure distance is non-negative and within one tank's possible range.
        """
        if value is None:
            return value
        if value < 0:
            raise ValueError("Value must be non-negative.")
        if value > MAX_DISTANCE_KM:
            raise ValueError(
                f"Distance cannot exceed {MAX_DISTANCE_KM:g} km "
                "(enter the distance since the last fill-up; the odometer reading "
                "has its own field)."
            )
        return value

    @field_validator("odometer")
    @classmethod
    def validate_odometer(cls, value: float | None) -> float | None:
        """
        Ensure an odometer reading is non-negative and realistic.
        """
        if value is None:
            return value
        if value < 0:
            raise ValueError("Value must be non-negative.")
        if value > MAX_ODOMETER_KM:
            raise ValueError(f"The odometer reading cannot exceed {MAX_ODOMETER_KM:,.0f} km.")
        return value

    @field_validator("notes")
    @classmethod
    def validate_notes_length(cls, value: str | None) -> str | None:
        """
        Limit notes to a reasonable length.
        """
        if value is not None and len(value) > MAX_NOTES_LENGTH:
            raise ValueError(f"Notes cannot exceed {MAX_NOTES_LENGTH} characters.")
        return value


# --- 2. Input/Create/Update Models ---
class FuelEntryCreate(FuelEntryBase):
    """
    Schema for creating a new fuel entry via POST request.
    """

    ...


class FuelEntryUpdate(FuelEntryBase):
    """
    Schema for updating an existing fuel entry via PUT request.
    """

    ...


# --- 3. Database/Output Model (Includes Calculated Fields) ---
class FuelEntryDB(FuelEntryFields):
    """
    Schema for data retrieved from the database and sent as a response.
    Includes the database ID and calculated properties.
    """

    id: int
    # The car this fill-up belongs to (see /vehicles)
    vehicle_id: int
    total_cost: float
    km_per_unit: float

    model_config = ConfigDict(from_attributes=True)


# --- 4. Overall Stats Model ---
class OverallStats(BaseModel):
    """
    Schema for overall calculated statistics across all entries.
    """

    total_distance: float
    total_amount: float
    total_cost: float
    entry_count: int
    average_km_per_unit: float
    average_cost_per_unit: float
    best_month_efficiency: float
    best_year_efficiency: float


# --- 5. Time Period Stats Model (For Monthly/Yearly Aggregation) ---
class TimePeriodStats(BaseModel):
    """
    Schema for aggregated statistics over a specific time period
    (e.g., month or year).
    """

    period_label: str  # Example: "2024-07" or "2023"
    total_amount: float
    total_cost: float
    total_distance: float
    count: int  # Number of entries in this period
    average_km_per_unit: float
    average_cost_per_unit: float


# --- 6. Detailed Stats Response Model ---
class DetailedStats(BaseModel):
    """
    Comprehensive response model for the GET /stats/ endpoint.
    Combines overall, monthly, and yearly aggregations.
    """

    overall_stats: OverallStats
    monthly_stats: list[TimePeriodStats]
    yearly_stats: list[TimePeriodStats]


# --- 7. List Response Model ---
class EntryList(BaseModel):
    """
    Full response schema for the GET /entries endpoint.
    Contains the list of individual entries and the overall statistics.
    """

    entries: list[FuelEntryDB]
    overall_stats: OverallStats


# --- 8. Bulk Import Models ---
MAX_BULK_ENTRIES = 1000


class BulkImportSkipped(BaseModel):
    """
    A row that was not imported, with its position in the request and the reason.
    """

    index: int
    error: str


class BulkImportResult(BaseModel):
    """
    Response for POST /entries/bulk: how many rows were imported, and which were skipped.
    """

    imported: int
    skipped: list[BulkImportSkipped]


# --- 9. Authentication Models ---


class LoginRequest(BaseModel):
    """Request body for POST /auth/login. `login` is the username or the email."""

    login: str = Field(min_length=1, max_length=254)
    # Longer than any accepted password, so over-long input fails as a wrong
    # password instead of revealing the limit
    password: str = Field(min_length=1, max_length=1024)


class UserOut(BaseModel):
    """The signed-in user, as returned by /auth/login and /auth/me."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    is_demo: bool


class PasswordConfirmation(BaseModel):
    """The current password, asked again before a sensitive action."""

    password: str = Field(min_length=1, max_length=1024)


class PasswordChange(BaseModel):
    """Request body for POST /account/password."""

    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


class EmailChange(BaseModel):
    """Request body for POST /account/email."""

    password: str = Field(min_length=1, max_length=1024)
    new_email: str = Field(min_length=1, max_length=1024)


class DemoAvailability(BaseModel):
    """Whether the "Try the demo" sign-in is offered."""

    available: bool


class AccountInfo(BaseModel):
    """The account part of a data export."""

    model_config = ConfigDict(from_attributes=True)

    username: str
    email: str
    created_at: datetime


# --- Vehicle: energy, units and currency ---
# Entries are stored in km and the car's base unit (litres or kWh, see
# app/energy.py); these say how the app shows and takes them. The frontend
# converts (ui/src/utils/units.ts).
DistanceUnit = Literal["km", "mi"]
AmountUnit = Literal["L", "gal_us", "gal_uk", "kWh"]
EfficiencyUnit = Literal[
    "km_per_l", "l_per_100km", "mpg_us", "mpg_uk", "kwh_per_100km", "km_per_kwh", "mi_per_kwh"
]
MAX_VEHICLE_NAME_LENGTH = 60
MAX_VEHICLES = 10  # cars per account: a household's, with room to spare
# Entries per car: decades of weekly fill-ups, or years of daily charging. The
# shared demo, open to anyone, gets far less, so visitors cannot fill the
# database (its data is put back regularly, see app/seed.py).
MAX_ENTRIES_PER_CAR = 10_000
DEMO_MAX_ENTRIES_PER_CAR = 500


class VehicleSettings(BaseModel):
    """
    A car's name, what it runs on, and its display units, as sent by the
    client (POST and PUT /vehicles). The units must suit the energy: an
    electric car's amounts are in kWh, a fuel car's in litres or gallons.
    Units left out are the energy's defaults.
    """

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=MAX_VEHICLE_NAME_LENGTH)
    energy: Energy = "fuel"
    distance_unit: DistanceUnit = "km"
    amount_unit: AmountUnit = "L"
    efficiency_unit: EfficiencyUnit = "km_per_l"
    # An ISO 4217 code; only a label, amounts are never converted
    currency: str = Field(default="ILS", pattern=r"^[A-Z]{3}$")

    @model_validator(mode="before")
    @classmethod
    def default_units_for_the_energy(cls, data):
        """An electric car sent without units gets kWh and kWh/100 km, not litres."""
        if isinstance(data, dict) and data.get("energy") in ENERGY_TYPES:
            kind = ENERGY_TYPES[data["energy"]]
            data = {
                "amount_unit": kind.amount_units[0],
                "efficiency_unit": kind.efficiency_units[0],
                **data,
            }
        return data

    @model_validator(mode="after")
    def units_suit_the_energy(self):
        kind = ENERGY_TYPES[self.energy]
        car = f"{kind.car_name.capitalize()}'s"  # "A fuel car's", "An electric car's"
        if self.amount_unit not in kind.amount_units:
            raise ValueError(f"{car} amounts are in {', '.join(kind.amount_units)}.")
        if self.efficiency_unit not in kind.efficiency_units:
            raise ValueError(f"{car} efficiency is shown in {', '.join(kind.efficiency_units)}.")
        return self


class VehicleOut(VehicleSettings):
    """A stored vehicle (GET /vehicles)."""

    model_config = ConfigDict(from_attributes=True)

    id: int


# How every account starts: what the app showed before vehicles existed
DEFAULT_VEHICLE = VehicleSettings(name="My car")


class AccountExport(BaseModel):
    """Everything stored about a user, as downloaded from /account/export."""

    exported_at: datetime
    account: AccountInfo
    vehicles: list[VehicleOut]
    # Every car's entries; each names its car with vehicle_id
    entries: list[FuelEntryDB]


# --- Scanning (app/scan.py) ---

ScanKind = Literal["receipt", "pump", "trip"]


class ScanAvailability(BaseModel):
    """Whether this server can read photos (a receipt reader is set up)."""

    available: bool


class ScanField(BaseModel):
    """One number read from a photo. When `sure` is false the app asks for it to be typed."""

    value: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None
    sure: bool


class ScanResult(BaseModel):
    """
    The numbers read from one photo, always in litres, km and the price per
    litre, whatever units the car shows. A receipt gives amount, price and
    total; a pump screen amount and total (and the price, when its price row
    is read); a trip meter the distance.
    """

    kind: ScanKind
    amount: ScanField | None = None
    price_per_unit: ScanField | None = None
    total: ScanField | None = None
    distance: ScanField | None = None
