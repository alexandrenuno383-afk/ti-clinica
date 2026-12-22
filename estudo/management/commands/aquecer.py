from accounts.models import User
from django.core.management.base import BaseCommand, CommandError
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken


class Command(BaseCommand):
    help = "Pede os clientes 1..N à variante B (conjunto quente) e escreve um token do gestor."

    def add_arguments(self, parser):
        parser.add_argument("--clientes", type=int, default=1000)

    def handle(self, *args, clientes, **opts):
        token = AccessToken.for_user(User.objects.get(username="gestor"))
        api = APIClient(headers={"authorization": f"Bearer {token}"})
        for dono in range(1, clientes + 1):
            resposta = api.get("/api/v1/animais-cached/", {"dono": dono})
            if resposta.status_code != 200:
                raise CommandError(f"cliente {dono}: HTTP {resposta.status_code}")
        self.stdout.write(str(token))
