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
