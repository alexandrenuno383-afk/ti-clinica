"""A cache só guarda a vista do gestor: nunca a mostra a quem não a podia ver."""

from datetime import date, timedelta
from unittest.mock import patch

from accounts.models import User
from clinica.models import Animal, Consulta, Veterinario
from clinica.permissions import GESTORES, VETERINARIOS
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

A, B = "/api/v1/animais/", "/api/v1/animais-cached/"


# Cache em memória: correr os testes não mexe na cache do benchmark
@override_settings(
    CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
    SECURE_SSL_REDIRECT=False,
    ALLOWED_HOSTS=["*"],
)
class CacheNaoAlargaPermissoes(TestCase):
    def setUp(self):
        cache.clear()
        self.dono, self.outro, vet, gestor = (
            User.objects.create(username=nome, email=f"{nome}@example.test")
            for nome in ("dono", "outro", "vet", "gestor")
        )
        vet.groups.add(Group.objects.get(name=VETERINARIOS))
        gestor.groups.add(Group.objects.get(name=GESTORES))
        rex, _ = (
            Animal.objects.create(
                dono=self.dono, nome=nome, especie="cao", data_nascimento=date(2020, 1, 1)
            )
            for nome in ("Rex", "Luna")
        )
        # O veterinário só tem consulta com o Rex: não pode ver a Luna
        Consulta.objects.create(
            animal=rex,
            veterinario=Veterinario.objects.create(user=vet, nome="Dra. Vet"),
            inicio=timezone.now() + timedelta(days=3),
            criada_por=self.dono,
        )
        self.vet, self.gestor = vet, gestor

    def pedir(self, url, quem, **params):
        api = APIClient()
        if quem is not None:
            api.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(quem)}")
        return api.get(url, {"dono": self.dono.pk, **params})

    def nomes(self, resposta):
        return sorted(animal["nome"] for animal in resposta.json()["results"])

    def test_com_a_cache_do_gestor_cheia_cada_papel_ve_o_mesmo_que_na_vista_original(self):
        self.assertEqual(self.nomes(self.pedir(B, self.gestor)), ["Luna", "Rex"])  # enche a cache
        for quem, esperado in (
            (self.gestor, ["Luna", "Rex"]),
            (self.dono, ["Luna", "Rex"]),
            (self.vet, ["Rex"]),
            (self.outro, []),
        ):
            with self.subTest(quem=quem.username):
                original, com_cache = self.pedir(A, quem), self.pedir(B, quem)
                self.assertEqual((original.status_code, com_cache.status_code), (200, 200))
                self.assertEqual(com_cache.content, original.content)
                self.assertEqual(self.nomes(com_cache), esperado)

    def test_sem_token_da_401_mesmo_com_a_cache_cheia(self):
        self.pedir(B, self.gestor)
        self.assertEqual(self.pedir(B, None).status_code, 401)

    def test_so_o_pedido_simples_do_gestor_usa_a_cache(self):
        with patch("estudo.views.cache") as espia:
            self.pedir(B, self.dono)
            self.pedir(B, self.vet)
            self.pedir(B, self.gestor, search="Rex")
            espia.get.assert_not_called()
            espia.set.assert_not_called()
            espia.get.return_value = None
            self.pedir(B, self.gestor)
            espia.get.assert_called_once()
            espia.set.assert_called_once()
