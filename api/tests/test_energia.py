import pytest

from app.clients import energia
from app.clients.cache import ExternalAPIError

HEAD = "idempresa,idproducto,tipohorario,precio,latitud,longitud\n"


def test_csv_url_picks_current_prices_not_history():
    res = [{"name": "Precios Historicos", "url": "h"}, {"name": "Precios en Surtidor - Resolución 314/2016", "url": "v"}]
    assert energia.csv_url({"result": {"resources": res}}) == "v"
    with pytest.raises(ExternalAPIError):
        energia.csv_url({"result": {"resources": res[:1]}})


def test_check_rejects_truncated_or_changed_file():
    good = HEAD + "".join(f"{i},2,Diurno,1500,-34,-58\n" for i in range(4000))
    energia.check(good.encode())
    for bad in (good[: len(good) // 2], good.replace("precio", "importe"), "<html>404</html>"):
        with pytest.raises(ExternalAPIError):
            energia.check(bad.encode())
