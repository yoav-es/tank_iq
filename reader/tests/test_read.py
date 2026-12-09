"""The sanity checks in read(): numbers that cannot be true are never given as sure."""

import cv2
import numpy as np

from reader import read as reader_read
from reader.display import Digit
from reader.read import read


def jpeg(photo: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", photo)[1].tobytes()


def fake(monkeypatch, name, result):
    monkeypatch.setattr(reader_read, name, lambda photo: result)


def sure(text):
    return [Digit(c, 1.0) for c in text]


def test_a_trip_longer_than_a_tank_can_go_is_not_sure(monkeypatch):
    fake(monkeypatch, "read_trip", (3151.7, sure("31517")))
    assert read(jpeg(np.zeros((50, 50, 3), np.uint8)), "trip").fields["distance"].sure is False


def test_a_trip_of_only_ones_is_not_sure(monkeypatch):
    fake(monkeypatch, "read_trip", (111.1, sure("1111")))
    assert read(jpeg(np.zeros((50, 50, 3), np.uint8)), "trip").fields["distance"].sure is False


def test_a_two_digit_trip_is_not_sure(monkeypatch):
    fake(monkeypatch, "read_trip", (8.8, sure("88")))
    assert read(jpeg(np.zeros((50, 50, 3), np.uint8)), "trip").fields["distance"].sure is False


def test_a_normal_trip_is_sure(monkeypatch):
    fake(monkeypatch, "read_trip", (728.7, sure("7287")))
    assert read(jpeg(np.zeros((50, 50, 3), np.uint8)), "trip").fields["distance"].sure is True


def test_a_pump_whose_total_and_litres_give_no_real_price_is_not_sure(monkeypatch):
    # 8.88 / 111.111 = 0.08 a litre
    fake(monkeypatch, "read_pump", (8.88, 111.111, sure("888111111")))
    fields = read(jpeg(np.zeros((50, 50, 3), np.uint8)), "pump").fields
    assert fields["amount"].sure is False and fields["total"].sure is False


def test_a_pump_with_a_real_price_is_sure(monkeypatch):
    fake(monkeypatch, "read_pump", (318.86, 42.401, sure("3188642401")))
    fields = read(jpeg(np.zeros((50, 50, 3), np.uint8)), "pump").fields
    assert fields["amount"].sure is True and fields["total"].sure is True


# -------------------- The display model's answers --------------------

def model_reads(monkeypatch, texts):
    """What the display model confidently read in the photo's candidate areas."""
    monkeypatch.setattr(reader_read, "_confident", lambda gray: texts)


def blank():
    return jpeg(np.zeros((50, 50, 3), np.uint8))


def unsure(text):
    return [Digit(c, 0.2) for c in text]


def test_the_model_tells_the_trip_from_a_speedometer_by_its_decimal(monkeypatch):
    fake(monkeypatch, "read_trip", (307.1, unsure("3071")))
    model_reads(monkeypatch, ["87", "307.7", "123456"])
    assert read(blank(), "trip").fields["distance"] == reader_read.Field(307.7, True)


def test_the_model_corrects_one_unsure_digit(monkeypatch):
    fake(monkeypatch, "read_trip", (434.9, unsure("4349")))
    model_reads(monkeypatch, ["834.9"])
    assert read(blank(), "trip").fields["distance"] == reader_read.Field(834.9, True)


def test_the_model_alone_is_not_sure(monkeypatch):
    # The 7-segment reader found no number: the model may misread a whole
    # display style the same way (4 as 1), so its answer is shown, not trusted
    fake(monkeypatch, "read_trip", (None, []))
    model_reads(monkeypatch, ["190.1"])
    assert read(blank(), "trip").fields["distance"] == reader_read.Field(190.1, False)


def test_the_model_changing_more_than_one_digit_is_not_sure(monkeypatch):
    fake(monkeypatch, "read_trip", (416.1, unsure("4161")))
    model_reads(monkeypatch, ["576.1"])
    assert read(blank(), "trip").fields["distance"].sure is False


def test_two_different_trips_are_no_model_answer(monkeypatch):
    fake(monkeypatch, "read_trip", (None, []))
    model_reads(monkeypatch, ["307.7", "412.5"])
    assert read(blank(), "trip").fields["distance"].sure is False


def test_the_two_readers_disagreeing_is_not_sure(monkeypatch):
    fake(monkeypatch, "read_trip", (728.7, sure("7287")))
    model_reads(monkeypatch, ["723.7"])
    assert read(blank(), "trip").fields["distance"].sure is False


def test_a_short_number_on_the_dashboard_is_not_a_trip(monkeypatch):
    # e.g. 9.6 litres per 100 km next to the trip: the 7-segment reader's sure
    # 565.5 stands, instead of the two readers "disagreeing"
    fake(monkeypatch, "read_trip", (565.5, sure("5655")))
    model_reads(monkeypatch, ["9.6", "7.3"])
    assert read(blank(), "trip").fields["distance"] == reader_read.Field(565.5, True)


def test_the_model_reading_the_same_digits_without_the_dot_confirms_the_trip(monkeypatch):
    fake(monkeypatch, "read_trip", (799.7, unsure("7997")))
    model_reads(monkeypatch, ["7997", "30"])
    assert read(blank(), "trip").fields["distance"] == reader_read.Field(799.7, True)


def test_other_digits_without_a_dot_confirm_nothing(monkeypatch):
    fake(monkeypatch, "read_trip", (799.7, unsure("7997")))
    model_reads(monkeypatch, ["7907"])
    assert read(blank(), "trip").fields["distance"].sure is False


def test_a_pump_with_its_price_row_checks_itself(monkeypatch):
    fake(monkeypatch, "read_pump", (None, None, []))
    model_reads(monkeypatch, ["172.14", "28.504", "6.039"])
    fields = read(blank(), "pump").fields
    assert (fields["total"].value, fields["amount"].value, fields["price_per_unit"].value) == (172.14, 28.504, 6.039)
    assert all(f.sure for f in fields.values())


def test_a_pump_without_its_price_row_is_no_model_answer(monkeypatch):
    # 74.08 / 7.216 is a possible price, but 7.216 is the price row, not litres
    fake(monkeypatch, "read_pump", (None, None, []))
    model_reads(monkeypatch, ["74.08", "7.216"])
    assert read(blank(), "pump").fields["total"].sure is False


def test_a_pump_row_the_model_saw_longer_is_not_sure(monkeypatch):
    # The 7-segment reader took 28.50 of the row 28.504
    fake(monkeypatch, "read_pump", (28.5, 6.039, sure("2850" + "6039")))
    model_reads(monkeypatch, ["28.504"])
    assert read(blank(), "pump").fields["total"].sure is False


def test_a_number_cut_short_is_left_out():
    assert sorted(reader_read._whole({"174.08", "74.08", "4.08", "24.124", "30"})) == ["174.08", "24.124", "30"]


def test_a_pump_whose_rows_fit_together_two_ways_is_not_sure(monkeypatch):
    fake(monkeypatch, "read_pump", (None, None, []))
    model_reads(monkeypatch, ["318.86", "42.401", "40.112"])  # two litres, no price: which is it?
    assert read(blank(), "pump").fields["total"].sure is False
