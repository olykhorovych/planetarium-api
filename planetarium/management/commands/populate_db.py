from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    Reservation,
    ShowSession,
    ShowTheme,
    Ticket,
)


class Command(BaseCommand):
    """Django command to populate the database with sample planetarium data."""

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Populating database with sample data...")

        user_model = get_user_model()
        admin_user, created = user_model.objects.get_or_create(
            email="admin@planetarium.local",
            defaults={"is_staff": True, "is_superuser": True},
        )
        if created:
            admin_user.set_password("admin12345")
            admin_user.save()

        visitor_user, created = user_model.objects.get_or_create(
            email="visitor@planetarium.local",
        )
        if created:
            visitor_user.set_password("visitor12345")
            visitor_user.save()

        themes = {}
        for name in ("Planets", "Space", "Comets", "Galaxies"):
            theme, _ = ShowTheme.objects.get_or_create(name=name)
            themes[name] = theme

        astro_dome, _ = PlanetariumDome.objects.get_or_create(
            name="AstroDome",
            defaults={"rows": 15, "seats_in_row": 20},
        )
        cosmic_dome, _ = PlanetariumDome.objects.get_or_create(
            name="Cosmic Hall",
            defaults={"rows": 10, "seats_in_row": 15},
        )

        shows_data = [
            (
                "Journey to Mars",
                "Explore the Red Planet surface and future missions.",
                ("Planets", "Space"),
            ),
            (
                "Wonders of the Milky Way",
                "A guided tour across distant stars and nebulae.",
                ("Space", "Galaxies"),
            ),
            (
                "Chasing Comets",
                "Discover the icy travelers of our Solar System.",
                ("Comets", "Space"),
            ),
        ]
        shows = []
        for title, description, theme_names in shows_data:
            show, _ = AstronomyShow.objects.get_or_create(
                title=title,
                defaults={"description": description},
            )
            show.show_themes.set(themes[name] for name in theme_names)
            shows.append(show)

        base_time = timezone.now().replace(
            hour=18,
            minute=0,
            second=0,
            microsecond=0,
        )
        session_1, _ = ShowSession.objects.get_or_create(
            astronomy_show=shows[0],
            planetarium_dome=astro_dome,
            show_time=base_time + timedelta(days=1),
        )
        session_2, _ = ShowSession.objects.get_or_create(
            astronomy_show=shows[1],
            planetarium_dome=cosmic_dome,
            show_time=base_time + timedelta(days=2),
        )

        if not Reservation.objects.filter(user=visitor_user).exists():
            reservation = Reservation.objects.create(user=visitor_user)
            for row, seat in ((1, 1), (1, 2)):
                if not Ticket.objects.filter(
                    show_session=session_1,
                    row=row,
                    seat=seat,
                ).exists():
                    Ticket.objects.create(
                        reservation=reservation,
                        show_session=session_1,
                        row=row,
                        seat=seat,
                    )

        if not Reservation.objects.filter(user=admin_user).exists():
            admin_reservation = Reservation.objects.create(user=admin_user)
            if not Ticket.objects.filter(
                show_session=session_2,
                row=2,
                seat=5,
            ).exists():
                Ticket.objects.create(
                    reservation=admin_reservation,
                    show_session=session_2,
                    row=2,
                    seat=5,
                )

        self.stdout.write(
            self.style.SUCCESS("Database populated successfully!")
        )
