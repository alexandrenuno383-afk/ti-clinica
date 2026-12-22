"""As rotas da clínica, sem alterações (variante A), mais a variante B."""

from config.urls import urlpatterns as rotas_da_clinica
from django.urls import path

from .views import AnimaisComCache

urlpatterns = [
    path("api/v1/animais-cached/", AnimaisComCache.as_view({"get": "list"})),
    *rotas_da_clinica,
]
