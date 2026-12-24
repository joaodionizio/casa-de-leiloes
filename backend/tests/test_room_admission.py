"""Bounded, process-local admission accounting without a network server."""

import time
import uuid

from app import lot_room


def test_caps_release_and_handshake_window(monkeypatch):
    for name, value in {
        "MAX_CONNECTIONS": 3,
        "MAX_ORIGIN_CONNECTIONS": 2,
        "MAX_ROOM_CONNECTIONS": 2,
        "MAX_HANDSHAKES_PER_MINUTE": 5,
        "MAX_ORIGIN_HANDSHAKES_PER_MINUTE": 3,
    }.items():
        monkeypatch.setattr(lot_room, name, value)
    manager = lot_room.RoomManager()
    a, b = uuid.uuid4(), uuid.uuid4()
    assert manager.admit("one", a)
    assert manager.admit("one", a)
    assert not manager.admit("two", a)  # room cap
    assert not manager.admit("one", b)  # origin cap
    assert manager.admit("two", b)
    assert not manager.admit("three", b)  # process cap
    manager.release("one", a)
    assert manager.admit("one", b)
    manager.release("one", b)
    assert not manager.admit("one", a)  # origin handshake rate
    assert manager.admit("three", a)
    manager.release("three", a)
    manager.release("one", a)
    manager.release("two", b)
    assert manager.admitted == 0
    assert not manager.origin_connections and not manager.room_connections
    assert not manager.admit("four", a)  # global handshake rate
    old = time.monotonic() - 61
    manager.handshakes = type(manager.handshakes)(
        (old, origin) for _, origin in manager.handshakes
    )
    for times in manager.origin_handshakes.values():
        for index in range(len(times)):
            times[index] = old
    assert manager.admit("one", a)
    manager.release("one", a)
