from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework import status
from rest_framework.reverse import reverse
from rest_framework.test import APIClient

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    Reservation,
    ShowSession,
    Ticket,
)
from planetarium.serializers import ReservationListSerializer


RESERVATION_URL = reverse("planetarium:reservation-list")


def sample_planetarium_dome(**params):
    defaults = {
        "name": "Sample Planetarium Dome",
        "rows": 10,
        "seats_in_row": 20,
    }
    defaults.update(params)
    return PlanetariumDome.objects.create(**defaults)


def sample_astronomy_show(**params):
    defaults = {
        "title": "Sample Astronomy Show",
        "description": "Sample Astronomy Show Description",
    }
    defaults.update(params)
    return AstronomyShow.objects.create(**defaults)


def sample_show_session(**params):
    if "astronomy_show" not in params:
        params["astronomy_show"] = sample_astronomy_show()
    if "planetarium_dome" not in params:
        params["planetarium_dome"] = sample_planetarium_dome()
    if "show_time" not in params:
        params["show_time"] = timezone.now() + timedelta(days=1)
    return ShowSession.objects.create(**params)


def sample_reservation(user):
    return Reservation.objects.create(user=user)


def sample_ticket(reservation, show_session, **params):
    defaults = {
        "row": 1,
        "seat": 1,
    }
    defaults.update(params)
    return Ticket.objects.create(
        reservation=reservation,
        show_session=show_session,
        **defaults,
    )


class UnauthenticatedReservationApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(RESERVATION_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedReservationApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test.user@planetarium.com",
            password="test1234",
        )
        self.client.force_authenticate(self.user)

    def test_list_own_reservations(self):
        test_user = get_user_model().objects.create_user(
            email="test.user1@planetarium.com",
            password="test1234"
        )
        reservation_test_user = sample_reservation(user=test_user)
        sample_ticket(
            reservation=reservation_test_user,
            show_session=sample_show_session()
        )
        reservation_default_user = sample_reservation(user=self.user)
        sample_ticket(
            reservation=reservation_default_user,
            show_session=sample_show_session(),
        )

        res = self.client.get(RESERVATION_URL)
        serializer_reservation_test_user = ReservationListSerializer(
            reservation_test_user)
        serializer_reservation_default_user = ReservationListSerializer(
            reservation_default_user)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertNotIn(
            serializer_reservation_test_user.data,
            res.data["results"]
        )
        self.assertIn(
            serializer_reservation_default_user.data,
            res.data["results"]
        )

    def test_create_reservation_with_tickets(self):
        show_session = sample_show_session()

        payloads = {
            "tickets": [
                {
                    "row": 1,
                    "seat": 1,
                    "show_session": show_session.id,
                },
                {
                    "row": 1,
                    "seat": 2,
                    "show_session": show_session.id,
                }
            ]
        }
        res = self.client.post(
            RESERVATION_URL,
            payloads,
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        ticket_1, ticket_2 = show_session.tickets.all()

        for key in {"row", "seat"}:
            self.assertEqual(
                payloads["tickets"][0][key],
                getattr(ticket_1, key)
            )
            self.assertEqual(
                payloads["tickets"][1][key],
                getattr(ticket_2, key)
            )
        self.assertEqual(
            Reservation.objects.get(id=res.data["id"]).user,
            self.user,
        )

    def test_create_reservation_invalid_seat(self):
        show_session = sample_show_session()

        expected_error_message = (
            "row number must be in available range: (1, rows): (1, 10)"
        )

        payload = {
            "tickets": [
                {
                    "row": 100,
                    "seat": 20,
                    "show_session": show_session.id,
                },
            ]
        }

        res = self.client.post(
            RESERVATION_URL,
            payload,
            format="json"
        )
        self.assertEqual(
            res.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            str(res.data["tickets"][0]["row"][0]),
            expected_error_message,
        )

    def test_create_reservation_taken_seat(self):
        show_session = sample_show_session()
        sample_ticket(
            reservation=sample_reservation(self.user),
            show_session=show_session
        )

        expected_error_message = (
            "The fields show_session, row, seat must make a unique set."
        )

        payload = {
            "tickets": [
                {
                    "row": 1,
                    "seat": 1,
                    "show_session": show_session.id,
                },
            ]
        }

        res = self.client.post(
            RESERVATION_URL,
            payload,
            format="json"
        )
        self.assertEqual(
            res.status_code,
            status.HTTP_400_BAD_REQUEST
        )
        self.assertEqual(
            str(res.data["tickets"][0]["non_field_errors"][0]),
            expected_error_message
        )

    def test_create_reservation_with_past_show_session(self):
        show_session = sample_show_session(
            show_time=timezone.now() - timedelta(hours=1))
        payload = {
            "tickets": [
                {
                    "row": 1,
                    "seat": 1,
                    "show_session": show_session.id,
                },
            ]
        }
        res = self.client.post(
            RESERVATION_URL,
            payload,
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            str(res.data["tickets"][0]["show_session"][0]),
            "Cannot book tickets for a past show session.",
        )

    def test_create_reservation_with_duplicate_seats(self):
        show_session = sample_show_session()
        payload = {
            "tickets": [
                {
                    "row": 1,
                    "seat": 1,
                    "show_session": show_session.id,
                },
                {
                    "row": 1,
                    "seat": 1,
                    "show_session": show_session.id,
                },
            ]
        }
        res = self.client.post(
            RESERVATION_URL,
            payload,
            format="json",
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            str(res.data["tickets"][0]),
            "some of the selected seats are already reserved.",
        )
