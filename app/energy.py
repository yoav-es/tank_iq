# app/energy.py
"""
TankIQ Energy Types

Pattern: Strategy. A car runs on fuel or on electricity, and that one fact
decides what its entries' numbers mean: the unit an amount is stored in, how
much one entry can be, which units it can be shown in, and what an entry is
called. Each kind is one EnergyType object; a car names its kind (`energy`)
and the rest of the code asks that object instead of assuming litres:

    energy_type(vehicle.energy).check_amount(42.0)   # fine for fuel, too much for...
    energy_type("electric").unit                     # "kWh"

Entries themselves are generic: an `amount` and a `price_per_unit`, in the
car's base unit (litres for fuel, kWh for electric). Statistics add amounts
and divide distances by them without knowing which kind they are. Adding a
kind (hydrogen, say) is a new object here, not a change across the code.

A car's kind cannot change once it has entries, so a stored amount never
changes meaning.
"""

from dataclasses import dataclass
from typing import Literal

Energy = Literal["fuel", "electric"]


@dataclass(frozen=True)
class EnergyType:
    """What an amount means for one kind of car, and how it may be entered and shown."""

    key: Energy
    unit: str  # the base unit amounts are stored in
    max_amount: float  # one entry; rejects typos, not real fill-ups or charges
    max_price_per_unit: float
    entry_name: str  # what one entry is called
    car_name: str  # "a fuel car", for messages
    amount_units: tuple[str, ...]  # units the app may show amounts in
    efficiency_units: tuple[str, ...]  # the first is the default

    def check_amount(self, amount: float) -> str | None:
        """Why an amount is not accepted for this kind of car, or None."""
        if amount > self.max_amount:
            return (
                f"The amount cannot exceed {self.max_amount:g} {self.unit} per {self.entry_name}."
            )
        return None

    def check_price(self, price: float) -> str | None:
        """Why a price per unit is not accepted for this kind of car, or None."""
        if price > self.max_price_per_unit:
            return f"The price per {self.unit} cannot exceed {self.max_price_per_unit:g}."
        return None


FUEL = EnergyType(
    key="fuel",
    unit="L",
    max_amount=200.0,  # the largest common car and van tanks hold about 100 L
    max_price_per_unit=1000.0,  # a litre's price in every major currency
    entry_name="fill-up",
    car_name="a fuel car",
    amount_units=("L", "gal_us", "gal_uk"),
    efficiency_units=("km_per_l", "l_per_100km", "mpg_us", "mpg_uk"),
)

ELECTRIC = EnergyType(
    key="electric",
    unit="kWh",
    max_amount=250.0,  # the largest car batteries hold about 200 kWh
    max_price_per_unit=1000.0,  # a kWh's price in every major currency, fast chargers too
    entry_name="charge",
    car_name="an electric car",
    amount_units=("kWh",),
    efficiency_units=("kwh_per_100km", "km_per_kwh", "mi_per_kwh"),
)

ENERGY_TYPES: dict[str, EnergyType] = {kind.key: kind for kind in (FUEL, ELECTRIC)}

# The limits any entry must stay within, whatever its car: the API checks these
# first, the car's own kind then narrows them down (see EntryService)
MAX_AMOUNT = max(kind.max_amount for kind in ENERGY_TYPES.values())
MAX_PRICE_PER_UNIT = max(kind.max_price_per_unit for kind in ENERGY_TYPES.values())


def energy_type(key: str) -> EnergyType:
    """The EnergyType a car's `energy` names."""
    return ENERGY_TYPES[key]
