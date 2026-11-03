from app.clients import routing


def test_unpaved_corta_en_waypoints(monkeypatch):
    # ida y vuelta: el pedazo no puede cruzar la vuelta en U (índice 5), aunque sean pocos km
    coords = [(0.0, i * 0.01) for i in range(6)] + [(0.0, i * 0.01) for i in range(4, -1, -1)]
    cum = [float(i) for i in range(len(coords))]
    chunks = []

    def fake_fetch(method, url, json_body, **kw):
        chunks.append(len(json_body["shape"]))
        return {"edges": [{"unpaved": True, "begin_shape_index": 0, "end_shape_index": 1}]} if len(chunks) == 2 else {"edges": []}

    monkeypatch.setattr(routing, "fetch", fake_fetch)
    gravel = routing._unpaved(coords, cum, {0, 5, 10})
    assert chunks == [6, 6]  # 0..5 y 5..10
    assert gravel == [(5.0, 6.0)]
