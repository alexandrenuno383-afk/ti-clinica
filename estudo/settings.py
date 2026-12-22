"""As definições de produção da clínica, mais a aplicação do estudo."""

from config.settings.prod import *  # noqa: F403

INSTALLED_APPS = [*INSTALLED_APPS, "estudo"]  # noqa: F405
ROOT_URLCONF = "estudo.urls"
