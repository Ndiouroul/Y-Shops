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

    @group.command("credit-gpu")
    @click.argument("email")
    @click.argument("amount")
    @click.argument("reference")
    def credit_cmd(email, amount, reference):
        """Crédite une contribution GPU reconnue."""
        from sqlalchemy import select
        from .models import User
        from .services.payments import credit_contribution
        user = Session.scalar(select(User).where(User.email == email.lower()))
        if not user:
            raise click.ClickException("Utilisateur introuvable.")
        credit_contribution(user.id, amount, reference, source="cli")
        Session.commit()
        click.echo("Crédit enregistré.")
