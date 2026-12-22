"""Variante B: o endpoint real `GET /api/v1/animais/?dono={id}` com cache-aside."""

from clinica.permissions import GESTOR, papel
from clinica.views.animais import AnimalViewSet
from django.core.cache import cache
from django.http import HttpResponse
from rest_framework.renderers import JSONRenderer

CACHE_TTL = 300  # segundos; maior do que cada corrida


class AnimaisComCache(AnimalViewSet):
    """Herda tudo da vista da clínica. A autenticação e as permissões correm sempre, antes
    da cache. Um acerto poupa 3 das 5 queries (validar o dono, COUNT e SELECT com JOIN) e a
    serialização; as do utilizador e do papel ficam. Sem invalidação: depois de uma escrita,
    a resposta pode estar desatualizada até CACHE_TTL segundos."""

    def list(self, request, *args, **kwargs):
        # O que se vê depende do papel: só se guarda a vista do gestor, e só ?dono=
        if papel(request.user) != GESTOR or list(request.query_params) != ["dono"]:
            return super().list(request, *args, **kwargs)

        chave = f"estudo:animais:dono:{request.query_params['dono']}"
        corpo = cache.get(chave)
        if corpo is None:
            corpo = JSONRenderer().render(super().list(request, *args, **kwargs).data)
            cache.set(chave, corpo, CACHE_TTL)
        return HttpResponse(corpo, content_type="application/json")
