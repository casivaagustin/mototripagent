"""LLM guionado y ruta sintética para tests sin red."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedModel(BaseChatModel):
    responses: list
    i: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        msg = self.responses[self.i]
        self.i += 1
        return ChatResult(generations=[ChatGeneration(message=msg)])


def call(name, args=None, id=None):
    return AIMessage("", tool_calls=[{"name": name, "args": args or {}, "id": id or name}])


def fake_route(total_km=1000.0, hours=12.0, gravel=()):
    # línea recta hacia el sur: ~111 km por grado de latitud
    n = 201
    coords = [(-65.0, -30.0 - (total_km / 111.2) * i / (n - 1)) for i in range(n)]
    cum = [total_km * i / (n - 1) for i in range(n)]
    return {
        "coords": coords, "cum_km": cum, "total_km": total_km, "total_hours": hours, "gravel": list(gravel),
        "places": [{"name": "Origen", "lat": -30.0, "lon": -65.0}, {"name": "Destino", "lat": coords[-1][1], "lon": -65.0}],
    }


def fake_station(km):
    return {"osm_id": f"node/{int(km)}", "name": f"YPF km {km}", "type": "fuel", "km": km, "off_route_km": 0.2, "lat": 0, "lon": 0, "source": "osm"}
