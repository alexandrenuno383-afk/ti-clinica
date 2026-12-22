import random
from datetime import date, timedelta

from accounts.models import User
from clinica.models import Animal
from clinica.permissions import GESTORES
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import connection, transaction

NOMES = ["Ana", "João", "Maria", "Pedro", "Inês", "Rui", "Sofia", "Marta", "Carla", "Miguel"]
APELIDOS = ["Silva", "Santos", "Ferreira", "Pereira", "Oliveira", "Costa", "Martins", "Sousa"]
ANIMAIS = ["Luna", "Bobi", "Mia", "Rex", "Nina", "Max", "Kika", "Tobias", "Pipoca", "Farrusco"]
RACAS = ["", "Rafeiro", "Podengo", "Siamês", "Labrador", "Serra da Estrela"]


class Command(BaseCommand):
    help = "Clientes sintéticos com IDs 1..N, cada um com 1 a 5 animais, e um gestor. APAGA a BD."

    def add_arguments(self, parser):
        parser.add_argument("--clientes", type=int, default=10000)

    @transaction.atomic
    def handle(self, *args, clientes, **opts):
        rng = random.Random(42)
        with connection.cursor() as cursor:
            cursor.execute('TRUNCATE TABLE "accounts_user" RESTART IDENTITY CASCADE')
        User.objects.bulk_create(
            [
                User(
                    username=f"cliente{i:05d}",
                    first_name=rng.choice(NOMES),
                    last_name=rng.choice(APELIDOS),
                    email=f"cliente{i:05d}@example.test",
                    password="!",  # inutilizável: o estudo não testa o login
                )
                for i in range(1, clientes + 1)
            ],
            batch_size=1000,
        )
        animais = [
            Animal(
                dono_id=dono,
                nome=rng.choice(ANIMAIS),
                especie=rng.choice(Animal.Especie.values),
                raca=rng.choice(RACAS),
                data_nascimento=date(2012, 1, 1) + timedelta(days=rng.randrange(5000)),
            )
            for dono in range(1, clientes + 1)
            for _ in range(rng.randint(1, 5))
        ]
        # Baralhados: os animais de um cliente não ficam todos na mesma página do disco
        rng.shuffle(animais)
        Animal.objects.bulk_create(animais, batch_size=1000)
        gestor = User.objects.create(username="gestor", password="!")
        gestor.groups.add(Group.objects.get(name=GESTORES))
        with connection.cursor() as cursor:
            cursor.execute("ANALYZE")
        self.stdout.write(f"{clientes} clientes e {len(animais)} animais criados")
