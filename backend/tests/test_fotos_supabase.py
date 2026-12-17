"""F11: fotos en Supabase Storage (rama feature/supabase-storage). Sin internet: httpx.request se simula."""
import httpx
import pytest

from app.core.config import Settings, get_settings
from app.services import fotos_storage
from app.services.errores import ErrorNegocio
from tests.conftest import imagen

URL = "https://proyecto.supabase.test"


@pytest.fixture()
def supabase(monkeypatch):
    """Activa Supabase con valores sintéticos y guarda cada pedido HTTP. Devuelve (pedidos, respuestas por método)."""
    cfg = get_settings()
    monkeypatch.setattr(cfg, "supabase_url", URL)
    monkeypatch.setattr(cfg, "supabase_service_role_key", "clave-sintetica")
    monkeypatch.setattr(cfg, "supabase_bucket", "fotos")
    pedidos: list[tuple[str, str, dict]] = []
    respuestas: dict[str, httpx.Response] = {}

    def falso(metodo, url, **kw):
        pedidos.append((metodo, url, kw))
        return respuestas.get(metodo) or httpx.Response(200, content=b"jpg")

    monkeypatch.setattr(fotos_storage.httpx, "request", falso)
    return pedidos, respuestas


def test_guardar_sube_la_foto_procesada_al_bucket(supabase):
    pedidos, _ = supabase
    relativa = fotos_storage.guardar(imagen(), usuario_id=7)
    metodo, url, kw = pedidos[0]
    assert metodo == "POST" and url == f"{URL}/storage/v1/object/fotos/{relativa}"
    assert relativa.startswith("7/") and kw["headers"]["Content-Type"] == "image/jpeg"
    assert kw["headers"]["Authorization"] == "Bearer clave-sintetica"


def test_leer_una_foto_que_no_existe_da_404(supabase):
    _, respuestas = supabase
    respuestas["GET"] = httpx.Response(404)
    with pytest.raises(ErrorNegocio) as e:
        fotos_storage.leer("7/abc.jpg")
    assert e.value.status == 404


@pytest.mark.parametrize("ruta", ["../otro/x.jpg", "/7/x.jpg", "7//x.jpg"])
def test_rutas_peligrosas_no_llegan_a_supabase(supabase, ruta):
    pedidos, _ = supabase
    with pytest.raises(ErrorNegocio):
        fotos_storage.leer(ruta)
    assert pedidos == []


def test_si_supabase_falla_al_borrar_solo_se_registra(supabase, caplog):
    _, respuestas = supabase
    respuestas["DELETE"] = httpx.Response(500)
    fotos_storage.borrar(["7/abc.jpg"])  # no lanza: el cambio en la base ya se confirmó
    assert "No se pudo borrar una foto" in caplog.text and "abc" not in caplog.text


def test_configuracion_a_medias_da_503(monkeypatch):
    monkeypatch.setattr(get_settings(), "supabase_url", URL)
    monkeypatch.setattr(get_settings(), "supabase_service_role_key", "")
    with pytest.raises(ErrorNegocio) as e:
        fotos_storage.remoto()
    assert e.value.status == 503


def test_en_produccion_solo_avisa_de_fotos_en_disco_si_no_hay_supabase():
    base = dict(entorno="produccion", database_url="postgresql://u:p@db.test/x", secret_key="x" * 40)
    sin = Settings(**base, supabase_url="", supabase_service_role_key="")
    con = Settings(**base, supabase_url=URL, supabase_service_role_key="clave-sintetica")
    assert any("disco del servidor" in a for a in sin.avisos_produccion())
    assert con.avisos_produccion() == []
