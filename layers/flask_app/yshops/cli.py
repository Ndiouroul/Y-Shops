import click

from .db import Session


def register_cli(app):
    @app.cli.group("yshops")
    def group():
        """Commandes d'exploitation Y-Shops."""

    @group.command("tick")
    def tick_cmd():
        """Exécute les tâches planifiées une fois (expirations, clôtures, relevés, outbox)."""
        from .services.jobs import tick
        click.echo(tick())

    @group.command("seed")
    def seed_cmd():
        """Crée les données de démonstration."""
        from .seed import seed_demo
        seed_demo()
        Session.commit()
        click.echo("Données de démonstration prêtes.")
