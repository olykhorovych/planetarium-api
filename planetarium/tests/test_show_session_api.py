import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from rest_framework.reverse import reverse
from rest_framework.test import APIClient
from rest_framework import status

from planetarium.models import (
    AstronomyShow,
    PlanetariumDome,
    ShowSession,
    ShowTheme,
)
from planetarium.serializers import (
    ShowSessionDetailSerializer,
    ShowSessionListSerializer,
)
from planetarium.views import ShowSessionViewSet


SHOW_SESSION_URL = reverse("planetarium:showsession-list")


def get_detail_show_session_url(show_session_id):
    return reverse("planetarium:showsession-detail", args=[show_session_id])


def sample_show_theme(**params):
    defaults = {
        "name": "planets",
    }
    defaults.update(params)
    theme, _ = ShowTheme.objects.get_or_create(**defaults)
    return theme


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
        "title": "Astronomy Show Title",
        "description": "Astronomy Show Description",
    }
    defaults.update(params)
    astronomy_show = AstronomyShow.objects.create(**defaults)
    astronomy_show.show_themes.add(sample_show_theme())
    return astronomy_show


def sample_show_session(**params):
    defaults = {
        "astronomy_show": sample_astronomy_show(),
        "planetarium_dome": sample_planetarium_dome(),
        "show_time": timezone.now(),
    }
    defaults.update(params)
    return ShowSession.objects.create(**defaults)


class UnauthenticatedShowSessionApiTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()

    def test_auth_required(self):
        res = self.client.get(SHOW_SESSION_URL)

        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)


class AuthenticatedShowSessionApiTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="test.user@planetarium.com",
            password="test1234",
        )
        self.client.force_authenticate(self.user)

    def test_show_session_list(self):
        sample_show_session()

        res = self.client.get(SHOW_SESSION_URL)

        show_sessions = ShowSessionViewSet.queryset.all()
        serializer = ShowSessionListSerializer(show_sessions, many=True)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["results"], serializer.data)

    def test_filter_by_astronomy_show(self):
        default_show_session = sample_show_session()
        astronomy_show = AstronomyShow.objects.create(
            title="Test Astronomy Show Title",
            description="Test Astronomy Show Description",
        )
        planetarium_dome = sample_planetarium_dome(
            name="Test Planetarium Dome"
        )
        show_session = ShowSession.objects.create(
            astronomy_show=astronomy_show,
            planetarium_dome=planetarium_dome,
            show_time=timezone.now(),
        )
        res = self.client.get(
            SHOW_SESSION_URL,
            data={
                "astronomy_show": astronomy_show.id,
            }
        )
        show_session_with_current_astronomy_show = (
            ShowSessionViewSet.queryset.get(id=show_session.id))
        serializer_default_show_session = ShowSessionListSerializer(
            default_show_session)
        serializer_show_session_with_current_astronomy_show = (
            ShowSessionListSerializer(
                show_session_with_current_astronomy_show))

        self.assertIn(
            serializer_show_session_with_current_astronomy_show.data,
            res.data["results"]
        )
        self.assertNotIn(
            serializer_default_show_session.data,
            res.data["results"]
        )

    def test_filter_by_invalid_astronomy_show(self):
        res = self.client.get(
            SHOW_SESSION_URL,
            {"astronomy_show": "abc"}
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            str(res.data["astronomy_show"]),
            "astronomy_show must be int (ex. ?astronomy_show=1)"
        )

    def test_filter_by_date(self):
        default_show_session = sample_show_session()
        astronomy_show = AstronomyShow.objects.create(
            title="Test Astronomy Show Title",
            description="Test Astronomy Show Description",
        )
        planetarium_dome = sample_planetarium_dome(
            name="Test Planetarium Dome")
        show_time = timezone.now() + datetime.timedelta(days=1)
        show_session = ShowSession.objects.create(
            astronomy_show=astronomy_show,
            planetarium_dome=planetarium_dome,
            show_time=show_time,
        )
        res = self.client.get(
            SHOW_SESSION_URL,
            data={
                "date": show_time.strftime("%Y-%m-%d"),
            }
        )
        show_session_with_current_astronomy_show = (
            ShowSessionViewSet.queryset.get(id=show_session.id)
        )
        serializer_default_show_session = ShowSessionListSerializer(
            default_show_session)
        serializer_show_session_with_current_astronomy_show = (
            ShowSessionListSerializer(
                show_session_with_current_astronomy_show)
        )

        self.assertIn(
            serializer_show_session_with_current_astronomy_show.data,
            res.data["results"]
        )
        self.assertNotIn(
            serializer_default_show_session.data,
            res.data["results"]
        )

    def test_filter_by_invalid_date(self):
        res = self.client.get(
            SHOW_SESSION_URL,
            {"date": "abc"}
        )

        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            str(res.data["date"]),
            "date must be '%Y-%m-%d' (ex. ?date=2024-10-21)"
        )

    def test_retrieve_show_session(self):
        default_show_session = sample_show_session()

        res = self.client.get(
            get_detail_show_session_url(default_show_session.id)
        )

        serializer = ShowSessionDetailSerializer(default_show_session)

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data, serializer.data)

    def test_create_show_session_forbidden(self):
        payloads = {}
        res = self.client.post(SHOW_SESSION_URL, payloads)

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_show_session_forbidden(self):
        show_session = sample_show_session()
        res = self.client.delete(get_detail_show_session_url(show_session.id))

        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)


class AdminShowSessionApiTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            email="admin.user@planetarium.com",
            password="test1234",
            is_staff=True,
        )
        self.client.force_authenticate(user=self.user)

    def test_create_show_session(self):
        astronomy_show = AstronomyShow.objects.create(
            title="Test Astronomy Show Title",
            description="Test Astronomy Show Description",
        )
        planetarium_dome = sample_planetarium_dome(
            name="Test Planetarium Dome"
        )
        show_time = timezone.now() + datetime.timedelta(days=1)
        payloads = {
            "astronomy_show": astronomy_show.id,
            "planetarium_dome": planetarium_dome.id,
            "show_time": show_time,
        }

        res = self.client.post(SHOW_SESSION_URL, payloads)

        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        show_session = ShowSession.objects.get(id=res.data["id"])

        for key in ("astronomy_show", "planetarium_dome"):
            self.assertEqual(payloads[key], getattr(show_session, key).id)

        self.assertEqual(payloads["show_time"], show_session.show_time)
